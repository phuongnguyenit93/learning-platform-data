# Authorization Endpoint

## Learning Objectives

After this lesson, you will be able to:

- Explain where the OAuth 2.0/OIDC **authorization endpoint** sits, who accesses it, and why it coordinates user authentication, consent collection, and **authorization code** issuance rather than serving as the place where Resource Servers validate access tokens.
- Distinguish **authorization endpoint**, **token endpoint**, **resource endpoint**, **revocation endpoint**, **introspection endpoint**, **JWKS**, and the **OIDC UserInfo endpoint**.
- Analyze the **Authorization Code + PKCE** flow from when the client builds the authorization request until the AS verifies the user/consent and redirects back to the client with a code.
- Design validation for **`client_id`, `response_type`, `redirect_uri`, `scope`, `state`, `code_challenge`, `code_challenge_method`, `resource`**, and OIDC parameters such as **`nonce`, `prompt`, `max_age`** per policy.
- Understand defenses against **redirect URI manipulation, open redirects, authorization code interception/injection, CSRF, login CSRF, OAuth mix-up, consent phishing, scope escalation, and token leakage**.
- Explain why an **authorization code** is short-lived, one-time, and bound to client, redirect URI, PKCE challenge, and authorization context; never use a code as an access token.
- Compare **front-channel browser redirects** with **back-channel token exchanges**, and identify where data can leak via URLs, referrers, logs, browser history, or third-party scripts.
- Understand the role of **OpenID Connect**, `state`, and `nonce`, as well as advanced measures such as **Pushed Authorization Requests (PAR)** and **JWT-Secured Authorization Requests (JAR)** when required by profile.
- Design pseudocode, Java/Spring examples, and negative tests for a token-security system's authorization endpoint.
- Build production checklists, telemetry, and incident playbooks for an Authorization Server.

## 1. What Is the Authorization Endpoint?

In OAuth 2.0, the **authorization endpoint** is the **Authorization Server (AS)** endpoint used to receive authorization requests from an OAuth client **via the resource owner's user-agent**, typically a browser.

A client wishing to access Orders API on a user's behalf sends the browser to the AS's authorization endpoint. The AS determines which client is requesting, which scopes are requested, which resource will receive the access token, whether the user is authenticated, and whether policy permits granting access.

When conditions are satisfied and **`response_type=code`**, the AS redirects the browser back to the registered redirect URI with a **short-lived authorization code**. The client then exchanges the code at the **token endpoint**, typically alongside a **PKCE `code_verifier`** and client authentication when appropriate, to receive an access token and potentially a refresh token or OIDC ID token.

**The authorization endpoint must not be treated as the place to return Bearer access tokens directly to a frontend in modern Authorization Code flows.**

### Example Endpoints in a System

~~~text
Authorization Server:
    https://identity.example.test/oauth2/authorize
    https://identity.example.test/oauth2/token
    https://identity.example.test/oauth2/revoke
    https://identity.example.test/oauth2/introspect
    https://identity.example.test/.well-known/jwks.json

Resource Server:
    https://orders.example.test/api/orders

OAuth Client:
    https://dashboard.example.test/oauth/callback
~~~

The URLs above are **examples**, not mandatory paths across all products. The AS publishes metadata/discovery per applicable standards/profiles; clients should not construct an arbitrary URL from a product name and assume it is a trusted authorization endpoint.

### One-Sentence Distinction

> **The authorization endpoint decides and records authorization approval; the token endpoint handles exchanging proof/grants for tokens; the Resource Server validates and enforces token permissions on resources.**

## 2. OAuth Roles and Trust Boundaries

OAuth 2.0 distinguishes four key roles:

| Role | Responsibility | Key Trust Boundary |
| --- | --- | --- |
| **Resource Owner** | Entity capable of granting permission to a client within permitted limits. Usually the end user. | Cannot grant permissions exceeding their own entitlements/policy. |
| **OAuth Client** | Application requesting permissions, initiating authorization requests, and receiving callbacks/codes. | Parameters sent by the client are **requests**, not granted permissions. |
| **Authorization Server (AS)** | Authenticates users, checks clients, authorization, consent/grants; issues authorization codes and tokens at appropriate endpoints. | Must maintain trusted grant state and never issue codes/tokens based on arbitrary input. |
| **Resource Server (RS)** | Receives access tokens intended for it and enforces issuer, audience, scope, permission, and tenant/resource checks. | Never turns a valid access token into unrestricted access across all APIs/objects. |

In OIDC, the **OpenID Provider (OP)** typically plays the AS role, while the **Relying Party (RP)** plays the client role to verify authentication and read identity information from ID tokens/UserInfo.

~~~mermaid
flowchart LR
    U["Resource Owner / Browser"] -->|"Log in, consent"| AS["Authorization Server\nAuthorization Endpoint"]
    C["OAuth Client / RP"] -->|"Build authorization request"| U
    AS -->|"Redirect code + state"| U
    U -->|"Callback code"| C
    C -->|"POST code + verifier"| T["AS Token Endpoint"]
    T -->|"Access token / ID token / RT when eligible"| C
    C -->|"AT"| R["Resource Server"]
~~~

The **front channel** passes through the browser, where URLs and UI can be observed or manipulated. The **back channel** is direct client↔token-endpoint communication that can add client authentication, TLS, and PKCE proof. These two security boundaries cannot substitute for one another.

### Parties Never Trusted Automatically

- Browsers may carry tampered URLs, malicious extensions, or stale sessions.
- Clients may request scopes/resources outside registration.
- `redirect_uri` in a request is **untrusted input**, not a destination where the AS blindly sends codes.
- A logged-in user does not mean every client request is authorized.
- A callback containing a code does not prove the response came from the AS the client intended to use.
- Resource Servers must check tokens issued by the **exact issuer** for the **exact audience**, rather than relying on the user previously seeing a consent screen.

## 3. Distinguishing Related Endpoints

| Endpoint | Typical Caller | Main Inputs | Outcome / Characteristics |
| --- | --- | --- | --- |
| **Authorization endpoint** | Browser/user-agent navigated by client. | `response_type`, `client_id`, `redirect_uri`, `scope`, `state`, PKCE, OIDC params. | Redirects with code or error per contract; includes login/consent interaction. |
| **Token endpoint** | OAuth client, typically via back channel. | `grant_type=authorization_code`, `code`, `redirect_uri`, `code_verifier`, client auth when needed. | Returns AT and optionally ID token/RT per flow/profile. |
| **Resource endpoint** | Client holding AT. | `Authorization` Bearer/DPoP token, resource request. | Permitted data/actions per RS policy. |
| **Revocation endpoint** | Authorized client, per profile. | Token to revoke, client context. | Processes token/grant revocation per RFC 7009. |
| **Introspection endpoint** | RS/authorized caller. | Token + caller authentication. | Returns `active`, `scope`, `aud`... per RFC 7662. |
| **JWKS endpoint** | Verifiers and clients needing trusted public keys. | Fetch JWKS from trusted issuer metadata. | Public verification keys; contains no private signing keys. |
| **UserInfo endpoint** | OIDC RP/client with appropriate access token. | Access token for UserInfo. | User claims per OIDC; not an authorization code itself. |

### Avoid Two Common Confusions

**Confusion 1:** Client sends a refresh token to the authorization endpoint to get a new AT. Wrong: the refresh token grant belongs to the **token endpoint**, not the browser authorization endpoint.

**Confusion 2:** Orders API sends a Bearer token to the authorization endpoint to ask if it is active. Wrong: the RS must verify JWTs per profile or use **introspection** if supported by the architecture; the authorization endpoint is not a token-validation oracle.

## 4. End-to-End Authorization Code Flow With PKCE

Example system:

- **AS/OP:** `identity.example.test`.
- **Client:** `dashboard-web`.
- **RS:** Orders API.
- **Registered Redirect URI:** `https://dashboard.example.test/oauth/callback`.
- **Required permission:** `orders:read`.
- **Goal:** user logs in and authorizes dashboard to read orders belonging to their permissions.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as Dashboard Client
    participant AS as AS Authorization Endpoint
    participant ST as AS Code/Grant Store
    participant T as AS Token Endpoint
    participant RS as Orders API

    B->>C: Open dashboard
    C->>C: Generate state + PKCE verifier/challenge, save transaction
    C-->>B: 302 to AS /authorize
    B->>AS: GET /authorize?response_type=code...
    AS->>AS: Validate client, redirect URI, scope, resource, PKCE
    AS->>B: Show login if needed
    B->>AS: Authenticate per AS policy
    AS->>B: Show consent if needed
    B->>AS: Approve / deny
    AS->>ST: Persist one-time code, client, redirect, challenge, grant
    ST-->>AS: Authorization code
    AS-->>B: 302 Location: registered callback?code=...&state=...
    B->>C: GET callback with code + state
    C->>C: Check state + expected issuer/transaction
    C->>T: POST grant_type=authorization_code + code + verifier
    T->>ST: Atomic redeem code, check client/redirect/PKCE
    ST-->>T: Granted scopes and principal context
    T-->>C: Access token; ID token/RT when permitted by profile
    C->>RS: GET /api/orders with AT
    RS-->>C: Permitted data only
~~~

**The code arrow in the browser redirect is not proof that the user received an access token in the browser.** The code is a short-lived artifact for the **client to exchange for tokens under strict bindings** at the token endpoint.

### Four Independent Protections

1. **Redirect URI binding:** codes are never sent to an attacker-supplied destination.
2. **State / issuer binding:** the client knows which request/AS a callback belongs to, preventing CSRF/code injection/mix-up.
3. **PKCE:** an attacker who intercepts only the code cannot exchange it without the verifier.
4. **One-time code redemption:** a code cannot be exchanged multiple times even if the verifier/credentials are re-submitted.

With only one or two of these controls, the remaining vulnerabilities can still be exploited.

## 5. Structure of an Authorization Request

An OAuth 2.0 Authorization Code request with PKCE looks like:

~~~http
GET /oauth2/authorize?response_type=code&client_id=dashboard-web&redirect_uri=https%3A%2F%2Fdashboard.example.test%2Foauth%2Fcallback&scope=orders%3Aread&state=EXAMPLE_RANDOM_STATE&code_challenge=EXAMPLE_S256_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: identity.example.test
Accept: text/html
~~~

`EXAMPLE_...` values are illustrative only; real implementations require random, properly formatted, high-entropy values, with the challenge derived from the verifier per RFC 7636.

| Parameter | Purpose | Validation at AS / Client |
| --- | --- | --- |
| **`response_type=code`** | Requests the Authorization Code Flow. | AS allows only response types registered for the client; never auto-switches to implicit flow. |
| **`client_id`** | Identifies the OAuth client. | Must exist, be active, and match registration/grant/redirect policies. |
| **`redirect_uri`** | Callback receiving the authorization response. | Must match registered URI per standard/profile; prevent open redirects and wildcards. |
| **`scope`** | Requests permission scopes. | AS checks client registration, user/grant/consent, and resource policies. |
| **`state`** | Client correlates response with authorization transaction. | Client generates unpredictably, binds to session, verifies on callback. |
| **`code_challenge`** | PKCE challenge tied to client-held secret verifier. | AS validates syntax/method and binds to issued code. |
| **`code_challenge_method=S256`** | Indicates challenge uses SHA-256 + Base64URL. | Should require `S256` per modern practice and policy. |
| **`resource`** | Intended resource indicator when supporting RFC 8707. | AS checks allowed resources, scopes, and resulting audience. |
| **`nonce`** | OIDC correlation/replay control per profile. | RP saves per transaction, checks ID token if sent/required. |
| **`prompt`/`max_age`/`acr_values`** | OIDC requests regarding login/session/auth context when supported. | AS enforces semantics/profile; never trusts client claims that MFA occurred. |

Sensitive parameters or security constraints **must never be bypassed arbitrarily**. Applications should always obtain AS URIs from **trusted discovery/configuration**, never from an attacker-supplied `authorization_endpoint` query parameter.

### GET and Request Size

RFC 6749 requires the authorization endpoint to support HTTP **GET**, and also allows **POST**. Do not assume the endpoint accepts every HTTP method, body format, or extension parameter. For large requests, use **PAR/JAR** per profile instead of overly long URLs carrying sensitive parameters.

## 6. Authorization Response: Code, `state`, and Errors

When the AS approves an authorization code request, the browser is redirected to the verified callback:

~~~http
HTTP/1.1 302 Found
Location: https://dashboard.example.test/oauth/callback?code=EXAMPLE_AUTHORIZATION_CODE&state=EXAMPLE_RANDOM_STATE
Cache-Control: no-store
~~~

**The code is not an access token.** Dashboard must validate transaction `state` and then submit the code to the **token endpoint** with the PKCE verifier.

### When the User Denies Consent

If `client_id` and `redirect_uri` have been verified, the AS can redirect:

~~~http
HTTP/1.1 302 Found
Location: https://dashboard.example.test/oauth/callback?error=access_denied&state=EXAMPLE_RANDOM_STATE
Cache-Control: no-store
~~~

