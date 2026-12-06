# Distinguishing Cookies, Sessions, and Authentication Tokens

In web applications, the three terms **cookie**, **session**, and **authentication token** are frequently spoken in one breath: "after login the server sets a cookie," "the session expired," "send the token to the API." Without separating these concepts cleanly, developers easily fall into thinking **a cookie itself is proof of login**, **a session always lives inside a cookie**, or **a JWT always means the system has no sessions**. None of those three assumptions holds across all architectures.

Look at a post-login request:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=opaque-random-session-id

```

and another API request:

```http
GET /api/me HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer opaque-access-token

```

**Both can authenticate the same user**, yet credential transport, validation method, and lifecycle management differ. A cookie is an **HTTP/browser mechanism for storing and attaching name/value pairs**; a session is an **application-managed interaction context**; a token is a **credential or carrier of assertions/claims** accepted by a verifier under defined rules. An unpredictable SID inside a cookie is also **a bearer credential/token in the broad sense**, even though it is not a JWT.

This lesson sits in the **Cookies and State** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Following the module's goal, we trace the HTTP request–response path across URLs, methods, status codes, headers, bodies, HTTP versions, and connections; analyzing caching, redirects, content negotiation, CORS, and transport errors. This lesson focuses on **distinguishing the three concepts and picking the right model per client type**, rather than declaring one mechanism best in every case.

After this lesson, you will be able to:

1. Separate **cookie storage/transport**, **session state**, and **tokens/credentials** without conflating transport with verification.
2. Read `Set-Cookie` responses, `Cookie` requests, and `Authorization` request headers.
3. Describe how **opaque session IDs backed by a session store**, **opaque access tokens with introspection/lookup**, and **signed JWTs carrying claims** operate.
4. Distinguish **access tokens**, **refresh tokens**, **ID tokens**, and **CSRF tokens** by role, audience, and lifecycle.
5. Understand why **JWT is a format**, Bearer is a **credential usage scheme**, and OAuth 2.0/OIDC are **protocol suites/flows**—not synonyms.
6. Evaluate **TTLs, rotation, revocation, logout, multi-device usage, disabled accounts, and changed permissions**.
7. Choose among **HttpOnly cookies**, **`Authorization` headers**, BFFs, and hybrid models according to trust boundaries.
8. Analyze **Secure, HttpOnly, SameSite, CORS, CSRF, XSS, audience/scope, and authorization** independently.
9. Interpret HTTP `401`/`403`, redirects, caching, and timeouts without mistaking cookie errors for token validation errors.
10. Practice with DevTools, cURL, Java HttpClient, and Jakarta Servlet.

## 1. Defining the three concepts

| Term | Nature | Example | Who Controls Validity? |
|---|---|---|---|
| **HTTP cookie** | `name=value` pair and metadata in user agent; sent back per URL/context | `locale=vi`, `__Host-sid=R1` | Browser decides storage/selection/sending; server decides which values to trust |
| **Session** | Interaction/authentication context spanning requests | Session record `R1 -> user u42`; login context | Application, session manager, or auth service |
| **Session ID (SID)** | Identifier/reference pointing to a session | Random string `R1` | Backend verifies against store |
| **Authentication credential/token** | Proof submitted to authenticate or access per scheme | Opaque bearer token, JWT access token, SID | Resource/auth server per contract |
| **Authorization decision** | Decision whether caller may act on a resource | Can user u42 view invoice 42? | Backend/resource server |
| **Identity claim** | Information describing a subject, requiring validation | `sub` inside a signed token | Token validator/identity provider and app |

**Cookies do not have to carry credentials**: `theme=dark` is a preference. **Sessions do not have to use cookies**: an opaque handle can ride a custom header or another channel. **Tokens do not have to be JWTs or live in cookies**: OAuth access tokens can be opaque, and JWTs can travel via `Authorization` or cookies if the architecture chooses so.

### 1.1. Separating three questions

- **Where is it stored/sent?** Cookie jar, Authorization header, in-memory client state, native-app secure storage.
- **What is the value?** Random opaque ID, bearer token, signed JWT, sender-constrained token, preference.
- **How does the server verify it?** Session store lookup, introspection, signature+claims validation, revocation/version check, domain authorization.

Never use "cookie auth" as a definition of **token format**. It mainly describes **how the browser transports the credential**.

## 2. Three independent axes: container, credential, state

Conceptual diagram:

```mermaid
flowchart TD
    B["Browser / Client"] -->|"Cookie or Authorization header"| C["Credential: SID / opaque token / JWT"]
    C --> V{"How verified?"}
    V -->|"Server state lookup"| S["Session store: user, expiry, revoke"]
    V -->|"Introspection"| I["Authorization server / token store"]
    V -->|"Verify signature + claims"| J["JWT validator"]
    S --> A["Authenticated identity/context"]
    I --> A
    J --> A
    A --> Z["Resource authorization: scope + ownership + policy"]
    Z --> R["HTTP response"]
```

One application can simultaneously use:

- **Browser → BFF**: HttpOnly cookie holding an SID; BFF queries session store.
- **BFF → backend API**: Bearer access token in `Authorization` on server-to-server requests.
- **Mobile → API**: access token in platform secure storage, transmitted via Authorization header.
- **Public GET**: no credential at all, serving public resources only.

### 2.1. Never infer identity from connections

HTTP/1.1 keep-alive, HTTP/2 multiplexed streams, and HTTP/3 QUIC connection IDs **are not application login sessions**. Clients can open new connections and still send cookies/tokens; proxies pool connections. The backend must authenticate and authorize on every protected request.

### 2.2. HTTP is inherently request–response

"Stateless HTTP" does not mean a server **cannot store state**. It simply lacks a built-in mandatory mechanism to persist logins across requests. Applications build auth state at their own layer via sessions, tokens, or both.

## 3. Cookies in HTTP: response Set-Cookie and request Cookie

A server can return two cookies:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Set-Cookie: __Host-sid=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Secure; SameSite=Lax; Max-Age=2592000
Cache-Control: no-store

{"authenticated":true}
```

A subsequent request to the matching host/path:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-session-id; locale=vi

```

**`Set-Cookie` is a response header**, carrying attributes too. **`Cookie` is a request header**, carrying name/value pairs chosen by the browser. Requests **do not repeat** `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, or `Max-Age`.

### 3.1. The cookie jar belongs to the client

Browsers store cookies alongside their metadata:

| Attribute | Primary Effect |
|---|---|
| `Domain` or **host-only** | Which request hosts are eligible to receive the cookie |
| `Path` | Which request paths match |
| `Secure` | Sent only over channels user agent deems secure, typically HTTPS |
| `HttpOnly` | Restricts page-side APIs like `document.cookie` from reading/modifying credential |
| `SameSite=Strict/Lax/None` | Restricts sending in certain site contexts |
| `Max-Age` / `Expires` | Cookie lifetime in browser jar |
| `Partitioned` if supported | Adds partition key bound to top-level site/context |

Browser policies also factor in third-party blocking, user settings, and prefix constraints like `__Host-`. **Cookies are not an inaccessible vault**; receiving servers, proxies, and privileged tools can inspect credentials in HTTP messages.

### 3.2. A preference cookie is not authentication

```http
Cookie: theme=dark; locale=vi
```

The server can use these two values to pick UI appearance. Yet a client-sent cookie `role=admin` **cannot serve as an authorization basis** without server signing/verification and proper policy. **The client controls request data.**

### 3.3. Never fold multiple Set-Cookie headers with commas

```http
Set-Cookie: __Host-sid=R1; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000
```

Keep each Set-Cookie field separate; never fold arbitrarily into a comma-separated list. The `Expires=Wed, 09 Jun 2027 10:18:14 GMT` attribute even has a comma inside.

### 3.4. JavaScript cannot read Set-Cookie via Fetch

```javascript
const response = await fetch("/api/me", {
  credentials: "same-origin"
});
console.log(response.headers.get("Set-Cookie")); // null in browser Fetch
```

Browsers filter `Set-Cookie` from `Response.headers` exposed to scripts, **even when the browser processed the cookie**. If the SID has `HttpOnly`, `document.cookie` hides the SID too. Use Network/Storage DevTools instead of removing HttpOnly to debug.

## 4. A session is an "interaction state," not a specific cookie

A **server-side session** is typically a backend-managed record:

```text
sessionIdHash: H(R1)
userId: u42
authenticatedAt: ...
lastQualifiedActivityAt: ...
idleDeadline: ...
absoluteDeadline: ...
revoked: false
authLevel: password+mfa
```

The browser holds only `R1`. When a request carries `Cookie: __Host-sid=R1`, the backend **looks up and validates the record**.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Session store
    B->>A: POST /login (credentials)
    A->>A: Verify credentials
    A->>S: Create record with random SID R1
    S-->>A: Persisted
    A-->>B: 303 Set-Cookie sid=R1; HttpOnly; Secure
    B->>A: GET /account + Cookie sid=R1
    A->>S: Lookup R1, check TTL/revocation
    S-->>A: Identity and session state
    A->>A: Check resource permissions
    A-->>B: 200 account page
