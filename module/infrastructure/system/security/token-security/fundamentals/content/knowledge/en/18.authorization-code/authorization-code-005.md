# User authentication at authorization endpoint

## Learning objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, we study trust models and the token lifecycle: distinguishing JWTs from opaque tokens, access tokens from refresh tokens, issuing and validating claims, scope, audience, storage, revocation, and preventing token theft or replay in OAuth 2.0/OIDC. This lesson in the **Authorization Code** chapter focuses on a fundamental design principle: **the user is authenticated under the control of the Authorization Server (AS) during the authorization step, rather than handing their password to the OAuth client**.

After this lesson, you will be able to:

- Distinguish the roles of the **authorization endpoint**, **authentication UI/Identity Provider**, **token endpoint**, and **Resource Server**.
- Describe when the AS prompts for a new login, reuses an SSO session, requires MFA/passkey, or redirects to a federated IdP.
- Distinguish **user authentication**, **AS session**, **consent**, **OAuth authorization grant**, **client authentication**, and **API authorization**.
- Explain why the client receives an **authorization code** instead of the user's password; describe Authorization Code + PKCE.
- Properly use `state`, `code_challenge`/`code_verifier`, redirect URIs, and defenses against AS mix-up/code injection.
- Understand the role of OIDC `nonce`, `prompt`, `max_age`, `auth_time`, `acr`, and `amr` when the client must verify identity or login freshness.
- Trace code exchange to JWT/opaque access tokens, ID Tokens, and refresh tokens; recognize that the Resource Server still checks `iss`, `aud`, `scope`, expiration, and object permissions.
- Compare public clients, confidential clients, and BFFs, build a test matrix, and handle errors safely.

> **Core takeaway:** The authorization endpoint **orchestrates authentication and authorization within the AS's trust boundary**. The client receives an authorization outcome (an authorization code) and then exchanges the code for tokens at the token endpoint. The client **never collects or forwards the Resource Owner's password**.

## 1. Where does the authorization endpoint sit?

OAuth 2.0 defines the roles:

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource Owner (RO)** | Entity with authority to allow or deny access to resources per policy. | User permitted to view their own orders. |
| **OAuth Client** | Application requesting permissions and using access tokens to call APIs. | `sales-portal` or mobile app. |
| **Authorization Server (AS)** | Authenticates in context, verifies grants/policies, issues codes and tokens. | `https://identity.example.com`. |
| **Resource Server (RS)** | API accepting access tokens and enforcing data permissions. | Orders API, audience `api://orders`. |

An AS typically exposes interfaces with distinct purposes:

| Interface | Who calls it? | Outcome |
| --- | --- | --- |
| **Authorization endpoint** (e.g. `/authorize`) | Browser/user-agent redirected from client. | AS authenticates user as needed, evaluates authorization/consent, then redirects back to client with **code** or error. |
| **Authentication UI/IdP** | User orchestrated by the AS or OP. | Enters credentials/signs in via passkey, MFA, SSO, or federation; updates authentication session. |
| **Token endpoint** (e.g. `/token`) | Client exchanging authorization code per protocol. | AS checks code, PKCE, client binding, and grant, then issues tokens. |
| **Resource endpoint** (e.g. `/orders`) | Client presenting OAuth access token. | Returns resource if both token and object-level authorization are valid. |

The paths above are illustrative: actual URIs are provided by the AS via configuration/discovery. When supporting **OpenID Connect (OIDC)**, the AS acts as an **OpenID Provider (OP)** and the client can verify authentication results via an **ID Token** per the OIDC profile.

### Does "authentication at the authorization endpoint" mean sending the password to `GET /authorize`?

**No.** The authorization endpoint receives an authorization request, **not an OAuth client appending the user's password to a query string**. The AS decides:

- Is there already a sufficiently valid browser session? It can reuse the SSO session.
- No session? Display a login page controlled by the AS/IdP.
- Stronger authentication required? Direct to MFA/passkey/step-up.
- Using federation? Redirect to a trusted IdP and verify the assertion/response.

The authentication form may reside at a login path **separate** from `/authorize`. The trust boundary is that **the client never collects the password itself**, not whether two endpoints share a path. This is why Authorization Code differs from **Resource Owner Password Credentials (ROPC)**, a legacy flow requiring the client to collect username/password that RFC 9700 recommends **not using**.

## 2. Overall flow: user authenticates with AS, client receives code

Suppose `sales-portal` wants to view a user's orders via the Orders API. The AS supports Authorization Code + PKCE and OIDC when login is needed.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as OAuth Client
    participant B as Browser
    participant AS as Authorization Server / OP
    participant RS as Orders API
    U->>C: Select Sign in / View orders
    C->>C: Generate state, code_verifier, and S256 challenge
    C-->>B: Redirect to authorization endpoint
    B->>AS: GET /authorize?response_type=code...
    alt No suitable AS session
        AS-->>B: Login UI or redirect to trusted IdP
        U->>AS: Authenticate at AS/IdP
        AS->>AS: MFA/passkey/risk policy if required
    else AS session still valid with sufficient assurance
        AS->>AS: Reuse SSO session
    end
    AS->>AS: Check client, scope, resource, consent
    AS-->>B: Redirect callback with code + state
    B->>C: Callback code + state
    C->>C: Match state and original transaction
    C->>AS: POST /token: code + verifier + client auth if needed
    AS->>AS: Single-use code, redirect/client/PKCE checks
    AS-->>C: Access token; ID Token/RT if eligible
    C->>RS: Authorization: Bearer AT over HTTPS
    RS->>RS: Verify token, audience, scope, object policy
    RS-->>C: Permitted data
