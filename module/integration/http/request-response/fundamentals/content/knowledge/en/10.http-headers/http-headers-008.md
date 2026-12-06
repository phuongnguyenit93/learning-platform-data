# Authorization, Cookie, and Set-Cookie: Distinct Roles

During a login flow or API call, you might encounter all three HTTP fields: **`Authorization`**, **`Cookie`**, and **`Set-Cookie`**. All three can relate to identity or sessions, yet **they do not serve the same function, do not travel in the same direction, and do not follow the same handling rules**. Confusing these fields easily leads to login bugs, broken cookies, leaked tokens, accidentally cached user data, or access-control vulnerabilities.

This lesson belongs to the **HTTP Headers** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Along the path from request URL, method, headers, and body to response status, headers, and body, we will use these three fields to analyze login sessions, API calls, proxies, redirects, caching, and trust boundaries between client and server.

After this lesson, you will be able to:

- Distinguish the role, sending direction, and value structure of `Authorization`, `Cookie`, and `Set-Cookie`.
- Explain the relationships among `401 Unauthorized`, `WWW-Authenticate`, `Authorization`, `403 Forbidden`, and proxy authentication.
- Read cookie attributes accurately: `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, `Expires`, and `Max-Age`.
- Understand why cookies can be sent automatically by browsers while Bearer tokens in `Authorization` usually must be attached explicitly by the client.
- Avoid merging `Set-Cookie` lines with commas, distinguish header names from value syntax, and account for HTTP/2–HTTP/3.
- Build caching, CORS, redirect, and session-protection logic without relying merely on seeing a single header.

## 1. Flow Diagram: Who Sends Which Field and When?

Consider a simple web flow: client logs in, server creates a session, and client uses that session on subsequent requests.

~~~mermaid
sequenceDiagram
    participant C as Client/Browser
    participant S as Origin server
    C->>S: POST /login (credentials in request body)
    S-->>C: 200 OK + Set-Cookie: sid=...; HttpOnly; Secure
    Note over C: Store cookie if policy permits
    C->>S: GET /account + Cookie: sid=...
    S-->>C: 200 OK + account data
~~~

An API flow using a Bearer token typically looks like:

~~~http
GET /api/account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Accept: application/json

~~~

**These three fields do not form a mandatory chain.** An application can use HTTP authentication, cookie sessions, or both according to policy. A cookie may store UI preferences without handling login at all. A Bearer token may also be stored outside cookies.

### 1.1. Quick Comparison Table

| Field | Typical Direction | Primary Content | Who Usually Generates It? | Who Processes It? |
|---|---|---|---|---|
| `Authorization` | **Request** | Authentication *credentials* under a scheme such as `Bearer` or `Basic` | Client or configured HTTP library | Server/resource requiring authentication |
| `Cookie` | **Request** | List of cookie-pairs such as `sid=abc; theme=dark` | User agent/browser selecting from cookie store; other clients may build it manually | Server receiving the request |
| `Set-Cookie` | **Response** | Instruction to create/update/delete **one cookie** along with attributes | Server sending the response | User agent processing and storing when permitted |

A field in a request is not automatically “trustworthy”, and a field appearing in a response does not guarantee the browser stored it successfully. You must examine **source**, **destination**, **authentication mechanism**, **cookie policy**, **status/method**, and **HTTPS/CORS context**.

## 2. `Authorization`: Authentication Information Supplied by the Request

`Authorization` is a **request field** containing credentials for HTTP authentication applied to the target resource. General form:

~~~http
Authorization: <scheme> <credentials>
~~~

Example:

~~~http
Authorization: Bearer REDACTED_TOKEN
~~~

`Bearer` is the scheme name; what follows is the token (redacted in the example). The server must **verify and authorize** the token using its system. Having an `Authorization` field in a request **does not by itself prove** that credentials are valid, unexpired, or authorized for the resource.

### 2.1. Bearer Tokens: Whoever Holds the Token Can Typically Use It

An API request:

~~~http
GET /orders/17 HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Accept: application/json

~~~

The server may validate the token via signature/cryptography, session lookup, or an identity service, and then verify *scopes*, subject, tenant, and permissions on `/orders/17`. **Never confuse token verification with resource-level authorization.**

Bearer tokens generally operate under the rule that anyone possessing a valid token can use it, unless the protocol/implementation adds extra binding mechanisms. Therefore:

- Use **HTTPS** for flows carrying credentials and tokens; never send over unprotected channels.
- Never log raw tokens in logs, URLs, analytics, or error messages.
- Enforce expiration, revocation/rotation, and least-privilege scopes.
- Validate audience, issuer, scope, validity window, signature, etc., **whenever the specific token type requires it**.
- Never assume every Bearer token is a JWT; a token can be a server-managed opaque string.

### 2.2. Basic Authentication Does Not Encrypt Passwords

~~~http
Authorization: Basic dXNlcjpwYXNz
~~~

The part after `Basic` is illustrative Base64 data representing `user:pass` (detailed syntax and character encoding follow Basic authentication specs). **Base64 is only a byte encoding, not encryption.** Anyone reading the header can decode it to retrieve the credentials. Basic authentication must not be used over unprotected HTTP; it must rely on TLS and credential-protection policies.

Quick comparison:

| Scheme | What Do Credentials Mean? | What to Avoid |
|---|---|---|
| `Basic` | Base64-encoded username/password per Basic rules | Mistaking Base64 for secure encryption |
| `Bearer` | Bearer-style access token | Leaking tokens or treating tokens as permanent authority |
| Other schemes | Mechanism/format defined by that scheme's spec | Assuming every scheme shares Basic or Bearer syntax |

**Scheme names** are case-insensitive under HTTP authentication rules. However, **credential bytes** carry exact meaning and must not have casing or internal whitespace altered.

### 2.3. `401`, `WWW-Authenticate`, and `403`

When a request lacks credentials or has invalid credentials, the server may return:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports"
Content-Length: 0

~~~

`WWW-Authenticate` is a **response field** carrying one or more challenges showing how the client can authenticate to the resource. `Authorization` is a **request field** carrying credentials sent afterward, if the client possesses/is permitted to use them.

~~~http
GET /reports HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

If credentials verify yet the principal lacks permission for the resource, the appropriate status is typically **`403 Forbidden`**. In practice, choosing 401 vs. 403 also depends on resource-hiding policies and auth schemes; never rely on a single header alone to determine user state.

| Field/Status | Direction | Role |
|---|---|---|
| `WWW-Authenticate` | Response | Challenge for HTTP authentication |
| `Authorization` | Request | Credentials matching a scheme |
| `401 Unauthorized` | Response status | Request lacks valid authentication credentials for the target resource in context |
| `403 Forbidden` | Response status | Server understands the request yet refuses to authorize it |

### 2.4. Authenticating to a Proxy Is a Separate Case

When a forward proxy requires authentication, you may encounter:

~~~http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

~~~

The client uses `Proxy-Authorization` as requested by the proxy. **`Proxy-Authorization` is not `Authorization` meant for the origin**; proxy credentials should never accidentally be forwarded to the origin or an untrusted proxy.

When debugging `401` and `407` errors, determine **which party** is demanding credentials: the target server or an intermediary proxy.

## 3. `Cookie`: Cookies Sent by Browser/Client in Requests

`Cookie` is a **request field** used to send cookie-pairs selected by the user agent matching the URL and storage policies:

~~~http
GET /account HTTP/1.1
Host: shop.example
Cookie: sid=REDACTED; theme=dark

~~~

In this example, the request sends two cookies:

- `sid` may be a session identifier if the server application defines it so.
- `theme` may simply be a UI preference.

**Not every cookie is a session or credential.** A cookie is merely a name–value transport mechanism; actual meaning is defined by the application.

### 3.1. Cookie Requests Do Not Contain Set-Cookie Attributes

`Cookie` carries `name=value` pairs sent back by the client, typically separated by a semicolon and space:

~~~http
Cookie: sid=REDACTED; theme=dark; lang=vi
~~~

It does **not** send back `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, or `Expires` attributes as in `Set-Cookie`. Those attributes are used by the user agent to **decide which cookies to store and when to send them**.