```

**No cookie does not necessarily mean no session**: native apps can send an SID via a dedicated header per contract, though cookies prevail in browsers. **Having a cookie does not necessarily mean a valid session**: the SID may be wrong, revoked, or expired.

### 4.1. Sessions can be anonymous

A website can create an anonymous session to hold a CSRF challenge or pre-login wizard state. When the user logs in, **regenerate/rotate the SID** to stop attackers from fixing an anonymous SID and inheriting the authenticated session (**session fixation**).

### 4.2. Sessions are not the entire business database

Never use SessionRecord as the sole database for orders, inventory, profiles, or ledgers. Business state belongs in domain persistence with dedicated transactions/idempotency and authorization. Sessions hold only identity and short-term context as appropriate.

### 4.3. Storage is an architectural choice

Sessions can reside in process memory, Redis, databases, or a centralized auth service. Across multiple application instances, share/sync the store or route accordingly. Sticky sessions do not guarantee session survival across node failures.

## 5. Tokens are credentials: opaque is not synonymous with JWT

The word **token** has a broad security meaning: a value issued and used under a protocol/contract to prove authority or reference state. In HTTP APIs, two common forms appear:

**Opaque token:**

```text
A1stVgYb... (unpredictable secret string, no claims readable by the client)
```

**JWT (JSON Web Token):**

```text
base64url(header).base64url(payload).base64url(signature)
```

For a standard signed JWT (compact JWS), the three parts hold header, claims, and signature. This is a **token format**, not a rule that all tokens are JWTs or all JWTs are access tokens.

### 5.1. An SID can be a bearer token in the broad sense

If the server accepts "anyone presenting a valid SID receives the corresponding identity," the SID acts as a **bearer credential**. Thus **session** and **token** are not strictly opposing choices: a session is often **accessed via an opaque SID token**.

### 5.2. An opaque access token is not necessarily a session ID

An authorization server can issue an opaque string carrying audience/scope/expiry, which a resource server **introspects or looks up** to learn validity and permissions. It remains an **access token**, without needing to carry a web app's session record like an SID.

### 5.3. Tokens do not prove trustworthiness by name or format

Client sends:

```http
Authorization: Bearer some-token-value
```

The backend must never infer a token is valid just from `Bearer` or seeing three dot-separated segments. Verify against scheme, issuer/audience, expiry, signature (if JWT), scope, revocation, and resource permissions.

## 6. Authentication, authorization, and session continuity

Three related yet distinct problems:

1. **Authentication:** who/what is presenting proof of identity? Password/MFA login or token validation establishes identity.
2. **Session continuity:** how do subsequent requests tie back to that authenticated context? E.g., an SID pointing to a session record or an active token.
3. **Authorization:** what can that identity do to a specific resource?

Suppose the server verifies user `u42`. That is **not enough** to read `GET /invoices/900` if the invoice belongs to someone else:

```http
GET /invoices/900 HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=valid-sid

```

If the user is authenticated yet lacks permission, return `403 Forbidden` (or `404` when intentionally hiding resource existence). Never treat a succeeding session lookup as universal permission across all users' resources.

### 6.1. Claims are issued data, not the final authorization policy

A token carrying `roles` or `scope` serves as input to permission checks, yet the backend must also verify:

- Is the token **allowed at this API** (audience)?
- Does scope permit the operation?
- Does the resource belong to the user/tenant?
- Was the account/role revoked or did policy change?
- Is the authentication level sufficient (step-up MFA)?

**Stale role claims in a JWT might not reflect recently revoked permissions** unless the backend has matching update/revocation checks.

## 7. JWT: format, signing, encryption, and limits

A signed JWT typically looks like:

```text
header = {"alg":"RS256","typ":"JWT"}
payload = {
  "iss":"https://auth.example.com",
  "sub":"u42",
  "aud":"https://api.example.com",
  "exp":1796000000,
  "iat":1795996400,
  "scope":"orders:read"
}
signature = sign(header.payload, trusted_private_key)
```

This is **pseudodata, not a valid JWT**. `exp` and `iat` are numeric timestamps per JWT spec; values here are illustrative only. A JWT access token must have its signature and claims verified by the resource server per token profile/issuer contract.

### 7.1. Signed does not mean encrypted

In a standard **JWS-signed JWT**, header and payload are **Base64url-encoded**, not encrypted. Anyone holding the token can decode and read the claims (without any key), though they cannot alter them while keeping a valid signature. **Never put passwords, raw secrets, or avoidable PII in JWT claims.**

JWT also has an encrypted **JWE** form when content confidentiality is required by design, yet that is a distinct mechanism/format requiring separate key management and validation. **Never claim all JWTs are encrypted.**

### 7.2. Never blindly trust alg/kid from the token

A secure JWT validator must:

1. Accept only **algorithms** explicitly configured for that issuer/token type.
2. Fetch public/secret keys from trusted sources, binding keys to the right issuer/tenant.
3. Reject empty signatures/`alg=none` outside specially contracted mechanisms.
4. Verify `iss`, `aud`, `exp`, `nbf`, and required claims per profile.
5. Never use header `kid`/URLs to read local files or fetch arbitrary untrusted keys.
6. Keep tokens meant for this API separate from tokens for other services (**token substitution**).
7. Enforce authz, rate limits, and supplementary revocation policies.

```mermaid
flowchart TD
    T["Request Authorization: Bearer JWT"] --> P["Parse token + expected profile"]
    P --> S{"Signature and alg/key valid?"}
    S -->|No| X["Reject"]
    S -->|Yes| C{"iss/aud/exp/nbf/scope match?"}
    C -->|No| X
    C -->|Yes| R{"Revocation/subject status and resource rights?"}
    R -->|No| F["Deny"]
    R -->|Yes| O["Serve authorized operation"]
```

### 7.3. JWTs do not have to be completely stateless

Resource servers can verify signatures **without querying a session store on every request**, yet still need dynamic data authorization, key rotation, issuer metadata, revocation lists, token versions, or account-disabled checks. Token verification may be partially stateless, not "a system with zero state."

## 8. Distinguishing access tokens, refresh tokens, ID tokens, and CSRF tokens

| Token | Purpose | Recipient / Audience | Used to Call Business APIs? |
|---|---|---|---|
| **Access token** | Grants resource access within defined scope | Resource/API server | **Yes**, if audience/scope match |
| **Refresh token** | Requests a fresh access token per permitted flow | Authorization server/token endpoint | **Never send directly to business APIs** |
| **ID token (OIDC)** | Conveys authentication event & identity info to OIDC client | OIDC relying party/client | **Never substitute for access token** |
| **Session ID** | References app login/session state | App/session validator | Can be used at app per cookie-session contract |
| **CSRF token** | Proves request ties to origin/session under CSRF defense | App CSRF validator | **Not a login/authorization credential** |
| **One-time login/reset token** | Performs bounded recovery/confirmation action | Specific endpoint | Never replace session/API access tokens |

**All of these can look like strings of characters**, yet their purpose, audience, and lifetimes differ. **Never swap them** merely because a header or API accepts a string.

### 8.1. Access tokens

An API receives:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer access-token-for-orders-api

```

The token can be opaque or a JWT. The resource server must verify per token type and audience. `scope=orders:read` does not let a user view everyone else's orders; resource ownership/tenant checks remain necessary.

### 8.2. Refresh tokens

Refresh tokens normally have different lifetimes and protections from access tokens, and can be **rotated** to detect reuse per profile. Because they can mint fresh credentials, their lifecycle is more sensitive. Never send them to business resource APIs or expose them to JS/browser logs unnecessarily.

### 8.3. ID tokens

OIDC ID tokens allow the **client to verify an identity/authentication event**, checking issuer, audience, signature, expiration, and nonce when required by the flow. They **are not access tokens for arbitrary APIs**. An API must not accept an ID token as a Bearer access credential merely because it contains `sub`.

### 8.4. CSRF tokens

A CSRF token can be read by the frontend and sent in a custom header/form so the server checks intent/context, while the SID stays in an **HttpOnly cookie**. A CSRF token **neither proves the user logged in** nor grants resource permissions.

## 9. Where credentials travel: Cookie or Authorization?

Two examples:

**Cookie-based session:**

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=R1

```

**Bearer access token:**

```http
GET /api/me HTTP/1.1
Host: api.example.com
Authorization: Bearer T1

```

Both are **HTTP request headers**; they differ in how browsers manage them and how backends interpret values.

| Aspect | Cookie Holding SID/Token | `Authorization: Bearer` |
|---|---|---|
| Browser attaches credential automatically? | **Possibly** per cookie jar/URL/Fetch credentials/policy | **Not via cookie jar**; client/app supplies header |
| How set | Server `Set-Cookie` response or eligible API cookie | Client code/protocol supplies token in request |
| JavaScript reads credential? | HttpOnly blocks page APIs from reading that cookie | If JS holds the Bearer token, JS can access its value |
| CSRF risk | Higher due to ambient credential; needs CSRF controls | Depends on storage/sending; JS-attached header tokens do not ride plain HTML forms |
| XSS risk | XSS can **session-ride** despite HttpOnly | XSS can steal token if JS stores/holds it |
| CORS | Needed when scripts read cross-origin responses; credentials mode matters | CORS/preflight when browser calls cross-origin |
| Revocation | Depends on backend session/token model | Depends on token model; header itself does not decide |
| Native/mobile | Cookie jar usable per contract | Authorization is very common |
| BFF | Browser cookies to BFF | BFF commonly uses Authorization to internal APIs |

### 9.1. Never put tokens in URLs without a dedicated standard reason

Anti-pattern example:

```http
GET /api/me?access_token=secret HTTP/1.1
Host: api.example.com

```

Tokens in URLs risk leaking via logs, history, analytics/referrers, and observers. For access tokens, prefer `Authorization` per scheme over HTTPS; special protocol exceptions exist, yet never use query strings as your default.

### 9.2. Authorization headers also need TLS

`Authorization: Bearer ...` does not encrypt the token itself. Use HTTPS/TLS, validate certificates/hostnames, restrict logging, and never forward tokens to untrusted hosts/redirects.

## 10. Storing a JWT inside an HttpOnly cookie

You might have a cookie:

```http
Set-Cookie: __Host-access=jwt-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

Browser sends:

```http
Cookie: __Host-access=jwt-value
```

The backend reads the cookie and validates the JWT. **A JWT does not lose its token nature just by riding in a cookie**, nor does a cookie turn a JWT into an opaque session ID. `Secure`, `HttpOnly`, and `SameSite` govern browser cookie handling, while `iss`/`aud`/`exp`/signature govern token validation.

### 10.1. Cookies holding JWTs still carry CSRF risk

Because the browser automatically sends cookies to matching endpoints, attackers can trigger cross-site requests without reading the JWT. SameSite/CSRF/Origin controls are still needed per threat model. Moving an access token from `Authorization` to a cookie shifts CSRF/XSS trade-offs rather than **making everything automatically safer**.

### 10.2. Never stuff bloated claims into cookies

Large JWTs bloat `Cookie` headers across many requests, increasing HTTP/1.1 header overhead, HTTP/2/3 compression state, and risking `431 Request Header Fields Too Large` or proxy limits. Short opaque SIDs excel in compactness; JWTs offer self-contained claims in certain architectures. That is a trade-off, not a theorem that one is always better.

