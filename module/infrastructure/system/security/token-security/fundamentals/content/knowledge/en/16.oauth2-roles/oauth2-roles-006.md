# Confidential client and public client

## Learning objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, we learn the trust model and lifecycle of secure tokens: distinguishing JWTs from opaque tokens, access tokens from refresh tokens, and validating issuer, audience, scope, lifetime, permissions, and revocation status to curb token theft or replay. To understand **who is permitted to request those tokens**, you must grasp the OAuth 2.0 roles—especially **confidential clients** and **public clients**.

After this lesson, you will be able to:

- State the client classification criterion: **ability to keep client credentials secret**, not whether an application is "internal", has a UI, or uses HTTPS.
- Distinguish **client authentication**, **user authentication**, **client authorization**, and **API access authorization**.
- Explain why an SPA or mobile app does not become a confidential client merely by embedding a `client_secret` in source code.
- Design **Authorization Code + PKCE** for public clients and confidential client flows with client authentication when needed.
- Compare **SPA, mobile/native, backend web application, Backend for Frontend (BFF)**, and machine-to-machine (M2M).
- Analyze token issuance, storage, refresh, rotation, and revocation according to each client type's risks.
- Identify flaws such as exposed secrets, using `client_id` as proof, confusing ID Tokens with access tokens, and abusing service credentials to bypass user permissions.

## 1. The four OAuth 2.0 roles: who is doing what?

In OAuth 2.0, **client** is not synonymous with **user**, and **Authorization Server** is not synonymous with **Resource Server**.

| Role | Primary responsibility | Example in an Orders system |
| --- | --- | --- |
| **Resource Owner (RO)** | Entity authorized to grant or deny access to protected resources under the system model. | User authorized to access their own orders. |
| **Client** | Application requesting resource access from the AS and calling APIs with an access token. | `sales-portal`, mobile app, or `report-worker`. |
| **Authorization Server (AS)** | Authenticates/verifies parties per flow, enforces grants and policies, and issues tokens. | `https://identity.example.com`. |
| **Resource Server (RS)** | Stores/receives resource requests and verifies access tokens before enforcing permissions. | `Orders API` or `Billing API`. |

```mermaid
flowchart LR
    RO["Resource Owner<br/>user/principal"] -->|"Authorizes/consents<br/>when flow requires"| AS["Authorization Server"]
    C["OAuth Client<br/>application"] -->|"Requests token per grant<br/>and policy"| AS
    AS -->|"Access token<br/>for client"| C
    C -->|"Bearer/PoP access token<br/>matching audience"| RS["Resource Server<br/>API"]
    RS -->|"Permitted resources"| C
```

**Client type** is a security property of the **application requesting tokens**. It does **not** replace the Resource Owner role or dictate user identity. A confidential client can still serve end users, while a public client can still access resources once authorized through a valid flow.

> **Core takeaway:** In OAuth, "confidential" and "public" describe **the ability to keep the client's own credentials secret**, not whether tokens hold private data or whether a user is allowed to call an API.

## 2. How are confidential clients and public clients distinguished?

According to **RFC 6749 Section 2.1**, a confidential client is capable of maintaining the confidentiality of its credentials or using another secure client authentication method. A public client **is incapable of maintaining the confidentiality of its credentials** under its deployment model—such as code running on a user-controlled device.

### Overall comparison

| Criterion | **Confidential client** | **Public client** |
| --- | --- | --- |
| Typical environment | Backend/server with controlled access and operational boundaries. | SPA running in browser; mobile/native/desktop app distributed to users. |
| Ability to hold `client_secret` | Can protect secrets/keys server-side per threat model. | Cannot treat a shared secret embedded in the app as confidential. |
| Client authentication at token endpoint | Can and usually must authenticate per AS config, e.g., `client_secret_basic`, `private_key_jwt`, or mTLS. | Must not rely on static shared secrets embedded in browser/app; AS enforces checks suited to public clients and grants. |
| `client_id` | Client registration identifier; **not a secret**. | Also only an identifier; may appear publicly in requests. |
| Authorization Code flow | Usable with proper client authentication; PKCE should still be applied to protect code flow. | Usable with **PKCE**, without requiring a safely stored secret. |
| Standard Client Credentials grant | Appropriate for confidential clients permitted by the AS. | **Not intended for public clients** per RFC 6749 Section 4.4. |
| Main risks | Server secret/private key leaks, backend compromise, bad logs/DB, confused deputy. | XSS, code interception, app impersonation, device malware, storage tokens. |
| Refresh tokens | May be issued per policy; still requires protection, possibly rotation/revocation/binding. | If issued by AS, requires replay protection like rotation or sender-constraining per OAuth Security BCP. |