The following example is **not** a valid way for a client to attach `HttpOnly` semantics via a request:

~~~http
Cookie: sid=REDACTED; HttpOnly; Secure
~~~

A server/parser seeing that value cannot infer that the user agent is enforcing those two security flags; because `Cookie` carries only cookie-pairs, tokens after the semicolon may be misread as malformed pairs or bad input. Flags only carry meaning when set via `Set-Cookie` and enforced by the user agent.

### 3.2. Why Are Cookies Often Sent Automatically?

Browsers maintain a **cookie store**. When constructing a matching request, the browser selects cookies based on:

- Domain/host the cookie applies to.
- Request path.
- HTTPS and the `Secure` flag.
- Expiration lifetime.
- `SameSite` policy, navigation or fetch context, third-party policies, and other security restrictions.

Consequently, a call to `https://shop.example/account` can automatically attach `Cookie: sid=...` even when JavaScript cannot directly read the `HttpOnly` cookie value. **Automatic sending does not mean automatic authentication**: the server must still validate the session identifier, expiration, revocation status, and permissions.

Non-browser clients (such as an HTTP library or CLI tool) may **have no cookie store**, or require the developer to configure a `CookieHandler`/cookie jar. Never assume every client automatically receives and resends cookies.

## 4. `Set-Cookie`: Response Instructs Storing or Modifying a Cookie

`Set-Cookie` is a **response field** used to instruct the user agent to create, update, or delete a cookie:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Length: 2

OK
~~~

The cookie `sid` in the example has these attributes:

- `Path=/`: path scope where the cookie may be sent; **not a strong security boundary** between applications on the same host.
- `Secure`: send the cookie only over channels the user agent considers secure, typically HTTPS.
- `HttpOnly`: blocks access to the cookie from certain client-side APIs such as `document.cookie`; **does not** prevent the browser from attaching the cookie to matching HTTP requests.
- `SameSite=Lax`: reduces cases where the cookie is sent on cross-site requests, with exceptions under Lax rules.

A server may emit `Set-Cookie` even on redirect or error responses if context permits. Whether the browser **actually accepts** it depends on cookie policy, origin, domain, attributes, fetch mode, and user-agent restrictions.

### 4.1. Value Format and Key Attributes

A `Set-Cookie` value has the general structure:

~~~http
Set-Cookie: name=value; Attribute=Value; FlagAttribute
~~~

