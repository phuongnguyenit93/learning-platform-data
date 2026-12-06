# What Is CORS and the Problem of Allowing Cross-Origin Response Reads

A frontend application at `https://app.example.test` calls an API at `https://api.example.test`. In the **Network** tab, you see that the API returned `200 OK` with valid JSON; yet JavaScript still hits a *"blocked by CORS policy"* error and cannot read the JSON. Why did the server report success while the application failed?

**CORS (Cross-Origin Resource Sharing)** is a web platform mechanism allowing a **server to declare, via HTTP response headers, which origins the browser permits to access a cross-origin HTTP response**. The browser enforces this check within the framework of the **Same-Origin Policy (SOP)** and Fetch. In brief:

- **SOP:** Scripts from origin A are not by default allowed to read private data from origin B.
- **CORS:** The server at origin B can inform the browser that origin A **is allowed to read the response under specific conditions**.
- **Authentication and authorization:** The server must still verify identity and permissions; CORS **does not grant business-level authorization** and **is not a complete CSRF defense**.

This lesson belongs to the **Origins and CORS** chapter of the **HTTP request–response fundamentals** module. The goal is to read a flow of **URL → method → request headers/body → response status/headers/body → cache/redirect/connection** to accurately recognize **CORS**, distinguish **sending a request** from **being allowed to read the response**, and design client–server communication without misinterpreting browser errors.

> **Key takeaway:** **CORS is not an on/off switch for "allowing or forbidding all requests over the network"**. Some cross-origin requests already reach the server before the browser checks permission to read the response. Nor does CORS turn two different origins into one origin.

## 1. The problem: why do web pages need cross-origin response sharing?

Suppose a system has:

```text
Frontend page: https://app.example.test
Backend API:   https://api.example.test
Image CDN:     https://cdn.example.test
```

An application may need to fetch a product list from an API, use CDN images, sign in, or submit orders. If browsers allowed JavaScript on any website to arbitrarily read every cross-origin response, a malicious page could attempt to access private data where a user holds an active session on another website.

**SOP sets the security boundary.** But when two origins belong to the same system and the backend intentionally wants to share data with the frontend, the browser needs a controlled permission protocol. **CORS solves that cross-origin HTTP response reading permission.**

### Visualizing the three roles

```mermaid
sequenceDiagram
    participant J as JavaScript on app.example.test
    participant B as Browser
    participant A as API on api.example.test
    J->>B: fetch("https://api.example.test/products")
    B->>A: GET /products + Origin: https://app.example.test
    A-->>B: 200 JSON + Access-Control-Allow-Origin
    alt Valid CORS check
        B-->>J: Response is readable
    else Invalid CORS check
        B-->>J: Network error per Fetch interface
    end
```

The API server **does not directly grant permissions to an arbitrary script**. The server emits policy via headers; the browser is the component that evaluates and enforces that policy when returning results to the script.

## 2. Before talking about CORS, identify the origin accurately

For ordinary HTTP(S) URLs, the **origin** is determined by **scheme + host + effective port**.

```text
https://app.example.test:8443/orders?sort=newest#top
  |          |             |
scheme     host          port

Origin = https://app.example.test:8443
```

**Path, query, and fragment do not count toward the origin.** Default ports are normalized: `http:80` and `https:443`.

| URL A | URL B | Same-origin? | Reason |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | **Yes** | Path differs |
| `https://app.example.test` | `https://app.example.test:443/api` | **Yes** | `443` is the HTTPS default port |
| `http://app.example.test` | `https://app.example.test` | **No** | Scheme differs |
| `https://app.example.test` | `https://api.example.test` | **No** | Host/subdomain differs |
| `http://localhost:5173` | `http://localhost:8080` | **No** | Port differs |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **No** | Host differs despite being on the same machine |
| `https://app.example.test` | `https://app.example.test:8443` | **No** | Port differs |

### Comparing in JavaScript

```js
const page = new URL('https://app.example.test/dashboard');
const api = new URL('https://api.example.test/v1/products');
const local = new URL('https://app.example.test:443/api');

console.log(page.origin); // https://app.example.test
console.log(api.origin);  // https://api.example.test
console.log(page.origin === api.origin);   // false
console.log(page.origin === local.origin); // true
```

**Same company, same IP, same TLS certificate, or same parent domain does not mean same-origin.** Each scheme–host–port combination is a separate boundary, except for special origin types that do not use HTTP(S) tuples.

### Same-origin differs from same-site

`https://app.example.test` and `https://api.example.test` are typically considered **same-site** under the *schemeful site* model (same scheme and registrable domain), yet **cross-origin** because their hosts differ. Cookie **`SameSite`** rules do not automatically waive **SOP/CORS** rules.

## 3. "Sending a request" differs from "reading a response"

Separate cross-origin interactions into three categories:

| Behavior type | Example | Key understanding |
|---|---|---|
| **Cross-origin writes** | Submitting HTML forms, navigation | The browser may allow sending in many cases; the server must enforce CSRF protection and authorization |
| **Cross-origin embeds** | `<img>`, iframes, classic scripts, stylesheets | Many resources can load/render, governed by CSP/CORP and per-type rules |
| **Cross-origin reads** | `fetch().json()`, reading response/body | The browser restricts via SOP; CORS may permit reading HTTP responses under specific conditions |

For example, an image can be displayed:

```html
<img src="https://cdn.example.test/logo.png" alt="Logo">
```

Yet displaying an image does not grant scripts permission to read arbitrary data from `cdn.example.test`. If a cross-origin image is drawn onto a canvas, reading pixels may also be restricted when the canvas becomes **tainted**.

Similarly, a page on `app.example.test` can embed an iframe from `accounts.example.test` when embedding policies permit, but SOP still restricts reading the DOM inside the iframe. **CORS is not a header that "opens the iframe DOM".**

### Case where the server already processed the request yet the browser errors

