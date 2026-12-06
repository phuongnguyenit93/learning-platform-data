# Tokens in Cookies

A **bearer token** is used under the principle *anyone who possesses the token can try to use that token*; on the Resource Server (RS) side, it must verify validity and access rights. In a browser, a **cookie** is a mechanism for storing and automatically sending data according to browser policies. When placing a bearer access token into a cookie, the designer is combining **a credential with API access rights** with **a mechanism that automatically transmits credentials with requests**. This combination can be convenient, but brings specific risks such as **CSRF, session hijacking, token leakage via cookies, SameSite/CORS differences, and difficulty controlling where the token is sent**.

This lesson belongs to the **Bearer token** chapter with the topic **Tokens in Cookies** of module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. The content focuses on **opaque access tokens** in OAuth 2.0: distinguishing cookies containing access tokens from **cookies containing session IDs for a BFF**, how to pass tokens to the RS, checking via **introspection**, as well as scope, audience, lifetime, refresh tokens, revocation, caching, and availability.

> **Key message:** **Cookies do not turn a bearer token into a replay-resistant token.** `HttpOnly` reduces the risk of JavaScript reading the token, `Secure` restricts transmission over HTTPS, and `SameSite` helps defend against certain CSRF patterns; **no attribute replaces token verification, API authorization, or secure session design**. For many web applications, **a cookie containing a random session ID with access/refresh tokens kept on the backend (BFF)** is a more controllable choice than placing raw OAuth access tokens in browser cookies.

## 1. Distinguishing Cookies, Bearer Access Tokens, and Session IDs

Three things often appear together, yet are not the same:

| Concept | Role | Who issues/manages it? | Where is it sent? |
|---|---|---|---|
| **HTTP cookie** | Browser mechanism to store and automatically attach name–value pairs to matching requests | Server sets via `Set-Cookie`; browser enforces cookie attributes | Matching host/path/SameSite conditions |
| **OAuth bearer access token** | Credential allowing a client to request access to protected resources | Authorization Server (AS) | Usually in `Authorization: Bearer ...` to RS per RFC 6750 |
| **Session ID** | Application session identifier, linked to server-side state | Application/BFF or session service | Usually inside a cookie sent back to the application |

**A session ID can be a bearer credential in the security sense**: anyone who obtains the session cookie can try to hijack the session. Yet that session ID **is not automatically an OAuth access token**. It typically only looks up a session in the application/BFF store; the BFF is the party holding the access token used to call backend APIs.

### Two Very Different Cookies

**A. Cookie directly containing an OAuth access token:**

```http
Set-Cookie: __Host-access_token=opq_R8f4Lz...; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=600
```

The browser holds the **access token value**; the server receives requests with the cookie and must have logic to **actively convert or verify** the token. A cookie does not automatically become a Bearer header.

**B. Cookie containing a session ID for a BFF:**

```http
Set-Cookie: __Host-session=sess_8kQw4Y...; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

The browser holds only an **unpredictable session ID**. The BFF looks up the server-side session state and retrieves the protected access token/refresh token to call the RS.

Both examples are illustrative designs, not configurations to apply verbatim across all browsers, routes, or login flows.

## 2. How Does RFC 6750 Specify Bearer Token Usage?

**RFC 6750 — OAuth 2.0 Bearer Token Usage** describes how clients use OAuth bearer access tokens when calling protected resources. The common and recommended method is the HTTP authorization header:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_R8f4Lz...
Accept: application/json
```

RFC 6750 also describes limited conditions for passing tokens via form body and query parameters, but **putting a token in an HTTP cookie is not an access token transmission method standardized by RFC 6750**.

This has several consequences:

1. **Standard OAuth Bearer RS implementations do not by default read access tokens from `Cookie`.**
2. If a gateway/backend decides to accept tokens from cookies, that is an **additional application contract**, requiring design for extraction, CSRF defense, preventing multiple credential sources, and token verification.
3. Cookies are automatically sent by the browser on matching requests, whereas Bearer headers are usually **actively added by application code** to requests.
4. Access tokens should not be placed in query strings because URLs can leak into history, access logs, referrers, analytics, and monitoring systems.
5. Whether the token arrives in a header or a cookie, the RS must still verify opaque tokens via AS/introspection and perform authorization.

### Cookies Do Not Automatically Become Authorization Headers

Request from browser:

```http
GET /api/orders/42 HTTP/1.1
Host: app.example.com
Cookie: __Host-access_token=opq_R8f4Lz...
```

Different from request:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_R8f4Lz...
```

**Do not assume the two are equivalent.** If an application supports token-bearing cookies, a **trusted gateway or backend** must know how to extract the token from the cookie for the right routes and turn it into a credential that the RS verifies. Forwarding the cookie untouched to an API without a support contract will likely cause the RS to return 401 because it sees no Bearer header.

## 3. Three Architectural Models to Choose Explicitly

| Model | What does the browser hold? | Who calls the RS with a Bearer header? | Advantages | Main risks/costs |
|---|---|---|---|---|
| **A — BFF + session cookie** | Session ID, does not hold raw OAuth tokens | **BFF** | Tokens stay server-side; cookie scoped only to app; easy to separate API tokens | Must operate sessions, token store, CSRF, session hijacking, BFF availability |
| **B — Access token in HttpOnly cookie** | Raw OAuth access token in cookie | Backend/gateway/RS designed to read cookie then verify | Fewer intermediate session layers in some architectures | Auto-sent cookies cause CSRF; token present in browser; complex domain/path/refresh |
| **C — Client stores token and explicitly attaches header** | Access token in app memory or designated storage | Frontend/client | Fits many standard Bearer APIs; does not rely on auto-sent cookies | XSS can steal or use token; storage/refresh policy is hard |

**Model A** is typically the preferred choice when a web application can operate a BFF. It does not eliminate all web session risks: the session cookie is still a credential and needs CSRF, XSS, and cookie/session hardening.

**Model B** requires a **deliberate architectural decision**. Do not accidentally enable reading access tokens from cookies on every endpoint. Only support it after designing the corresponding parser, CSRF, domain, middleware, and error-handling policies.

**Model C** avoids using cookies to automatically attach OAuth access tokens, but does not fundamentally solve compromised JavaScript risks. The choice depends on threats, browser environment, backend protection capabilities, and user experience.

## 4. Standard Flow Under the BFF Model: Browser Sees Only the Session Cookie

Suppose application `https://app.example.com` displays orders fetched from `https://api.example.com/orders`, and the AS is located at `https://auth.example.com`.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant B as Browser
    participant F as BFF tại app.example.com
    participant A as Authorization Server
    participant R as Orders API
    U->>B: Chọn đăng nhập
    B->>F: GET /login
    F->>F: Sinh state + PKCE verifier/challenge
    F-->>B: Redirect đến AS
    B->>A: Authorization request
    A->>U: Xác thực và consent nếu cần
    A-->>B: Redirect callback kèm code, state
    B->>F: GET /oauth/callback
    F->>F: Kiểm tra state, issuer, redirect và transaction
    F->>A: POST /token + code + PKCE + client authentication
    A-->>F: Opaque access token và refresh token nếu cấp
    F->>F: Lưu token server-side, tạo session ID ngẫu nhiên
    F-->>B: Set-Cookie HttpOnly Secure SameSite
    B->>F: GET /api/orders với session cookie
    F->>F: Xác minh session và chính sách CSRF nếu phù hợp
    F->>R: GET /orders + Authorization Bearer token
    R->>A: Introspection khi cache miss
    A-->>R: active, scope, aud và metadata phù hợp
    R->>R: Kiểm tra quyền trên order/tenant
    R-->>F: Dữ liệu hoặc lỗi
    F-->>B: Kết quả theo phiên ứng dụng