| Attribute | Function | Common Mistake |
|---|---|---|
| `Domain` | Host scope where cookie applies; if omitted, usually **host-only** | Setting scope too broad, unintentionally sharing cookies |
| `Path` | Limits paths where cookie is sent per path-matching algorithm | Confusing Path with full security isolation |
| `Secure` | Restricts sending cookie to secure connections | Forgetting Secure on HTTPS session cookies |
| `HttpOnly` | Restricts script access to value via certain client APIs | Thinking this flag stops CSRF or all forms of XSS |
| `SameSite` | Controls sending cookies in same-site/cross-site contexts | Confusing site with origin; picking None without Secure |
| `Max-Age` | Lifetime in seconds from when the user agent processes it | Miscalculating duration or misunderstanding precedence over Expires |
| `Expires` | Expiration timestamp in HTTP-date form | Parsing/formatting dates wrong, ignoring clock skew |

**Important note:** Cookie names are generally treated case-sensitively by syntax; the header field name `Set-Cookie` is case-insensitive. Do not treat `sid` and `SID` as always the same cookie, and do not lowercase all cookie values.

### 4.2. Host-Only, Domain, and Subdomains

A server at `login.example` sends:

~~~http
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly
~~~

With no `Domain`, this is a host-only cookie; it is bound to the issuing host per user-agent rules. It is not sent by default to `other.example`.

Case with Domain:

~~~http
Set-Cookie: preference=dark; Domain=example.com; Path=/; Secure
~~~

permits a domain scope matching `example.com` and allowed subdomains per cookie rules. However, a server cannot validly set a cookie for **a completely unrelated domain**; user agents must enforce domain-matching and rules such as the public suffix list.

**Rule:** For sensitive session cookies, avoid broadening `Domain` unless truly required. A compromised or weakly configured subdomain can widen exposure for shared cookies.

### 4.3. Path Is Not Account Isolation

~~~http
Set-Cookie: adminSid=REDACTED; Path=/admin; Secure; HttpOnly
~~~

`Path=/admin` causes the cookie to be sent primarily on requests with matching paths, yet **does not create an independent security boundary between apps on the same host**. Cookie and path mechanisms can be influenced by co-hosted applications under certain conditions; system design must rely on distinct domains/origins, sessions, permissions, and proper app config rather than treating `Path` as a “firewall”.

### 4.4. `Max-Age`, `Expires`, and Session Cookies

~~~http
Set-Cookie: sid=REDACTED; Max-Age=1800; Path=/; Secure; HttpOnly
~~~

`Max-Age=1800` requests a maximum lifetime of roughly 1,800 seconds. If both `Max-Age` and `Expires` are present, per cookie rules `Max-Age` takes precedence when supported.

~~~http
Set-Cookie: preference=dark; Expires=Tue, 01 Jan 2030 00:00:00 GMT; Path=/
~~~

`Expires` uses an absolute timestamp. If **both** expiration attributes are absent, the cookie is normally a **session cookie** per user-agent rules, yet you cannot rely on exactly when the data disappears: browsers may restore sessions and real policies vary.

Never use cookie expiration as your sole session-expiration control. The server must enforce **independent session/token lifetimes and revocation**.

### 4.5. Deleting a Cookie in the Right Scope

One way to request deletion:

~~~http
Set-Cookie: sid=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The cookie is removed per user-agent rules when its **name and cookie-identifying scope** (especially host/domain and path, plus relevant model attributes) match the target cookie. If the cookie was created with `Path=/app` yet deletion uses `Path=/`, it may fail to delete the cookie as expected.

Reliable logout should **invalidate the session server-side** and then send an expiring `Set-Cookie` for the exact scope, rather than only trying to clear the browser cookie.

## 5. Why Can't `Set-Cookie` Lines Be Merged?

A response can set multiple cookies:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=REDACTED; Secure; HttpOnly; Path=/
set-cookie: theme=dark; Path=/; SameSite=Lax
Content-Length: 0

~~~

Both `Set-Cookie` lines share the same name (header names are case-insensitive), yet **must be processed separately**. Do not convert them into:

~~~http
Set-Cookie: sid=REDACTED; Secure; HttpOnly; Path=/, theme=dark; Path=/; SameSite=Lax
~~~

`Set-Cookie` is the prominent exception to HTTP's list-combining rule. Folding with commas can cause user agents to recognize only one cookie or misparse attributes.

### 5.1. Commas Also Appear in Expires Dates

~~~http
Set-Cookie: sid=REDACTED; Expires=Tue, 01 Jan 2030 00:00:00 GMT; Path=/
~~~

The comma in `Tue, 01 Jan ...` belongs to date syntax, **not** a delimiter between two cookies. Thus, `value.split(",")` is not a valid `Set-Cookie` parser.

### 5.2. Request Cookies Can Be Combined with Semicolons in Specific Contexts

Request:

~~~http
Cookie: sid=REDACTED; theme=dark
~~~

`Cookie` uses cookie-pairs separated by semicolons. HTTP/2 has an exception permitting `cookie` to be split across multiple field lines to improve compression efficiency; before translating into a non-HTTP/2 context such as HTTP/1.1, those values must be joined with `; `, **not a comma**.

Example logical HTTP/2 field block:

~~~text
:method: GET
:scheme: https
:authority: shop.example
:path: /account
cookie: sid=REDACTED
cookie: theme=dark
~~~

When properly translated to HTTP/1.1 representation, the request cookie becomes:

~~~http
Cookie: sid=REDACTED; theme=dark
~~~

This rule is **specific to `Cookie` in HTTP/2**. Do not infer that a proxy may combine response `Set-Cookie` headers or other single-valued fields in the same way.

## 6. A Login Flow: Request, Response, and Follow-Up Request

### 6.1. Step 1 — Client Sends Login Credentials

