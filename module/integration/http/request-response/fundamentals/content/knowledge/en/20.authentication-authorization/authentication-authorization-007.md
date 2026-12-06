# API keys, session cookies, and bearer tokens: ways to transmit access credentials

An HTTP API may receive access credentials via an **API key**, a **session cookie**, or a **Bearer access token**. The three mechanisms look similar because all cause the client to send a secret value in the request, yet they differ significantly in **who is identified**, **where the credential is placed**, **how it is issued and revoked**, **automatic browser behavior**, and **how the server decides permissions**.

For instance, the following three requests may all ask for the same resource, yet should not be treated as equivalent:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
X-API-Key: <API_KEY>

```

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Cookie: __Host-session=<OPAQUE_SESSION_ID>

```

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

In all three examples, values inside `<...>` are **placeholders**, not active credentials. The `example.test` domain is also illustrative only.

The lesson **“API keys, session cookies, and bearer tokens: ways to transmit access credentials”** belongs to the **Authentication and Authorization** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Following the module goals, we trace the full HTTP request–response journey across **method, URL, headers, body, status code, HTTP version, and connections**, then analyze the consequences of **caching, redirects, content negotiation, proxies, CORS, and transport errors** for each credential type.

> **Overarching principle:** A credential indicates that the client is presenting **access proof** under an agreed mechanism; **the server still must verify the credential and check permissions for the specific action, resource, tenant, and context**. Holding an API key, cookie, or token does not automatically permit reading every record.

## 1. How do the three ways of carrying access credentials differ?

| Criterion | API key | Session cookie | Bearer access token |
|---|---|---|---|
| **Typical request location** | API-defined header such as `X-API-Key` | `Cookie: session=...` | `Authorization: Bearer ...` |
| **Issuer** | API/key management system or developer portal | Application server after establishing a session | Authorization server/identity platform or token-issuing mechanism |
| **Usually represents** | Application, project, service account, integration | A user/browser session or principal bound to a session | Access rights of a client, service, or delegated access on behalf of a user |
| **State storage** | May look up key and policy on server | Typically looks up a session store; some systems place protected data in cookies | Can be an opaque token requiring lookup, or a self-contained token like JWT |
| **Lifecycle** | Usually longer-lived, needs rotation/revocation | Expiry, logout, session revocation, ID rotation | Usually time-bounded with scope/audience; revocation depends on architecture |
| **Sent automatically by browser?** | Not by default; JavaScript or client must explicitly set header | Can be sent automatically per domain/path/SameSite/credentials mode | Not by default; application must set header |
| **Typical threats** | Key leaked in source/frontend/logs, over-scoped keys | CSRF, session fixation/hijacking, improper cookie scope | Token theft/replay, wrong audience, overly broad scope |
| **Resource authorization** | Still mandatory if API has objects/permissions | Still mandatory | Still mandatory |

**These are common implementation patterns, not rigid laws.** For instance, an API key can represent an individual user if a system defines it so, or a session cookie can hold signed/encrypted data rather than just an ID. The **API contract and server verification logic** determine actual meaning.

### 1.1. Authentication and authorization remain two steps

```text
Request:
  PATCH /v1/orders/812
  Credential: API key / session cookie / Bearer token

Authentication:
  Verify credential per the exact mechanism
  Establish trusted principal

Authorization:
  Does principal have orders:write?
  Permitted to edit order 812?
  Matching tenant, owner, state, and fields?

Response:
  2xx if succeeded per contract
  401 / 403 / 404 / other code otherwise
```

For example, a client holds a Bearer token with scope `orders:read`. A valid token **is insufficient** for a `PATCH` requiring `orders:write`. Similarly, Alice's valid session cookie **does not** permit viewing Bob's order in another tenant.

### 1.2. Who is the principal?

A **principal** can be an end user, application, service account, or system-verified subject. Specifically:

- An API key typically identifies an **application client** or integration; it does not necessarily identify the human clicking a button.
- A session cookie typically links to a **session**, which can store the user's principal and authentication level.
- An access token can represent an **application** in service-to-service flows, not always an end user.

Never extract `userId`, `role`, or `tenantId` from query/body or self-declared external custom headers and treat them as an authenticated principal.

## 2. Where credentials live and HTTP's role

HTTP has no generic “header for every secret.” Each transport mechanism follows its own rules:

| Header/location | Who sends it? | Purpose |
|---|---|---|
| `X-API-Key` (example) | Client in request | API key per custom contract; not a standard HTTP auth header |
| `Authorization` | Client in request | Origin credentials under an authentication scheme |
| `Cookie` | Client/browser in request | Sends matching cookie name/value pairs within scope |
| `Set-Cookie` | Server in response | Sets/modifies/deletes cookies on client |
| `WWW-Authenticate` | Server in response | HTTP authentication challenge, especially on `401` |
| `Proxy-Authorization` | Client to forward proxy | Credentials for the proxy, distinct from origin |
| `Proxy-Authenticate` | Proxy in response | Proxy challenge paired with `407` |

Do not confuse the `Authorization` request header with **server-side authorization decisions**. That field merely carries credentials under an authentication scheme.

### 2.1. Do not put secrets into URLs for convenience

Avoid requests like:

```http
GET /v1/orders/812?api_key=<API_KEY> HTTP/1.1
Host: api.example.test

GET /v1/orders/812?access_token=<ACCESS_TOKEN> HTTP/1.1
Host: api.example.test

GET /v1/orders/812?session=<SESSION_ID> HTTP/1.1
Host: api.example.test

```

URLs easily land in **browser history, access logs, telemetry, analytics, cache keys, copied links, or monitoring tools**. TLS protects payloads in transit, yet does not erase secrets already logged at endpoints/proxies. Certain protocols or legacy APIs permit query tokens in constrained contexts; **do not treat them as safe by default**.

### 2.2. Request bodies are not automatically safer either

Do not arbitrarily move tokens into JSON bodies like:

```json
{"token":"<ACCESS_TOKEN>","orderId":812}
```

and claim to have implemented standard HTTP Bearer authentication. Bearer usage specifies defined methods and constraints; **follow the contract**. Bodies can also be logged or captured by telemetry. For GET, request bodies are not a universally supported credential transport.

### 2.3. HTTP versions do not change the mechanism

In HTTP/1.1, headers are commonly shown as text lines. In HTTP/2 and HTTP/3, header fields are packed into header blocks and wire header names are lowercase, yet semantics do not change:

```text
HTTP/1.1: Authorization: Bearer <TOKEN>
HTTP/2:   authorization: Bearer <TOKEN>
HTTP/3:   authorization: Bearer <TOKEN>
```

HTTP header names are case-insensitive; **secret values must never be arbitrarily case-changed**. HTTP/2/3 does not fix hard-coded API keys or logged tokens.

## 3. API keys: application keys per the API contract

An **API key** is typically an unpredictable value issued by a server to an application or integration. The client presents the key where specified by the API, and the server **looks up/verifies the key alongside policies**.

Custom header example:

```http
GET /v1/usage HTTP/1.1
Host: api.example.test
X-API-Key: <API_KEY>
Accept: application/json

```

The name `X-API-Key` is only a **convention**. APIs may use `Api-Key`, `x-api-key`, another custom header, or:

```http
Authorization: ApiKey <API_KEY>
```

The latter example is meaningful only when the API **publishes and implements an ApiKey scheme**. HTTP does not define a universal `ApiKey` scheme by default. **Do not convert** `X-API-Key` to `Authorization: Bearer` unless the contract confirms the key is genuinely a Bearer credential.

### 3.1. What does an API key usually prove?

A key can tell the server:

- Which application is calling.
- Which quota/rate-limit or billing policy applies.
- Which service account or project was authorized.
- Which API products/endpoints the key may call.
- Whether the key is expired, disabled, or rotated.

**An API key does not necessarily prove end-user identity.** For example, if a website uses one API key across all users, the server cannot infer who owns order 812 from that key alone.

