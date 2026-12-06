# Conceptual OpenID Connect for Identity Authentication

## 1. Needing user authentication, not just permission to call an API

An enterprise runs an order-management portal and a shipping API service. A user opens the portal, clicks **Sign In**, and then wants to view orders belonging to their organization. At least two distinct questions arise:

1. **Who is logging into the portal?** The app needs a trustworthy identity authentication result.
2. **Which orders may that person view or edit?** The API and business system must check permissions on each individual resource.

Building "login" from scratch by forwarding usernames and passwords to every API forces the system to solve many hard problems: password storage, identity verification, multi-factor authentication, session management, permission revocation, single sign-on (SSO), account linking, and credential-theft defense.

**OpenID Connect (OIDC)** solves the core of the first problem: it is an **identity/authentication layer built on top of OAuth 2.0**, enabling an application to receive verifiable information about a **user authentication event** from a trusted **OpenID Provider**. That does not mean OIDC automatically decides who can view every order.

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**. When integrating OIDC, both sides must align on everything involved: **identity issuer, client app, redirect URI, ID Token, token verification, app session, API access token, error codes, security, and compatibility**.

**Core idea:** OIDC tells an application **who just authenticated and via which provider**, whereas **authorization** decides what the application or API may do with resources.

### Learning Objectives

After this lesson, you will be able to:

- Explain the relationship among **OAuth 2.0**, **OpenID Connect**, **authentication**, and **authorization**.
- Distinguish the roles of **OpenID Provider (OP)**, **Relying Party (RP)**, user, and API.
- Understand **ID Tokens** and claims such as `iss`, `sub`, `aud`, `exp`, `iat`, and `nonce`.
- Describe the **Authorization Code + PKCE** flow conceptually along with the roles of `state`, `nonce`, and `code_verifier`.
- Explain why **an ID Token must never be used as an Access Token to authorize API calls**.
- Identify steps for verifying identity, protecting sessions, managing secrets, and handling errors.
- Incorporate OIDC into integration contracts using diagrams, HTTP examples, tests, and checklists.

## 2. Four concepts that must not be equated

| Concept | Question | Example |
| --- | --- | --- |
| **Identification** | Who does the user claim to be? | Entering an email address or username |
| **Authentication** | How did a trusted party verify that identity? | Logging in with password plus MFA at an identity provider |
| **Authorization** | Does the identity/caller have permission to perform the operation? | Only warehouse A admins may approve warehouse A dispatches |
| **Session management** | How does the app maintain login state after authentication? | Secure session cookie bound to the browser |

A successfully authenticated account **is not automatically allowed to read all resources**. For example, an OIDC-authenticated user might only be permitted to view orders for tenant A. The API server still has to enforce access control by **identity, tenant, resource, and action**.

### 2.1. What does OIDC answer?

OIDC provides a protocol for an application to request that a user authenticate at an **OpenID Provider**, receive and validate an **ID Token** and appropriate identity details, and then establish or resume an application session.

In OIDC terminology:

- **End-User:** the user being authenticated.
- **OpenID Provider (OP):** the system authenticating users and issuing identity tokens.
- **Relying Party (RP):** the application trusting the OP's authentication result after thorough validation; in OAuth 2.0 terms, the RP is also a **client**.
- **Authorization Server (AS):** the OAuth component issuing tokens; an OP implements relevant AS functions alongside OIDC capabilities.
- **Resource Server / API:** the resource service protected by access tokens or appropriate authorization mechanisms.

In many systems, the OP and Authorization Server are the same deployed product; even so, the **login application** and the **business API** must handle their own separate responsibilities.

### 2.2. Architecture diagram

~~~mermaid
flowchart LR
    U["User / Browser"] --> RP["Orders Portal (Relying Party)"]
    RP -->|"Login redirect"| OP["OpenID Provider"]
    U -->|"Authenticates directly at OP"| OP
    OP -->|"Authorization code via redirect"| RP
    RP -->|"Exchanges code at token endpoint"| OP
    OP -->|"ID Token and appropriate tokens"| RP
    RP -->|"Established app session"| U
    RP -->|"Access token / appropriate API mechanism"| API["Orders API"]
    API --> DB[("Authorized data")]
~~~

Arrows simplify the conceptual flow; **they do not imply the OP sends the authorization code directly from OP servers to the RP backend without going through the browser**. In standard web login flows, the OP redirects the **user agent** to the registered `redirect_uri`; the app receives the code at the callback and exchanges it over a back-channel connection.

## 3. Where does OIDC differ from OAuth 2.0, API keys, and app sessions?

### 3.1. OAuth 2.0: access delegation mechanism

OAuth 2.0 is an **authorization** framework: a client receives an access token to access a **resource server** according to granted scopes and system policies.

Example of a client authorized to call:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Host: orders-api.example.com
Authorization: Bearer <access-token-for-orders-api>
~~~

The access token helps the API decide whether the request carries valid access rights. **Plain OAuth 2.0 does not define a standard ID Token for clients to prove a user has logged in.**

### 3.2. OIDC: adding the identity authentication layer

OIDC layers additional conventions onto OAuth 2.0, notably:

- The **`openid`** scope indicating an OIDC authentication request.
- An **ID Token** carrying claims about the authenticated user and issuance context.
- Rules for validating the login result via issuer, audience, signature, and timestamps.
- Supporting standards such as **Discovery**, **UserInfo**, and standard identity claims.

**Key distinction:** OIDC builds on OAuth 2.0, yet **Access Tokens and ID Tokens serve different goals, targets, and validation procedures**.

### 3.3. API keys and client credentials are not user authentication

API keys generally identify an **application or integration**, which cannot prove the identity of a logged-in person. Likewise, the OAuth 2.0 **Client Credentials grant** is typically used when one service calls another **without an interactive user**.

For instance, a queue-processing service calling Orders API with a workload-issued access token is **machine-to-machine authorization**; no OIDC ID Token is needed because no End-User is logging in.

| Mechanism | Primary target | Outcome | When it fits |
| --- | --- | --- | --- |
| **OIDC** | User logging into client/RP | ID Token and authentication info, optionally with Access Token | Admin portals, websites, mobile apps needing login |
| **OAuth 2.0** | Client accessing protected resources | Access Token | Delegated API authorization |
| **API key** | App/integration per contract | Key identifying and/or authorizing depending on API | Suitable integrations, usually requiring strict controls |
| **Session cookie** | Login session in the application | Session ID sent via cookie | Maintaining web login state after authentication |
| **Client credentials** | Workload/service | Access Token for service | Server-to-server without an End-User |

A single app can use **OIDC for login**, **cookies to maintain web sessions**, and **OAuth access tokens to call APIs**. Rather than conflicting, those three serve distinct layers.