~~~http
POST /login HTTP/1.1
Host: shop.example
Content-Type: application/json
Accept: application/json
Content-Length: 2

{}
~~~

The body `{}` is 2 ASCII bytes; this is only an **illustrative placeholder payload** to keep focus on headers, **not valid login credentials**. In real applications, credentials must be transmitted per API contract over TLS and protected from unnecessary logging.

At this step, **`Cookie` and `Authorization` may not exist yet**. Login is not required to use HTTP authentication; many applications provide dedicated login endpoints.

### 6.2. Step 2 — Server Authenticates and Establishes Session

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json
Content-Length: 11

{"ok":true}
~~~

`{"ok":true}` is 11 ASCII bytes long. `Set-Cookie` asks the user agent to store the cookie if allowed; `Cache-Control: no-store` instructs caches not to store the response per HTTP caching semantics. The server must manage actual session state tied to `sid` or protect content via another mechanism.

### 6.3. Step 3 — Browser Attaches Cookie When Accessing Protected Area

~~~http
GET /account HTTP/1.1
Host: shop.example
Cookie: sid=REDACTED
Accept: text/html

~~~

The server reads `sid`, looks up/verifies the session, checks resource permissions, and builds the response. **Merely seeing a cookie name/value is insufficient to prove a user is logged in.** The session may be expired, revoked, mismatched in tenant, or lack authorization.

### 6.4. Step 4 — Logout and Invalidation

~~~http
HTTP/1.1 204 No Content
Set-Cookie: sid=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

~~~

The server should invalidate the corresponding session. A `204` response carries no body; do not attach a JSON body or `Content-Length` as in an ordinary response. The cookie being gone from the client **is not proof** that tokens/sessions have been revoked everywhere else.

## 7. Cookie Sessions and Bearer Tokens: Different Transport, Not Inherently Different Permissions

Two requests can represent the same user, while credentials travel via different paths.

**Approach A — Bearer token in Authorization:**

~~~http
GET /profile HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

**Approach B — Session ID in Cookie:**

~~~http
GET /profile HTTP/1.1
Host: web.example
Cookie: sid=REDACTED

~~~

| Criterion | `Authorization: Bearer ...` | `Cookie: sid=...` |
|---|---|---|
| Common sending mechanism | HTTP client attaches explicitly from token store/config | Browser selects and sends automatically per cookie policy |
| Where data is managed | Memory, secure store, app, or token-issuing system | User-agent cookie jar; server manages session if session ID |
| When is it sent? | Controlled by client logic and HTTP library policy | Controlled by host/domain/path/scheme/SameSite/credentials policy |
| Primary risks | Bearer token leakage, forwarding token to wrong origin/audience, insecure storage | CSRF via ambient cookies, overly broad cookie scope, session hijacking/fixation |
| Server-side checks | Validate credentials, expiration, scope/permissions | Validate cookie/session, expiration, CSRF/authorization |
| Can it use JWT? | Yes, though **not mandatory** | Can store a token in a cookie, though **not mandatory** |

**Distinguish transport mechanism from credential format:** JWT, session ID, and Bearer token are overlapping concepts yet not synonymous. A cookie can hold a token, and an Authorization header can hold an opaque token. Choosing between them depends on client model, sensitivity, security requirements, and session-management capabilities.

### 7.1. What If Both Appear Together?

~~~http
GET /me HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN_A
Cookie: sid=REDACTED_B

~~~

HTTP does not automatically decide **which credential takes precedence** or **which user is identified** in your application policy. The server must define clearly:

- Does this endpoint use Bearer or cookie sessions?
- If the two credentials identify two different principals, reject or apply a fixed deterministic policy?
- Is privilege escalation allowed simply because one of the two credentials has higher privileges?
- Will auth failures return 401, 403, a login redirect, or another contract-defined mechanism?

Never pick “whichever credential works” or merge permissions from two different principals. Discrepancies between gateway, auth middleware, and application are a serious source of bugs.

## 8. `Secure`, `HttpOnly`, and `SameSite`: What They Protect and What They Do Not

A session cookie used in web browsers is typically configured like:

~~~http
Set-Cookie: sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

### 8.1. Secure: Restricts Transmission to Secure Channels

`Secure` instructs the user agent to send the cookie only over connections deemed secure, typically HTTPS. It prevents sending session cookies over unencrypted HTTP. However, `Secure` **does not sign cookie contents**, does not replace TLS verification, and does not stop scripts inside an XSS-compromised app from triggering requests where the browser sends cookies.

Do not treat `Secure` as permission to log tokens or set overly broad domain scopes.

### 8.2. HttpOnly: Reduces Script Access to Cookies

`HttpOnly` prevents JavaScript from reading the cookie via certain APIs such as `document.cookie`. However:

- The browser still attaches the cookie automatically to matching requests.
- Malicious JavaScript running in an XSS-compromised origin can still **perform actions via the browser** under certain conditions even without reading the cookie value.
- `HttpOnly` does not replace output escaping, CSP, authorization checks, or CSRF protection.

### 8.3. SameSite: A Property of Site, Not Simply Origin

| Value | General Effect | Key Point to Remember |
|---|---|---|
| `Strict` | Restricts sending cookies in cross-site contexts most strictly | May affect navigation flows arriving from external sites |
| `Lax` | Restricts cross-site requests, with exceptions for certain safe-method **top-level navigations** | Not an absolute CSRF barrier |
| `None` | Allows sending cookies in cross-site contexts when user-agent policy permits | Modern browsers require pairing with `Secure` |