```

**Six decision milestones:**

1. **Authorization request:** client starts a permission transaction, without an API token yet.
2. **User authentication:** AS/IdP authenticates or reuses a suitable existing session. The user **does not necessarily see a login screen on every authorization**.
3. **Authorization decision/consent:** AS evaluates client, resource, scope, user, and policy. Successful user authentication **does not mean granting every permission**.
4. **Authorization response:** AS returns a **code** to the trusted redirect URI without sending any password to the client.
5. **Code exchange:** client proves it owns the transaction using PKCE and client authentication if required; AS issues tokens after validation.
6. **Resource access:** Resource Server verifies the access token and object permissions; the user having logged in at the AS **is not enough** for the API to grant access.

### Two authentication paths at the AS

```text
Client -> AS authorization endpoint
                  |
                  +-- Valid session with sufficient assurance
                  |        -> continue authorization
                  |
                  +-- No session / session too old / insufficient assurance
                           |
                           +-- Password + MFA at AS/IdP
                           +-- Passkey / WebAuthn
                           +-- SSO / IdP federation
                           +-- Step-up per risk policy

AS evaluates consent, scope, resource -> issues code or error.
```

Authorization Code **does not require the user to even have a password**. The AS/OP can use passkeys, MFA, or federation without the OAuth client needing to understand credential verification.

## 3. What does an authorization request contain?

Example Authorization Code + PKCE with **OIDC** (values in angle brackets are placeholders):

```http
GET /authorize?response_type=code&client_id=sales-portal&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&scope=openid%20orders%3Aread&state=<unguessable-state>&code_challenge=<s256-challenge>&code_challenge_method=S256&nonce=<unguessable-nonce> HTTP/1.1
Host: identity.example.com
```

The request **does not contain** `username`, `password`, `refresh_token`, or `access_token`. Use a vetted OAuth/OIDC SDK to construct requests, manage state, and verify callbacks instead of concatenating URLs unchecked.

| Parameter | Purpose | Security notes |
| --- | --- | --- |
| `response_type=code` | Selects the Authorization Code flow. | Does not return access token over browser front-channel like legacy implicit flow. |
| `client_id` | Identifies client registration. | **Not** a secret or proof of client authentication. |
| `redirect_uri` | URI receiving the authorization response. | Strictly matched against registered value; no open redirects. |
| `scope` | Permissions requested by client; `openid` requests OIDC. | Requested scope does not automatically equal granted scope. |
| `state` | Binds response to the client-initiated transaction. | Unpredictable, matched to exact request, prevents reuse/login CSRF. |
| `code_challenge` | Value derived from `code_verifier` (PKCE). | Sent in authorization request; never put verifier on front-channel. |
| `code_challenge_method=S256` | PKCE method. | Prefer `S256`; do not downgrade/drop PKCE on errors. |
| `nonce` (OIDC) | Binds ID Token to authentication request. | Client matches value when ID Token requires `nonce` per profile. |
| `resource` (RFC 8707) | Target Resource Server for requested token when AS supports it. | AS must check client/permission; never issue audience from arbitrary requests. |
| `prompt` / `max_age` (OIDC) | Desired interaction/authentication freshness. | Does not itself prove MFA; results and claims must be verified. |
| `login_hint` (OIDC) | Hints username/account to OP. | Not proof that the user is authenticated. |
| `acr_values` (OIDC) | Desired authentication context. | Must understand/verify actual assurance achieved by OP. |

**Never pass bearer tokens or passwords in query strings.** `state`, `nonce`, and code challenges are not access tokens yet still belong to security transactions; avoid exposing unnecessary/sensitive values in analytics, logs, and auto-shared URLs.

### Access token audience is decided after authorization

Suppose the Orders API requires `aud=api://orders`. Under RFC 8707, the client may suggest:

```text
client_id=sales-portal
scope=openid orders:read
resource=https://api.example.com/orders
```

The AS determines the final audience/scope based on registration, authorization grant, and policy. There is no rule that `aud` inside the token **must verbatim equal** the `resource` parameter if the AS/RS uses another identifier such as `api://orders`. Successful user login does not create `orders:admin` rights or permission to call the Billing API.

## 4. How does the AS perform user authentication?

The authorization endpoint typically **orchestrates** authentication:

1. **Validate the authorization request:** client registration, redirect URI, PKCE, scope/resource, response type.
2. **Inspect the AS browser session:** which session is active, which account, authentication age, revocation status, assurance level?
3. **Select authentication action:** reuse SSO, fresh login, reauthentication, MFA, passkey, or IdP federation.
4. **Verify identity:** defend against password spraying/brute force, enforce challenge steps and AS risk policies.
5. **Check authorization:** consent if needed, user entitlements, and resource/scope the client is permitted to receive.
6. **Issue a single-use code or error:** only after both authentication and authorization conditions pass.

### 4.1. An SSO session does not mean a password was just entered

```text
09:00  User logs in at AS, completes MFA per policy
09:10  Client A requests authorization code -> reuses current session
09:20  Client B requests authorization code -> may reuse SSO session
10:00  Client requires sufficiently fresh login for sensitive action
       -> AS may require re-authentication
```

These are illustrative timestamps. A session may expire due to inactivity/absolute TTL, be revoked, lack sufficient assurance, or be affected by organizational policy. **Receiving a code at 09:20 does not prove the user authenticated at 09:20.**

### 4.2. AS session cookie

Example:

```http
Set-Cookie: __Host-as-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Attributes:

- `Secure` transmits the cookie only over a secure channel per browser rules.
- `HttpOnly` prevents JavaScript from directly reading the cookie, **but does not prevent XSS from issuing requests within the session**.
- `SameSite` reduces certain CSRF vectors without replacing CSRF protection; configuration must account for redirects/federation.
- The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute in supporting browsers.
- The **server-side** session must still enforce expiry, inactivity/revocation policies, and fixation/hijacking protections.

**The AS cookie and BFF/client session cookie are two distinct sessions.** Having a valid OP session does not automatically sign the user into the client: the client must receive the callback, verify the transaction and relevant tokens before creating an application session.

### 4.3. MFA, passkeys, and step-up

The AS/OP may select an authentication method suited to risk:

- **Authorization Code does not automatically mandate MFA**; authentication choices depend on AS/OP policy.
- `prompt=login` in OIDC asks the OP to perform reauthentication per profile, which does not automatically prove passkey/MFA.
- `max_age` requires authentication freshness; an OIDC client checks `auth_time` from a **verified ID Token** when using this parameter.
- `acr_values` expresses desired authentication contexts; the client must know what the OP supports and verify the outcome per contract.
- `amr` may reflect authentication methods used if supplied by the OP; never rely on unverified values for decisions.
- The Resource Server needs a **trusted source of assurance evidence** if the API enforces step-up policy, alongside scope and audience.

Do not decide "allow payment approval because a fresh access token was just issued": the token could have been issued over an **old SSO session**. Freshness/assurance requirements need explicit policies and proper evidence.

## 5. Authentication differs from authorization and consent

A user successfully authenticating at the AS **does not mean the client is granted every scope or every API**.

| Step | Question | Source of decision |
| --- | --- | --- |
| **User authentication** | Who is the user, and is their session/auth strong and fresh enough? | AS session, IdP, MFA/passkey, auth policy. |
| **Client registration/authentication** | Which client is requesting, is it registered and authenticated if required? | Client ID, registration, confidential client credentials. |
| **Authorization request validation** | Are redirect, PKCE, scope/resource, and response type valid? | AS protocol/policy. |
| **Consent/authorization grant** | Is the client granted permission to the subject's resources? | Consent when applicable, org policy, and RO rights. |
| **Token issuance** | Which AT/RT/ID Token to issue, and with what audience/scope/TTL? | Grant, issuer, resource, client/user bindings. |
| **Resource Server authorization** | Does the user/client have permission on the specific record/tenant/action? | API scope and object-level policy. |

Example:

```text
User authenticates at AS: PASS
Client: sales-portal
Requested scope: orders:read orders:admin
AS allowed scope: orders:read
Access token audience: api://orders
```

The AS may grant only the read scope or deny per policy; the client cannot inject `orders:admin` into a JWT and the RS does not grant admin rights merely because the user logged in.

### Does consent always appear?

No. The AS may prompt interactive consent, reuse prior consent, or decide based on organizational policy and client type. **Consent differs from authentication**: a user may sign in yet decline to grant permissions. When authorization fails, the AS must not issue a usable code; it may redirect back to the client with an error such as `access_denied` if the redirect URI is trusted.

### Multiple accounts in one browser

The AS may hold a session for user A while the client expects user B. If the client selects accounts based on an unverified `login_hint` or email, **account confusion/login CSRF** can occur. When using OIDC, the client must verify the ID Token and compare the subject against session/identity policies; `prompt=select_account` can assist account-selection UI if supported by the OP, yet **is not proof of the right account**.

## 6. How does OAuth 2.0 differ from OpenID Connect?

**OAuth 2.0** primarily standardizes resource access delegation and does not fully define how an OAuth client verifies user login using only an access token. **OIDC** adds an identity layer on top of OAuth so a client/Relying Party can verify authentication.

Illustrative token response in Authorization Code + OIDC:

```json
{
  "access_token": "<orders-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "id_token": "<signed-id-token>",
  "refresh_token": "<refresh-token-if-granted>",
  "scope": "openid orders:read"
}
```

**Illustrative** ID Token payload, trusted only after verification:

```json
{
  "iss": "https://identity.example.com",
  "sub": "user-42",
  "aud": "sales-portal",
  "iat": 1800000000,
  "exp": 1800000900,
  "auth_time": 1799999700,
  "nonce": "nonce-bound-to-oidc-request",
  "acr": "urn:example:assurance:high",
  "amr": ["pwd", "otp"]
}
```

Claims `acr`/`amr` are example values defined by an OP/profile, not a universal assurance level across all systems.

| Credential | Recipient and purpose | What to verify |
| --- | --- | --- |
| **ID Token** | **OIDC client** verifying user authentication. | Signature, issuer, audience = client, `exp`/`iat`, `nonce` when requested, `auth_time`/assurance per profile. |
| **Access token** | **Resource Server** accessing APIs. | JWT signature or opaque introspection, `iss`, API `aud`, `exp`, token type, scope, and object policy. |
| **Refresh token** | AS token endpoint requesting new tokens. | Client/grant binding, TTL, rotation/reuse detection, revocation, sender proof if used. |
| **Authorization code** | OAuth client exchanging for tokens at AS. | Single-use, short TTL, redirect/client binding, and PKCE. |

**Never use an ID Token to call the Orders API.** An ID Token with `aud=sales-portal` is not an access token with `aud=api://orders` even if signed by the same OP. Refresh tokens and authorization codes are also not access tokens.