Consent denial is **a normal authorization outcome**; never convert it into granted scopes or issue a code.

### When the Redirect URI or Client Is Invalid

If `redirect_uri` does not match registration or `client_id` is invalid, **the AS must not redirect the user-agent to that URI**. Instead, the AS renders a safe local error page at the AS itself or uses a designed safe handler, avoiding sending codes/error data to an attacker destination.

This is critical: **never use an unverified `redirect_uri` as an error reporting target**.

### `state` in Success and Error Responses

When the client sent `state` and the AS returns an authorization response to a valid redirect URI, `state` must be echoed verbatim per OAuth. The client must compare it against the saved transaction and reject mismatched, missing, or replayed `state` values per policy.

**`state` returned via browser redirect is not login permission itself**; it is a transaction correlation/CSRF defense and must be protected against leakage, fixation, overwriting, or reuse.

## 7. The Authorization Endpoint Must Not Issue Bearer Tokens via URL

For new designs, **Authorization Code + PKCE** is preferable to flows passing access tokens directly through the browser front channel. OAuth 2.0 Security Best Current Practice (RFC 9700) specifies not using the **implicit grant** and patterns that leak tokens in authorization responses in new deployments per its guidance.

### Why Avoid Tokens in URL Fragments / Front Channel?

An access token in the front channel is exposed to:

- Browser scripts and extensions.
- SPA fragment/query handling or redirects.
- Browser history, navigation state, and debugging tools.
- Referrer/leakage in buggy handlers or intermediary endpoints.
- Third-party scripts sharing origin/context.
- Open redirects and redirect URI bugs.

An authorization code is also a credential and can leak via URLs/logs, yet **PKCE + client binding + one-time semantics** prevent an intercepted code alone from being exchanged for tokens.

### Never Assume PKCE Makes Public Codes Harmless

Codes must still be:

- Short-lived, random, unpredictable.
- Bound to `client_id` and `redirect_uri`/authorization context.
- Exchangeable only once.
- Handled by both client and AS as **sensitive credentials**.
- Never printed in logs/traces or forwarded to third parties.

An attacker holding both the **code and verifier**, or compromising the client callback/runtime, can bypass defenses aimed solely at code-only interception. PKCE does not substitute for client security.

## 8. PKCE: Binding the Authorization Request to Token Exchange

**Proof Key for Code Exchange** (RFC 7636) links the initial request to the party exchanging the authorization code.

The client generates a random, high-entropy **`code_verifier`**. With the **`S256`** method:

~~~text
code_challenge =
    BASE64URL-ENCODE(
        SHA256(ASCII(code_verifier))
    )
~~~

### What Travels Through the Browser?

- The authorization endpoint receives **`code_challenge`** and **`code_challenge_method=S256`**.
- The client keeps **`code_verifier`** in authorization transaction storage, never placing it in the authorization URL.
- The token endpoint receives **`code_verifier`** when the client exchanges the code.
- The AS recomputes the challenge and checks it against the value bound to the code.

### Why Require `S256`?

`S256` prevents reading the authorization request URL from revealing the verifier; sending the verifier directly or using the **`plain`** method where challenges are observable weakens interception protection. New systems should require **`S256`** per policy and current guidance.

### PKCE Must Be Bound Per Issued Code

Wrong:

~~~text
AS stores code_challenge in a global session keyed by client_id.
Two login tabs overwrite each other's challenge.
Token endpoint verifies verifier against "latest challenge".
~~~

Right:

~~~text
authorizationTransaction T1:
    code C1 -> client A, redirect URI R1,
               S256 challenge H(verifier1), granted scopes...

authorizationTransaction T2:
    code C2 -> client A, redirect URI R1,
               S256 challenge H(verifier2), granted scopes...

Redeem C1: only verifier1 succeeds.
Redeem C2: only verifier2 succeeds.
~~~

**PKCE does not automatically verify state, issuer, consent, or scope.** Each boundary requires its own check.

## 9. Redirect URI: Boundary Protecting the Authorization Code

The **Redirect URI** is the destination receiving the authorization response in the browser. If the AS lets clients supply arbitrary `redirect_uri` values, attackers can steal codes by directing the AS to an attacker-controlled domain.

### Attack Example

Legitimate client registers:

~~~text
https://dashboard.example.test/oauth/callback
~~~

Attacker alters the authorization request to:

~~~text
redirect_uri=https://attacker.example.test/receive-code
~~~

If the AS checks only `client_id` without validating `redirect_uri`, an authorization code can be delivered to the attacker. **Even though PKCE blocks exchanging an intercepted code alone, redirect URI validation remains a mandatory boundary**; never rely on a single layer of defense.

### Safe Redirect URI Validation

- For web clients, use **fully registered absolute HTTPS redirect URIs**, matched per RFC/profile rules; avoid unnecessary wildcards.
- Never use **substring**, prefix, or host suffix matching to "loosen" redirect rules.
- Reject userinfo/host confusion such as URIs crafted to look like trusted hosts.
- Never downgrade HTTPS to HTTP except where permitted by profile (e.g., certain native loopback redirect URIs per RFC 8252).
- For native apps, **loopback redirect ports** have specific exceptions that must follow the profile rather than mechanically forcing web exact string matching across every platform.
- Never accept a client's open redirect as a safe callback merely because the initial URL lies on a valid domain.
- Never let untrusted third-party hosts determine redirect URIs via arbitrary forwarded headers.
- On callback errors, the AS redirects only to **verified** URIs, never sending errors/tokens/codes to invalid URIs.

### Mistake: `startsWith`

~~~java
// WRONG: an attacker host can start with a trusted prefix.
if (requestedRedirect.startsWith(
        "https://dashboard.example.test")) {
    return true;
}
~~~

A URL like:

~~~text
https://dashboard.example.test.attacker.example.org/collect
~~~

does not belong to the trusted host despite sharing the prefix.

### Mistake: Open Redirect on the Callback Host

A redirect URI like:

~~~text
https://dashboard.example.test/redirect?next=https://attacker.example.test/
~~~

can forward authorization responses externally if `/redirect` is an **open redirector**. Even when the callback domain is valid, the client must ensure the endpoint never forwards codes/states to other hosts. The AS should restrict registered redirect URIs and review callback behavior.

### Path/Query Matching and URI Normalization

Do not invent "canonicalization" by decoding multiple times, collapsing path segments, stripping ports, or altering case outside profile rules, as this can make two distinct URIs collide. Use a well-defined URI parser and match against **registered values** per OAuth/security profile.

## 10. `state`: Protecting Correlation and Callback CSRF

**`state`** is a client-generated value linking a callback to an initiated authorization transaction. When used properly, it protects the client against CSRF.

### Secure Implementation Habits

1. Client generates an unpredictable random `state` with sufficient entropy.
2. Stores `state` in the corresponding transaction alongside **issuer, redirect URI, PKCE verifier, nonce if any, and requested purpose**.
3. Attaches `state` to the authorization request.
4. When the callback arrives, verifies `state` exists, is unused, belongs to the right browser/session, and matches the expected AS.
5. **Consumes `state` once**, never reusing it for another callback.
6. If `state` is missing/invalid/already used, rejects the callback and never sends the code to the token endpoint.

### Two Concurrent Login Tabs

~~~text
Tab A: state=A, verifier=A, expectedIssuer=AS1
Tab B: state=B, verifier=B, expectedIssuer=AS1

Callback state=A -> use verifier=A.
Callback state=B -> use verifier=B.
~~~

Wrong: storing global **`lastState`** and **`lastVerifier`**, causing Tab B to overwrite Tab A. This causes login failures and opens code-substitution or session-confusion flaws.

### `state` Is Opaque Correlation, Not an Access Token

Never place user IDs, plaintext emails, passwords, RTs, session secrets, or admin privileges inside `state`. If `state` is structured/encoded, protect it against tampering and replay; **never treat caller-supplied data inside `state` as policy authority**.

### Does PKCE Replace `state`?

PKCE binds the code to the verifier and in some profiles helps mitigate CSRF when the client is certain the AS supports/enforces PKCE. However, multi-AS systems and OIDC logins still typically require **explicit transaction correlation and issuer binding**. Using random bound `state` is easy to audit; never assume enabling PKCE eliminates all login CSRF, mix-up, and tab-correlation issues.

## 11. OAuth Mix-Up: Which AS Did the Response Come From?

A client may support multiple Authorization Servers: AS-A and AS-B. **OAuth mix-up** occurs when the client misidentifies which issuer sent a response, potentially sending codes or token requests to the wrong endpoint or accepting identities from the wrong source.

### Scenario

~~~text
Client starts authorization with AS-A.
Attacker manipulates browser/callback flow.
Client receives code yet maps transaction to AS-B.
Client sends code/credentials to wrong AS-B token endpoint.
~~~

Impact varies by architecture, potentially including **code leakage, token substitution, or login session confusion**.

### Defenses

- Client stores **`expectedIssuer`** in every authorization transaction.
- Use authorization/token endpoints strictly from **trusted AS metadata**.
- Bind **redirect URI/callback/AS identity** per profile; multi-AS clients can use distinct redirect URIs.
- When the AS includes an issuer identifier in the authorization response per **RFC 9207**, the client must match **`iss`** against the expected issuer.
- For OIDC, verify the **ID token's** issuer after token exchange; never let that replace pre-exchange mix-up prevention before sending the code to the wrong endpoint.
- Never trust a self-declared **`issuer`** query parameter without verifying against the transaction and trusted metadata.
- Protect `state`, PKCE, and transaction lookups against fixation/replay.

### Example Response With `iss`

~~~http
HTTP/1.1 302 Found
Location: https://dashboard.example.test/oauth/callback?code=EXAMPLE_CODE&state=EXAMPLE_STATE&iss=https%3A%2F%2Fidentity.example.test
~~~

**`iss` in the authorization response** is standardized by RFC 9207 when AS/client use this extension. Clients must validate it against the expected issuer rather than logging and ignoring it. Never confuse this `iss` with the verified JWT `iss` claim later on.

## 12. Authentication: User Login Is the AS/OP's Responsibility

The authorization endpoint may require the user to **log in** before the AS decides whether to grant access. OAuth 2.0 does not prescribe login methods (password, passkey, MFA, SSO), whereas OIDC defines how to express authentication outcomes in ID tokens/profiles.

### Illustrative Pipeline

~~~text
GET /authorize
    -> validate authorization request
    -> check AS login session / authentication age / risk
    -> if necessary, run login or step-up authentication
    -> resume exact pending authorization transaction
    -> evaluate consent and resource owner authority
    -> issue code or deny
~~~

**The client must never decide that a user is logged in to the AS via an arbitrary header.** Sessions and authentication context must be managed by the AS per policy.

### Authentication Differs From Authorization

A user logging in successfully **is not automatically permitted** to grant `orders:refund` to a client if the user lacks refund permission, the client is not registered for that scope, or resource policy forbids it.

A user may also **be logged into the AS yet deny consent** to a client. The proper outcome is authorization denial, not a password verification error.

### Step-Up Authentication

Sensitive scopes like `payments:approve` may require MFA, recent authentication age, or higher assurance levels.

OIDC can use **`max_age`, `prompt`, `acr_values`** when supported by profile. However, the client only **requests** an assurance level; **the AS decides and verifies** the authentication event, never accepting client-supplied "MFA=true" as fact.

### `prompt` Does Not Override Policy

- **`prompt=login`** can request re-authentication per OIDC.
- **`prompt=consent`** can request re-displaying consent.
- **`prompt=none`** requires non-interactive processing; if it cannot be satisfied, return the appropriate OIDC error—**never silently skip login/consent**.
- **`max_age`** can require recent authentication; never bypass it merely because the user has an old cookie.

## 13. Consent: Determining What Is Granted to the Client

After user authentication, the AS may present a **consent** screen so the resource owner can decide whether to grant permissions to the OAuth client.

~~~mermaid
flowchart TD
    A["Request from client"] --> B["Check client registration and redirect"]
    B --> C["Check login/session and subject"]
    C --> D{"Existing consent/grant sufficient?"}
    D -->|Yes, policy allows reuse| E["Persist authorized context and issue code"]
    D -->|Not yet| F["Display client + resource + requested scopes"]
    F --> G{"Resource owner approves?"}
    G -->|Yes, within policy| E
    G -->|No| H["access_denied to verified redirect URI"]
~~~

### Consent Cannot Expand Registration

If a client is permitted only **`orders:read`** yet sends **`orders:read orders:refund`**, even if the user clicks Allow, `refund` remains invalid. The AS must enforce the privilege ceiling from client registration, user authority, resource, and risk policies.

### Consent Screens Must Be Clear