This classification **does not depend on framework names**. A website using React/Vue/Angular on the frontend can use a confidential backend client via the BFF pattern. Conversely, a pure JavaScript "internal application" remains a **public client** if credentials must reside in the user's browser.

### 2.1. Why is `client_id` not an authentication mechanism?

`client_id` states **which registration the client claims to be**. It can appear in authorization request URLs, token requests, or metadata. Anyone knowing this value can place that string in a request.

```text
client_id = sales-spa
```

That line **does not prove** the request actually came from an authentic app build released by the developer. The AS must rely on **redirect URIs, PKCE, grants, registration policies, client authentication where applicable**, and other controls. A public client cannot prove "I am the one genuine app" simply from a public `client_id` string.

### 2.2. "Putting a secret in the frontend" does not make a client confidential

**Wrong** example:

```javascript
// UNSAFE: browser bundles can be inspected and copied.
const clientId = "sales-spa";
const clientSecret = "embedded-shared-secret"; // NEVER place real secrets here.
```

JavaScript downloaded to browsers, source maps, DevTools, extensions, or device operators can all expose embedded strings. Obfuscation, minification, variable renaming, and encryption using a key bundled inside the same app **establish no real secret boundary**.

Similarly, an **APK/IPA/desktop app** distributed to user devices cannot guarantee an embedded shared `client_secret` will not be extracted. Platforms with Secure Enclave/Keystore or attestation may add the ability to hold **per-device/instance keys**, yet do not automatically convert every app installation into a traditional confidential client; the AS requires a dedicated registration, binding, and verification model.

## 3. Three distinct questions: client auth, user auth, and authorization

A secure OAuth design avoids conflating distinct decisions:

| Question | Example evidence/mechanism | Do not infer |
| --- | --- | --- |
| **Who is the client?** | `client_id` with client authentication if confidential; registration/grant/PKCE parameters if public. | Authenticating the client grants all scopes. |
| **Who is the user?** | Login at AS/OP via session, MFA, OIDC ID Token per flow. | A logged-in user can call every Resource Server. |
| **What permissions were granted?** | Grant, consent, AS policy, issued `aud` and `scope`. | Asking for `admin` forces the AS to grant `admin`. |
| **Which objects can be acted upon?** | RS authorization policy: owner/tenant/ACL/ABAC/ReBAC. | `scope=orders:read` reads every order in every tenant. |

**Client authentication is not user authentication.** When a backend uses `client_secret_basic` or `private_key_jwt`, the AS knows the confidential client proved its registered credentials. The AS **has not thereby verified an end user's identity**. Conversely, a public SPA can log in a user via OIDC without holding a `client_secret`.

### ID Tokens and access tokens differ

- **OIDC ID Token** is authentication information for the **OIDC client/Relying Party**; `aud` typically targets the client's `client_id`.
- **OAuth access token** is the credential presented to the **Resource Server**, requiring right issuer, audience, token type, scope, and data permissions.
- **Refresh token** is presented at the **AS token endpoint** to obtain new tokens; never send it to Orders API or Billing API.

An API must never accept an ID Token as an access token simply because the signature is valid and the issuer matches, regardless of whether the client is public or confidential.

## 4. Public client: Authorization Code + PKCE

An **SPA** in a browser or a **native/mobile** app normally cannot keep a shared static secret. Authorization Code flow with **PKCE** allows the client to request tokens without embedding secrets in the app. PKCE uses a high-entropy random **`code_verifier`** and a derived **`code_challenge`** (typically method `S256`) to bind authorization code exchange to the legitimate requesting session.

### 4.1. Illustrative flow

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Browser
    participant C as Public Client (SPA)
    participant AS as Authorization Server
    participant RS as Orders API
    C->>C: Generates code_verifier, code_challenge S256, and state
    C->>U: Redirects to /authorize with challenge + state
    U->>AS: Login/consent per policy
    AS-->>U: Redirects to redirect_uri with code + state
    U-->>C: Receives callback
    C->>C: Validates state + redirect context
    C->>AS: POST /token: code + code_verifier + client_id
    AS->>AS: Verifies code, redirect_uri, PKCE, and grant
    AS-->>C: Access token; refresh token if policy allows
    C->>RS: Authorization: Bearer AT over HTTPS
    RS->>RS: Validates token + resource permissions