### 3.2. Looking up and verifying keys on the server

Illustrative flow:

```mermaid
sequenceDiagram
    participant C as Integration Client
    participant G as API Gateway
    participant S as Orders API
    C->>G: GET /v1/orders/812 + X-API-Key
    Note over G: Check key, state, quota, audience/policy if any
    G->>S: Forward verified client context across trust boundary
    Note over S: Check action + object + tenant
    S-->>G: 200 / 403 / 404 or other outcome
    G-->>C: HTTP response
```

The gateway can verify the key yet not know which tenant owns order 812. **The origin still needs object-level policies** when private data/operations are involved.

### 3.3. Issuing, scoping, and rotating API keys

A sound key management lifecycle should include:

1. **Generate unpredictable keys** using a cryptographically secure random source, never usernames or sequential integers.
2. **Bind keys to the right client/project/service** with explicit scope and environment.
3. **Display secrets only when needed**; store them in a secret manager or proper credential store.
4. **Avoid storing plaintext unnecessarily**; store a key hash/verifier where design allows, similar to handling secrets.
5. **Grant least privilege** and quotas; read-only keys must not implicitly have delete rights.
6. **Rotate** via issuing a new key, migrating clients, and revoking the old key without disrupting rollouts.
7. **Revoke immediately upon suspected exposure** and check systems that may cache verification results.
8. **Audit** usage via non-sensitive IDs/key prefixes without logging raw keys.

An API key **is not a password hash**. Storing a hashed representation of the key on the server is a security choice; it does not make client-side keys safe to expose publicly.

### 3.4. Is an API key in the frontend truly a secret?

An API key inside a JavaScript bundle or HTML downloaded to a browser **can be inspected by users and third parties**. Therefore, never treat such a key as a secret protecting sensitive resources. Some public client keys exist solely for project/quota identification combined with **origin restrictions, policies, and other controls**, yet by themselves **they do not authenticate users**.

If an API key must stay secret, keep it on a trusted backend/BFF rather than shipping it to browsers:

```text
Browser -> Backend/BFF -> Third-party API
                   |
                   +-- Server-managed API key
```

The backend must still verify user permissions before invoking the key on the user's behalf. Never build an “anyone can call” proxy just because the key is absent from the frontend.

### 3.5. What status does an expired or invalid API key return?

**HTTP standardizes no single status across all custom API key headers.** An API may return `401` for missing/invalid credentials, `403` when a recognized key is blocked/under-privileged, or another code per contract.

If an endpoint applies the **HTTP authentication framework** and returns `401`, the response must include a suitable `WWW-Authenticate` challenge. However, a custom `X-API-Key` header **does not automatically become a scheme with a standard challenge**. Document the contract clearly so clients never guess behavior from header names.

### 3.6. Quota is not permission

A valid API key exceeding its quota often hits `429 Too Many Requests` with `Retry-After` when applicable. That **does not mean** the caller lacks data-read permission; conversely, remaining quota does not mean the key has permission on every endpoint.

## 4. Session cookies: browsers carrying session identifiers

With **session-based authentication**, servers typically create a session upon successful login and send a cookie in the response. The browser stores the cookie under its rules and attaches it to eligible requests.

Illustrative successful login response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: __Host-session=<RANDOM_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax

{"authenticated":true}
```

Subsequent request:

```http
GET /v1/account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<RANDOM_SESSION_ID>
Accept: application/json

```

**`Set-Cookie` is a response header** used to create/update cookies. **`Cookie` is a request header** sending existing cookie names and values. Browsers do not send `Secure`, `HttpOnly`, `SameSite`, or `Path` attributes inside the `Cookie` request header; those are **client-side storage/sending rules**.

### 4.1. What is a Session ID?

In a common stateful setup:

```text
Cookie:
  __Host-session = opaque, unpredictable identifier

Server session store:
  session ID -> principal=alice
             -> authenticated_at=...
             -> expires_at=...
             -> security context

Resource policy:
  May Alice GET /v1/orders/812 ?
```

Session IDs must be **random and unpredictable**, linked to server-managed state. Never use `alice:admin`, sequential integers, or Base64 of an email as a session ID.

**A cookie is not a session store**: cookies are an HTTP/browser transport for name/value pairs. An application may also store structured tokens inside cookies (such as signed/encrypted data); in that case, it must verify the token and enforce all cookie/session rules of that architecture.

### 4.2. Set-Cookie attributes and their limits

| Attribute | Accurate understanding | What it does NOT solve |
|---|---|---|
| **`Secure`** | Restricts sending cookies over insecure connections per user-agent rules | Does not prevent leaks after TLS termination or via logs |
| **`HttpOnly`** | Prevents JavaScript from reading cookies via `document.cookie` | Does not prevent browsers from **sending** cookies and does not block CSRF |
| **`SameSite=Lax`** | Restricts many cross-site cookie sends; allows certain top-level navigations per rules | Does not replace all CSRF defenses |
| **`SameSite=Strict`** | Restricts cross-site cookie sending more strictly | Can impact navigation/login UX |
| **`SameSite=None`** | Allows cookies in cross-site contexts per browser policy; modern browsers require `Secure` | Does not guarantee third-party cookies are always permitted |
| **`Path`** | Limits URL path prefix where browsers send the cookie | Not a reliable authorization boundary |
| **`Domain`** | Limits host/domain scope; omitting it creates a host-only cookie | Should not widen across all subdomains unnecessarily |
| **`Max-Age`/`Expires`** | Governs client-side cookie retention duration | Does not replace server-side expiration/revocation |

**Site differs from origin:** two subdomains may be different origins yet belong to the same site under schemeful same-site rules. Thus **SameSite and CORS are not two names for the same mechanism**. CORS limits JavaScript from reading/issuing cross-origin responses, whereas SameSite governs whether browsers attach cookies in site contexts.

### 4.3. The `__Host-` prefix to narrow cookie scope

For example, `__Host-session` uses a prefix enforced by supporting browsers with stricter rules:

```http
Set-Cookie: __Host-session=<SESSION_ID>; Secure; Path=/; HttpOnly; SameSite=Lax
```

For `__Host-`, the cookie must set `Secure`, `Path=/`, and **omit the Domain attribute**. This ensures the cookie is host-only and avoids certain subdomain cookie-scoping bugs. Prefixes are **defense-in-depth**, not replacements for session protection, TLS, or authorization.

Never copy the prefix into the name while adding `Domain=.example.test`: that configuration violates `__Host-` constraints.

### 4.4. Multiple cookies and duplicate names

Requests can carry multiple cookie pairs:

```http
Cookie: theme=dark; __Host-session=<SESSION_ID>; locale=vi
```

Clients do not transmit `SameSite` metadata per cookie in headers. Servers must use a reliable cookie parser, identify the right session name, and handle duplicate-name/path/domain ambiguity safely.

In responses, multiple cookies are typically set using **multiple separate `Set-Cookie` fields**:

```http
Set-Cookie: __Host-session=<SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Secure; HttpOnly; SameSite=Lax
```

Never merge multiple `Set-Cookie` headers into a single comma-joined field: cookie syntax—especially `Expires`—contains commas; HTTP libraries must preserve exact semantics.

## 5. Session lifecycle: login, usage, renewal, and logout

Session-based login is an application workflow; **HTTP cookies merely transport necessary state** and do not define the entire authentication workflow.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Web Application
    participant ST as Session Store
    B->>A: POST /login + credentials over TLS
    Note over A: Verify credentials and login policy
    A->>ST: Create random session ID bound to principal
    ST-->>A: New session
    A-->>B: 200/303 + Set-Cookie: __Host-session=...
    B->>A: GET /account + Cookie: __Host-session=...
    A->>ST: Look up session, expiry, account state
    ST-->>A: Valid principal
    Note over A: Check resource permissions
    A-->>B: 200 or 403/404 per policy
    B->>A: POST /logout + Cookie + CSRF protection when needed
    A->>ST: Invalidate session
    A-->>B: Set-Cookie: __Host-session=; Max-Age=0; ...
```