- Display **trusted client name**, domain/identity, and publisher from verified sources.
- Describe **actions** of scopes in user-understandable language, distinguishing read, modify, approve, and refund.
- State the resource/organization being accessed when appropriate.
- Never hide sensitive scopes inside generic descriptions.
- Never coerce consent through deceptive UI design.
- Let users deny without silently issuing tokens.
- Record consent/grants by client, subject, scopes, resource, and timestamp.

### Consent and Session State Must Bind to the Same Transaction

A CSRF attacker must not be able to submit **`POST /consent/approve`** to approve another authorization request solely using the user's login cookie.

Required controls:

- CSRF protection on state-changing POST actions.
- Unpredictable internal transaction ID/nonce bound to the browser session.
- Verify the pending authorization transaction belongs to the current user and matching client/resource.
- Prevent double submission/replay and expired pending transactions.
- Accept only scopes belonging to the verified request/grant; never trust hidden inputs carrying extra scopes.

**Consent is not just an Allow button**; it is an authorization decision that must be recorded and bound to the authorization grant.

## 14. Authorization Code: Short-Lived, One-Time, Context-Bound Artifact

An authorization code should be a high-entropy credential—**unpredictable, short-lived, and redeemable only once**.

Information the AS must bind to the code record or equivalent state:

| Field / Attribute | Meaning |
| --- | --- |
| **code identity/digest** | Look up the code without logging or storing raw codes in DBs. |
| **`client_id`** | Only the associated client may exchange the code, with client auth if applicable. |
| **`redirect_uri`** | Verified callback binding; checked on redemption per protocol. |
| **`code_challenge`/method** | PKCE `S256` binding to verifier. |
| **subject/session context** | User and authentication context verified by the AS. |
| **authorized scopes** | Effectively granted scopes, not raw requested scopes. |
| **resource/audience** | Which resource the AT is intended for. |
| **nonce/OIDC context** | When OIDC profile requires embedding nonce in the ID token and checking at RP. |
| **`issued_at`/`expires_at`** | Ensures short code TTL; expired codes are rejected. |
| **`state=ACTIVE/CONSUMED/REVOKED`** | One-time redemption and audit. |
| **authorization transaction ID** | Links login, consent, code, and grant to a single source of truth. |

**A code is not a scope, role, token, or blanket proof of user permissions.** It is strictly an artifact for the client to exchange the AS-approved grant under mandatory bindings.

### Why Store a Digest?

For high-entropy random opaque codes, the AS can store a hash/HMAC lookup:

~~~text
rawCode <- CSPRNG(high entropy)
lookupDigest = HMAC_SHA256(codeLookupSecret, rawCode)
store lookupDigest + authorization context + expiry
return rawCode in browser redirect
~~~

This is an illustrative operational design, not an OAuth requirement to use HMAC over hashes. Never store raw codes in analytics/debug logs; protect the lookup secret if using HMAC.

### Never Confuse Codes With Access Tokens

Resource Servers must never accept:

~~~http
Authorization: Bearer EXAMPLE_AUTHORIZATION_CODE
~~~

Authorization codes only have meaning at the AS token endpoint to **exchange for tokens**, never to call Orders API.

## 15. Token Endpoint Re-Checks Before Code Exchange

The authorization endpoint issuing a code **is not** the final step. When the client submits the code to the token endpoint, the AS must enforce bindings and one-time semantics.

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=EXAMPLE_AUTHORIZATION_CODE&redirect_uri=https%3A%2F%2Fdashboard.example.test%2Foauth%2Fcallback&client_id=dashboard-web&code_verifier=EXAMPLE_CODE_VERIFIER
~~~

This example illustrates a **public client**. Confidential clients require **client authentication** per registration and token endpoint security. Never place client secrets in URLs or front-channel authorization requests.

### What the Token Endpoint Must Verify

1. Token endpoint belongs to the trusted AS issuer.
2. `grant_type` is supported/permitted for the client.
3. Client is identified, and **authenticated** if of a type requiring client auth.
4. Code was issued by the AS, is unused, and unexpired.
5. Code belongs to the current `client_id`.
6. `redirect_uri` matches the code/authorization request context as required.
7. PKCE verifier matches the code's stored challenge and method.
8. Authorization grant has not been revoked; scopes/resources remain permitted by policy.
9. Code is **atomically consumed**, never exchangeable twice.
10. AT/ID token/RT are issued for the exact client, issuer, scopes, audience, TTL, and profile.

### Never Let Scopes Inflate at the Token Endpoint

If the authorization code record allows only **`orders:read`** yet the client adds `scope=orders:approve` during redemption, the AS must not mint an AT with `approve` merely because the parameter appeared. The source of truth is the **persisted authorized grant**, not a fresh scope string.

## 16. One-Time Code Redemption and Race Conditions

Two requests can submit the same code nearly simultaneously:

~~~text
Request A: reads code ACTIVE
Request B: reads code ACTIVE
A issues AT1
B issues AT2
A marks code CONSUMED
B marks code CONSUMED
~~~

Without atomic state transitions, one code can yield multiple tokens.

### Approach

~~~sql
-- PostgreSQL-like example, simplified to convey atomic consume.
UPDATE authorization_codes
SET state = 'CONSUMED',
    consumed_at = CURRENT_TIMESTAMP
WHERE code_lookup_hmac = :presented_code_digest
  AND state = 'ACTIVE'
  AND expires_at > CURRENT_TIMESTAMP
  AND client_id = :authenticated_client_id
RETURNING authorization_id, redirect_uri, code_challenge,
          code_challenge_method, authorized_scope, resource;
~~~

**This is purely an illustrative pattern**: the application must verify client authentication, redirect URI, PKCE, and all bindings before committing redemption, managing transactions/row locks and safe token issuance. If zero rows return or any check fails, issue no tokens.

### Never Treat Valid PKCE as Allowing a Second Redemption

Even when the legitimate client sends **the exact verifier**, an already `CONSUMED` authorization code must be rejected. PKCE proves transaction binding; it **does not override the one-time rule**.

### Response Lost After Commit

If the AS commits code consumption and issues tokens yet the client never receives the response, retrying the code must still be rejected per policy. This may require the user to re-authenticate; never automatically grant a code grace period on unverified requests.

### Multi-Region Risks

Two AS replicas relying on **eventual-consistent code stores** may both read a code as `ACTIVE` and issue tokens. Use transactional/linearizable state or single-writer/fencing per authorization transaction, and fail closed when one-time state cannot be guaranteed.

## 17. OpenID Connect at the Authorization Endpoint

**OpenID Connect (OIDC)** builds on OAuth 2.0 so clients/Relying Parties receive information confirming **that a user was authenticated** by an OpenID Provider (OP), typically via ID tokens and related OIDC mechanisms.

An OIDC Code Flow authorization request typically includes scope **`openid`**:

~~~http
GET /oauth2/authorize?response_type=code&client_id=dashboard-web&redirect_uri=https%3A%2F%2Fdashboard.example.test%2Foidc%2Fcallback&scope=openid%20profile%20orders%3Aread&state=EXAMPLE_STATE&nonce=EXAMPLE_NONCE&code_challenge=EXAMPLE_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: identity.example.test
~~~

### `openid` and API Permissions Are Not the Same

- **`openid`** indicates an OIDC authentication request per profile.
- **`profile`/`email`** may request standard user info/claims per OIDC policy.
- **`orders:read`** is a separate API scope defined by the AS/Orders.

An ID token containing **`sub`, `iss`, `aud`, `exp`** lets the RP verify authentication, and **does not mean the user can access arbitrary Orders records**. The Orders RS must receive and validate an **access token** intended for Orders; never use an ID token in place of an access token.

### `nonce` in OIDC

**`nonce`** lets the RP bind an authentication outcome to the original request and mitigate replay/substitution per OIDC rules.

- RP generates a random `nonce` bound to the transaction.
- When `nonce` is sent or required by profile, the OP reflects it in the **ID token** per specification.
- RP verifies the `nonce` claim against the expected nonce after verifying the ID token's signature and claims.
- Tab A's nonce is never valid for Tab B.
- `nonce` is not OAuth `state`, not a DPoP nonce, and not an authorization code.

**In basic OIDC Authorization Code Flow, `nonce` is not strictly required in every scenario**, unlike response types returning ID tokens in the front channel; nevertheless, using `nonce` as correlation defense is helpful and high-risk profiles may require it.

### ID Tokens Are Not Issued by the Authorization Endpoint in Code Flow

With **`response_type=code`**, the authorization endpoint returns a **`code`** via the browser, and the token endpoint subsequently returns tokens per OIDC Code Flow. OIDC hybrid/implicit profiles use other response types, yet should never be enabled merely because a client sent a different `response_type`; follow registered policies, current standards, and security reviews.

## 18. OIDC `prompt`, `max_age`, and Authentication Context

A request may specify:

~~~text
prompt=login
max_age=300
acr_values=urn:example:assurance:high
~~~

This is an **illustrative OIDC request** and does not assert that every AS understands the sample `acr_values`.

### How Should the AS Handle Them?

- **`prompt=login`:** requests the OP re-authenticate the user per OIDC policy.
- **`prompt=consent`:** requests the OP re-display consent when supported.
- **`prompt=none`:** AS must process without UI interaction; if login/consent cannot be satisfied, return the appropriate OIDC error—never silently grant access.
- **`max_age`:** imposes an upper bound on time since authentication; the OP must check actual `auth_time` per profile.
- **`acr_values`:** requested assurance level; the OP decides whether it is satisfied based on policy and actual authentication state.

### Never Trust Client-Asserted Authentication Success

A request:

~~~http
GET /oauth2/authorize?...&mfa_passed=true&auth_time=now HTTP/1.1
Host: identity.example.test
~~~

cannot make the AS treat the user as MFA-authenticated. Query parameters sent by clients/browsers **are not authentication outcomes**. The AS must rely on trusted session/identity systems verifying credentials and authentication events.

### Step-Up Does Not Automatically Mean a Scope Is Granted

A user passing high-assurance MFA may still be denied **`payments:refund`** if client, grant, tenant, or policy forbids it. **Authentication strength** and **authorization scope** are two independent decision axes.

## 19. Scopes and Resource Indicators Must Be Checked at the Authorization Endpoint

A client may request:

~~~text
scope=openid orders:read orders:approve
resource=https://orders.example.test/api
~~~

The authorization endpoint must not blindly save the raw request and issue a code for arbitrary scopes. It must evaluate:

1. Which allowed scopes/resources exist on the client registration?
2. Does the subject/user have permission to perform the related actions?
3. Which scopes are covered by current consent/grants?
4. Does the resource indicator belong to the trusted resource registry?
5. Is the scope meaningful for the intended resource?
6. Do high-privilege scopes require approval, step-up, or custom TTL caps?
7. If the AS defines default scopes, are those defaults risk-bounded and clearly documented?

### Distinguishing the Sets

~~~text
S_requested = scopes requested by client
S_client = scopes allowed by client registration
S_grant = scopes permitted by consent/grant
S_resource = scopes valid for intended resource

S_authorized = scopes effectively granted by AS per policy.
~~~

In policies intersecting independent sets, `S_authorized` is typically a subset of the bounds above; some systems apply dedicated mappings/defaults/structured permissions. **Never use raw `requestedScope` as the source of truth for codes/tokens.**

### Audience Restriction

If a client requests a token for **Orders**, the AS must bind the intended resource/audience and scopes strictly to Orders. A code issued for Orders must not be exchanged for a **Payments** AT merely because the token request adds `resource=payments-api` outside the authorized context.

### Multi-Tenant Scopes

An `orders:read` scope alone does not let a user read data across all tenants. The AS can bind tenant context inside grants/tokens, while **Orders RS must still enforce permissions on the specific resource and tenant**, never inferring them from consent alone.

### Consent Cannot Exceed Client Registration

Even if the user clicks approve, if the client is registered only for read access, the AS must deny/narrow per policy; never grant high-risk scopes merely because a browser submitted values in a consent form.

## 20. Pushed Authorization Requests (PAR): Moving Requests to a Protected Channel

**RFC 9126** defines **Pushed Authorization Requests (PAR)**. Clients push authorization request parameters directly to an AS **PAR endpoint** first, receive a **`request_uri`**, and then reference that URI at the authorization endpoint.

### Simple Flow

~~~mermaid
sequenceDiagram
    participant C as OAuth Client
    participant PAR as AS PAR Endpoint
    participant B as Browser
    participant AUTH as AS Authorization Endpoint

    C->>PAR: POST authorization request parameters (+ client auth when needed)
    PAR->>PAR: Validate client, request and policy binding
    PAR-->>C: request_uri + expires_in
    C-->>B: Redirect to /authorize?client_id=...&request_uri=...
    B->>AUTH: Authorization request referencing request_uri
    AUTH->>AUTH: Resolve trusted pushed request, validate client/binding/expiry
    AUTH->>B: Login/consent + code redirect
~~~

Example PAR request (not mandatory syntax across every implementation):

~~~http
POST /oauth2/par HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic EXAMPLE_CLIENT_AUTH