```http
GET /api/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test

```

The server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":42,"name":"Fountain pen"}]}
```

The HTTP response **has no permitting CORS header**, so the browser withholds the body from JavaScript if the CORS check fails. **A `200 OK` status on the network does not contradict a CORS error in the application.**

## 4. Basic CORS flow: `Origin` and `Access-Control-Allow-Origin`

Suppose JavaScript runs on the page `https://app.example.test`:

```js
const response = await fetch('https://api.example.test/v1/products', {
  headers: { Accept: 'application/json' }
});
const products = await response.json();
```

Because the API is a different origin, the browser performs Fetch in CORS mode and may send:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

The server allows that origin to read the response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json
Cache-Control: private, max-age=30

{"items":[{"id":42,"name":"Fountain pen"}]}
```

**Explanation:**

- `Origin` in the **request** is the origin of the request-initiating context, not the target API host.
- `Access-Control-Allow-Origin` (**ACAO**) in the **response** is the value the server allows for reading under CORS.
- If ACAO matches the sent origin and other conditions are satisfied, the browser can expose the response to JavaScript.
- `Vary: Origin` must be considered when ACAO is selected **based on the request `Origin`**, so caches do not reuse the wrong origin's variant.
- HTTP `200` describes the **server's request outcome**; the CORS check is the **browser's decision on whether scripts may read it**.

### ACAO accepts only a single origin or `*`

Valid common formats:

```http
Access-Control-Allow-Origin: https://app.example.test
```

Or, for public content without credentials:

```http
Access-Control-Allow-Origin: *
```

Do not write a comma-separated list of origins:

```http
Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test
```

That is **not a valid way to list multiple origins in ACAO**. To allow multiple origins, the server must **check `Origin` against an allowlist** and, when appropriate, emit **a single specific ACAO value** for the requesting origin.

## 5. CORS for non-preflight requests

For cross-origin requests whose **method/headers/content type fall within the CORS-safelisted set**, the browser can send the actual request directly without sending `OPTIONS` first.

A `GET` requesting only JSON:

```js
await fetch('https://api.example.test/v1/products', {
  method: 'GET',
  headers: { Accept: 'application/json' }
});
```

Typical flow:

```text
1. Browser sends cross-origin GET with Origin.
2. API returns 200 with or without ACAO.
3. Browser checks the CORS response.
4. If valid: JavaScript can read the body.
5. If not: JavaScript cannot read; the request may already have reached the server.
```

A `POST` request with safelisted method/headers/content type can **also skip preflight**. The term **simple request** is a common learning label; it does not mean the request is "safe from a business standpoint".

### The CORS-safelisted set: do not oversimplify

Commonly safelisted methods: **`GET`, `HEAD`, `POST`**. Certain request headers are conditionally safelisted, such as `Accept`, `Accept-Language`, `Content-Language`, and `Content-Type` within specific value/syntax constraints. For `Content-Type`, the commonly safelisted MIME types are:

- `application/x-www-form-urlencoded`
- `multipart/form-data`
- `text/plain`

**`Content-Type: application/json` is not in those three types**, so a cross-origin JSON `POST` usually triggers a preflight under standard Fetch.

`Authorization` and custom request headers are generally **not safelisted**, so they can trigger preflight even with `GET`. Fetch/CORS rules also examine detailed constraints on values, lengths, and request safety, so you cannot determine preflight solely by looking at the method.

## 6. CORS preflight: the browser asks before sending the main request

A preflight is an **`OPTIONS` request generated by the browser** to check whether the server permits the intended method and request headers in a cross-origin request.

For example, the frontend sends an update:

```js
await fetch('https://api.example.test/v1/products/42', {
  method: 'PUT',
  headers: {
    'Content-Type': 'application/json',
    Authorization: 'Bearer <access-token>'
  },
  body: JSON.stringify({ name: 'Blue fountain pen' })
});
```

**Step 1 — Browser sends preflight:**

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

**Step 2 — API or gateway permits preflight:**

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Step 3 — If the browser accepts it, it then sends the actual `PUT`:**

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"name":"Blue fountain pen"}
```

**Step 4 — The `PUT` response still needs valid CORS:**

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"id":42,"name":"Blue fountain pen"}
```

### Two-round-trip HTTP diagram

```mermaid
sequenceDiagram
    participant J as JavaScript
    participant B as Browser
    participant A as API
    J->>B: fetch PUT + Authorization + JSON
    B->>A: OPTIONS + Origin + Access-Control-Request-*
    A-->>B: 204 + ACAO + ACAM + ACAH
    alt Valid preflight
        B->>A: PUT + Authorization + JSON + Origin
        A-->>B: 200/4xx/5xx + appropriate ACAO
        B-->>J: Response if CORS check passes
    else Preflight rejected
        B-->>J: CORS error; main PUT not sent
    end
```

**Preflight is not a business operation for users to invoke manually.** The browser generates it automatically when Fetch rules require it. Nor does preflight **grant update authorization**: the main `PUT` request must still be authenticated, authorized, and validated for body and resource state on the backend.

### Preflight status and body

A successful preflight typically uses `204 No Content` or another successful HTTP response meeting Fetch criteria; **it does not strictly have to be `204`**. With `204`, no response content is sent. The browser inspects the status and **CORS headers**, not business JSON in a preflight body.

If preflight fails, the main request **is not sent under that Fetch flow**. Do not confuse a failed `OPTIONS` in the Network tab with a `PUT` that already executed in an application controller.

## 7. Key CORS response headers

| Header | Primary use | What client/server need to understand |
|---|---|---|
| **`Access-Control-Allow-Origin`** | CORS response | Specific allowed origin, or `*` when eligible |
| **`Access-Control-Allow-Credentials`** | Credentialed CORS | Value `true` allows the browser to read the response with the appropriate credentials mode |
| **`Access-Control-Allow-Methods`** | Preflight response | Methods the browser is allowed to use in the main request |
| **`Access-Control-Allow-Headers`** | Preflight response | Request header names allowed to be sent |
| **`Access-Control-Max-Age`** | Preflight response | Duration the browser may cache the preflight result within browser limits |
| **`Access-Control-Expose-Headers`** | Actual response | Additional response headers JavaScript is allowed to read |
| **`Vary`** | Cache metadata | Tells caches the response may depend on `Origin` or preflight request headers |

Two request headers for preflight:

```http
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type
```

**Distinguish both directions:** `Access-Control-Request-*` describes what the browser **wants to do**; `Access-Control-Allow-*` is what the server **permits under CORS**.

### `Access-Control-Allow-Methods` is not `Allow`

```http
Access-Control-Allow-Methods: GET, PUT, OPTIONS
```

This header serves **CORS preflight**, which differs from:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD

```