### 5.1. Session fixation and ID rotation

**Session fixation** happens if an attacker can force a client to use a known session ID and the server preserves that ID after user login. Protections typically include **regenerating/rotating the session ID upon authentication elevation** (e.g., after login or step-up) and rejecting attacker-supplied session IDs from untrusted sources.

Never let a session ID live indefinitely just because a browser tab stays open; enforce **idle timeouts, absolute lifetimes, revocation**, and sensitivity-appropriate policies.

### 5.2. Logout requires both server and client

Example of clearing a client-side cookie:

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

For the browser to delete the right cookie, key scope attributes must match: **name, Path, Domain** (if Domain was set). Yet clearing the browser cookie alone **is not enough**: a previously copied session ID can still be used if the server fails to revoke the session.

### 5.3. CSRF: why automatically sent cookies are both convenient and risky

When browsers attach matching cookies automatically, an untrusted website may try to trick the browser into sending **state-changing requests** on the user's behalf. That is the **Cross-Site Request Forgery (CSRF)** threat class.

For example, an app must not allow changing an email solely because a cookie is present:

```http
POST /v1/profile/change-email HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<SESSION_ID>
Content-Type: application/x-www-form-urlencoded

email=new%40example.test
```

Commonly combined defensive layers:

- Random, session-bound **CSRF tokens** per vetted design.
- Checking `Origin` (and `Referer` where appropriate) on write requests.
- `SameSite` matching navigation models and required SSO/cross-site flows.
- Never using `GET` for actions with side effects.
- Never designing endpoints that mutate state from unchecked requests merely because the browser holds a cookie.

**HttpOnly does not prevent CSRF**: external JavaScript needs not read the cookie when the browser attaches it automatically. **SameSite lowers risk yet is not a sole defense**, especially in multi-subdomain setups or browser edge cases.

### 5.4. XSS differs from CSRF

**Cross-Site Scripting (XSS)** is untrusted script executing within page context. `HttpOnly` restricts scripts from directly reading session cookies, yet scripts can still **issue requests with browser authority** and read responses permitted within that origin.

Therefore, session security requires XSS defenses (sanitization/escaping, proper CSP), CSRF controls, proper cookie attributes, and server authorization. Never market `HttpOnly` as a magic switch “stopping all session attacks.”

### 5.5. Cookies do not grant permission to all resources

Even after the server resolves principal Alice from the session:

```text
Valid session cookie: alice, tenant shop-a
GET /v1/orders/812 owned by alice/shop-a -> may return 200
GET /v1/orders/913 owned by bob/shop-b   -> 403 or masked 404
```

The server must never accept `orderId` from the URL and immediately return the object without **object-level authorization**. Session-based apps can suffer **BOLA/IDOR** just like Bearer-token or API-key APIs.

## 6. Bearer access tokens: presenting delegated access rights

**OAuth 2.0 Bearer Token Usage (RFC 6750)** describes how clients send access tokens to protected resources using HTTP `Authorization`:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

**Bearer** is an authentication scheme. The client presents **a token it holds**; another party capturing a pure Bearer token can typically replay it within accepted bounds. Hence Bearer tokens must be protected as secrets, not public display strings.

### 6.1. Bearer tokens are not necessarily JWTs

| Format | Visual form example | How server typically verifies |
|---|---|---|
| **Opaque token** | Random string with no readable claims | Looks up status/metadata in trusted token store or introspection |
| **JWT access token** | Three base64url parts per used JWT profile | Verifies signature/algorithm, issuer, audience, lifetime, token purpose, and conditions |
| **Sender-constrained access token** | Bound to client key/certificate | Beyond token check, verifies proof of key possession per matching protocol |

Never split every Bearer token on dots to read `scope`; opaque tokens have no such structure. For JWTs, **decoding payload differs from verifying signatures and claims**.

### 6.2. Scope is one condition, not a global license

Suppose a token was issued scope `orders:read`:

```text
GET /v1/orders/812 (Alice's order)  -> may be allowed
PATCH /v1/orders/812                -> may return 403 lacking orders:write
GET /v1/orders/913 (Bob's order)    -> may return 403/404 per owner/tenant
```

Scope strings like `orders:read` are **API conventions**, not built-in permissions across every HTTP server. Resource servers must check action, permission, tenant, ownership, state, and field-level policies.

### 6.3. Audience/issuer/time matter

When accepting access tokens, servers may need to verify:

- **Issuer** (e.g., `iss`) matches a configured trusted authority.
- **Audience** (`aud` if profile uses it) targets the exact resource server.
- **Expiration** (`exp`) and **not-before** (`nbf` if present).
- **Signature/token protection** per allowed algorithms and keys.
- **Token type/purpose**: access token, not mistaking a client-targeted OIDC ID token.
- **Scopes and related policies**; revocation/user disablement when required.

A token with a valid signature yet `aud=payments-api` **must not be accepted by Orders API** just because all APIs share an issuer. Signature verification alone is insufficient.

### 6.4. Bearer, OAuth 2.0, and OIDC play different roles

**OAuth 2.0** provides an authorization and access-delegation framework. **Bearer** describes one way to use access tokens. **OpenID Connect (OIDC)** adds an identity/authentication layer for clients atop OAuth 2.0.

Distinguish:

| Credential | Sent to whom? | Purpose |
|---|---|---|
| **Access token** | Resource API with matching audience | Call protected resources |
| **Refresh token** | Authorization server/token endpoint per issued flow | Obtain new access tokens |
| **OIDC ID token** | Client in OIDC context | Prove login/identity event details per contract |

**Never send a refresh token directly to the Orders API** because the access token expired. **Never use an ID token as an access token** merely because both can contain JWT claims.

### 6.5. Token lifecycle and revocation limits

An access token may be issued with a relatively short lifetime, while a refresh token (if any) is governed by stricter controls. When an access token expires, the client **may request a new token only via an authorized flow** with capped retries.

With opaque tokens, resource servers can check central state. With locally self-verified JWTs, **early revocation does not automatically take effect** unless the server implements policy lookups, revocation/invalidation, or suitably short lifetimes.

Never promise “logout immediately cancels every JWT” when the architecture simply waits for tokens to expire. Unlike session cookies referencing a session store, JWT revocation strategies require explicit design.

### 6.6. Stolen tokens can be replayed

Pure Bearer does not require clients to prove private-key possession on each request. Therefore:

- Keep tokens in appropriate storage.
- Use TLS with proper hostname/certificate verification.
- Restrict scope, audience, lifetime, and principal permissions.
- Redact Authorization headers in logs.
- Never place tokens in URIs or send across redirects to other origins.
- Where the threat model demands, evaluate sender-constrained tokens such as mTLS-bound tokens or DPoP under appropriate protocols; that is **not** an automatic feature of every Bearer token.

## 7. Choosing which mechanism for each client type

No single mechanism is universally optimal. Start from **client type**, **who needs identification**, **primary threats**, and **operational complexity**.

| Context | Often reasonable choice | Non-negotiable conditions |
|---|---|---|
| Browser web app serving users | HttpOnly/Secure/SameSite session cookie, potentially via BFF | CSRF/XSS, session lifecycle, object-level authorization |
| Backend calling partner service per project | API key or access token per contract | Secret management, rotation, least privilege, quota |
| Service-to-service with identity platform | OAuth access token/workload identity or mTLS per architecture | Exact audience, principal, token lifetime, permissions |
| Mobile/native app | Access token per fitting flow | Secure storage, refresh, never hard-code secrets in binaries |
| SPA calling API on user's behalf | Fitting OAuth/OIDC flow or BFF/session per design | XSS, CSRF if cookies, PKCE/redirect integrity as fitting |
| Public SDK from browser | Public key *only* for identification/quota if contract permits | Never treat public keys as secrets or user authentication |

