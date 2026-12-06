# HTTP Statelessness and the Need to Remember Users or Business Workflows

HTTP is a **request–response** protocol: the client sends a request containing a method, target URI, headers, and optionally content; the server processes it and returns a status, headers, and optionally response content. Under the fundamental model, **each HTTP request is semantically independent**: HTTP does not inherently provide a "user memory" for the server to implicitly know that the current request belongs to the same person or the same workflow as the previous request. This is commonly referred to as **HTTP stateless**.

However, real-world applications must remember many things: whether a user is logged in, what items are in a shopping cart, which steps an application record has passed through, which tokens have been revoked, or whether an order has been paid. The statelessness of HTTP **does not forbid storing state on the server** and does not prevent linking requests together. Applications can use **cookies, session IDs, tokens, databases, caches/session stores, and business resource IDs** to carry context across exchanges.

For example, after login, the server might return `Set-Cookie: __Host-sid=...; Path=/; Secure; HttpOnly; SameSite=Lax`. The browser stores the cookie and sends `Cookie: __Host-sid=...` in eligible requests. The server validates the SID, looks up the session, and checks permissions. **HTTP remains stateless at the protocol layer**: the subsequent request itself carries the data needed for the application to know which session applies, rather than relying on the old TCP connection.

This lesson belongs to the **Cookies and State** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. It focuses on the HTTP request-response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; while explaining caching, redirects, content negotiation, and transport errors in scenarios that maintain user/workflow state.

After this lesson, you will be able to:

- Accurately explain **HTTP statelessness**, distinguishing it from a server that stores no data, connections not being reused, or an application having no sessions.
- Distinguish between **cookies**, **session identifiers**, **server-side sessions**, **signed tokens**, **business state**, and **connection state**.
- Read the `Set-Cookie`/`Cookie` flow, and understand Domain, Path, Secure, HttpOnly, SameSite, Max-Age, Expires, and cookie prefixes.
- Design journeys for login → authenticated API calls → logout; shopping carts; and versioned multi-step workflows.
- Analyze risks such as CSRF, XSS, session fixation, duplicate POSTs, caches containing personal data, multiple server instances, and third-party cookie policies.
- Practice with cURL cookie jars, Java HttpClient CookieManager, `401`/`403`/`412` errors, and transport failure scenarios that have no HTTP status.

## 1. "Stateless" describes request semantics, not that the server cannot store anything

Suppose the server receives two requests:

```http
GET /products/42 HTTP/1.1
Host: shop.example.com
Accept: application/json

```

```http
GET /cart HTTP/1.1
Host: shop.example.com
Accept: application/json

```

From these two requests alone, HTTP gives the server no default proof that **the same user** sent both. The same IP address could represent multiple people behind NAT; different IP addresses could still be the same person switching networks; two requests might pass through different proxies or load balancers.

| Statement | Assessment | Reason |
|---|---|---|
| "HTTP does not automatically create a mandatory user session across requests." | **True** | The application must build its own session mechanism |
| "Because HTTP is stateless, the server cannot use a database." | **False** | The server can store users, orders, carts, audits, and sessions |
| "Because HTTP is stateless, login is impossible." | **False** | Cookies/tokens/sessions enable cross-request authentication |
| "HTTP stateless means each request opens a new TCP connection." | **False** | HTTP/1.1 persistent connections and HTTP/2–3 multiplexing exist |
| "Cookies turn HTTP into a mandatory stateful protocol." | **False** | Cookies are a state management mechanism layered on request/response |
| "A GET after login is automatically authorized because it uses the same socket." | **False** | That request's credentials and authorization must be verified |
| "When a user session expires, the order in the database is also deleted." | **False** | Login state is separate from business resource state |

### 1.1. HTTP state differs from TCP/TLS/QUIC connection state

HTTP/1.1 has keep-alive; HTTP/2 has multiple streams over one TCP connection; HTTP/3 uses QUIC. These connections retain transport-layer information, **which is not equivalent to application user identity**.

```text
HTTP request 1 → App instance A → HTTP response 1
HTTP request 2 → App instance B → HTTP response 2
                         |
       Same user? Only known when request 2 has a credential
       and server B verifies that credential is valid.
```

A user might switch from Wi-Fi to cellular, open a new TCP connection, and remain logged in thanks to a valid cookie. Conversely, an HTTP proxy may reuse a connection, yet must never treat two users' requests as the same identity.

### 1.2. Stateless does not mean "no history"

`GET /orders/42` can read an order created yesterday. That is **resource state** in the database. HTTP does not automatically remember **who** created the order, **who** is reading it, or which step of a workflow the current operation belongs to, unless the application designs appropriate identity and state mechanisms.

## 2. Five types of state to distinguish from the start

| Type | Example | Common Storage Location | Lifecycle |
|---|---|---|---|
| **Resource state** | Order is `PAID`, inventory count `8` | Database/event store | Driven by business logic |
| **Authentication/session state** | User `u42` logged in, SID active | Session store/token | Driven by login, timeout, logout |
| **UI preference state** | Dark theme, locale `vi` | Cookie, browser, profile DB | Per device or account |
| **Workflow state** | Draft → Reviewed → Submitted | Database/workflow engine | Driven by business process |
| **Connection state** | TLS keys, TCP socket, HTTP/2 stream | Client/proxy/transport | Per connection/stream |

For example, a single user might have:

```text
User u42
  ├── Session S-A on laptop
  ├── Session S-B on phone
  ├── Cart C-17 not yet checked out
  ├── Workflow W-101 currently in REVIEWED state
  └── Order O-99 already paid
```

**A session ID is not a cart ID, a cart ID is not an order ID, and a workflow ID does not itself prove access permission.** These identifiers relate to each other through application logic, but should not be conflated.

## 3. Why IP, User-Agent, or userId in the URL are not enough to remember a user?

Unreliable identification methods:

- **IP address:** multiple people share NAT, mobile IPs can change, reverse proxies hide the real IP.
- **User-Agent:** easily duplicated and spoofed; describes the software, does not authenticate an individual.
- **Query `?userId=u42`:** the client can freely edit it to `u43`; it is input data, not authority.
- **URI `/users/u42`:** selects the resource, does not prove the caller is u42.
- **Same TCP connection:** there is no guarantee that one connection = one user.
- **Unverified session cookie:** seeing a cookie does not prove the session still exists or has permission.

Counterexample:

```http
GET /account?userId=u42 HTTP/1.1
Host: app.example.com

```