### OIDC `auth_time`, `acr`, and `amr`

- `auth_time` is the time the OP authenticated the user (NumericDate), **distinct from the access token's `iat`**. When using `max_age`, the client must check `auth_time` per OIDC profile.
- `acr` is an OP-defined authentication context class; its meaning must be agreed upon within the organization before enforcing step-up authorization.
- `amr` lists authentication methods used if provided by the OP. Never assume all OPs share identical values or assurance guarantees.
- `nonce` helps bind the ID Token to the authentication request and must be verified when sent by the client per profile.

An API requiring "recent MFA" cannot simply inspect `scope=payments:approve` and conclude assurance is sufficient; it needs explicit policy and trusted identity evidence reaching the decision point.

## 7. Protecting the authorization response: `state`, PKCE, and issuer

The authorization response travels back to the client via the browser. You must defend against **code injection**, **login CSRF**, **AS mix-up**, and untrusted redirects.

### 7.1. `state` binds the callback to the original request

The client generates a unique unpredictable `state` per transaction and binds it to the **browser session/transaction**. When the callback arrives, it must:

1. Verify that a valid pending authorization transaction exists.
2. Compare `state` from the response against the `state` stored for that exact transaction.
3. Reject missing/wrong/reused `state`; never create a session from a "valid-looking" code lacking an originating request.
4. Mark the transaction consumed once processed.

Do not place access tokens, refresh tokens, passwords, or session secrets in `state`. If a return URL is needed, store it server-side or check an allowlist/format so the callback does not become an open redirect.

### 7.2. PKCE protects the code exchange

```text
code_verifier  = high-entropy random string per RFC 7636
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
method         = S256

Authorization request: send code_challenge, DO NOT send code_verifier.
Token request:         send code_verifier, AS recomputes challenge and compares.
```

If an attacker steals only the authorization code without the verifier, they **should not be able to exchange the code for tokens**. PKCE does not replace `state`/issuer/redirect validation and does not protect bearer tokens **after issuance** from XSS.

### 7.3. Preventing code injection and login CSRF

- `state` must bind to a browser transaction, not an app-wide constant.
- Both AS and client enforce PKCE and client/redirect URI binding.
- AS validates registered redirect URIs and forbids arbitrary wildcards/open redirects.
- Client completes callback validation/code exchange and **ID Token verification if OIDC login** before creating a session.
- If the client uses multiple AS/OPs, bind the **expected issuer** to the transaction; RFC 9207 or profile-appropriate mix-up protections help verify the issuer in the authorization response.
- Never trust an unverified self-declared `iss` or endpoint URL to pick an arbitrary JWKS/token endpoint.

### 7.4. Authorization code in query is not an access token in query

```http
HTTP/1.1 302 Found
Location: https://portal.example.com/callback?code=<one-time-code>&state=<original-state>
Cache-Control: no-store
```

`code` is designed by the protocol as a **short-lived, single-use credential for exchanging tokens at the AS**. It remains sensitive: do not log codes, do not copy callback queries into external redirects, and apply proper referrer policies and URL redaction. Access/refresh tokens must never be put in URL query parameters to call APIs, and fragments are not a safe solution against XSS either.

## 8. Token endpoint: verifying the transaction before issuing tokens

Upon receiving the authorization code, the client must **exchange it for tokens per protocol**, rather than sending the code directly to an API. Example for confidential BFF `portal-bff`:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <encoded-registered-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&code_verifier=<original-code-verifier>
```

This is an illustrative request. A **public client** does not embed a `client_secret` in an SPA/native app; it sends `client_id`, `code_verifier`, and parameters per profile/registration. **Client authentication** at the token endpoint proves the confidential client's identity, **not user authentication**.

### 8.1. AS-side checklist before issuing tokens

1. **Code exists, is unexpired, and unused**; the token endpoint must prevent two parallel requests from both redeeming the code successfully.
2. **Code belongs to the right client** and the redirect URI attached to the authorization request.
3. **PKCE matches:** `code_verifier` produces a challenge matching the stored `code_challenge`; never skip PKCE if a client omits it.
4. **Valid client authentication** when required by registration; never treat a self-declared `client_id` as a shared secret.
5. **Grant/consent still valid**; scopes and resources were approved, never letting the client add permissions in the token request.
6. **Tokens created for their exact purpose:** JWT or opaque access token carrying issuer/audience/scope/expiry, ID Token if using OIDC, refresh token if grant/policy permits.
7. **Atomically consume the code once**, recording appropriate issuance metadata/audit without logging raw credentials.
8. **Secure response:** use HTTPS, `Cache-Control: no-store`, never return tokens in URLs or log response bodies.

```mermaid
flowchart TD
    A["POST /token<br/>code + verifier"] --> B{"Code unexpired,<br/>unused?"}
    B -- No --> X["Reject invalid_grant"]
    B -- Yes --> C{"Right client,<br/>redirect, and PKCE?"}
    C -- No --> X
    C -- Yes --> D{"Client auth if needed,<br/>grant/policy still valid?"}
    D -- No --> Y["Appropriate OAuth error"]
    D -- Yes --> E["Atomically consume code<br/>and issue tokens"]
    E --> F["AT with matching audience/scope;<br/>ID Token/RT if eligible"]