### 10.3. Signed JWTs do not revoke instantaneously

If a JWT has 15 minutes left on `exp`, and the server verifies only signature/`exp` **without a denylist/version/account-status check**, a token issued prior to logout remains acceptable until expiry. **Deleting the browser cookie deletes only that client's local copy**, not revoking an already-leaked token.


## 11. Three-layer lifecycle: cookies, sessions, and tokens run on separate clocks

All three mechanisms can coexist while expiring in **three different places**:

1. **Browser cookie expiry**: `Max-Age` or `Expires`; browsers may delete early due to policy/user action.
2. **Server-side session expiry**: idle deadline, absolute deadline, and revocation.
3. **Token lifetime**: `exp`/`nbf` or expiry in token store/introspection, alongside revocation and issuer policy.

```http
Set-Cookie: __Host-sid=R1; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=604800
```

This cookie asks the browser to store it for ~**7 days**. The server may accept R1 for only **30 minutes idle** or **12 hours absolute**, regardless of the cookie. If a JWT inside a cookie has `exp` in 15 minutes, the token expires before the cookie.

### 11.1. Matrix of commonly confused scenarios

| On Client | On Server / Inside Token | What Happens |
|---|---|---|
| Cookie SID alive | Session record valid, authorized | Request can succeed |
| Cookie SID alive | Session expired/revoked | Backend rejects |
| Cookie SID gone | Session record alive | Browser usually omits credential |
| Cookie holding JWT alive | JWT `exp` passed | Resource server rejects token |
| Bearer header has access token | Token revoked/denylisted | Resource server rejects if checking revocation |
| Refresh token valid | Access token expired | Client can request fresh access token per flow |
| Access token unexpired | Account disabled | Backend needs matching user-status/revocation policy |
| Cookie holds preference | No login session | Cookie creates no authentication |

### 11.2. Session cookies are not server sessions

A cookie without valid persistent expiry is a "session cookie" per browser policy. Browsers may restore it after restarts or session restore. **Closing a tab does not ensure the backend revokes the session.**

### 11.3. Renewal is not synonymous with rotation

- **Cookie renewal**: fresh `Set-Cookie` response; browser updates cookie age.
- **Idle TTL extension**: backend updates session store per qualified activity.
- **SID rotation**: generates R2, transfers state/revokes R1 per policy.
- **Access token refresh**: uses refresh credential to obtain a new access token.
- **Refresh token rotation**: issues a new refresh token and invalidates the old one per profile.

Never lump all of these into a single "refresh cookie" button; each carries its own threat model and races.

## 12. Creating and using server-side sessions over HTTP

Example login flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Web App
    participant S as Session Store
    B->>A: POST /login with credentials
    A->>A: Authenticate + rate limit + MFA if needed
    A->>S: Rotate anonymous SID; create R1 -> userId
    S-->>A: Record persisted
    A-->>B: 303 + Set-Cookie sid=R1; Secure; HttpOnly
    B->>A: GET /account + Cookie sid=R1
    A->>S: Lookup R1, TTL/revoke checks
    S-->>A: Identity + session context
    A->>A: Authorize user for resource
    A-->>B: 200 account page
```

### 12.1. SIDs must be unpredictable

Generate SIDs using a **CSPRNG**. Common choices are 16–32 random bytes (128–256 bits of entropy) Base64url/hex-encoded—never user ID + timestamp or sequential counters. Encoding **adds no entropy**.

### 12.2. Regenerate on login to block session fixation

If an anonymous SID A existed pre-login, the server must **rotate/regenerate the SID** after credentials pass verification and before attaching authenticated rights. Upgrading anonymous A to authenticated without changing ID lets an attacker who knew A try hijacking the session.

### 12.3. Never place SIDs in URLs

```text
Avoid: https://app.example.com/account?sid=real-secret
```

SIDs/tokens in URLs risk appearing in history, logs, analytics, bookmarks, referrers, and screenshots. Use properly flagged cookies or Authorization headers per API contract.

### 12.4. Lookup does not automatically grant access

Finding `R1 -> u42` still requires verifying read rights for `/orders/42`, tenant/ownership, account status, and authentication level. **Cookie = session lookup handle, not an "allowed everything" signature.**

## 13. Access-token flows and refresh-token flows over HTTP

A compliant SPA/native/BFF/client obtains access tokens from an authorization server via OAuth/OIDC flows and sends them to resource servers. **Never invent an ad-hoc OAuth grant via an arbitrary POST lacking state/PKCE/redirect URI constraints.**

Example access request:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer access-token-for-orders-api
Accept: application/json

```

API returns data if token is valid and authorized:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"orders":[{"id":"O-101"}]}
```

### 13.1. Refresh tokens go only to the matching token endpoint

A token endpoint can receive a form request (general OAuth 2.0 syntax, not replacing real client authentication/PKCE/token-binding requirements):

```http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=synthetic-refresh-secret
```

In production, the token endpoint must use HTTPS, client authentication/binding as applicable, refresh-token protection, and rate limiting. Examples use **unprivileged synthetic credentials**; never print real refresh tokens into terminals/logs.

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"access_token":"synthetic-access-token","token_type":"Bearer","expires_in":900}
```

If policy uses refresh-token rotation, the response may also return a new refresh token while the server revokes the old one. Never assume every provider returns a refresh token on every refresh; follow the token endpoint contract and security BCPs.

### 13.2. Never send refresh tokens to business APIs

Wrong:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer synthetic-refresh-secret

```

Refresh credentials are meant for **authorization servers/token endpoints**, not as access tokens for audience `api.example.com`. Resource servers must reject tokens with wrong type/audience.

### 13.3. Bearer vs sender-constrained tokens

`Authorization: Bearer` means anyone possessing a valid token value can present it under the scheme. Some deployments use **sender-constrained tokens** like DPoP/mTLS under other profiles, requiring additional key-binding proof. **Never apply Bearer assumptions blindly to every OAuth token type**, nor assume all access tokens are JWTs.

## 14. Logout and revocation differ by credential model

**Logout is more than clearing UI state.** You must specify exactly which credentials expire, on which servers, and within what time window.

### 14.1. Opaque SID with server-side store

A clean HTTP logout:

```http
POST /logout HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=R1
Origin: https://app.example.com
Content-Length: 0

```

Backend revokes/removes the R1 record and returns:

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

- **Backend revocation** stops R1 from being accepted anywhere, even if copied to another client.
- **Set-Cookie Max-Age=0** makes the browser drop the matching-scope cookie, stopping dead R1 sends.
- `204` **has no response body**.
- For browser forms, a server may choose `303 See Other` to the login page instead of 204, per contract.

### 14.2. Signed access JWT without revocation lookup

If an API checks only signature and `exp`, a JWT issued before logout **remains valid until expiry** absent a denylist/token version/account-status check. Clearing cookies/local storage **does not invalidate an exposed token copy**.

Options per threat model:

- Short-lived access tokens.
- Revoking/rotating refresh tokens to block minting new access tokens.
- Revocation lists or per-account token generations/not-before timestamps.
- Token introspection/centralized validation when immediate revocation is needed.
- Key rotation for severe incidents within scope, weighing fleet-wide impact.

### 14.3. Revoking a refresh token does not necessarily revoke a live access token

If a refresh credential is revoked while an access token still has 5 minutes on `exp` and the API validates JWTs offline, that access token remains usable for 5 minutes. This **revocation lag** must be designed/accepted per risk; never claim "logout revokes all tokens instantaneously" without matching checks.

### 14.4. App logout differs from Identity Provider logout

In SSO/OIDC, an app can revoke its local session while the IdP still keeps a login cookie. A returning user may re-authenticate silently via the IdP. **Application logout**, **IdP logout**, **federated logout**, and **OAuth token revocation** are related yet distinct flows.

### 14.5. Never use GET for logout

GET requires **safe semantics** per HTTP. If `GET /logout` revokes a session, crawlers, link previews, or externally triggered requests can cause unintended logouts. Use POST or an appropriate unsafe method with CSRF/Origin controls and repeat-call policies.

## 15. Multi-device usage, account changes, and session/token revoke-all

A user might hold:

```text
u42
  Laptop browser: session R1 (valid)
  Mobile browser: session R2 (valid)
  Native app: refresh token family F3 (valid)
  Access token T4 (expires in 8 minutes)
  Old device: session R0 (revoked)
```

Clearing a cookie on the laptop **cannot reach out from that response to clear phone cookies or native-app credentials**.

### 15.1. "Log out current device"

Revoke R1 and its associated credential family if policy dictates. R2/F3 can continue if that is the contract. The backend must track which session/device context is being revoked.

### 15.2. "Log out everywhere"

May require:

1. Revoking all session records belonging to the user.
2. Revoking refresh-token families/remember-me credentials.
3. Bumping per-user session generation or not-before timestamps.
4. Affecting live access tokens per revocation/introspection capability.
5. Clarifying whether third-party integrations/IdP sessions fall inside revoke-all scope.

### 15.3. Password changes and revoking permissions

HTTP does not automatically revoke SIDs/tokens when a user changes passwords or loses roles. Apps need security-event handling and aligned validators. If a JWT embeds an old role, resource servers need mechanisms to handle stale permissions on sensitive resources.

### 15.4. Refresh token rotation and reuse detection

Under some profiles, a previously used refresh token is marked invalid. If presented again, the authorization server treats it as suspected compromise, revokes the token family, and forces re-login. Handle races between valid concurrent refreshes, retries, and offline clients rather than blindly locking everything on any duplicate use without policy.

## 16. XSS and CSRF: how credential storage shifts attack surfaces

| Storage / Transport | Notable Risks | Additional Mitigations |
|---|---|---|
| SID in **HttpOnly Secure cookie** | Browser auto-attaches credential; CSRF / XSS session riding | SameSite, CSRF token, Origin, XSS defense, authz |
| JWT access token in **HttpOnly cookie** | Similar ambient-credential traits to SID; token may leak in server/logs | Token validation, CSRF, CSP/XSS protection |
| Access token in **JS memory** | XSS can access runtime and call APIs | XSS defense, short lifetime, CSP, BFF if suited |
| Access token in **localStorage** | XSS scripts read/persist tokens easily; persists across reloads | Limit for high-value credentials; prefer safer architectures per threat model |
| Authorization header via **server-side BFF** | Browser holds no downstream tokens, yet BFF still faces CSRF/XSS session riding | HttpOnly SID, CSRF/Origin, backend authorization |
| Token in URL | Risks leaking in logs/history/referrers | Avoid by default; use proper response modes/headers |

### 16.1. What does HttpOnly help with?

`HttpOnly` stops page scripts from reading that cookie via `document.cookie` and standard cookie APIs. Yet an XSS script **can still call `fetch("/api/transfer")`**, have the browser attach the valid cookie, and read same-origin responses. **HttpOnly closes one credential-theft path; it does not fix XSS.**

### 16.2. What does Secure help with?

`Secure` limits browsers to sending cookies over channels deemed secure; pair with HTTPS/TLS and certificate verification. It **does not encrypt cookies in the browser jar** and does not hide credentials from authorized reverse proxies/TLS endpoints.

### 16.3. What does SameSite help with?

`SameSite=Lax/Strict` curbs some cross-site requests, yet:

- Lax exempts certain **top-level cross-site safe navigations**.
- Cross-origin sibling subdomains that are **same-site** can still issue requests.
- Some flows need `None; Secure`, facing third-party blocking.
- SameSite does not govern JS-attached Bearer tokens in headers.
- CORS does not automatically block all CSRF requests.

### 16.4. Never decide CSRF risk solely by "is a cookie used?"

Native apps might manage cookies manually; browser scripts can submit forms to cookie-authenticated endpoints. Defend against CSRF based on **automatic credential attachment and initiator trust**, not framework labels.

## 17. Same-site differs from same-origin: SPAs and sibling APIs

Suppose:

```text
Frontend: https://app.example.com
API:      https://api.example.com
```

Both URLs are typically **same-site** under schemeful site `https://example.com` yet **cross-origin** due to differing hosts. CORS governs browser-script cross-origin response reads; SameSite is part of cookie selection; both are independent of server-side authentication.