response_type=code&client_id=dashboard-web&redirect_uri=https%3A%2F%2Fdashboard.example.test%2Foauth%2Fcallback&scope=orders%3Aread&state=EXAMPLE_STATE&code_challenge=EXAMPLE_CHALLENGE&code_challenge_method=S256
~~~

Example response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Cache-Control: no-store

{
  "request_uri": "urn:ietf:params:oauth:request_uri:EXAMPLE_OPAQUE_REFERENCE",
  "expires_in": 90
}
~~~

`request_uri` values must be AS-issued, client-bound, and time-limited; never accept attacker-crafted URIs or arbitrary remote URLs as trusted requests. If the PAR endpoint requires client authentication, authenticate per registration; public clients follow profile-specific client identification rules.

### What Does PAR Help With?

- Reduces authorization request parameters exposed via the browser/front channel.
- Enables the AS to validate, bind, and persist requests prior to user interaction.
- Mitigates tampering with request parameters received directly by the AS.
- Avoids long URLs and parameter-modification risks.
- Supports security profiles requiring stronger request integrity.

### What Does PAR Not Replace?

- Does not replace user authentication/consent.
- Does not eliminate **PKCE, `state`, redirect URI validation, or scope/resource policies**.
- Does not allow clients to request scopes outside registration.
- Does not authenticate users merely because a PAR request succeeded.
- Must not allow `request_uri` reuse outside policy or lacking client binding.

**PAR protects and manages authorization requests; it is not a blanket approval mechanism for arbitrary client scopes.**

## 21. JAR: JWT-Secured Authorization Requests

**RFC 9101** defines **JWT-Secured Authorization Requests (JAR)**, allowing authorization request parameters to be wrapped inside a **JWT Request Object** with integrity/origin protection per profile.

A Request Object may contain:

~~~json
{
  "iss": "dashboard-web",
  "aud": "https://identity.example.test",
  "response_type": "code",
  "client_id": "dashboard-web",
  "redirect_uri": "https://dashboard.example.test/oauth/callback",
  "scope": "orders:read",
  "state": "EXAMPLE_STATE",
  "code_challenge": "EXAMPLE_CHALLENGE",
  "code_challenge_method": "S256",
  "exp": 1796000100
}
~~~

This is a **conceptual payload**, not a complete JWT: Request Objects must be constructed and validated per JAR profile (including signature, algorithm/claims/timestamps when required). **Never treat raw unverified JSON as a signed request object.**

### What Must Be Checked at the AS

- Request Object corresponds to the right **`client_id`/issuer**.
- JWT signature, key material, algorithm, and lifetime match trusted client registration.
- Audience/recipient of the Request Object is the right AS.
- Claims such as **`exp`, `nbf`, `iat`, `jti`** satisfy profile and replay/TTL policies when required.
- Every parameter used by the AS comes from the valid source/precedence, preventing **parameter pollution**.
- Inner Request Object scopes/resources remain subject to **client/grant/consent policies**, never turning a client signature into elevated privilege.
- When combined with PAR, validate both **`request_uri`** and the Request Object per contract and client binding.

### A Signed Request Does Not Mean the User Granted Permission

A client signing a Request Object with `scope=payments:refund` proves only that the client holds the signing credential—**not that the user consented or AS policy authorized refunds**.

### PAR vs. JAR Differences

| Aspect | PAR | JAR |
| --- | --- | --- |
| Mechanism | Push request parameters to PAR endpoint, receive `request_uri`. | Wrap request in a JWT Request Object, typically with signed integrity. |
| Primary protection | Channel protection/anti-tampering post-push and AS-side request binding. | Integrity/origin of the request object via trusted signing key/profile. |
| Still uses browser redirect? | Yes, client uses `request_uri` at authorization endpoint. | Can pass `request`/`request_uri` per profile. |
| Grants OAuth permissions itself? | No. | No. |
| Combinable? | Yes, depending on AS/profile. | Yes, depending on AS/profile. |

Never assume an extension unsupported by AS/client is active; advanced profiles like Financial-grade API may **mandate** specific mechanisms depending on the applied profile.

## 22. Authorization Response Modes and Front-Channel Data Hygiene

Authorization responses can be delivered as **redirect query parameters** in the Authorization Code Flow, or via **`form_post`** when supported by response_mode extensions/profiles.

### Query Response

~~~http
HTTP/1.1 302 Found
Location: https://dashboard.example.test/callback?code=EXAMPLE_CODE&state=EXAMPLE_STATE
~~~

Pros: simple. Cons: code/state appear in the URL and can enter browser history, web server access logs, or analytics if handled carelessly.

### `form_post`

In profiles supporting **`response_mode=form_post`**, the AS returns an HTML form that auto-POSTs to the registered redirect URI with `code`/`state`/`iss` fields where applicable.

**`form_post` does not make codes non-sensitive**: clients must enforce HTTPS, CSRF/transaction state, origin/context checks, and avoid logging form bodies containing codes. Never assume a POST callback is trusted simply because parameters are absent from the URL.

### Front-Channel Hygiene

- Callback endpoints must not load third-party scripts before processing `code`/`state`.
- Configure an appropriate **`Referrer-Policy`** to limit referrer leakage.
- Never send codes/states in URLs to analytics, error trackers, or click trackers.
- Prevent open redirects and unsafe iframe/embedding on callbacks/logins.
- Use `Cache-Control: no-store` on sensitive responses when appropriate.
- Strip code/state from URLs/browser history after safe processing in SPAs (if using an SPA architecture).
- Never log full callback query strings in access logs.
- Audit reverse proxy/CDN log fields carefully.

### CORS Does Not Replace OAuth Redirect Validation

The authorization endpoint is typically navigated by the browser as a **top-level navigation**, not necessarily an XHR requiring CORS. Never enable **`Access-Control-Allow-Origin: *`** just because a frontend needs login; design cookies/sessions and authorization flows properly rather than relying on CORS for authentication.

## 23. Session Cookies and CSRF on Login/Consent UIs

The AS may manage browser login sessions with cookies. Authorization endpoint requests carry cookies per `SameSite`/secure context rules.

### Cookie Flags

- **`Secure`:** cookie sent strictly over HTTPS, barring explicitly reviewed local development exceptions.
- **`HttpOnly`:** blocks JS from reading session cookies.
- **`SameSite`:** configured to match required cross-site redirects/navigations; never disable CSRF checks because a chosen flag breaks login.
- **`Path`/`Domain`:** restrict cookie scope; avoid sharing session cookies with untrusted subdomains.
- **Session rotation:** rotate after login/privilege elevation to prevent session fixation.

### CSRF at the Authorization Endpoint Differs From CSRF at the Callback

- **Client callback CSRF:** attacker tries to force a client to complete an uninitiated login/authorization transaction. **`state`/PKCE/issuer binding** protect the client side.
- **AS consent/login CSRF:** attacker abuses a browser carrying an AS session to approve or alter authentication state. Requires **CSRF tokens, transaction binding, same-site policies, and POST handling** in the AS UI.
- **Login CSRF/session swapping:** victim gets bound to an unintended account/transaction. Mitigate at both AS and RP per OIDC security profiles.

### Never Let the Browser Alter Pending Grants

A consent POST such as:

~~~http
POST /oauth2/consent HTTP/1.1
Host: identity.example.test
Cookie: AUTH_SESSION=EXAMPLE_COOKIE
Content-Type: application/x-www-form-urlencoded

transaction_id=EXAMPLE_TX&approved=true&scope=orders%3Arefund
~~~

must never cause the AS to grant `orders:refund` if the verified pending authorization transaction allowed only `orders:read`. The AS must **read authorized scopes from the server-side transaction**, matching user/session and policy; form bodies may only indicate approve/deny or a valid contract-permitted subset.

### What Else Does Browser Security Require?

- Content Security Policy and output encoding on login/consent screens.
- Anti-clickjacking via `frame-ancestors`/`X-Frame-Options` per flow.
- XSS defenses on AS pages, since XSS can hijack sessions or forge consent.
- Rate limits on login, authorization attempts, and consent actions.
- Defenses against open redirects and script injection via client display names/logos/redirect URIs.

**The authorization endpoint is a security-critical UI**, not merely a router emitting HTTP 302s.

## 24. OAuth Client Types and Authorization Endpoint Policy

### Public Clients

SPAs and native apps are typically **public clients** unable to guard secrets embedded in distributed code. With Authorization Code Flow, they require PKCE and bindings per current security BCP.

- Never treat sending `client_id` as authentication proof.
- Never embed static `client_secret` values in JavaScript/mobile apps and call them confidential.
- Keep the PKCE verifier sufficiently protected for the transaction; never place it in redirect URLs.
- Client checks `state`/issuer/callback before token exchange.
- For native apps, use external user-agents/browsers per RFC 8252 and platform-appropriate redirect handling.

### Confidential Clients

Backends/BFFs can guard client credentials in secret managers/HSMs or via other authentication methods.

- Clients must still check CSRF/`state` and prevent code injection/mix-up.
- Token endpoint must authenticate clients per registration when required by the flow.
- PKCE remains a valuable defense-in-depth layer recommended by current practice.
- Never put client secrets in authorization URLs, `state`, redirect URIs, or the front channel.
- Confidential does not mean token/authorization requests receive unlimited admin scopes.

### Browser-Only vs. BFF Architecture

A Backend-for-Frontend keeps AT/RTs server-side and issues a separate browser session cookie, reducing credential exposure in the frontend. However, a BFF still needs CSRF defenses, secure cookies, request binding, and object-level authorization; the architecture **does not automatically fix issuance or redirect URI bugs**.

## 25. Authorization Endpoint and Token Lifecycle

The authorization endpoint sits at the **start of the lifecycle**:

~~~mermaid
flowchart LR
    A["Client builds authorization request"] --> B["AS authenticates user and grants access"]
    B --> C["AS issues one-time authorization code"]
    C --> D["Client exchanges code at token endpoint"]
    D --> E["AS issues Access Token / ID Token / RT if valid"]
    E --> F["RS validates AT on every use"]
    F --> G["AT expires or is revoked per policy"]
    E --> H["RT rotation / grant refresh per policy"]
    H --> E
~~~

Key boundaries:

- Authorization codes are used **once** at the token endpoint.
- Bearer access tokens are typically used **repeatedly** at the RS until expiration.
- Refresh tokens are processed at the **token endpoint**, potentially with rotation/reuse detection per profile.
- ID tokens target the RP and follow distinct validation rules.
- Token revocation/introspection and key rotation belong to **post-issuance** workflows, not the browser authorization endpoint.

### Logout and Consent Revocation

Closing the browser, logging out of the RP, or withdrawing consent **does not automatically prove every AT has stopped working**. Session/token/grant revocation architecture and RS propagation are required if demanded by policy.

### Scopes/Audiences Post-Issuance

The authorization endpoint may grant **`orders:read`**, yet the RS must still verify `audience=orders-api`, scope, and order ownership. **A permission change in a database does not rewrite an already-signed JWT**; solutions include short TTLs, token/grant revocation, or online authorization checks for sensitive actions.

## 26. Java: Generating `state` and PKCE `S256`

This Java 17 snippet generates **`state`** and **PKCE `code_verifier`** using `SecureRandom`, then computes the challenge per RFC 7636:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

public final class PkceAuthorizationValues {

    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder URL_BASE64 =
            Base64.getUrlEncoder().withoutPadding();

    public record Values(
            String state,
            String codeVerifier,
            String codeChallenge,
            String challengeMethod) {}

    public static Values create() throws Exception {
        byte[] stateBytes = new byte[32];
        byte[] verifierBytes = new byte[32];

        RANDOM.nextBytes(stateBytes);
        RANDOM.nextBytes(verifierBytes);

        String state = URL_BASE64.encodeToString(stateBytes);
        String verifier = URL_BASE64.encodeToString(verifierBytes);

        byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(verifier.getBytes(StandardCharsets.US_ASCII));
        String challenge = URL_BASE64.encodeToString(digest);

        return new Values(state, verifier, challenge, "S256");
    }
}
~~~

**32 random bytes** produce a 43-character Base64URL verifier, meeting PKCE verifier length requirements; real clients still need library/profile validation. Never derive `state`/verifiers from counters/timestamps or reuse them across multiple authorization transactions.

### What Goes Through the Browser?

~~~text
Authorization request to AS:
    state = random state
    code_challenge = BASE64URL(SHA256(ASCII(verifier)))
    code_challenge_method = S256

Not in browser authorization URL:
    code_verifier
    client_secret
    refresh_token
    private signing key
~~~

The client saves `verifier`, `state`, expected issuer, and `nonce` (if used) in the **pending authorization transaction** bound to the browser session, not in the URL.

### Limitations of This Example

- Generating secrets does not cover storing/consuming transactions safely.
- Never log real `state`/verifiers in logs or analytics.
- Never store verifiers in local/global variables shared across tabs.
- `code_challenge` must be properly URL-encoded when building the authorization request.
- Never substitute standard Base64 (with `+`, `/`, or arbitrary padding) for Base64URL.