`Allow` lists the HTTP methods supported by the target resource under `405` semantics. Meanwhile, `Access-Control-Allow-Methods` does not confirm that a user has permission to use that method. **Successful CORS does not stop the API from returning `405`, `401`, or `403`.**

### `Access-Control-Max-Age` is not API body caching

```http
Access-Control-Max-Age: 600
```

The browser may reuse the **preflight result** within its limits and policies, avoiding `OPTIONS` for identical subsequent requests. This value **is not** `Cache-Control: max-age=600` for the JSON API, does not indicate how long a token remains valid, and does not guarantee a future `PUT` request will be accepted by the server.

## 8. CORS for public data and wildcard `*`

Suppose a public API does not rely on cookies/sessions to return data:

```http
GET /public/catalog HTTP/1.1
Host: api.example.test
Origin: https://another.example.org

```

The response can use:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Content-Type: application/json
Cache-Control: public, max-age=300

{"items":[{"id":42,"name":"Fountain pen"}]}
```

`*` means arbitrary origins are permitted **to read the response in CORS cases that do not require credentialed-mode configuration**. This does not certify the API is harmless, nor does it implicitly cause the backend to permit all writes.

### Do not use wildcard when the browser sends credentials

```js
const response = await fetch('https://api.example.test/account', {
  credentials: 'include'
});
```

If the response returns:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

The browser **does not allow JavaScript to read the credentialed CORS response**, because wildcard ACAO is invalid with credentials mode `include`. Whether any cookie actually goes over the wire is also subject to cookie policy, yet **credentials mode already affects CORS rules**.

To allow a specific frontend to read session-based data:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

The server must **check an allowlist** before emitting this origin value; never blindly echo every received `Origin`.

## 9. Credentials: cookies, authentication, and private responses

In Fetch, `credentials` controls sending credentials such as cookies and handling related credentials:

| Fetch credentials mode | Basic meaning |
|---|---|
| **`omit`** | Do not send credentials under the Fetch mechanism |
| **`same-origin`** (default) | Send credentials only in same-origin conditions |
| **`include`** | Allows sending credentials even cross-origin, still subject to cookie/browser policies and CORS |

Example:

```js
// Current page: https://app.example.test
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

The server can return:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"name":"Current user"}
```

Beyond CORS, the cookie must satisfy **`Domain`, `Path`, `Secure`, `SameSite`**, expiry, and browser privacy/partitioning policies. **`credentials: 'include'` does not guarantee the cookie will actually be sent.**

### Same-site does not mean same-origin

`https://app.example.test` and `https://api.example.test` are **different origins** even though they can be **same-site** under schemeful site. A cookie may be eligible to be sent to the API under site/domain rules, yet `fetch` still defaults to `same-origin` credentials mode; cross-origin calls generally require explicit configuration.

### Preflight and credentials

**Standard CORS preflight does not send cookies/credentials**, even when the main request is expected to use `credentials: 'include'`. Even so, the **preflight response must reflect the policy for credentialed requests** when applicable, including `Access-Control-Allow-Credentials: true` and a specific ACAO; the main request must still pass authentication and CORS checks. Certain special behaviors regarding client TLS certificates depend on browser implementation and should not be relied upon to design `OPTIONS` auth.

Do not require a preflight `OPTIONS` to pass a **cookie-based login flow** before the server returns CORS headers. If authentication middleware blocks `OPTIONS` before CORS runs, the browser may never send the main request.

### `Authorization`: two distinct aspects

An `Authorization` header added by an application to a request typically **triggers preflight** because it is not safelisted. The browser does not automatically "trust" a token just because CORS succeeded. The server must always verify the token and permissions.

When the client needs to send `Authorization` in a preflighted request, the server must allow that header properly via `Access-Control-Allow-Headers` (usually **naming `authorization` explicitly** rather than relying on wildcard for all modes).

## 10. Which response headers are allowed to be read?

Even after the browser lets JavaScript read the body of a CORS response, **not every response header is exposed by default**.

The **CORS-safelisted response headers** that are generally readable without `Access-Control-Expose-Headers` are:

- `Cache-Control`
- `Content-Language`
- `Content-Length`
- `Content-Type`
- `Expires`
- `Last-Modified`
- `Pragma`

Other useful headers such as `ETag`, `Retry-After`, `Content-Range`, and `X-Request-ID` **may need to be exposed** when cross-origin application code must read them.

### Example: reading ETag and Retry-After

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag, X-Request-ID
ETag: "product-v7"
X-Request-ID: req-481
Content-Type: application/json