If the server returns personal data based solely on a query parameter, a caller could attempt to read another account. A proper contract requires **authenticating identity from a valid credential** and **authorizing against the target resource**.

## 4. Cookies: a way to pass a piece of information between two requests

Cookies are an HTTP state management mechanism described in RFC 6265 and modern browser practices. The server returns `Set-Cookie`; the user agent may store it and send `Cookie` back in subsequent requests when scope and policy match.

Example response:

```http
HTTP/1.1 200 OK
Content-Type: text/html
Set-Cookie: theme=dark; Path=/; Max-Age=2592000; SameSite=Lax
Cache-Control: private

<html><body>Preferences</body></html>
```

A subsequent request:

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: theme=dark

```

The `theme` cookie is only a preference. **A cookie is not a session by default, is not automatically encrypted or signed, and does not automatically grant access.**

### 4.1. Set-Cookie differs from Cookie

| Header | Direction | Function |
|---|---|---|
| **`Set-Cookie`** | Response from server | Instructs client to store/update/delete a cookie |
| **`Cookie`** | Request from client | Sends eligible `name=value` pairs |
| **`Authorization`** | Request from client | Credential per HTTP auth/token; not Cookie |
| **`Cache-Control`** | Request/response | Caching directives; does not decide session |
| **`Location`** | Response | Redirect URI or new resource depending on status |

Example:

```http
Set-Cookie: __Host-sid=opaque-session-token; Path=/; Secure; HttpOnly; SameSite=Lax
```

Later:

```http
Cookie: __Host-sid=opaque-session-token
```

The browser **does not send back** `Secure`, `HttpOnly`, or `SameSite` in the `Cookie` request header; they are **storage attributes / sending conditions**.

### 4.2. Multiple cookies require separate Set-Cookie headers

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax
```

**Do not combine multiple Set-Cookie headers into a single comma-separated header** like an ordinary list, because cookie syntax has special rules, especially for the `Expires` timestamp. A request may carry the corresponding pairs:

```http
Cookie: __Host-sid=opaque-id; locale=vi
```

Never copy cookies from JavaScript into query strings; session IDs must be protected like credentials.

## 5. Core cookie attributes

```http
Set-Cookie: name=value; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

| Attribute | Role | Common Misconception |
|---|---|---|
| `Path=/` | Restricts request paths for which the cookie is eligible | **Not an authorization boundary** |
| `Domain=example.com` | Scopes to the domain and matching subdomains | Overly broad sharing increases attack surface |
| No Domain | Creates a **host-only** cookie for the issuing host | Not automatically sent to other subdomains |
| `Secure` | Sends cookie only over secure channels per user agent | Does not encrypt the cookie at rest on disk |
| `HttpOnly` | Prevents JS from reading/modifying cookie via `document.cookie` | Cookie is still sent on eligible requests |
| `SameSite=Strict` | Restricts cookie in cross-site contexts | Can affect navigation from external links |
| `SameSite=Lax` | Allows some safe cross-site top-level navigations | Does not replace full CSRF protection |
| `SameSite=None; Secure` | Allows considering cookie in cross-site contexts | Browser privacy policies may still block it |
| `Max-Age=1800` | Lifetime in seconds | Different from session store TTL |
| `Expires=<date>` | Absolute expiration timestamp | Subject to browser rules / clock skew |
| No Max-Age/Expires | Session cookie per user agent policy | Does not guarantee closing a tab deletes it immediately |

### 5.1. Host-only and Domain

If `app.example.com` returns:

```http
Set-Cookie: sid=opaque-a; Path=/; Secure; HttpOnly
```

a cookie without `Domain` is bound to the response's host. It is **not automatically scoped to `api.example.com`**. If the server intentionally shares:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Lax
```

the cookie can be sent to matching subdomains. A server cannot use an arbitrary `Domain` to set cookies for an unrelated domain or public suffix; browsers enforce domain matching rules.

**Do not broaden Domain for an SID merely "for convenience"** if subdomains have different trust levels. Host-only cookies combined with appropriate prefixes generally help reduce the risk of interference from subdomains.

### 5.2. Path is not a security wall

`Path=/admin` only limits which request paths receive the cookie; it does **not** guarantee that an application at `/public` can never affect `/admin` data. Authentication, authorization, and clear trust boundaries are required.

### 5.3. Secure and HttpOnly are different

- **Secure** restricts sending the cookie over insecure connections, typically requiring HTTPS.
- **HttpOnly** prevents normal scripts from reading the cookie via `document.cookie`, reducing one vector of SID exposure under XSS.

Neither **prevents all XSS**: malicious scripts running within the origin can still issue requests carrying eligible cookies. Neither **replaces CSRF protection or server-side authorization**.

### 5.4. SameSite and its limitations

- **Strict:** restricts sending cookies in cross-site contexts.
- **Lax:** still allows some cross-site top-level navigations using safe methods; **GET with side effects remains dangerous even with Lax**.
- **None:** modern browsers require `Secure` when setting it; third-party cookie controls may still block it.

SameSite is based on **site context**, which is not identical to origin. `https://app.example.com` and `https://api.example.com` have different origins but can be same-site if their scheme/registrable domain match. CORS uses origin and does not replace SameSite.

### 5.5. Prefixes __Host- and __Secure-

```http
Set-Cookie: __Secure-auth=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
```

Browsers supporting prefixes require `__Secure-` to have `Secure` from a secure origin; `__Host-` additionally requires `Path=/` and **no `Domain`**. This strengthens scope/integrity, **and does not replace an unpredictable SID, rotation, or permission checks**. Non-browser clients may apply different rules.

## 6. Session ID, server-side session, and cookie are three different concepts

In the server-side session model, the cookie typically holds only **an unpredictable random identifier**:

```text
Request:
  Cookie: __Host-sid=opaque-random-token

Server-side store:
  opaque-random-token →
      userId: "u42"
      authenticatedAt: timestamp
      expiresAt: timestamp
      permissionsVersion: ...
```

- **Cookie**: the data container stored and sent by the client.
- **SID**: the session identifier (usually a bearer credential).
- **Session state**: trusted server-managed information associated with the SID.
- **User account**: long-lived resource/identity, with a different lifecycle from a session.

A cookie can also store `locale=vi` **without any server session at all**.

### 6.1. Where sessions are stored

| Location | Pros | Trade-offs |
|---|---|---|
| Single instance memory | Simple, fast | Lost on restart, not shared across instances |
| Shared Redis/session cache | Lookup across multiple instances, TTL | Depends on HA, consistency/eviction, security |
| Database | Durable storage, audit/revocation by design | Read/write load, cleanup, and latency |
| Self-verifying token | Can reduce per-request session lookup | Revocation, key rotation, stale claims, token size |