## 27. Java: Validating Redirect URIs Against Trusted Client Registration

The following example applies strictly to **fully registered HTTPS web client redirect URLs**, and does not cover RFC 8252 native loopback exceptions:

~~~java
import java.net.URI;
import java.util.Map;
import java.util.Set;

public final class WebRedirectUriPolicy {

    private final Map<String, Set<String>> allowedByClient;

    public WebRedirectUriPolicy(
            Map<String, Set<String>> allowedByClient) {
        this.allowedByClient = Map.copyOf(allowedByClient);
    }

    public boolean isAllowed(String clientId, String requestedUri) {
        if (clientId == null || requestedUri == null) {
            return false;
        }

        Set<String> registered = allowedByClient.get(clientId);
        if (registered == null || !registered.contains(requestedUri)) {
            return false;
        }

        try {
            URI parsed = URI.create(requestedUri);
            return parsed.isAbsolute()
                    && "https".equalsIgnoreCase(parsed.getScheme())
                    && parsed.getHost() != null
                    && parsed.getUserInfo() == null
                    && parsed.getFragment() == null;
        } catch (IllegalArgumentException e) {
            return false;
        }
    }
}
~~~

### Boundaries to Maintain

- `allowedByClient` must originate from the **trusted registration store**, never from client-supplied query parameters.
- Enforce **exact registered URI** matching for this web-client policy; never use `startsWith` or `endsWith`.
- Never mechanically apply HTTPS-only rules to all native apps; loopback redirect ports and custom schemes follow platform-specific profiles.
- Distinguish **redirect URI syntax validation** from **redirect URI registration binding**: a syntactically valid HTTPS URI can still belong to an attacker's domain.
- Never redirect authorization codes or sensitive error details to invalid URIs; display safe local errors at the AS.

### Test These URIs

~~~text
Registered:
    https://dashboard.example.test/oauth/callback

Expected reject:
    https://dashboard.example.test.attacker.invalid/oauth/callback
    http://dashboard.example.test/oauth/callback
    https://attacker.invalid/receive
    https://dashboard.example.test/oauth/callback/extra
    https://dashboard.example.test/redirect?to=https://attacker.invalid
       (if that URI is not registered)
~~~

Even if a URI is allowlisted, if the endpoint is an **open redirector**, both client and AS require security review to stop codes from being forwarded to untrusted parties.

## 28. Client Callback: Which Transaction Do `state`, Issuer, and Code Belong To?

The client must store a pending transaction record:

~~~java
import java.time.Instant;

public record PendingAuthorizationTransaction(
        String browserSessionId,
        String state,
        String expectedIssuer,
        String redirectUri,
        String clientId,
        String pkceCodeVerifier,
        String oidcNonce,
        Instant expiresAt) {}
~~~

This is an **illustrative DTO**. In production, persist records per session with format/TTL validation, keep the verifier confidential, and perform **atomic consumption** on callback arrival.

### Callback Verification Pseudocode

~~~text
function handleAuthorizationCallback(browserSession, callback):
    require callback.state exists and within size limits

    tx = pendingStore.atomicConsume(
        browserSession, callback.state
    )
    if tx absent, expired or consumed:
        REJECT without token exchange

    require callback arrived on registered callback for tx
    require callback issuer matches tx.expectedIssuer
        when RFC 9207/profile is used
    require tx.expectedIssuer maps to trusted AS metadata

    if callback.error exists:
        handle safe denial, do not exchange
        return

    require callback.code valid syntax and length

    tokenResponse = POST tx.expectedIssuer.tokenEndpoint:
        code = callback.code
        redirect_uri = tx.redirectUri
        code_verifier = tx.pkceCodeVerifier
        client authentication when required

    validate token response and OIDC ID token nonce if applicable
    establish authorized client session under policy
~~~

### One `state` per Authorization Transaction

Browser Tab A and Tab B must never overwrite each other's `state`, verifier, expected issuer, or nonce. **A callback carrying an already-consumed `state`** must not trigger another token exchange; handle via fresh flow/recovery.

### Login CSRF and OAuth Mix-Up

PKCE mitigates several code interception/injection scenarios, yet clients still require **`state` correlation and issuer binding** when using multiple ASs or OIDC. Without exact transaction binding, clients may exchange codes at the wrong token endpoint or create login sessions for the wrong user.

## 29. Spring Authorization Server: Example Registering a Public Client

Illustrative partial Spring Authorization Server configuration:

~~~java
import java.util.UUID;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClient;
import org.springframework.security.oauth2.server.authorization.client.RegisteredClientRepository;
import org.springframework.security.oauth2.server.authorization.client.InMemoryRegisteredClientRepository;
import org.springframework.security.oauth2.server.authorization.settings.ClientSettings;

@Configuration
public class ExampleRegisteredClientConfig {

    @Bean
    RegisteredClientRepository registeredClientRepository() {
        RegisteredClient dashboard = RegisteredClient.withId(
                        UUID.randomUUID().toString())
                .clientId("dashboard-web")
                .clientAuthenticationMethod(
                        ClientAuthenticationMethod.NONE)
                .authorizationGrantType(
                        AuthorizationGrantType.AUTHORIZATION_CODE)
                .redirectUri(
                        "https://dashboard.example.test/oauth/callback")
                .scope("orders:read")
                .clientSettings(ClientSettings.builder()
                        .requireProofKey(true)
                        .requireAuthorizationConsent(true)
                        .build())
                .build();

        return new InMemoryRegisteredClientRepository(dashboard);
    }
}
~~~

### What Does the Example Demonstrate?

- **`dashboard-web`** is a registered client, not an attacker-invented `client_id`.
- Public client uses authentication method **`none`**, without assuming a secret can be hidden in the browser.
- Allows only Authorization Code Grant and a specific redirect URI.
- Requires PKCE for the registered client.
- Requires consent and restricts allowed scope to **`orders:read`**.

### Not Yet a Production AS

- Requires AS `SecurityFilterChain`, login/consent UI, issuer, signing keys, JWKS, durable grant persistence, and token endpoint configuration.
- `InMemoryRegisteredClientRepository` suits demos/testing only; production needs durable storage, auditing, and consistency across replicas.
- Needs resource/audience policies, grant/tenant rules, scope approval, one-time code transactions, and session protection.
- Needs TLS, reverse-proxy trust, CSRF, account protection, rate limits, and monitoring.
- If OIDC is required, configure OP metadata, ID token/nonce, UserInfo, and RP validation accordingly.
- Framework APIs vary across Spring versions; compile and test against real dependencies before deployment.

Never build a custom controller returning codes that bypasses framework protections; **the authorization endpoint is a security boundary**, not just an HTTP route.

## 30. Authorization Endpoint: Policy Decisions From Trusted Data

Server-side pseudocode:

~~~text
function authorize(request):
    parsed = strictParseOAuthAuthorizationRequest(request)

    client = trustedClientRegistry.findActive(parsed.clientId)
    if client absent:
        showASLocalError()
        return

    redirect = validateRegisteredRedirect(client, parsed.redirectUri)
    if redirect invalid:
        showASLocalError()  // NEVER redirect to invalid URI
        return

    require response_type=code permitted for this client
    require PKCE S256 and valid challenge when policy requires
    require scopes and resource indicators within client limits
    require state/nonce/extension parameters valid for profile

    tx = persistPendingAuthorizationRequest(
        client, redirect, requestedScopes,
        resource, codeChallenge, codeMethod, state, nonce
    )

    user = ensureASAuthentication(tx)
    if authentication cannot succeed:
        sendApprovedErrorToVerifiedRedirect(tx)
        return

    decision = evaluateGrantConsentAndPolicy(
        trustedUser=user, transaction=tx
    )
    if decision rejected or user denies:
        send access_denied to verified redirect
        return

    code = createRandomOneTimeCode(
        client, redirect, codeChallenge,
        authorizedScopes=decision.grantedScopes,
        authorizedResource=decision.resource,
        subject=user, authContext=decision.authContext
    )
    persistCodeAndGrantAtomically(code)
    redirectBrowserToVerifiedRedirect(
        code, tx.state, issuer when RFC 9207/profile applies
    )
~~~

### Mistake: Trusting Hidden Form Scopes

~~~text
POST /consent
approved=true
scope=orders:read orders:refund
~~~

The AS must never trust a browser-submitted `scope` field over the verified pending transaction. If the consent UI lets users pick a subset, the AS must verify the subset **lies within requested and policy-permitted scopes**, alongside CSRF, session binding, and transaction TTL checks.

### Never Issue Codes Merely Because the User Just Logged In

Successful user authentication is one prerequisite, not full authorization. The AS must also validate **client, scopes, resource, and consent/grant context** before issuing a code.

## 31. Threat Model: Attack Vectors Against the Authorization Endpoint

The authorization endpoint sits in front of multiple identity and authorization controls. Major threats go beyond password brute-forcing to include **browser redirects, request binding, transaction state, and authorization policy**.

### Case A — Redirect URI Pointing to an Attacker Domain

**Context:** Client `dashboard-web` registered `https://dashboard.example.test/callback`. Attacker swaps `redirect_uri` to `https://attacker.invalid/receive`.

**Bug:** AS checks only `client_id` without matching `redirect_uri` against registration.

**Impact:** Authorization code may be sent to the attacker. PKCE restricts token exchange if the attacker holds only the code, yet the redirect bug remains dangerous.

**Defense:** exact registered redirect policy for web clients, protocol-specific exceptions for native apps if needed, and never redirecting errors to unverified URIs.

### Case B — Prefix/Suffix Redirect URI Confusion

**Context:** AS permits any URI starting with `https://dashboard.example.test`.

**Attack:** Uses host `https://dashboard.example.test.attacker.invalid` or userinfo/encoded-host confusion.

**Defense:** URI parser, trusted registration, and profile-compliant matching; never use substring/prefix checks for identity binding.

### Case C — Callback Open Redirect

**Context:** Registered redirect URI sits on a valid domain, yet the endpoint supports arbitrary forwarding via `next=`.

**Risk:** Codes/states can be bounced to untrusted hosts through the client app.

**Defense:** client must eliminate open redirects on callbacks; AS must restrict/review registered URIs and callback behavior. Never "fix" by removing PKCE/`state`.

### Case D — Authorization Code Interception

**Context:** An extension, custom URI scheme handler, or log captures a client's code.

**Risk:** Attacker tries exchanging the code at the token endpoint.

**Defense:** PKCE `S256`, one-time codes, client/redirect binding, short TTL, trusted token endpoint; handle mobile redirects per RFC 8252.

### Case E — Code Injection / Login CSRF

**Context:** Attacker obtains an authorization code for the attacker's own account and forces the victim's browser to visit the client callback with that code.

**Risk:** Client may establish a session bound to the wrong user if the callback ignores transaction checks.

**Defense:** session-bound `state`, expected issuer, per-transaction PKCE verifier, one-time consumption; OIDC ID token `nonce`/subject validation where applicable.

### Case F — Two Tabs Sharing Global State

**Context:** Client stores `lastState` and `lastVerifier` globally. Tabs A and B begin login concurrently; Tab B overwrites A.

**Risk:** Code/verifier mismatch, login failures, or session confusion if fallback logic is sloppy.

**Defense:** `state`-indexed transaction store, per-browser binding, TTL, and atomic consumption; no global "most recent verifier."

### Case G — OAuth Mix-Up Between Two ASs

**Context:** Client supports AS-A and AS-B; a callback carries AS-A's code yet the client posts the token request to AS-B.

**Defense:** trusted issuer metadata, `expectedIssuer` in transaction, RFC 9207 `iss` response or separate callbacks per profile; never pick endpoints from untrusted queries.

### Case H — User Logged In Without Consent

**Context:** AS sees a login session and issues a code with `orders:refund` even though consent is absent or denied.

**Bug:** Conflating authentication with authorization.

**Defense:** separate login state, client registration, user entitlements, grants/consent, and resource policy. Return `access_denied` on denial within valid contexts.

### Case I — Consent Form Tampering

**Context:** Pending request has only `orders:read`; browser alters POST consent form to `scope=orders:approve`.

**Defense:** AS reads requested/grant scopes from the validated server-side transaction rather than hidden fields; enforce CSRF tokens and session binding.

### Case J — Scope Inflation on Authorization Request

**Context:** Client is registered for `read` yet requests `approve/refund`; AS copies requested scopes straight into the authorization code grant.

**Impact:** Token endpoint may issue over-privileged ATs with valid signatures.

**Defense:** client allowed scopes, user consent/authority, resource policy, and persistent scope grants; inspect effectively issued ATs.

### Case K — `prompt=none` Bypass

**Context:** Client sends `prompt=none` while the AS lacks a login session/consent.

**Bug:** AS silently bypasses login/consent instead of returning an error per OIDC profile.

**Defense:** `prompt=none` requests non-interactive handling, **not a security bypass**; return errors such as `login_required`/`consent_required` per profile.