{"id":42,"name":"Fountain pen"}
```

Frontend:

```js
const response = await fetch('https://api.example.test/v1/products/42');
console.log(response.headers.get('ETag'));        // "product-v7" if exposed
console.log(response.headers.get('X-Request-ID')); // req-481 if exposed
```

If the API returns `429 Too Many Requests`, the frontend may need:

```http
HTTP/1.1 429 Too Many Requests
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Retry-After
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Rate limit exceeded","status":429}
```

**`Retry-After: 30`** is 30 **seconds**, not milliseconds. Exposing the header only makes it **readable from JavaScript**; it does not alter quotas.

### `Set-Cookie` is not readable via JavaScript Fetch

`Set-Cookie` is a **forbidden response-header name** in the browser Fetch interface; JavaScript cannot read it directly with `response.headers.get('Set-Cookie')` simply by adding `Access-Control-Expose-Headers`. Whether the browser accepts the cookie is a matter of **cookie policy, credentials mode, and CORS**, not permission for JS to read the `Set-Cookie` value.

## 11. CORS responses can be `2xx`, `4xx`, or `5xx`

**CORS does not turn `401`/`403`/`500` responses into `200`.** The browser can read an HTTP error response **if the CORS check succeeds**, for example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
```

JavaScript can then observe:

```js
const response = await fetch('https://api.example.test/account/me');
console.log(response.status); // 401 if the browser allows reading the response
console.log(response.ok);     // false
```

Conversely, if an HTTP `500` response is emitted **without an appropriate ACAO**, the browser may report only a CORS/network error in Fetch. Code then **has no `Response` to read `status === 500`**, even though another tool shows that status in Network or gateway logs.

### `fetch()` does not reject merely because the HTTP status is an error

```js
try {
  const response = await fetch('https://api.example.test/v1/products');
  if (!response.ok) {
    console.log('HTTP error:', response.status);
  }
} catch (error) {
  // Could be due to CORS, DNS/TLS, CSP, mixed content, abort, or network error.
  // Do not infer a specific HTTP status.
  console.log('No readable Response received:', error);
}
```

Clearly distinguish **HTTP error response** from **Fetch/network error**. A CORS failure usually manifests as a network error at the script interface; there is no dedicated HTTP status code called a "CORS error status".

## 12. `Vary: Origin` and caching: avoiding serving the wrong variant

Suppose an API allows two origins:

```text
https://app.example.test
https://admin.example.test
```

The server emits ACAO **based on the request `Origin`** after checking its allowlist. One response for the frontend might be:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: public, max-age=60
Content-Type: application/json

{"catalog":"public"}
```

When another request arrives with `Origin: https://admin.example.test`, a shared cache **must not accidentally reuse** the response carrying the previous origin's ACAO without considering `Vary`. `Vary: Origin` describes the request header affecting response selection.

### CORS is not enough to protect private data from caches

If a response depends on a session, cookie, or token, merely adding `Vary: Origin` **does not guarantee against data leakage through shared caches**. You must follow HTTP caching rules for requests with `Authorization`, evaluate `Cache-Control: private` or `no-store`, and enforce authorization on the server.

A public API with identical `Access-Control-Allow-Origin: *` for every request may not need to vary on `Origin` if the response truly does not change by origin. Conversely, dynamic allowlists/ACAO may require `Vary`. **`Vary` only relates to caching, not authentication.**

### Preflight cache differs from response cache

`Access-Control-Max-Age` lets the browser cache preflight results within its own limits. `Cache-Control` governs HTTP caching of the API representation response. Do not use `Access-Control-Max-Age` to express the TTL of a JSON body or guarantee that quota will remain available.

## 13. Redirects can change the actual origin

A request starting at origin A can be redirected to B:

```text
Page:  https://app.example.test
Fetch: https://api.example.test/v1/products
  -> 302 Location: https://api-v2.example.test/v1/products
```

In the browser, Fetch handles redirects and CORS under applicable rules. Changes in origin, preflight, headers, and credentials can cause the flow to be blocked even if the initial URL had proper CORS configuration. **Do not inspect only the first response and ignore the redirect chain.**

### Example: rejecting automatic redirects when disallowed

```js
await fetch('https://api.example.test/v1/products', {
  redirect: 'error'
});
```

`redirect: 'error'` lets the application **refuse to follow redirects** instead of only checking `response.redirected` after redirection has already occurred. In applications carrying sensitive tokens or bodies, restrict target URIs/schemes/origins per security policy.

### Reverse proxy differs from redirect

- **Same-origin reverse proxy:** A page at `http://localhost:5173` calls `/api/products`; the `:5173` server proxies internally to backend `:8080`. **The browser sees a same-origin URL.**
- **HTTP redirect:** The page calls `/api/products` and the server returns `Location: http://localhost:8080/api/products`. The browser follows `:8080`, making it **cross-origin**.

A reverse proxy can simplify URL structure, yet still requires proper HTTPS, header forwarding, cookies, authentication, and server-to-server security.

## 14. `mode: 'no-cors'` is not a solution for reading APIs

When encountering a CORS error, adding `mode: 'no-cors'` usually **does not solve the need to read JSON**:

```js
const response = await fetch('https://api.example.test/private', {
  mode: 'no-cors'
});

console.log(response.type);   // Usually 'opaque'
console.log(response.status); // 0 for an opaque response
```

With an **opaque filtered response**, JavaScript cannot access the real HTTP status, body, or headers as with a permitted CORS response. `status === 0` **is not an HTTP 0 status code sent by the server**.

`no-cors` also restricts methods and headers, so it cannot be used to arbitrarily send a JSON `PUT` with `Authorization` and read the response. **If you need to read a cross-origin API, configure valid CORS or use a same-origin proxy according to the appropriate architecture.**

### CORS also does not grant permission to read an iframe DOM

An iframe at `https://accounts.example.test` might return `Access-Control-Allow-Origin: https://app.example.test`, yet that **does not grant the parent page's script access to read `iframe.contentWindow.document`**. Sharing DOM access differs from reading an HTTP response via Fetch; when two pages need to exchange data, consider `postMessage` with origin verification.

## 15. CORS is not authentication, authorization, or CSRF protection

CORS belongs to the **browser's response-sharing policy**. It does not stop non-browser clients from sending requests. An attacker can use a server-side script or `curl` to send HTTP requests to an API if the network permits; therefore:

1. **Authentication** must identify the caller.
2. **Authorization** must decide which resources the caller can access or modify.
3. **CSRF protection** must be evaluated whenever the app uses ambient credentials like session cookies for operations with side effects.
4. **Rate limiting** protects quotas and processing capacity.
5. **CORS** restricts which origins the browser allows to read responses in CORS mode.

### Why doesn't CORS prevent CSRF on its own?

A website not permitted by CORS **may still trigger certain cross-site requests**, such as an HTML form POST, under applicable cookie and browser conditions. The browser may block **reading the response**, yet the request may already have caused a side effect on the backend.

Consequently, the server needs appropriate measures such as **CSRF tokens, `Origin`/`Referer` checks where appropriate, `SameSite` cookies, authentication requirements, and request content policies**. Never rely solely on ACAO or think "without CORS nobody can send requests".

### `Origin` is not a credential

Browsers control `Origin` per Fetch rules; however, a non-browser HTTP client can craft the header manually:

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/v1/products
```

This **does not prove the request actually came from trusted JavaScript**. The backend must not use `Origin` in place of login/token/authorization, though it can use it as one signal in a CSRF/allowlist policy.

## 16. Safe CORS allowlists: avoid reflecting every origin

An incorrect implementation:

```text
Receive Origin: https://any-site.example
Return Access-Control-Allow-Origin: https://any-site.example
Along with Access-Control-Allow-Credentials: true
```

If a server **echoes every `Origin` without validation**, any website could be allowed by the browser to read responses carrying session credentials when other conditions align. This is a security risk, especially for private data.

### The right way: full origin check

Illustrative pseudo-code:

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);

function applyCors(response, requestOrigin) {
  if (!requestOrigin || !allowedOrigins.has(requestOrigin)) {
    return response; // Do not emit ACAO for disallowed origins.
  }
  response.setHeader('Access-Control-Allow-Origin', requestOrigin);
  response.setHeader('Vary', 'Origin');
  response.setHeader('Access-Control-Allow-Credentials', 'true');
  return response;
}
```

This is **pseudo-code**, not a complete server: you still need to handle `OPTIONS`, allowed methods/headers, caching, existing headers, and auth policy. **Only enable `Access-Control-Allow-Credentials: true` if the API is genuinely designed for credentialed CORS.**

### Why not simply check whether the string ends with `example.test`?

Naive checks like `origin.includes('example.test')` or `origin.endsWith('example.test')` can accept unintended hostnames, such as names containing that substring without belonging to the trusted domain. If dynamic subdomains must be supported, you must **parse the URL, verify the scheme, subdomain hostname boundary, port, and list of trusted tenants** under a precise policy.

**Do not allow `Origin: null` by default.** Many untrusted opaque origins serialize to `null`, such as `data:` documents or sandboxed iframes. Allowing `null` with credentials can create risk if the backend treats it as equivalent to a trusted source.

## 17. CORS for Java APIs: Spring Web MVC example

A Java backend using Spring MVC can expose CORS to a frontend on a specific origin. Suppose:

```text
Frontend: http://localhost:5173
Backend:  http://localhost:8080
```

The two URLs have different ports, so they are **cross-origin**.

### Public read-only endpoint example

```java
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.List;

@RestController
public class ProductController {

    @CrossOrigin(origins = "http://localhost:5173")
    @GetMapping("/api/products")
    public List<String> products() {
        return List.of("Pen", "Notebook");
    }
}
```

If the project has Spring Web MVC and no other filter/security layer blocks CORS beforehand, the annotation above lets Spring handle eligible CORS requests for that handler. **Do not mechanically use `@CrossOrigin(origins = "*")` on APIs returning private data.** And **CORS does not replace permission checks**.

### Centralized configuration example

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class WebCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("http://localhost:5173")
            .allowedMethods("GET", "POST", "PUT", "DELETE", "OPTIONS")
            .allowedHeaders("Content-Type", "Authorization", "If-Match")
            .exposedHeaders("ETag", "Retry-After", "X-Request-ID")
            .maxAge(600);
    }
}
```

This configuration **does not enable credentials**. If the API uses session cookies or cross-origin credentials, you must explicitly design a policy allowing specific origins and `allowCredentials(true)` in the appropriate configuration context, along with CSRF/auth protections and cookie attributes. Do not combine wildcard origins with credentialed access.

### With Spring Security

If a **security filter chain** rejects preflight before CORS logic runs, `OPTIONS` may receive `401`/`403` and the browser will not send the main request. When using Spring Security, integrate **CORS processing in the proper order** for your framework version and application configuration, and never disable CSRF/auth carelessly.

**Do not assume Spring MVC configuration alone is always sufficient** if an API gateway, reverse proxy, service mesh, or CDN sits in front. Whatever component actually emits the response—including error responses—must apply the proper CORS policy if the browser needs to read that response.

## 18. JavaScript Fetch: handling status and CORS properly

### Public API, not sending cookies

```js
async function loadProducts() {
  let response;
  try {
    response = await fetch('https://api.example.test/v1/products', {
      method: 'GET',
      credentials: 'omit',
      headers: { Accept: 'application/json' }
    });
  } catch (error) {
    // Could be CORS, network, TLS, CSP, mixed content, or aborted.
    return { kind: 'no_readable_response', reason: String(error) };
  }

  if (!response.ok) {
    return { kind: 'http_error', status: response.status };
  }

  const mediaType = response.headers.get('Content-Type') || '';
  if (!mediaType.includes('application/json')) {
    return { kind: 'unexpected_media_type', mediaType };
  }
  return { kind: 'success', data: await response.json() };
}
```

**Note:** A rejected `fetch` **does not allow you to conclude** specifically whether the server returned `403`, `500`, or no response at all. You need Network/Console and logs at the gateway/backend layers.

### API with session cookie

```js
async function loadCurrentAccount() {
  const response = await fetch('https://api.example.test/account/me', {
    credentials: 'include',
    headers: { Accept: 'application/json' }
  });

  if (response.status === 401) {
    return { kind: 'authentication_required' };
  }
  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }
  return response.json();
}
```

This snippet assumes **the browser has been granted CORS permission to read the response**, the API/cookie are configured accordingly, and a successful response is JSON. On a CORS error, `fetch` can reject **before code inspects `response.status`**; therefore, the caller also needs `try/catch` at the application layer.

### Reading `Retry-After` on error responses

```js
const response = await fetch('https://api.example.test/reports');
if (response.status === 429 || response.status === 503) {
  const retryAfter = response.headers.get('Retry-After');
  console.log('Retry-After:', retryAfter);
  // Server must expose Retry-After in CORS for JS to read it.
}
```

When retrying a request, you must also consider method/idempotency, retry count, deadlines, and backoff. **Valid CORS does not mean a data-creating `POST` can be retried unconditionally.**

## 19. Using `curl` to inspect headers, not to replace browser tests

`curl` is a non-browser HTTP client and **does not enforce SOP/CORS like browser Fetch JavaScript**. Even so, it can be used to observe exactly how the server responds to an `Origin` header.

### Testing a basic request

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json' \
  https://api.example.test/v1/products
```