**Same-site does not mean same-origin.** Two origins differing in subdomain or port can still belong to the same site as defined by browsers. In addition, third-party cookie blocking or cookie partitioning policies may restrict sending even with `SameSite=None; Secure`.

CSRF (*Cross-Site Request Forgery*) happens when an unwanted request is triggered from another context while the browser automatically attaches authentication cookies. To protect state-changing endpoints, combine `SameSite`, **CSRF tokens**, `Origin`/`Referer` checks where appropriate, and semantically proper HTTP methods. Never treat `SameSite=Lax` as sufficient protection if your app has GET endpoints that mutate data.

### 8.4. Cookie Prefixes to Constrain Configuration Scope

Browsers supporting cookie name prefixes enforce extra constraints on:

~~~http
Set-Cookie: __Secure-sid=REDACTED; Secure; Path=/
Set-Cookie: __Host-sid=REDACTED; Secure; Path=/; HttpOnly
~~~

- The `__Secure-` prefix requires the cookie to be set from a secure origin and carry the `Secure` attribute.
- The `__Host-` prefix has stricter requirements: set from a secure origin, carries `Secure`, `Path=/`, and **no `Domain`**, scoping the cookie tightly to the host.

These are user-agent rules enforced upon receiving cookies; they **do not** replace session validation or sound domain/tenant design. A cookie named `__Host-sid` can still be stolen via other means if infrastructure is weak.

## 9. CORS and Browsers: Sending Credentials Differs from Reading Responses

A page on `https://app.example` calling `https://api.example` is **cross-origin** because the hosts differ. With browser fetch, sending cookies and reading responses depend on **credentials mode**, cookie policy, and **CORS**.

Illustrative JavaScript example:

~~~javascript
const response = await fetch("https://api.example/me", {
  method: "GET",
  credentials: "include"
});
console.log(response.status);
~~~

`credentials: "include"` allows the browser to consider sending appropriate credentials even on cross-origin requests per current policy. **It does not force the browser to send cookies** if cookies fail Domain/Path/SameSite/Secure rules or are blocked by other policies.

### 9.1. CORS Fields on Credentialed Responses

A response allowing a specific origin to read the result may declare:

~~~http
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Credentials: true
Vary: Origin
Set-Cookie: sid=REDACTED; Secure; HttpOnly; SameSite=None; Path=/
~~~

These are **illustrative headers**, not a guarantee the browser will store the cookie in every situation. For credentialed CORS requests, the server cannot use `Access-Control-Allow-Origin: *` to permit JavaScript to read responses under credentialed CORS rules; the origin must be explicitly allowed.

**CORS governs whether JavaScript can access responses from another origin**, not server-side resource authentication. Non-browser HTTP clients can ignore CORS; the server must still enforce authentication and authorization independently.

### 9.2. JavaScript Cannot Read Set-Cookie Directly

`Set-Cookie` is a *forbidden response-header name* for web APIs like Fetch: browsers do not expose its value to JavaScript via `response.headers.get("set-cookie")`. Browsers process cookies according to their own policy, while JS cannot use that header to extract session IDs directly.

For browser requests, `Cookie` is also managed by the user agent; JS cannot set it as an arbitrary header in `fetch`. By contrast, server-side HTTP clients can explicitly construct `Cookie` headers per their APIs and policies.

### 9.3. Authorization in Fetch

JavaScript can explicitly set:

~~~javascript
const response = await fetch("https://api.example/me", {
  headers: {
    Authorization: "Bearer REDACTED_TOKEN",
    Accept: "application/json"
  }
});
~~~

In cross-origin contexts, `Authorization` may trigger a **CORS preflight** because it is not a CORS-safelisted header. This differs from `Cookie`, which the browser selects per cookie policy. On cross-origin redirects, never design a client to forward Bearer tokens to untrusted destinations; enforce strict redirect and token-scoping policies.

## 10. Caching, Redirects, and Intermediaries

### 10.1. A Request with Authorization Does Not Mean “Caching Is Always Forbidden”

A request:

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

**Shared caches** follow special rules when a request contains `Authorization`. Under HTTP Caching, a shared cache must not freely serve a response from an Authorization request to subsequent requests unless the response carries explicit permitting directives, such as `public`, `s-maxage`, or `must-revalidate` under the standard's conditions.

**Do not oversimplify** to “if Authorization is present, it can never be cached”, yet for sensitive personal data, applications should specify an explicit policy:

~~~http
Cache-Control: private, no-store
~~~

`no-store` prohibits storing the request/response within its standard scope; `private` restricts shared caches, and combining both here makes data-protection intent unmistakable. Neither replaces origin-side access control.

### 10.2. Cookies Do Not Automatically Block Shared Caches

A request with `Cookie` or response with `Set-Cookie` **does not by default forbid every HTTP cache from storing it**. If responses differ per account, accurate cache policies and anti-data-mixing designs are required.

For example, never let a shared cache serve `GET /account` containing personal data to all clients just because the status is `200`. Use `Cache-Control: private, no-store` for sensitive cases alongside appropriate cache-key/authorization controls.

`Vary: Cookie` can participate in variant selection when that field genuinely affects responses, yet **is not a safe substitute** for authentication, authorization, or policies against caching sensitive data. Cookies can be long, highly variable, and cannot treat the entire cookie string as a reliable “user key”.

### 10.3. Redirects Do Not Authorize Forwarding Credentials Everywhere