## 4. What is an ID Token and why is it not a "JWT password"?

An **ID Token** is a security token containing claims about End-User authentication, issued by an OP to a **Relying Party/client**. In OIDC Core, an ID Token is represented as a **JSON Web Token (JWT)** with defined structure and cryptographic validation.

A compact JWT has three dot-separated parts:

~~~text
<base64url-header>.<base64url-payload>.<base64url-signature>
~~~

This is only a structural diagram: **not a real token**. The header and payload are Base64URL-encoded for transport, **which does not mean they are encrypted**. For signed-only JWTs without encryption, anyone holding the token can decode and read the claims inside.

### 4.1. Example ID Token claim contents

~~~json
{
  "iss": "https://login.example.net",
  "sub": "user-7f82",
  "aud": "orders-portal-web",
  "exp": 1795800000,
  "iat": 1795796400,
  "nonce": "nonce-session-42",
  "name": "Nguyễn An",
  "email": "an@example.net",
  "email_verified": true
}
~~~

This is an **illustrative decoded payload for learning**, not a signed JWT and never usable as authentication proof.

| Claim | Conceptual meaning | Validation step / key takeaway |
| --- | --- | --- |
| `iss` | Issuer: the OP that issued the ID Token | Must exactly match an OP issuer trusted and configured by the RP |
| `sub` | Subject identifier of the user at that issuer | Used alongside `iss` to identify the account; never assume it is an email |
| `aud` | Audience: the client the token is intended for | Must include the RP's `client_id`; can be a string or an array |
| `exp` | Expiration timestamp | Must not be expired per time-validation policy |
| `iat` | Issued-at timestamp | Check reasonableness / token age per policy if needed |
| `nonce` | Value bound to the login request if the RP sent a nonce | If sent in the request, must match the stored transaction value |
| `auth_time` | When the End-User actually authenticated at the OP | Critical when recent authentication / step-up is required |
| `azp` | Authorized party when multiple audiences/scopes exist | Must be handled per OIDC validation rules |
| `name` | Display name | Can be missing or change; not an immutable identity key |
| `email` | Email address published by the OP | Can change; not guaranteed globally unique |
| `email_verified` | Email verification status reported by the OP | Not proof the user holds application permissions |

Depending on requested scopes and OP policies, display claims like `name` and `email` may **be omitted**. RPs must not assume they are mandatory unless guaranteed by contract with the OP.

### 4.2. Why is an ID Token not an Access Token?

**An ID Token targets the RP/client** so the RP can verify the authentication event and identify the user. **An Access Token targets the resource server/API** so the API can enforce access rights per authorization contract.

~~~text
ID Token:
    OP -> RP/client
    Purpose: End-User authentication result
    Typical audience: client_id

Access Token:
    Authorization Server -> client -> API
    Purpose: accessing protected resources
    Audience/scope: tailored to resource server
~~~

Never send:

~~~http
GET /v1/orders HTTP/1.1
Authorization: Bearer <id-token>
~~~

expecting the Orders API to accept it. APIs must **accept only access tokens matching the resource server's audience and policy**, never using ID Tokens as API credentials.

Conversely, an RP **cannot verify user login merely by decoding an access token and reading `sub`**: access tokens may be opaque strings or carry claims meant for another target; OIDC specifies validating the ID Token.

### 4.3. Reading claims does not make claims trustworthy

A Base64URL-decoded JSON payload or JWT **is untrusted**. The RP must validate signature, issuer, audience, expiration, and required bindings before treating it as a valid ID Token. Never use `email`, `sub`, `roles`, or `tenant` from an unverified payload to create a session or authorize access.

## 5. Recommended login flow: Authorization Code + PKCE

For modern web applications, SPAs, and mobile apps, the standard secure approach is the **OIDC Authorization Code Flow**, paired with **Proof Key for Code Exchange (PKCE)**.

The flow aims to avoid transmitting ID Tokens or Access Tokens directly on the front-channel via redirect URLs. Instead:

1. The RP creates a login request and **random binding values** for the request.
2. The browser navigates to the OP's authorization endpoint.
3. The user authenticates at the OP.
4. The OP redirects the browser back to `redirect_uri` with an **authorization code**.
5. The RP sends the code and binding proof to the token endpoint over a back-channel connection.
6. The RP receives the ID Token, validates it thoroughly, and creates an application session.
7. Any Access Token issued alongside it is used separately for calling APIs / UserInfo.

### 5.1. Sequence diagram

~~~mermaid
sequenceDiagram
    participant U as Browser / End-User
    participant RP as Orders Portal (RP)
    participant OP as OpenID Provider
    participant API as Orders API
    U->>RP: Open protected page
    RP-->>U: Redirect to authorization endpoint + state, nonce, PKCE
    U->>OP: Follow login redirect
    OP->>U: Authenticate End-User, optionally enforce MFA
    OP-->>U: Redirect back to RP with code + state
    U->>RP: GET callback?code=...&state=...
    RP->>RP: Check state, redirect match, and originating login session
    RP->>OP: POST token endpoint + code + code_verifier
    OP-->>RP: ID Token and granted tokens
    RP->>RP: Validate ID Token, create session
    RP-->>U: Secure session cookie / logged-in page
    RP->>API: Call API with appropriate access token
    API-->>RP: Authorized data
~~~

**Note:** this diagram shows a web app whose backend exchanges the code. For SPAs/mobile apps, where the exchange happens and how tokens are stored differ; you must still protect the code verifier, run validation, and obey client-type constraints. Never assume a browser SPA can keep a **client secret** confidential like a backend server.

### 5.2. Step 1 — Create the login request

The RP generates fresh values for **each login transaction**:

- `state`: random string bound to the session/transaction to prevent login CSRF and correlate the callback.
- `nonce`: random string binding the authentication result to the login request.
- `code_verifier`: high-entropy value kept by the RP/client during the transaction.
- `code_challenge`: value derived from `code_verifier` per PKCE, normally `S256`.

With `S256`, the conceptual formula is:

~~~text
code_challenge = BASE64URL-ENCODE(SHA256(ASCII(code_verifier)))
~~~

Never use `"1234"` or timestamps as real verifiers/nonces/states. They must be generated randomly, scoped to proper lifecycles, and tied to the exact login attempt.

### 5.3. Step 2 — Browser redirects to the OP

Example HTTP request to the authorization endpoint (bracketed values are placeholders):

~~~http
GET /authorize?response_type=code&client_id=orders-portal-web&redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Fcallback&scope=openid%20profile%20email&state=<random-state>&nonce=<random-nonce>&code_challenge=<s256-challenge>&code_challenge_method=S256 HTTP/1.1
Host: login.example.net
~~~

Breakdown:

| Component | Role |
| --- | --- |
| `response_type=code` | Selects the authorization code flow |
| `client_id` | RP application ID registered with the OP |
| `redirect_uri` | Registered callback URI validated by the OP |
| `scope=openid` | Signals an OIDC request; `profile`/`email` request additional claim groups |
| `state` | Ties callback to the login transaction |
| `nonce` | Binds the ID Token to the authentication request |
| `code_challenge`, `code_challenge_method=S256` | Prevents someone who steals the code from exchanging it without the verifier |

These parameters are conceptual examples. When building URLs, clients should use standard **URI/query builders**, percent-encode values properly, and keep tokens/secrets out of logs. The OP must verify `client_id` and redirect URIs against registration policies to prevent arbitrary open redirects.

### 5.4. Step 3 — OP authenticates the user

The OP renders its login screen or uses an existing SSO session, applying MFA, risk policies, and organizational rules as configured. **The RP never needs to collect user passwords**, and ideally never touches credentials used to authenticate at the OP.

Whether the OP enforced MFA or a specific factor **depends on policy and claims**—it cannot be assumed solely because OIDC is used.

### 5.5. Step 4 — OP redirects to callback

After successful authentication and required steps, the browser redirects to the registered callback:

~~~http
HTTP/1.1 302 Found
Location: https://portal.example.com/oidc/callback?code=<short-lived-code>&state=<random-state>
~~~

The **authorization code** is short-lived, bound to the client/redirect, and single-use. The RP must verify `state` matches the original login transaction **before exchanging the code**.

Never treat the mere arrival of a code at the callback as proof of a valid user. The code must be exchanged and the resulting ID Token verified.

### 5.6. Step 5 — Exchange code at token endpoint

The RP backend can send:

~~~http
POST /token HTTP/1.1
Host: login.example.net
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=orders-portal-web&code=<authorization-code>&redirect_uri=https%3A%2F%2Fportal.example.com%2Foidc%2Fcallback&code_verifier=<original-verifier>
~~~

For **confidential clients**, the OP also requires registered client authentication (e.g., private-key client authentication or client secret per policy). **Never put client secrets in browser bundles.** For public clients, PKCE is especially crucial because they cannot hold embedded secrets confidentially.

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "id_token": "<signed-id-token>"
}
~~~

This is a **hypothetical representation**, containing no real tokens. `expires_in` describes the OAuth access token's validity window; **it is not the web session lifetime**. The ID Token carries its own `exp` claim.

### 5.7. Step 6 — Validate and create the RP session

Upon receiving tokens, the RP:

1. Confirms the ID Token came from the **exact OP that started the flow**.
2. Verifies signature, `iss`, `aud`, `exp`, `iat`, and other mandatory constraints.
3. Verifies `nonce` if sent, along with configured claims.
4. Maps `iss + sub` to an internal account or authorized account-provisioning flow.
5. Initializes the **application session** with permissions derived from trusted sources and policy.
6. Redirects the browser to the target view without leaving codes or tokens in navigation URLs.

Only after verification succeeds can the RP treat the login transaction as successful.

## 6. State, nonce, and PKCE defend against three different risks

These three often appear together, yet do not replace one another.

| Value | Where is it sent? | What does the RP use it for? | Primary risk mitigated |
| --- | --- | --- | --- |
| **`state`** | Authorization request; returned in callback | Match against the initiated login transaction bound to browser/session | Login CSRF, cross-transaction response mix-up |
| **`nonce`** | Authorization request; checked inside ID Token if sent | Bind the ID Token to a specific authentication request | Token replay/substitution in login context |
| **`code_verifier`** | Held only by client/RP and sent to token endpoint | Prove the party exchanging the code knows the ephemeral secret behind `code_challenge` | Code thieves cannot easily redeem stolen codes |
| **`code_challenge`** | Authorization request | OP records binding to verifier | Supports PKCE, not a secret |
| **Client authentication** | Token endpoint depending on client type | Authenticates the confidential app itself | Mitigates clients impersonating confidential clients |

### 6.1. State must be bound to the logging-in session

If an attacker tricks a victim's browser into hitting a callback with the attacker's authorization code, an RP that fails to check `state` can log the victim into the attacker's account. That is **login CSRF**, risking users submitting data under the wrong account.

`state` is not just a parameter whose "presence suffices": the RP must store the expected value safely, bind it to the transaction, match it strictly, and make it single-use when appropriate.

### 6.2. Nonce is not a general-purpose form CSRF token

`nonce` binds the **ID Token** to the authentication request. It differs from CSRF tokens used by web apps to protect form/POST submissions over **cookie sessions** after login.

An RP checking `state` accurately while ignoring a sent `nonce` may still leave a gap against token replay/substitution depending on the flow and threat model.

### 6.3. PKCE does not grant API access

PKCE protects the **authorization code exchange**. It does not replace ID Token validation, access token audience checks, or authorization inside Orders API.

For new login flows, **Authorization Code + PKCE (S256)** is a pragmatic choice avoiding front-channel token exposure; never use implicit flow simply because legacy Internet examples do.

## 7. Discovery and JWKS: knowing which provider and which keys to trust

An RP should never guess endpoints or blindly accept whatever issuer appears inside a token. OIDC Discovery publishes metadata for an OP already selected and trusted by the RP.

Example:

~~~http
GET /.well-known/openid-configuration HTTP/1.1
Host: login.example.net
Accept: application/json
~~~

Condensed illustrative response:

~~~json
{
  "issuer": "https://login.example.net",
  "authorization_endpoint": "https://login.example.net/authorize",
  "token_endpoint": "https://login.example.net/token",
  "userinfo_endpoint": "https://login.example.net/userinfo",
  "jwks_uri": "https://login.example.net/keys",
  "response_types_supported": ["code"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
~~~

**Discovery aids configuration**, yet it never means an RP should accept an arbitrary OP supplied in a user request. Allowed issuers, endpoints, and trust constraints must be governed by policy. When issuers include paths, discovery URLs follow spec rules; the example above uses a root issuer for simplicity.

### 7.1. What is JWKS?

A **JSON Web Key Set (JWKS)** is a set of public keys published by the OP so RPs can verify token signatures when using appropriate asymmetric algorithms.

~~~http
GET /keys HTTP/1.1
Host: login.example.net
Accept: application/json
~~~

Illustrative structural response, unusable as real keys:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "kid": "signing-key-2026-11",
      "alg": "RS256",
      "n": "<base64url-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

The RP must fetch keys from the **configured JWKS source of a trusted issuer**, select keys/algorithms per policy, and verify signatures using standard cryptographic libraries. Never fetch from an arbitrary JWKS URL specified by a JWT header or untrusted input.

### 7.2. Key rotation

An OP may **rotate signing keys**, causing newer tokens' `kid` to differ from cached `kid`s. The RP should:

- Cache metadata/JWKS per policy with bounded lifetimes.
- Refresh keys from the trusted issuer upon encountering an unknown `kid`, rate-limiting refreshes so forged tokens cannot flood key fetches.
- Never disable signature checks simply because a key wasn't found.
- Support old/new key overlap windows per OP policy.
- Monitor validation errors after config updates and maintain safe recovery paths.

**OP public keys are not secrets**; client secrets and private keys require completely different protection. However, the endpoint/metadata serving those keys must still be trusted at its **source**.

## 8. Validating the ID Token: what the RP must verify

An ID Token **is trustworthy only after validation** per OIDC, JWT, and provider configuration. Never run `base64Decode(payload)` and trust `email`.

### 8.1. Conceptual validation checklist

1. **Right issuer:** `iss` claim matches the trusted OP issuer configured for this transaction.
2. **Right audience:** `aud` includes the RP's `client_id`; if multiple audiences exist, enforce `azp` and corresponding OIDC rules.
3. **Valid signature:** verified using trusted keys and configured algorithms. Never allow a JWT to choose `alg=none` or a weak algorithm to bypass checks.
4. **Unexpired:** `exp` is valid relative to current server time, with only a small policy-defined clock skew if needed.
5. **Reasonable `iat`:** check issuance timestamp and max token age per policy if applicable.
6. **Matching `nonce`:** if `nonce` was sent in the authorization request, the ID Token value must match the transaction's stored value.
7. **Additional claims:** check `auth_time`, `acr`, `amr`, and RP-specific constraints when mandated by contract.
8. **Right client and response context:** token belongs to the active authorization flow, not swapped from another app.
9. **Right token type:** never accept an access token in place of an ID Token to verify an OIDC login.
10. **Never use unverified claims** for authorization or user mapping.

### 8.2. Scenarios requiring rejection

| Scenario | RP action |
| --- | --- |
| Invalid ID Token signature | Reject authentication, do not create session |
| `iss` points to an untrusted issuer | Reject; never dynamically "discover and trust" new issuers |
| `aud` names another client | Reject to prevent token substitution |
| `exp` is in the past | Reject per time policy |
| `nonce` mismatches active request | Reject, investigate login transaction |
| `sub` missing or invalid | Reject ID Token |
| Signing key missing from trusted JWKS | Never skip signature check; perform bounded key refresh |
| OP returns token after RP cancelled login transaction | Reject results not tied to an active session |

**Never implement JWT verification using manual string parsing or regexes.** Use maintained OIDC/OAuth libraries configured accurately with issuer, client ID, algorithms, and redirect URI, and test against untrusted inputs.

### 8.3. ID Token exp is not perpetual session permission

`exp` governs the token's validity window during verification. Once the RP finishes validation and opens an application session, **session lifetime** must be governed by its own policies (idle timeout, absolute timeout, logout, permission revocation).

An unexpired ID Token does not guarantee the user still holds resource permissions; an expired ID Token does not automatically close every existing RP session. **Session management, token validation, and authorization have separate lifecycles.**

## 9. Scopes, claims, and UserInfo: request only what you need

Common OIDC scopes:

| Scope | Conceptual purpose | Notes |
| --- | --- | --- |
| **`openid`** | Signals an OIDC authentication request | Mandatory for OpenID Connect requests |
| **`profile`** | Requests standard profile claims | Does not guarantee every claim is returned |
| **`email`** | Requests email and verification status if available | Email is neither an immutable identifier nor a permission |
| **`address`** | Requests address claims | May be withheld by consent/policy |
| **`phone`** | Requests phone claims | Does not guarantee phone is present or verified |
| **`offline_access`** | Requests offline access if supported by provider/policy | Does not automatically guarantee a refresh token is issued |

A minimal login might need only:

~~~text
scope=openid
~~~

If the portal needs to display name and email, it can request `profile email` per policy and actual need. **Data minimization principle:** never ask for addresses or phone numbers merely because the system supports them.

### 9.1. UserInfo Endpoint

If supported by the OP, the RP can query the **UserInfo Endpoint** using an **appropriate Access Token** after authentication:

~~~http
GET /userinfo HTTP/1.1
Host: login.example.net
Authorization: Bearer <access-token-for-userinfo>
Accept: application/json
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sub": "user-7f82",
  "name": "Nguyễn An",
  "email": "an@example.net",
  "email_verified": true
}
~~~

The RP must **strictly match `sub` from UserInfo with `sub` from the validated ID Token** for the same login context. If they differ, never merge profile data from two users.

### 9.2. ID Token and UserInfo are not default business authorization sources

`email_verified: true` only states that the OP verified the email under its own rules. It **does not permit** the user to view another tenant's orders.

Likewise, `name` is display data only and must not serve as an account key. Scope `profile` has nothing to do with `orders:write` permission; Orders API authorization is a separate contract.

### 9.3. Should roles/groups be placed in tokens?

Some providers support custom claims for **roles**, **groups**, **tenants**, or policies. If an application relies on them, verify:

- Who issues and is authoritative for this claim?
- Is the claim meant for the **RP** or the **API**?
- Can it become stale after permissions are revoked?
- Within which tenant are role codes meaningful?
- Will large group/permission lists bloat token size?
- When the provider changes schema, how does the client stay compatible?

**No OIDC Core rule mandates that every ID Token carry standard roles or groups.** Authorization contracts must be designed explicitly.

## 10. Durable user identification via issuer + subject

A common integration mistake is using `email` as the sole account key:

~~~text
accounts[email] -> internalUser
~~~

This causes multiple problems:

- Users can change their email address.
- Emails can be recycled or transferred to someone else.
- Two identity providers might assert the same email.
- Providers might omit email or report `email_verified=false`.
- One person might hold multiple accounts/tenants sharing an email.

With OIDC, a far more reliable key is the **`iss + sub` pair**:

~~~json
{
  "externalIdentity": {
    "issuer": "https://login.example.net",
    "subject": "user-7f82"
  },
  "internalUserId": "usr-301"
}
~~~

**`sub` must be scoped by issuer.** Two distinct providers can issue the exact same `sub` string for two completely different people. Using `sub` alone as a global key across multi-issuer systems is therefore unsafe.

### 10.1. Public subjects vs. pairwise subjects

OIDC supports multiple subject identifier types, notably **public** and **pairwise**, serving privacy and account-correlation goals. With pairwise identifiers, the same End-User receives **different `sub` values across RPs in different sector boundaries**.

Never assume "same email implies same `sub`" or "`sub` can track users across every RP." Both OPs and RPs must respect registered subject types and privacy goals.

### 10.2. Account linking requires protective workflows

If a portal lets users link logins from OP A and OP B, never auto-merge accounts merely because both ID Tokens show the same `email`. Linking requires **proper proof of account control**, re-authentication where needed, and takeover-risk checks.

### 10.3. Multi-tenancy: who the user is does not determine which tenant

An employee may belong to multiple organizations. OIDC login only identifies the user; the portal must establish the **active tenant context**, and the API must check permissions on resources within that tenant.

This request:

~~~http
GET /v1/tenants/tenant-b/orders HTTP/1.1
Authorization: Bearer <access-token>
~~~

does not become valid just because the user logged in via OIDC. The API must ensure the token and permissions truly grant access to `tenant-b` orders and each target resource per policy.

## 11. Application sessions, SSO, and logout are separate from tokens

A major benefit of OIDC is enabling **Single Sign-On (SSO)**: multiple RPs rely on one trusted OP, and users can re-authenticate via an existing OP session per policy.

Still, **OP login**, **RP login**, and **API authorization** should not be conflated into a single session:

~~~text
OP Session:     user is authenticated at the identity provider
RP Session:     portal maintains its own session after validating ID Token
Access Token:   permission to call an API per grant/scope and separate lifetime
Refresh Token:  if issued, helps acquire new tokens per policy
~~~

### 11.1. Secure session cookies in web apps

After successful authentication, a backend web RP typically sets a secure session cookie:

~~~http
HTTP/1.1 302 Found
Location: /dashboard
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

Illustrative example; real cookies must meet application policies and constraints. Key attributes:

- **`Secure`**: cookie is sent only over secure channels per browser rules.
- **`HttpOnly`**: browser scripts cannot directly read the cookie value.
- **`SameSite`**: helps mitigate certain cross-site requests, without replacing complete CSRF defenses.
- **`__Host-` prefix**: strengthens path/host/attribute binding per cookie rules where supported.
- **Opaque Session ID**: never place sensitive claims or raw tokens unprotected inside cookies.

Avoid routinely putting ID Tokens or Access Tokens in URLs, analytics, referrers, or local storage. In web applications, the **Backend for Frontend (BFF)** pattern keeps sensitive tokens on the backend while the browser holds only a session cookie, when the architecture permits.

### 11.2. Logging out of the RP does not always log out of the OP

When a user clicks "Sign Out" in the portal:

1. The RP should invalidate its own application session.
2. Handle any RP-stored tokens per policy.
3. If SSO logout at the OP or sibling RPs is required, use logout mechanisms **supported by both the provider and RPs**.
4. APIs/resource servers continue enforcing token and permission checks independently.

Never assume deleting an RP cookie automatically revokes every issued access token or ends sessions across all other apps.

### 11.3. When to refresh sessions and permissions

An ID Token valid at login time does not guarantee the account stays active forever. The portal may require **reauthentication**, account/tenant status checks, and timeout policies. APIs can use short-lived access tokens or dynamic permission checks as warranted.

If permissions are revoked mid-session, the design must define **acceptable propagation delay** before access ceases.

## 12. User authentication differs from service-to-service authentication

Suppose Orders Portal and Logistics API run in the backend:

~~~text
User --OIDC login--> Orders Portal
Orders Portal --API authorization--> Orders API
Nightly sync job --workload credential--> Logistics API
~~~

During login, the RP receives an **ID Token** for the user. When calling APIs, the resource server needs an **Access Token with matching audience**, or an environment-appropriate authentication/authorization mechanism. In the nightly sync job, there may be **no End-User**, so client credentials or workload identity apply per contract.

### 12.1. How to propagate user identity to APIs

If an API needs to verify permissions on behalf of a user, the architecture can issue an **API-targeted Access Token** through an appropriate OAuth flow. The API validates issuer, audience, expiry, scopes/claims, or introspection per policy.

Never "reuse the ID Token as an Access Token" to save a design step. ID Tokens target the RP's `aud` and carry different permission semantics; if an API accepts tokens with the wrong audience, **confused deputy** or token substitution vulnerabilities arise.

### 12.2. Access Tokens can be opaque or JWT

Never assume every access token is a decodable JWT. Issuers may use:

- **Opaque access tokens**: verified by APIs via introspection or integrated lookups.
- **JWT access tokens**: verified by APIs via signature, issuer, audience, expiration, and appropriate claims/scopes.

API contracts must specify **exact access token validation rules**, separate from how the RP validates OIDC ID Tokens.

### 12.3. 401 and 403 at resource servers

Example API call without a valid access token:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-access-token",
  "title": "Unable to authenticate caller",
  "status": 401
}
~~~