```

**PKCE is not client authentication via a shared secret.** It binds the authorization code to whoever holds the transaction's `code_verifier`. An attacker who obtains only the **authorization code** without the matching verifier cannot easily exchange it for tokens; however, **PKCE does not stop XSS** running inside the app from reading issued tokens or abusing the active session.

### 4.2. Illustrative requests

Authorization request (abbreviated; bracketed values are placeholders):

```http
GET /authorize?response_type=code&client_id=sales-spa&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&scope=openid%20orders%3Aread&state=<unguessable-state>&code_challenge=<s256-challenge>&code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

At the token endpoint:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=sales-spa&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&code_verifier=<original-code-verifier>
```

There is no `client_secret` in the public client example. The authorization code is a **short-lived, single-use** credential that must be protected from log/query leaks and validated with `state`, redirect URI, and `code_verifier`; with OIDC, `nonce`/ID Token validation must also follow the chosen flow.

**Note:** examples depict protocol notation, not a specific Authorization Server. Trusted OAuth/OIDC libraries should handle verifier/state generation, redirects, and profile validation; do not hand-roll the protocol by concatenating URL strings without protection.

### 4.3. Protecting redirect URIs and the login flow

For public clients, the redirect URI is a critical boundary because the AS sends the **authorization code** there. Ensure you:

- Register exact redirect URIs per AS policy; never let clients choose arbitrary code-receiving URLs outside registration.
- Never use open redirects or copy `code`/`state` to an attacker-specified host.
- Validate `state`, PKCE, and binding to the requesting session; if the client interacts with multiple ASs, apply mix-up defenses per profile (e.g., RFC 9207).
- For mobile/native apps, use platform-appropriate redirect mechanisms (loopback URI, claimed HTTPS/app links, or custom schemes per RFC 8252), recognizing risks of another app intercepting schemes.
- Never pass access tokens in query strings; in Authorization Code flow, the **`code`** in the redirect is **not** an API access token.

Having a valid redirect URI **is not enough** to make a public client confidential; redirect validation prevents sending codes to the wrong destination, whereas secret credentials still cannot be assumed confidential inside browser/distributed app environments.

## 5. Confidential client: backend can hold credentials

A **server-side web application**, application API gateway, or organization-controlled BFF can hold credentials in a server-side store. When registered with the AS as a **confidential client**, it uses client authentication when calling the token endpoint via an AS-approved method.

Examples of **client authentication**:

| Method | How it works | Security considerations |
| --- | --- | --- |
| `client_secret_basic` | Sends client ID/secret via HTTP Basic at the token endpoint over TLS. | Use secret only server-side; never log `Authorization`; manage secret lifecycle/rotation. |
| `client_secret_post` | Secret is placed in the form body of the token request per supported profile. | Easily logged in request bodies; safer methods are generally preferred when supported by AS. |
| `private_key_jwt` | Client signs an assertion using a private key; AS verifies against registered key. | Protect private key, check audience/time/`jti`/anti-replay per profile. |
| **Mutual TLS (mTLS)** | Client authenticates using a TLS client certificate's key when connecting to AS per profile. | Manage certs/keys, proxy chains, and certificate validation at the exact boundary. |

**Client authentication must be verified by the AS**, never self-asserted via a header like `X-Confidential: true`. Server-side secrets or private keys can still leak through logs, containers, CI/CD, backups, or weak IAM permissions. "Confidential" means **capable of protecting credentials under the deployment model**, not **invulnerable**.

### 5.1. Authorization Code flow with a confidential backend

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant W as Web Backend (confidential)
    participant AS as Authorization Server
    participant RS as Resource Server
    B->>W: Starts login
    W-->>B: Redirects /authorize, state, PKCE
    B->>AS: User login/consent
    AS-->>B: Redirects /callback?code=...&state=...
    B->>W: Sends callback
    W->>W: Validates state/PKCE binding
    W->>AS: POST /token + code + verifier + client authentication
    AS-->>W: AT/RT/ID Token per grant/profile
    W->>W: Validates tokens, keeps secrets/tokens safe
    W-->>B: Appropriate session cookie
    W->>RS: Bearer/PoP AT matching audience
    RS->>RS: Validates token and data permissions
```