**A session store does not have to be a relational database.** What matters is lifecycle correctness, trust level, and availability suited to the application's needs.

### 6.2. An SID is a credential, not just a convenience field

Anyone who obtains an active SID can attempt to use it as the user's session. Therefore, an SID must:

1. Be generated using a cryptographic random source, so it cannot be guessed.
2. Never appear in URLs/queries, logs, analytics, or source code.
3. Be transmitted over HTTPS with appropriate cookie attributes.
4. Be rotated on login/privilege escalation, and revoked on logout/security events.
5. Have server-side timeouts; do not rely solely on cookie TTL.
6. Be verified with authentication/authorization on every protected request.

Never trust `Cookie: sid=admin` self-asserted by a client as admin privilege; the server must look up and verify the real credential.

## 7. The login journey: each HTTP request is independent yet linked by session

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Session Store
    B->>A: GET /account (no sid yet)
    A-->>B: 401 or redirect /login
    B->>A: POST /login + credentials
    A->>A: Verify credentials and policy
    A->>S: Create new SID linked to user u42
    S-->>A: Session with expiry
    A-->>B: 303 + Location /account + Set-Cookie sid
    Note over B: Store cookie if policy allows
    B->>A: GET /account + Cookie sid
    A->>S: Look up SID and check expiry/revocation
    S-->>A: Valid session, user u42
    A->>A: Resource authorization
    A-->>B: 200 OK + account representation
```

### 7.1. POST login with request content

```http
POST /login HTTP/1.1
Host: app.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 54

{"email":"learner@example.com","password":"demo-only"}
```

`POST` submits data for `/login` to process; the body uses JSON in this example, whereas HTML forms commonly use `application/x-www-form-urlencoded`. `Content-Length` illustrates the ASCII byte count; real client libraries should compute framing automatically.

**Never log real passwords, never put credentials in the URI**, and never use demo examples as production secrets.

### 7.2. Response creating a session, redirecting to GET to read the page

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-session-token; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

`303` directs the client to use GET to view the result, while `Set-Cookie` can be stored by the browser according to rules right on the redirect response. This is **not the only option**: a login API may return `200` per its contract. `Cache-Control: no-store` is appropriate for sensitive authentication responses.

### 7.3. Subsequent request carrying the cookie

```http
GET /account HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=opaque-session-token

```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Linh"}
```

The server must not merely check "is there a Cookie header" and grant access. It must **verify that the session exists, has not expired, has not been revoked, and belongs to the right user/tenant**, then check permission to read the resource.

### 7.4. HTTP is still stateless here

The server knows the user on the subsequent GET request because the request **carries the SID** and the session store **has the record**, not because HTTP remembers who sent the earlier POST. The same flow can work across a different connection or a different app instance, provided the session store is properly shared.

## 8. Session fixation, rotation, and logout: lifecycle is not automatic

### 8.1. Session fixation

If a user is assigned an anonymous SID before login and the application **keeps that same SID when upgrading to authenticated**, someone who knew or controlled the prior SID can attempt to reuse it after login. A common mitigation is to **rotate/change the session ID upon authentication or privilege elevation**, restrict subdomain cookie scope, and revoke unsafe sessions.

### 8.2. Logout must clear the browser cookie and revoke server-side

Example response after `POST /logout`:

```http
HTTP/1.1 303 See Other
Location: /login
Set-Cookie: __Host-sid=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

`Max-Age=0` instructs the user agent to delete the matching cookie, with the **corresponding name and Path/Domain scope**. However, if the server only asks to delete the cookie without invalidating the session/token, an exposed SID can still be used. **Logout must handle the session credential on the server side or apply a corresponding revocation mechanism.**

### 8.3. Cookie lifetime differs from server session lifetime

A cookie may still exist when the session has already expired or been revoked. The browser may also delete the cookie while the session record remains temporarily. A cookie without `Max-Age`/`Expires` is a session cookie per user agent policy, and **does not promise that closing a tab deletes it immediately** because browsers may restore sessions.

For sensitive systems, idle timeouts, absolute timeouts, rotation/revocation, and multi-device login policies are needed according to requirements, rather than relying solely on the cookie's `Expires`.

## 9. Shopping cart: multiple requests sharing user/session state

A shopping cart illustrates the need for state across requests:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Shop API
    participant D as Cart Store
    B->>A: GET /cart + Cookie sid
    A->>D: Find user/session cart
    D-->>A: Cart C-17 is empty
    A-->>B: 200 + cart representation
    B->>A: POST /cart/items + Cookie sid + body
    A->>A: Auth/CSRF/validation
    A->>D: Add item to Cart C-17
    D-->>A: Updated cart
    A-->>B: 200/201 per contract
    B->>A: GET /cart + Cookie sid
    A->>D: Read Cart C-17
    A-->>B: 200 + updated cart
```

Example request to add an item:

```http
POST /cart/items HTTP/1.1
Host: shop.example.com
Cookie: __Host-sid=opaque-session-token
Content-Type: application/json
Content-Length: 28

{"sku":"KB-01","quantity":1}
```

**GET /cart** must only read, never add items. **POST /cart/items** is a state-changing business request and should not be triggered by browser prefetching. If the POST response is lost, resending may add the item a second time; a session cookie **does not automatically prevent duplicates**.

### 9.1. Guest cart vs cart tied to a user account

A guest cart may be tied only to an anonymous cookie/session in one browser. After login, the application can merge the cart into the user account according to its own rules. If the cart is stored by user ID, the user can see it across devices; if stored only in session memory, the cart is easily lost on expiration or instance change.

**Do not equate cart ID with session ID**: the same user may have an older cart and multiple sessions, while a business cart may need to outlive a login session.

## 10. Multi-step workflows: process identifiers are needed alongside cookies

A user may open two tabs simultaneously to work on two records. The cookie only tells the server **who the caller is**, not automatically which record a request belongs to. A resource ID and state machine are needed:

```text
Workflow W-101:
  ownerUserId = u42
  status = DRAFT
  version = 3
  draftData = ...

DRAFT → REVIEWED → SUBMITTED → APPROVED/REJECTED
```

The requests might be:

```text
GET   /workflows/W-101             → read draft
PATCH /workflows/W-101             → update info
GET   /workflows/W-101             → view new version
POST  /workflows/W-101/submissions → submit record
GET   /workflows/W-101             → track status
```