```

**Security point of the flow:** The browser **does not receive the raw OAuth access token** in a JavaScript response or in a cookie. The browser receives a **session ID**. The BFF performs the token exchange, protects the access/refresh tokens, and attaches the Bearer header on requests to the RS.

### An Illustrative Session Storage Structure

```yaml
session_record:
  session_key_hash: "hmac-of-session-id"
  user_key: "trusted-issuer|user-123"
  oauth_client_id: "orders-web-backend"
  access_token_ref: "vault://sessions/8kQw/access"
  refresh_token_ref: "vault://sessions/8kQw/refresh"
  granted_scopes: ["orders:read"]
  granted_audience: "https://api.example.com/orders"
  session_expires_at: "2026-12-05T04:00:00Z"
  last_activity_at: "2026-12-05T03:20:00Z"
  revoked: false
```

This is an **illustrative schema**, not a mandatory OAuth or session store format. In real implementations, access to the session/token store must be restricted, data at rest protected, HMAC keys/secrets protected, and TTL and logout policies applied.

### Why Is a Session ID Different from an Access Token?

- A **Session ID** identifies the session between the browser and the BFF. It only has meaning within the **BFF's session contract**.
- An **OAuth access token** allows the BFF to call the RS under the granted scope/audience.
- When the session is invalidated, the BFF stops using tokens on behalf of the session even if the AS has not yet revoked the access token.
- When the access token expires or is revoked, the BFF must obtain a new token via a valid flow or deny; the browser session does not automatically keep the AS's token valid.

**Never use a session ID as a Bearer access token sent directly to Orders API** unless the system has explicitly defined a separate conversion mechanism. The BFF should not assume they are interchangeable.

## 5. When Placing OAuth Access Tokens Directly in Cookies

An application might place an opaque access token into an `HttpOnly` cookie:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-access_token=opq_a6N2...; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=600
Cache-Control: no-store
Content-Type: application/json

{"ok": true}
```

The browser will automatically send the cookie to `app.example.com` on matching requests:

```http
POST /api/orders/42/confirm HTTP/1.1
Host: app.example.com
Cookie: __Host-access_token=opq_a6N2...
Content-Type: application/json

{"confirm": true}
```

A backend/gateway **can** be designed to:

1. Read only the designated credential cookie, rejecting duplicate names or multiple ambiguous authentication sources.
2. Perform authentication only on endpoints configured to accept cookies.
3. Extract the token **intact**, verifying it has a value and fits the parser.
4. If the backend itself is the RS: call introspection or verify per contract, checking `active`, audience, scope, expiration, and business permissions.
5. If the backend is a proxy to another RS: **do not forward unnecessary cookies**; use `Authorization: Bearer` in back-channel requests with trust controls.
6. Protect state-changing operations with **CSRF defense** because the browser sends cookies automatically.
7. Ensure the token does not leak via `Cookie` logs, HTTP caches, tracing, or error reporting.

### Important Limitation: The Cookie Still Holds the Raw Token

Although `HttpOnly` prevents JavaScript from reading `document.cookie`, the token still resides in the **browser cookie store** and is sent to the server under cookie conditions. With certain device, browser, proxy, or server compromises, the token can still be stolen. That token value can typically be **replayed** elsewhere if it is merely a bearer token without a sender constraint.

Putting the token directly in a cookie does not automatically solve all token protection problems; it **changes where the token lives and how requests carry the credential**.

## 6. Cookie Attributes That Determine Risk Level

When the browser holds a session cookie or an access-token cookie, attributes must be chosen deliberately.

| Attribute | Function | Recommendation/caution |
|---|---|---|
| **`Secure`** | Only sends cookie over secure connections (with browser localhost exceptions) | Mandatory for production HTTPS sessions/credentials |
| **`HttpOnly`** | Page-side JavaScript cannot read the cookie via APIs like `document.cookie` | Should be enabled for session cookies and credential-bearing cookies |
| **`SameSite=Strict`** | Restricts sending cookie on cross-site requests | Prevents more CSRF, but may disrupt navigation/login flows |
| **`SameSite=Lax`** | Allows some top-level cross-site navigations using safe methods | Often useful for web app session cookies; **not absolute CSRF protection** |
| **`SameSite=None`** | Allows sending cookie in cross-site contexts when browser conditions are met | Must include `Secure`; requires strong CSRF protection and considering third-party cookie blocking |
| **`Path`** | Limits request paths receiving the cookie | Not a strong enough security boundary to isolate multiple apps on the same host |
| **`Domain`** | Can expand cookie to matching subdomains | Avoid if unnecessary; host-only reduces exposure surface |
| **`Max-Age` / `Expires`** | Controls how long the browser keeps the cookie | Separate from OAuth access token expiration and backend session validity |
| **`__Host-` prefix** | Supporting browsers require `Secure`, `Path=/`, and no `Domain` | Useful to pin the cookie to the exact host |
| **`__Secure-` prefix** | Supporting browsers require setting the cookie over HTTPS with `Secure` | Does not replace `HttpOnly`, `SameSite`, or authorization |

Example of a host-only session cookie:

```http
Set-Cookie: __Host-session=sess_F6k7wB...; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

The **`__Host-`** prefix requires **no `Domain`**, **`Path=/`**, and **`Secure`** on supporting browsers. Do not write:

```http
Set-Cookie: __Host-session=sess_F6k7wB...; Domain=example.com; Path=/; Secure; HttpOnly
```

because setting `Domain` violates that prefix's rules.

### Is `Path` a Security Isolation Mechanism?

Do not rely on `Path=/app-a` to treat a cookie as completely safe from another application on the same host. Routes and scripts on the same origin can interact under the origin model; cookie paths alone **are not a security boundary equivalent to separate hosts/origins and backends**.

### Does `HttpOnly` Completely Prevent XSS?

No. `HttpOnly` makes it hard for JavaScript to read the cookie value, but malicious code executing in the application's origin **can still send same-origin requests with cookies automatically attached by the browser**, read responses permitted to the origin, or alter the UI to perform unauthorized actions. Prevent XSS with output encoding, appropriate CSP, dependency management, avoiding DOM injection, and other application controls.

## 7. SameSite: Understanding "Site" vs. "Origin" Correctly

Many bugs stem from treating **same-site** and **same-origin** as the same thing.

| Address | Compared to `https://app.example.com` | Consequence |
|---|---|---|
| `https://app.example.com/settings` | **Same-origin** and same-site | App's host-only cookie can be sent |
| `https://api.example.com` | **Cross-origin** but typically **same-site** under schemeful site | App's host-only cookie **is not automatically sent to the api host** |
| `https://shop.other.example` | Cross-origin and cross-site | SameSite policy applies per request |
| `http://app.example.com` | Different scheme; with schemeful same-site typically considered cross-site | `Secure` prevents sending production credentials over HTTP |

**Origin** consists of scheme, hostname, and port; **site** in modern SameSite behavior is usually based on scheme and registrable domain. Therefore:

- `app.example.com` and `api.example.com` can be **same-site yet different origins**.
- The browser **does not send an app's host-only cookie to an API subdomain** just because they are same-site.
- `SameSite=Strict`/`Lax` does not block every request coming from **a same-site subdomain** that is a different origin.
- **CORS is not a complete anti-CSRF wall**: some requests can be sent even if scripts cannot read responses, and simple form/navigation requests can cause side effects if the server does not enforce controls.

### SameSite and OAuth Callbacks

OAuth flows commonly redirect the browser from `auth.example.com` or an IdP domain back to `app.example.com/oauth/callback`. With `SameSite=Strict`, a session/transaction cookie might **not be sent during the cross-site navigation**, preventing the application from finding the pending `state`/PKCE transaction.

With `SameSite=Lax`, many browsers allow cookies on appropriate cross-site top-level **GET** navigations, which can facilitate authorization code callbacks using GET. If implementing **`response_mode=form_post`** or a cross-site POST callback, do not assume Lax sends the cookie; design secure transaction management per browser behavior and the actual OIDC/OAuth contract.

Never disable `state`/PKCE validation to fix a callback cookie issue. Rather, design the **OAuth transaction cookie**, callback method, and SameSite according to security requirements, then test on supported browsers.

## 8. CSRF: A Major Risk When Bearer Tokens Live in Cookies

**Cross-Site Request Forgery (CSRF)** occurs when an attacker causes a user's browser to send a request **carrying automatic credentials** to an application, even though the user did not intend that action.

If a Bearer token is stored in a cookie, the browser may automatically send the token whenever cookie conditions are met. This creates **ambient authority**: other scripts/pages can try triggering requests backed by the user's cookie.

### Illustrative Example

A user is logged into an order management application. An attack page tries to make the browser send a request changing the shipping address to:

```text
POST https://app.example.com/api/orders/42/address
Cookie: __Host-access_token=opq_...   (browser tự thêm nếu chính sách cho phép)
```

If the server only checks that the token has `active:true` without verifying **request origin and intent**, the operation may execute against the user's wishes.

**Note:** `SameSite` attributes, request/form dispatch methods, and browser configurations can block some attacks. However, do not rely on `SameSite` as the sole mechanism, especially with same-site requests from untrusted subdomains or when the application needs `SameSite=None`.

### Anti-CSRF Layers to Combine

| Mechanism | Role | Limitations |
|---|---|---|
| **Session-bound anti-CSRF token** | Server issues unpredictable value; client sends in header/form of state-changing operations | Must protect token, bind properly to session, and prevent injection |
| **`Origin` check** | Rejects origins outside allowlist for dangerous requests | Some requests/clients lack Origin; needs a trusted fallback policy |
| **`Referer` check when appropriate** | Supplements when Origin is missing and policy allows | Can be stripped by privacy policy; do not rely on proxy-spoofable data |
| **Fetch Metadata headers** | Uses `Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest` to restrict cross-site requests | Does not replace CSRF token checks across all browsers or clients |
| **`SameSite`** | Reduces browser auto-sending cookies in some cross-site contexts | Same-site subdomains and callback flows need attention |
| **No state changes via GET** | Keep safe methods free of side effects | Must audit all routes, including sensitive logout links |

**Well-designed systems typically combine a session-bound CSRF token with Origin/Fetch Metadata checks and appropriate SameSite**, especially for POST/PATCH/PUT/DELETE or sensitive data export/transfer actions.

### Is Double-Submit Cookie Enough?

A *double-submit cookie* pattern sometimes uses a readable cookie and requires JavaScript to send the same token in a header. However, a **naive** pattern that does not bind the token to a session can be affected by **cookie injection from a subdomain** or flawed session identification. If used, choose a signed and properly session-bound variant alongside Origin checks. Do not treat two matching values as conclusive proof across all threat models.

## 9. XSS: HttpOnly Helps, But Does Not Eliminate Risk

Placing an access token in an `HttpOnly` cookie prevents page-side scripts from reading the token value directly. However, malicious JavaScript executing in the application's origin can still:

- Send same-origin requests so the API automatically receives the cookie.
- Trigger write/delete operations if additional protections are absent.
- Read and exfiltrate API data the browser is permitted to access.
- Alter the UI, inject fake forms, or trick users into taking actions.
- Abuse frontend logic permitted to call sensitive endpoints.

Therefore, when comparing:

| Storage location | Can JavaScript read the raw token? | Does the browser attach credentials automatically? | Primary risk |
|---|---|---|---|
| `localStorage` | **Yes**, if script has same-origin access | Not auto-attached to Authorization header | XSS can steal token for replay |
| JavaScript memory | **Yes**, with XSS able to execute in relevant context | Not auto-attached to header unless app does it | XSS can steal/control token, issue requests |
| `HttpOnly` cookie with raw access token | **Not via `document.cookie`** | **Yes**, per cookie policy | CSRF, XSS request-forgery, browser/session theft |
| `HttpOnly` cookie with BFF session ID | **Not via `document.cookie`** | **Yes** to BFF | CSRF/session hijack; BFF must protect tokens and permissions |

No option makes an XSS-compromised origin trustworthy. **The advantage of a BFF is keeping raw OAuth tokens out of the browser**; it still requires XSS and CSRF defenses at the session/app layer.

## 10. Cookie Scope: Host-Only, Domain, and Token Paths

A cookie is not automatically sent to all subdomains. For example, the app issues:

```http
Set-Cookie: __Host-session=sess_A8k...; Path=/; Secure; HttpOnly; SameSite=Lax
```

That cookie is **host-only** for `app.example.com` because it has no `Domain`. The browser does not automatically send it to `api.example.com`, even though both belong to `example.com`.

If changed to:

```http
Set-Cookie: session=sess_A8k...; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

the cookie can be sent to multiple matching subdomains; this **expands the leakage surface**, especially if one subdomain hosts a legacy app, a third party, or suffers subdomain takeover.

**Do not fix an "API doesn't see the cookie" error by hastily adding `Domain=.example.com`.** Revisit the model: with a BFF, the browser calls `app.example.com/api/...` using the host-only cookie, and the BFF sends the Bearer header to `api.example.com` over the back-channel.

### When Multiple Apps Share a Domain

If multiple applications share a host, control:

- Routes and session namespaces for each application.
- Not reusing the same cookie name for sessions with different trust policies.
- Proper cookie prefix, path, expiration, and host/domain.
- Synchronized logout and invalidation.
- Whether a same-origin app can affect another; separate origins when a strong security boundary is required.
- Ensuring proxies/gateways do not automatically forward `Cookie` or `Authorization` from clients to backends in different trust domains.

## 11. CORS and Sending Cookies with Fetch

For **cross-origin** requests from a frontend to a cookie-supporting API, browser code may need `credentials: "include"`:

```javascript
fetch("https://api.example.com/orders/42", {
  method: "GET",
  credentials: "include",
  headers: { Accept: "application/json" }
});
```

For the frontend to **read a cross-origin response** with credentials, the server needs appropriate CORS configuration, such as:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

For credentialed responses, **do not use `Access-Control-Allow-Origin: *`** to let every origin read data. When allowing multiple origins, use an exact allowlist, validate Origin, and return the right headers per request. CORS preflight, methods, and allowed headers must also be handled properly.

**Three points never to confuse:**

1. `credentials: "include"` does not bypass `SameSite`, `Secure`, host/domain, path, or browser third-party cookie blocking policies.
2. CORS controls whether **scripts read responses**; it **does not replace CSRF protection** for state-changing actions.
3. `Set-Cookie` is a response header processed by the browser per policy; frontend JavaScript **cannot read it as an ordinary header** just because CORS allows the request.

### Cross-Site Cookies in Modern Browsers

When frontend and API are **cross-site**, cookies often require `SameSite=None; Secure` if the architecture demands cross-site transmission. However, browsers may **block or partition third-party cookies** by policy, making this model unreliable across all environments.

When possible, prefer a **same-origin BFF** for browser ↔ application flows. Do not design security on the assumption that every browser always accepts third-party cookies.

## 12. How Does a BFF Process Requests from Cookies to the Resource Server?

A BFF should implement **two separate layers**:

- **Browser–BFF layer:** Session cookie, CSRF checks, login management, session protection.
- **BFF–Resource Server layer:** Back-channel HTTP with `Authorization: Bearer ...`, verifying opaque tokens via AS/introspection at the RS.

Example request:

```http
GET /api/orders/42 HTTP/1.1
Host: app.example.com
Cookie: __Host-session=sess_A8k...
```

The BFF looks up the session:

```text
session = session_store.get(HMAC(session_cookie_value))

if session is absent or expired or revoked:
    return HTTP_401

if request changes state:
    enforce_csrf_origin_and_session_bound_token(request, session)

access_token = secure_token_store.get(session.access_token_ref)

if access_token missing or expired:
    access_token = obtain_new_token_by_valid_grant_if_allowed(session)

if access_token not available:
    return appropriate_auth_or_service_error

response = backend_http.get(
    url = configured_orders_api_url,
    headers = {
        "Authorization": "Bearer " + access_token
    }
)

return sanitized_response_to_browser(response)
```

This is **pseudocode**; real implementations must protect the session store, distinguish failed token refresh from AS outages, protect the HTTP client against SSRF, keep the right API audience, apply timeouts/retries, and prevent token leakage in logs.

**Do not copy the entire Cookie header from the browser to Orders API.** The API does not need the BFF's session ID. Only pass data and credentials for which the backend API has a clear contract.

### An Easy-to-Make Mistake: Using a Session Cookie as a Bearer Token

Wrong:

```text
Authorization: Bearer sess_A8k...
```

If Orders API expects an **OAuth access token**, it cannot treat the BFF's session ID as an AS-issued token. The BFF must use the actual OAuth access token issued for Orders API.

## 13. Opaque Tokens and Introspection: Cookies Do Not Replace Verification

The Resource Server cannot reliably infer `scope`, `aud`, `sub`, `exp`, or revocation status solely from an opaque token string.

Upon receiving the Bearer header sent by the BFF, the RS can call the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-orders-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_R8f4Lz...&token_type_hint=access_token
```

Example response:

```json
{
  "active": true,
  "client_id": "orders-web-backend",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

**RFC 7662** defines `active` as the core status field; other metadata are optional depending on the AS and caller permissions. If the RS requires a field to make an authorization decision and the AS omits it without equivalent trusted proof, **do not guess an allowing value**.

### The RS Checks More Than `active`

| Check | Question | Responsible party |
|---|---|---|
| **Token state** | Does the AS confirm the token is active? | RS + AS/introspection |
| **Issuer/tenant** | Does the result belong to the trusted domain the RS is allowed to accept? | RS |
| **Audience** | Was the token issued for **Orders API** rather than Billing API? | RS |
| **Scope** | Does `GET /orders/42` require `orders:read` and does the token have this scope? | RS |
| **Lifetime** | Is the token unexpired/within time constraints? | RS per AS contract |
| **Data permissions** | Is `user-123` allowed to view **order 42** in the current tenant? | RS/authorization service |
| **Sender binding** (if any) | Does proof of key/certificate possession match the token? | RS per mTLS/DPoP profile |

**A token in a browser cookie does not automatically inherit the cookie host's audience.** Cookie domain/path only govern where the browser sends the cookie, whereas **`aud`** issued by the AS specifies which RS is permitted to accept the access token.

### A Session May Remain Active After the Token Expires

A 30-minute BFF session does not mean the access token lives 30 minutes. If the AS issues a 10-minute access token, the BFF must refresh the token via a valid mechanism when needed and handle cases where refreshing is impossible. The RS still checks the new token's validity.

## 14. Should Access Tokens and Refresh Tokens Share a Cookie?

**Do not by default place both access tokens and refresh tokens into browser cookies.** Refresh tokens typically allow obtaining new access tokens and have longer lifetimes, so leakage consequences can be severe.

In a BFF:

- **Session ID** resides in the browser's `HttpOnly` cookie.
- **Access token** resides server-side, tied to the appropriate session, scope, and audience.
- **Refresh token** (if issued) resides server-side with strict protection, restricted access, rotation/replay detection, and AS revocation rules.
- The browser does not need to see either token to call BFF routes.

### Lifecycle Example

```text
09:00  AS phát access token T1 (expires 09:10)
09:00  BFF tạo session S (expires 09:30), đặt cookie S
09:08  Browser dùng cookie S; BFF gọi API bằng T1
09:11  T1 hết hạn
09:11  BFF sử dụng refresh token hợp lệ (nếu có) -> T2
09:11  BFF gọi API bằng T2; cookie S có thể giữ nguyên
09:20  Người dùng logout -> BFF vô hiệu session S
09:20  BFF cân nhắc yêu cầu AS revoke token/grant theo policy
```

**Exchanging an access token does not require rotating the session ID every time.** However, the system must prevent **session fixation**, rotate session IDs on login/privilege elevation per policy, and handle concurrent token refreshes safely.

### If the Refresh Token Is Revoked

The BFF must stop refreshing tokens with that refresh token. Whether already-issued access tokens are invalidated immediately **depends on AS policy**, not automatically on cookie logout or refresh token revocation.

### If Choosing to Store OAuth Tokens Directly in Cookies

Explicitly design **access cookie expiration**, secure token storage/refresh, and deletion policy on expiry. An `HttpOnly` cookie holding a refresh token is still a sensitive bearer credential that the browser can automatically send to the selected host/path, creating CSRF risk at the refresh endpoint without proper defenses.

## 15. Cookie Expiry Differs from Token Expiry and Session Expiry

At least three clocks must be distinguished:

| Timestamp | Where managed | Consequence on expiry |
|---|---|---|
| **Cookie `Max-Age`/`Expires`** | Browser | Browser may stop sending the cookie |
| **Application session at BFF** | BFF/session store | BFF rejects session even if browser still keeps cookie |
| **OAuth access token `exp`/`expires_in`** | AS and RS | RS rejects expired token |
| **Refresh token expiry** | AS | BFF cannot use that token to refresh access tokens |
| **Introspection cache TTL** | RS/cache | RS must re-verify token when TTL expires; do not auto-extend result |

**Do not use cookie expiration as proof of OAuth access token validity.** The browser might still send a cookie after the AS token was revoked. Conversely, an expired cookie does not mean the AS automatically revoked all issued access tokens.

### Expiration Configuration Example

```http
Set-Cookie: __Host-session=sess_A8k...; Secure; HttpOnly; Path=/; SameSite=Lax; Max-Age=1800
```

The cookie above has a maximum browser storage lifetime of roughly 30 minutes per configuration. If the BFF limits sessions to only 20 minutes or invalidates them on logout, **the server must block immediately** rather than relying solely on the browser deleting the cookie.

**Do not store a token timestamp in the browser and trust that value for authorization decisions.** The AS and RS determine access token validity; the BFF must manage refresh/session via trusted mechanisms.

## 16. Logout, Revocation, and Introspection Cache

With opaque tokens, the AS can mark a token as revoked. The RS only learns this on the next introspection call or through an appropriate invalidation mechanism. **Deleting a cookie in the browser does not force the RS to stop accepting a stolen access token.**

A secure BFF logout typically includes:

1. Identify the current session from the protected cookie.
2. **Invalidate the session on the server**, deleting token references per policy.
3. Clear the cookie in the browser with matching name/`Path`/`Domain`:

```http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

4. Consider calling the **revocation endpoint** (RFC 7009) for refresh/access tokens or grants per policy.
5. Terminate access from other sessions when business requirements call for "logout all devices."
6. Check the delay window during which the RS still accepts a token after revocation due to introspection cache and AS replication lag.

### Revocation Delay Example

```text
10:00:00  RS introspect T -> active:true, cache 30 giây
10:00:08  BFF logout, AS thu hồi T
10:00:15  BFF từ chối session cookie cũ ngay
10:00:20  Một bản sao T bị đánh cắp có thể vẫn được RS nhận qua cache
10:00:30  Cache introspection hết TTL
10:00:31  RS introspect -> active:false
```

**Two different blocking boundaries** can appear:

- The BFF rejects session S immediately after the session store records the revoked state.
- The RS may continue accepting stolen access token T within the remaining cache window.

If the business commits to "logout blocks all APIs within N seconds," both paths must be measured and revocation/invalidation mechanisms added to meet the SLO.

## 17. Introspection Cache and Availability During AS Failures

Putting tokens in cookies does not reduce the need to verify opaque tokens at the RS. If the BFF sends a non-empty token to the RS, the RS can use an unexpired introspection cache or call the AS.

```mermaid
flowchart TD
    A["Browser gửi session cookie đến BFF"] --> B{"BFF xác minh phiên hợp lệ?"}
    B -- Không --> X["401; không gọi API"]
    B -- Có --> C["BFF lấy access token đúng audience"]
    C --> D["Gửi Authorization Bearer đến RS"]
    D --> E{"RS có cache introspection còn hạn?"}
    E -- Có --> F["Dùng metadata đã xác minh"]
    E -- Không --> G["Gọi AS introspection"]
    G --> H{"AS trả trạng thái gì?"}
    H -- "active:true" --> F
    H -- "active:false" --> Y["Từ chối token"]
    H -- "timeout/5xx/schema error" --> Z["Không có kết luận mới; fail closed"]
    F --> I{"aud, scope, exp, tenant và ACL đúng?"}
    I -- Có --> J["Cho phép dữ liệu"]
    I -- Không --> K["Từ chối"]
```

### Distinguishing Verification Results

| Result | Meaning | Appropriate handling |
|---|---|---|
| `active:true` valid, sufficient metadata | Token is active per AS at verification time | RS checks aud/scope/ACL |
| `active:false` | AS does not confirm token active in this context | RS rejects token |
| AS timeout/HTTP 5xx, cache miss | **Token status unknown** | RS fails closed, may return 503 |
| AS returns 401 due to wrong RS introspection credential | RS not authenticated to AS | Do not grant access; fix RS config |
| Unexpired positive cache | Previously verified metadata allowed for use | May use up to allowed TTL, not exceeding `exp` |
| Expired positive cache | No unexpired evidence | Do not extend cache during AS failure |

**An AS timeout is not proof of "cookie expired" or "access token invalid."** Separate verification errors from session errors to avoid forcing users to re-login while the AS is experiencing an outage.

### Cache Principles

- Do not put raw access tokens or cookies into cache keys in readable form in logs/metrics; consider fingerprint/HMAC.
- Separate AS/issuer, tenant, RS/caller, and audience contexts when introspection results depend on them.
- Bound positive TTL and do not use metadata past a trusted `exp`.
- Do not cache 5xx/timeouts as `active:false`.
- Do not cache business record permissions with the same default lifetime as token status.
- Respect HTTP caching directives and the AS–RS contract.
- For sensitive endpoints, consider low TTL/reliable invalidation to satisfy revocation requirements.