~~~http
HTTP/1.1 302 Found
Location: https://other.example/login
Content-Length: 0

~~~

A client may follow the redirect if policy permits, yet must re-evaluate the **new destination**:

- Browsers select cookies based on the new URI and cookie attributes; they do not blindly copy every `Cookie` from the old URI.
- Clients must not leak an old origin's `Authorization` Bearer token to a new origin merely because `Location` appeared.
- Cross-origin redirects can change CORS context, cookies, and credential policies.
- Redirect HTTP statuses can affect method and body resending; handle per status semantics, especially for state-changing requests.

### 10.4. Reverse Proxies Must Protect Authentication Boundaries

~~~mermaid
flowchart LR
    A[Client] --> B[Edge / reverse proxy]
    B --> C[API / application]
    C --> B
    B --> A
~~~

Proxies may terminate TLS, handle authentication, forward cookies, alter `Set-Cookie`, or apply cache policies. Define responsibilities clearly:

- If the proxy validates tokens and passes identity downstream to the app, the app must trust identity metadata only from **configured trusted proxies**, never headers injected by clients.
- Never log raw `Authorization`, `Cookie`, or `Set-Cookie` in access logs, traces, or error reports.
- Never merge `Set-Cookie` with commas when forwarding responses; keep lines separate.
- Never let caches accidentally serve personalized responses across different principals.

## 11. HTTP/1.1, HTTP/2, and HTTP/3: Display Differs, Semantics Must Hold

In HTTP/1.1, the three fields appear as text lines:

~~~http
GET /account HTTP/1.1
Host: shop.example
Authorization: Bearer REDACTED_TOKEN
Cookie: theme=dark

~~~

In HTTP/2 or HTTP/3, a logical field block may be displayed by tools as:

~~~text
:method: GET
:scheme: https
:authority: shop.example
:path: /account
authorization: Bearer REDACTED_TOKEN
cookie: theme=dark
~~~

- HTTP/2/3 field names are transmitted in **lowercase**; `authorization` and `cookie` still carry their respective request-field semantics.
- `:method`, `:scheme`, `:authority`, and `:path` are protocol pseudo-headers, not cookie/authentication fields.
- `Set-Cookie` in responses can still appear **multiple times**; value boundaries must be preserved without applying comma-list rules.
- HTTP/2 allows the special `cookie` splitting noted earlier; version-translating gateways must join with `; ` when needed.
- HTTP/1.1 connection-specific fields like `Connection` must not be copied as-is into HTTP/2/3; this does not make `Authorization` or `Cookie` connection-specific.

### 11.1. Ordering and Repeated Fields

The following lines **do not represent two different kinds of `Set-Cookie`**:

~~~http
Set-Cookie: sid=REDACTED; Path=/
set-cookie: theme=dark; Path=/
~~~

HTTP field names are case-insensitive. Yet parsers/HTTP libraries must keep each `Set-Cookie` value separate because its syntax is not a comma-separated list. Meanwhile, `Cookie` has its own syntax and typically consists of multiple pairs separated by `; `.

## 12. Java 11+: Distinguishing Authorization, Cookie, and Set-Cookie Reading

The example below constructs requests/headers **in memory only**, sending no tokens to a real server:

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpHeaders;
import java.net.http.HttpRequest;
import java.util.List;
import java.util.Map;