In the response, observe ACAO and relevant fields:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"items":[]}
```

### Testing preflight

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

Verify the response contains:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

The `example.test` hosts are **illustrative domains**; replace them with an authorized test environment. **Curl receiving `200` does not prove the browser can also read the JSON**, and manually setting `Origin` in curl does not prove the user is authorized by the browser.

### Java `HttpClient` also does not replace browser CORS

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CorsDiagnosticClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products"))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Body: " + response.body());
    }
}
```

`java.net.http.HttpClient` does not block reading HTTP responses under browser CORS, yet **it is still subject to TLS/network, HTTP protocol, and server authentication/authorization**. Browser tests remain necessary to verify cross-origin Fetch flows.

## 20. DevTools: distinguishing CORS errors from HTTP errors and network errors

In Chrome/Firefox/Edge DevTools, open **Network** and **Console**, then determine:

| Observation | What to ask? |
|---|---|
| **Page origin** | What is `window.location.origin` of the running document? |
| **Request URL** | Which origin does the target URL belong to after resolving relative paths and redirects? |
| **Request method** | `GET`, `POST`, `PUT`, or preflight `OPTIONS`? |
| **Request `Origin`** | Which origin did the browser send? Is it `null`? |
| **Preflight** | Was there an `OPTIONS` before the main request? Are its status and CORS headers valid? |
| **Response `Access-Control-Allow-Origin`** | Does a specific origin match or is `*` used? |
| **Credentials** | Are Fetch mode, cookie policy, specific ACAO, and ACAC aligned? |
| **Allow-Methods/Allow-Headers** | Did preflight allow the exact method and header names? |
| **Expose-Headers** | Is code allowed to read `ETag`/`Retry-After`/`Content-Range`? |
| **HTTP status** | Did the server actually return `200`/`401`/`403`/`500`, or did Fetch receive no readable response? |
| **Redirect chain** | Did it redirect to a different host/scheme/port? |
| **CSP/mixed content/TLS** | Did a non-CORS error cause the request to be blocked/aborted? |

### Four easily confused failures

**Case A — HTTP `401`, valid CORS**

The browser can read `response.status === 401`; address authentication rather than "fixing CORS".

**Case B — HTTP `500` missing CORS**

The server/gateway returned an error, yet JavaScript sees only a CORS error. Check CORS configuration on **error responses**, in addition to fixing the underlying backend error.

**Case C — Preflight `OPTIONS` failed**

The intended `PUT` request **was not sent** under Fetch; check whether the server handles `OPTIONS`, allows the origin/method/headers, and orders security filters properly.

**Case D — No HTTP response**

DNS, TLS handshake, TCP reset, CSP `connect-src`, HTTPS calling HTTP blocked by mixed-content policy, client abort, or timeout can also cause Fetch to reject. **Do not automatically conclude a CORS error or `504` status** solely from `TypeError: Failed to fetch`.

## 21. CORS and other security headers: do not confuse their roles

| Mechanism | Primary function | Do not use to replace |
|---|---|---|
| **SOP** | Isolates access permissions by origin | Auth, CSRF |
| **CORS** | Allows browsers to read cross-origin HTTP responses per policy | Authentication, authorization, complete CSRF protection |
| **`Content-Security-Policy: connect-src`** | Restricts Fetch/WebSocket/connection destinations via CSP | API CORS headers |
| **`Content-Security-Policy: frame-ancestors`** | Restricts other websites from embedding the document in an iframe | ACAO or `Access-Control-Allow-Methods` |
| **`X-Frame-Options`** | Legacy mechanism restricting framing | CORS |
| **`Cross-Origin-Resource-Policy` (CORP)** | Restricts certain no-CORS cross-origin resource loads | CORS read permission |
| **`Cross-Origin-Opener-Policy` (COOP)** | Manages isolation of browsing context groups | CORS |
| **`Cross-Origin-Embedder-Policy` (COEP)** | Enforces special requirements on embedded resources | CORS |
| **`SameSite` cookies** | Controls cookies in site contexts | Origin comparison or ACAO |

**Fixing CORS does not automatically fix CSP `connect-src`, TLS, DNS, or `frame-ancestors` errors.** These errors may appear near one another in the Console, yet they belong to different control steps.

### HTTP version does not change CORS semantics

Example HTTP/1.1 request line:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test

```

In HTTP/2 and HTTP/3, URL/status information is represented using pseudo-headers:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/products
origin: https://app.example.test
```

Origin and CORS semantics remain unchanged; only HTTP representation/framing differs. Stream/connection errors **do not become a CORS HTTP status**.