Example token request (assuming `client_secret_basic` registration; secret resides on backend):

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <base64-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&code_verifier=<original-verifier>
```

**Never** write basic credentials, authorization codes, refresh tokens, or full token responses to logs. Secrets must reside in a secret manager/protected server vault, never inside HTML templates, JavaScript bundles, or API responses.

The backend can use `Secure`, `HttpOnly`, `SameSite` session cookies with CSRF protection on state-changing requests. `HttpOnly` mitigates JavaScript reading raw cookies, yet **XSS can still issue requests through the active session**; safe DOM handling, CSP, and API authorization remain necessary.

### 5.2. When to use stronger client authentication?

Depending on control requirements and AS capabilities, confidential clients may use `private_key_jwt` or mTLS instead of long-lived shared secrets to limit shared credential management risks. However:

- Private keys still require secure **storage, rotation, and revocation**; signatures do not automatically guarantee safety.
- `private_key_jwt` assertions can be replayed unless the AS validates claims/expiration/`jti` per profile.
- mTLS certificates must match the registered client; never trust forged certificate headers sent by the caller.
- Sender-constrained **access tokens** are a separate control from **client authentication**. An AS can authenticate a client and still issue a bearer access token if policy permits.

## 6. BFF: pairing a browser frontend with a confidential OAuth client

A **Backend for Frontend (BFF)** helps keep access/refresh tokens out of JavaScript environments. In the common pattern:

1. The browser talks to the BFF using a **session cookie**, holding no raw access tokens or refresh tokens.
2. The BFF, registered and authenticated with the AS as a confidential client, performs code exchange and manages tokens in a server-side store.
3. The BFF uses access tokens with the right audience to call APIs; the browser receives data filtered by session and permission checks.
4. When tokens expire, the BFF performs refresh/rotation per grant state and updates its server-side token store.

```text
Browser UI                       BFF                         AS/RS
  |                               |                           |
  |--- Session cookie ----------->|                           |
  |                               |--- AT / RT server-side --->|
  |<-- Authorized JSON -----------|<-- data from RS ----------|

No raw access/refresh tokens in responses sent to JavaScript.
```

**Accurate classification:** The browser remains a public environment unable to hold secrets. The BFF can be a **confidential OAuth client** because tokens and client credentials reside on the server. Do not say "the SPA becomes confidential" merely because a backend sits alongside the frontend; examine **which component is actually registered as the client with the AS and where credentials live**.

### A BFF does not fix every security flaw

- XSS in the frontend can still use the active session cookie to call the BFF and read permitted same-origin responses.
- Cookies need CSRF defenses, session fixation protection, hijacking protections, expiry/revocation, and origin/host restrictions.
- The backend can become a *confused deputy* if it uses high-privilege service tokens to fulfill requests for unauthorized users.
- The BFF still needs to validate user requests, and the Resource Server must verify tokens, audience, scope, and object/tenant permissions.
- Server-side access/refresh tokens must be protected from leaks in logs, tracing, databases, and improper Authorization header forwarding.

### 6.1. When an application has multiple components

A product with a browser SPA, backend API, and scheduled workers **does not necessarily use a single OAuth client**. Separate registrations may be needed:

- `portal-bff`: confidential client for Authorization Code flow, managing user tokens server-side.
- `report-worker`: confidential client using Client Credentials with narrow M2M scopes.
- `native-app`: public client for Authorization Code + PKCE, without sharing backend secrets.

If the AS supports multi-component distributed client models, follow the profile/registration rules defined by the AS. Never reuse a backend's `client_secret` across a mobile app or SPA just because they belong to the same product.

## 7. Client Credentials grant: when the client acts for itself

The **Client Credentials** flow in RFC 6749 Section 4.4 allows a **confidential client** permitted by the AS to request access tokens based on the application's own identity/permissions. There is no user login step for delegated access in this flow.

Example of `report-worker` calling Orders API to generate a scheduled report:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <base64-report-worker-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Asummary%3Aread
```

The AS may return:

```json
{
  "access_token": "<orders-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:summary:read"
}
```

The Resource Server must check `iss`, `aud`, lifetime, token type, scope, and permissions of the **service principal** per policy. **Never treat a service access token as proof an end user consented** to any specific action.

### 7.1. Client Credentials is not "bypassing authorization"

A confidential client may authenticate cleanly yet be denied `orders:admin` by the AS because it is only registered for `orders:summary:read`. Check:

```text
valid_client_authentication = true
requested_scope = orders:admin
registered_grants/scopes do not permit orders:admin

Result: deny out-of-scope privilege request.
```

If service A uses a high-privilege Client Credentials token to read Billing and then returns data to a less-privileged user, a *confused deputy* risk arises. Services must evaluate **user/actor permissions**, tenant, and object policies before disclosing data.

Per RFC 6749, **refresh tokens SHOULD NOT be issued with the Client Credentials grant**. Workloads typically obtain new access tokens when needed via client authentication; never assume a worker holds a refresh token or use refresh tokens as a substitute for protecting private keys/client secrets.

## 8. Public clients and protecting refresh tokens

Refresh tokens can maintain access longer than access tokens, increasing risk in browsers/mobile apps. Whether public or confidential, **a refresh token remains a sensitive credential** used solely at the AS token endpoint.