public class AuthCookieFieldsDemo {
    public static void main(String[] args) {
        // Token in request header, explicitly attached by the application.
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example/account"))
            .header("Authorization", "Bearer REDACTED_TOKEN")
            .header("Accept", "application/json")
            .GET()
            .build();

        System.out.println(request.headers()
            .firstValue("authorization").isPresent());

        // CookieManager illustrates Java HTTP client's cookie jar mechanism.
        // This is in-process memory, not a browser cookie store.
        CookieManager jar = new CookieManager(
            null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
        HttpClient client = HttpClient.newBuilder()
            .cookieHandler(jar)
            .build();
        // client.send() is not called; no network request is made.

        // Server can send multiple separate Set-Cookie headers.
        HttpHeaders responseHeaders = HttpHeaders.of(
            Map.of(
                "Set-Cookie", List.of(
                    "sid=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax",
                    "theme=dark; Path=/; SameSite=Lax"),
                "Cache-Control", List.of("private, no-store")
            ),
            (name, value) -> true
        );

        // Retrieve all Set-Cookie values; do not use firstValue or join with commas.
        List<String> setCookies = responseHeaders.allValues("set-cookie");
        for (String value : setCookies) {
            System.out.println("Set-Cookie: " + value);
        }
        System.out.println("Number of Set-Cookie values: " + setCookies.size());
    }
}
~~~

Points to note:

1. `HttpRequest.header("Authorization", ...)` is a **request credential**. Never hard-code real tokens in source code or logs; use appropriate secret provisioning/storage mechanisms.
2. `CookieManager` manages cookies when wired into `HttpClient`, yet **Java library cookie policies and security-attribute support do not automatically match modern browsers**. Never assume `SameSite` or third-party cookie policies are enforced identically.
3. `responseHeaders.allValues("set-cookie")` preserves **multiple values**. Using `firstValue` can drop cookies; using `String.join(", ", ...)` can corrupt them.
4. `HttpHeaders.of` in the example **does not store cookies automatically**. Only when calling `client.send()` in reality does the cookie jar process `Set-Cookie` from matching responses and select cookies for subsequent requests per client policy.
5. Even though the HTTP library handles case-insensitive field names, the server must still enforce **credential verification, CSRF protection, and authorization** at the proper layers.

### 12.1. Java HTTP Client and Redirects

When enabling automatic redirects, consider **credential scope**, scheme/host changes, and whether the library resends headers per its policy. Never assume a Bearer token intended for `api.example` is safe to forward to `other.example`. With a cookie jar, cookies are selected per scope rules; with manually added Bearer headers, enforce strict endpoint/audience policies.

This example runs no redirects, sends no network requests, and creates no real cookies. The goal is separating **HTTP client responsibilities** from **server authentication responsibilities**.

## 13. Quick Debugging of Authentication and Session Issues

| Symptom | Related Headers/Status | Possible Causes | How to Check |
|---|---|---|---|
| API call gets `401` | `Authorization`, `WWW-Authenticate` | Missing token, wrong/expired token, wrong scheme or audience | Check challenge and server verification outcome without logging raw tokens |
| Logged in yet getting `403` | Credentials and endpoint policy | Identity verified yet lacks resource permissions | Check authorization by principal/tenant |
| Browser fails to store cookie after login | `Set-Cookie`, `Domain`, `Secure`, `SameSite`, CORS credentials | Wrong scope, Secure conditions unmet, cookie blocked | Check DevTools cookie issues and fetch policy |
| Cookie stored yet not sent | Subsequent request `Cookie`, new URL | Domain/Path/SameSite/Secure/expiry/third-party policy | Compare host, path, scheme, request type, expiration |
| Only one of two cookies remains | Multiple `Set-Cookie` | Proxy/framework comma-merged or API read only first value | Read raw headers at each hop; use multi-value API |
| Logged out yet account still works | Deletion `Set-Cookie`, server session store | Deleted wrong scope or session not revoked | Check Path/Domain and server-side invalidation |
| API returns 200 belonging to another user | `Cookie`/`Authorization`, `Cache-Control`, `Vary` | Shared cache mistakenly stored personalized response | Check cache policy, cache key, and identity |
| Browser vulnerable to CSRF on state-changing endpoint | Auto-sent `Cookie`, `SameSite`, `Origin`, CSRF token | Relying solely on session cookie to authorize action | Check token/Origin/method and CSRF defenses |
| Set `HttpOnly` yet unauthorized actions still happen | `Set-Cookie` and client-side code | XSS can trigger requests without reading the cookie | Fix XSS, enforce CSP, check authorization and CSRF |
| `407` on corporate network | `Proxy-Authenticate`/`Proxy-Authorization` | Proxy demands credentials separate from origin | Distinguish proxy configuration from origin auth |
| Redirect loses login | `Location`, `Cookie`, `Authorization` | Scheme/host/path changed or credentials not forwarded | Compare old and new URIs, cookie scope, redirect policy |

### 13.1. Investigation Order to Follow

1. **Read URL, method, and status**: `401`, `403`, `407`, `302`, or `200`? What is the actual target host?
2. **Check direction**: evaluate `Authorization`/`Cookie` on requests; evaluate `Set-Cookie` on responses.
3. **Identify who manages credentials**: browser cookie jar, HTTP client library, app explicitly attaching Bearer, or authenticating proxy?
4. **Cross-check cookie scope and attributes**: Domain/Path/Secure/HttpOnly/SameSite/Max-Age/Expires; is the request same-site or cross-site?
5. **Inspect server application**: is the session/token valid, unexpired, matching tenant/scope/role, and CSRF-protected?
6. **Check cache, CORS, proxies, and redirects**: did any layer alter host, cookies, `Set-Cookie`, or policies?
7. **Mask sensitive info in logs**: never paste real tokens, session IDs, or auth codes into incident reports.

## 14. Exercises with Solutions

### Exercise A — Who Creates and Who Sends Cookies?

Response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=REDACTED; Secure; HttpOnly; Path=/
Content-Length: 0

~~~

**Question:** Did the server send `Cookie` to the client or `Set-Cookie`?

**Solution:** The server sent **`Set-Cookie`** in the response to propose that the user agent store the cookie. On a later request, the browser may send **`Cookie: sid=REDACTED`** if URL and cookie policies match. The server does not “send `Cookie`” as a response field in this standard flow.

### Exercise B — Authorization Instead of Cookie?

~~~http
GET /data HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

**Question:** Must the request also include `Cookie` to be authenticated?

**Solution:** No. If the endpoint accepts and validates Bearer tokens, the request can be processed without cookies. Which mechanism is used depends on the API's contract and policy.

### Exercise C — Two Cookies from Response

~~~http
Set-Cookie: sid=REDACTED; Secure; HttpOnly
Set-Cookie: theme=dark; Path=/
~~~

**Question:** Can these be merged into one `Set-Cookie` using a comma?

**Solution:** No. **Two separate field lines** must be preserved. `Set-Cookie` is not an ordinary comma-list field; the `Expires` attribute can even contain commas inside date values.

### Exercise D — Does Request Cookie Carry HttpOnly?

~~~http
Cookie: sid=REDACTED
~~~

**Question:** Why is `HttpOnly` not visible in the request?

**Solution:** `HttpOnly` is an attribute from `Set-Cookie` used by the user agent when managing cookies. The `Cookie` request field sends only selected name–value pairs; it does not resend this attribute.

### Exercise E — Cross-Site and SameSite

A session cookie is created with `SameSite=Strict`. A page on an unrelated site initiates a request to the server holding that cookie.

**Question:** Is the browser guaranteed to send the cookie?

**Solution:** No. `SameSite=Strict` restricts sending cookies in cross-site contexts per user-agent rules. You must analyze site context, URL, Secure, Domain/Path, and other policies rather than looking only at `credentials: "include"`.

### Exercise F — Does HttpOnly Prevent CSRF?

~~~http
Set-Cookie: sid=REDACTED; HttpOnly; Secure; SameSite=Lax; Path=/
~~~

**Question:** Can CSRF protection be removed completely because `HttpOnly` is set?

**Solution:** No. `HttpOnly` limits JS from reading the cookie, yet the browser still attaches the cookie automatically on matching requests. `SameSite=Lax` mitigates certain CSRF vectors, not all CSRF mechanisms; the server still needs method, token, and request-origin checks where appropriate.

### Exercise G — Session Remains Valid After Clearing Cookie

The server returns `Set-Cookie: sid=; Max-Age=0; Path=/`, yet the old session token is still accepted by the server.

**Question:** Has the session been terminated safely?

**Solution:** Not yet. The session must be revoked/invalidated server-side and the cookie cleared with the exact matching scope. Deleting the client-side cookie is insufficient if the credentials remain valid at the backend.

### Exercise H — `401` or `407`?

**Scenario 1:** Origin API returns `401` with `WWW-Authenticate: Bearer ...`.

**Scenario 2:** Forward proxy returns `407` with `Proxy-Authenticate: Basic ...`.

**Solution:** Scenario 1 involves `Authorization` with the origin. Scenario 2 involves `Proxy-Authorization` with the proxy. Never mistakenly send proxy credentials to the target server.

### Exercise I — Caching Account Data

A `GET /account` endpoint returns personal data based on the `sid` cookie. A reverse proxy caches the response publicly without distinguishing users.

**Question:** Is simply adding `Vary: Cookie` completely safe?

**Solution:** No. For sensitive personal data, appropriate cache policies like `private`/`no-store`, origin authentication/authorization, and proper cache-key design are required. `Vary: Cookie` does not replace these mechanisms.

### Exercise J — Cookie over HTTP/2

~~~text
cookie: sid=REDACTED
cookie: theme=dark
~~~

**Question:** When translating to an HTTP/1.1 request, can the two values be joined with `, `?

**Solution:** No. Under HTTP/2's `Cookie` exception, join with `; ` per protocol rules to yield `Cookie: sid=REDACTED; theme=dark`. Do not confuse this with response `Set-Cookie`.

### Exercise K — Bearer Token and Redirect

A client calls `https://api.example/profile` with a Bearer token and receives `302 Location: https://other.example/profile`.

**Question:** Should the token automatically be copied to the new origin?

**Solution:** No. Inspect the new origin, token audience/scope, and redirect policy. Never forward sensitive credentials to an untrusted target merely because `Location` appeared.

### Exercise L — Must JWT Always Be in Authorization?

One application stores a JWT in a `sid` cookie; another sends an opaque token in `Authorization: Bearer ...`.

**Question:** Which flow is “proper HTTP”?

**Solution:** Both can be valid if designed and implemented securely. JWT is a **token format**, Bearer is a **token usage scheme**, and cookies are a **storage/transport mechanism across requests and responses**. Do not conflate these three concepts.

## 15. Summary and Reference Materials

| Question | Key Answer |
|---|---|
| Which field sends credentials for a resource? | `Authorization`, when the endpoint uses HTTP authentication |
| Which field proposes storing/updating a cookie in browsers? | `Set-Cookie` on a **response** |
| Which field sends selected cookies from the browser? | `Cookie` on a **request** |
| Can multiple Set-Cookie headers be joined with commas? | **No**, keep each value separate |
| Does `HttpOnly` stop cookies from being sent in requests? | No, it restricts access from certain client-side APIs |
| Does `SameSite` replace CSRF protection? | No, defense-in-depth is needed |
| Does Authorization mean a response can never be cached? | Not unconditionally; shared caches are constrained by HTTP Caching rules |
| Are cookie sessions and JWTs the same concept? | No: cookie is a mechanism, session is a state model, JWT is a token format |

**Mental model to remember:** `Authorization` is *credentials sent by the client in a request*; `Set-Cookie` is an *instruction from the server in a response*; `Cookie` is *cookie-pairs sent back by the client when matching*. All three can participate in one login system, yet none replaces **authentication**, **authorization**, **session protection**, **CSRF controls**, **TLS security**, and **cache management**.

### Standards to Consult During Implementation

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): `Authorization`, `WWW-Authenticate`, `401`, `403`, `407`, request/response fields, and status semantics.
- [RFC 9110 — Section 11: HTTP Authentication](https://www.rfc-editor.org/rfc/rfc9110.html#section-11): authentication challenges and credentials.
- [RFC 7617 — The Basic HTTP Authentication Scheme](https://www.rfc-editor.org/rfc/rfc7617.html): representation and limits of Basic.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer tokens in HTTP and security considerations.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): `Cookie`, `Set-Cookie`, Domain, Path, Secure, HttpOnly, Expires, and Max-Age. For modern browser implementations, consult updates on `SameSite`, cookie prefixes, and user-agent policies.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Authorization`, shared caches, `Cache-Control`, and `Vary`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): field blocks, field-name rules, version translation, and `Cookie` exceptions.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie), [MDN — Request credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials): explanations of browser behavior, cookie attributes, and fetch.
