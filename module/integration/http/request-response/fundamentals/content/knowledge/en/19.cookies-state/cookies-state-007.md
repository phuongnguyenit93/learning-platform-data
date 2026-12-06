# HttpOnly and Restricting Access from Browser Code

Web applications often use a cookie carrying a **session identifier (SID)** to identify a logged-in session. If JavaScript running on the page can read the SID, an XSS vulnerability can let that value be extracted and reused elsewhere. The **`HttpOnly`** attribute in a `Set-Cookie` response reduces that risk: the browser is instructed **not to expose this cookie to cookie-access APIs used by page code**, typically `document.cookie`.

However, **HttpOnly does not mean the browser stops sending the cookie in HTTP requests**. When the user triggers an eligible request, the browser can still attach `Cookie: __Host-sid=...`, even when the request originates from `fetch()` or `XMLHttpRequest`. That is how the backend continues recognizing the user without frontend JavaScript needing to know the SID.

For example, when the server successfully handles login:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

When the browser requests the account page over HTTPS, the request may carry:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-random-session-id

```

On the same page, running `document.cookie` **must not return this `__Host-sid`**, yet the browser can still send it over the network. The server must verify the SID against a session store or token validator, then verify the caller has permission to access the resource. **No way of writing `HttpOnly` automatically turns a cookie into a valid credential, encrypts the cookie on disk, or fixes an XSS bug.**

This lesson belongs to the **Cookies and State** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Following the module scope, we examine the full HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; while analyzing caching, redirects, content negotiation, and transport errors. The specific focus here is **which types of access HttpOnly blocks from code running in the browser, which types it does not block, and how to combine it with other security mechanisms**.

After learning this lesson, you will be able to:

1. Distinguish `Set-Cookie: ...; HttpOnly` in **responses** from `Cookie: name=value` in **requests**.
2. Explain why `document.cookie` and page-side cookie APIs hide HttpOnly cookies while the browser still sends them on eligible HTTP requests.
3. Distinguish **HttpOnly, Secure, SameSite, Domain, Path, Max-Age/Expires, `__Host-` prefix**, and CORS/Fetch credentials policies.
4. Recognize HttpOnly's protection boundary against XSS: **restricts direct SID reading**, without automatically stopping malicious scripts from making requests or reading same-origin responses.
5. Design login/logout flows with server-issued cookies, rotation/revocation, and backend permission checks.
6. Handle SPAs calling cross-origin APIs, CORS, redirects/SSO, proxies/caches, and third-party cookie policies.
7. Practice inspecting cookies in DevTools, cURL, Java 11+ `HttpClient`, and Jakarta Servlet.
8. Diagnose bugs like "cookie missing in JavaScript," "cookie omitted from fetch," `401`/`403`, or transport issues without conflating causes.

## 1. HttpOnly is a cookie attribute on Set-Cookie

The server sends:

```http
Set-Cookie: sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

In this string:

| Part | Role |
|---|---|
| `sid=opaque-id` | The cookie's **name=value** pair |
| `Path=/` | Eligible request path scope |
| `Secure` | Restricts sending over channels the user agent deems secure |
| **`HttpOnly`** | Asks user agent not to reveal the cookie via non-HTTP cookie APIs from page code |
| `SameSite=Lax` | Restricts by the request's site context |

`HttpOnly` is a **flag**: standard syntax uses **`HttpOnly`**, not a JSON boolean field. For instance, `HttpOnly=false` **is not a standard way to disable the flag**; some parsers still treat the attribute's presence as HttpOnly. To create a non-HttpOnly cookie, the server omits the attribute from Set-Cookie—yet **never do that for session credentials merely because the frontend wants to read them**.

### 1.1. HttpOnly does not appear in request Cookie

Request:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: sid=opaque-id

```

Browsers **do not send `HttpOnly`, `Secure`, `Path`, `Domain`, or `SameSite`** as attributes in the request Cookie header. That metadata is evaluated in the cookie jar before constructing the request.

A server seeing `Cookie: sid=opaque-id` **cannot tell from that header alone whether the cookie had HttpOnly**. It must verify the SID using server logic and cookie settings managed by the application itself.

### 1.2. Do not fold multiple Set-Cookie fields

Correct:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax
```

Do not use:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; HttpOnly, locale=vi; Path=/
```

`Set-Cookie` is not a list header that can be folded arbitrarily with commas. The `Expires=Wed, 09 Jun 2027 10:18:14 GMT` attribute even contains a comma in the date.

## 2. Browser cookie jar and the scope of "browser code"

To understand HttpOnly, separate three roles:

- **User agent/browser cookie jar**: stores name/value along with Domain, Path, expiry, Secure, HttpOnly, SameSite, and related metadata.
- **Page-side JavaScript code**: runs within the origin context, able to read **non-HttpOnly** cookies via permitted APIs, yet barred from reading HttpOnly cookies through standard cookie APIs.
- **HTTP network stack/server**: the browser selects eligible cookies for requests; the server receives `Cookie` and verifies credentials.

```mermaid
flowchart TD
    S["Response Set-Cookie: sid=...; HttpOnly"] --> J["Browser cookie jar"]
    J --> R{"Script cookie-access API?"}
    R -->|"document.cookie / Cookie Store API"| X["Do not expose HttpOnly sid"]
    J --> Q{"Eligible HTTP request?"}
    Q -->|Yes| H["Send Cookie: sid=... to server"]
    Q -->|No| N["Do not send cookie"]
    H --> V["Server verifies SID and permissions"]
```

**HttpOnly restricts reading/writing cookies from non-HTTP APIs, not stopping the user agent from using cookies in HTTP requests.** When `fetch("/account")` is called from a same-origin script, the browser can still attach the HttpOnly session cookie according to credentials mode and other policies.

### 2.1. Where does "browser code" run?

In this lesson, "browser code" primarily means JavaScript running in a **document/window/worker** using web platform APIs such as `document.cookie` or the Cookie Store API where supported. HttpOnly **is not an absolute secret-protection mechanism against all software on the machine**:

- The user's **DevTools** can display cookie details for debugging (protect screens/logs).
- **Browser extensions with appropriate permissions**, testing tools, or malware on the device can have capabilities beyond page scripts.
- **Servers, CDNs, or reverse proxies receiving HTTP requests** can see the Cookie header once TLS terminates at their endpoints.
- **Non-browser clients**, such as cURL or Java programs, do not necessarily enforce browser-style HttpOnly rules.

Never describe HttpOnly as "nobody can ever view the cookie" or "encrypted inside the browser."

## 3. document.cookie: sees only script-accessible cookies

Suppose the browser stores two cookies on the same host/path:

```http
Set-Cookie: theme=dark; Path=/; Secure; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

JavaScript on an eligible page can run:

```javascript
console.log(document.cookie);
// Can see "theme=dark"
// Must NOT see "__Host-sid=opaque-id" due to HttpOnly.
```

Points to remember:

1. `document.cookie` normally returns **a string of name=value pairs** visible to the script, not an object with Domain/Path/expiry.
2. If multiple non-HttpOnly cookies share the scope, the string may contain multiple pairs; never rely on order for authentication.
3. A script **not seeing an HttpOnly cookie** does not mean the browser failed to store it.
4. Results also depend on **document host/path, sandboxing, browser privacy policies, and permissions**; there is no rule that `document.cookie` always sees every non-HttpOnly cookie across a domain.
5. `document.cookie` is a **synchronous** API; repeated reads/writes carry overhead and should not be abused in large apps.

### 3.1. document.cookie is not a debugging tool for session cookies

A very common mistake is:

```javascript
const hasSession = document.cookie.includes("sid=");
if (!hasSession) {
  console.log("Not logged in");
}
```

This logic breaks for **HttpOnly** session cookies: the frontend cannot see the SID even when the user is authenticated. Moreover, merely having a `sid=...` string does not prove the server session is valid.