```

**Successful login at the AS does not guarantee the token request will succeed.** If the authorization code expired, was reused, had a mismatched redirect URI, failed PKCE, or failed client authentication, the AS must still reject it.

### 8.2. Errors at the token endpoint

| Scenario | Common OAuth error | Key insight |
| --- | --- | --- |
| Wrong, expired, or already-used code; wrong client/redirect binding. | `invalid_grant` | No valid authorization grant to exchange. |
| Confidential client authentication failed. | `invalid_client` | Client identity not established per registered method. |
| Client not permitted to use this grant type. | `unauthorized_client` | Valid grant type but disallowed for this specific client. |
| Request missing/malformed parameters. | `invalid_request` | Structural or precondition error in request. |
| AS does not support the grant type. | `unsupported_grant_type` | Grant type unsupported by AS. |

Specific error codes follow RFC 6749, PKCE, and the deployment profile; never leak authorization codes, verifiers, session secrets, or unnecessary internal details in error messages.

## 9. Public clients, confidential clients, and BFFs

**User authentication at the AS** is a shared principle, but **who holds codes, tokens, and client credentials** depends on architecture.

| Architecture | Typical client type | Key protections |
| --- | --- | --- |
| **Browser-only SPA** | Public client. | Authorization Code + PKCE, `state`, XSS defense, relatively safe token storage, narrow TTL/scopes. |
| **Native/mobile/desktop** | Typical public client. | External user-agent, PKCE, appropriate redirect mechanism, platform secure storage. |
| **Server-side web app** | Confidential client if registered/authenticated appropriately at AS. | Server-side client credentials, callback/session, token vault. |
| **SPA + BFF** | **BFF** is the confidential OAuth client; browser is no place for shared secrets. | Tokens stay server-side; browser uses session, defend against XSS/CSRF and backend compromise. |

### 9.1. Browser-only SPA

An SPA can initiate redirects, receive authorization codes, check `state`, and exchange codes at the AS token endpoint if CORS/registration and profile permit. PKCE is necessary, yet:

- `localStorage`, `sessionStorage`, and IndexedDB are all readable by same-origin JavaScript; XSS can steal bearer tokens.
- Keeping access tokens only in memory reduces persistence, **but does not stop active XSS from using the token**.
- If a public client is issued a refresh token, the AS needs rotation or sender-constraining per OAuth Security BCP (RFC 9700) and suitable policy.
- An SPA does not become confidential by hardcoding `client_secret` in the bundle or minified code.

### 9.2. BFF keeps tokens server-side

In the **Backend for Frontend** model, the browser never needs to receive access/refresh tokens:

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant B as BFF (confidential)
    participant AS as AS / OIDC OP
    participant V as Server Token Vault
    participant RS as Orders API
    U->>B: GET /login
    B-->>U: Redirect /authorize + state/PKCE
    U->>AS: Auth/SSO, consent per policy
    AS-->>U: Redirect callback with code + state
    U->>B: GET /callback?code=...&state=...
    B->>B: Validate transaction + state/issuer
    B->>AS: POST /token + code + verifier + client auth
    AS-->>B: AT / ID Token / RT if granted
    B->>B: Verify ID Token if OIDC login
    B->>V: Store AT/RT + grant metadata
    B-->>U: Set-Cookie session (Secure, HttpOnly)
    U->>B: GET /bff/orders, session cookie
    B->>RS: Bearer AT with matching audience server-to-server
    RS-->>B: Permitted data
    B-->>U: JSON without AT/RT
```

**Benefit:** XSS in the browser cannot simply read a raw refresh token from `localStorage` because tokens never enter the JS runtime. **Limitation:** an XSS script can still call the BFF using the active session and read same-origin responses; you must still enforce CSRF checks, prevent session fixation/hijacking, enforce Origin policies, prevent XSS, and enforce API object authorization.

### 9.3. Native apps and external user-agents

Per RFC 8252, native apps should use an **external user-agent** (the system browser or OS-supported authentication tab) rather than an embedded webview fully controlled by the app.

- Authorization Code + PKCE; platform-appropriate redirect URI: claimed HTTPS/app links, loopback URI, or custom scheme per profile.
- Prevent other apps from hijacking callbacks; state/PKCE/issuer binding must be enforced.
- Never embed shared client secrets in APK/IPA/Desktop bundles; use platform-appropriate secure storage for tokens.
- OIDC clients verify ID Token/subject and session policy when used for sign-in.

## 10. Threat model at the authorization endpoint

| Risk | Scenario | Mitigation |
| --- | --- | --- |
| **Phishing** | User is directed to a fake OP website to enter password. | Use only trusted issuer/domains, protect redirects, phishing-resistant MFA/passkeys, and organizational controls. |
| **ROPC / client collects password** | Client collects username/password and POSTs `grant_type=password`. | Eliminate password grant; use AS-controlled login via Authorization Code. |
| **Authorization/login CSRF** | Victim browser receives a callback initiated by attacker. | Session-bound `state`, PKCE, strict callback handling. |
| **Code injection/substitution** | Code from another transaction is injected into callback. | PKCE, single-use code, client/redirect/state binding. |
| **AS mix-up** | Multi-AS client sends code or accepts response from wrong issuer. | RFC 9207 or profile-appropriate mix-up defenses, endpoint/issuer allowlist. |
| **Open redirect** | `redirect_uri` or `next` sends code to arbitrary host. | Exact redirect matching, prohibit open redirects on callbacks. |
| **Session fixation** | User continues using a session ID planted by attacker before login. | Rotate session ID upon login/privilege elevation, cookie scoping, and server-side state. |
| **Stale SSO** | Old AS session is reused for a high-assurance operation. | `max_age`/`auth_time`, `acr`, and step-up policy. |
| **Account confusion** | Client expects user B, AS session is user A. | Verify ID Token subject, account-binding, and account selection per policy. |
| **Consent phishing/scope escalation** | Client requests `orders:admin` to perform read action. | AS restricts scope, resource, consent/policy; RS enforces permissions. |
| **Code/token leaked via URL/log** | Callback recorded in APM or untrusted redirect. | Redact code/query, restrict referrer, keep raw AT/RT out of URLs/logs. |
| **Cross-token confusion** | API accepts ID Token or client assertion as access token. | Token type and audience validators per profile. |
| **Weak JWT/opaque validation** | RS checks only signature or `active=true` and skips `aud`. | Verify issuer/audience/scope/expiry and resource policy. |
| **Refresh token replay** | Copied RT is reused or used on another client. | Rotation/reuse detection, client binding, sender-constraining when supported. |