If the token is valid yet the caller **lacks permission** to view the order, the API can return **403 Forbidden** (or `404` in some cases to avoid disclosing resource existence).

**API `401`/`403` reflects access token and API permission checks**, not directly whether the OP logged the End-User in successfully.

## 13. Protecting secrets and tokens in OIDC integrations

Even though OIDC spares the RP from collecting user passwords, the app still holds other **secrets and tokens** requiring protection.

| Item | How to protect it? | Why? |
| --- | --- | --- |
| Confidential client **client secret** | Secret manager, narrow access, rotation, never in frontend | Can impersonate the client at the token endpoint |
| Client auth **private key** | Key store/HSM, rotation, never logged | Cryptographic proof of client identity |
| **Authorization code** | Short-lived/single-use only, protect callback, prevent URL/log leaks | Can be exploited under matching conditions |
| **PKCE code verifier** | High-entropy value, transaction-bound, short-lived secret | Protects authorization code exchange |
| **ID Token** | Never log/share blindly, validate before trusting | Contains identity info and authentication result |
| **Access Token** | Protect like a bearer credential, keep out of URLs/logs | Grants API access |
| **Refresh Token** | Store securely, rotate/revoke per provider | Can mint new access tokens over longer spans |
| **Session cookie** | Secure, HttpOnly, SameSite, and matching policies | Sustains application login session |
| **`state` / `nonce`** | Random, transaction-bound, validated then invalidated | Defends against mix-ups and replay |

### 13.1. HTTPS and redirect URIs

OIDC relies heavily on exchange integrity and confidentiality. Enforce **HTTPS/TLS** on the OP, token endpoint, production callbacks, and APIs; follow narrow local-development loopback exceptions when allowed by spec/policy rather than opening wild redirects.

Redirect URIs must be **registered and matched strictly per policy** at the OP. Never allow open redirects on the RP or redirect URIs containing caller-controlled URLs. A callback redirected to an attacker site can leak authorization codes or transaction state.

### 13.2. Never put tokens in URLs or logs

URLs pass through history, reverse proxies, analytics, referrers, access logs, and support tools. Avoid:

~~~text
https://portal.example.com/dashboard?id_token=<jwt>
https://portal.example.com/orders?access_token=<token>
~~~