## 18. Cookie Implementation Mistakes That Can Cause Bypasses

### Mistake 1 — Allowing Simply Because the Cookie Exists

```text
if request.cookies["access_token"] != null:
    allow()
```

Wrong because a cookie can be empty, modified, expired, revoked, or meant for a different audience. If a cookie holds an OAuth access token, it must still be verified by the RS.

### Mistake 2 — Using the Same Logic for Cookies and Bearer Without Defined Precedence

```text
token = request.headers.Authorization || request.cookies.access_token
```

If both exist and differ, code can suffer **confused deputy** or "credential shadowing": downstream believes it is using the identity from the cookie while the gateway trusts a client-supplied header.

Define a **single policy per route**, or reject requests with multiple credential sources when ambiguity poses a risk. Never overwrite `Authorization` from an untrusted source without verification.

### Mistake 3 — Expecting the App's Host-Only Cookie to Be Sent to an API Subdomain

```text
Browser -> https://api.example.com/orders
Cookie __Host-session được set bởi app.example.com
```

The browser does not send that host-only cookie to `api.example.com`. Fixing it by widening `Domain` can increase the leakage surface. With a BFF, the browser should call the app-origin; the BFF calls the API using a Bearer header.

### Mistake 4 — Using SameSite=Lax as the Sole CSRF Defense

SameSite=Lax reduces some cross-site requests but does not replace CSRF tokens, Origin checks, or safe-method controls. A same-site subdomain or a GET route with side effects can defeat this mechanism.

### Mistake 5 — Using Wildcard CORS with Credentials

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

This configuration is invalid for credentialed CORS responses that scripts are allowed to read. Respond with the **specific** allowed origin, validate Origin properly, and do not use CORS as the sole anti-CSRF defense.

### Mistake 6 — Assuming Cookie Expiration Automatically Revokes Tokens

```text
clear_cookie("__Host-session")
assume_all_access_tokens_revoked()
```

Wrong: the server-side session must be invalidated and, if required, a revocation command sent to the AS. Stolen tokens can still be used while valid.

### Mistake 7 — Placing Long-Lived Refresh Tokens in a Domain-Wide Cookie

A cookie with `Domain=example.com` can be sent to many subdomains; if it contains a refresh token, the impact of a leak is severe. Prefer keeping refresh tokens on the backend and narrowing cookie, host, and session scope.

## 19. A Reference BFF Implementation

The following design emphasizes security boundaries without locking into a framework.

### 19.1. Login and Session Creation

```text
oauth_callback(request):
    transaction = get_authorization_transaction(request)
    require_valid_state_and_expected_issuer(transaction, request)
    require_valid_redirect_context(transaction, request)

    tokens = exchange_code_with_pkce_and_client_auth(
        code=request.query.code,
        code_verifier=transaction.code_verifier
    )

    if tokens not granted or tokens lack_required_resource_scope:
        return login_error

    session_id = cryptographically_secure_random_secret()
    session_store.save(
        hash_or_hmac(session_id),
        tokens_protected_server_side,
        user_and_grant_context,
        session_expiry,
        revoked=false
    )

    set_cookie(
        name="__Host-session",
        value=session_id,
        secure=true,
        http_only=true,
        same_site="Lax",
        path="/",
        no_domain=true,
        max_age=policy_session_max_age
    )

    return redirect_to_app_without_code_in_url
```

When exchanging the authorization code, the BFF must verify PKCE, `state`, redirect URI/issuer, client authentication, and single-use code per protocol. If a cross-site callback needs a transaction cookie, test actual SameSite behavior; do not disable transaction binding for convenience.

### 19.2. Session Cookie and CSRF Middleware

```text
require_bff_session(request):
    cookie_values = parse_exact_cookie_name(request, "__Host-session")

    if number_of_values != 1:
        return HTTP_401

    session = session_store.lookup_hmac(cookie_values[0])

    if session missing or expired or revoked:
        return HTTP_401

    if request.method in ["POST", "PUT", "PATCH", "DELETE"]:
        validate_allowed_origin(request)
        validate_session_bound_csrf_token(request, session)
        validate_fetch_metadata_when_available(request)

    return session
```

This is pseudocode; CSRF controls must be compatible with actual clients, routes, CORS, and request policies. Block side effects **before** calling business handlers.

### 19.3. Forwarding Requests to the API

```text
orders_proxy(request):
    session = require_bff_session(request)

    token = get_or_refresh_server_side_access_token(
        session, expected_resource="https://api.example.com/orders"
    )

    if token unavailable:
        return appropriate_authentication_or_service_error

    api_response = http_client.send(
        destination=CONFIGURED_ORDERS_API,
        method=request.method,
        path=safe_mapped_path(request),
        headers={"Authorization": "Bearer " + token}
    )

    return safe_response_mapping(api_response)
```

Do not forward `Cookie`, CSRF tokens, session IDs, or client secrets into the back-channel if the RS has no need for them. The API URL must be configured from trusted settings, never taking raw `destination` from user input; avoid SSRF and bearer token leakage.

### 19.4. Resource Server

```text
orders_api(request):
    token = require_valid_bearer_header(request)
    result = trusted_introspection_or_valid_cache(token)

    if verification_unavailable:
        return HTTP_503

    if result.active is not boolean true:
        return HTTP_401_INVALID_TOKEN

    require_expected_issuer_and_tenant(result)
    require_audience(result, "https://api.example.com/orders")
    require_scope(result, "orders:read")
    require_token_time_constraints(result)

    if not acl_allows(result.principal, request.order_id):
        return HTTP_403_OR_404_BY_POLICY

    return order_data
```

Thus browser cookies and OAuth opaque tokens are verified at **two layers with separate responsibilities**. A valid BFF session does not replace RS authorization.

## 20. Are Cookies More Secure Than JWT or Opaque Tokens?

**A cookie is a storage/transmission mechanism, not an access token format.** A cookie can hold:

- An opaque OAuth access token.
- A JWT OAuth access token.
- An application's opaque session ID.
- A signed/encrypted value designed by the application itself.

**Opaque** and **JWT** answer how a token is represented/verified; **cookie** answers how the browser holds and sends the credential.