### 17.1. API issuing a host-only session cookie

Response from API:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-apiSid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
Cache-Control: no-store

{"authenticated":true}
```

This cookie belongs to **api.example.com**, not app.example.com, provided the API host issued it and the browser accepted it.

Browser SPA calls:

```javascript
const response = await fetch("https://api.example.com/me", {
  credentials: "include",
  headers: { Accept: "application/json" }
});
```

`credentials: "include"` lets the browser consider cross-origin credentials, yet **never overrides Domain/Path, Secure, SameSite, expiry, partitioning, or third-party blocking**.

### 17.2. CORS is not a session validator

`Access-Control-Allow-Origin: https://app.example.com` and `Access-Control-Allow-Credentials: true` let scripts read credentialed responses when remaining CORS conditions pass. They do not prove the SID exists, the token is valid, or the user is authorized. **The backend must still validate credentials and authorize every request.**

### 17.3. Tokens in Authorization can trigger preflights

A cross-origin browser request carrying an `Authorization` header normally triggers a CORS preflight with `Access-Control-Request-Headers: authorization`. A succeeding `OPTIONS` preflight does not prove the resource server accepted the Bearer token; the actual request still needs authn/authz.

### 17.4. Never drop all cookies to SameSite=None over a CORS error

If a host-only cookie sits on app while the target is api, `SameSite=None` **does not move the cookie across hosts**. If Fetch uses default `credentials: "same-origin"`, changing cookie attributes will not make the browser send it cross-origin. Identify the exact failing layer.

## 18. OAuth 2.0, OpenID Connect, and local application sessions

Three layers often appear together:

1. **OIDC/OAuth flow** at identity/authorization provider: verifies user and issues authorization code/tokens per protocol.
2. **Application session** post-callback: app creates a local SID in an HttpOnly cookie.
3. **API access token**: BFF or client sends access token with matching audience/scope to resource server.

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Web App/BFF
    participant I as Identity Provider
    participant A as API
    B->>W: GET /account (no app session yet)
    W-->>B: Redirect to IdP with state + PKCE per flow
    B->>I: Authorization request/login
    I-->>B: Redirect to callback code + state
    B->>W: GET /callback?code=...&state=...
    W->>I: Back-channel code exchange
    I-->>W: Validated tokens
    W->>W: Verify state, issuer, ID token if used
    W-->>B: Set-Cookie app SID=R1; HttpOnly; Secure
    B->>W: GET /api/orders + app SID
    W->>A: GET /orders + API access token
    A-->>W: Orders for authorized caller
    W-->>B: Filtered JSON response
```

This diagram is a **high-level model**; OIDC/OAuth flows impose many rules on redirect URIs, client types, code/PKCE, token binding, and validation. Never implement authorization code flows by copying a diagram while skipping standards/security BCPs.

### 18.1. IdP cookies and app session cookies are not the same

An IdP at `auth.example.com` has its own host-only cookie. The app at `app.example.com` creates its own cookie/session; the IdP cookie does not become the app SID merely because both hosts share a site. SSO is an **identity exchange/verification protocol**, not blindly sharing one cookie across subdomains.

### 18.2. Use tokens for their intended audience

An access token issued for `api.example.com` must not be reused by the app to call `billing.example.net` unless the token grants matching audience/scope. An ID token issued to an OIDC client **must never substitute for an access token** at a resource server.

### 18.3. Callbacks and SameSite

`SameSite=Lax` can carry required correlation cookies on certain **cross-site top-level GET callbacks**, whereas **cross-site `form_post` callbacks** omit explicit Lax cookies. Align response mode and correlation policies rather than switching all session cookies to `None` without assessing CSRF/third-party policies.

## 19. BFF (Backend for Frontend) combining sessions and tokens

A BFF on the frontend origin can hold an **application session** via an HttpOnly cookie and manage access/refresh tokens **on the backend**, keeping downstream tokens out of browser JavaScript.

```mermaid
flowchart LR
    B["Browser: HttpOnly SID cookie"] -->|"HTTPS same-origin requests"| F["BFF"]
    F -->|"SID lookup"| S["Server-side session store"]
    F -->|"Authorization: Bearer access token"| A["Resource API"]
    A -->|"Authorized representation"| F
    F -->|"Filtered response"| B
```

### 19.1. Benefits

- Keeps downstream tokens out of browser JS.
- Simplifies CORS on browser→BFF traffic via same-origin.
- Runs refresh-token rotation server-side per contract.
- Supports fast session revocation and centralized policy enforcement.

### 19.2. Limitations

- XSS can still **call BFF APIs with auto-attached cookies**.
- CSRF still needs defense for unsafe operations.
- The BFF must enforce authorization rather than blindly forwarding every user request.
- The token/session store becomes a high-value target needing encryption/access controls/log redaction.
- A BFF does not automatically make payment POSTs idempotent or replace cache policies.

### 19.3. Choosing BFF vs direct SPA tokens

This is a decision about **trust boundaries, UX, cross-origin constraints, threat models, and operations**, not "JWTs are always best for SPAs" or "cookies are always safest." If an SPA holds tokens directly, design token storage/refresh/rotation and XSS defense carefully; if using a BFF, invest in server state/availability, CSRF, and authz.

## 20. Comparing architectural choices by goal

| Model | Characteristics | Pros | Main Trade-offs |
|---|---|---|---|
| **Web app + opaque SID HttpOnly cookie** | Session store lookup per request | Fast revocation, compact, browser-simple | Store availability/scale, CSRF/XSS session riding |
| **SPA + BFF session cookie; BFF holds tokens** | Browser sees session, BFF calls API | Keeps API tokens out of JS | BFF state/operations, CSRF/authz |
| **Native/mobile + OAuth access token** | Authorization header; OS secure storage | Suits clients without browser cookie jars | Token rotation/storage/revocation and API authz |
| **API + opaque access token introspection** | Resource server queries token service | Centralized revocation/metadata | Lookup latency/service dependency |
| **API + signed JWT access token** | Local signature/claims validation | Avoids lookup on some requests | Revocation lag, key management, token size/stale claims |
| **JWT inside HttpOnly cookie** | Browser auto-sends JWT | Hidden from direct JS reads, no custom header | Cookie-style CSRF risk, expiry/revocation still needed |
| **Machine-to-machine credentials** | OAuth client credentials/mTLS per contract | Not tied to browser user sessions | Client auth, secret/key rotation, service authz |

**Never choose solely by what technology is "popular."** Answer who the client is, who issues the credential, who verifies it, whether immediate revocation is required, how sensitive the data is, and whether the backend has a reliable state store/identity service.


## 21. HTTP status codes when cookies, sessions, or tokens fail

**Never equate "no cookie sent" with "expired access token" or "lacks permission."** Inspect the actual request, credential type, and verification point.

| Outcome | Common Interpretation | What to Check |
|---|---|---|
| **`200 OK`** | Request succeeded per contract | Was resource authorized and representation right for user? |
| **`204 No Content`** | Operation succeeded, no response body | Was login/logout state actually updated? |
| **`302`/`303`** | Redirect, usable in browser login/PRG | `Location`, method post-redirect, Set-Cookie |
| **`400 Bad Request`** | Syntax/contract error, malformed token/cookie per API | Header/body parsing and client bug |
| **`401 Unauthorized`** | Lacks valid credentials for protected resource | Scheme/challenge, cookie/token presence, expiry/revoke |
| **`403 Forbidden`** | Caller unauthorized for resource/operation | Scope, tenant, ownership, role, policy |
| **`404 Not Found`** | Resource absent or hidden per policy | Never assume login state from status alone |
| **`429 Too Many Requests`** | Login/token/refresh rate limited | `Retry-After` if present; avoid aggressive retries |
| **`431 Request Header Fields Too Large`** | Cookie/Authorization headers exceed limit | Cookie count/size, JWT size/proxy caps |
| **`500 Internal Server Error`** | Backend failure | Do not assume credential was wrong |
| **`502 Bad Gateway`** | Gateway received invalid upstream response | Routing/proxy/upstream |
| **`503 Service Unavailable`** | Service or session store temporarily unavailable | Fail-closed, retry policy |
| **`504 Gateway Timeout`** | Gateway did not receive upstream response in time | Operation may have committed |

### 21.1. 401 in Bearer APIs should include WWW-Authenticate

Example fitting an API that **genuinely supports Bearer**:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Invalid access token","status":401}
```