Use cookies/sessions or headers/bodies on the right protocol channels. When logging, prefer **request IDs / correlation IDs**, non-secret issuer/client names, statuses, and error codes; mask or strip codes, access tokens, refresh tokens, ID Tokens, and secrets.

### 13.3. Minimize personal data

Claims like `name`, `email`, `phone_number`, `address`, and groups can be personal data. Store and process them strictly according to purpose, retention, access policies, and organizational data-protection rules. Never dump raw token payloads into error messages or support UIs.

## 14. Ensuring authentication assurance levels when needed: auth_time, acr, amr

Not every OIDC login provides the same level of assurance. For example, an admin portal may require recent re-authentication or stronger authentication before approving payment disbursements.

Relevant claims:

- **`auth_time`**: timestamp when the user actually authenticated at the OP.
- **`acr`**: *Authentication Context Class Reference*, indicating the authentication assurance class/context per supported convention.
- **`amr`**: *Authentication Methods References*, a list of recorded authentication methods using system-published identifiers.

Illustrative payload:

~~~json
{
  "iss": "https://login.example.net",
  "sub": "user-7f82",
  "aud": "orders-portal-web",
  "exp": 1795800000,
  "iat": 1795796400,
  "auth_time": 1795796300,
  "acr": "urn:example:assurance:strong",
  "amr": ["pwd", "otp"]
}
~~~

`acr` here is an organization-defined value, **not a global guarantee of MFA**. An RP can act on it only when it understands the trusted OP's issuance policy and claim definitions.

### 14.1. max_age and recent authentication requirements

OIDC supports `max_age` so an RP can require the user to have authenticated within a recent window in seconds. When `max_age` is requested per OIDC, the ID Token must include `auth_time` for RP verification.

For example, a sensitive operation requiring authentication within the last 5 minutes:

~~~text
max_age=300
~~~

The RP must not equate `iat` (when the token was issued) with `auth_time` (when the user actually authenticated at the OP). A fresh token can be minted from an older SSO session if policy permits.

### 14.2. MFA and step-up are more than checking a string

A requirement that "MFA must be used" needs an **explicit assurance policy**, OP signals, and RP enforcement. Simply seeing a string inside `amr` is insufficient if the RP does not know how the provider defines it or whether it applies to the active session/transaction.

## 15. OIDC errors differ from business API permission errors

Real integrations have multiple failure points:

1. **Authorization request:** user denies, invalid state, or OP requires interaction.
2. **Token exchange:** code expired, reused, wrong verifier, or client authentication failed.
3. **ID Token validation:** bad signature, issuer, audience, expiry, or nonce.
4. **UserInfo:** invalid access token, network error, or `sub` mismatch.
5. **RP application:** invalid account linking, locked internal user, or session creation error.
6. **Resource server:** access token not meant for API or caller lacks permissions.

These failures must be distinguished so the client knows whether **the user needs to log in again**, **the system needs a config fix**, or **the API validly denied permissions**.

### 15.1. User denies or cancels login

The OP can redirect the browser back to the redirect URI with OAuth/OIDC error parameters:

~~~http
HTTP/1.1 302 Found
Location: https://portal.example.com/oidc/callback?error=access_denied&state=<original-state>
~~~

The RP must **verify `state`** even on error responses where applicable, show a safe message, and never open a session from a failed login. Never assume all OP errors arrive as JSON HTTP responses.

### 15.2. Invalid authorization code

The token endpoint can return an OAuth error:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_grant",
  "error_description": "Authorization code is invalid or expired."
}
~~~

Error descriptions are illustrative. If a code was already redeemed once or the PKCE verifier was wrong, **do not retry endlessly with the same code**. The RP typically needs to **start a new login transaction** or fix misconfiguration.

### 15.3. ID Token verification failure

This is an **authentication security failure**: the RP must never "temporarily allow login" by skipping signature, `aud`, or `nonce` checks. Show a generic error and log safely. If JWKS lacks a new key due to rotation, perform a policy-governed refresh from the trusted issuer and retry verification—never load keys from untrusted sources.

### 15.4. API returns 401 or 403 after user logged in

A successful OIDC login **does not guarantee** the Orders API access token is unexpired, matches audience, or holds sufficient permissions. The RP must separately handle **obtaining a valid API access token** vs. **lacking resource permissions**.

| Scenario | Interpretation | Recommended action |
| --- | --- | --- |
| `access_denied` during login | User/OP refused request | Create no session; let user act appropriately |
| `invalid_grant` at token endpoint | Invalid/expired code, verifier, or redirect | Never repeat old code; check flow or restart login |
| `invalid_client` | Misconfigured client authentication/secret | Fix config/secret; do not loop user prompts |
| Bad ID Token signature/issuer/audience | Cannot trust auth result | Reject session and investigate |
| UserInfo `sub` differs from ID Token | Inconsistent identity data | Refuse merging information |
| API 401 | Missing/expired/invalid access token | Obtain valid API token per workflow; bounded retry if appropriate |
| API 403 | Token/identity lacks resource permission | Stop and handle permission issue; do not blindly refresh |
| OP temporarily unavailable | Infrastructure failure | Bounded technical retries on safe steps; never replay single-use codes |

**Never echo user passwords or tokens in error responses** for debugging convenience. Error contracts for the RP and API may use Problem Details, whereas **OP authorization/token endpoints follow OAuth/OIDC error formats**, not necessarily the same JSON error structure as business APIs.

## 16. Contract pattern when Portal uses OIDC and Orders API uses OAuth

### 16.1. Contracts that must be declared

| Link | What must be agreed |
| --- | --- |
| **RP ↔ OP** | Issuer, client ID, client type, redirect URI, scopes, authorization/token endpoints, JWKS, algorithms, PKCE, client authentication |
| **Browser ↔ RP** | Login redirect, callback, session cookies, CSRF, timeouts, logout, displayed errors |
| **RP ↔ Orders API** | Access token audience, scopes/permissions, resource authorization, HTTP status codes, Error Contract |
| **OP ↔ API** | How API validates access tokens, issuer, public keys or introspection, claim semantics |
| **RP ↔ internal data** | `iss+sub` mapping, tenants, roles, account lifecycle, permission checks |
| **Operations** | Key/secret rotation, monitoring, log redaction, clock skew, availability, incident response |

**Missing any piece can still cause integration failures** even when the browser shows "Login Successful."

### 16.2. OpenAPI describing API protection with access tokens

The OpenAPI 3.1 snippet below **illustrates OAuth access tokens for the API**, not the entire OIDC login flow:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://login.example.net/authorize
          tokenUrl: https://login.example.net/token
          scopes:
            orders:read: Read authorized orders
            orders:write: Modify authorized orders