The server must check **identity from cookie/session**, **access permission for W-101**, **valid state transitions**, and **transactions**. Never trust a `step=4` field in a cookie or query to skip the review step.

### 10.1. If-Match protects resource version, not replacing session

```http
PATCH /workflows/W-101 HTTP/1.1
Host: api.example.com
Cookie: __Host-sid=opaque-session-token
If-Match: "workflow-v3"
Content-Type: application/merge-patch+json
Content-Length: 30

{"shippingAddress":"HCM City"}
```

If W-101 has already been edited by another tab to v4, `If-Match: "workflow-v3"` can return `412 Precondition Failed`. The cookie answers **who is editing**, the URI selects **which record**, ETag/If-Match protects **which version**, and the PATCH/body describes **what to change**.

### 10.2. Two tabs with the same session still contend

```mermaid
sequenceDiagram
    participant A as Tab A
    participant B as Tab B
    participant S as Server
    A->>S: GET W-101 + cookie sid
    S-->>A: ETag "v3"
    B->>S: GET W-101 + same cookie sid
    S-->>B: ETag "v3"
    A->>S: PATCH + If-Match "v3"
    S-->>A: 204, version becomes v4
    B->>S: PATCH + If-Match "v3"
    S-->>B: 412 Precondition Failed
```

**Sharing the same session does not guarantee execution order** across multiple requests. For critical workflows, versioning, concurrency control, and proper transition logic are needed in the database/service.

## 11. Session cookies differ from access tokens and preference cookies

A cookie is **a way to transport data over HTTP**, not necessarily an SID. A system may use:

| Model | Request Sent by Client | Server Verification |
|---|---|---|
| Opaque session in cookie | `Cookie: sid=opaque` | Look up session store and expiry |
| Signed token in cookie | `Cookie: auth=signed-token` | Verify signature/claims/revocation policy |
| Bearer token in Authorization | `Authorization: Bearer ...` | Verify token and permissions |
| Preference cookie | `Cookie: locale=vi` | Validate value against allowlist, do not use for permissions |

**JWT is a token format**, not synonymous with cookie or session. A JWT can be placed inside a cookie; an opaque SID can be sent via another authentication mechanism per contract.

**Signed does not mean encrypted**: a signed token's payload can be read unless separately encrypted. Do not put passwords, secrets, balances, or unnecessary personal data into a cookie/token merely because it is "signed". For any token, the server must verify issuer/audience/expiry/signature and applicable policies.

### 11.1. Avoid storing an entire workflow in a cookie

Cookies have size limits and are sent with every eligible request, making them unsuitable for large objects. More importantly, clients can modify unprotected cookie values. Transaction state requiring integrity, auditing, and concurrency should generally live on the server/database, while the cookie carries minimal identifier/context.

## 12. Stateless server instances can still use state in shared systems

A multi-instance deployment:

```mermaid
flowchart LR
    B[Browser with cookie sid] --> L[Load Balancer]
    L --> A[App instance A]
    L --> C[App instance B]
    A --> S[(Shared Session Store)]
    C --> S
    A --> D[(Business Database)]
    C --> D
```

If sessions exist only in instance A's memory, a subsequent request balanced to B may be treated as unauthenticated. Options include:

- **Sticky sessions**: the load balancer tries to route the same user to one instance, but failover is harder and instance restarts lose state.
- **Shared session store**: Redis/database shares sessions by SID, requiring TTL, HA, security, and consistency.
- **Self-contained token**: each instance verifies tokens independently, though revocation/stale claims/key rotation require design.
- **Gateway-provided identity**: only trust identity headers within a secure trust boundary; the gateway must strip forged headers from clients.

A service called a "stateless instance" usually does not store user sessions in **local memory between requests**, rather than meaning the entire system stores no state.

### 12.1. Never trust X-User-Id from the internet

```http
GET /account HTTP/1.1
Host: app.example.com
X-User-Id: admin
```

If a server accepts a self-asserted header from a client and treats it as authenticated by the gateway, that is a security flaw. Only use identity headers issued by a trusted gateway when **client-supplied headers have been stripped**, the channel is protected, and the app still enforces appropriate authorization.

## 13. Cookies can cross redirects, but not every redirect should be followed

After POST login:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-session-token; Path=/; Secure; HttpOnly; SameSite=Lax

```

The browser can store the cookie and then GET `/account`. This is the POST/Redirect/GET (PRG) pattern, not a requirement for every login API.

| Redirect Status | Meaning for Method |
|---|---|
| `301 Moved Permanently` | Permanent new URI; legacy compatibility rules with POST in some clients |
| `302 Found` | Temporary redirect; historical client behavior converting POST to GET |
| **`303 See Other`** | Directs client to retrieve result via GET |
| **`307 Temporary Redirect`** | **Preserves method** when following |
| **`308 Permanent Redirect`** | **Preserves method** when following |

Cookies are only sent when host/path/scheme/SameSite/policy match. Redirecting to a different host **does not carry the old host's host-only cookies along by default**.

**Never put a session ID in `Location: /account?sid=...`**: URLs can appear in logs, history, analytics, and shared links. Keep credentials in an appropriate authentication mechanism.

## 14. Same-site differs from same-origin; CORS is a separate mechanism

- **Origin** is based on scheme + host + port.
- **Site** in modern rules is typically based on scheme + registrable domain, with special cases.
- `https://app.example.com` and `https://api.example.com` have different origins but can be same-site.
- `https://app.example.com` and `http://app.example.com` are not same-site by default under schemeful site rules.

### 14.1. Fetch with credentials

```javascript
const response = await fetch("https://api.example.com/account", {
  credentials: "include",
  headers: { Accept: "application/json" }
});
```

For cross-origin credentialed fetch, the server must provide an eligible CORS response, typically:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Do not use `Access-Control-Allow-Origin: *` to allow browser scripts to read credentialed responses under standard CORS. However, **`credentials: "include"` does not bypass SameSite, Domain, Path, Secure, browser privacy policies, or server authorization**.

### 14.2. A CORS error does not mean the POST was not executed

If the browser sent the POST but the CORS response is misconfigured, JavaScript may be blocked from reading the response **even though the server already committed**. For transactions, check operation status before retrying. CORS controls browser behavior; it **does not replace CSRF protection or authentication**.


## 15. CSRF, XSS, and session hijacking: cookies do not guarantee safety on their own

Cookies are typically **ambient credentials**: the user agent automatically chooses to send them in eligible requests. This is convenient, but if the server merely sees a cookie and allows state-changing operations without verifying validity, intent, and permission, security risks are high.