| Criterion | Opaque token in cookie | JWT access token in cookie | Session cookie + BFF |
|---|---|---|---|
| Browser holds raw OAuth token | Yes | Yes | **No**, only session ID |
| Can JS read `HttpOnly` cookie? | Not via `document.cookie` | Not via `document.cookie` | Not via `document.cookie` |
| Browser auto-sends cookie | Yes | Yes | Yes, to BFF |
| CSRF protection | Needed | Needed | Needed |
| Token verification | AS/introspection or suitable mechanism | Signature/claims, optionally with state | BFF protects session; RS verifies access token sent by BFF |
| Early revocation | Depends on AS/cache/introspection | Needs revocation mechanism if required before `exp` | Session revoke can block browser–BFF fast; AS token keeps own lifecycle |
| Can client use token for another API if leaked | Yes if bearer token still valid and audience fits | Yes if bearer token still valid and audience fits | Browser does not hold raw OAuth token, though session hijack remains dangerous |
| Refresh token management | Very sensitive if kept in browser | Similar | Can be kept server-side |

**Signing a JWT does not encrypt its payload.** If a JWT sits in an `HttpOnly` cookie, page JavaScript cannot read the cookie via cookie APIs, yet if the token value is obtained from another channel, a normally signed JWT's payload is readable. An opaque handle reduces information readable directly from the token, yet **does not prevent replay of a stolen token**.

## 21. End-to-End Testing: Cookies and Access Tokens

The system must be tested **on real browsers through the gateway**, because cookies, CORS, SameSite, and redirects can differ from unit tests calling handlers directly.

| # | Scenario | Expected result |
|---:|---|---|
| 1 | No session cookie on protected BFF route | BFF returns 401, does not call RS |
| 2 | Empty/malformed session cookie | BFF rejects |
| 3 | Session ID does not exist in store | BFF rejects; does not create anonymous session for protected route |
| 4 | Revoked session even though browser still keeps cookie | BFF rejects |
| 5 | Session expired before cookie Max-Age | BFF rejects |
| 6 | `__Host-session` with `Domain` | Browsers supporting prefix reject invalid cookie |
| 7 | `Secure` cookie over HTTP in production | Credential not transmitted over HTTP |
| 8 | Browser attempts to read `HttpOnly` cookie via `document.cookie` | Cannot read value |
| 9 | Malicious script running same-origin | Still assess XSS request-forgery; do not assume HttpOnly prevents all risks |
| 10 | State-changing POST without CSRF token | BFF rejects before side effects |
| 11 | POST with CSRF token not bound to session | Reject |
| 12 | Request with `Origin` outside allowlist | Reject per CSRF/origin policy |
| 13 | Untrusted same-site subdomain attempts request | Does not bypass CSRF policy merely via SameSite |
| 14 | State-changing GET requested from another page | Route must be fixed so safe GET has no side effects |
| 15 | Cross-site GET OAuth callback with `SameSite=Lax` | State/PKCE transaction restored properly per architecture |
| 16 | Cross-site POST OAuth callback with Lax cookie | Do not assume cookie is sent; design separately and test |
| 17 | App's host-only cookie sent to API subdomain | Browser does not auto-send app cookie to api host |
| 18 | CORS uses wildcard with credentials | Scripts cannot read credentialed response; fix config |
| 19 | Valid CORS allowlist but no CSRF defense | Test must identify that cross-site action risk remains |
| 20 | Third-party cookies blocked by browser | Application handles login/session failure properly |
| 21 | BFF forwards request to RS | Has Bearer header; does not forward unnecessary session cookie |
| 22 | BFF tries using session ID as OAuth Bearer token | RS rejects |
| 23 | Opaque token `active:false` | RS rejects |
| 24 | Active token with wrong audience | RS rejects |
| 25 | Active token missing scope | RS rejects |
| 26 | Active/right-scope token for user in another tenant | RS rejects per ACL |
| 27 | AS introspection timeout, cache miss | RS fails closed, does not grant access |
| 28 | AS timeout, unexpired cache | Used per policy and still checks aud/scope/ACL |
| 29 | Revoked token, RS still has positive cache | Measure stale-acceptance window |
| 30 | Access token expires before BFF session | BFF only refreshes via valid grant or denies |
| 31 | Refresh token revoked | BFF does not mint new tokens itself |
| 32 | Logout deletes cookie without revoking server session | Test detects session fixation/replay and requires session invalidation |
| 33 | After server-side logout, old cookie replayed | BFF rejects |
| 34 | Bearer token/cookie appears in access logs | Redaction/telemetry system must block |
| 35 | Bearer header and cookie credential coexist on wrong route | Reject ambiguity/apply clear credential source policy |
| 36 | Token sent in query parameter | Blocked or stripped per policy, no log leak |
| 37 | Session renewal/privilege elevation | Rotate session ID per policy; reject old ID after rotation |
| 38 | BFF calls API with bearer token from wrong AS issuer | RS does not trust tokens outside allowed issuance domain |

**Important point in security testing:** When a request is rejected, verify **no side effects occur**: no order modification, no sensitive data returned, no unauthorized new tokens created, and no credentials written to logs.

### Sample Test for CSRF

```text
Given:
  Browser has valid __Host-session cookie for app.example.com
  User owns order 42
  POST /api/orders/42/confirm requires a session-bound CSRF token

When:
  An untrusted origin triggers a POST without a valid CSRF token

Then:
  BFF rejects the request before business processing
  No call to Orders API is made
  Order 42 remains unchanged
  No raw cookie, session ID or OAuth access token is logged
```

## 22. Common Mistakes

| Misconception | Correct understanding |
|---|---|
| "Putting a bearer token in a cookie follows RFC 6750." | RFC 6750 standardizes Bearer headers and limited other methods; cookies require a separate application contract |
| "Cookies automatically become `Authorization` headers." | The browser sends `Cookie`; backend/gateway must intentionally convert if design requires |
| "`HttpOnly` stops both CSRF and XSS." | HttpOnly reduces JS reading cookies, but does not block requests auto-attaching cookies or all XSS consequences |
| "`SameSite=Lax` stops all CSRF." | SameSite has limits, especially same-site subdomains, callbacks, and certain requests |
| "A CORS allowlist replaces CSRF tokens." | CORS controls JS reading responses, insufficient against forged requests |
| "An app's host-only cookie will automatically go to the api subdomain." | Host-only cookies go only to the exact host |
| "Adding `Domain=example.com` is always better." | Expands cookie surface to multiple subdomains, increasing leak risk |
| "Cookie expiry means the access token is revoked." | Cookie expiry, AS token expiry, and revocation are three different states |
| "Logout only needs deleting the cookie client-side." | Server-side session must be invalidated; consider revoking access/refresh tokens per policy |
| "The session ID in the cookie is the OAuth access token." | The BFF's session credential differs from an AS-issued access token |
| "Once the RS sees `active:true`, no further checks are needed." | Still check issuer/tenant, aud, scope, exp, and ACL |
| "Opaque access tokens are unreadable so they cannot be replayed." | Stolen bearer tokens can be replayed while still valid |
| "When the BFF holds tokens, XSS protection is unnecessary." | XSS can still send requests with the session cookie and read data within the origin |
| "AS timeout proves the token is invalid." | Timeout is a verification error; do not grant access without proof, yet do not misclassify status |
| "JWT in an HttpOnly cookie is always safer than opaque." | Cookies and token formats solve different security dimensions |