Per HTTP semantics, `401` responses need **`WWW-Authenticate` with an appropriate challenge**. For custom cookie-session systems, many web apps redirect HTML pages to `/login`; if an API uses `401`, design a consistent authentication challenge/contract. **Never advertise a Bearer challenge if the endpoint does not actually support Bearer.**

### 21.2. 403 for Bearer tokens lacking scope

An API may return:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Insufficient scope","status":403}
```

`scope=orders:write` hints at the needed API scope, yet the resource server must still check **resource ownership, tenant, and policy**, not just a scope string.

### 21.3. Expired tokens differ from missing permissions

An expired token `exp` or revoked SID is typically an **authentication failure**; a valid token missing `orders:write` or belonging to a user who does not own the order is an **authorization failure**. Exact status codes follow protocol/API contracts, yet never "fix" `403` by removing permission checks.

### 21.4. Never retry infinitely on 401

A frontend can try refreshing an expired access token per protocol. If refresh fails, break the loop, clear auth UI state, and prompt the user to log in again per policy. **Never spin infinitely between refresh and retry**, generating load and hiding disabled accounts.

## 22. Redirects, login, SSO, and credential leakage

Servers can return **303 See Other** after POST login:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=R1; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

The browser handles `Set-Cookie` on 3xx per policy, then sends GET to `/account`, selecting cookies for the target URL/context.

### 22.1. Redirect statuses and methods

| Status | Key Point |
|---|---|
| `301 Moved Permanently` | Permanent redirect, legacy compatibility rules for POST |
| `302 Found` | Temporary redirect, some clients convert POST to GET |
| `303 See Other` | Commonly used for **Post/Redirect/Get** |
| `307 Temporary Redirect` | Preserves method and body when following |
| `308 Permanent Redirect` | Preserves method and body, permanent |

A client auto-following **307/308** after a password-bearing login POST to an untrusted host or HTTP downgrade can leak the body. A `Secure` cookie does not protect passwords in the **request body**. Restrict redirect hosts and TLS; never enable unchecked redirect auto-following on credentialed requests.

### 22.2. Cookies do not auto-transfer from IdP to app

A host-only cookie of `auth.example.com` is not sent automatically to `app.example.com`. In OIDC, the redirect carries authorization code/state per flow; the app processes it and creates its **own local session cookie** if needed. Never share an SID across subdomains via `Domain=example.com` without an appropriate threat model and session manager.

### 22.3. Never put access tokens in URLs by default

Modern OAuth/OIDC flows typically use authorization code + PKCE for browser-based/public clients per security guidance. Avoid designs that place long-lived access tokens in queries/history/logs/referrers. Authorization responses and back-channel token exchanges must follow the protocol rather than inventing redirects carrying bearer secrets.

### 22.4. Tokens must not auto-forward to new hosts

An HTTP client should control whether `Authorization` headers are preserved across cross-origin redirects; never copy credentials to an untrusted origin's `Location`. Browsers and libraries differ; verify behavior and **set an explicit redirect policy**.

## 23. Caching with Cookie and Authorization: never mix up the mechanisms

An authenticated user can receive personal data:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=R1
Accept: application/json

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Student"}
```

**Having a cookie or token does not automatically make every response "uncacheable."** HTTP caching follows its own rules; CDNs can leak data when cache keys and policies are wrong.

### 23.1. Cache-Control and cookie expiry differ

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=60
Set-Cookie: locale=vi; Path=/; Max-Age=2592000

```

`Cache-Control: max-age=60` governs HTTP response freshness; cookie `Max-Age=2592000` asks the browser to hold the cookie for ~30 days. Session store TTL or JWT `exp` is yet another clock.

### 23.2. Authorization headers have dedicated shared-cache rules

Under RFC 9111, shared caches **must not reuse** cached responses to requests containing `Authorization` for other requests unless explicitly permitted by standard directives. Still, never assume every CDN deployment is configured accurately. For sensitive personal data, combine `private`/`no-store`, proper cache keys, and backend authz.

### 23.3. Vary and cookie personalization

`Vary: Cookie` can create a cache variant for every SID value, causing fragmentation. For multilingual public docs, consider `/vi/help` URIs or locale-specific cache keys rather than the whole Cookie header; never cache private profiles as public content merely because the URL matches.

### 23.4. Old pages may appear on Back after logout

Browser history, in-memory UI, or back-forward cache may show pre-logout pages without proving the server still accepts the SID/token. Clear sensitive UI state and revalidate where suitable, while **keeping the server as the enforcer of authn/authz on fresh requests**.

## 24. Content negotiation and preference cookies are not identity

An app can pick Vietnamese from a preference cookie:

```http
GET /help HTTP/1.1
Host: app.example.com
Accept: text/html
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi; __Host-sid=R1

```

The server per contract may return:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Vietnamese Guide</body></html>
```

**`locale` is a preference; SID is a credential**. The server can prioritize the locale cookie over `Accept-Language` per contract, yet that is app logic rather than an HTTP mandate. Never treat `locale=admin`, `role=owner`, or client-selected cookies as proof of permissions.

### 24.1. Token scopes are not content-negotiation headers

`scope=orders:read` in a token is an authorization input verified per issuer/resource-server contract; `Accept: application/json` expresses the client's desired representation. Receiving a matching Content-Type **does not prove** the token/scope was valid.

## 25. HTTP/1.1, HTTP/2, and HTTP/3 do not dictate auth architecture

| Version | Transport | Credential Remains |
|---|---|---|
| **HTTP/1.1** | Start line, headers/body over TCP | `Cookie` or `Authorization` per request |
| **HTTP/2** | Pseudo-headers, frames, multiplexed streams | Matching HTTP field semantics; credential still verified |
| **HTTP/3** | HTTP over QUIC streams | Does not turn QUIC connection ID into login session |
| **HTTPS/TLS** | Protects channel and authenticates endpoint properly | Does not automatically grant resource access |

HTTP/2 request representation:

```text
:method = GET
:scheme = https
:authority = api.example.com
:path = /orders
authorization = Bearer T1
accept = application/json
```

Never treat a long-lived TLS connection as keeping a user logged in on the next request without valid credentials. A cookie jar works across multiple TCP/QUIC connections; a token can expire between requests on the same connection.

### 25.1. HTTP/2 and Cookie field representation

A client can split Cookie across multiple header fields for compression efficiency under HTTP/2; gateways must reconstruct valid semantics when translating protocols. **That does not allow folding response Set-Cookie fields with commas.**

### 25.2. Token size and proxy limits

Long access JWTs or too many cookies can exceed header size caps, causing `431`, `400`, or gateway-specific errors. Keep claims minimal, avoid raw tokens in URLs/logs, and size proxies realistically rather than trying to raise limits infinitely.

## 26. Transport failures, timeouts, and retries are not token errors

A client may encounter:

- DNS resolution failure.
- TCP reset or socket timeout.
- TLS certificate/hostname validation failure.
- HTTP/2 stream reset or HTTP/3/QUIC transport error.
- Gateway `502`/`503`/`504`.
- Browser-blocked CORS response.
- Valid HTTP `401`/`403`.

**Only cases with an HTTP response yield a status code to read.** DNS/TLS/QUIC failures prior to any response must never be arbitrarily labeled "401/500."

### 26.1. A POST may have committed even if the client received no response

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: POST /orders + Cookie SID or Bearer token
    A->>D: Commit order O-101
    D-->>A: Success
    A--xC: Response lost / gateway timeout
    C->>A: Retry POST with same credential
    A->>D: May create O-102 if lacking idempotency
```

A credential identifies the caller, **not an operation ID or idempotency key**. Whether the client sends the same SID or the same JWT, the server may process **two distinct POSTs**. Use `Idempotency-Key` per API contract, unique constraints, operation lookup, and reconciliation before retrying.

### 26.2. 401 after refresh must not auto-retry all unsafe requests

If an access token expires and the client obtains a fresh one, safe GETs can be retried per policy. For POSTs with side effects, response-read errors/timeouts can occur **after the server already committed**. Never turn "token refresh" into an excuse to replay POSTs infinitely.

### 26.3. A CORS error is not necessarily an authentication error

The browser may send the request and the server may process it, yet the frontend is blocked from reading the response due to ACAO/ACAC or policy. Debug **Network actual request and actual Cookie/Authorization**, rather than changing SameSite or refreshing tokens to fix CORS.

## 27. Java Jakarta Servlet: container-managed session cookies

Jakarta Servlet's `HttpSession` provides a server-side session abstraction, normally paired with a container-managed cookie like `JSESSIONID`. The helper below **must only be called after identity has been verified by an authentication service**; it is not a complete login handler:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

public final class CookieSessionExample {
    private CookieSessionExample() {}

    public static void onVerifiedLogin(
            HttpServletRequest request,
            HttpServletResponse response,
            String verifiedUserId) {

        HttpSession previous = request.getSession(false);
        if (previous != null) {
            previous.invalidate(); // Do not keep pre-auth SID.
        }

        HttpSession session = request.getSession(true);
        session.setAttribute("userId", verifiedUserId);
        session.setAttribute(
                "absoluteDeadlineMillis",
                System.currentTimeMillis() + 12L * 60 * 60 * 1000);
        session.setMaxInactiveInterval(1800); // 30 minutes, in seconds.

        response.setHeader("Cache-Control", "no-store");
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }

    public static void protectedGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        HttpSession session = request.getSession(false);
        if (session == null
                || !(session.getAttribute("userId") instanceof String)) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        Long absoluteDeadline =
                (Long) session.getAttribute("absoluteDeadlineMillis");

        if (absoluteDeadline == null
                || System.currentTimeMillis() >= absoluteDeadline) {
            session.invalidate();
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        // Continue checking resource/tenant permissions before returning data.
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().write("Authenticated session exists");
    }

    public static void onLogout(
            HttpServletRequest request,
            HttpServletResponse response) {

        // Enforce appropriate CSRF/Origin checks before calling this method.
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }

        // Container-specific cookie clearing needs exact name/path/domain.
        response.setHeader("Cache-Control", "no-store");
        response.setStatus(HttpServletResponse.SC_NO_CONTENT);
    }
}
```