### 15.1. CSRF when using cookie-based auth

Another website can try to make a logged-in browser send a request to the API, even though that website **cannot read the response**. This is why unsafe operations need corresponding CSRF controls.

Combined mitigations:

1. **Keep GET, HEAD, OPTIONS, and TRACE semantically safe**; never let GET cancel orders, delete accounts, or make payments.
2. For cookie-based unsafe operations, use a **CSRF token** or an anti-CSRF mechanism matching the threat model.
3. Check `Origin`/`Referer` in appropriate situations and configure `SameSite` sensibly.
4. Check authentication and authorization for each resource/action; a CSRF token does not grant permissions.
5. Do not rely solely on CORS: HTML forms or top-level navigations behave differently from JavaScript fetch.
6. For sensitive transactions, require reauthentication or additional confirmation as needed.

**SameSite=Lax can still send cookies on top-level cross-site GETs** under certain conditions. Therefore **never use GET as a write command even when SameSite is configured**.

### 15.2. XSS and HttpOnly

`HttpOnly` keeps cookies out of normal `document.cookie` access. However, if an attacker injects script into a legitimate origin, that script can still make the browser send authenticated requests, read content the script is allowed to access, or alter the UI.

Therefore, you need:

- Context-aware output encoding and avoiding inserting untrusted input into HTML/JS.
- Template/rendering controls, and sanitization when HTML processing is truly necessary.
- An appropriate Content Security Policy (CSP), dependency protection, and XSS testing.
- Server-side authorization; never trust client-side script content to decide permissions.
- `HttpOnly`/`Secure` for session cookies, along with session rotation/revocation.

**HttpOnly reduces the risk of stealing an SID via JavaScript; it does not mean immunity to XSS.**

### 15.3. Session hijacking and fixation

SIDs must be unpredictable, generated by a cryptographic RNG, and never placed in URLs. If a pre-login session keeps the same ID after login, someone who knew that prior session ID can attempt to hijack the session (**session fixation**). Safe practice is to regenerate/rotate the session ID on login or privilege escalation, enforce timeouts, revoke on logout, and validate the session on every protected request.

Never log session Cookie/Set-Cookie values, never paste SIDs into chat/tickets, and never use real cookies as test data.

## 16. HTTP caching and personal session data

A GET response can be cacheable under HTTP Semantics, yet the representation of `GET /account` depends on the caller. If a shared CDN mistakenly caches user A's data and serves it to user B, that is a security flaw even though GET remains safe.

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-session-token

```

Personal responses should generally carry an appropriate policy, such as:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","plan":"standard"}
```

- `private` restricts storage in shared caches; private caches follow their own rules.
- `no-store` instructs caches not to store the response/request under HTTP rules.
- `Vary` describes request headers affecting representation, yet **`Vary: Cookie` is not a standalone solution for authorization/caching of sensitive data**.
- `ETag` and `304 Not Modified` are for revalidating representations, not replacing authentication.
- `Set-Cookie` in a response **does not automatically make a response completely uncacheable** under all conditions; the server still needs an explicit cache policy.

### 16.1. A Cookie in the request does not automatically block all HTTP caches

Do not assume "having `Cookie` means every standard cache definitely will not store it." You must examine method, status, `Cache-Control`, `Vary`, cache keys, the `Authorization` header, and applicable rules.

For user-specific data, prefer designing it **not to be stored in shared caches** or with strictly controlled policies. A misconfigured CDN can leak responses when the same target URI is used by multiple different users.

### 16.2. CORS preflight cache is a separate matter

Browsers have a separate mechanism to cache CORS `OPTIONS` preflight results via `Access-Control-Max-Age`. It **does not turn ordinary OPTIONS responses into cacheable HTTP responses**, nor does it allow bypassing authorization on the actual request.

### 16.3. New state but stale response

After `POST /cart/items`, the client reads `GET /cart` and still sees stale content from a CDN or browser cache. This may be due to TTL, cache keys, invalidation, or replica consistency; **a still-valid cookie does not prove the fetched representation is the latest**. The server needs proper cache policies/invalidation for dependent URIs.

## 17. Preference cookies, Accept-Language, and content negotiation

An application can store language preferences:

```http
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax
```

A subsequent request may carry both the cookie and standard HTTP preferences:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept-Language: vi, en;q=0.8
Cookie: locale=vi

```

The server can decide whether to prioritize the cookie, saved profile, or `Accept-Language` per its **API contract**. HTTP does not require cookies to always take precedence over headers.

Response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Cache-Control: private, max-age=60
Vary: Accept-Language, Cookie

<html><body>Help</body></html>
```

**`Vary`** guides caches in matching variants. For example, using `private` avoids shared caches mixing personal content; for public documentation, language-specific URIs like `/vi/help` can be cached more effectively.

Additional distinctions:

| Field | Meaning |
|---|---|
| Request `Accept` | Client preferred response media type, such as JSON |
| Request `Accept-Language` | Language preference |
| Request `Accept-Encoding` | Acceptable content codings |
| Request `Cookie: locale=vi` | Client-carried preference, modifiable by client |
| Response `Content-Type` | Actual media type |
| Response `Content-Language` | Representation language |
| Response `Vary` | Headers affecting representation selection |

**Do not use a locale cookie to decide permissions, pricing tiers, or user roles.** Client-sent preferences require validation and are not inherently trustworthy.

## 18. POST with a cookie can still create duplicates on network failure

An SID identifying a user **is not the ID of a transaction**. Suppose a client sends:

```http
POST /orders HTTP/1.1
Host: shop.example.com
Cookie: __Host-sid=opaque-session-token
Content-Type: application/json
Content-Length: 28

{"sku":"KB-01","quantity":1}
```

The server commits the order, but the response is lost:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Database
    C->>S: POST /orders + Cookie sid
    S->>D: Commit Order O-101
    D-->>S: Success
    S--xC: Response lost
    Note over C: No HTTP status to assume failure
    C->>S: Retry POST /orders + same Cookie sid
    S->>D: May commit Order O-102
```

Cookies link **the user**, not guaranteeing that two POSTs with the same payload share **the same intent**. A user might genuinely want to buy the same product twice.

### 18.1. Idempotency key per API contract

An API can support:

```http
POST /orders HTTP/1.1
Host: shop.example.com
Cookie: __Host-sid=opaque-session-token
Idempotency-Key: checkout-opaque-operation-id
Content-Type: application/json
Content-Length: 28