Never trust `login_hint=user@example.com`, an email in a query string, or a self-declared `client_id` as proof of an authenticated identity.

## 11. Returning errors safely from the authorization endpoint

Not every request to the authorization endpoint yields a code. The AS may prompt for login, prompt for consent, or reject per policy.

### 11.1. Authorization error responses

If the redirect URI is verified and permitted to receive responses for the client, the AS may return an error with the original `state`:

```http
HTTP/1.1 302 Found
Location: https://portal.example.com/callback?error=access_denied&state=<original-state>
Cache-Control: no-store
```

| Scenario | Common OAuth error | Notes |
| --- | --- | --- |
| User denies authorization/consent. | `access_denied` | Do not issue code/token. |
| Unsupported response type. | `unsupported_response_type` | Request does not match supported flow. |
| Invalid scope. | `invalid_scope` | Do not self-grant scopes by mutating request. |
| Malformed authorization request. | `invalid_request` | Do not echo sensitive contents. |
| Temporary AS failure. | `server_error` / `temporarily_unavailable` | Return protocol error without exposing stack traces. |

**If the redirect URI is wrong or unregistered, the AS must never redirect errors to an arbitrary request-supplied URI**, as this could become an open redirect or leak codes.

### 11.2. OIDC `prompt=none`

An OIDC client may request non-interactive resolution of authentication/authorization:

```text
GET /authorize?...&scope=openid&prompt=none
```

If the OP cannot complete without user interaction, it may return OIDC errors such as:

- `login_required`: user needs to log in / re-authenticate.
- `consent_required`: consent step is needed.
- `interaction_required`: additional interaction is needed.
- `account_selection_required`: user needs to pick an account.

These are **signals about required interaction**, not necessarily meaning a wrong password or nonexistent user. The client should not retry `prompt=none` infinitely or fall back to ROPC to bypass the login screen.

### 11.3. Separating public responses from internal audit logs

Never expose passwords, OTPs, secrets, raw authorization codes, code verifiers, AT/RT, session cookies, full ID Tokens, stack traces, personal claims, or sensitive policy details in public error responses.

Internal audit logs may record `AUTHENTICATION_COMPLETED`, `AUTHORIZATION_DENIED`, `CODE_ISSUED`, `CODE_EXCHANGED`, correlation IDs, verified client IDs, and protected subject references. Never treat an unverified request-supplied user ID or email as a proven identity.

## 12. Pseudocode: client and AS responsibilities

The two snippets below illustrate only the **control sequence**, not production Java/Spring Security code to copy as-is. Use a vetted OAuth/OIDC SDK instead of hand-rolling the protocol in production.

### 12.1. Callback handler in an OIDC BFF

```java
void handleOidcCallback(HttpRequest request) {
    PendingAuthorization tx = pendingStore.forBrowserSession(request);
    requireNotExpiredAndUnused(tx);

    // Callback must tie back to a genuine client-initiated request.
    requireEqual(tx.state(), request.query("state"));
    requireExpectedTrustedIssuer(tx.expectedIssuer(), request);

    if (request.query("error") != null) {
        pendingStore.consume(tx);
        throw safePublicAuthorizationError(request.query("error"));
    }

    String code = requireNonEmpty(request.query("code"));
    TokenResponse tokens = oauthClient.exchangeCode(
        tx.expectedTokenEndpoint(),
        code,
        tx.redirectUri(),
        tx.codeVerifier(),
        tx.confidentialClientAuthIfRequired()
    );

    // Only for OIDC login: verify with trusted keys/issuer/nonce.
    VerifiedIdToken idToken = oidcVerifier.verify(
        tokens.idToken(),
        tx.expectedIssuer(),
        tx.clientId(),
        tx.oidcNonce(),
        tx.requiredAuthPolicy()
    );

    pendingStore.consume(tx);
    Session session = sessionStore.createWithFreshId(idToken.subject());
    tokenVault.store(session.id(), tokens); // Never expose raw AT/RT to JS.
    sendProtectedSessionCookie(session.id());
}
```

Note: `expectedIssuer` must come from **the trusted transaction/configuration**, never trusting an arbitrary `iss` URL in the callback. If the client uses **OAuth authorization only** without OIDC login, an ID Token is not required; the application must not arbitrarily infer user identity from an access token. Consuming the transaction, creating the session, and storing tokens need atomicity or safe error handling to prevent callback replay and session fixation.

### 12.2. Authorization Server handling `/authorize`