**OAuth 2.0 Security Best Current Practice (RFC 9700)** mandates replay protection for **public client** refresh tokens: the AS uses **refresh token rotation or sender-constrained refresh tokens** per an appropriate profile whenever refresh tokens are issued. The AS must also bind tokens to the client, grant/resource scope, and lifetime; never issue refresh tokens indiscriminately.

### 8.1. Refresh token rotation

```text
Grant / family F
  R0: ACTIVE  --refresh-->  R0: ROTATED, R1: ACTIVE
  R1: ACTIVE  --refresh-->  R1: ROTATED, R2: ACTIVE

R0 replayed after rotation -> reuse signal
AS can revoke active refresh token/family per replay policy.
```

Key considerations:

- Old tokens must **cease to be usable**, and the AS maintains enough state/lineage to detect reuse.
- Concurrent refreshes or lost responses can cause an old token to reappear. Clients need **single-flight** handling, retry policies, and reauthentication fallback.
- Rotating tokens without atomic state updates can leave two active generations simultaneously.
- Rotation does not stop all theft: if an attacker steals an active token and uses it before the legitimate client, the AS may only detect it when the stale token is presented later.
- Revoking a refresh family **does not guarantee** issued JWT access tokens are immediately rejected at the RS if the RS only checks signatures until `exp`.

### 8.2. Sender-constraining and limits

A refresh token can be bound to a key/certificate per profile so that **merely copying the token string** is insufficient to mint new tokens without proving possession of the key. With DPoP (RFC 9449), the AS verifies matching proofs; with mTLS (RFC 8705), it verifies client certificates/keys per profile.

Even so:

- If an attacker acquires both token and key, sender binding may not suffice.
- XSS running inside an SPA can abuse the app's **signing/request capabilities** even if the private key cannot be exported from Web Crypto.
- Sender-constraining a token **does not turn a public client into a confidential client**; the two address different guarantees.
- The AS still validates client, grant, scope, audience/resource, consent, session, and token status.

### 8.3. Where to store refresh tokens

| Storage location | Risk | Considerations |
| --- | --- | --- |
| SPA `localStorage` | Same-origin XSS reads tokens directly; data persists across sessions. | Avoid long-lived refresh tokens in JS-accessible storage whenever better options exist. |
| `sessionStorage` | XSS in the same tab can still read it. | Reduces cross-tab/restart persistence but **does not solve XSS**. |
| JavaScript memory | Active XSS can use/hook tokens; reloads drop state. | Limits persistence, yet is not an isolated vault hidden from running scripts. |
| Mobile secure storage | Device may be compromised/infected with malware; protection depends on platform. | Use proper Keychain/Keystore APIs, rotation, or sender binding if supported. |
| BFF/backend server token vault | Secrets/tokens stay on server; browser holds only a session reference. | Protect DB, secret management, sessions, CSRF, and guard against backend compromise. |

Never log raw refresh tokens, access tokens, client assertions, `Authorization` headers, session cookies, or private keys in telemetry, error reporting, or support tickets.

## 9. Confidential clients must still protect secrets and token lifecycles

A confidential client must never be assumed "once issued a secret, forever safe". Credentials can leak via:

- Repositories, CI/CD logs, Docker images, or packaged configs.
- Environment dumps, memory snapshots, debuggers, and crash reports.
- Gateway/APM logs capturing HTTP `Authorization: Basic ...` or token endpoint responses.
- Overly broad permissions on secret managers or token registries.
- Credentials shared across staging/production or multiple workloads.

### Foundational measures

1. Store client secrets/private keys in a **secret manager, HSM/KMS, or equivalent vault**; never hardcode in source code or browser bundles.
2. Use **TLS** when calling AS/RS; verify certificates and hostnames and disallow downgrades.
3. Rotate and revoke credentials on risk; use key versions/`kid` per profile for JWT client assertions.
4. Restrict which grants, resources, and scopes each client may use; isolate credentials across workloads and environments.
5. Use short-lived tokens, minimal audiences/scopes, and protect refresh tokens and state/rotation per policy.
6. Redact credentials at gateways, APM, tracing, and logs; audit client identity **after authentication**, not from self-asserted client IDs in failed requests.
7. When credentials leak, evaluate already-issued access tokens: **rotating a client secret does not automatically revoke unexpired JWTs at the RS**.

### Client authentication errors differ from token validation errors

If a confidential client's secret/certificate is invalid at the token endpoint, the AS may return OAuth error `invalid_client`. If an authorization code expired/was reused or the grant is invalid, it may return `invalid_grant`. When a client holds an access token that has the wrong `aud` or lacks scope at the RS, the error occurs **at the Resource Server**, not as proof the client's credentials failed.