{"sku":"KB-01","quantity":1}
```

When implementing this, the server must:

1. Scope the key by user/tenant/operation.
2. Match payload or fingerprint to avoid reusing one key for two different commands.
3. Record state/results using a consistent race-safe mechanism.
4. Return the prior result or operation status per contract when retrying the same intent.
5. Define TTL, conflict handling, and concurrent duplicate request behavior.
6. Provide a way to reconcile transactions if the response was lost.

**The Idempotency-Key header does not work automatically if the server does not support it.** It does not replace authentication, transactions, or permissions.

### 18.2. Conditional requests are not cookies

`If-Match`/`ETag` protect the **resource version** during PUT/PATCH/DELETE; cookies identify the user; idempotency keys help **distinguish retries of an operation**. The three mechanisms serve different purposes.

### 18.3. Retrying after transport errors

| Situation | Interpretation | Handling Approach |
|---|---|---|
| Timeout before receiving POST response | Server may have committed | Query operation before retrying |
| `504 Gateway Timeout` | HTTP response from gateway | Origin may still have processed it |
| `401 Unauthorized` | Missing/expired/invalid session | Check cookie and authentication |
| `403 Forbidden` | Caller lacks permission or denied by policy | Do not loop indefinitely |
| `409 Conflict` | Resource state disallows operation | Read business error and resource |
| `412 Precondition Failed` | Version/ETag no longer matches | Re-GET, resolve conflict |
| `429 Too Many Requests` | Rate limiting | Respect `Retry-After` if present, still consider method |
| DNS/TLS error before HTTP response | No HTTP status | Fix connection layer, do not assign `500` |

## 19. HTTP/1.1, HTTP/2, and HTTP/3 do not turn a connection into a user session

HTTP versions change framing/transport, not the mechanism for identifying users based on request information.

| Version | Message Transport | Cookie/Session |
|---|---|---|
| **HTTP/1.1** | Request line, headers, body; supports connection reuse | `Cookie` request and `Set-Cookie` response |
| **HTTP/2** | Pseudo-headers and multiple streams over TCP | Cookie semantics remain the same |
| **HTTP/3** | HTTP streams over QUIC | Cookie semantics remain the same |

Example logical fields in HTTP/2/HTTP/3:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /account
cookie = __Host-sid=opaque-session-token
```

An HTTP/2 connection can have many streams, proxies can reuse connections, and clients can open new connections after network errors. **Never bind a user ID to a socket and use it as the sole authentication source.**

### 19.1. TLS session resumption is also not app login

TLS has handshakes, keys, and sometimes resumption mechanisms to reduce connection overhead. This **does not prove** the user is logged into the web app or authorized to read `/account`. TLS protects the channel, while application session/authorization must be checked separately.

### 19.2. Transport retransmission differs from HTTP retry

TCP/QUIC retransmission resends lost packets at the transport layer; it does not automatically equate to a new HTTP POST. When a client **explicitly sends an additional HTTP request** after a timeout, the method, request body, transaction state, and deduplication determine the business outcome.

## 20. Distinguishing HTTP status from session state

Common responses:

| Status | Meaning in a Session Flow | Cannot Assume Automatically |
|---|---|---|
| `200 OK` | Request succeeded per method, may have representation | Cookie definitely exists or session lives forever |
| `201 Created` | Resource created | Session and resource ID are the same |
| `202 Accepted` | Request accepted but processing incomplete | Workflow definitely succeeded |
| `204 No Content` | Succeeded, no response content | No server changes occurred |
| `302/303` | Redirect to another location | Authenticated and authorized just because Location is present |
| `304 Not Modified` | Conditional GET/HEAD, reuse stored representation | New body exists in response |
| `400 Bad Request` | Malformed syntax/conditions | Always a session error |
| `401 Unauthorized` | Authentication required or credential invalid | No Cookie header in every case |
| `403 Forbidden` | Server understood but denied by permission/policy | User is not logged in |
| `404 Not Found` | Resource absent or not disclosed | Session expired |
| `409 Conflict` | Business state conflict | Retrying same body fixes the error |
| `412 Precondition Failed` | Precondition like If-Match failed | Cookie is invalid |
| `429 Too Many Requests` | Rate limit exceeded | Token/session revoked |
| `502/504` | Gateway error or upstream timeout | Origin did not commit |

**Status must be interpreted alongside method, target, headers, and body.** A `401` after login could be due to a blocked cookie, revoked session, or the server querying the wrong store; it is not an HTTP statelessness bug in general.

## 21. Practicing with cURL: saving a cookie jar and sending across requests

The domains `app.example.com`/`shop.example.com` only illustrate syntax. **Practice only against authorized systems**, and do not put real SIDs or passwords into logs/chat/Git. Cookie jars can contain credentials, so restrict file permissions and delete them after testing.

### 21.1. Viewing the Set-Cookie response

```bash
curl -i 'https://app.example.com/login'
```

GETting the login page might return an anonymous session or CSRF cookie, though **there is no rule requiring every GET /login to send Set-Cookie**. Inspect status, `Set-Cookie`, `Location`, `Cache-Control`, and content type.

### 21.2. POST login and saving cookies to a jar

```bash
# Illustrates credentials in a lab environment only.
curl -i \
  --cookie-jar cookies-test.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"email":"learner@example.com","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` usually causes cURL to send a POST; `--cookie-jar` writes accepted cookies to a file. Real passwords on the command line can appear in **shell history or process lists**, so real systems need proper secret management.

### 21.3. Resending the cookie jar

```bash
curl -i \
  --cookie cookies-test.txt \
  'https://app.example.com/account'
```

`--cookie` tells cURL to use the cookie jar according to the URL and the library's cookie rules. If you want to update the jar after the request, specify both `--cookie` and `--cookie-jar` with the same protected file.

If you receive `401`, check cookie scope, expiry, session store, and authentication—do not rush to move cookies into query strings "to make it work."

### 21.4. Debugging redirects and status

```bash
curl -v -i --max-time 10 \
  --cookie cookies-test.txt \
  --cookie-jar cookies-test.txt \
  'https://app.example.com/account'
```

`-v` provides connection/request-response details but can expose headers and cookies; **do not save/share verbose logs containing real credentials**. Use `-L` when you want to follow redirects and have verified the method, target URI, and credentials policy.

cURL **is not a browser**: it does not enforce CORS like a browser and does not necessarily simulate full SameSite/third-party cookie blocking/partitioning. A succeeding cURL command does not prove browser fetch will also work.