### 7.1. When API keys and cookies/tokens are used together

An API may require **multiple factors or layers**:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
X-API-Key: <CLIENT_PROJECT_KEY>
Authorization: Bearer <USER_ACCESS_TOKEN>

```

Under such a contract:

- The API key may identify the **application/project**, quota, and environment.
- The Bearer token may identify **client or user access rights**.
- The resource server still must verify **permissions on order 812**.

This is valid only when the API **explicitly publishes that both fields are used together**. Do not attach extra unrequested credentials; they enlarge exposure surfaces and can create parsing/precedence bugs.

Likewise, a browser sending both a session cookie and a Bearer token in the same request needs a **clear identity-precedence policy**: never let the server pick “whichever user has higher rights” depending on header/cookie parsing order.

### 7.2. Selection diagram by need

```mermaid
flowchart TD
    A["Client needs to access protected resource"] --> B{"Need to identify end user?"}
    B -- "Yes, browser app with trusted backend" --> C["Consider session cookie + BFF"]
    B -- "Yes, client calling API on user's behalf" --> D["Consider OAuth/OIDC and access token per flow"]
    B -- "No, project/service only" --> E{"What does API contract support?"}
    E -- "API key" --> F["Manage keys, quota, rotation, least privilege"]
    E -- "Access token/workload identity" --> G["Manage issuer, audience, lifetime, scope"]
    C --> H["Apply CSRF/XSS and session controls"]
    D --> I["Protect tokens and refresh flow"]
    F --> J["Resource-level authorization"]
    G --> J
    H --> J
    I --> J
```

The diagram does not replace threat modeling: an app may combine mechanisms or choose differently based on compliance, SSO, proxies, and deployment platforms.

## 8. HTTP status: missing credential, invalid credential, insufficient permission

Carrying secrets in headers or cookies **does not itself define status codes**. Understand general HTTP semantics and each mechanism's contract.

| Situation | Common HTTP outcome | Interpretation |
|---|---|---|
| Protected API using HTTP auth, no credentials | **`401 Unauthorized`** + `WWW-Authenticate` | No valid authentication yet |
| Wrong/expired Bearer token | **`401`** with Bearer `invalid_token` when applicable | Credential rejected |
| Valid Bearer token lacking scope | **`403 Forbidden`**, possibly `insufficient_scope` | Authorization failure |
| Expired session in web app | May be 401, or login redirect for navigation | Depends on web/session contract |
| Missing/invalid custom API key header | Often 401/403 per contract | No single default standard challenge for all API keys |
| Principal identified yet lacking object permission | **`403`** or masked **`404`** | Resource policy denied |
| Proxy demands credentials | **`407 Proxy Authentication Required`** | Proxy, not origin |
| Too many requests/quota exceeded | **`429 Too Many Requests`** | Rate limit, possibly `Retry-After` |
| TLS/DNS/timeout before headers | **No HTTP response status** | Transport failure; do not label 401/403 |

### 8.1. 401 requires a challenge when using HTTP authentication

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

Per RFC 9110, **a 401 response must accompany at least one `WWW-Authenticate` challenge applicable to the target resource**. That is an HTTP authentication framework obligation; custom API key headers and session-cookie logins **do not automatically define a standard matching challenge**.

Thus a cookie-based app might choose 401 or a redirect for browser flows per contract, yet if it returns **401**, it must still respect HTTP's `WWW-Authenticate` requirement. Never invent a Bearer challenge schema just to “legalize” a custom API key header when the server does not support Bearer.

### 8.2. 401 differs from 403, and 404 can conceal

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Forbidden","status":403}
```

Here a Bearer token may have been accepted yet lacked `orders:write`. If the order belongs to another tenant, the server could also return **404 to avoid disclosing the resource exists**.

**Not every 403 requires `WWW-Authenticate`**: 403 may stem from owner/tenant policies, a WAF, or other rules. Status 403 means the server understands the request yet refuses to execute it; it **does not strictly require prior authentication** in every circumstance.

### 8.3. Error bodies do not replace status/headers

An API can use **Problem Details (RFC 9457)**:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/permission-denied",
  "title": "Access denied",
  "status": 403,
  "code": "ORDER_READ_DENIED"
}
```

`code` in JSON is a **custom API extension**. `status` inside Problem Details is advisory only; clients must act on the **actual received HTTP status**. Gateways/WAFs can return HTML or empty bodies instead of JSON, so always check `Content-Type`.

### 8.4. GET, HEAD, POST, and 204/304 retain their own rules

Cookies, keys, or tokens do not alter HTTP method semantics:

- `HEAD` usually follows the same representation access policy as GET, yet **carries no response content**.
- `204 No Content` carries no content even when credentials were sent.
- `304 Not Modified` carries no content and **grants no permission** over cached entries.
- `POST`/`PATCH` can cause side effects; authentication retries and network errors must account for idempotency/contract.

Never attempt to parse a JSON body after `204`/`304` or HEAD; never conclude `200` means business success when the body reports a valid negative business result.

## 9. Browsers, CORS, and CSRF: the three credentials behave differently

Browsers normally **do not automatically attach** `Authorization: Bearer ...` or custom `X-API-Key` just because a user visits a page. Yet browsers can **automatically attach cookies** when domain, path, SameSite, Secure, and request credentials mode allow.

### 9.1. Three distinct JavaScript requests

**Using an API key in a custom header** (appropriate only when the key is safe to expose to browsers or controlled environments):

```javascript
fetch("https://api.example.test/v1/public-usage", {
  headers: { "X-API-Key": publicProjectKey }
});
```

**Using an issued Bearer token with matching audience**:

```javascript
fetch("https://api.example.test/v1/orders/812", {
  headers: { "Authorization": "Bearer " + accessToken }
});
```

**Using a session cookie browsers are allowed to send**:

```javascript
fetch("https://app.example.test/v1/account", {
  credentials: "include"
});
```

These examples show **transmission only**. They do not prescribe safe key/token storage or user authentication. With cross-origin fetches, servers must also enforce appropriate CORS policies.

### 9.2. Authorization and custom headers can trigger preflight

A browser script sending `Authorization` or `X-API-Key` to another origin can trigger a **CORS preflight**:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization,x-api-key

```

Illustrative preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization, X-API-Key
Vary: Origin

```

Preflight **is not the real GET request** and normally **carries no credentials from the main request**. Preflight success merely allows the browser to proceed under **cross-origin policy**; it **does not** mean the token/key is valid or the user may read order 812.

A gateway requiring Authorization on **every OPTIONS** without proper preflight handling can cause frontend CORS failures before GET is even sent. Proper CORS/preflight policies **do not mean exposing all OPTIONS endpoints unchecked to the Internet**.

### 9.3. Cross-origin cookies require credentials mode and dedicated CORS

For session cookies in browsers, cross-origin JavaScript can use:

```javascript
const response = await fetch("https://app.example.test/v1/account", {
  credentials: "include"
});
```

The server needs matching CORS headers, e.g.:

```http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

This applies when the frontend runs at `https://portal.example.test` and the server permits that origin. **Never use `Access-Control-Allow-Origin: *` with credentialed browser requests**; browsers reject that combination for script response access under CORS credentials mode.

Crucially: CORS allowing JS to read responses **does not itself cause cookies to be sent**. Browsers still check cookie scope/SameSite/Secure, third-party cookie rules, and credentials mode. If a cookie is blocked, adding `Access-Control-Allow-Credentials: true` alone will not fix it.

### 9.4. Why not set the Cookie header via JavaScript fetch?

`Cookie` is a **forbidden request header** for browser JavaScript; the browser controls which cookies are attached. Thus the following is **not** a valid way to establish a session:

```javascript
// Intentionally wrong example in browsers:
fetch("/account", {
  headers: { Cookie: "session=<ID>" }
});
```