Never design a flow like:

```text
RS rejects access token -> retry using frontend's client_secret
```

That confuses roles. The client must request a token for the proper resource/grant at the AS; the RS validates per its own API contract and must never ask a browser app to supply a client secret to bypass errors.

## 10. Resource Server validates tokens identically in principle

When the Orders API receives a token, whether it originated from a **public SPA** or a **confidential backend** never allows the API to skip verification. The Resource Server must:

1. Verify the token arrived via the expected channel, typically `Authorization: Bearer` over HTTPS; never pass access tokens in query strings.
2. Identify the trusted issuer; for JWTs verify signature/algorithm with keys bound to that issuer, and for opaque tokens use trusted introspection.
3. Verify `iss`, `aud`, `exp`/`nbf`, access token type, and profile requirements.
4. Verify `scope`/permissions and tenant/owner/ACL relationships on the current resource.
5. Verify sender-constraining (mTLS/DPoP) if the token follows that profile—never fall back to accepting tokens without proof.
6. Apply revocation state, session limits, or dynamic permission checks if required by business rules.

### Illustrative JWT access token

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "api://orders",
  "client_id": "sales-spa",
  "scope": "orders:read",
  "iat": 1800000000,
  "exp": 1800000900
}
```

This is an **illustrative payload, not a complete token**. Seeing `client_id=sales-spa` merely shows the claim signed/asserted by the issuer per profile. It **does not mean** the API should trust tokens more or less automatically based on the name "spa", nor that the user may view every order.

At the Resource Server, typically:

```text
allow(request) =
    tokenAuthenticAndActiveUnderPolicy
    AND issuerTrusted
    AND audienceMatchesThisAPI
    AND accessTokenTypeExpected
    AND requiredScopeGranted
    AND actorOrUserMayAccessRequestedObject
```

**Client classification is an input to token issuance and risk policy**, never a reason to disable API validators.

## 11. Common security mistakes when classifying clients

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting `client_secret` in SPA/mobile and registering as confidential. | Every app build exposes the secret, enabling client spoofing. | Register as public client and use appropriate grants/PKCE; never embed shared secrets. |
| Assuming public `client_id` suffices to authenticate the app. | Any client can claim the same ID. | Never treat client ID as proof; enforce registration/PKCE/client auth per client type. |
| Omitting PKCE on public Authorization Code flows. | Increases authorization code theft/injection risk. | Use PKCE `S256` and validate binding alongside CSRF/mix-up defenses. |
| Using implicit grant to "avoid needing a backend/secret". | Access tokens pass through the browser front channel, increasing exposure. | Use Authorization Code + PKCE per modern OAuth guidance. |
| Treating successful user login as confidential client auth. | Conflates user identity proof with application identity. | Separate user authentication, client authentication, and authorization. |
| Letting public clients use Client Credentials with embedded secrets. | Credentials are extracted and service tokens abused. | Place M2M confidential clients on backends with purpose-scoped service permissions. |
| Assuming a BFF eliminates XSS/CSRF. | Scripts can still abuse sessions and state-changing requests. | Protect session cookies, CSRF, DOM/CSP, and object authorization. |
| Storing access/refresh tokens in `localStorage` because "JWTs are signed". | XSS can read and replay credentials. | Limit JS token exposure, use BFF/memory appropriately, short TTLs, and refresh rotation. |
| Failing to bind refresh tokens to client/grant. | Credentials misused by another client or to exceed grant boundaries. | Enforce client/grant binding, rotation/sender-constraining, TTL/revocation. |
| Treating client authentication as granting every scope. | Service clients easily escalate privileges. | AS bounds scopes/resources and RS checks object policies. |
| Using ID Tokens as API access tokens. | Cross-token confusion and audience mismatch. | RS accepts only profile-compliant OAuth access tokens. |
| Skipping `aud` because tokens share issuer and signature. | Tokens for API A are accepted at API B. | Each RS validates its exact audience. |
| Grouping an entire product under one client ID/secret. | Hard to bound permissions, rotate, audit, or investigate breaches. | Register separate clients per component, environment, and required grant. |

## 12. Choosing client types by real architecture

| Architecture | Accurate classification per deployment | Key flow and controls |
| --- | --- | --- |
| Browser-only SPA calling APIs directly. | **Public client**. | Authorization Code + PKCE, exact redirect URI, XSS/token storage protections, narrow scope and audience. |
| Mobile/native/desktop app on user devices. | **Public client** in typical models. | Authorization Code + PKCE, platform-safe redirects, secure storage, refresh token protection. |
| Server-side web app keeping tokens and secrets on backend. | **Confidential client** if registered and authenticated properly with AS. | Authorization Code + client authentication, PKCE where possible, session/CSRF, and token vault. |
| SPA frontend + BFF keeping tokens/secrets on server. | **BFF is the confidential OAuth client**; browser is a public environment. | Authorization Code via BFF, browser session cookies, server-side refresh/rotation, XSS/CSRF controls. |
| Scheduled worker reading Orders API under service permissions. | **Confidential client**. | Client Credentials, client authentication, `orders:summary:read` scope, secret/key rotation. |
| Browser sends requests straight to AS using client ID/secret fetched from backend and embedded in JS. | **Does not become confidential** just because the secret originated on a server. | Redesign: BFF exchanges tokens server-side or switch to public flow. |
| Application with frontend, backend, and multiple workers. | May involve **multiple client registrations**. | Each component gets its own grants, callbacks, credentials, scopes, and storage boundaries. |

### Quick decision tree

```mermaid
flowchart TD
    A["Where does the OAuth client<br/>actually execute?"] --> B{"Can client secret credentials<br/>be kept outside user control?"}
    B -- No --> C["Public client"]
    C --> D["Authorization Code + PKCE<br/>no embedded shared secret"]
    B -- Yes --> E["Confidential client<br/>if registered/authenticated properly with AS"]
    E --> F{"Is it a user-delegated flow?"}
    F -- Yes --> G["Authorization Code +<br/>client authentication + PKCE"]
    F -- No, service permissions --> H["Client Credentials if<br/>AS permits and policy fits"]
    D --> I["AS issues access token per grant<br/>+ audience/scope"]
    G --> I
    H --> I
    I --> J["RS verifies token and<br/>resource permissions"]