**Better design:** the frontend calls an authenticated endpoint like `GET /api/me`; the backend verifies the session and returns `200` with minimal data or `401` if login is needed. The frontend gets **application state from a verified response**, rather than reading the credential directly.

### 3.2. Non-HttpOnly cookie values are still untrusted

For example, `theme=dark` or `locale=vi` can be viewed/edited by JavaScript where appropriate. The backend must still validate data and never use `Cookie: role=admin` to grant permissions. HttpOnly is a confidentiality guard for credentials, not a type-safety system or trust model for all cookies.

## 4. JavaScript can set non-HttpOnly cookies, cannot create HttpOnly via document.cookie

A non-sensitive preference can be set by script:

```javascript
document.cookie = "theme=dark; Path=/; Secure; SameSite=Lax";
console.log(document.cookie);
```

However, the following **is not a reliable way to create an HttpOnly cookie**:

```javascript
document.cookie =
  "__Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax";
```

Compliant browsers do not let non-HTTP script APIs **set the HttpOnly attribute**. Depending on rules and other attributes, the operation may be ignored or fail to create the intended cookie. **Never use `document.cookie` to issue login SIDs or try bypassing HttpOnly.**

### 4.1. To get HttpOnly: have the server emit Set-Cookie

Example after the backend verifies login credentials:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-sid=random-session-reference; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Type: application/json

{"authenticated":true}
```

The frontend can read the body `{"authenticated":true}` and update the UI **without needing to know the SID value**. The backend returns the appropriate status, though the frontend must still handle session loss or lost permissions on later requests.

### 4.2. Scripts also cannot arbitrarily delete HttpOnly cookies via cookie APIs

Running `document.cookie = "sid=; Max-Age=0; Path=/"` **must not be treated as a reliable logout mechanism for an HttpOnly SID**. Under cookie store rules, non-HTTP APIs are restricted from modifying existing HttpOnly cookies. The right way is calling a logout endpoint; the server revokes the session and emits an **expiring Set-Cookie** with the matching scope.

A script might create **another cookie with the same name at a different Path/Domain** if policy permits, creating ambiguity; hence the backend must never rely on pair order to choose an SID.

## 5. Can Cookie Store API and Service Workers bypass HttpOnly?

Some browsers support the **Cookie Store API** with asynchronous methods like `cookieStore.get()` or `cookieStore.getAll()` in permitted contexts. This API is not a "shortcut" to read HttpOnly credentials:

```javascript
// Illustrates browsers supporting the Cookie Store API.
if ("cookieStore" in self) {
  const c = await cookieStore.get("theme");
  console.log(c?.value); // Preference may be readable.

  const sid = await cookieStore.get("__Host-sid");
  console.log(sid); // Does not reveal HttpOnly cookies.
}
```

Important properties:

- The Cookie Store API still honors **HttpOnly** and origin/scope restrictions.
- Support and API availability vary across browsers/versions and security contexts; never use the code above to make assumptions across all browsers.
- **Service Workers** are not automatically permitted to read HttpOnly cookies via cookie APIs just because they intercept fetches.
- Workers can initiate HTTP requests; browsers can still attach HttpOnly cookies according to fetch credentials/URL policies.
- A script/worker running in the origin can read responses from same-origin endpoints per the web security model; **HttpOnly does not itself stop access to data via authorized APIs**.

### 5.1. API checks should use capability detection

Do not assume `cookieStore` exists on every browser. The standard goal of a session app remains **having the backend own the SID and expose an authenticated-status API**, instead of relying on frontend cookie reads.

## 6. HttpOnly still travels with eligible fetch and XMLHttpRequest calls

A page at `https://app.example.com` can call:

```javascript
const response = await fetch("/api/me", {
  method: "GET",
  credentials: "same-origin",
  headers: { Accept: "application/json" }
});

if (response.status === 401) {
  // Redirect to login or refresh auth state per contract.
} else if (response.ok) {
  const me = await response.json();
  console.log(me.displayName);
}
```

If cookie host/path/scheme/site/policies all match, the browser **can send the HttpOnly cookie** in the request:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=opaque-id

```

`HttpOnly` does not block sending requests with this cookie. It only blocks scripts from **reading the SID directly from the cookie store**.

### 6.1. What do Fetch credentials modes mean?

| `fetch` Mode | Practical Meaning |
|---|---|
| `credentials: "same-origin"` | Typical default: credentials for same-origin requests |
| `credentials: "include"` | Considers credentials in cross-origin requests too |
| `credentials: "omit"` | Does not send credentials per mode; ignores response credentials per matching rules |

When a frontend calls another origin, such as `https://api.example.com`, the default `same-origin` mode can cause the cookie **to be omitted** even though it exists and is HttpOnly. Setting `credentials: "include"` tells the browser to **still check** Domain/Path, Secure, SameSite, expiry, partitioning, and third-party policies—skipping none of those conditions.

### 6.2. XMLHttpRequest

With `XMLHttpRequest`, same-origin requests can carry eligible cookies. For cross-origin XHR, you normally must set `xhr.withCredentials = true` **before sending** and the server must configure appropriate CORS headers.

`HttpOnly` does not distinguish requests triggered by button clicks from those initiated by fetch/XHR if they share the same credential-sending conditions.

## 7. Set-Cookie is a forbidden response-header name in browser Fetch

A frontend developer might try:

```javascript
const response = await fetch("/api/me", {
  credentials: "same-origin"
});

console.log(response.headers.get("Set-Cookie"));
// In browser Fetch, typically null.
```

`Set-Cookie` is **filtered out of `Response.headers` exposed to frontend scripts** per Fetch. This protection applies independently of whether the cookie has HttpOnly.

**Very important:** `null` **does not prove the response lacked Set-Cookie or the browser ignored the cookie**. The browser can receive Set-Cookie, update its cookie jar, and send the cookie on the next request without JS ever reading that response header.

### 7.1. Two distinct restrictions

| Restriction | What Cannot Be Read Directly by Script |
|---|---|
| **HttpOnly cookie flag** | **Cookie value** via `document.cookie`/Cookie Store API |
| **Fetch forbidden response-header name** | **Response Set-Cookie header** via `Response.headers.get`, even for non-HttpOnly cookies |

Do not mistake `HttpOnly` as the sole reason `response.headers.get("Set-Cookie")` returns null. It is filtered because of **the response header name**.

### 7.2. Do not manually set the Cookie request header in browser Fetch

In browsers, `Cookie` is a forbidden request-header name managed by the user agent. Ordinary frontend code cannot reliably do:

```javascript
// Not a valid way to send session cookies via browser Fetch:
fetch("/api/me", {
  headers: { Cookie: "__Host-sid=opaque-id" }
});
```

The right approach is letting the cookie jar and `credentials` mode manage the Cookie header, while the server keeps credentials in HttpOnly cookies where appropriate.

## 8. Illustrating the full login lifecycle with HttpOnly

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser (JS + cookie jar)
    participant A as Backend app.example.com
    participant D as Session store
    U->>B: Enter login credentials
    B->>A: POST /login with credentials
    A->>D: Authenticate and generate random SID
    D-->>A: Active session
    A-->>B: 303 Set-Cookie: sid=...; HttpOnly; Secure
    Note over B: JS cannot read SID via document.cookie
    B->>A: GET /account + Cookie sid if eligible
    A->>D: Look up SID + verify permissions
    D-->>A: Identity and session state
    A-->>B: 200 Account page
    B->>A: fetch GET /api/me + Cookie sid
    A->>D: Validate SID and permissions
    A-->>B: 200 JSON profile
    Note over B: JS reads authorized JSON, never reads SID directly