## 22. Common misconceptions about CORS

| Incorrect claim | Accurate understanding |
|---|---|
| "CORS tells the server whether to process the request." | CORS primarily lets the browser decide response access per policy; auth/permissions are checked by the server. |
| "Different subdomain of the same company doesn't need CORS." | Different hosts are cross-origin even with the same parent domain. |
| "Frontend and backend are both on localhost so they are same-origin." | Different ports are cross-origin. |
| "Seeing `200` in Network means Fetch can definitely read the JSON." | Missing appropriate ACAO can cause the browser to block reading. |
| "Being blocked by CORS means the request never reached the server." | For non-preflight requests, the request may already have been sent and processed. |
| "Every cross-origin request triggers a preflight." | No; it depends on method, headers, content type, and Fetch rules. |
| "`GET` never preflights." | A `GET` with an `Authorization` header can require preflight. |
| "`POST` definitely preflights." | A `POST` with safelisted headers/content type may not need preflight. |
| "Preflight `204` proves `PUT` will succeed." | It only confirms CORS conditions; it does not guarantee auth or business outcome. |
| "`Access-Control-Allow-Methods` grants permission to use PUT." | It is for CORS; the server must still authenticate, authorize, and verify resource methods. |
| "ACAO accepts multiple comma-separated origins." | ACAO holds a single matching origin or `*` per rules; use an allowlist/dynamic response. |
| "ACAO `*` works for Fetch with `credentials: 'include'`." | The browser does not allow reading a credentialed CORS response with a wildcard. |
| "`credentials: 'include'` guarantees cookies are sent." | Cookie policy, `Domain`, `SameSite`, `Secure`, and browser privacy controls still apply. |
| "Preflight must carry cookies for the server to decide CORS." | Standard preflight does not send credentials; the server configures CORS policy independently. |
| "`Authorization` with a token means CORS isn't needed." | A token does not replace the CORS check; the header also typically triggers preflight. |
| "`Access-Control-Expose-Headers` lets JS read every header, including Set-Cookie." | `Set-Cookie` is a forbidden response header in Fetch; it cannot be exposed that way. |
| "`Vary: Origin` replaces permission checks." | `Vary` serves caching; auth/permissions must be checked separately. |
| "CORS stops all CSRF." | Some cross-site requests can still be sent and cause side effects; CSRF defenses are needed. |
| "`Origin` is a trustworthy credential." | Curl/server-side clients can forge it; it does not prove identity. |
| "Enabling `mode: 'no-cors'` lets you read the data." | An opaque response hides the real body/status. |
| "`response.status === 0` is HTTP 0 from the server." | In Fetch this can be an opaque filtered response, not an HTTP status. |
| "CORS opens permission to read iframe DOM." | DOM SOP is separate from the HTTP response CORS mechanism. |
| "CORS is configured properly on the controller so all errors are readable." | Error responses emitted by security filters/gateways also need CORS headers checked. |
| "Curl reading the API proves browser CORS works." | Curl does not enforce browser CORS like Fetch. |
| "Switching from HTTP/1.1 to HTTP/2 eliminates CORS." | CORS is based on origin and Fetch policy, independent of text status lines. |

## 23. Practice scenarios and answers

**Scenario 1 — Two local origins.** Frontend runs on `http://localhost:5173`, backend on `http://localhost:8080`. Why can `fetch('/api')` and `fetch('http://localhost:8080/api')` behave differently?

**Answer:** `/api` is resolved against the page's origin/base URL (usually `:5173`), while the absolute URL `:8080` has a different port and is cross-origin. If there is a dev proxy on `:5173`, the relative call can be forwarded by the proxy server.

**Scenario 2 — Server `200`, app errors.** The API returns JSON `200` without ACAO. Can Fetch on another origin read the body?

**Answer:** No, if the browser CORS check fails. The HTTP request may have succeeded, but the script is not allowed to read the response.

**Scenario 3 — Valid CORS, status `401`.** The API returns a valid `Access-Control-Allow-Origin` and `401 Unauthorized`. What does the frontend receive?

**Answer:** If CORS conditions are met, JavaScript receives a `Response` with `status === 401` and handles authentication. CORS does not turn `401` into `200`.

**Scenario 4 — `GET` with `Authorization`.** Might the browser send `OPTIONS` first?

**Answer:** Yes. The `Authorization` header is not in the normal CORS-safelisted set, so it can trigger preflight.

**Scenario 5 — `POST` JSON.** The browser sends `Content-Type: application/json` to a cross-origin API. Why is there a preflight?

**Answer:** `application/json` is not among the three media types commonly safelisted for `Content-Type` in CORS; the browser performs a preflight when required.

**Scenario 6 — Preflight succeeds.** The server returns `204` with matching ACAO, ACAM, and ACAH for `PUT`. Is the main request guaranteed to return `200`?

**Answer:** No. The main request can still return `401`, `403`, `409`, `500`, or another result due to API logic.

**Scenario 7 — Preflight fails.** `OPTIONS` is rejected by authentication middleware with `401` and no CORS headers. Did the browser send the business `PUT`?

**Answer:** Under the failed-preflight Fetch flow, the browser **does not send the main `PUT` request**. CORS preflight must be handled at the appropriate layer.

**Scenario 8 — ACAO list.** The backend returns `Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test`. Is that valid syntax to allow two origins?

**Answer:** No. Check an allowlist and return **one specific origin** matching the request, or a wildcard when conditions permit.

**Scenario 9 — Public API.** A public endpoint that sends no credentials wants multiple websites to read it. Can `Access-Control-Allow-Origin: *` be used?

**Answer:** Yes, provided other CORS requirements are met and it is not designed for credentialed responses. The backend must still control public data and permitted methods.

**Scenario 10 — Session cookie.** The frontend uses `credentials: 'include'`; the API returns `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`. Can JavaScript read it?