For browsers to use session cookies, the server issues `Set-Cookie`; the browser follows cookie policies and request credentials mode. When using cookies in a server-side HTTP client, libraries provide dedicated cookie jars/handlers per contract.

### 9.5. CORS is not an authorization mechanism

Callers using cURL or backends do not need browser CORS to send requests. CORS partially guards **cross-origin JavaScript response reading**, not proving who the user is or what object permissions they hold.

For requests carrying session cookies, **CSRF protection** addresses browsers sending unintended requests. For JS-attached Bearer tokens, pay special attention to **XSS and token storage**; if a token sits inside an auto-sent cookie, CSRF still needs evaluation just like session cookies.

### 9.6. Actual received status can be masked by browser CORS errors

A gateway might genuinely return `403 Forbidden` yet **omit policy-compliant `Access-Control-Allow-Origin`**. The browser refuses to expose the response to the frontend, so JavaScript sees only a network/CORS-style error.

Never conclude “the HTTP request never reached the server” just because `fetch` rejected. Inspect gateway/origin logs and network tools under authorized access; verify CORS headers on **both success and error paths**.

If the frontend needs to read `WWW-Authenticate` on Bearer 401/403 responses, the server may need:

```http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin

```

Expose headers strictly per policy, keeping tokens and secrets out of challenges. `Access-Control-Expose-Headers` grants no new user permissions.

## 10. Securing transport, gateways, logs, and redirects

### 10.1. All three credential types need transport protection

| Mechanism | What happens if eavesdropped/stolen? |
|---|---|
| API key | Another party can use the key within its granted permissions/quotas |
| Session cookie | Another party can hijack the session while the session ID remains valid |
| Bearer access token | Another party can replay the token within its server-accepted scope |

**Properly verified HTTPS/TLS** is foundational: it protects HTTP request headers, bodies, and responses over the encrypted hop; hostname/certificate verification reduces the risk of sending credentials to spoofed endpoints.

Never use:

- Plaintext HTTP connections for real credentials.
- Certificate-verification bypass options like `curl -k` or trust-all certificate managers.
- URL query parameters containing API keys/session IDs/Bearer tokens.
- Untrusted proxies capable of reading or logging secret fields without protective policies.

**TLS does not protect credentials once a proxy terminates TLS and logs them.** Every hop—client → gateway → origin → downstream—has its own trust boundary.

### 10.2. Gateways should forward only necessary context

```text
Client
  | HTTPS + credential per contract
  v
API Gateway / Reverse Proxy
  | verify API key / Bearer token / session when responsible
  | strip self-declared client identity headers
  v
Origin Application
  | trusted principal/context from trust boundary
  | object/tenant/field-level authorization
  v
Data Store / Downstream
```

Some gateways verify API keys, tokens, or cookies; others simply reverse-proxy to the app. **Never assume the gateway already authenticated requests** unless the actual design specifies it.

When forwarding identity context via headers like `X-User-ID` or `X-Tenant-ID`, the gateway must **strip/overwrite values sent by Internet clients**, and the origin must trust them only across an authenticated/protected link. Never allow clients to self-declare `ADMIN` roles to bypass object-level policies.

### 10.3. Distinguishing Origin and Proxy credentials

A forward proxy can demand:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

The client uses `Proxy-Authorization` when authenticating to the proxy; this is **not** an API key, session cookie, or origin Bearer token for normal requests. Never forward proxy credentials to the origin or send an Orders API access token to the proxy just because `407` appeared.

### 10.4. Redirects can send secrets to the wrong destination

Suppose a client sends:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

The server returns:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

The request following `Location` targets a **new origin** and must be handled separately. Never automatically reattach Bearer tokens or API keys to another host; some HTTP clients strip Authorization across origins, yet **exact behavior depends on library/configuration**.

Browsers scope cookies by domain/path/SameSite, yet overly broad cookie configurations can expose cookies to more hosts than needed. Avoid broad `Domain` attributes unless necessary and apply tight cookie scoping.

On redirects, check simultaneously:

1. Was the scheme downgraded from HTTPS to HTTP?
2. Does host/port differ from origins permitted to receive credentials?
3. Are method/body preserved or altered per `301`/`302`/`303`/`307`/`308`?
4. Would sensitive payloads or non-idempotent operations be replayed?
5. Are there redirect loops or excessive hops?

For sensitive SDKs, **disabling auto-follow redirects** to inspect `Location` manually is a helpful option.

### 10.5. Logs, traces, and audits need redaction

Never write verbatim:

```http
X-API-Key: <API_KEY>
Cookie: __Host-session=<SESSION_ID>
Authorization: Bearer <ACCESS_TOKEN>
Set-Cookie: __Host-session=<SESSION_ID>; Secure; HttpOnly
```

into access logs, debug traces, APM spans, exception messages, crash dumps, or CI artifacts. These fields can be **reused for unauthorized access** while unrevoked.

Instead, log non-sensitive metadata like **request ID, safe client/key ID, verified tenant, credential type, route, status, policy decision, and timestamp**, with controlled log access. Never use raw tokens as correlation IDs.

## 11. HTTP caching and caller-dependent data

Caching can violate authentication/authorization outcomes if a private response is stored and served to another principal.

A sensitive order response might choose:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept

{"id":812,"owner":"alice","state":"PAID"}
```

`no-store` forbids caches from storing the response; `private` tells shared caches not to store it per rules. This is an example strict choice; not every authenticated resource must forbid caching outright.

### 11.1. Authorization and shared caches follow specific rules

Under **RFC 9111**, shared caches face restrictions when requests contain `Authorization`. A response to such a request may be shared/reused only under explicit standard-permitted HTTP caching directives.

Avoid two extremes:

- “Because there is a Bearer token, shared caches are always safe.”
- “No response with Authorization can ever be cached.”

Actual policy must consider **`Cache-Control`, freshness, cache keys, `Vary`, permission state, and representation contents**.

### 11.2. Cookies and API keys do not give shared caches the same guarantee

Requests carrying `Cookie` or a **custom API key header** do not automatically trigger the exact special rules defined for the HTTP `Authorization` header. Thus proxies/CDNs can store and reuse responses if policy/config permits, even when contents are private.

**Never rely on `Set-Cookie` in a response to assume it is automatically uncacheable.** Set `Cache-Control` and design cache keys per security requirements, especially on login/session endpoints and personal-data routes.

### 11.3. Vary does not replace authorization

`Vary: Accept` or `Vary: Origin` handles representation/policy dimensions, not creating a security boundary between Alice and Bob.

If a resource is cached per user, explicitly design **entry isolation, credential/session state checks, and invalidation when permissions change**. Adding `Vary: Cookie` or `Vary: Authorization` without evaluating all other cache rules does not guarantee safety.

### 11.4. 304 does not grant access

Client sends a conditional GET:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
If-None-Match: "order-812-v3"

```

If the token was revoked or the principal may no longer view the order, never let a matching ETag return `304 Not Modified` to grant unauthorized access to cached data. **Revalidation remains subject to authentication, authorization, and cache rules**.

### 11.5. Content negotiation and error bodies

`Accept: application/json`, `Accept-Language: vi`, or `Accept-Encoding: gzip` can affect representation, yet **never change the principal or grant permissions**.

A `401`/`403` error may use `Content-Type: application/problem+json`, gateway-generated HTML, or an empty body. When handling it, read the **actual received status, headers, and Content-Type**, never assuming request `Accept` guarantees JSON.

### 11.6. Transport errors differ from credential errors

| Signal | Interpretation |
|---|---|
| Complete `401` response | Authentication challenge or invalid credential per contract |
| Complete `403` response | Policy denial, possibly from API/WAF/gateway |
| `429` with `Retry-After` | Rate limiting; do not treat as invalid key/token |
| `502`/`503`/`504` | Origin/upstream/infrastructure error; does not prove lacking permission |
| TLS certificate failure before headers | No reliable HTTP status yet |
| Timeout after POST | Server **may have executed the operation**; requires idempotency or status check |
| Truncated body after receiving `200` | Status arrived yet representation may be incomplete |