paths:
  /v1/orders:
    get:
      security:
        - ordersOAuth: [orders:read]
      responses:
        "200":
          description: List of orders within permission scope
        "401":
          description: Invalid access token
        "403":
          description: Insufficient permissions on resource
~~~

This is a condensed example; implementations must verify real URIs, scopes, and issuance mechanisms exist. **The `orders:read` scope is not a standard OIDC scope** and is not automatically granted after `openid`; it is an application-defined API scope.

OpenAPI security schemes describe access token requirements, yet **do not replace** OIDC Discovery config, ID Token validation, cookies/sessions, or per-order authorization across the RP and resource server.

## 17. End-to-end scenario: warehouse staff logs in and approves orders

Suppose a company operates a Portal for warehouse employees to log in. The organization's OP handles authentication; Portal manages web sessions; Orders API manages order data.

### 17.1. Illustrative contract

- **Issuer:** `https://login.example.net`.
- **RP client ID:** `orders-portal-web`.
- **Redirect URI:** `https://portal.example.com/oidc/callback`.
- **Login flow:** Authorization Code + PKCE S256, with per-transaction state and nonce.
- **Subject key:** `iss + sub` linked to `internalUserId`.
- **Portal session:** secure cookie; session timeout and logout per policy.
- **Orders API:** API-targeted access token and `orders:read` permission per policy.
- **Tenant/warehouse:** verified at Orders API on every request.
- **Sensitive approvals:** may require re-authentication or an appropriate assurance level.
- **All tokens/secrets:** never logged, with lifecycle and rotation management.

This is a **learning contract**, not a default configuration for any real provider.

### 17.2. Proper flow

1. Employee opens `/orders` on Portal with no session yet.
2. Portal generates `state`, `nonce`, and PKCE verifier/challenge, redirecting the browser to the OP.
3. OP authenticates the employee under organizational policy.
4. Browser returns to callback with code and state; RP checks `state`.
5. RP exchanges code, receives ID Token, and verifies signature, `iss`, `aud`, `exp`, and `nonce`.
6. RP maps `iss+sub` to internal account `usr-301`, resolving warehouse/tenant from authoritative sources.
7. RP sets a secure session cookie; **never sends the ID Token to Orders API**.
8. When viewing orders, Portal uses an appropriate API access token; Orders API validates the token and per-order permissions.
9. If the user only has warehouse A access, requests for warehouse B receive `403` or `404` per policy.
10. On logout, RP closes its session and runs supported logout/revocation steps if required by contract.

### 17.3. Two seemingly similar situations with different root causes

**Case A — invalid login:** The ID Token carries `aud` for another application. Portal **must not create a session** even though the token has a valid signature from the same OP.

**Case B — valid login, lacking permissions:** The ID Token is valid and the employee has a session, yet Orders API returns `403` for an order in warehouse B. Portal **must not bypass this** merely because the user logged in via OIDC.

Users might report both as "cannot view orders," yet the fixes differ: **authentication validation/config** vs. **business authorization**.

### 17.4. Metadata and logs for investigation

Safe values to log per policy include: correlation ID, request ID, configured issuer/client ID, `invalid_grant` errors, generalized audience-mismatch errors, internal account mapping results, and API error codes.

**Never log full ID Tokens, Access Tokens, authorization codes, refresh tokens, client secrets, session cookies, or password details.** If tracing claim errors is needed, use minimal redacted data with strict log access controls.

## 18. OIDC and security boundary test matrix

| Scenario | Expected result |
| --- | --- |
| Valid `openid` and code flow | RP validates ID Token then creates session for the right user |
| `state` mismatch | Callback rejected; code not blindly exchanged |
| `nonce` mismatch in ID Token | Login rejected |
| Wrong PKCE `code_verifier` | Token exchange fails; no session created |
| Reused authorization code | No new session issued from old code |
| Unregistered redirect URI | OP rejects or refuses redirect |
| ID Token `iss` from untrusted provider | RP rejects |
| ID Token `aud` for another client | RP rejects |
| Expired ID Token `exp` | RP rejects per policy |
| JWT uses disallowed `alg=none` | RP rejects; signature never skipped |
| JWKS key rotation | RP refreshes keys from trusted issuer per policy and continues verifying |
| UserInfo `sub` differs from ID Token | Profiles not merged |
| ID Token lacks email | RP handles per policy; never sets `sub=email` |
| User changes email | `iss+sub` mapping remains accurate per policy |
| Two issuers produce identical `sub` | Accounts never merged into one |
| Valid login, API called with ID Token | API rejects wrong token purpose/audience |
| Valid access token lacking scope/permission | API returns `403` or policy-defined outcome |
| Session cookie deleted | RP prompts re-authentication per policy |
| User logs out of RP | RP session invalidated; do not assume all tokens/provider sessions are revoked |
| `max_age` requires recent auth | RP checks `auth_time` and forces re-authentication when needed |
| OP `invalid_grant` error | Never endlessly retry the same authorization code |
| Tokens/secrets in URLs or logs | Security tests detect and eliminate leaks |
| Requests targeting different tenants | API verifies per-resource permissions, never trusting `sub` alone |

Build tests covering both **happy paths and intentional failures**, especially issuer, audience, nonce, key rotation, session fixation, and authorization.

## 19. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "OAuth 2.0 is the standard login protocol." | OAuth is an authorization framework; OIDC adds the identity authentication layer |
| "Logging in with OIDC gives full API permissions." | OIDC authenticates the user; APIs still enforce per-resource authorization |
| "ID Tokens and Access Tokens differ only in name." | Purposes, audiences, and validation rules differ |
| "Decoding a JWT payload means the token is verified." | Must check signature, issuer, audience, timestamps, and other constraints |
| "If the token has `email`, use email permanently as primary key." | Base account mapping on `iss+sub`; emails can change |
| "Identical `sub` across OPs means the same person." | Subjects are issuer-scoped; different OPs can collide |
| "State, nonce, and PKCE are all the same." | They protect distinct aspects of the flow |
| "With PKCE, skip ID Token validation." | PKCE only protects code exchange, not identity verification |
| "Every app needs a `client_secret` embedded in frontend code." | Public clients cannot keep embedded secrets; use PKCE and matching architectures |
| "Passing `openid profile email` guarantees every claim is returned." | Claims depend on provider, consent, and policy |
| "`email_verified=true` means permission to view all orders." | Not proof of business permissions |
| "Every JWT is an ID Token." | JWT is a format; JWT access tokens and other tokens serve distinct roles |
| "Every access token is a JWT." | Access tokens can be opaque and verified via other mechanisms |
| "Using SSO means every app shares one session." | OP, RP, and APIs have independent session/token lifecycles |
| "Deleting the RP cookie logs out of everything." | Logout/revocation across provider and apps needs dedicated handling |
| "As long as the ID Token is unexpired, the employee keeps access." | Permissions can be revoked or altered mid-session |
| "Unknown `kid`? Disable verification to avoid errors." | Refresh keys from the trusted issuer or reject |
| "The OP decides tenants and per-order permissions for APIs." | Authorization belongs explicitly at the resource/application layer |
| "MFA is guaranteed simply by using OIDC." | Verify assurance policies, context, and matching assurance claims |
| "Callback redirects can point to arbitrary URLs." | Register and validate redirect URIs to prevent leaking codes |