**Answer:** No; wildcard ACAO is invalid for credentialed CORS responses.

**Scenario 11 — Credentialed preflight.** The browser plans to send cookies on the main request. Can authentication rely on cookies in the `OPTIONS` preflight?

**Answer:** It should not. Standard CORS preflight **does not send credentials**; the server must handle CORS policy separately and check permissions when the main request arrives.

**Scenario 12 — Reading ETag.** The API returns an ETag in a CORS response, yet `response.headers.get('ETag')` returns `null`. What is one likely cause?

**Answer:** The header has not been exposed with `Access-Control-Expose-Headers: ETag`, even though the body is readable.

**Scenario 13 — Set-Cookie.** Can adding `Access-Control-Expose-Headers: Set-Cookie` allow browser JS to read cookie values via `response.headers`?

**Answer:** No. `Set-Cookie` is a forbidden response-header name in Fetch and cannot be exposed that way.

**Scenario 14 — Shared cache.** A server reflects valid origins into ACAO without `Vary: Origin`. What is the risk?

**Answer:** A cache could serve a response containing one origin's ACAO to a request from a different origin. Proper vary/cache configuration is needed when the response depends on `Origin`, along with separate protection for personal data.

**Scenario 15 — `no-cors`.** The frontend adds `mode: 'no-cors'` and sees `status === 0`. Did the server return HTTP status 0?

**Answer:** No. This may be a Fetch `opaque` response; JavaScript cannot read the real HTTP status/body.

**Scenario 16 — Form POST.** A cross-origin page submits an HTML form to an API using cookie/session auth. Does CORS automatically prevent side effects?

**Answer:** Not guaranteed. CORS does not replace auth/authorization checks and CSRF protections.

**Scenario 17 — Redirect.** The initial API has valid ACAO but redirects to another host. Why does the browser still error?

**Answer:** The redirect destination URL has a different origin/policy, and the entire Fetch flow must satisfy CORS/redirect rules. Inspect the final request and redirect chain.

**Scenario 18 — Java backend.** Spring MVC already has `@CrossOrigin`, yet preflight still returns `401` at the gateway. Is fixing only the controller enough?

**Answer:** Not necessarily. A gateway or security filter can block before reaching the controller; CORS must be handled at the proper response/preflight layer.

**Scenario 19 — Curl succeeds.** `curl -i` reads JSON from the API normally, while the browser reports CORS. What differs?

**Answer:** Curl does not enforce browser SOP/CORS checks. Inspect the request `Origin`, response ACAO, preflight, and credentials in the browser.

**Scenario 20 — Masked `500` error.** The API returns `500`, but the error response lacks ACAO; the app only receives a TypeError. Can JavaScript code conclude it was HTTP `500`?

**Answer:** Not from the Fetch exception alone. Check Network/gateway logs to verify the real HTTP response, then fix both the backend error and CORS configuration on error responses where appropriate.

## 24. Checklist for designing and debugging CORS

Before implementing or troubleshooting CORS:

1. **Identify the exact origins** of the page and API: scheme, host, effective port.
2. **Identify the goal:** reading an HTTP response with Fetch, embedding images, manipulating an iframe DOM, or submitting a form?
3. **Determine browser request mode and credentials mode**; do not switch to `no-cors` to evade checks.
4. **Determine whether preflight occurs** based on method, headers, and content type.
5. **Validate request `Origin`** against a server allowlist; compare completely, avoiding naive substring checks.
6. **Return a valid ACAO:** specific allowed origin or wildcard under appropriate conditions.
7. **For credentials**, use a specific ACAO and `Access-Control-Allow-Credentials: true` when required, and verify cookie/auth/CSRF.
8. **For preflight**, respond accurately with `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers`, and do not let filters block `OPTIONS` improperly.
9. **For actual responses**, including `401`/`403`/`500`, apply CORS when the frontend needs to read status and body.
10. **If scripts need extra headers**, expose `ETag`, `Retry-After`, `Content-Range`, or request IDs as needed; do not attempt to expose `Set-Cookie`.
11. **Configure caching**, `Vary: Origin` when ACAO varies by origin; do not use `Vary` in place of auth or privacy controls.
12. **Check the redirect chain** and final destination origin; distinguish reverse proxies from redirects.
13. **Use DevTools** to distinguish HTTP errors from CORS failures and DNS/TLS/CSP/mixed-content errors.
14. **Use curl/Java to inspect HTTP**, but verify in a browser because those clients do not enforce SOP/CORS like Fetch.
15. **Do not reflect all origins** when enabling credentials; do not allow `Origin: null` automatically.
16. **Do not infer business outcomes from CORS:** a request may have executed even when JavaScript could not read the response.

**Conclusion:** **CORS is a controlled cross-origin HTTP response-sharing protocol in the browser**, built on top of the Same-Origin Policy. When analyzing a CORS error, what matters is not only whether the status is `200`, `401`, or `500`, but **whether the browser sent the request, whether a preflight occurred, which headers the server returned, and whether the script has permission to read the response**. Clearly distinguishing these steps helps Java APIs and frontends work properly, prevents overly permissive policies, and ensures authentication, authorization, caching, and CSRF continue to be handled at the appropriate layers.

### References

- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): CORS checks, preflight, credentials, and filtered responses.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): determining origin from a normalized URL.
- [WHATWG HTML Standard — Origin](https://html.spec.whatwg.org/multipage/browsers.html#origin): the origin model and SOP in document contexts.
- [RFC 6454 — The Web Origin Concept](https://www.rfc-editor.org/rfc/rfc6454.html): web origin definition and the `Origin` request header.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, status codes, headers, HTTP requests/responses.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Vary`, freshness, and cached response reuse.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): guide to preflight, credentials, response headers, and debugging.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): distinguishing cross-origin sends, embeds, and reads.
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API): using Fetch, modes, credentials, and response handling.