```java
AuthorizationOutcome authorize(AuthorizationRequest req, BrowserSession browser) {
    RegisteredClient client = registry.requireClient(req.clientId());
    validateRedirectAndResponseType(client, req);
    validatePkceChallengeAndRequestedResources(client, req);

    // May reuse SSO session or require interactive login/step-up.
    AuthenticatedUser user = authenticationService
        .requireAppropriateAuthentication(browser, req.oidcRequirements());

    AuthorizationDecision decision = authorizationPolicy.authorize(
        user, client, req.requestedScopes(), req.requestedResources()
    );

    if (!decision.allowed()) {
        return safeAuthorizationError(decision);
    }

    OneTimeAuthorizationCode code = codeStore.createAtomic(
        user, client, req, decision
    );
    return redirectWithCodeAndOriginalState(
        client.registeredRedirectUri(req), code, req.state()
    );
}
```

The AS does not need to prompt for a password on every request; `requireAppropriateAuthentication` can reuse a valid session or demand reauthentication. **Issue the code only after both authentication and authorization succeed**. PKCE validation at the authorization stage and during code exchange must be consistent; secrets, codes, and tokens must never enter logs.

## 13. Practical scenarios: Login, SSO, and step-up

Sample system:

```text
AS/OP:                 https://identity.example.com
OIDC Client:           portal-bff
Orders API audience:   api://orders
Billing API audience:  api://billing
Scopes:                orders:read, orders:write, billing:approve
Flow:                  authorization_code + PKCE
```

### 13.1. User opens Portal for the first time

The client generates `state` and `code_verifier`/challenge, then redirects. The AS has no session and prompts the user to authenticate per policy, potentially via passkey/MFA. Once consent/authorization is valid, the AS returns a code; the BFF exchanges the code, verifies the ID Token if OIDC, creates an application session, and uses an access token with `aud=api://orders` to view Orders.

**Portal never receives the user's password or OTP.**

### 13.2. User already has an SSO session

The AS may issue a code without displaying a login UI because the session remains valid. The client **must not** assume "MFA was just completed" simply because a fresh code arrived. If freshness is required, use OIDC `max_age`/`auth_time` and corresponding policies.

### 13.3. User approves a sensitive invoice

The application can request step-up at the AS with strong assurance and verify the result per profile. **Strong authentication does not mean permission to approve every invoice**: the Billing API must still verify an access token with `aud=api://billing`, `billing:approve`, and owner/tenant/object policies.

### 13.4. Login is cancelled or an old callback arrives

The user cancels consent or closes the tab. The client must expire the pending authorization transaction, reject old codes, avoid creating a "half-logged-in" privileged session, and never fall back to `grant_type=password` to force login.

## 14. Security testing checklist

| Scenario | Expected outcome |
| --- | --- |
| No AS session, valid Authorization Code + PKCE request. | AS requires login/IdP per policy; never issues code before authentication/authorization completes. |
| AS has a valid SSO session. | May reuse session per policy; client does not assume authentication just occurred. |
| Session older than `max_age` requirement. | OP requires sufficiently fresh authentication or appropriate error; client checks verified `auth_time`. |
| Client sends `prompt=login`. | OP handles reauthentication per OIDC; not treated as proof of MFA without verification. |
| `prompt=none` when login/consent is needed. | OP returns `login_required`/`consent_required`/`interaction_required` appropriately; never issues code against policy. |
| User denies consent. | No code issued; returns `access_denied` via valid redirect when permitted. |
| Unregistered Redirect URI. | AS rejects without redirecting to arbitrary URI. |
| Callback missing `state` or wrong session. | Client rejects; does not create user session. |
| Code from transaction A injected into callback B. | Blocked by state, PKCE, client/redirect binding, and issuer check. |
| Used or expired authorization code. | Token endpoint rejects `invalid_grant`. |
| Wrong `code_verifier`. | AS rejects token issuance per PKCE. |
| Confidential client sends wrong secret at exchange. | AS rejects client authentication; issues no AT/RT. |
| SPA attempts to use hardcoded shared secret. | Design check detects misclassification; switch to public client flow. |
| OIDC ID Token `aud` belongs to another client. | Client verifier rejects; no session created. |
| OIDC ID Token `nonce` mismatches transaction. | Client verifier rejects per profile. |
| Multi-AS client receives wrong issuer in response. | Mix-up blocked; code not sent to wrong token endpoint. |
| User logs in successfully yet requests unauthorized `orders:admin`. | AS denies/narrows scope per policy; RS does not self-grant admin. |
| AT for Orders sent to Billing. | Billing rejects due to wrong audience even with valid issuer/signature. |
| ID Token/refresh token used to call Orders API. | Resource Server rejects wrong token purpose. |
| Script leaks callback query or browser stores code in telemetry. | Test fails; fix URL/log redaction, CSP, and app code. |
| Token endpoint/logs record `code_verifier` or token response. | Test fails; mask/allowlist telemetry from the earliest layer. |
| User authenticates via passkey/MFA. | AS decides per policy; OAuth client never collects password or MFA secrets. |
| Token has sufficient scope but order belongs to another tenant. | RS denies object authorization without leaking data. |
| BFF logout only clears cookie while refresh family stays active. | Must address revocation/session cleanup per requirements; never assume old JWTs are invalidated. |

### Self-check questions

1. Does "user authentication at the authorization endpoint" mean the user sends their password to the client's `GET /authorize`?
2. Why can the AS issue a code without showing a login UI a second time?
3. How do `state`, PKCE, and OIDC `nonce` differ?
4. If a user authenticated at the AS, are they granted every scope?
5. What does the token endpoint check before exchanging a code?
6. Is an OAuth access token sufficient on its own for a client to prove a user logged in like an OIDC ID Token?
7. Does `prompt=login` prove MFA on its own? Where is authentication freshness checked?
8. Does an SPA with `client_secret` in JavaScript become a confidential client?
9. How do an AS session cookie and a BFF session cookie differ?
10. Does a code in a callback query still need protection even though it is not an access token?
11. If a user already logged in via OIDC, why does the RS still check `aud`, `scope`, and owner/tenant?
12. What risk arises in a multi-AS system if the client does not verify the authorization response issuer?