```

In this model, the backend should:

1. Generate unpredictable SIDs using a cryptographic random generator.
2. Emit Set-Cookie with `HttpOnly`, `Secure`, `SameSite`, and tight scope.
3. Rotate/regenerate the SID after login or privilege transitions.
4. Enforce idle/absolute timeouts and revocation/logout.
5. Verify SID and authorization on every protected request.
6. Never log Cookie/Set-Cookie values containing credentials.
7. Never expose a JSON endpoint that echoes the SID back "for frontend convenience"; doing so defeats restricting token exposure.

## 9. HttpOnly helps with XSS, yet does not cure XSS

A **Cross-Site Scripting (XSS)** vulnerability lets untrusted code execute in the application's origin. If the SID sits in a **non-HttpOnly** cookie, malicious scripts can try reading it via `document.cookie` and exfiltrating it.

When the cookie has HttpOnly, direct SID reading via script cookie APIs is blocked by browser policy. This is **damage mitigation** for certain attack paths, not eliminating the XSS flaw.

### 9.1. XSS can still exploit ambient credentials

If malicious script runs in the same origin:

- It can call `fetch("/api/me")` or a state-changing endpoint.
- The browser will automatically attach the HttpOnly SID to the request.
- The script can read the **response body** of same-origin APIs if the web security model permits.
- It can manipulate the DOM, read displayed data, submit forged requests, and corrupt business workflows.

**HttpOnly stops direct SID theft along one path, not "session riding" through APIs invoked by the browser on the user's behalf.**

### 9.2. XSS can steal sensitive data without needing the SID

For example, suppose the app has an API:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"userId":"u42","email":"demo@example.com"}
```

If XSS runs in the origin and the API allows the caller to read responses, the script can read the JSON payload. HttpOnly does not protect API response payloads. You still need **context-aware output encoding, sanitization, CSP, DOM-injection prevention, and access controls**.

### 9.3. HttpOnly does not eliminate browser extensions or malware

An extension with privileged cookie permissions, host malware, or a compromised server has other access paths; never turn HttpOnly into a promise of "unstealable sessions." Combine short-lived credentials, rotation/revocation, HTTPS, and anomaly monitoring.

## 10. HttpOnly does not prevent CSRF or verify user intent

**Cross-Site Request Forgery (CSRF)** relies on the browser automatically attaching stored credentials when a matching request occurs. The attacker **does not need to know the SID**. Hence HttpOnly **is not a CSRF token**.

Defense layers:

- Keep safe methods like **GET/HEAD** free of user-initiated write operations.
- Use **CSRF tokens** or equivalent controls per threat model when using cookie-based authentication.
- Choose `SameSite=Lax`/`Strict`/`None` appropriately per flow; never treat SameSite as a complete CSRF defense.
- Validate `Origin`/`Referer` and Fetch Metadata headers (`Sec-Fetch-Site`, etc.) when appropriate.
- Verify authorization for every resource and operation.
- Prevent XSS, because same-origin script execution bypasses many origin-based CSRF defenses.

### 10.1. GET must never cancel an order just because the cookie is HttpOnly

Anti-pattern:

```http
GET /orders/42/cancel HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

If this GET actually cancels the order, it violates GET's **safe semantics**. Some top-level cross-site navigations can carry `SameSite=Lax` cookies. HttpOnly does not verify whether the user intentionally triggered the request.

### 10.2. CORS does not replace CSRF

CORS mainly governs whether code in one origin can read responses / issue certain cross-origin requests under Fetch. It **is not a user authorization system** and does not eliminate all ways to trigger cross-site requests. Cookie-authenticated operations still need CSRF/authz controls.


## 11. HttpOnly, Secure, SameSite, and other attributes are independent axes

Common session cookie setup:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Each attribute answers a different question:

| Mechanism / Attribute | Main Question | Does Not Solve Automatically |
|---|---|---|
| **`HttpOnly`** | Can page scripts read the cookie via cookie APIs? | Does not block scripts from sending requests or reading same-origin responses |
| **`Secure`** | Does the user agent send the cookie over insecure connections? | Does not restrict JavaScript if HttpOnly is missing |
| **`SameSite=Strict`** | Strictly limit cookie by site context? | Does not authenticate user or replace CSRF tokens |
| **`SameSite=Lax`** | Allow certain top-level cross-site navigations? | Does not stop all cross-site GETs |
| **`SameSite=None; Secure`** | Consider sending in cross-site contexts? | Browser privacy/third-party policies can still block |
| **`Domain`/host-only** | Which hosts are eligible to receive the cookie? | Does not replace trust/authorization |
| **`Path`** | Which request paths match? | Not a security boundary between endpoints |
| **`Max-Age`/`Expires`** | How long does the cookie stay in the jar? | Does not replace backend session timeout/revocation |
| **`Partitioned`** | Does cookie add a top-level site partition key? | Does not bypass Domain/Path or CORS |
| **`__Host-` prefix** | Require Secure, Path=/, and no Domain? | Does not require HttpOnly if name only uses `__Host-` |
| **HTTPS/TLS** | Are bytes encrypted / endpoint authenticated? | Does not automatically enforce HttpOnly cookies or permissions |
| **CORS/Fetch credentials** | How does browser handle cross-origin credentials/responses? | Does not automatically move a host-only cookie to another host |

### 11.1. A Secure cookie without HttpOnly

```http
Set-Cookie: auth=opaque-id; Path=/; Secure; SameSite=Lax
```

This cookie is withheld over ordinary insecure HTTP, **yet same-scope JavaScript can still read it** because HttpOnly is missing. `Secure` does not replace `HttpOnly`.

### 11.2. An HttpOnly cookie without Secure

```http
Set-Cookie: sid=opaque-id; Path=/; HttpOnly; SameSite=Lax
```

Scripts cannot read it via `document.cookie`, yet the cookie can be sent over plain HTTP if browser/policy allows. For production SIDs, **combine Secure and HTTPS**.

### 11.3. HttpOnly does not make a cookie "private to same-site"

A `Domain=example.com; HttpOnly` cookie can be sent to multiple subdomains matching domain and path even though JavaScript cannot read it. Whether a docs/status server receives the SID does not depend on JavaScript readability; avoid broadening Domain unnecessarily for credentials.

## 12. Cookie prefixes and extra requirements for HttpOnly

A session cookie should generally use:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

In browsers supporting prefix rules:

- **`__Secure-`**: cookie must be set from a secure context with `Secure`.
- **`__Host-`**: cookie must be set from a secure context, have `Secure`, have `Path=/`, and **have no `Domain`**, preserving host-only scope.
- The **`__Host-` name alone does not enforce HttpOnly**; add `HttpOnly` when the cookie holds an SID that scripts should not read.

Wrong for `__Host-`:

```http
Set-Cookie: __Host-sid=opaque-id; Domain=example.com; Path=/; Secure
Set-Cookie: __Host-sid=opaque-id; Path=/admin; Secure
Set-Cookie: __Host-sid=opaque-id; Path=/; HttpOnly
```

### 12.1. HttpOnly-related prefixes in some newer browsers

Some browsers/implementations support prefixes such as **`__Http-`** and **`__Host-Http-`**, requiring **Secure + HttpOnly**, and for `__Host-Http-` also requiring host-only/Path=/. The intent is restricting spoofing cookies via a JavaScript-only API.

Example in supporting implementations:

```http
Set-Cookie: __Http-token=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: __Host-Http-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

**Compatibility note:** support for these extended prefixes varies across browsers/versions and HTTP clients, so never rely on them as the sole security control or assume every browser rejects malformed prefixes. `Secure`, `HttpOnly`, scope, and session validation must still be enforced independently.

### 12.2. Prefixes do not prove authorization

Even for a cookie named `__Host-Http-sid`, the server still receives a `name=value` pair in the request. Non-browser callers can craft that header themselves; the backend must validate the session/token and authorization. **Prefixes are not MACs/cryptographic signatures over the cookie value.**

## 13. Domain, Path, port, and HttpOnly: sending scope does not change