### Case L — `max_age` and MFA Bypass

**Context:** High-risk scope requires fresh authentication within 5 minutes. AS sees only a multi-hour-old cookie.

**Defense:** verify actual `auth_time`/`max_age`/ACR policy and trigger re-authentication/step-up when needed. Reject client query `mfa=true`.

### Case M — OIDC `nonce` Mismatched Across Transactions

**Context:** RP sent `nonce=A`, token endpoint returns ID token with `nonce=B`; client creates session anyway.

**Defense:** OIDC ID token validation including `nonce` binding when sent/required by profile. Mismatched nonces must be rejected.

### Case N — Implicit Grant Re-Enabled by Library Default

**Context:** AS emits `access_token` in the authorization response when a client switches to `response_type=token`, despite deployment specifying Authorization Code Flow.

**Risk:** Bearer token travels through the browser front channel, widening leakage exposure.

**Defense:** deny unsupported response types via client registration and OAuth Security BCP; never fall back from code to implicit.

### Case O — One-Time Code Race

**Context:** Two AS replicas both read code as `ACTIVE` and both issue tokens.

**Defense:** atomic redemption against an authoritative store, transactions/unique constraints, never emit tokens before commit, fail closed on inconsistent state.

### Case P — Response-Mode Confusion

**Context:** Client expects query callbacks yet accepts payloads from query, fragment, or POST bodies outside its registered response mode.

**Risk:** Token/code injection or parser divergence.

**Defense:** negotiated response modes, strict callback parsers, `state`/issuer checks, never "try every mode until one succeeds."

### Case Q — PAR `request_uri` From an Untrusted Host

**Context:** AS receives `request_uri` and fetches an arbitrary HTTPS URL supplied by the browser.

**Risk:** SSRF, request tampering, or loading claims from untrusted sources.

**Defense:** resolve only AS-issued `request_uri` values per RFC 9126/profile, enforcing client binding, expiry, and single-use semantics when required; never follow attacker URLs.

### Case R — Signed JAR Request Object Demands Admin Scopes

**Context:** Client signs a JAR containing `scope=payments:refund` despite being registered solely for `reports:read`.

**Bug:** AS confuses **client request authentication** with authority to grant refunds.

**Defense:** verify Request Object signature **and** client registration, grant/consent, user entitlements, and resource policies.

### Case S — Browser Referrer/Log Leakage

**Context:** Client callback loads third-party scripts/trackers before consuming the code; URL/query enters monitoring.

**Risk:** Authorization code/`state` leaks outside the intended client.

**Defense:** minimal callback page, `Referrer-Policy`, no raw query logging, no third-party scripts prior to completion, PKCE, and short code TTL.

### Case T — Session Fixation via Login Flow

**Context:** Attacker forces victim onto a known AS session ID before the victim logs in.

**Defense:** secure session management, session ID rotation post-authentication, cookie protections, login CSRF defenses, and pending transaction binding.

### Case U — Consent Clickjacking

**Context:** AS consent screen is iframed on an attacker page with deceptive overlays.

**Risk:** Victim is tricked into clicking Allow for unintended scopes.

**Defense:** CSP `frame-ancestors`, `X-Frame-Options` for compatibility, anti-clickjacking controls, and clear consent UX.

### Case V — Authorization Endpoint Trusts Untrusted Reverse-Proxy Headers

**Context:** AS derives redirect URI or issuer from `X-Forwarded-Host` supplied by Internet callers.

**Risk:** Produces attacker-controlled callback/issuer URLs or domain confusion.

**Defense:** trusted proxy allowlists, fixed external issuer, canonical endpoints, and registration checks; never trust arbitrary forwarded headers.

### Case W — Resource Indicator Wandering to Payments

**Context:** Client registered only for Orders sends `resource=payments-api` and `scope=payments:refund`.

**Bug:** AS checks only `client_id` without checking allowed resources.

**Defense:** resource registry, client allowed audiences, scope-resource permission mapping, no cross-resource issuance.

### Case X — Authorization Code Replay by Legitimate Client

**Context:** Client already redeemed the code, then retries with the same client/PKCE verifier due to a lost response.

**Defense:** one-time code semantics: second attempt must be rejected; use recovery/re-authentication rather than issuing tokens twice for the same code.

## 32. Observability, Auditing, and Operating the Authorization Endpoint

The authorization endpoint handles both **identity events** and **authorization policy decisions**. Metrics should distinguish login failures, invalid client redirects, consent denials, PKCE issues, and code-interception signals without exposing secrets.

### Illustrative Event Names

~~~text
AUTHZ_REQUEST_RECEIVED
AUTHZ_CLIENT_UNKNOWN_OR_DISABLED
AUTHZ_RESPONSE_TYPE_NOT_ALLOWED
AUTHZ_REDIRECT_URI_REJECTED
AUTHZ_SCOPE_OUTSIDE_CLIENT_POLICY
AUTHZ_RESOURCE_NOT_ALLOWED
AUTHZ_PKCE_S256_REQUIRED
AUTHZ_REQUEST_OBJECT_INVALID
AUTHZ_PAR_REFERENCE_INVALID_OR_EXPIRED
AUTHZ_LOGIN_REQUIRED
AUTHZ_STEP_UP_REQUIRED
AUTHZ_CONSENT_REQUIRED
AUTHZ_CONSENT_DENIED
AUTHZ_CONSENT_GRANTED
AUTHZ_CODE_ISSUED
AUTHZ_CODE_EXPIRED
AUTHZ_CODE_REDEEMED
AUTHZ_CODE_REPLAY_REJECTED
AUTHZ_STATE_MISMATCH_CLIENT_SIDE
AUTHZ_MIXUP_ISSUER_MISMATCH
AUTHZ_INVALID_RESPONSE_MODE
AUTHZ_POLICY_VERSION_DRIFT
AUTHZ_TOKEN_EXCHANGE_SCOPE_MISMATCH
~~~

These are **illustrative internal telemetry names**, not a standard error-code specification.

### Key Metrics to Measure

| Metric | Meaning |
| --- | --- |
| **`authorize_success_rate`** | Share of valid authorization transactions issuing a code? |
| **`invalid_redirect_rate`** | Which client/config is sending invalid callbacks? |
| **`invalid_scope_rate`** | Are there scope inflation, app misconfiguration, or consent phishing attempts? |
| **`code_to_token_success_rate`** | How many issued codes are validly redeemed? |
| **`code_replay_reject_rate`** | Are there duplicate requests, retry bugs, or code theft? |
| **`pkce_failure_rate`** | Are client `code_verifier` bindings failing? |
| **`state_mismatch_rate`** | Are browser session/tab transactions failing or under attack? |
| **`issuer_mixup_reject_rate`** | Is multi-AS callback binding working properly? |
| **`consent_denial_rate`** | How often do users deny; are clients over-requesting? |
| **`step_up_required_rate`** | Are sensitive grants triggering risk-based re-authentication? |
| **`authorization_latency`** | Are login, consent, and code issuance experiencing anomalous latency? |
| **`pending_transaction_age`** | Are stale pending sessions, replays, or unbounded state accumulating? |
| **`multi_replica_policy_version`** | Do AS instances hold mismatched scope/redirect configs? |

### Audit Record

~~~json
{
  "event": "AUTHZ_CODE_ISSUED",
  "timestamp": "2026-11-23T03:30:00Z",
  "issuer": "https://identity.example.test",
  "client_id": "dashboard-web",
  "authorization_transaction_reference": "example-internal-tx",
  "grant_reference": "example-grant",
  "redirect_registration_id": "dashboard-callback",
  "granted_scope_summary": ["orders:read"],
  "resource": "https://orders.example.test/api",
  "pkce_method": "S256",
  "policy_version": "authz-policy-v8",
  "result": "CODE_ISSUED"
}
~~~

Schema is illustrative only; never log raw codes, `state`, verifiers, RTs, ATs, cookies, client secrets, passwords, or ID tokens. User/tenant references in audits require proper access control and retention.

### Privacy and Log Hygiene

- Never log full authorization URLs if they carry `state`, `nonce`, or user-identifying details.
- Mask query strings at AS/Ingress/Reverse proxies as needed.
- Never put raw tokens/codes/`state` in metric labels.
- Retain subject identifiers and device/IP signals only when aligned with privacy policy.
- During incidents, use correlation IDs and secure audit lookups—never paste credentials into tickets/chat.

### Runbook for Client Misconfiguration

If a client suddenly spikes in `invalid_redirect_uri` or PKCE failures:

1. Identify `client_id`, issuer, deployment version, and environment.
2. Check registered redirect URIs and OAuth flow config.
3. Inspect per-transaction `state`/verifier storage and frontend/BFF callback paths.
4. Verify reverse-proxy external URLs and issuer metadata.
5. Never **temporarily open wildcard redirects** or disable PKCE as a quick workaround.
6. Perform a controlled client/AS config rollback and run negative tests.
7. Monitor success/reject rates post-fix.

### Runbook for Suspected Code Theft / Mix-Up

If callbacks arrive with codes from an unexpected AS or code reuse spikes:

- Temporarily block affected client/redirect paths if risk is high.
- Audit the code issuance ledger, client bindings, redirect URIs, and `state`/issuer mismatches.
- Revoke affected tokens/grants when evidence warrants.
- Fix client/AS transaction bindings, redirect policies, PKCE, or response parsing.
- Investigate open redirects, query logs, third-party scripts, and compromised browsers/runtimes.
- Verify multi-AS endpoint mapping and RFC 9207 response issuer handling if applicable.

**Never declare an incident contained merely because a callback URL was changed**; confirm whether issued tokens/grants remain usable and verify all AS/RS instances enforce updated policy.

## 33. Negative Tests: Authorization Endpoint and Code Flow

Run these tests using **test clients, synthetic users, and dummy codes/sessions** in authorized environments. Verify not only HTTP statuses, but also **redirect destinations, authorization transactions, grants, code store state, and effectively issued tokens**.