In Windows PowerShell 5.1, invoke `curl.exe` if you want the real cURL instead of the `curl` alias; `\` line continuations in the examples suit Unix shells.

## 22. Java 11+ HttpClient with CookieManager

`java.net.http.HttpClient` can use `CookieManager` to manage cookies received from `Set-Cookie` and send them on later requests, illustrating how requests are linked without relying on the same connection.

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class CookieSessionExample {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager cookieManager =
                new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(cookieManager)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"email\":\"learner@example.com\","
                                + "\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Login status: " + loginResponse.statusCode());
        // Never print cookies or session tokens to console/logs.

        int loginStatus = loginResponse.statusCode();
        if (loginStatus != 200 && loginStatus != 204
                && loginStatus != 303) {
            System.out.println("Login failed per contract.");
            return;
        }

        HttpRequest account = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> result = client.send(
                account,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Account status: " + result.statusCode());

        if (result.statusCode() == 200) {
            System.out.println("Received account representation.");
            // Do not log body if it contains personal data.
        } else if (result.statusCode() == 401) {
            System.out.println("Cookie/session is invalid or expired.");
        } else if (result.statusCode() == 403) {
            System.out.println("Caller lacks permission to view resource.");
        }
    }
}
```

**Explanation:**

1. `CookieManager` is the Java client's cookie jar; the application does not need to manually concatenate `Cookie` headers.
2. POST login can receive `Set-Cookie` per contract, and the subsequent GET uses the same cookie handler.
3. `Redirect.NEVER` allows observing `303` and explicitly issuing GET; there is no assumption every login must return 303.
4. `401`/`403` must be interpreted according to server authentication/authorization, not solely on whether the cookie manager stored data.
5. `IOException`/`InterruptedException` can occur before receiving an HTTP response, leaving no valid status to read.
6. `CookieManager` **is not a browser**: it does not enforce full SameSite, CORS, anti-tracking, or newer cookie extensions by default.
7. The snippet only illustrates with hypothetical URIs/credentials; real applications need secret management, CSRF protection, validation, and error handling.

### 22.1. Do not take Set-Cookie directly and attach it to every request

Copying the raw `Set-Cookie` value into `Cookie` is structurally wrong: attributes such as Secure, HttpOnly, Path, and Expires **are not** sent back as cookie-pairs. Nor should an SID be sent to every host. Use a trusted cookie jar and obey domain/path/secure/expiry rules.

## 23. Java Servlet: example server creating a session after authentication

In a servlet-based application, `HttpSession` is the abstraction for a server-side session. The minimal example below illustrates creating a session **only after the user has been successfully authenticated**:

```java
// Illustrative Servlet snippet after verifying credentials.
// request is HttpServletRequest and authenticatedUserId is trusted.
HttpSession oldSession = request.getSession(false);
if (oldSession != null) {
    oldSession.invalidate(); // Only after deciding state migration policy.
}

HttpSession newSession = request.getSession(true);
newSession.setAttribute("userId", authenticatedUserId);
newSession.setMaxInactiveInterval(1800);

// Secure, HttpOnly, SameSite, and Path attributes of the session cookie
// must be configured properly in the container/framework.
// Never use a client-sent user ID as trusted identity.
```

This snippet does not cover full authentication, transactions, CSRF, expiry, and rotation. When safe anonymous session data must be retained, compatible Servlet containers/frameworks can support **rotating the session ID** (`request.changeSessionId()` depending on Servlet version) instead of wiping all state.

### 23.1. Do not store every business resource in HttpSession

Storing `userId` and a bit of session metadata can be reasonable, but orders, long-lived carts, or important approval records should have resource IDs, durable storage, and separate transactions. If an entire business workflow sits only in in-memory session, logout/restart/TTL can lose progress.

### 23.2. Logout and revocation

The server must actually invalidate the session, instruct the browser to delete the corresponding cookie with the matching name/scope, and return an appropriate status/redirect. **`Set-Cookie: sid=; Max-Age=0` without Path/Domain matching the old cookie may fail to delete the cookie.** Cookies named `__Host-` must satisfy prefix attributes even when deleting.

## 24. Cookie/session/state troubleshooting table

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Login returns `200/303` but next GET is `401` | Cookie not stored/sent, SID expired, or wrong session store | DevTools cookie blocked reason, Set-Cookie, Cookie, TTL |
| App host cookie not sent to api subdomain | Host-only cookie, Domain does not cover it | Domain/Path scope and request host |
| Secure cookie not sent over HTTP | Secure policy working properly | Use HTTPS, do not disable Secure to fix |
| HttpOnly not visible in document.cookie | JS access protection | Do not remove HttpOnly just to debug |
| Cross-origin fetch does not send cookie | Credentials mode, CORS, SameSite, privacy policy | Inspect Network request, browser policy |
| SameSite=None still sends no cookie | Third-party blocking/partitioning or scope/expiry | Distinguish site vs origin |
| Session sometimes valid, sometimes `401` | Multiple instances not sharing sessions | Shared store, load balancer, session TTL |
| Old SID still works after logout | Only browser cookie cleared, not revoked server-side | Invalidation/revocation, test with old credential in lab |
| Cookie refuses to delete | Name/Path/Domain differs from original | Delete with matching scope and prefix rules |
| Two tabs overwrite workflow | Missing version/precondition | ETag + If-Match, transactions |
| Order POST creates duplicates | Cookie authenticates user but lacks dedupe | Idempotency key/unique constraints/reconciliation |
| Cart lost when switching devices | Guest cart tied to device cookie | Check if stored by user or anonymous session |
| CDN shows another user's account | Shared cache using wrong key/policy | Authorization, private/no-store, purge |
| GET /account returns stale body | Cache freshness/invalidation/replica | Cache-Control, ETag, Age, cache layers |
| `502/504` after payment POST | Gateway timeout, origin may have committed | Query operation before retrying |
| DNS/TLS error without status | Error before HTTP response | Diagnose network/transport |
| Oversized cookie ignored by browser | Exceeds UA size/count limits | Reduce cookie data; store state server-side |
| Session ID exposed in URL | Credentials sent over wrong channel | Remove query SID; reset/revoke session |
| CORS preflight `204` but POST `401` | Preflight is not authorization | Check actual request credentials/permissions |

### 24.1. Layer-by-layer diagnostic checklist