Suppose a response from `https://app.example.com/login` sets:

```http
Set-Cookie: sid=opaque-id; Path=/account; Secure; HttpOnly; SameSite=Lax
```

This cookie is **host-only** (missing Domain) with Path `/account`. HttpOnly **does not change scope selection checks**:

| Request | Can Cookie Go Along? | Explanation |
|---|---|---|
| `https://app.example.com/account` | Yes | Host/path/secure match |
| `https://app.example.com/account/profile` | Yes | Path-match on slash boundary |
| `https://app.example.com/accounts` | No | `Path=/account` does not match `/accounts` |
| `https://app.example.com/cart` | No | Different path |
| `https://api.example.com/account` | No | Host-only host mismatch |
| `https://app.example.com:8443/account` | Possibly | Cookies do not split by port like origins |
| `http://app.example.com/account` | No over plain HTTP | Secure requires secure channel |

Assuming the cookie is unexpired and SameSite/partition/credentials policies permit. **SID missing from `document.cookie` is due to HttpOnly; SID missing from a request can be caused by any scope/policy check.**

### 13.1. Domain cookies remain HttpOnly yet are sent more broadly

```http
Set-Cookie: sid=opaque-shared; Domain=example.com; Path=/; Secure; HttpOnly
```

This cookie can be sent to `app.example.com`, `api.example.com`, and `docs.example.com` when eligible. Every server receiving the request can read the Cookie header; **HttpOnly only protects against cookie-reading scripts, not stopping servers from seeing the data**. For SIDs, this is a significant security trade-off.

### 13.2. Two cookies with the same name and different scopes

A browser may store multiple `sid` cookies under different Paths/Domains. An eligible request can contain:

```http
Cookie: sid=old-value; sid=new-value
```

Request Cookie **does not carry each pair's original Domain/Path**. A server picking "first pair always wins" or "last pair always wins" invites shadowing bugs. For SIDs, avoid duplicate names, manage migrations, and validate sessions consistently.

### 13.3. JavaScript and overwriting HttpOnly cookies

Non-HTTP APIs like `document.cookie` cannot directly overwrite an existing HttpOnly cookie sharing the same key per user agent rules. However, scripts being able to create **another cookie with the same name at a different scope** still poses ambiguity risks on the server. Never build security assuming "if the cookie name appears, it must be the original HttpOnly cookie."

## 14. Login, logout, session rotation: the backend owns the lifecycle

### 14.1. Login

A basic flow:

```http
POST /login HTTP/1.1
Host: app.example.com
Content-Type: application/json

{"username":"student","password":"demo-only"}
```

Hypothetical success response:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

The browser processes Set-Cookie on the 303 response per policy and can then GET `/account` with the SID. The frontend does not need to read the SID from `Response.headers` or `document.cookie`.

### 14.2. An SID only has value when verified by the server

The backend must:

1. Generate random SIDs with sufficient entropy, avoiding sequential/predictable session IDs.
2. Map the SID to identity, expiry, revocation status, and required session attributes.
3. Rotate/regenerate the SID when moving from anonymous to authenticated and on privilege elevation.
4. Enforce idle and absolute timeouts per policy; cookie lifetime can differ from server lifetime.
5. Check user/tenant/resource authorization on every protected operation.
6. Never let client-set `role=admin` cookies decide permissions.
7. Redact Cookie/Set-Cookie in access logs, tracing, and error reports.

### 14.3. Proper logout on both server and browser

A state-changing request:

```http
POST /logout HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

The backend revokes the SID and returns:

```http
HTTP/1.1 303 See Other
Location: /login
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store

```

**Never tell the frontend to run `document.cookie = "__Host-sid=; Max-Age=0"` to delete an HttpOnly SID.** Scripts lack authority to manipulate that cookie directly the way a server response does.

### 14.4. Deleting with exact scope and prefix

A `Path=/account` cookie might not be deleted if the server only emits a `Path=/` deletion; the same holds for Domain and related partition keys. `__Host-` must retain **Secure, Path=/, and no Domain** on the deletion Set-Cookie. Deleting the browser cookie **does not invalidate an exposed SID on another client**; server-side revocation handles that.

### 14.5. Session cookies do not equal server-side session TTL

If Set-Cookie lacks a valid `Max-Age`/`Expires`, it is a session cookie per browser policy; browsers can restore it via session restore. The backend must still enforce its own expiration. A `Max-Age=7 days` cookie does not ensure the user stays logged in for 7 days, and HttpOnly does not alter expiry.

## 15. SPA frontends and cross-origin APIs: HttpOnly still works

Suppose:

```text
Frontend: https://app.example.com
API:      https://api.example.com
```

The API handles login and sets an **API host-only cookie**:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-apiSid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
Cache-Control: no-store

{"authenticated":true}
```

If this response comes from `https://api.example.com/login`, cookie `__Host-apiSid` belongs to **api.example.com**, not the frontend host. The frontend can call:

```javascript
const response = await fetch("https://api.example.com/me", {
  method: "GET",
  credentials: "include",
  headers: { Accept: "application/json" }
});

if (response.status === 401) {
  // API did not recognize session or request lacked eligible credential.
} else if (response.ok) {
  const profile = await response.json();
  console.log(profile.displayName);
}
```

The browser can send the HttpOnly SID to the API per cookie policy **without letting the frontend read the SID**. Two HTTPS subdomains have different origins yet can share a site; `SameSite=Lax` can suit same-site requests. Never assume `SameSite=None` is mandatory for every cross-origin request.

### 15.1. CORS for credentialed responses

If frontend scripts need to read the API response, the API typically must return:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Never use `Access-Control-Allow-Origin: *` to let scripts read a **credentialed CORS response** under general rules. The API still must **verify the SID, check permissions, and defend against CSRF**; CORS does not replace those steps.

### 15.2. include does not bypass cookie scope or privacy policies

`credentials: "include"` only permits the browser to consider cross-origin credentials. The cookie still needs:

- To be unexpired and accepted in the cookie jar.
- Request host matching host-only/Domain; request path matching `Path`.
- Transport satisfying `Secure`.
- Site context satisfying `SameSite`.
- Permission from partition/third-party blocking/user preference rules.

If the frontend sets a host-only cookie from `app.example.com`, naming it `__Host-apiSid` **does not make it belong to `api.example.com`**. **The host issuing the response—not the cookie name—determines host-only scope.**

### 15.3. Preflight OPTIONS does not prove a session exists

A cross-origin PATCH with custom headers can trigger an `OPTIONS` preflight. A `204` preflight response only states capabilities/CORS policy; it does not prove the actual PATCH was sent, the SID is valid, or the user is authorized.

## 16. Redirects, BFF, and SSO without exposing SIDs to JavaScript

### 16.1. Backend for Frontend

A **BFF** at `app.example.com` can keep the HttpOnly host-only session cookie on the app host itself while calling internal APIs over an authenticated server-to-server channel. The browser calls only same-origin endpoints:

```mermaid
sequenceDiagram
    participant B as Browser + JS
    participant F as BFF app.example.com
    participant A as Backend API
    B->>F: GET /api/account + HttpOnly cookie auto-attached
    F->>F: Validate session and authorize
    F->>A: Server-to-server request
    A-->>F: Account representation
    F-->>B: 200 JSON response
    Note over B: JS reads JSON, never reads SID cookie
```

The benefit is **keeping session tokens out of browser JavaScript** and reducing CORS/credentialed cross-origin fetch complexity. The BFF still bears responsibility for CSRF/XSS defense, session management, caching, and authorization; it is an architectural pattern, not an HTTP requirement.

### 16.2. SSO across multiple subdomains

For identity provider `auth.example.com` and web app `app.example.com`:

1. User visits app; app redirects to auth when authentication is needed.
2. Auth uses `auth.example.com`'s own HttpOnly host-only cookie to recognize an IdP session.
3. After a standard verified flow such as OIDC authorization code with state/nonce/PKCE per design, app receives a verified authentication result.
4. App creates its **own HttpOnly host-only session** at `app.example.com`.
5. Other apps can create their own sessions after completing flows with the IdP.

An HttpOnly cookie of `auth.example.com` **does not automatically travel to `app.example.com`** merely because both hosts use HTTPS and are same-site. Sharing an SID via `Domain=example.com` without a threat model does not create secure SSO.

### 16.3. Redirect status codes and cookies

Set-Cookie can appear on `303` or other 3xx responses and be processed by the browser per policy. When following `Location`, cookies are **re-selected for the destination URL**; they do not automatically carry from the auth host to the app host.

| Status | Note |
|---|---|
| `301`/`302` | Legacy compatibility behavior regarding POST in some clients |
| `303 See Other` | Uses GET to view result resource after POST |
| `307 Temporary Redirect` | Preserves method when following |
| `308 Permanent Redirect` | Preserves method, permanent redirect |

Never let a client auto-follow a POST containing a password to an untrusted new host or HTTP downgrade. **HttpOnly does not protect a POST body from unsafe redirects.**

## 17. Proxies, CDNs, and logging: HttpOnly does not hide Cookies from receiving servers

An HTTPS request through a reverse proxy:

```mermaid
flowchart LR
    B["Browser + JS (cannot read HttpOnly SID)"] -->|"HTTPS Cookie: sid=..."| E["CDN / TLS Edge"]
    E -->|"Cookie header forwarded"| A["Backend App"]
    A --> D["Session Store"]
```

TLS protects the browser–edge connection. When TLS terminates at the edge, the proxy **can read `Cookie`** and forward it to the backend. Therefore:

- `HttpOnly` does not hide the SID from **legitimate servers or proxies** receiving the request.
- `Secure` does not guarantee the edge–backend hop is encrypted; evaluate TLS/mTLS/trust boundaries separately.
- Never log `Cookie`/`Set-Cookie`/`Authorization` values containing credentials.
- Redact secrets in APM, error tracking, tracing, HAR files, and screenshots.
- Never paste real SIDs into chat or tickets when reporting bugs.

### 17.1. X-Forwarded-Proto and Secure session cookies

If the browser uses HTTPS to the edge yet the edge forwards internal HTTP, the backend can misdetect the scheme and emit session cookies lacking `Secure`. Production setups should emit Secure cookies consistently and trust `X-Forwarded-Proto` only from **trusted proxies**, stripping spoofed headers from clients.

### 17.2. Same server receiving a cookie does not mean same privilege level

On the backend, `Cookie: sid=...` is client-sent data, not proving that value was ever set with HttpOnly. Use a session store or token validation, then enforce endpoint authorization. Never trust a client-supplied `role=admin` field.

## 18. HttpOnly and HTTP caching: preventing data leaks via responses

An endpoint using an HttpOnly session cookie can return personal data:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Student"}
```

**HttpOnly does not decide whether an HTTP cache stores a response**. If a shared CDN/cache serves user A's data to user B, HttpOnly will not fix it. You must:

1. Control `Cache-Control` and shared cache policies, e.g., `private`/`no-store` for sensitive data by design.
2. Verify authorization and proper cache keys/Vary, not just path.
3. Check status/method, HTTP caching semantics, and CDN overrides.
4. Never confuse cookie `Max-Age` with `Cache-Control: max-age` or response `Expires`.
5. Never assume a request `Cookie` or response `Set-Cookie` makes every representation completely uncacheable.

### 18.1. Cache-Control max-age and cookie expiry differ

```http
HTTP/1.1 200 OK
Cache-Control: private, max-age=120
Set-Cookie: locale=vi; Path=/; Max-Age=2592000

```

`max-age=120` is response freshness per HTTP caching; cookie `Max-Age=2592000` asks for a ~30-day lifetime. HttpOnly does not change either value.

## 19. Content negotiation and JS-readable preference cookies

A non-sensitive `locale=vi` can be set **without HttpOnly** if the app genuinely needs scripts to read/edit language:

```http
Set-Cookie: locale=vi; Path=/; Secure; SameSite=Lax; Max-Age=2592000
```

When requesting documentation:

```http
GET /help HTTP/1.1
Host: app.example.com
Accept: text/html
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi

```

The server can prioritize the locale cookie or `Accept-Language` per application contract, e.g.:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Cache-Control: private, max-age=60
Vary: Accept-Language, Cookie

<html><body>Guide</body></html>
```

If the frontend needs to change locale, it can call a backend API or use `document.cookie` for the non-sensitive preference. **Never drop HttpOnly on an SID just to reuse how locale is managed.**

### 19.1. Vary: Cookie can fragment caches

Because Cookie headers can carry multiple preferences and session IDs, `Vary: Cookie` can generate huge numbers of cache variants. For public docs, consider `/vi/help` URIs or cache-friendly locale mechanisms; never confuse HttpOnly with cache-control.

## 20. HTTP/1.1, HTTP/2, and HTTP/3 share the same HttpOnly semantics

| Version | Transport Style | Cookie/HttpOnly |
|---|---|---|
| **HTTP/1.1** | Request line, response status line, and headers/body over TCP | `Set-Cookie` response, `Cookie` request |
| **HTTP/2** | Pseudo-headers, frames, and multiplexed streams | Cookie jar still enforces HttpOnly/scope/credentials |
| **HTTP/3** | HTTP messages over QUIC | HttpOnly semantics unchanged |
| **h2c / cleartext HTTP over transport** | No TLS without HTTPS | HttpOnly **does not** protect Cookie on the wire |

Example HTTP/2 request representation:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /api/me
cookie = __Host-sid=opaque-id
```

HTTP/2 can split Cookie headers across multiple fields for better compression and recombine them when translating across protocols. **That does not allow folding Set-Cookie response fields with commas.**

### 20.1. Connections are not user sessions

Never authenticate users via "the same TCP/QUIC connection that logged in." Browsers reuse connections, HTTP/2 multiplexes streams, and proxies maintain connection pools. User sessions must be verified via credentials and state on every request. `HttpOnly` does not bind login to a socket/stream/QUIC connection ID.

### 20.2. TLS/HTTPS is still needed alongside HttpOnly

HttpOnly does not prevent browsers from sending a cookie over insecure HTTP if the cookie **lacks `Secure`**. For production SIDs, use HTTPS and Secure; if the TLS handshake fails, there is no trusted HTTP response/status to read.

## 21. Distinguishing statuses, blocked cookies, and transport errors

| Symptom | What Could Happen | Do Not Jump to Conclusions |
|---|---|---|
| `200 OK` from `/api/me` | Request processed by server | Does not prove JS could read SID |
| `401 Unauthorized` | Missing/wrong/expired credential or login needed | Not necessarily HttpOnly blocking cookie sending |
| `403 Forbidden` | User lacks permission for resource | Not a bug where JavaScript cannot read cookie |
| `400 Bad Request` | Malformed request/cookie syntax or contract | Not necessarily caused by HttpOnly |
| `431 Request Header Fields Too Large` | Too many/large Cookie headers | Unrelated to JS reading cookies |
| `502 Bad Gateway` | Gateway/upstream failure | Do not assume SID expired |
| `504 Gateway Timeout` | Origin may have processed yet gateway timed out | Do not blindly retry POST by SID |
| Fetch TypeError/CORS error | Browser blocked script from reading response or request failed | Server may still have received/committed request |
| DNS/TLS/TCP/QUIC failure | May have no HTTP response | Never call it HTTP 401/500 |

### 21.1. POST retries and HttpOnly have nothing to do with idempotency

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Database
    C->>S: POST /orders + browser-attached HttpOnly SID
    S->>D: Commit Order O-101
    D-->>S: Success
    S--xC: Response lost
    C->>S: Retry POST with same Cookie SID
    S->>D: May create Order O-102
```