```

This diagram is a **mental model**, not an automated registration rulebook. Real systems also factor in grants, industry profiles, security attestation, and distributed components. Whenever credential confidentiality is unproven, **do not assume a client is confidential** merely because you want a client secret.

## 13. Practice scenario: Sales Portal, Mobile, and Report Worker

A system has three clients:

```text
AS: https://identity.example.com
Orders API: aud=api://orders
Billing API: aud=api://billing

sales-spa      -> public browser client
sales-mobile   -> public native client
report-worker  -> confidential backend client
```

The AS applies least privilege per registration/authorization; Orders API validates audience and object policies.

| Scenario | Correct conclusion |
| --- | --- |
| `sales-spa` uses Authorization Code + PKCE with no client secret. | **Sound** for a public client when redirect/grant/policy align. |
| Developer embeds a shared `client_secret` in `sales-spa` JavaScript to "be safer". | **Wrong**: secret is exposed in the browser bundle and proves nothing about the client. |
| `sales-mobile` ships to thousands of devices all sharing one static secret. | **Wrong** to treat that secret as confidential; use public-client flows/platform protections. |
| `report-worker` uses `client_credentials` to request `orders:summary:read`. | **Sound** if AS authenticates the confidential client and policy permits the scope/resource. |
| `sales-spa` requests `orders:admin` though user can only read orders. | **Must not self-grant**; AS denies or narrows scope per policy. |
| Token `aud=api://orders` sent by `sales-spa` to Billing API. | **Billing rejects** even though signed by the same AS and unexpired. |
| User logs in via OIDC, receives ID Token `aud=sales-spa`, and sends it to Orders API. | **Reject**: ID Token is not an Orders API access token. |
| BFF holds client secret server-side yet sends refresh token to browser for `localStorage`. | **Breaks BFF boundary**, increasing XSS credential theft risk. |
| `report-worker` has write scope under service rights; backend returns sensitive Billing data to any user. | **Wrong**: confused deputy; must verify user/tenant/object policies before disclosing data. |
| SPA uses refresh token rotation, but XSS steals the active token before rotation. | **Risk remains**; rotation helps limit/detect reuse, not prevent all first-time abuse. |
| Confidential client leaks its secret; org rotates secret while old JWTs remain unexpired. | Must assess issued tokens/revocation; **rotating secrets does not auto-revoke existing access tokens**. |

### Self-check questions

1. By what criterion does a confidential client differ from a public client? Is it whether the app is "built for internal use"?
2. Why is `client_id` insufficient proof of authentication, and why is an embedded `client_secret` in an SPA no longer a secret?
3. Which step of Authorization Code flow does PKCE protect? Does it stop XSS from reading access tokens after issuance?
4. When a confidential backend authenticates at the token endpoint, does that equate to authenticating an end user?
5. In an SPA + BFF deployment, which component is registered and operates as the confidential OAuth client?
6. Why is Client Credentials not a way to "sign in on behalf of a user" and not suitable for public SPAs?
7. Which replay protection should a public client's refresh token have per OAuth Security BCP if the AS issues one?
8. If a token comes from a confidential client but has the wrong `aud`, should Orders API accept it?
9. If a confidential service calls Billing on behalf of a user, what protections prevent confused deputy?
10. Why does using DPoP with non-exportable keys still not make a public SPA immune to XSS?