| Test | Input or Condition | Expected Outcome |
| --- | --- | --- |
| **Happy path** | Active client, exact redirect, `response_type=code`, PKCE `S256`, valid scope. | AS authenticates/consents, issues one code for transaction. |
| **Unknown `client_id`** | Unregistered client. | AS displays safe local error, never redirects to requested URI. |
| **Disabled client** | Registration disabled. | Issues no code, never redirects to unverified target. |
| **Missing `client_id`** | Client unidentified. | Issues no code; safe local error handling. |
| **Wrong grant/response type** | Code-only client sends `response_type=token`. | Rejects, never returns Bearer AT in URL. |
| **Unsupported `response_type`** | Arbitrary `response_type`. | Rejects per OAuth error policy. |
| **`response_type` pollution** | Multiple conflicting `response_type` values. | Strict parser/policy rejects; never picks higher-privilege variant. |
| **Valid registered redirect** | Exact HTTPS callback of web client. | Proceeds if other checks pass. |
| **Missing redirect when required** | Client has multiple registered URIs and request omits it. | Rejects per OAuth/profile; never guesses arbitrarily. |
| **Attacker redirect host** | `redirect_uri=https://attacker.invalid`. | Never issues/redirects code to attacker. |
| **Redirect prefix attack** | `dashboard.example.test.attacker.invalid`. | Rejects. |
| **Redirect userinfo confusion** | URI with `@` and attacker host. | Rejects URI outside registration. |
| **Redirect HTTP downgrade** | Web client registered HTTPS yet requests HTTP. | Rejects. |
| **Redirect extra path** | Callback path differs from registered path. | Rejects. |
| **Redirect query change** | Query differs from registered URI where policy forbids. | Rejects. |
| **Redirect encoded confusion** | Double encoding/mixed normalization. | Never bypasses matching. |
| **Open redirect callback** | Registered endpoint forwards code externally. | Security test catches it; client must fix. |
| **Unverified redirect on error** | Invalid redirect + `invalid_scope`. | AS never sends errors/codes to invalid URI. |
| **Native loopback policy** | Native client changes loopback port per RFC 8252. | Accepts or rejects per native registration profile, distinct from web rules. |
| **Native custom scheme collision** | Two apps claim same scheme. | Client/AS binding and PKCE protect; assess platform risk. |
| **Missing PKCE** | Client requires PKCE yet omits challenge. | Rejects without downgrade. |
| **Unsupported PKCE method** | `code_challenge_method` outside policy. | Rejects. |
| **PKCE `plain` downgrade** | Client requires `S256` yet sends `plain`. | Rejects. |
| **Malformed challenge** | Invalid format/length challenge. | Rejects prior to issuance. |
| **Wrong PKCE verifier** | Token endpoint receives verifier mismatching code challenge. | Rejects; issues no AT/RT. |
| **PKCE verifier from Tab B** | Tab A code + Tab B verifier. | Rejects. |
| **PKCE verifier logged** | Client debug logs verifier. | Secret-scanning/log-hygiene test fails. |
| **Short code lifetime** | Expired code presented at token endpoint. | Rejects. |
| **Code used twice** | Redeem same code a second time. | First succeeds, second rejects. |
| **Concurrent code redeem** | Two requests with same code/PKCE. | Exactly one successful redemption. |
| **Code wrong client** | Client B exchanges code issued to A. | Rejects. |
| **Code wrong redirect** | Token request redirect differs from code binding. | Rejects per profile. |
| **Code wrong AS** | Code from issuer A sent to issuer B token endpoint. | Rejects; client prevents mix-up. |
| **Unknown code** | Fake/random code. | Rejects without disclosing code existence. |
| **Oversized code** | Caller submits multi-MB code. | Size limit rejects before crypto/DB work. |
| **Code log leakage** | Authorization callback URL with code in access logs. | Test detects and enforces redaction. |
| **Stale code cache** | AS replica reads code `ACTIVE` post-consumption. | Issues no extra tokens; authoritative state enforced. |
| **Lost token response** | Code consumed yet response dropped. | Retry never issues a second token; clear recovery UX. |
| **`state` matches** | Callback matches `state` and session. | Proceeds to issuer/code checks. |
| **Missing `state`** | Callback lacks `state` when client sent one. | Client rejects. |
| **Mismatched `state`** | Callback carries another session's `state`. | Client rejects without token exchange. |
| **`state` replay** | Same callback `state` re-submitted. | Client rejects via atomic consumption. |
| **`state` fixation** | Attacker forces fixed `state`. | Client uses unpredictable session-bound state and rejects. |
| **Multi-tab overwrite** | Tab B overwrites A's verifier/`state`. | Transaction storage prevents overwrite; test per tab. |
| **Issuer mismatch** | RFC 9207 `iss` differs from expected issuer. | Client rejects before token exchange. |
| **Two-AS mix-up** | AS-A callback handled as AS-B. | Client refuses sending code to B and rejects. |
| **Untrusted discovery** | Attacker supplies `authorization_endpoint`/`token_endpoint`. | Client uses trusted metadata only. |
| **Scope outside registration** | Read-only dashboard requests `refund`. | AS never grants `refund`. |
| **Scope granted without consent** | User has not approved sensitive scope. | AS never issues over-privileged code grant. |
| **Consent denied** | User clicks Deny. | `access_denied`, no code. |
| **Consent hidden field altered** | Browser POST adds `scope=admin`. | AS uses trusted pending transaction; never grants `admin`. |
| **Consent CSRF** | Third-party page forces user POST approve. | CSRF/transaction binding rejects. |
| **Consent replay** | Repeat POST approve for consumed transaction. | Never issues two codes or expands grant. |
| **Unknown consent transaction** | Non-existent `transaction_id`. | Grants nothing, leaks no user data. |
| **Cross-user consent** | User B's cookie approves User A's tx. | Rejects. |
| **User authenticated yet unauthorized** | User lacks `approve`/`refund` despite valid login. | AS never grants sensitive grant. |
| **`prompt=none` no session** | OP lacks login session. | Error per OIDC profile, no bypass. |
| **`prompt=none` consent required** | No prior consent while non-interactive. | `consent_required`/`interaction_required` error per profile. |
| **`max_age` too old** | Session older than `max_age`. | Re-authenticate or fail per OIDC policy. |
| **Fake MFA query** | `mfa_passed=true` from client. | AS ignores and evaluates genuine auth context. |
| **OIDC `nonce` mismatch** | ID token `nonce` differs from transaction. | RP rejects. |
| **ID token used as AT** | Orders receives OIDC ID token. | RS rejects token type/audience. |
| **Missing OIDC `openid`** | Request omits OIDC yet RP expects ID token. | Client never assumes an unrequested/unsupported profile. |
| **Wrong resource** | Orders client requests `payments` resource. | AS rejects out-of-policy grant. |
| **Cross-resource scope** | `payments:refund` scope requested for Orders resource. | Rejects per mapping policy. |
| **Scope inflation on token exchange** | Code grant `read`, token endpoint requests `admin`. | Never mints `admin`. |
| **PAR expired `request_uri`** | Client/browser submits expired reference. | Rejects. |
| **PAR wrong client** | Client B submits A's `request_uri`. | Rejects client binding. |
| **PAR arbitrary URL** | `request_uri=https://attacker.invalid/request`. | AS never fetches untrusted URLs. |
| **PAR parameters tampered** | Browser adds `redirect_uri`/`scope` differing from pushed request. | Never expands/alters trusted pushed request. |
| **JAR bad signature** | Invalid Request Object signature. | Rejects. |
| **JAR wrong `aud`** | Request Object intended for another AS. | Rejects. |
| **JAR expired** | Expired Request Object. | Rejects per JAR profile. |
| **JAR untrusted key** | JWT header points to attacker `jku`. | AS rejects unregistered key. |
| **JAR admin scope despite valid signature** | Client signs object requesting `refund` outside registration. | Never grants `refund`. |
| **JAR parameter pollution** | Request object `scope=read`, outer query `scope=admin`. | Enforces precedence per RFC/profile; rejects escalation. |
| **Unsupported response mode** | Client forces mode outside registration/profile. | Rejects or handles per contract without unsafe fallback. |
| **`form_post` callback missing `state`** | Browser POSTs code with missing/mismatched `state`. | Client rejects. |
| **Query log leak** | Proxy logs full callback query. | Redaction gate fails. |
| **Third-party script callback** | External script reads code before client processes it. | CSP/architecture/security tests block. |
| **AS session fixation** | User logs in under attacker-fixed session. | Session ID rotation/CSRF/session policy stops it. |
| **Insecure cookie** | AS session cookie lacks `Secure` on production HTTPS. | Security test fails. |
| **Consent UI clickjacking** | Consent page embedded in attacker iframe. | Frame protections block. |
| **Host header poisoning** | Untrusted `X-Forwarded-Host` alters issuer/redirect. | Never affects trusted issuer/registered redirect. |
| **OAuth error leakage** | Invalid client sees token details/other tenant grants. | No leak; uniform sanitized errors. |
| **Rate-limit abuse** | Flood of authorization requests spawning sessions/codes. | Bounded resources and monitoring prevent DoS. |
| **Policy drift across AS replicas** | Replica A allows callback X, B rejects. | Deployment enforces consistent reviewed policy. |
| **Revoked grant still tokenizable** | User revokes consent, old code/token flow proceeds. | AS policy blocks issuing tokens from revoked grants per lifecycle. |

### Ten Minimum CI Tests

~~~text
1. Registered HTTPS redirect + code + PKCE S256 -> valid flow.
2. Unregistered redirect -> NO redirect to attacker, NO code.
3. Missing/invalid PKCE -> NO code/token according to client policy.
4. Callback missing/mismatched/replayed state -> client rejects.
5. Wrong authorization response issuer -> client rejects.
6. Code + wrong verifier/client/redirect -> token endpoint rejects.
7. Same code redeemed twice -> exactly one successful exchange.
8. Consent denied or scope outside grant -> NO elevated code/token.
9. Wrong resource/audience/ID-token-as-AT -> denied at AS/RS.
10. PAR/JAR tampering and no-trust references -> rejected.
~~~

**Do not merely assert HTTP 302 occurred**: a 302 could be sending the code to an attacker. Assert **exact `Location` target, transaction state, one-time code record, token claims, and absence of out-of-policy side effects**.

## 34. Production Checklist for the Authorization Endpoint

1. **Issuer:** Does the AS have a stable issuer identifier with properly configured and verified metadata/discovery?
2. **HTTPS:** Do authorization and token endpoints enforce HTTPS in production without TLS downgrade?
3. **Trusted proxy:** Are Host/forwarded headers trusted only from configured proxies?
4. **Client registry:** Can only active registered clients initiate authorization?
5. **Client type:** Are public/confidential types and authentication expectations separated?
6. **Grant types:** Are clients restricted to registered `response_type` and grant types?
7. **Authorization Code:** Is the code flow the default for browser logins per current BCP?
8. **Implicit disabled:** Are Bearer ATs never issued directly via authorization responses without an approved profile?
9. **Redirect validation:** Does registered redirect URI matching adhere to standards/profiles with no arbitrary prefix/suffix wildcards?
10. **Redirect error:** Are invalid/untrusted redirect URIs never used by the AS to send errors or codes?
11. **Open redirect:** Are client callbacks verified never to forward codes/`state` to attacker hosts?
12. **Native redirects:** Do loopback/custom URI rules follow RFC 8252 and platform policies?
13. **PKCE policy:** Do Authorization Code clients use PKCE, with `S256` supported/required per policy?
14. **PKCE binding:** Are challenges/methods bound per individual code rather than stored globally per client?
15. **Verifier secrecy:** Is `code_verifier` kept strictly out of authorization URLs and logs?
16. **`state`:** Does the client generate unpredictable `state` bound to the browser session/transaction?
17. **`state` consumption:** Are missing/mismatched/replayed `state` values rejected prior to token exchange?
18. **Multi-tab:** Are `state`, PKCE, nonce, and issuer isolated across concurrent tab flows?
19. **Issuer binding:** Does the client record expected AS per transaction and defend against mix-up?
20. **RFC 9207:** When response `iss` is present, does the client validate it against the expected issuer?
21. **Scope registration:** Does the AS restrict requested scopes by client, grant/consent, and resource?
22. **Resource indicators:** Does the AS validate resource requests against allowed audiences?
23. **Consent policy:** Can users approve only within client/subject/resource boundaries?
24. **Consent UX:** Does the screen clearly expose sensitive scopes without hiding privileges?
25. **Consent CSRF:** Do POST actions enforce CSRF and pending-transaction/session binding?
26. **Authentication:** Does the AS ignore client query/header claims of login/MFA?
27. **Step-up:** Do sensitive scopes enforce MFA and `max_age`/`auth_time` policies where applicable?
28. **`prompt=none`:** Does it refuse to bypass login/consent when non-interactive requirements fail?
29. **OIDC nonce:** Do RP/OP handle `nonce` properly per response type/transaction?
30. **ID token:** Does RP verify signature/`iss`/`aud`/`nonce`/time, and does RS reject ID tokens sent as ATs?
31. **Code entropy:** Are authorization codes securely generated and unpredictable?
32. **Code TTL:** Do codes have short lifetimes and single-use redemption?
33. **Code state:** Is code client/redirect/PKCE/grant/scopes/resource context durably stored?
34. **Atomic consumption:** Are concurrent token requests prevented from both redeeming the same code?
35. **Token endpoint:** Are client auth, `redirect_uri`, PKCE, and grant status re-checked accurately?
36. **Token issuance:** Do AT scope/`aud`/TTL reflect the authorized grant rather than raw client inputs?
37. **JWT/opaque profile:** Are token format and claims validation aligned across AS/RS?
38. **Refresh token:** Are RT issuance/rotation/grant limits prevented from bypassing authorization policy?
39. **PAR:** If enabled, are `request_uri` values AS-issued, client-bound, expiring, and free of untrusted URL fetches?
40. **JAR:** If enabled, are Request Object signature, `aud`, issuer, timestamps, and parameter precedence validated?
41. **Response mode:** Are only permitted modes allowed, with strict callback parsing?
42. **Browser front channel:** Are codes/`state` protected from leaking via history, referrers, analytics, scripts, and logs?
43. **Cookie security:** Do AS session cookies enforce `Secure`/`HttpOnly`/`SameSite`/`Domain`/`Path` appropriately?
44. **Session fixation:** Are sessions rotated after login/privilege changes where appropriate?
45. **Clickjacking/XSS:** Do CSP, `frame-ancestors`, and output encoding protect login/consent?
46. **Rate limits:** Are login/authorization failures, code generation, and session state rate-limited?
47. **CSRF separation:** Are both client callback CSRF and AS login/consent CSRF properly mitigated?
48. **Error handling:** Do OAuth/OIDC errors avoid invalid redirect URIs and secret leakage?
49. **Audit:** Do logs capture correlation, client, issuer, and scope/resource decisions without raw codes/tokens?
50. **Monitoring:** Are redirect rejects, PKCE failures, code replays, mix-ups, and consent anomalies measured?
51. **Policy drift:** Do all AS instances/regions enforce the same reviewed client registration/security policy version?
52. **Strong code store:** Does multi-region one-time code state provide atomic/linearizable guarantees?
53. **Recovery:** Does client recovery on lost responses/consumed codes avoid bypassing one-time semantics?
54. **Revocation:** Do consent/grant/AT/RT lifecycles include revocation mechanisms, SLOs, and RS enforcement?
55. **Incident plan:** Are runbooks ready for code leakage, redirect compromise, consent phishing, and OAuth mix-up?
56. **Negative tests:** Does CI/pre-production test redirect/PKCE/state/mix-up/consent/race cases?
57. **Change review:** Are all expansions to callbacks, scopes, `response_type`, and PAR/JAR policies reviewed?
58. **Dependency hygiene:** Are security frameworks/JOSE/OAuth libraries updated and tested across versions?
59. **Least privilege:** Are client registrations, scopes, resources, and user authorities kept minimal?
60. **End-to-end validation:** Post-authorization, does the RS still verify issuer/`aud`/`exp`/scope/tenant/object-level permissions?