Cookies only identify the caller; **they are not operation IDs or idempotency keys**. For POSTs with side effects, define retry policies, `Idempotency-Key` per API contract, unique constraints, and reconciliation endpoints.

## 22. Browser DevTools: verifying HttpOnly without exposing SIDs

Tab names vary across browsers/versions. Typical workflow:

1. Open **Network** before login and preserve logs across redirects if needed.
2. Select the `/login` response and inspect **Request URL, status, Set-Cookie**.
3. Check whether the cookie has the **HttpOnly** flag, **Secure**, `SameSite`, `Domain`/`Path`, and expiry.
4. Open **Application/Storage → Cookies** to check whether the cookie was stored; HttpOnly column/checkbox or blocked reasons vary by browser.
5. In Console, `document.cookie` should **omit the SID** — that is the right result if the SID is HttpOnly.
6. Select `/api/me` or `/account`; verify in **Request Headers → Cookie** whether the session pair was attached (never copy real values).
7. If Cookie is absent, check Domain/Path/expiry/Secure/SameSite/partition/credentials rather than removing HttpOnly.
8. If Cookie is present yet `401`, check backend session TTL/rotation/revocation.
9. If `403`, check authorization/tenant rather than tweaking cookie flags to "bypass permissions."
10. When cross-origin, separate CORS preflight, actual request, and response visibility.
11. Note that `response.headers.get("Set-Cookie")` returning `null` is a Fetch response-header restriction, not proof Set-Cookie was dropped.
12. When filing bug reports, include only cookie **name + attributes + status + redacted request ID**; never screenshot/copy real SIDs, passwords, or access tokens.

### 22.1. An experiment with two non-sensitive cookies

In an isolated lab, the backend returns:

```http
Set-Cookie: publicPref=compact; Path=/; Secure; SameSite=Lax
Set-Cookie: hiddenPref=test-only; Path=/; Secure; HttpOnly; SameSite=Lax
```

Both cookies are **unprivileged synthetic data**. In the Console of an eligible page:

```javascript
console.log(document.cookie);
// Can see publicPref=compact.
// Must NOT see hiddenPref=test-only.

const r = await fetch("/echo-cookie-names", {
  credentials: "same-origin"
});
console.log(r.status);
// Lab server can receive both cookies if scope/policies match.
```

The `/echo-cookie-names` endpoint is a **lab hypothetical**: if implemented, it should only return **the list of received cookie names or boolean flags**, never echoing sensitive SID/cookie values. Inspect request headers in DevTools to compare without printing credentials to the console.

### 22.2. CORS and HttpOnly are often misdiagnosed

If `fetch("https://api.example.com/me")` lacks the SID, the cause might be **credentials mode** or a host-only cookie belonging strictly to `app.example.com`. `HttpOnly` blocking `document.cookie` reads **is never what blocks sending the request Cookie**.


## 23. Practicing with cURL: HttpOnly does not stop HTTP clients from sending Cookies

URLs like `https://app.example.com` here **illustrate syntax only**. Endpoints are not guaranteed to exist. Practice on authorized lab systems; **cookie jars, verbose logs, and Set-Cookie can hold real session credentials**, so never upload them to Git, tickets, or chat.

### 23.1. Viewing the Set-Cookie response

```bash
curl -i 'https://app.example.com/login'
```

`-i` prints response status/headers with any body. Inspect each `Set-Cookie`: name, `HttpOnly`, `Secure`, `SameSite`, Domain/Path, and expiry. GET login is **not required** to return cookies.

### 23.2. Hypothetical login and saving the cookie jar

```bash
# Use demo user/password only in a lab environment.
curl -i \
  --cookie-jar cookies-httponly-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"student","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` normally causes cURL to send POST; `--cookie-jar` writes cURL-accepted cookies to the file after the request. **Real passwords passed on the command line can be saved in shell history/process lists**; real environments should use secure secret input mechanisms.

### 23.3. Resending the cookie jar

```bash
curl -i \
  --cookie cookies-httponly-lab.txt \
  'https://app.example.com/account'
```

cURL can send stored cookies, **including HttpOnly cookies**, because HttpOnly was never meant to forbid HTTP network requests. It restricts non-HTTP cookie-access APIs from page code in compliant user agents.

To update the jar after the response:

```bash
curl -i \
  --cookie cookies-httponly-lab.txt \
  --cookie-jar cookies-httponly-lab.txt \
  'https://app.example.com/account'
```

### 23.4. Be careful when inspecting the jar

Some Netscape-format cookie jars written by cURL mark HttpOnly specially—for example, a comment-like prefix `#HttpOnly_` on the domain entry depending on version/format. **Do not assume a line starting with `#HttpOnly_` is always an ignored comment or that the cookie won't be sent.** Rely on actual request behavior and documentation for your cURL version.

**Never paste an entire jar to prove HttpOnly.** Share metadata—cookie name, flags, host/path, status, and masked values; real SIDs must be protected like passwords.

### 23.5. Avoid raw verbose output in bug reports

```bash
curl -v --max-time 10 \
  --cookie cookies-httponly-lab.txt \
  'https://app.example.com/account'
```

Verbose output can display `Cookie`, `Set-Cookie`, tokens, or sensitive redirect details. When comparing, note only **cookie presence/absence by name**, never sharing values.

### 23.6. cURL does not fully simulate browsers

cURL does not enforce CORS like a browser and does not necessarily replicate SameSite, third-party restrictions, partitioned cookies, or the Browser Cookie Store API. **cURL sending a cookie does not prove frontend JS can read it**, nor does it prove a browser will send it inside a cross-site iframe.

On Windows PowerShell 5.1, use `curl.exe` if `curl` is a non-cURL alias; `\` in examples is the Unix shell line continuation character.

## 24. Java 11+ HttpClient: CookieManager operates at the network layer

`java.net.http.HttpClient` supports `CookieManager` to receive Set-Cookie and attach Cookie on subsequent requests. A Java program can send HttpOnly cookies because it **is not JavaScript reading cookies via document.cookie**.

Example:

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

public final class HttpOnlyCookieClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager jar = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(jar)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        // Illustrative only: example.com does not guarantee this endpoint exists.
        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"username\":\"student\",\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        int loginStatus = loginResponse.statusCode();
        System.out.println("Login status: " + loginStatus);

        // Never print Set-Cookie or real SIDs.
        if (loginStatus != 200 && loginStatus != 204
                && loginStatus != 303) {
            return;
        }

        HttpRequest me = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/api/me"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> result = client.send(
                me, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.println("Account status: " + result.statusCode());

        if (result.statusCode() == 401) {
            System.out.println("Missing or invalid session.");
        } else if (result.statusCode() == 403) {
            System.out.println("Insufficient permission for resource.");
        }
    }
}
```

### 24.1. Reading code within proper boundaries

- `CookieManager` is an HTTP client cookie jar, not the JavaScript `document.cookie` API.
- `.cookieHandler(jar)` lets the client receive/set cookies across responses/requests without **manually building the `Cookie` header**.
- `Redirect.NEVER` isolates `303` so you can send the next request under explicit control.
- `IOException` can happen when DNS/TLS/TCP fail with **no HTTP status yet**.
- **Java CookieManager is not equivalent to a browser cookie engine**: SameSite, prefixes, CHIPS/partitioned cookies, third-party blocking, and some policies may differ from browsers.
- A `200` response proves the endpoint succeeded per contract; it does not prove HttpOnly cookies "protected everything perfectly."

### 24.2. Java HttpCookie has an HttpOnly flag yet is not absolute security

Java API example:

```java
import java.net.HttpCookie;

public final class CookieAttributesDemo {
    public static void main(String[] args) {
        HttpCookie cookie = new HttpCookie("sid", "demo-only-value");

        cookie.setHttpOnly(true);
        cookie.setSecure(true);
        cookie.setPath("/");

        System.out.println(cookie.isHttpOnly()); // true
        System.out.println(cookie.getSecure());   // true
        // Never print cookie.getValue() when it is a real credential.
    }
}
```

Java's `HttpCookie.isHttpOnly()` reflects the flag on the object; **it does not stop Java code from reading the object/value if it already holds that reference**. HttpOnly restrictions apply primarily to **non-HTTP user agent APIs**, notably page code inside browsers. Never infer "Java code cannot read HttpOnly" from the name.

## 25. Jakarta Servlet: issuing and deleting HttpOnly cookies server-side

Example creating a session cookie in Jakarta Servlet. This is an **attribute-illustration helper**; SID values must be generated and verified by a secure session manager/identity system.

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public final class SessionCookieHeaders {
    private SessionCookieHeaders() {}

    public static void writeSessionCookie(
            HttpServletResponse response, String sid) {

        Cookie cookie = new Cookie("__Host-sid", sid);
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setHttpOnly(true);
        cookie.setAttribute("SameSite", "Lax"); // Servlet 6.0+
        // No setDomain: host-only cookie, satisfying __Host-.
        response.addCookie(cookie);
    }

    public static void clearSessionCookie(
            HttpServletResponse response) {

        Cookie cookie = new Cookie("__Host-sid", "");
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setHttpOnly(true);
        cookie.setMaxAge(0); // Deletes at client; does not revoke backend session.
        cookie.setAttribute("SameSite", "Lax");
        response.addCookie(cookie);
    }
}
```

Semantically equivalent response:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 25.1. Prefer framework/container session management

When using `HttpSession`, the container normally manages a session cookie such as `JSESSIONID`. Never set a conflicting cookie with the same name manually. Configure:

- `HttpOnly` and `Secure` for production SIDs.
- `SameSite` matching auth flow and CSRF model.
- `Path=/` or appropriate scope; host-only when possible.
- Session timeouts, revocation, and rotation on login/privilege change.
- Backend authorization for every endpoint.
- Logging hygiene and cleanup when users log out.

How advanced attributes are configured varies by Servlet/container/framework version; for example, `Cookie.setAttribute` requires the corresponding API (typically Jakarta Servlet 6.0+).

### 25.2. The server cannot infer HttpOnly from a request Cookie

In Servlet, `request.getCookies()` provides the cookie names/values sent by the client (or `null` if none). **Request Cookies do not carry the HttpOnly flag**; the server must never assume an SID was issued as HttpOnly just because the cookie name matches.

### 25.3. Frontend choices after login

The frontend normally only needs to know login succeeded or have `GET /api/me` return a valid profile. It **does not need** the `Set-Cookie` response header visible in JavaScript, does not need to read the SID, and should not copy the SID into `localStorage` just to "make API calls easier." Copying tokens into JavaScript-accessible storage defeats most of HttpOnly's token-exposure reduction.

## 26. HttpOnly troubleshooting table

| Symptom | Possible Cause | What to Check / Fix |
|---|---|---|
| `document.cookie` omits SID | SID has **HttpOnly** | Likely correct behavior; check request Cookie |
| Cookie shows in DevTools yet missing in JS | HttpOnly | Never drop flag just to debug |
| `response.headers.get("Set-Cookie")` returns null | Browser Fetch filters Set-Cookie header | Inspect Network/Storage; do not assume cookie dropped |
| JS tries setting `HttpOnly` via `document.cookie` | Non-HTTP API cannot create HttpOnly | Set cookie from backend response |
| Frontend tries setting `headers: {Cookie: ...}` | Cookie is a forbidden request header in browsers | Use cookie jar and credentials mode |
| Browser omits cookie after login | Domain/Path/expiry/Secure/SameSite/policy | Compare real URL against jar |
| SPA calls subdomain API and still gets `401` | App host-only cookie does not belong to API | Have API issue host-only cookie, BFF, or auth flow |
| Cross-origin `fetch` omits cookie | Default `credentials` is same-origin | Use include when needed; obey cookie policies |
| `credentials: "include"` still omits it | SameSite, third-party blocking, partition, scope | Check DevTools blocked reason |
| CORS errors on credentialed response | ACAO wildcard / missing ACAC / misconfiguration | Explicit origin, ACAC, Vary Origin per contract |
| CORS preflight `204` yet GET `401` | OPTIONS does not authenticate user | Check actual request and SID validation |
| XSS still alters data despite HttpOnly SID | Browser attaches cookie to script-triggered requests | Fix XSS, authz, CSRF, limit API side effects |
| HttpOnly cookie yet HTTP still receives SID | Cookie lacks Secure | HTTPS and Secure, proper HSTS |
| `__Host-sid` not stored | Bad prefix: Domain, Secure, Path | Fix attributes and HTTPS |
| Logout via JS fails to delete SID | HttpOnly blocks direct non-HTTP edits | POST logout, backend revoke, Set-Cookie Max-Age=0 |
| Logout leaves user logged in on other clients | Only browser cookie cleared, not revoked on server | Revoke session/token and multi-device policy |
| Two `sid` pairs appear | Duplicate names in different scopes | Migrate, distinct scope names, order-independent parser |
| Request has Cookie yet `401` | Invalid/expired/revoked SID | Check session store/token validator |
| Request has Cookie yet `403` | Caller lacks permission | Check resource/tenant authorization |
| `431 Request Header Fields Too Large` | Too many/large cookies | Reduce cookie count and size |
| CDN serves another user's data | Wrong shared cache policy/key | Cache-Control private/no-store and authz |
| Server/proxy logs contain SID | HttpOnly does not hide headers from servers | Redact logs and protect telemetry |
| cURL sends cookie yet browser does not | CORS/SameSite/third-party policies differ | Test in real browser |
| Java CookieManager differs from Chrome | Library cookie policy differs from web browser | Never extrapolate from Java to browsers |
| `502`/`504` after POST | Gateway/upstream errors | Reconcile operation, idempotency |
| TLS/QUIC fails before response | Transport error, no HTTP status yet | Check DNS/TLS/certificate/connection |
| Frontend still learns SID via a JSON endpoint | Backend accidentally exposes token in response | Remove leaking endpoint, rotate/revoke SID if needed |

### 26.1. 14-step investigation checklist

1. Identify the **cookie-setting response URL**: scheme, hostname, path, redirects.
2. Read the actual `Set-Cookie` in Network: are `HttpOnly`, `Secure`, `SameSite`, `Domain`/`Path`, and expiry present?
3. Did the browser accept and store the cookie? Any blocked reason?
4. Are you checking **document.cookie** or the **request Cookie header**? By design they yield different results.
5. Do target host/path and HTTPS match?
6. Is the cookie unexpired and not blocked by partition/privacy policies?
7. For `fetch`/XHR, does credentials mode match same-origin/cross-origin?
8. If cross-origin, do CORS responses and preflights match the contract?
9. If Cookie was sent, does the backend session/token validator accept the SID?
10. If `401`, check expiry/revocation/session rotation; if `403`, check resource permissions.
11. On logout, was the SID revoked server-side and the cookie deleted with matching scope/prefix?
12. If XSS can still alter data, fix DOM flaws/backend authz—never remove HttpOnly.
13. If proxy/cache/CDN returns wrong data, check `Cache-Control`, `Vary`, and credential masking.
14. When reporting, include only cookie names, flags, statuses, URLs, and redacted correlation IDs — **never include real SIDs**.

## 27. Self-check questions

**Q1.** Does `HttpOnly` belong to `Set-Cookie` or `Cookie`?

*Answer:* HttpOnly is an attribute on response Set-Cookie. Request Cookie only sends name/value.

**Q2.** Does an HttpOnly cookie accompany an eligible GET request?

*Answer:* Yes, it can. HttpOnly does not forbid the browser from attaching Cookie on HTTP requests.

**Q3.** Does `document.cookie` display a compliant HttpOnly cookie?

*Answer:* No. That is HttpOnly's primary restriction on script cookie-reading APIs.

**Q4.** Does `response.headers.get("Set-Cookie")` returning null in browsers prove the cookie was not stored?

*Answer:* No. Fetch filters the Set-Cookie response header from scripts; the browser can still process it.

**Q5.** Can an HttpOnly cookie be created directly via `document.cookie`?

*Answer:* Not through non-HTTP script cookie APIs; a Set-Cookie response from the server is required.

**Q6.** Why can `fetch("/api/me")` still send an HttpOnly SID?

*Answer:* The browser automatically attaches matching cookies per credentials mode and cookie policy, without requiring JS to read the SID.

**Q7.** Does `credentials: "omit"` keep sending a cookie just because it is HttpOnly?

*Answer:* No. Credentials mode still controls whether the request uses credentials.

**Q8.** Can frontend code arbitrarily set the Cookie request header via browser Fetch?

*Answer:* Not under standard Web Fetch; Cookie is a browser-managed forbidden request-header name.

**Q9.** Does `HttpOnly` encrypt a cookie on disk?

*Answer:* No. It only restricts page-code cookie-access APIs.

**Q10.** Can a cookie with HttpOnly yet without Secure be sent over insecure HTTP?

*Answer:* Possibly, if other conditions permit. Secure/HTTPS are needed to protect transport.

**Q11.** Can a cookie with Secure yet without HttpOnly be read by JS via document.cookie?

*Answer:* Possibly, if scope and policy allow. The two flags serve different purposes.

**Q12.** Does `SameSite=Lax` guarantee a cookie never rides a cross-site GET?

*Answer:* No. Some cross-site top-level navigations with safe methods can carry Lax cookies.

**Q13.** Does `HttpOnly` replace a CSRF token?

*Answer:* No. CSRF does not need to read the SID; it exploits browsers automatically attaching credentials.

**Q14.** Does HttpOnly automatically fix XSS?

*Answer:* No. XSS can still call APIs and read same-origin responses, even without reading the SID directly.

**Q15.** If the backend receives `Cookie: role=admin`, can it grant admin immediately because the cookie has a valid name?

*Answer:* No. Clients control request data; the backend must verify identity/authorization.

**Q16.** If cookie `__Host-sid` has the prefix yet lacks HttpOnly, is JS guaranteed unable to read it?

*Answer:* No. `__Host-` enforces Secure/Path=/ and no Domain in supporting browsers, not automatically enforcing HttpOnly.

**Q17.** Is `__Http-` supported identically by all browsers and Java clients?

*Answer:* No. Support for this prefix varies by client/version; it does not replace flag/session validation checks.

**Q18.** Is an HttpOnly cookie of `app.example.com` automatically sent to `api.example.com`?

*Answer:* No, if host-only on app. Host scope must match the request URL.

**Q19.** Can a host-only API cookie of `api.example.com` be sent when the frontend app calls the API cross-origin?

*Answer:* Yes, with matching credentials mode, SameSite/CORS/context, and cookie policies; JS does not need to know the SID.

**Q20.** Can an HttpOnly cookie be deleted by running `document.cookie = "sid=; Max-Age=0"`?

*Answer:* Do not rely on it; HttpOnly blocks non-HTTP APIs from directly modifying/deleting the corresponding cookie. A server logout response and revocation are required.

**Q21.** Does Browser DevTools showing an SID mean HttpOnly failed?

*Answer:* No. DevTools has inspection privileges distinct from in-page JavaScript.

**Q22.** Do servers/CDNs receiving HTTPS requests with Cookie see the SID?

*Answer:* Yes, at TLS termination endpoints. Protect logs and internal hops.

**Q23.** Does an API `200` response mean all cookies are properly protected with HttpOnly?

*Answer:* No. Check Set-Cookie attributes and cookie policies separately.

**Q24.** If a response is `401` while Cookie SID was in the request, did HttpOnly definitely lose the cookie?

*Answer:* No. The session may be expired, revoked, invalid, or rejected by the backend.

**Q25.** Does HttpOnly automatically make personal data responses uncacheable?

*Answer:* No. Use HTTP Cache-Control and an appropriate cache architecture.

**Q26.** Do HTTP/2 or HTTP/3 change how HttpOnly works?

*Answer:* No. Cookie semantics do not change just because framing/transport changes.

**Q27.** Does Java `HttpCookie.isHttpOnly()` returning true mean Java code cannot read the cookie object?

*Answer:* No. The flag on a Java object is not a code-isolation boundary like browser script APIs.

**Q28.** If a POST times out and is retried with the same HttpOnly session cookie, is it guaranteed not to create a duplicate order?

*Answer:* No. Cookies are caller credentials, not operation/idempotency keys.

## 28. Key takeaways

**HttpOnly is an attribute in response `Set-Cookie` telling the browser not to expose the cookie through page-code cookie APIs like `document.cookie`.** The browser can still send the cookie in eligible HTTP requests, including requests initiated by `fetch`/XHR. **Not seeing an SID in JavaScript does not mean the user is logged out or the browser omitted the cookie.**

**HttpOnly reduces direct SID exposure via XSS, yet does not make XSS harmless.** Same-origin scripts can still make credentialed requests and read responses they have access to under the web security model. HttpOnly also **does not stop CSRF, does not protect the wire without Secure/HTTPS, does not encrypt stored values, and does not replace session validation or authorization**.

**Never confuse Fetch filtering the Set-Cookie response header with the HttpOnly flag.** `response.headers.get("Set-Cookie")` returning null is the forbidden response-header name rule; `document.cookie` hiding the SID is HttpOnly's effect. When the frontend needs user status, expose a status API like `GET /api/me` rather than letting the frontend read the SID.

For login sessions, use backend-issued cookies, usually combining **`Secure`, `HttpOnly`, `SameSite`, host-only/`__Host-`, and proper Path**, alongside session rotation, timeouts/revocation, CSRF/XSS defenses, and per-request permission checks. Logout must **revoke the session server-side and clear the cookie via a matching-scope Set-Cookie response**.

When diagnosing, trace **URL/method → Set-Cookie response → cookie jar → Cookie request → server validator → HTTP status/body**, while checking CORS/credentials, redirects, caching, content negotiation, HTTP/1.1–HTTP/3, and network failures. That cleanly separates **"JS cannot read the cookie"** from **"the browser withheld the cookie"** and **"the server rejected the credential"**.

### Standards and reference materials

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): Set-Cookie/Cookie, storage, and the HttpOnly mechanism.
- [RFC 6265 — Section 4.1.2.6 HttpOnly Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-4.1.2.6): meaning of HttpOnly.
- [RFC 6265 — Section 5.2.6 HttpOnly Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.2.6): processing HttpOnly upon receiving Set-Cookie.
- [RFC 6265 — Section 5.3 Storage Model](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.3): restrictions of non-HTTP APIs on HttpOnly cookies.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): requests, methods, statuses, redirects, and headers.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Cache-Control, private/no-store, and shared caches.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): HttpOnly, Secure, SameSite, and cookie prefixes.
- [MDN — Document.cookie](https://developer.mozilla.org/en-US/docs/Web/API/Document/cookie): document cookie API and HttpOnly limits.
- [MDN — Cookie Store API](https://developer.mozilla.org/en-US/docs/Web/API/Cookie_Store_API): asynchronous cookie API and support scope.
- [Fetch Standard](https://fetch.spec.whatwg.org/): forbidden response-header names, credentials mode, CORS, and request header restrictions.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): SIDs, HttpOnly, session fixation, timeouts/revocation.
- [OWASP — Cross-Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Scripting_Prevention_Cheat_Sheet.html): XSS defenses complementing HttpOnly.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF in cookie-based authentication.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP semantics across transport versions.