## 23. Secure Token/Cookie Implementation Checklist

- [ ] Explicitly choose **BFF session cookie** vs. **raw OAuth access token cookie**; do not leave behavior to framework defaults.
- [ ] Prefer a BFF keeping access/refresh tokens server-side when the web application architecture allows.
- [ ] Session cookies use random IDs with high entropy, unpredictable; BFF has a reliable session store.
- [ ] Enable `Secure`, `HttpOnly`, choose suitable `SameSite`; consider `__Host-` and host-only cookies.
- [ ] Do not set a broad `Domain` unnecessarily; do not treat `Path` as a strong security boundary.
- [ ] Test SameSite with OAuth callbacks, especially GET vs. `form_post`.
- [ ] Apply CSRF protection for state-changing actions: session-bound tokens, Origin/Fetch Metadata, and sound policies.
- [ ] Prevent XSS via output encoding, proper CSP, and dynamic content management; do not treat HttpOnly as enough.
- [ ] Credentialed CORS responses allow only permitted origins, no wildcard, and no confusion with anti-CSRF.
- [ ] Test browser third-party cookie blocking if architecture uses cross-site cookies.
- [ ] Backend/Gateway distinguishes cookie credentials, session IDs, and Bearer headers; rejects ambiguous credential sources.
- [ ] BFF does not forward raw cookies, session IDs, CSRF tokens, or client secrets to the RS unnecessarily.
- [ ] BFF sends Bearer tokens only to trusted configured API endpoints with the right audience/resource.
- [ ] RS performs opaque token introspection and checks `active`, issuer, audience, scope, lifetime, and ACL/tenant.
- [ ] Distinguish session expiry, cookie Max-Age, token expiry, and refresh token lifetime.
- [ ] Refresh tokens are held/protected appropriately; do not place long-lived refresh tokens in domain-wide cookies.
- [ ] Logout invalidates the server session and clears the cookie with matching attributes; evaluate AS token revocation.
- [ ] Introspection cache has bounded TTL, never exceeds `exp`, and never caches AS errors as inactive tokens.
- [ ] AS/introspection failures without unexpired cache must fail closed; classify dependency errors properly.
- [ ] Cookies and bearer tokens never appear in logs, URLs, traces, or metric labels.
- [ ] Test side effects, XSS/CSRF, cookie injection, cross-subdomain, 401/403/503, logout/replay, and revocation.
- [ ] Collect metrics on session invalidation, CSRF rejections, token refreshes, introspection cache, and revocation lag.

## 24. Self-Check Questions

**Question 1.** A browser sends cookie `__Host-access_token=opq_...` to an application. Does a Resource Server following RFC 6750 automatically recognize this as a Bearer header?

**Answer:** No. Cookies are sent in the `Cookie` header, whereas Bearer normally travels in `Authorization`. Supporting tokens from cookies requires designing the backend/gateway to extract and verify them properly.

**Question 2.** Why is a BFF session cookie different from putting a raw OAuth access token into a cookie?

**Answer:** In a BFF, the browser only has a session ID. Access/refresh tokens stay server-side; the BFF attaches the Bearer header to the RS. With a cookie holding a raw token, the browser itself holds the OAuth credential and sends it automatically to matching requests, changing token leakage and CSRF risks.

**Question 3.** A cookie already has `Secure; HttpOnly; SameSite=Lax`. Can CSRF checks be skipped for all POSTs?

**Answer:** No. SameSite and HttpOnly have limits; same-site subdomains, XSS, and special flows remain dangerous. Use a session-bound CSRF token and Origin/Fetch Metadata checks per contract.

**Question 4.** Will a `__Host-session` cookie set by `app.example.com` automatically be sent to `api.example.com`?

**Answer:** No. `__Host-` cookies are host-only. With a BFF, the browser calls the app-origin, and the BFF sends the access token to the API over the back-channel.

**Question 5.** A user logs out, and the BFF invalidates the session immediately, but the AS has not yet revoked access token T. If T was stolen, can it still be used?

**Answer:** Potentially yes if T is still valid and not blocked by sender constraints/other measures. Session logout does not guarantee all issued tokens are revoked; AS policy and RS cache measurement are needed.

**Question 6.** A BFF session lives 30 minutes, while the access token lives 10 minutes. At minute 11, should the RS accept the old token because the cookie is still valid?

**Answer:** No. The RS must reject expired tokens. The BFF can only use a new access token obtained via valid refresh/grant or handle the error.

**Question 7.** An HTTP response has `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`. Can a credentialed frontend fetch read the response?

**Answer:** No, per credentialed CORS response rules. A specific allowed origin must be specified and properly configured.

**Question 8.** AS introspection times out, the token is in a cookie, and the RS has no unexpired cache. Can the RS allow access because the cookie belongs to the right host?

**Answer:** No. Cookie host/path do not prove OAuth access token status. The RS must fail closed when lacking unexpired verification evidence.

**Question 9.** Does placing an opaque token in an HttpOnly cookie automatically prevent replay if an attacker copies the value from a compromised device?

**Answer:** No. Bearer tokens can still be replayed while valid. Scope/audience/lifetime limits, client protection, revocation, and potentially sender-constrained tokens are needed if required.

**Question 10.** When the BFF receives a valid session cookie, can order ownership checks at Orders API be skipped?

**Answer:** No. A valid session only proves the caller has a session at the BFF. The RS still verifies the access token, scope, audience, and permissions on the specific record/tenant.

## Summary

**Tokens in cookies are a browser credential storage and transport choice, not a separate OAuth grant or access token format.** With bearer tokens, the browser may send cookies automatically, requiring management of **CSRF, XSS, SameSite, Secure, HttpOnly, host/domain, CORS, and session lifecycle**. Cookies do not automatically become `Authorization: Bearer` per RFC 6750.

**For web applications with a backend, a session cookie + BFF generally helps keep raw opaque access tokens and refresh tokens out of the browser.** The BFF verifies the session and sends the access token via a Bearer header to the right RS. The **Resource Server** must still introspect opaque tokens as needed and verify `active`, issuer, audience, scope, lifetime, and resource permissions. **Cookie expiry is not token revocation**; logout, caching, and AS failures require clear, measurable policies that fail closed when valid evidence is absent.

**References:** [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 7636 — PKCE](https://www.rfc-editor.org/rfc/rfc7636); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700); [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies); [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie); [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