### 27.1. Why is this a session, not a JWT?

Session attributes are held by the server/container and the backend looks up `HttpSession` per request. The browser may hold a `JSESSIONID` cookie, yet it **does not carry self-contained JSON claims** for offline signature verification by APIs. If the framework uses a distributed session store, other nodes can look up the same session per configuration.

### 27.2. getSession(false) avoids creating sessions on protected GETs

`request.getSession(false)` returns `null` if no session exists, avoiding creating records just to check login. `getSession(true)` creates a new session when needed—after authentication succeeds in the example.

### 27.3. Lifecycle across login/timeout/logout

- `previous.invalidate()` prevents elevating an old anonymous SID into an authenticated session.
- `setMaxInactiveInterval(1800)` sets a **1,800-second** idle timeout.
- Absolute deadline is stored separately and checked manually.
- `invalidate()` revokes the session in the container/store; **do not assume every container immediately clears the browser cookie**.
- Clearing `JSESSIONID` must match the name/Path/Domain used by the actual container.
- Logout requires CSRF/Origin controls and permission checks if managing other sessions.
- A standards-compliant HTTP `401` requires an appropriate `WWW-Authenticate` challenge; `sendError(401)` illustrates a cookie-session app rather than **replacing authentication scheme/challenge design**.

### 27.4. Configuring session cookies in the container

Illustrative Servlet config snippet:

```xml
<session-config>
  <session-timeout>30</session-timeout>
  <cookie-config>
    <http-only>true</http-only>
    <secure>true</secure>
    <path>/</path>
  </cookie-config>
</session-config>
```

`session-timeout` in this XML is in **minutes**, while Java `setMaxInactiveInterval` is in seconds. `SameSite` and distributed stores are normally configured per container/framework. Never manually create a second `JSESSIONID` cookie colliding with the session manager unless you control the entire lifecycle.

## 28. Java API token validation: verify rather than merely parse

When a Java application receives `Authorization: Bearer T1`, it needs an appropriate **token validator**:

```java
// Pseudocode: not a complete JWT validator.
String authorization = request.getHeader("Authorization");

if (authorization == null ||
        !authorization.startsWith("Bearer ")) {
    // 401 with valid WWW-Authenticate challenge.
    rejectUnauthenticated();
    return;
}

String token = authorization.substring("Bearer ".length());

// verifyToken must be handled by a trusted library:
// - Allow only accepted alg/key/issuer.
// - Verify signature or introspect depending on token format.
// - Check exp, nbf, aud, scope, and token type.
// - Check account/revocation policy.
// - Never trust unverified token data.
VerifiedPrincipal principal = verifyToken(token);
authorize(principal, requestedResource, requestedOperation);
```

This is **non-compilable pseudocode**, since `request`, `rejectUnauthenticated`, `verifyToken`, `authorize`, and `VerifiedPrincipal` are hypothetical app components. It illustrates where authn/authz sit in the pipeline.

### 28.1. Never merely Base64-decode a JWT

Frontend or backend code that only runs `Base64.getUrlDecoder()` on the payload and trusts `sub`/`role` without verifying signature/audience/expiry is **insecure**. A token parser is not a token validator.

### 28.2. Never hand-roll production cryptography verifiers from examples

Use maintained JWT/OAuth libraries and configure issuer/jwks/algorithms/audience accurately; protect key rotation and reject ID tokens sent to access-token endpoints. This lesson **does not replace a security review**.

## 29. Java 11+ HttpClient: comparing CookieManager and Authorization

This snippet illustrates two ways an **HTTP client** sends credentials, without simulating browser SameSite/CORS policies:

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class CookieVersusBearerHttpClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        URI accountUri =
                URI.create("https://app.example.com/api/me");
        CookieManager jar = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient cookieClient = HttpClient.newBuilder()
                .cookieHandler(jar)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        // Assumes lab already logged in with cookieClient and jar holds SID.
        HttpRequest cookieRequest = HttpRequest.newBuilder(accountUri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<Void> cookieResponse = cookieClient.send(
                cookieRequest, HttpResponse.BodyHandlers.discarding());
        System.out.println("Cookie flow status: " +
                cookieResponse.statusCode());

        String accessToken = System.getenv("DEMO_ACCESS_TOKEN");
        if (accessToken == null || accessToken.isBlank()) {
            System.out.println("Skipping bearer flow: no lab token set.");
            return;
        }

        HttpClient tokenClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest bearerRequest = HttpRequest.newBuilder(
                        URI.create("https://api.example.com/me"))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + accessToken)
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<Void> tokenResponse = tokenClient.send(
                bearerRequest, HttpResponse.BodyHandlers.discarding());
        System.out.println("Bearer flow status: " +
                tokenResponse.statusCode());

        // Never print Bearer tokens, Cookie, or Set-Cookie.
    }
}
```

### 29.1. Reading the code accurately

- `CookieManager` stores cookies on the Java client, **not as a server session store**.
- Here, the cookie jar **has no session yet** because no login ran; the first request can validly get `401`. This demonstrates the API, not a test requiring `200`.
- `Authorization: Bearer` reads the token from a lab environment variable, **keeping secrets out of source code**.
- Both API URLs are examples without guaranteeing existence.
- `Redirect.NEVER` avoids automatically forwarding credentialed requests to other hosts.
- Java HttpClient does not enforce browser CORS/SameSite/default-Lax/iframe policies.
- `IOException` can occur before any HTTP response/status arrives.
- Storing tokens in environment variables still carries device/CI threat models; use proper secret managers in production and never log tokens.

## 30. Backend credential selection must follow the contract

An API should explicitly specify:

1. Does this endpoint accept **cookie sessions**, **Bearer tokens**, or both?
2. If both are supported, which credential takes precedence and how are conflicts handled?
3. Which host issues cookies, and with which Path/Domain/Secure/SameSite?
4. Which token issuers/audiences/types/scopes/algorithms/key sources are accepted?
5. Where are credential expiry and revocation checked?
6. Does logout revoke **sessions**, **access tokens**, **refresh tokens**, or all?
7. Does the API require CSRF tokens for cookie-based clients?
8. Which CORS origins/headers/credentials are allowed?
9. Which cache policy applies to profile/PII responses?
10. Are rate limiting, auditing, and token/session redaction in place?

### 30.1. Never arbitrarily accept two conflicting credentials

Suppose a request carries:

```http
GET /api/me HTTP/1.1
Host: api.example.com
Cookie: sid=session-of-u42
Authorization: Bearer access-token-of-u99

```

The server needs a **clear authentication selection policy**. If middleware authenticates the cookie as u42 while the endpoint reads Bearer claims for u99 to decide tenant, identity confusion happens. Never merge permissions from two different identities. Reject conflicts or select a single controlled scheme per endpoint.

### 30.2. Cookie-sessions and Bearer tokens can serve two audiences

A web app can use cookies on `app.example.com` and tokens on `api.example.com`. Never skip checking `aud`, scope/ownership just because a token has `sub=u42`, or share cookies across every subdomain "for convenient SSO."


## 31. Practicing with cURL: cookie sessions and Bearer access tokens

Hosts `app.example.com`/`api.example.com` and endpoints here **illustrate syntax only**, without guaranteeing existence. Use **authorized labs only**, with unprivileged synthetic SIDs/tokens. Cookie jars, verbose logs, and HARs can hold credentials; keep them out of Git/tickets/chat.

### 31.1. Viewing the Set-Cookie response

```bash
curl -i 'https://app.example.com/login'
```

`-i` shows status/headers/body if present. Inspect `Set-Cookie`, `Location`, and `Cache-Control`. GET login **does not have to** create a session/cookie.

### 31.2. Hypothetical login and saving the cookie jar

```bash
# Unprivileged test data; use only in lab.
curl -i \
  --cookie-jar cookie-token-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"student","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` usually sends POST; `--cookie-jar` saves cURL-accepted cookies. **Real passwords on the command line can leak via history/process lists**; use secure secret input in production.

### 31.3. Resending the cookie jar

```bash
curl -i \
  --cookie cookie-token-lab.txt \
  'https://app.example.com/api/me'
```

The server may return `401` even when Cookie is sent if the SID has no record, expired, or was revoked. To update the jar on Set-Cookie refresh:

```bash
curl -i \
  --cookie cookie-token-lab.txt \
  --cookie-jar cookie-token-lab.txt \
  'https://app.example.com/api/me'
```

### 31.4. Sending a synthetic Bearer access token

```bash
# Synthetic token: does not represent any privileged credential.
curl -i \
  -H 'Authorization: Bearer synthetic-lab-access-token' \
  -H 'Accept: application/json' \
  'https://api.example.com/me'
```

A synthetic token can be rejected with `401`, which is the **expected lab result**; the test observes the header rather than assuming a valid access token. Never paste real tokens into command-line logs or send raw `curl -v` output to tickets.

### 31.5. Comparing both request forms on the wire

| Component | Cookie Session | Bearer Token |
|---|---|---|
| Request field | `Cookie: __Host-sid=R1` | `Authorization: Bearer T1` |
| How issued to browser | Server `Set-Cookie` response | Token client receives/holds per auth flow |
| cURL HTTP client | `--cookie` / `--cookie-jar` | `-H 'Authorization: Bearer ...'` |
| Server validity | SID lookup, TTL, revocation | Signature/introspection, type, aud, expiry, scope |
| Revocation | Revoke session record | Token/revocation policy; refresh vs access differ |

**Presence of a header never proves identity or permissions.** The server decides whether credentials are valid and what the caller may do.

### 31.6. Logout with cookies

```bash
curl -i \
  --cookie cookie-token-lab.txt \
  --cookie-jar cookie-token-lab.txt \
  -X POST \
  'https://app.example.com/logout'
```

Real APIs may require CSRF tokens, Origin, or specific bodies/headers. `-X POST` does not itself prove logout succeeded; app logout also does not automatically revoke every OAuth/IdP token. Test only in authorized labs.

### 31.7. cURL does not simulate a browser cookie engine