## 20. Self-check questions

**Question 1.** A user logs in via an OP; Portal receives a valid ID Token. Does that mean Orders API must allow viewing every order?

**Answer:** No. OIDC authenticates identity for the RP; the API must still verify access tokens, scopes/permissions, and per-resource/tenant rules.

**Question 2.** Why is `aud` on an ID Token important?

**Answer:** It specifies which client the ID Token is meant for. Tokens issued for another application must not be accepted to create this RP's session, even with a valid signature and issuer.

**Question 3.** Are `state`, `nonce`, and PKCE `code_verifier` interchangeable?

**Answer:** No. `state` binds the callback to the login transaction, `nonce` binds the ID Token to the authentication request, and `code_verifier` proves the party exchanging the code initiated PKCE.

**Question 4.** Why not use `email` as the sole external identity key?

**Answer:** Emails can change, be recycled, or match across OPs; a more durable key is the verified `issuer + subject` pair alongside an account-linking policy.

**Question 5.** A JWT has plausible `iss` and `sub` values but lacks a valid signature. Can a session be created?

**Answer:** No. Unverified claims are untrusted; reject them and never treat them as identity.

**Question 6.** Portal wants to call Orders API; should it send the ID Token or an Access Token?

**Answer:** An Access Token with the right audience, purpose, and permissions for Orders API. The ID Token is for the RP to verify user authentication.

**Question 7.** Can a browser SPA hide a `client_secret` inside its JavaScript bundle?

**Answer:** No. Users/attackers can inspect the bundle; an SPA is a public client regarding secret confidentiality. Use the code flow + PKCE and appropriate token storage architecture.

**Question 8.** An access token expires while the user still holds an RP session cookie. Does that automatically mean the RP session expired?

**Answer:** No. Access tokens and RP sessions have separate lifecycles. The RP may obtain a new token per policy or prompt re-authentication; never conflate their lifetimes.

**Question 9.** The token endpoint returns `invalid_grant` because the authorization code was already used. Should the client retry the same code 20 times?

**Answer:** No. Codes are normally single-use; start a new login transaction or fix the flow/config bug.

**Question 10.** Does seeing `amr: ["pwd","otp"]` let you claim "compliant with all MFA standards"?

**Answer:** No. You must understand the provider's policy, claim definitions, and the RP's assurance requirements; OIDC does not enforce identical assurances across all OPs.

## 21. Checklist for secure and compatible OpenID Connect integration

- [ ] **Clear purpose:** OIDC authenticates the End-User; API authorization is designed separately.
- [ ] **Trusted issuers and OPs** are configured/selected per policy, never read arbitrarily from untrusted requests.
- [ ] **Client IDs, client types, and redirect URIs** are registered and strictly validated.
- [ ] **Authorization Code + PKCE S256** is applied according to client type and security requirements.
- [ ] **State, nonce, and code verifiers** are sufficiently random, bound to login transactions, and validated properly.
- [ ] **`openid` scope** is present; extra scopes/claims are requested only when needed.
- [ ] **Code exchange** hits the exact token endpoint with proper client authentication and zero secret leaks.
- [ ] **ID Token validation** checks signature, issuer, audience, `exp`, `nonce`, and related rules.
- [ ] **JWKS and key rotation** rely only on trusted sources, with bounded caching/refresh.
- [ ] **Never send ID Tokens as Access Tokens** to business APIs.
- [ ] **APIs validate access tokens** for issuer, audience, lifetime, scope, and resource permissions.
- [ ] **UserInfo `sub` is matched** against the ID Token if UserInfo is used.
- [ ] **Account mapping uses `iss+sub`**, never email as a global identifier.
- [ ] **Account linking and multi-tenancy** enforce proper authorization and verification workflows.
- [ ] **Web sessions** use Secure/HttpOnly/SameSite cookies, CSRF defenses, and explicit TTL/logout policies.
- [ ] **Client secrets, refresh tokens, and private keys** follow lifecycle/rotation rules without frontend or log exposure.
- [ ] **HTTPS/TLS** protects exchanges; redirect URIs and callbacks prevent open redirects.
- [ ] **Logout, SSO, token revocation, and permission removal** have dedicated lifecycle policies.
- [ ] For sensitive operations, **`max_age`/`auth_time`/`acr`/`amr`** follow explicit assurance policies.
- [ ] **Error contracts** separate login cancellation, token endpoint errors, ID Token validation, and API `401`/`403`.
- [ ] **OpenAPI**, provider metadata, API permissions, and HTTP examples stay consistent with implementation.
- [ ] **Tests** cover wrong issuer/audience, replay, bad state/nonce, bad PKCE, key rotation, UserInfo mismatch, and tenant access.
- [ ] Changes to **issuer, keys, algorithms, claim schemas, scopes, or session policies** are reviewed for compatibility and security.

## 22. Conclusion

**OpenID Connect enables an application to authenticate users by trusting a properly configured and thoroughly verified OpenID Provider.** At the heart of OIDC is the **ID Token** and a protocol ensuring authentication results bind to the client and login transaction. OAuth 2.0 supplies the token-exchange and authorization foundation, yet **OIDC authentication does not replace API authorization**.

In a trustworthy integration, the RP uses an appropriate flow such as **Authorization Code + PKCE**, validates **state, nonce, signature, issuer, audience, and ID Token expiration**, maps identities via **`iss+sub`**, protects **sessions, secrets, and tokens**, and relies on resource servers to check **access tokens and per-resource permissions**.

Together, these practices form a **communication contract** among application, provider, and API—allowing systems to scale from a single login portal to multi-tenancy, SSO, multiple apps, and partners without equating "logged in" with "allowed to do everything."

**Guiding references:** *OpenID Connect Core 1.0* (Authentication and ID Token Validation); *OpenID Connect Discovery 1.0*; RFC 6749 (*OAuth 2.0 Authorization Framework*); RFC 7636 (*PKCE*); RFC 7519 (*JSON Web Token*); RFC 7517 (*JSON Web Key*); RFC 8414 (*OAuth 2.0 Authorization Server Metadata*); RFC 6750 (*Bearer Token Usage*); OpenAPI Specification 3.1. All URIs, issuers, tokens, claims, policies, and error responses in this lesson are educational examples, not default configurations for any real system or provider.