**Answer hints:**

1. No. The AS orchestrates authentication in its login UI/IdP/SSO; the OAuth client never collects passwords.
2. Because the AS can reuse an SSO session that still has valid lifetime and assurance.
3. `state` binds the authorization response to the request, PKCE binds the code exchange, and `nonce` binds the ID Token to the authentication request per profile.
4. No. The AS checks policy, client registration, scope/resource, and consent.
5. Single-use/unexpired code, client and redirect binding, PKCE, client auth when needed, and grant state.
6. No. OAuth is primarily authorization; an OIDC ID Token is verified by the client for identity authentication per profile.
7. No. Check verified `auth_time`, `acr`/`amr`, and OP policy.
8. No. Secrets inside public clients can be extracted.
9. The AS session is authentication state at the OP; the BFF session is created after callback and token/ID Token validation.
10. Yes. A code is a single-use credential that can still be stolen prior to exchange; never log or leak via referrer.
11. Authentication does not grant permission to call every API or read every record.
12. AS mix-up/cross-issuer confusion can cause the client to exchange a code at the wrong endpoint or accept mismatched results.

## 15. Implementation checklist

- [ ] Client initiates Authorization Code via redirect to a **trusted configured AS/OP**; never directly collects user passwords to obtain tokens.
- [ ] Request uses `response_type=code`, registered redirect, random `state`, and **PKCE `S256`**.
- [ ] AS authenticates users within its own boundary using SSO/passkey/MFA/federation per policy; never treats every authorization as a fresh login.
- [ ] AS separates authentication, consent/authorization, client registration, scope/resource, and token issuance.
- [ ] Client stores and matches transaction, `state`, and expected issuer, defending against code injection, login CSRF, and AS mix-up.
- [ ] AS strictly validates redirect URIs with no open redirects; never sends codes/errors to attacker-chosen URLs.
- [ ] Token endpoint validates single-use code, TTL, client/redirect/PKCE, client auth if required, and grant.
- [ ] OIDC client verifies ID Token: issuer, client audience, signature, `exp`, `nonce` when requested, and `auth_time`/assurance per policy.
- [ ] Never use ID Tokens, refresh tokens, client assertions, or authorization codes in place of OAuth access tokens at an RS.
- [ ] RS verifies JWT or introspects opaque tokens for `iss`, `aud`, timestamps, token type, `scope`, and object-level permissions.
- [ ] For public SPA clients, apply XSS/token storage protections, refresh rotation or sender-constraining; never hardcode shared secrets.
- [ ] For BFFs, browser keeps suitable session cookie while tokens stay on the server; defend against CSRF/XSS/session fixation and protect the token vault.
- [ ] Never log raw authorization codes, verifiers, AT/RT, passwords, OTPs, session cookies, or client secrets in URLs/tracing/analytics.
- [ ] When reauthentication/step-up is needed, use `prompt`, `max_age`, and `acr` per OIDC and **verify the result**, never inferring MFA from PKCE.
- [ ] Handle authorization errors, `prompt=none`, and error callbacks per protocol; never fall back to ROPC.
- [ ] Logout/revoke refresh families/sessions per policy, accounting for still-valid JWT access tokens at the RS.
- [ ] Test fresh login, SSO sessions, consent denied, wrong state, code replay, wrong verifier/redirect/issuer/audience, and cross-tenant access.

## Foundational references

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** authorization endpoint, Authorization Code grant, token endpoint, roles, and OAuth errors.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** `code_verifier`, `code_challenge`, `S256`, and code exchange binding.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** PKCE, anti-CSRF/mix-up, deprecation of ROPC, refresh token protection.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** issuer in authorization responses to mitigate AS mix-up.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** selecting target Resource Servers when supported by the AS.
- **RFC 8252 — OAuth 2.0 for Native Apps:** external user-agent and native client redirect URIs.
- **RFC 7519 / RFC 9068:** JWT and JWT Profile for OAuth 2.0 Access Tokens, issuer/audience/time/token type.
- **RFC 7662 / RFC 7009:** Token Introspection and Token Revocation.
- **RFC 9449 / RFC 8705:** DPoP and mTLS sender-constrained tokens when supported by the system.
- **OpenID Connect Core 1.0:** OIDC Authorization Code, ID Token, `nonce`, `prompt`, `max_age`, `auth_time`, `acr`, `amr`.
- **OpenID Connect Discovery 1.0:** trusted issuer and OP metadata/configuration.
- **OWASP OAuth 2.0 Cheat Sheet / Browser-Based Apps guidance:** login CSRF prevention, redirect protection, BFF, session, and token storage.

**Remember:** In the **Authorization Code flow**, **the AS/IdP is responsible for authenticating the user** or reusing an eligible SSO session; the OAuth client **does not need and must not know the password**. The AS issues a code only after evaluating **authentication, client request, consent, and policy**. The client verifies `state`/issuer and exchanges the code with **PKCE** at the token endpoint; an OIDC client verifies the **ID Token** if login identity is needed. The Resource Server must still verify an **access token with the right issuer, audience, timestamps, token type, scope, and per-resource permissions**: successful user login **does not automatically grant** access to every API.