Never retry a write operation with a different credential just because of a timeout; idempotency is **separate** from choosing API key/cookie/Bearer.

## 12. Java 11+: three ways to call with HttpClient

The example below uses Java 11+ `java.net.http.HttpClient` to illustrate **API key header, Bearer token, and session cookie via CookieManager**. All URIs are hypothetical domains; the code creates no real keys/tokens/sessions. Environment variables represent **test credentials** issued per contract.

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class CompareHttpCredentialTransport {
    private static final URI API =
            URI.create("https://api.example.test/v1/orders/812");

    public static void main(String[] args) {
        HttpClient apiClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        String apiKey = System.getenv("API_KEY");
        if (apiKey != null && !apiKey.isBlank()) {
            HttpRequest keyRequest = HttpRequest.newBuilder()
                    .uri(API)
                    .timeout(Duration.ofSeconds(10))
                    .header("X-API-Key", apiKey) // Only when API requires this header.
                    .header("Accept", "application/json")
                    .GET().build();
            sendAndReport(apiClient, keyRequest, "API key");
        }

        String token = System.getenv("ACCESS_TOKEN");
        if (token != null && !token.isBlank()) {
            HttpRequest tokenRequest = HttpRequest.newBuilder()
                    .uri(API)
                    .timeout(Duration.ofSeconds(10))
                    .header("Authorization", "Bearer " + token)
                    .header("Accept", "application/json")
                    .GET().build();
            sendAndReport(apiClient, tokenRequest, "Bearer");
        }

        // Client with dedicated cookie jar. Assumes app has /login
        // using application/x-www-form-urlencoded over HTTPS.
        CookieManager cookieJar =
                new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
        HttpClient sessionClient = HttpClient.newBuilder()
                .cookieHandler(cookieJar)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        String user = System.getenv("TEST_USER");
        String password = System.getenv("TEST_PASSWORD");
        if (user != null && password != null) {
            String form =
                    "username=" + URLEncoder.encode(
                            user, StandardCharsets.UTF_8)
                    + "&password=" + URLEncoder.encode(
                            password, StandardCharsets.UTF_8);

            HttpRequest login = HttpRequest.newBuilder()
                    .uri(URI.create("https://app.example.test/login"))
                    .timeout(Duration.ofSeconds(10))
                    .header("Content-Type",
                            "application/x-www-form-urlencoded")
                    .POST(HttpRequest.BodyPublishers.ofString(form))
                    .build();

            try {
                HttpResponse<Void> loginResult = sessionClient.send(
                        login, HttpResponse.BodyHandlers.discarding());
                System.out.println("Session login HTTP: "
                        + loginResult.statusCode());

                if (loginResult.statusCode() >= 200
                        && loginResult.statusCode() < 300) {
                    // CookieManager sends matching cookies received
                    // via Set-Cookie on the login response.
                    HttpRequest account = HttpRequest.newBuilder()
                            .uri(URI.create(
                                    "https://app.example.test/v1/account"))
                            .timeout(Duration.ofSeconds(10))
                            .GET().build();
                    sendAndReport(sessionClient, account, "Session cookie");
                }
            } catch (IOException e) {
                System.err.println("Login network error: "
                        + e.getClass().getSimpleName());
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
    }

    private static void sendAndReport(
            HttpClient client, HttpRequest request, String label) {
        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();
            System.out.println(label + ": HTTP " + status);

            if (status == 401) {
                System.out.println("Valid credential required per contract.");
                // For HTTP auth, inspect WWW-Authenticate if present.
            } else if (status == 403) {
                System.out.println("Denied by permission/policy.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Inspect Location/redirect first.");
            } else if (status >= 200 && status < 300) {
                System.out.println("HTTP success; inspect business result if needed.");
            }
        } catch (IOException e) {
            System.err.println(label + ": network/I/O error "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
```

### 12.1. Limitations of the example

1. **API key:** `X-API-Key` is valid only if required by contract; it is not a universally standardized header for all APIs.
2. **Bearer:** token is pre-supplied in the environment; the code does not issue tokens, verify signatures, refresh, or infer users.
3. **Cookie:** `CookieManager` helps a Java HTTP client retain/send cookies from `Set-Cookie`. It **does not replicate full browser security policies** like SameSite, preflight, or CSRF; the login endpoint example is hypothetical.
4. **Cookie scope:** reuse `sessionClient` only for trusted origins; never mix sessions of multiple users into one cookie jar.
5. **TLS:** URLs use HTTPS with no trust-all certificate setup. Production must enforce certificate/hostname validation.
6. **Response body:** `BodyHandlers.discarding()` consumes and drops content, suitable for finite responses when only status matters. Streaming/large bodies require fitting handlers and resource management.
7. **Credentials:** never print `apiKey`, `token`, `password`, `Cookie`, or `Set-Cookie`. Environment variables are illustrative only; production requires secret management and log/heap-dump protections.
8. **Retry:** the example performs no auto-retry or auto-redirect; a `403` must never cause the client to try higher-privileged credentials or loop infinitely.

### 12.2. Java HttpClient does not throw solely for HTTP 403

When the server returns `401`/`403`/`404`, `client.send()` typically returns an `HttpResponse` with `statusCode()`, **without throwing IOException just for 4xx codes**. Conversely, DNS/TLS/connect timeouts throw `IOException` with no response status.

This cleanly separates **HTTP status** from **transport exceptions**. When using body handlers returning `InputStream`, drain or close the stream before discarding the request; never let repeated error paths exhaust the connection pool.

## 13. JavaScript: comparing the three transmission methods in a frontend

The functions below illustrate placing credentials in requests, **not advocating hard-coding real keys or tokens into frontend code**.

### 13.1. Public API key for quota/project

```javascript
async function readPublicUsage(projectKey) {
  const response = await fetch(
    "https://api.example.test/v1/public-usage",
    {
      headers: { "X-API-Key": projectKey },
      redirect: "error"
    }
  );
  if (!response.ok) throw new Error("HTTP " + response.status);
  return response.json();
}
```

**Use only with keys explicitly designed by the API for public/browser clients.** A secret key granting admin rights or private data access must never be embedded in JavaScript shipped to browsers.

### 13.2. Bearer access token from a permitted flow

```javascript
async function readPrivateOrder(orderId, accessToken) {
  const response = await fetch(
    "https://api.example.test/v1/orders/"
      + encodeURIComponent(orderId),
    {
      headers: {
        "Authorization": "Bearer " + accessToken,
        "Accept": "application/json, application/problem+json"
      },
      redirect: "error"
    }
  );
  if (response.status === 401) {
    throw new Error("Missing or invalid access token");
  }
  if (response.status === 403) {
    throw new Error("No permission for this order");
  }
  if (response.status === 404) {
    throw new Error("Order not found or inaccessible");
  }
  if (!response.ok) throw new Error("HTTP " + response.status);
  return response.json();
}
```

The token was issued by a permitted flow with matching audience/scope; this code handles neither token issuance nor secure storage. Do not assume a token placed in a frontend acts as a secret credential **immune to XSS**.

### 13.3. Browser-managed session cookie

```javascript
async function readOwnProfile() {
  const response = await fetch(
    "https://app.example.test/v1/account",
    {
      credentials: "include",
      headers: { "Accept": "application/json" },
      redirect: "error"
    }
  );
  if (response.status === 401) {
    throw new Error("Session is no longer valid");
  }
  if (response.status === 403) {
    throw new Error("No permission to view this profile");
  }
  if (!response.ok) throw new Error("HTTP " + response.status);
  return response.json();
}
```

No `Cookie` header is manually set by JavaScript. The browser selects cookies per policy. Since this URI may be cross-origin relative to the current page, **proper CORS and credentials mode** are needed.

### 13.4. Why fetch can reject even when the server returned 403

Standard `fetch()` **resolves to a Response** for HTTP 401/403/500, allowing code to inspect `response.status`. Yet on TLS/network failures, blocked redirects, or CORS blocking script access to the response, the Promise can **reject before the script ever sees an HTTP status**.

When debugging, never display every `TypeError: Failed to fetch` as “Wrong password.” Distinguish CORS, network, aborted requests, timeouts, and HTTP statuses through appropriate telemetry.

## 14. cURL practice: API key, Bearer, cookie jar

The syntax below illustrates **Unix shells** and hypothetical servers. Never run with real credentials in shared terminals; never test by modifying production resources.

```bash
# A. API key in a custom header of an API with a matching contract.
curl --http1.1 -i \
  -H "X-API-Key: $API_KEY" \
  https://api.example.test/v1/usage

# B. Bearer token for an API.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  https://api.example.test/v1/orders/812

# C. Session cookie from a safe test cookie jar
#    created by an authorized login flow.
curl --http1.1 -i \
  --cookie cookie-jar.txt \
  https://app.example.test/v1/account

# D. No credentials: observe challenge/status.
curl --http1.1 -i \
  https://api.example.test/v1/orders/812

# E. Print HTTP status only; discard body on Unix shell.
curl --http1.1 -sS -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  https://api.example.test/v1/orders/812
```

**Cookie jar security note:** `cookie-jar.txt` is just an illustrative filename from a test login step, not a pre-existing file in the module. It can contain reusable session IDs, so **restrict file permissions and delete/revoke it after the exercise**; never commit it to git or attach it to tickets.

Other cURL behaviors:

- `--cookie-jar <file>` can save cookies from `Set-Cookie` when an API login runs; that file is sensitive data.
- `-i` prints response headers/body; personal data may appear.
- `-I` sends **HEAD**, not an ordinary GET.
- `-v` and traces can expose Authorization, API keys, cookies, and query strings in logs.
- `-L` auto-follows redirects; understand credential/host forwarding policies before enabling with secrets.
- `-k`/`--insecure` disables TLS checks; never use it to “fix” certificate errors in production.
- Environment variables get shell-expanded onto process command lines, sometimes visible in process inspection/debugging; choose secret-passing mechanisms fitting your threat model.

On Windows PowerShell, environment variable syntax differs (e.g., `$env:ACCESS_TOKEN`) and `/dev/null` may need changing to `NUL`. Do not copy Unix commands blindly while ignoring shell quoting errors.

### 14.1. Quick result reading table

| When testing | What you may see | What to check |
|---|---|---|
| Missing API key | 401/403 per contract | Correct header name? API key scheme? |
| Revoked API key | 401/403 | Key state, project, environment, quota |
| Expired session cookie | 401 or login redirect | Session store, cookie scope, logout |
| Expired Bearer token | 401 `invalid_token` | Issuer, audience, exp/revocation |
| Valid Bearer lacking scope | 403 `insufficient_scope` | Action permissions |
| Valid credential, cross-tenant object | 403/404 | Ownership, tenant policy |
| Browser CORS error | May be unable to read status | Preflight, allow-origin/credentials |
| TLS handshake failure | No HTTP status | Certificate/hostname/trust |

Never guess from the response body alone; track **actual status, media type, challenge, and which layer produced the response**.

## 15. Designing tests comparing all three methods

A system combining API keys, cookies, and Bearer must **test both success and denial paths**. Testing only “valid credential returns 200” misses numerous authorization flaws.

| Test case | What to verify |
|---|---|
| No credential on protected resource | HTTP status/challenge matches contract |
| Wrong API key, wrong-env key, revoked key | Denied; key not leaked in logs |
| API key with quota yet lacking data permissions | Valid key cannot automatically read/edit all objects |
| Frontend exposes key in JavaScript bundle | Key is not used as a sensitive authorization secret |
| Unauthenticated/expired session cookie | No valid principal; redirect/401 matches contract |
| Session ID modified before login | ID rotation / session fixation protection works |
| Logout from one device | Server invalidates session; browser clears scoped cookie |
| Cookie missing Secure/HttpOnly/SameSite per policy | Misconfiguration caught by tests/linters |
| POST with cookie missing CSRF proof | Rejected per policy with no side effects |
| CORS preflight with Authorization or X-API-Key | Preflight succeeds and **real request still enforces AuthN/AuthZ** |
| Expired or wrong-audience Bearer | 401 + proper challenge; wrong-purpose token rejected |
| Bearer with scope yet wrong tenant/owner | 403/404, representation not leaked |
| Refresh token sent to resource API | Rejected; only right-purpose token accepted |
| Same request carries cookie and Bearer of different principals | Does not pick higher-privileged principal implicitly; follows contract |
| Redirect to another HTTPS origin | Credentials not forwarded outside allowed scope |
| Shared cache serving private data | Responses never mixed across users/tenants |
| Gateway injects or client spoofs identity headers | Origin rejects data not crossing trust boundary |
| WAF 401/403 differs from API body | Client reads actual received status/Content-Type |
| TLS failure or timeout | Does not fabricate status; retries respect idempotency |
| HEAD/204/304 | Does not parse nonexistent bodies; does not bypass permissions |

### 15.1. Testing the principal × action × object matrix

Example:

```text
Principals:
  alice: customer of shop-a
  bob: customer of shop-b
  service-reporting: read-only service account

Actions:
  GET /v1/orders/{id}
  PATCH /v1/orders/{id}
  DELETE /v1/orders/{id}

Objects:
  order-812: owner=alice, tenant=shop-a, state=DRAFT
  order-913: owner=bob, tenant=shop-b, state=SHIPPED

Expected:
  Alice GET order-812     -> allow if policy matches
  Alice GET order-913     -> deny/masked 404
  Reporting PATCH any     -> deny
  Bob PATCH order-913     -> deny if state policy forbids editing
```

Run the same matrix across **API key/service credential**, **session cookie**, and **Bearer token** whenever those mechanisms are genuinely supported by the API. The goal is proving **credentials never bypass object-level authorization**.

### 15.2. Testing that no unauthorized side effects occur

If a `POST`/`PATCH` returns 403, tests should check beyond status codes:

1. Database was not illegally modified.
2. No unauthorized events, emails, webhooks, or payments were emitted.
3. No sensitive fields returned in response body.
4. Logs contain no raw keys, cookies, tokens, or passwords.
5. Alternate routes to the same operation remain protected.
6. Policy engine errors never flip `DENY` to `ALLOW`.

**A 403 response after executing a side effect** is still a vulnerability: a status code cannot undo an action that already happened.

## 16. Scenario exercises

### A — Public key in frontend

```javascript
const API_KEY = "PUBLIC_PROJECT_KEY_EXAMPLE";
fetch("https://api.example.test/v1/orders/812", {
  headers: { "X-API-Key": API_KEY }
});
```

**Question:** Can this string downloaded to browsers serve as a secret guaranteeing only Alice accesses order 812?

### B — Cookie carrying a valid session

```http
GET /v1/orders/913 HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<SESSION_ALICE>

```

Order 913 belongs to Bob. **Question:** Does the valid cookie permit returning 200 and Bob's data?

### C — Sufficient scope, wrong audience

```text
Token has a valid signature and is unexpired.
scope = orders:read
aud   = payments-api
Request: GET /v1/orders/812 at orders-api
```

**Question:** Should the resource server accept the token?

### D — Valid token lacking write scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

**Question:** Should the client infinitely retry the same token or request permission via a permitted flow?

### E — Cookie sent automatically

```http
POST /v1/profile/change-email HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<SESSION_ID>
Content-Type: application/x-www-form-urlencoded

email=attacker%40example.test
```

**Question:** Does `HttpOnly` automatically block CSRF? What protections does the server need?

### F — Different custom API key and Bearer

```http
X-API-Key: <APP_KEY>
Authorization: Bearer <USER_ACCESS_TOKEN>
```

**Question:** When can both be used in a single request? Do these two fields automatically represent the same user?

### G — Browser reports CORS error

```text
Frontend sends Authorization to another origin.
OPTIONS preflight gets 401 from gateway for missing token.
Actual GET is never sent.
```

**Question:** Did the resource server fail authenticating the GET? What should be checked?

### H — Cookie deleted on logout

```text
Browser deletes session cookie per Set-Cookie Max-Age=0.
Server does not delete the corresponding session.
Attacker copied the session ID prior to logout.
```

**Question:** Can the attacker still access the session? What action is required on the server?

### I — API key in URL over HTTPS

```http
GET /v1/usage?api_key=<SECRET_KEY> HTTP/1.1
Host: api.example.test

```

**Question:** Is HTTPS enough to ensure this URL never leaks the key?

### J — Gateway already verified API key

```text
Gateway sees shop-a project API key is valid.
Origin receives GET /orders/913, an order belonging to shop-b.
Origin skips tenant check and returns 200.
```

**Question:** Where is the bug? Does a valid key replace order-level authorization?

### K — Session cookie and JWT inside cookie

```text
Application stores a signed JWT under Cookie: session=...
Browser automatically sends this cookie on matching requests.
```

**Question:** Can you claim CSRF risk is gone just because the cookie value is a JWT?

### L — Misused refresh token

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <REFRESH_TOKEN>

```

**Question:** Why should the resource server reject this token instead of treating it as an access token?

### M — Redirect to another origin

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

**Question:** Should the client resend the API key/Bearer token used for `api.example.test` to the new origin?

### N — Cache serving the wrong user

```text
Alice GET /v1/account with session cookie -> 200 Alice's JSON.
A CDN caches by URL without separating principals.
Bob GET same path -> receives Alice's JSON.
```

**Question:** Is this an authentication, caching, or authorization bug? Can it be fixed merely by adding `Vary: Accept`?

### O — TLS timeout during payment POST

```text
Client POST /v1/payments with valid Bearer token.
Client drops connection after sending request, before HTTP headers arrive.
```

**Question:** Can you treat this as 401, obtain a new token, and immediately POST again?

### P — Multiple Set-Cookie headers

```http
Set-Cookie: __Host-session=<SID>; Secure; HttpOnly; SameSite=Lax; Path=/
Set-Cookie: locale=vi; Secure; SameSite=Lax; Path=/
```

**Question:** Does the subsequent `Cookie` request header send back `Secure; HttpOnly; SameSite=Lax` like ordinary cookie pairs?

### Answers and explanations

1. **A:** No. Frontend keys are observable and should only serve as project/public identifiers when the API permits; the server must authenticate and authorize users separately.
2. **B:** No. The session identifies Alice, yet Bob's object belongs to another tenant; check owner/tenant and return 403/masked 404 per policy.
3. **C:** No. Wrong audience means the token was not issued for orders-api, even with valid signature/expiry.
4. **D:** `403 insufficient_scope` states token permission is insufficient; retrying the same token grants no new rights. Follow an authorized permission/consent flow.
5. **E:** No. HttpOnly stops JS from reading cookies directly, not browsers from sending cookies. Apply CSRF tokens/Origin checks/SameSite and proper authorization.
6. **F:** Both may be used **when the contract explicitly requires** an API key identifying the project and a Bearer token identifying principal/permissions. Never assume both represent the same subject.
7. **G:** The actual GET may never have been sent. Check gateway preflight handling and CORS policy; preflight does not replace GET authentication.
8. **H:** Yes, if the session remains valid on the server. Invalidate the server-side session while clearing the scoped cookie.
9. **I:** No. HTTPS protects in-transit payloads, yet URLs can be saved in access logs, analytics, history, and copies.
10. **J:** Object-level authorization/tenant checks were skipped at the origin. A valid API key does not permit viewing shop-b data.
11. **K:** No. Whenever the browser automatically attaches a JWT cookie, CSRF concerns depend on how requests are sent. Verify the JWT and apply CSRF controls where appropriate.
12. **L:** Refresh tokens are for the authorization server, not resource APIs. APIs must check token purpose/audience.
13. **M:** Not automatically. Check host, scheme, port, audience, cookie scope, and redirect policy to prevent leaking credentials.
14. **N:** Severe flaw in shared caching/response isolation policies. `Vary: Accept` does not isolate by principal; apply proper cache controls and isolation keys.
15. **O:** You cannot be sure whether the server executed the payment. There is no HTTP status; use an idempotency key or status lookup before retrying.
16. **P:** No. The browser sends `Cookie: __Host-session=<SID>; locale=vi` when eligible; attributes govern user-agent storage/transmission only.

## 17. Checklist for choosing and operating credential transport

1. **Choose the right identification scope:** user, browser session, service account, or project.
2. **Read the exact contract:** API key headers vary by system; Bearer uses `Authorization`; cookies use `Set-Cookie`/`Cookie`.
3. **Never put credentials in URLs:** keys, tokens, and session IDs are secrets that can be logged.
4. **Use verified TLS:** never disable certificate/hostname checks; protect every trusted hop.
5. **Protect keys:** secret manager, rotation, revocation, least privilege, quotas, and auditing.
6. **Protect sessions:** unpredictable IDs, timeouts, ID rotation, logout/invalidation, and cookie attributes.
7. **Understand Secure/HttpOnly/SameSite:** each mitigates part of the risk, never replacing AuthZ.
8. **Defend cookie-based writes against CSRF:** Origin/CSRF tokens/SameSite and safe methods where appropriate.
9. **Defend against XSS and token leaks:** never treat frontend key/token storage as an absolute vault.
10. **Verify Bearer thoroughly:** issuer, audience, expiry, signature/introspection, token purpose, and revocation per profile.
11. **Authorize per resource:** scope/role + owner/tenant/state/fields, not merely checking credential validity.
12. **Never confuse OAuth ID tokens, access tokens, and refresh tokens:** distinct purposes and recipients.
13. **CORS is not authentication:** preflight is only cross-origin policy, granting no object permissions.
14. **Choose appropriate statuses:** 401/challenge, 403, masked 404, 407 proxy, 429 quota, 5xx upstream.
15. **Separate cookies from Authorization:** browser-auto-sent Cookie headers follow different policies than JS-attached tokens.
16. **Handle mixed credentials carefully:** API key + Bearer or cookie + token need clear precedence/trust policies.
17. **Guard proxies/gateways:** strip self-declared identity headers, protect internal metadata, and avoid logging secrets.
18. **Control caching:** private responses must not mix across principals; never rely solely on `Vary`.
19. **Control redirects:** never forward keys/tokens to origins outside allowed lists.
20. **Separate HTTP status from transport errors:** TLS/DNS/timeouts can occur before any response exists.
21. **Ensure no side effects occur after denials:** test POST/PATCH/DELETE from under-privileged principals.
22. **Clean up response streams:** 401/403 responses carry bodies; drain/close/cancel properly to protect connection pools.
23. **Measure without leaking secrets:** use request IDs, safe client IDs, policy decisions, and redacted audit logs.
24. **Test lifecycles:** key rotation, session logout, token expiry, revocation, and permission changes.

**Conclusion:** **API keys**, **session cookies**, and **Bearer access tokens** all transmit access credentials over HTTP yet **do not replace one another**. API keys typically bind to applications/projects under custom contracts; cookies carry session state per browser rules and require CSRF/session management; Bearer tokens present granted access rights via `Authorization`, requiring issuer/audience/scope/lifecycle validation and replay protection. Whichever method you choose, the server still must **verify credentials properly, establish a trusted principal, check action/object/tenant permissions**, select accurate status codes, and guard secrets across TLS, logs, gateways, caches, and redirects.