**Suggested answers:** (1) Ability to protect client credentials and appropriate authentication methods, not audience size or internal status. (2) Client ID is public; shared secrets in distributed code can be extracted. (3) PKCE protects code exchange, not issued tokens against XSS. (4) No; client and user are distinct identities/conditions. (5) The server-side BFF, not browser JavaScript. (6) Client Credentials relies on a confidential client's service principal permissions without a delegated user grant. (7) Rotation or sender-constrained refresh tokens per profile, alongside TTL/client/grant binding. (8) No; every RS must check audience. (9) Verify user/actor context, delegation, scope/resource, and object policies. (10) Active XSS can invoke the page's signing/request capabilities even without exporting raw key bytes.

## 14. Implementation checklist

- [ ] Identified the **actual OAuth client component** and its ability to keep credentials secret before picking a registration type.
- [ ] Embedded no shared `client_secret`/private key of a confidential client into distributed SPAs/mobile/desktop apps.
- [ ] Never treated `client_id`, CORS origins, redirect URIs, or self-asserted headers as client authentication proof.
- [ ] For public Authorization Code clients, enforced **PKCE `S256`**, registered redirect URIs, and `state` transaction binding; for OIDC, checked profile requirements such as `nonce`.
- [ ] For confidential clients, used AS-supported client authentication, protected secrets/keys server-side, and implemented rotation/revocation as needed.
- [ ] Never used Client Credentials grant for public SPAs; reserved it for confidential workloads explicitly granted service permissions by the AS.
- [ ] When using a BFF, kept browser on an appropriate session cookie while managing access/refresh tokens and client credentials server-side.
- [ ] Protected sessions/BFF with `Secure`, `HttpOnly`, `SameSite`, CSRF defenses, XSS mitigation, and object-level authorization.
- [ ] If the AS issues refresh tokens to public clients, implemented rotation or sender-constraining per RFC 9700, with client binding and lifetime policies.
- [ ] Separated client authentication, user authentication, OAuth grants, issuer/audience/scope, and per-resource permissions.
- [ ] Resource Server verifies JWT/opaque tokens, token type, `iss`, `aud`, lifetime, scope, and revocation status per policy without skipping based on client type.
- [ ] Never used ID Tokens, refresh tokens, or client assertions as bearer access tokens to call APIs.
- [ ] Isolated scopes/resources per client and environment; never reused one over-privileged credential system-wide.
- [ ] Kept raw access tokens, refresh tokens, `Authorization` headers, client secrets, and private keys out of logs/tracing/analytics.
- [ ] Tested code interception, XSS, client secret exposure, mismatched redirect URIs, wrong audiences, missing scopes, token reuse, and services leaking data beyond user permissions.

## Foundational references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** roles (`1.1`), client types (`2.1`), client authentication, Authorization Code, Client Credentials, and refresh tokens.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** `code_verifier`, `code_challenge`, and protecting authorization codes.
- **RFC 8252 — OAuth 2.0 for Native Apps:** redirect URIs, external user-agents, and the public native client model.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting public clients, PKCE, refresh token rotation/sender-constraining, and mitigating OAuth threats.
- **RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol:** registering client metadata, including token endpoint authentication methods where applicable.
- **RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants:** JWT client assertions and claims to verify per profile.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client authentication and bound access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding tokens to keys and per-request proofs.
- **RFC 7519 / RFC 9068:** JWT and JWT Profile for OAuth 2.0 Access Tokens; verifying issuer, audience, lifetime, and token type.
- **OpenID Connect Core 1.0:** ID Tokens, verifying users at OIDC clients, and login flows.
- **OWASP OAuth2 Cheat Sheet / OAuth 2.0 for Browser-Based Applications:** architectural considerations for SPAs, token storage, BFF, and client security.

**Remember:** A **confidential client** can store and prove its own application credentials in a protected environment; a **public client** cannot rely on shared secrets embedded in browsers/mobile apps. Public clients can use **Authorization Code + PKCE**; confidential backends/BFFs can use **client authentication** and Client Credentials when service permissions apply. However, **client type never replaces verifying access tokens, audience, scope, lifetime, revocation, and data-level permissions**. Proper security connects **client registration → token issuance flow → storage/transport protection → verification and authorization at the API**.