cURL lacks full browser top-level site/iframe handling, CORS, SameSite/default-Lax, third-party blocking, partitioned cookies, and frontend Fetch credentials policies. **cURL sending a cookie does not prove a browser iframe will send it.** On Windows PowerShell 5.1, `curl` may be an alias; use `curl.exe` for real cURL. `\` line continuations in examples are Unix shell syntax.

## 32. Browser DevTools: separating client storage, sent credentials, and server validation

Use **Network** and **Application/Storage → Cookies** (UI names vary by browser/version).

1. Open Network before login, preserving logs across redirects if needed.
2. Select `POST /login`, inspect method/URL, status, `Set-Cookie` response, and `Location`.
3. In Storage, check if the cookie was accepted; check blocked reasons and Domain/Path/Secure/HttpOnly/SameSite/expiry.
4. Select `GET /api/me`, verify whether **request Cookie** includes the SID name.
5. If missing, check URL scope, HTTPS, SameSite, browser privacy policies, and Fetch credentials mode.
6. If Cookie is present yet `401`, check server session lookup, TTL, revocation, and validators.
7. If authenticated yet `403`, check resource/tenant/operation permissions.
8. For Bearer APIs, verify request **Authorization** goes only to the right host; never copy real token values.
9. If Bearer was sent yet `401`, check token signature/introspection, issuer/audience/type/expiry/revocation.
10. On CORS errors, separate preflight, actual request, and response visibility.
11. For redirects, check every hop, method, scheme, host, and whether credentials were wrongly forwarded.
12. After logout, verify both cookie deletion **and** that protected endpoints reject the old credential.
13. With multiple tabs, check rotation/revoke races or stale responses reinstating cookies.
14. Report issues using **redacted** metadata/correlation IDs only—never screenshot SIDs, raw tokens, or passwords.

### 32.1. document.cookie is not a session verification source

```javascript
console.log(document.cookie);
// HttpOnly SID will stay hidden per browser cookie policy.
```

The browser can still attach the SID to HTTP requests. `HttpOnly` stops scripts from reading the cookie; it does not prove the record is active. Meanwhile:

```javascript
const response = await fetch("/api/me", {
  credentials: "same-origin"
});
console.log(response.headers.get("Set-Cookie")); // null in browsers
```

`Set-Cookie` is a **forbidden response-header name** for frontend scripts, not proving the response omitted cookies. Use DevTools Network/Storage.

### 32.2. JSON token responses differ from Set-Cookie

An OAuth token endpoint may return `access_token` and `expires_in` in JSON per protocol. If frontend JS receives real tokens, JS can read them and must protect them per threat model. In a BFF flow, token exchange runs **server-to-server**; the browser receives only a local session cookie and filtered JSON, never seeing downstream secrets.

## 33. Six end-to-end scenarios

### 33.1. Preference cookies do not mean logged in

```http
GET /help HTTP/1.1
Host: app.example.com
Cookie: locale=vi

```

The server can return `200` in Vietnamese, yet `locale=vi` does not confirm user identity. `/api/me` can still require login.

### 33.2. SID remains in browser while session record expired

The browser still sends `Cookie: __Host-sid=R1`; the backend dropped R1 due to idle/absolute timeout. The server rejects. **Cookie lifetime and server-side session lifetime are independent.**

### 33.3. JWT has valid signature yet wrong audience

Resource server `billing.example.com` receives a properly signed token whose `aud` is strictly `orders.example.com`. The server must reject the wrong-audience token even while `exp` is valid; never verify only the signature and trust `sub`.

### 33.4. Access token expired while refresh token remains

The API returns `401` for the expired access token. The client can request a new token from the token endpoint per flow; if the refresh token is revoked or hits reuse detection, stop and re-login. **Never send refresh tokens directly to business APIs.**

### 33.5. App logged out yet access JWT remains unrevoked

The BFF revokes the local SID and clears the browser cookie. If another API validates an access JWT offline without revocation checks, that JWT can stay accepted until `exp`. That is the gap between **application logout** and **OAuth access-token revocation**.

### 33.6. SID and Bearer token point to two different users

```http
GET /api/me HTTP/1.1
Host: api.example.com
Cookie: sid=session-of-u42
Authorization: Bearer token-of-u99

```

The backend must never **merge permissions of two identities**. Pick an authentication scheme per endpoint contract or reject the conflict, enforcing resource authorization consistently.


## 34. Test matrix: cookies, sessions, tokens, and authorization

Practice on an **authorized lab**, using synthetic credentials—never production SIDs/tokens in screenshots, terminals, or logs. Each test must check **whether the request reached the server**, **whether the credential is valid**, **which identity was established**, and **whether permissions allow the operation**.

| Test | Scenario | Expectation |
|---|---|---|
| T1 | Only `locale=vi` | Preference cookie grants no authentication |
| T2 | Valid login creates SID R1 | Server record persisted, Set-Cookie scoped properly |
| T3 | Guessed SID or missing from store | Backend rejects |
| T4 | Login from anonymous SID A | SID rotated/regenerated against fixation |
| T5 | Cookie SID alive while record TTL expired | Backend rejects |
| T6 | Cookie SID alive while record revoked | Backend rejects |
| T7 | Browser clears SID cookie while store remains | Request usually lacks SID |
| T8 | Logout clears cookie only, another client holds R1 | Exposes risk if backend failed to revoke |
| T9 | Active opaque access token with right audience/scope | API still verifies resource ownership |
| T10 | Access token past `exp` | API rejects |
| T11 | JWT with invalid signature | API rejects |
| T12 | JWT with valid signature yet wrong `aud` | API rejects |
| T13 | ID token used as Bearer at API | API rejects wrong token type/audience |
| T14 | Refresh token sent to business API | API rejects |
| T15 | Valid access token lacking scope | `403` or matching policy |
| T16 | Access JWT unexpired after local app logout | Assess revocation lag per design |
| T17 | Refresh-token family reuse | Auth server applies reuse-detection policy |
| T18 | Cross-origin yet same-site SPA calls cookie API | Credentials mode, cookie host, CORS aligned |
| T19 | Cross-site iframe with `SameSite=Lax` | Cookie normally withheld on iframe navigation |
| T20 | XSS cannot read HttpOnly SID | Flag works, yet XSS can still send requests |
| T21 | CORS error after POST | Never assume server did not process |
| T22 | Request carries SID and Bearer with different identities | Never merge rights violating auth policy |
| T23 | CDN caches user-data response | Prevent leaks via shared cache |
| T24 | Oversized token/JWT and Cookie headers | Check `431` and proxy limits |
| T25 | Transaction POST hits `504` | Reconcile/idempotency before retry |
| T26 | App logout while IdP SSO session remains | Distinguish local vs federated logout |
| T27 | Password reset while access tokens unexpired | Validator/revocation policy must apply |
| T28 | Session store outage | Fail closed; do not accept all SIDs |
| T29 | Browser JS cannot see `Set-Cookie` | Forbidden response-header behavior |
| T30 | Reverse proxy logs raw SID/Bearer | Must redact and protect telemetry |

### 34.1. Four comparison requests for a protected endpoint

For an API with a clear contract, test: **(1)** no credential, **(2)** valid cookie SID, **(3)** valid Bearer access token with right audience, **(4)** both credentials belonging to two different users. An API supporting only one scheme **is not required** to accept the other. Evaluate authn, authz, and responses independently.

### 34.2. `200` does not always prove authentication

Public `GET /help` can return `200` with no credential; protected `GET /api/me` can return `401` even when the browser sends an invalid SID. Always read the contract and server validation rather than inferring from status alone.

## 35. Common troubleshooting table

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `document.cookie` omits SID | Cookie is HttpOnly | Likely right; inspect Network Cookie |
| `response.headers.get("Set-Cookie")` is null | Browser filters Set-Cookie | DevTools Network/Storage |
| Login 200 yet next request lacks SID | Cookie blocked, wrong scope, expiry/policy | Blocked reason and request URL |
| SID present yet 401 | Session record missing/expired/revoked | Store, TTL, routing, validator |
| Identity present yet 403 | Insufficient resource permissions | Ownership, scope, tenant, role |
| Cookie alive 7 days yet session dies in 30 min | Separate server idle timeout | Keep backend expiry |
| Token still works after UI logout | Server token/record not revoked | Revocation policy, token TTL |
| JWT parses yet API returns 401 | Bad signature/audience/issuer/type/exp | Use trusted validator |
| Unexpired JWT keeps recently removed role | Stale claims/cache | Authorization source, version/revocation |
| ID token accepted as access token by API | Token type confusion | Verify aud/token profile |
| Refresh token sent to business API | Wrong endpoint/token purpose | Token endpoint and resource validator |
| Infinite access-token refresh loop | Refresh failure/reuse/revoked | Break loop and re-login |
| Bearer token in localStorage stolen by XSS | JS-accessible secrets | Fix XSS, rotate, BFF threat model |
| HttpOnly cookie still vulnerable to XSS session-riding | Browser auto-attaches Cookie | XSS/CSRF/authz/step-up |
| SPA sibling API lacks cookie | Different origin, default credentials or wrong host-only | Include, API-owned cookie/BFF |
| CORS error yet request reached server | Response visibility/preflight | Network, ACAO/ACAC |
| App logout immediately auto-logs back in | SSO IdP still has session | App vs federated logout |
| Bearer token has scope yet cannot read invoice | Missing resource permission | Ownership/tenant policy |
| Request has user A's SID and user B's Bearer | Identity collision | Auth scheme selection policy |
| Oversized headers return `431` | Long/many JWTs/cookies | Shrink token size/count |
| CDN serves another user's profile | Wrong shared cache key/policy | Private/no-store, Vary, authz |
| Browser keeps using HTTP/2 connection post-logout | Connection is not a login session | Per-request validator |
| TLS fails before HTTP | Certificate/transport | Never assign HTTP status |
| POST `504` retry creates duplicate order | Credential is not an idempotency key | Operation lookup/dedup |
| cURL sends cookie yet browser iframe does not | Browser SameSite/third-party policy | Test real browser context |
| Node A revokes yet B accepts SID | Stale replication/cache | Session store/version consistency |
| Logs show raw Bearer or SID | Missing redaction | Protect observability |
| Bearer API 401 lacks challenge | Wrong HTTP auth challenge | Scheme-matched `WWW-Authenticate` |

### 35.1. 16-step root-cause checklist

1. Identify the request's **client, URL/method, and origin/site context**.
2. Which scheme does this endpoint accept: **cookie session, Bearer token, or something else**?
3. Was the cookie issued/accepted on the right host/path/scheme?
4. Did the browser send **request Cookie**? If missing, why?
5. Is `Authorization` going to the right host with the right scheme?
6. Is the token opaque or a JWT; are type/issuer/audience right?
7. Does the opaque SID have a store record, remaining idle/absolute TTL, and no revocation?
8. Is the token active per introspection/signature, `exp`/`nbf`, scope, and revocation policy?
9. Are refresh tokens sent strictly to the auth endpoint, never leaking to business APIs?
10. Does the authenticated identity have **resource/tenant/operation permissions**?
11. Are browser Fetch credentials, CORS, SameSite, Domain/Path, and third-party policies aligned?
12. Do cookie-authenticated unsafe requests pass appropriate CSRF/Origin controls?
13. Do redirects/SSO preserve the right host, method, state/PKCE/nonce, and token handling?
14. Are HTTP caches/CDNs handling personal representations properly?
15. Could gateway/transport errors lose responses after the operation committed?
16. Log only **redacted** metadata and correlation IDs—never raw credentials.

## 36. Self-check questions

**Q1.** Do cookies always contain login information?

*Answer:* No. They can be preferences like locale/theme or credentials per application contract.

**Q2.** Must a session be stored entirely inside a cookie?

*Answer:* No. Server-side sessions keep records on the server; cookies typically hold only a reference SID.

**Q3.** Is the SID in a cookie the session record itself?

*Answer:* In the standard opaque SID model, no; it is a credential/handle used to look up the record.

**Q4.** Are all tokens JWTs?

*Answer:* No. There are opaque tokens, opaque SIDs, JWTs, and other credential formats.

**Q5.** Is JWT a login protocol like OAuth/OIDC?

*Answer:* No. JWT is a token format; OAuth/OIDC define flows/protocols and token usage.

**Q6.** Can an SID be a bearer credential in the broad sense?

*Answer:* Yes. Whoever holds an active SID can present it in requests to the backend per contract.

**Q7.** Which response header issues a cookie?

*Answer:* `Set-Cookie`.

**Q8.** Which request header sends cookies?

*Answer:* `Cookie`, carrying client-selected name/value pairs.

**Q9.** Does `HttpOnly` appear in request Cookie?

*Answer:* No; it is a response Set-Cookie / browser jar attribute.

**Q10.** Does HttpOnly stop browsers from sending cookies in eligible fetches?

*Answer:* No. It stops scripts from reading via cookie APIs, not blocking network cookie selection.

**Q11.** Does Secure automatically encrypt cookies in browser storage?

*Answer:* No. It restricts the transport channel; TLS protects transit.

**Q12.** Does SameSite=Lax replace CSRF tokens?

*Answer:* No. Top-level navigation exceptions, sibling-subdomain threats, and other policies remain.

**Q13.** Do signed JWTs automatically encrypt their payloads?

*Answer:* No. JWS claims are normally readable by Base64url decoding; JWE is the separate encrypted format.

**Q14.** Is decoding a JWT and reading `role` enough to trust it?

*Answer:* No. Signature and matching issuer/audience/expiry/type/policies must be verified.

**Q15.** Can a JWT with a valid signature yet wrong `aud` be used at this API?

*Answer:* No. Resource servers must verify audience/token type.

**Q16.** Where are access tokens used?

*Answer:* Resource/API servers matching audience/scope per token contract.

**Q17.** Can a refresh token call the orders API directly?

*Answer:* No. It is meant for the token endpoint under token-issuance flows.

**Q18.** Can an ID token replace a Bearer access token for APIs?

*Answer:* No. ID tokens are for OIDC clients verifying identity/authentication events.

**Q19.** Can a CSRF token replace a login/session credential?

*Answer:* No. It proves request context under anti-CSRF defenses, granting neither identity nor permissions.

**Q20.** Does a 7-day cookie Max-Age keep a server session valid for 7 days?

*Answer:* No. Store idle/absolute timeouts and revocation are independent.

**Q21.** How do idle timeout and absolute timeout differ?

*Answer:* Idle tracks periods without recognized activity; absolute caps maximum age.

**Q22.** What happens if a JWT inside a cookie still has cookie lifetime yet its `exp` passed?

*Answer:* The server must reject the expired token.

**Q23.** Does deleting a cookie on machine A revoke an SID copied to machine B?

*Answer:* No. The record/token validation must be revoked on the backend.

**Q24.** Does app logout automatically revoke an access JWT held by another API?

*Answer:* Not by default. A revocation/introspection/version strategy and contract are needed.

**Q25.** Does revoking a refresh token immediately invalidate an offline access JWT?

*Answer:* No, if the resource server verifies only signature/exp with no extra revocation check.

**Q26.** Why rotate the SID on login?

*Answer:* Reduces session fixation, avoiding promoting a pre-known attacker SID into an authenticated session.

**Q27.** Are Bearer headers automatically stored by browsers like cookies?

*Answer:* Not via the cookie jar; client/protocol code manages the header/token.

**Q28.** What risk comes from JS storing access tokens in localStorage?

*Answer:* XSS can read tokens in JS-accessible storage; evaluate threat model and alternatives.

**Q29.** Does a JWT placed inside an HttpOnly cookie still need CSRF consideration?

*Answer:* Yes. Browsers attach cookies automatically to eligible requests, so CSRF controls are needed per threat model.

**Q30.** Are `https://app.example.com` and `https://api.example.com` same-origin?