1. **URI and method:** host, scheme, path, GET/POST/PATCH, redirects?
2. **Cookie-setting response:** are `Set-Cookie` and status right? Why did the browser block it, if at all?
3. **Cookie attributes:** Domain, Path, Secure, HttpOnly, SameSite, Max-Age/Expires, prefix?
4. **Subsequent request:** did the client actually send `Cookie`? Avoid printing real SIDs in logs.
5. **If cross-origin:** fetch credentials, CORS headers, site context, browser privacy.
6. **Server validation:** is the session record alive, right user, right tenant, not revoked?
7. **Authorization:** does the caller have permission for the resource/action, not just a session?
8. **Multi-instance:** is session in local memory, Redis/DB, or token? Any TTL/eviction?
9. **Business identity:** where are cart/workflow/order IDs and state stored; are they durable?
10. **Concurrency:** do two tabs or devices share a version? `If-Match`/transactions?
11. **Retries:** could the response have been lost after commit? Is there an operation ID/key to look up?
12. **Caching:** could personal responses enter a shared CDN? Are `Vary` and policies right?
13. **Transport:** was an HTTP status returned, or only a TLS/DNS/TCP/QUIC exception?
14. **Security:** CSRF, XSS, session fixation/rotation, logout revocation, cookie scope?

## 25. Self-check exercises

**Q1.** A server has an orders database and writes access logs. Is HTTP still stateless?

*Answer:* Yes. HTTP does not automatically tie sessions across requests; resource/operational state on the server does not contradict that.

**Q2.** Two requests come from the same IP. Is that enough to authenticate they are the same user?

*Answer:* No. NAT/proxies/mobile networks make IP an unreliable credential.

**Q3.** Why doesn't `GET /users/u42` prove the caller is u42?

*Answer:* The URI selects the resource; the server still must authenticate the caller and check permissions.

**Q4.** Does `Set-Cookie: sid=abc; Secure; HttpOnly` mean the next request sends that exact string?

*Answer:* No. Request `Cookie` sends eligible name/value pairs; attributes control storage/sending.

**Q5.** Does `HttpOnly` stop the browser from automatically sending the session cookie on requests?

*Answer:* No. It mainly prevents JavaScript from reading the cookie via document.cookie.

**Q6.** Does `Secure` encrypt the cookie value on disk or completely protect against XSS?

*Answer:* No. Secure restricts transmission to secure channels; stored data and XSS require separate protections.

**Q7.** Is a cookie without Domain set by `app.example.com` automatically sent to `api.example.com`?

*Answer:* No, under standard host-only scope.

**Q8.** Does `SameSite=Lax` guarantee the cookie is never sent on any cross-site GET?

*Answer:* No. Certain safe top-level navigations can send the cookie; GET must not perform write commands.

**Q9.** A session cookie remains in the browser, but the session record expired on the server. Should the server grant access?

*Answer:* No. It must verify an active session; the mere presence of a Cookie header is insufficient.

**Q10.** On logout, does clearing only the browser cookie guarantee an exposed old SID cannot be used?

*Answer:* No. The server must invalidate/revoke the session or apply an equivalent mechanism.

**Q11.** Should cart ID always match SID?

*Answer:* No. A cart is a business resource with its own lifecycle, which may persist after a login session expires.

**Q12.** Two tabs in the same session edit a workflow; why is ETag/If-Match needed?

*Answer:* A session only identifies the caller, not preventing lost updates; preconditions protect the resource version.

**Q13.** Does retrying a payment POST with the same Cookie guarantee creating only one transaction?

*Answer:* No. A cookie is not an idempotency key; deduplication/reconciliation per contract is required.

**Q14.** If a cross-origin fetch uses `credentials: "include"`, is the cookie guaranteed to be sent regardless of SameSite/CORS/privacy?

*Answer:* No. Cookie conditions and browser policies still apply; the server also needs appropriate CORS for scripts to read the response.

**Q15.** Can `Access-Control-Allow-Origin: *` be used to let scripts read credentialed responses normally?

*Answer:* No. Credentialed CORS requires a specific origin value and corresponding conditions.

**Q16.** An app has multiple instances; an SID works on A but gets `401` on B. Does HTTP statelessness forbid a Redis session store?

*Answer:* No. A shared store lets all instances validate SIDs without changing HTTP request semantics.

**Q17.** GET /account is cached by a shared CDN and serves user A's data to B. Can this be fixed with HttpOnly alone?

*Answer:* No. That is a caching/authorization bug; `private`/`no-store` and proper cache policies/keys must be used.

**Q18.** A `303` response has `Set-Cookie`; must the browser wait for a separate `200` response before storing it?

*Answer:* No. User agents can process Set-Cookie on redirect responses according to cookie policy.

**Q19.** HTTP/3 uses QUIC; does it automatically remember user login across all streams?

*Answer:* No. Connections/streams are transport state; authentication sessions are verified per request by the application.

**Q20.** A client hits a TLS certificate error before any response. Can you say the origin returned `401`?

*Answer:* No. Without an HTTP response, there is no status to read.

## 26. Key takeaways

**HTTP statelessness does not mean the server has no database or the app has no sessions.** It means HTTP **does not automatically provide a cross-request user session**. Cookies/sessions/tokens/resource IDs let applications carry context across independent requests.

**`Set-Cookie`** travels from server to user agent; **`Cookie`** travels from client to server. Cookies can hold preferences or **sensitive SIDs**. An SID should only be trusted after verification against a session store/token validator and permission checks. Use `Secure`, `HttpOnly`, `SameSite`, host-only/`__Host-`, proper scope, and expiry; rotate on login and revoke on logout. **Cookies do not self-encrypt and do not automatically protect against CSRF/XSS.**

**Session IDs, cart IDs, workflow IDs, and order IDs are distinct things.** Business state must be stored, protected with versioning/transactions/authorization, and accessed via dedicated resources. Cookies help identify the user, `If-Match` helps prevent lost updates, and contract-defined idempotency keys help prevent retrying one operation twice. Never put write operations behind GET merely because the browser has a session cookie.

When analyzing failures, inspect **URL + method + Set-Cookie/Cookie + status + headers + body**, along with caching, redirects, content negotiation, CORS, TLS, and the request path through proxies/load balancers. HTTP/1.1–HTTP/3 differ in transport, **but do not turn a connection into a trusted user session**.

### Standards and reference materials

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, request-response, status, authentication, conditional requests.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): Cookie/Set-Cookie, scope, expiry, state over HTTP.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness, validation, private/no-store, shared caches.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): cookie attributes and browser examples.
- [Fetch Standard — credentials and CORS](https://fetch.spec.whatwg.org/): credentials mode, CORS preflight, and cross-origin policies.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): SIDs, fixation, rotation, timeouts, and cookie security.
- [OWASP Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): protecting cookie-authenticated requests from CSRF.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP transport versions preserving common semantics.