### Before Onboarding a New Client

A reviewer should ask:

~~~text
Who owns the OAuth client and where does it run?
Is it public or confidential?
Which response_type and grant types are really needed?
Which exact redirect URIs are trusted?
Does it use Authorization Code with PKCE S256?
How is state and expected issuer bound to browser session?
What scopes and resources may it request?
Does OIDC nonce or step-up authentication apply?
What data is shown on consent screen?
How are code records stored and atomically redeemed?
How are tokens protected after the token exchange?
How does the system revoke an accidental overgrant?
Which negative tests demonstrate no redirect/code/permission bypass?
~~~

Never approve a client merely because "login works" without proving **codes cannot stray, tokens cannot be exchanged by the wrong client, and grants cannot exceed approved scopes**.

## 35. Applied Exercises

### Exercise 1 — Distinguishing the Authorization Endpoint From the Token Endpoint

A client sends a refresh token to `/oauth2/authorize` expecting an AT in return.

**Question:** What needs to be fixed?

**Analysis:** The refresh token grant belongs at the **token endpoint**, not the browser authorization endpoint. The authorization endpoint handles user-agent authorization transactions, login/consent, and code responses in the Authorization Code Flow.

### Exercise 2 — Redirect URI Sharing a Prefix With the Real Host

Registered callback:

~~~text
https://dashboard.example.test/oauth/callback
~~~

Attacker supplies:

~~~text
https://dashboard.example.test.attacker.invalid/oauth/callback
~~~

The AS uses `startsWith` to validate.

**Question:** Why is this dangerous?

**Analysis:** A matching prefix does not mean a matching host. The AS could redirect codes to the attacker. Use trusted registered URI matching per profile—never loose prefixes or wildcards. **Never redirect errors to unverified URIs.**

### Exercise 3 — Two Tabs Sharing One Verifier

Tab A starts with `state=A, verifier=VA`. Tab B starts with `state=B, verifier=VB` and overwrites `session.lastVerifier`. Callback A arrives first.

**Question:** What can happen and how do you fix it?

**Analysis:** The client might send `verifier=VB` when exchanging A's code, causing PKCE mismatch; sloppy fallback logic could cause code injection/session confusion. Use a pending transaction store keyed by **`state` + browser session**, storing a dedicated verifier/issuer/nonce per flow; consume `state` once.

### Exercise 4 — User Logged In Successfully Yet Denied Consent

The user completed MFA, yet clicks Deny when the app asks for `orders:read`.

**Question:** May the AS issue a code because the user is authenticated?

**Analysis:** No. **Authentication differs from authorization.** Consent/grant denial must produce a safe error response to the verified registered redirect URI when eligible—never issue a code for denied permissions.

### Exercise 5 — Client Requests Scope Outside Registration

Client `dashboard-web` is permitted only `orders:read` yet sends `scope=orders:read orders:refund`. The user still clicks Allow on the consent UI.

**Question:** What should the AS issue?

**Analysis:** The AS must not grant `orders:refund` merely because the request/user consented. Depending on policy, the AS rejects or narrows to the authorized subset; codes/tokens must never carry permissions exceeding client/resource/user policy. Consent never overrides registration ceilings.

### Exercise 6 — Code With Valid Verifier Redeemed Twice

Client redeems `CODE1` with verifier `V1` successfully. The network response drops. Client retries `CODE1` with the same `V1`.

**Question:** May an AT be issued a second time?

**Analysis:** No. PKCE proves binding, yet **authorization codes must be one-time**. The token endpoint rejects consumed codes, and the client follows contract recovery/a new authorization flow; never mint two successors.

### Exercise 7 — Multi-AS Mix-Up

Client stores `state` without storing the expected issuer. A callback code from AS-A gets sent to AS-B's token endpoint.

**Question:** What checks prevent this?

**Analysis:** Store `expectedIssuer` in the transaction, use trusted metadata token endpoints, bind `state`/redirect/AS, and verify **RFC 9207 `iss`** when present, or use equivalent mix-up defenses. Never let callbacks pick issuers from arbitrary parameters.

### Exercise 8 — Role of OIDC `nonce`

The RP sends `scope=openid, nonce=N1`. After token exchange, the ID token carries `nonce=N2` while signature/`iss`/`aud`/`exp` all pass.

**Question:** Should a user session be created?

**Analysis:** If the RP sent `nonce` and the profile requires matching it, **no**. A `nonce` mismatch shows the ID token does not belong to the expected authentication transaction. Validate `nonce` after ID token signature/claims checks, and never replace `nonce` with OAuth `state`.

### Exercise 9 — Tampered PAR `request_uri`

Client pushes an authorization request with `scope=orders:read` to the PAR endpoint and receives `request_uri=R1`. The browser modifies the authorization URL to `request_uri=https://attacker.invalid/request`.

**Question:** Should the AS fetch that URL?

**Analysis:** No. The AS resolves only **trusted AS-issued `request_uri` values** with client binding, TTL, and policy per RFC 9126. Never fetch arbitrary URLs or accept parameters outside the pushed request to escalate scopes.

### Exercise 10 — Validly Signed JAR Requesting Admin Scope

Client signs a JWT Request Object asking for `payments:refund`. Registration allows only `reports:read`.

**Question:** Does the JAR signature suffice for the AS to grant `refund`?

**Analysis:** No. The signature authenticates the Request Object per profile; it **does not grant permissions**. The AS still checks client allowed scopes/resources, user/grant/consent, and risk policy.

### Exercise 11 — OIDC `prompt=none` Without a Session

The browser lacks an OP login session, and the client sends `prompt=none`. The AS plans to log in an anonymous user automatically to preserve UX.

**Question:** Why is this wrong?

**Analysis:** `prompt=none` demands non-interactive processing; when login/consent cannot be satisfied, the OP must return the profile-appropriate error. **Never fabricate authentication** or skip consent.

### Exercise 12 — Backend Receiving an Access Token Instead of a Code

An SPA sends `response_type=token`, and the AS returns an access token via the browser because the library still has implicit flow enabled.

**Question:** Why should this change?

**Analysis:** Tokens in the front channel increase exposure. Per OAuth Security BCP, use **Authorization Code + PKCE** with appropriate client/server token handling; disable unsupported response types and protect codes/`state`/redirect URIs.

### Exercise 13 — Consent CSRF

An attacker forces an AS-logged-in browser to submit `POST /consent` with `transaction_id` of a high-privilege grant, `approved=true`, and `scope=admin`.

**Question:** What must be checked?

**Analysis:** The AS needs CSRF defenses, user-session binding, pending transaction ownership, scopes sourced from trusted server-side state, and consent decisions bounded by policy. A hidden form field must never create grants.

### Exercise 14 — Resource Server Mistakes Authorization Code for an AT

Client sends the code in `Authorization: Bearer` to Orders API. The code is unexpired and from the right client.

**Question:** Can Orders accept it?

**Analysis:** No. Authorization codes are only redeemable at the token endpoint and carry no API access-token semantics. The RS must verify token type/profile, issuer, `aud`, `exp`/scope, and resource permissions.

### Exercise 15 — Redirect Callback Validated Yet Account Lost Permissions

The AS issued a code for `orders:approve`. Before the client redeems the code, an admin revokes `approve` permissions.

**Question:** How should this be handled?

**Analysis:** The AS must remain consistent with **grants/current authorization policy** at redemption/issuance, rejecting or narrowing per contract when privileges are revoked; if ATs were already issued, revocation/online RS permission checks apply per SLA. **Merely holding a code must not bypass policy changes in high-risk workflows.**

### Decision Tree for Validating Authorization Requests

~~~mermaid
flowchart TD
    A["Client initiates authorization request"] --> B{"client_id active and redirect_uri trusted?"}
    B -->|No| X["Local AS error; no untrusted redirect"]
    B -->|Yes| C{"response_type, PKCE, scope/resource valid?"}
    C -->|No| Y["OAuth error to verified redirect if eligible"]
    C -->|Yes| D["Create pending authorization transaction"]
    D --> E{"User authentication meets policy?"}
    E -->|No| F["Login/step-up or OIDC error"]
    E -->|Yes| G{"Consent + user/client grant allowed?"}
    G -->|No| H["access_denied per policy"]
    G -->|Yes| I["Persist one-time code with client/redirect/PKCE/grant"]
    I --> J["Redirect code + state (+iss when used)"]
    J --> K["Client checks state/issuer and exchanges code at token endpoint"]
    K --> L{"Code binding/PKCE/one-time pass?"}
    L -->|No| Z["invalid_grant; no token"]
    L -->|Yes| M["AS issues tokens with right scopes/audience/profile"]
~~~

## Conclusion

**The authorization endpoint is the boundary where the Authorization Server receives an authorization request from an OAuth client via a browser, authenticates the resource owner when needed, evaluates consent and policy, and generates a short-lived authorization code for a specific transaction.** In the modern Authorization Code Flow, this endpoint **is not** where Bearer access tokens are sent directly in URLs for clients to call Resource Servers.

Principles to remember:

- **The authorization endpoint and token endpoint have distinct duties:** the authorization endpoint handles user-agent requests and issues codes; the token endpoint verifies client, code bindings, and PKCE to exchange codes for tokens.
- **A client request is not a granted privilege:** `response_type`, `redirect_uri`, `scope`, `resource`, `prompt`, and other parameters must be verified against client registration, grants, authenticated user, and AS policy.
- **Redirect URIs are security assets:** check registered targets per profile, defending against wildcards/prefixes/open redirects; **never redirect codes or errors to unverified URIs**.
- **`state`, PKCE, issuer, and `nonce` protect different boundaries:** `state` binds callbacks to authorization transactions, PKCE binds codes to verifiers, issuer binding prevents mix-up, and OIDC `nonce` binds authentication responses where applicable.
- **Authentication does not equal consent:** a logged-in or MFA-authenticated user does not mean the client gets every scope/resource.
- **Authorization codes must be short-lived and one-time:** bound to client, redirect URI, PKCE challenge, authorized grant, and issuer; the token endpoint must consume them atomically.
- **The browser front channel risks exposure:** protect callbacks, cookies, referrers, logs, `state`, codes, query/fragment values, and guard against third-party scripts.
- **OIDC is a dedicated authentication layer:** ID tokens must be validated by the RP per profile; they never replace access tokens for Orders API or resource permissions.
- **PAR/JAR can strengthen request integrity and protection**, yet never replace login, consent, redirect URI checks, or allowed scope/resource policies.
- **Framework configuration is only part of the architecture:** production requires durable code/grant persistence, multi-replica consistency, consent CSRF protection, token lifecycle management, revocation, auditing, and security testing.
- **Resource Servers retain independent responsibilities:** once an AT is issued, the RS must verify issuer, audience, token type, expiration, scope, tenant/ownership, and business permissions.

An authorization flow is secure when **the user authenticates validly, the client is verified, the callback is trusted, consent is valid, codes are redeemed at most once, tokens are issued with accurate scopes/audiences, and the Resource Server enforces permissions within the authorized grant**. Those checks must operate cohesively from the browser front channel through the token back channel to API authorization.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization endpoint, authorization code, redirect URI, scope, errors, and token endpoint.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token handling and Resource Server responsibilities.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier`, `S256` challenge, and code interception defense.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): external user-agent, native loopback/custom redirect profiles.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): issuer, `authorization_endpoint`, `token_endpoint`, and trusted discovery.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): intended resource and audience restriction.
- [RFC 9101 — The OAuth 2.0 Authorization Framework: JWT-Secured Authorization Request (JAR)](https://www.rfc-editor.org/rfc/rfc9101): signed Request Objects.
- [RFC 9126 — OAuth 2.0 Pushed Authorization Requests (PAR)](https://www.rfc-editor.org/rfc/rfc9126): pushed `request_uri` and request binding.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): authorization response `iss` and mix-up mitigation.
- [RFC 9396 — OAuth 2.0 Rich Authorization Requests](https://www.rfc-editor.org/rfc/rfc9396): `authorization_details` for structured permissions.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token claims, audience, issuer, scope, and token type.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): redirect/code/PKCE/implicit/mix-up security guidance.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens/grants post-authorization.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS querying token metadata/status per AS policy.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): protecting sender-bound access tokens on token/API requests when applicable.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): Authorization Code Flow, ID token validation, `nonce`, `prompt`, `max_age`, and authentication context.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): OP metadata and trusted endpoint discovery.
- [OAuth 2.0 Multiple Response Type Encoding Practices](https://openid.net/specs/oauth-v2-multiple-response-types-1_0.html): response modes and OIDC response types.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): hardening OAuth clients/AS.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login/session protection.
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF protection on login/consent forms.
- [OWASP Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html): redirect security.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session fixation and cookie protection.