*Answer:* No, hostnames differ; they can be same-site.

**Q31.** Why does a cross-origin same-site fetch still omit cookies?

*Answer:* Fetch credentials normally default to `same-origin`; `include` and matching cookie host/path/policy are needed.

**Q32.** Does successful CORS prove a token is valid?

*Answer:* No. CORS response visibility differs from authn/authz.

**Q33.** Which header does a Bearer API `401` response need?

*Answer:* `WWW-Authenticate` with a matching Bearer challenge per HTTP/RFC 6750.

**Q34.** What should a `403` normally prompt checking?

*Answer:* Scope, role, ownership/tenant/resource authorization.

**Q35.** Can permissions from user A's SID and user B's Bearer be merged on one request?

*Answer:* No. Enforce a consistent authentication selection/rejection policy.

**Q36.** Does an active HTTP/2 connection mean the user still has a session?

*Answer:* No. Login state differs from connection transport.

**Q37.** Do Cookie or Authorization automatically make a response uncacheable?

*Answer:* Not unconditionally. HTTP caching has its own rules; configure Cache-Control/shared caches accurately.

**Q38.** What might a token with the right audience yet lacking permission for invoice 42 receive?

*Answer:* Typically `403`, or `404` if intentionally hiding resources; resource authorization is needed.

**Q39.** Does Java CookieManager replace a server-side session store?

*Answer:* No. It is strictly a client cookie jar.

**Q40.** A POST hits `504` and is retried with the same SID/JWT; is it guaranteed not to duplicate the order?

*Answer:* No. Credentials are not idempotency keys; dedup/reconciliation per contract are needed.

## 37. Key takeaways

**A cookie is an HTTP/browser mechanism to store and send name=value; a session is interactive state/context; a token is a credential or claim carrier requiring backend verification.** They are not mutually exclusive. An opaque SID in an HttpOnly cookie can point to a server-side session; a JWT access token can travel in an Authorization header or a cookie; a BFF can use both cookies and tokens across different hops.

**Separate format, transport location, and verification method.** Opaque tokens require lookup/introspection; signed JWTs require signature/issuer/audience/expiry/type validation and are not encrypted by default. Access tokens target resource servers, refresh tokens target token endpoints, ID tokens target OIDC clients, and CSRF tokens verify request intent. Valid identity **is never enough** if the caller lacks resource permissions.

**Lifecycles are not uniform:** browser cookie expiry, server session idle/absolute TTL/revocation, and access/refresh token expiry/rotation/revocation. Local logout never deletes leaked copies of credentials; offline JWTs stay usable until expiry without revocation checks. `Secure`, `HttpOnly`, `SameSite`, HTTPS, CSRF/XSS protections, and authorization are complementary layers.

**Read failures at the right layer:** `401` usually signals credentials (Bearer APIs need proper challenges); `403` signals permissions; CORS governs script response visibility; DNS/TLS/QUIC errors may lack HTTP statuses; `502/504` signal gateway errors where operations may have committed. Cookies/SIDs/tokens never turn business POSTs into idempotent operations.

When debugging, trace **URL/method/client → Set-Cookie or token issuance → storage location → Cookie/Authorization request → session/token validation → resource authorization → status/redirect/cache**, logging only redacted metadata. The core design question is always: **Who holds the credential, what does it prove, which server verifies it, and when can it be revoked?**

### Standards and reference materials

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): Cookie/Set-Cookie, Domain/Path/Secure/HttpOnly, and cookie age.
- [HTTPbis — draft-ietf-httpbis-rfc6265bis](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): modern cookie model and SameSite; check current version when implementing.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, authentication, `401`/`403`, redirects.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Authorization/shared caching, private/no-store, Vary.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): access/refresh tokens and flows.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer scheme and `WWW-Authenticate`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html) and [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): revocation/introspection.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): OAuth security guidance.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): JWT format and registered claims.
- [RFC 7515 — JWS](https://www.rfc-editor.org/rfc/rfc7515.html) and [RFC 7516 — JWE](https://www.rfc-editor.org/rfc/rfc7516.html): token signing/encryption.
- [RFC 9068 — JWT Access Token Profile](https://www.rfc-editor.org/rfc/rfc9068.html): token type/audience for OAuth access JWTs.
- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens and OIDC validation.
- [Fetch Standard](https://fetch.spec.whatwg.org/): browser credentials/CORS/Set-Cookie filtering.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): HttpSession and session cookie lifecycle.
- [Java SE HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html) and [Java CookieManager](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/CookieManager.html): Java HTTP/cookie clients.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): SID entropy, fixation, timeouts, revocation.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication and reauthentication.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF for cookie-based auth.
- [OWASP — XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Scripting_Prevention_Cheat_Sheet.html): XSS defense complementing HttpOnly.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP transport does not dictate authentication sessions.
