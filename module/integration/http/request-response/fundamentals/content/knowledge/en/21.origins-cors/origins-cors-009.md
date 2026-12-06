# `Access-Control-Expose-Headers` and Response Fields Browser Code Is Allowed to Read

An API returns `200 OK`, JSON, and the header `ETag: "product-v7"`. In the browser's **Network** tab, the developer clearly sees the ETag. However, the following code can print `null`:

```js
const response = await fetch('https://api.example.test/v1/products/42');
console.log(response.status);              // 200
console.log(await response.json());        // Reads JSON if CORS is valid
console.log(response.headers.get('ETag')); // null if ETag has not been exposed
```

What happened? **The browser received the header over the network, yet did not let JavaScript read that header under CORS.** To advertise additional **response header names** to code running on another origin, the server uses:

```http
Access-Control-Expose-Headers: ETag, X-Request-ID
```

This is a mechanism to **expand the list of response headers JavaScript code may read after a response passes the CORS check**. It **does not grant permission to send request headers**, **does not alter the HTTP status**, **does not bypass authentication**, **does not grant read access to `Set-Cookie` cookies**, and **does not replace `Access-Control-Allow-Origin`**.

This lesson belongs to the **Origins and CORS** chapter of the **HTTP request–response fundamentals** module. We will go from URLs, origins, HTTP methods, statuses, headers, and bodies to caching, redirects, content negotiation, transport errors, Fetch/XHR practice, Java Spring, and CLI tools.

> **Quick reminder:** ACAO specifies the **origin permitted to read the response**; **`Access-Control-Expose-Headers` (ACEH)** specifies **which additional response header names may be read**. `Access-Control-Allow-Headers` (ACAH) serves **intended request header names** in preflight; the three are distinct.

## 1. Why can JSON be read while ETag cannot?

Consider a frontend:

```text
Page: https://app.example.test/dashboard
API:  https://api.example.test/v1/products/42
```

The two URLs have **different hosts**, so they are **cross-origin**, even though they typically share a schemeful site. For HTTP(S) URLs, origin is the tuple **scheme, hostname, effective port**; path and query do not belong to the origin.

The browser sends:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

The server returns:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/json
ETag: "product-v7"
X-Request-ID: req-481
Cache-Control: public, max-age=60

{"id":42,"name":"Fountain pen"}
```

When ACAO and other CORS conditions are valid, the browser lets the frontend read **status**, **JSON body**, and the **CORS-safelisted** response headers. However, **`ETag` and `X-Request-ID` are not on the default-readable response header list**, so `response.headers.get(...)` can return `null`.

If the server adds:

```http
Access-Control-Expose-Headers: ETag, X-Request-ID
```

then JavaScript can read those two field names on the CORS-permitted response.

**Seeing a header in DevTools does not mean the header is accessible from `Response.headers`.** DevTools inspects the HTTP exchange; JavaScript receives a **filtered response** under Fetch rules.

## 2. Three distinct permission layers on a response

Distinguish:

| Layer | Question | Mechanism |
|---|---|---|
| **HTTP** | What status, headers, and body did the server return? | HTTP/1.1, HTTP/2, HTTP/3 semantics |
| **CORS response access** | May a cross-origin script receive/read the response? | `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, and CORS check |
| **CORS header exposure** | Which **response header names** may the script read? | Seven CORS-safelisted response headers plus valid `Access-Control-Expose-Headers` |

Example of a valid CORS response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag, X-Request-ID
Content-Type: application/json
ETag: "v7"
X-Request-ID: req-481

{"ok":true}
```

The frontend can read `response.status` and the JSON body **without needing separate expose names for status/body**. ACEH affects only the **readability of response headers** via APIs like `Response.headers` or `XMLHttpRequest.getResponseHeader()`.

### ACEH does not authorize an origin by itself

If the server returns only:

```http
HTTP/1.1 200 OK
Access-Control-Expose-Headers: ETag
ETag: "v7"
Content-Type: application/json

{"ok":true}
```

**without a valid ACAO**, the browser can block JavaScript from reading the entire response. **ACEH does not replace ACAO** and does not turn a CORS failure into an accessible response.

## 3. The seven CORS-safelisted response headers

Per WHATWG Fetch, for a **CORS-filtered response**, the response header names **readable by default** are typically:

| Header name | Typical content | Example |
|---|---|---|
| **`Cache-Control`** | Representation caching rules | `private, no-store` |
| **`Content-Language`** | Content language | `vi` |
| **`Content-Length`** | Content length per HTTP semantics | `248` |
| **`Content-Type`** | Representation media type | `application/json; charset=utf-8` |
| **`Expires`** | Freshness expiration timestamp | `Wed, 02 Dec 2026 10:00:00 GMT` |
| **`Last-Modified`** | Modification time validator | `Sun, 29 Nov 2026 09:00:00 GMT` |
| **`Pragma`** | Legacy/compatibility cache field | `no-cache` |

**Exactly those seven names** are the list to remember; do not add `ETag`, `Location`, or `Retry-After` to the safelist simply because they are very common.

### No separate expose needed for `Content-Type`

```js
const response = await fetch('https://api.example.test/v1/products');
console.log(response.headers.get('Content-Type')); // Readable if header exists and CORS passes
```

This does not mean the server is **forced** to return `Content-Type`. If the header is absent from the response, the result will still be `null`.

### A safelisted response header can still appear missing

There are at least three reasons `null` can occur:

1. The server/proxy **did not emit** that header.
2. Fetch returned an **opaque/filtered response** that hides headers from scripts.
3. For a non-safelisted header, the server **did not expose** that name.

Do not conclude with certainty "the server didn't send the header" from a single `headers.get(name) === null`.

## 4. Syntax of `Access-Control-Expose-Headers`

The ACEH response header contains a **list of response field names**:

```http
Access-Control-Expose-Headers: ETag, X-Request-ID, Retry-After
```

Example for a partial-download API:

```http
Access-Control-Expose-Headers: Content-Range, Accept-Ranges, ETag
```

Example for a paginated API:

```http
Access-Control-Expose-Headers: Link, X-Total-Count
```

Syntax points:

- Each item is a **response header name**, not a value.
- HTTP header names are **case-insensitive**. `etag` and `ETag` are the same field name.
- Multiple names can be listed separated by commas per field-list syntax.
- **Do not include colons/values** in ACEH items.
- A `*` value has wildcard meaning **depending on credentials mode**; it does not always mean "every header".
- Headers **forbidden** for Fetch remain unreadable by JS even if listed in ACEH.

### Incorrect and correct examples

```http
# WRONG: these are actual header contents, not a list of names.
Access-Control-Expose-Headers: ETag: "v7", Retry-After: 30
```

```http
# CORRECT: list only header names.
Access-Control-Expose-Headers: ETag, Retry-After
```

The server still sends `ETag: "v7"` and `Retry-After: 30` **in their own header fields** when that data is needed.

## 5. Basic practice: reading `ETag` and `X-Request-ID`

### Request

```js
async function loadProduct(id) {
  const response = await fetch(
    'https://api.example.test/v1/products/' + encodeURIComponent(id),
    { headers: { Accept: 'application/json' } }
  );
  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }
  return {
    product: await response.json(),
    etag: response.headers.get('ETag'),
    requestId: response.headers.get('X-Request-ID')
  };
}
```

### Response

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag, X-Request-ID
Vary: Origin
Content-Type: application/json
ETag: "product-v7"
X-Request-ID: req-481
Cache-Control: private, no-store

{"id":42,"name":"Fountain pen"}
```

When the CORS response is valid, JavaScript can receive:

```js
{
  product: { id: 42, name: 'Fountain pen' },
  etag: '"product-v7"',
  requestId: 'req-481'
}
```

**The ETag includes quotation marks** in a serialized entity tag. Do not strip the quotes when reusing it in `If-Match`; the server must receive the validator per HTTP syntax.

> In this example, `Cache-Control: private, no-store` merely illustrates choosing not to store private data in caches; for public catalog data, the server might pick a different caching policy. **ACEH is not a caching toggle.**

## 6. ACEH differs from `Access-Control-Allow-Headers` in data direction

This is a misconception to eliminate:

| Header | Where does it appear? | Purpose |
|---|---|---|
| **`Access-Control-Request-Headers`** | Preflight **request** | Browser states **request header names** it intends to send |
| **`Access-Control-Allow-Headers`** | Preflight **response** | Server permits those **request header names** |
| **`Access-Control-Expose-Headers`** | **Actual CORS response** | Server permits JS to read extra **response header names** |

For example, a frontend wants to use ETag to prevent overwriting data:

1. `GET` returns `ETag: "product-v7"` and ACEH lets JS **read ETag from the response**.
2. Frontend sends `PUT` with **request header** `If-Match: "product-v7"`.
3. Because `PUT` and `If-Match` are not CORS-safelisted, the browser usually sends a preflight with `Access-Control-Request-Headers: if-match, content-type`.
4. The server uses **`Access-Control-Allow-Headers: If-Match, Content-Type`** to permit **sending those two request header names**.
5. The backend processes `If-Match` on the **actual PUT**, returning `200` or `412 Precondition Failed`.

**ACEH does not grant permission to send `If-Match`. ACAH does not make `ETag` readable.** The two headers sit in opposite directions of HTTP.

## 7. Full flow: `GET` receives ETag, `PUT` sends If-Match

```mermaid
sequenceDiagram
    participant F as Frontend JS
    participant B as Browser
    participant A as API
    F->>B: GET /products/42
    B->>A: GET + Origin
    A-->>B: 200 + ETag + ACAO + ACEH
    B-->>F: JSON and ETag readable
    F->>B: PUT JSON + If-Match
    B->>A: OPTIONS + Origin + ACRM/ACRH
    A-->>B: 204 + ACAO/ACAM/ACAH
    B->>A: PUT + If-Match + JSON
    alt ETag still matches
        A-->>B: 200 + new ETag + ACAO/ACEH
        B-->>F: Update succeeded
    else ETag is stale
        A-->>B: 412 + ACAO
        B-->>F: Precondition failed
    end
```

### Step A — GET

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "product-v7"
Content-Type: application/json

{"id":42,"name":"Fountain pen"}
```

### Step B — Preflight for PUT

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, if-match

```

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, If-Match
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

### Step C — Actual PUT

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
If-Match: "product-v7"
Content-Type: application/json

{"name":"Blue fountain pen"}
```

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "product-v8"
Content-Type: application/json

{"id":42,"name":"Blue fountain pen"}
```

**Technical note:** `If-Match` uses a strong validator per HTTP rules; do not use a weak ETag as a strong write validator. The actual PUT still needs authentication/authorization and resource validation independently of CORS.

## 8. `ETag`, `Last-Modified`, and conditional requests

`Last-Modified` is a **CORS-safelisted response header**, so JS can read it without ACEH if the header is actually present and CORS passes. Conversely, **`ETag` is not safelisted** and usually must be exposed.

| Validator | Response header | CORS-safelisted? | Revalidation request |
|---|---|---|---|
| Entity tag | `ETag` | **No** | `If-None-Match`, `If-Match` |
| Modification timestamp | `Last-Modified` | **Yes** | `If-Modified-Since`, `If-Unmodified-Since` |

Example:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "catalog-v17"
Last-Modified: Sun, 29 Nov 2026 09:00:00 GMT
Cache-Control: private, max-age=60
Content-Type: application/json

{"items":[]}
```

JavaScript can read both `ETag` and `Last-Modified` once ACAO is valid. With a conditional request:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v17"

```

The API can return `304 Not Modified` if the representation has not changed. However, **the browser HTTP cache may perform revalidation automatically and supply a cached merged response to Fetch**, so the `response.status` seen by the application is not necessarily always `304`. Distinguish *HTTP exchanged on the Network* from the *Response supplied by Fetch to JS*.

If a script **explicitly sets** `If-None-Match` on a cross-origin Fetch, that header is not CORS-safelisted and may trigger preflight; do not think "reading ETag via ACEH" automatically permits sending all conditional request headers.

## 9. `Retry-After` when the API returns `429` or `503`

Applications often want to read when to retry after rate limiting or maintenance. `Retry-After` **is not** among the seven CORS-safelisted response headers.

```http
HTTP/1.1 429 Too Many Requests
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Retry-After, X-Request-ID
Retry-After: 30
X-Request-ID: req-429
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Rate limit reached","status":429}
```

Frontend:

```js
const response = await fetch('https://api.example.test/v1/search');

if (response.status === 429) {
  const retryAfter = response.headers.get('Retry-After');
  console.log('Retry-After:', retryAfter); // "30" if exposed
}
```

### `Retry-After` values come in two forms

| Value | Meaning |
|---|---|
| `Retry-After: 30` | Wait approximately **30 seconds**, not 30 ms |
| `Retry-After: Wed, 02 Dec 2026 10:00:00 GMT` | HTTP-date timestamp for considering retry |

Do not automatically retry any `POST` or `PUT` upon seeing `429`/`503`: you must evaluate **idempotency, whether the request may have caused side effects, backoff, jitter, and retry limits**. ACEH only lets you **read the header**, not decide whether retrying is safe.

### Minimal parser example

```js
function secondsUntilRetry(value, nowMillis = Date.now()) {
  if (value == null) return null;
  const raw = value.trim();
  if (/^[0-9]+$/.test(raw)) {
    const seconds = Number(raw);
    return Number.isSafeInteger(seconds) ? seconds : null;
  }
  const time = Date.parse(raw);
  return Number.isNaN(time) ? null : Math.max(0, Math.ceil((time - nowMillis) / 1000));
}
```

This is only an illustrative parser. Production applications also need delay caps, clock-skew handling, and safe retry strategies.

## 10. `Content-Range` and `Accept-Ranges` in partial downloads

For a `GET` carrying `Range: bytes=0-499`, the server can return **`206 Partial Content`**:

```http
GET /files/video.bin HTTP/1.1
Host: media.example.test
Origin: https://app.example.test
Range: bytes=0-499

```

```http
HTTP/1.1 206 Partial Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Range, Accept-Ranges, ETag
Accept-Ranges: bytes
Content-Range: bytes 0-499/2000
Content-Type: application/octet-stream
Content-Length: 500
ETag: "video-v4"

[500 binary bytes — illustrative example]
```

The browser can read `Content-Length` by default (since it is safelisted). Yet `Content-Range`, `Accept-Ranges`, and `ETag` require ACEH if the script needs those values.

```js
const response = await fetch('https://media.example.test/files/video.bin', {
  headers: { Range: 'bytes=0-499' }
});
console.log(response.status); // 206 if response is allowed to be read
console.log(response.headers.get('Content-Length')); // "500" if present
console.log(response.headers.get('Content-Range'));  // "bytes 0-499/2000" if exposed
```

A valid **single byte range** can be a CORS-safelisted request header. Multi-range or non-safelisted values can trigger preflight. **Do not assume "`Range` always skips OPTIONS".**

### `416 Range Not Satisfiable`

```http
HTTP/1.1 416 Range Not Satisfiable
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Range
Content-Range: bytes */2000
Content-Length: 0

```

If the frontend needs the representation size to adjust its download request, ACEH helps it read `Content-Range` on the **error response**. CORS conditions on the `416` response must still be valid; ACEH does not turn HTTP `416` into `206`.

## 11. Pagination: `Link` and `X-Total-Count`

An API can return pagination metadata:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Link, X-Total-Count
Link: </v1/products?page=3>; rel="next"
X-Total-Count: 245
Content-Type: application/json

{"items":[{"id":17,"name":"Notebook"}]}
```

Frontend:

```js
const response = await fetch('https://api.example.test/v1/products?page=2');
const items = await response.json();
const link = response.headers.get('Link');
const totalText = response.headers.get('X-Total-Count');
const total = totalText === null ? null : Number(totalText);
console.log({ items, link, total });
```

**`Link` and `X-Total-Count` are not in the safelist.** For `Link`, do not write a naive parser splitting by commas without understanding syntax where values can contain commas or parameters. In real APIs, you can put pagination in the JSON body instead of headers; choosing which is a contract decision, not a CORS permission issue.

**The `X-Total-Count` value is not proof of exact/authoritative data**: the server may estimate, enforce permissions, or paginate dynamically. Client code must handle `null`, `NaN`, and unexpected values.

## 12. `Location` on `201 Created` differs from redirect

The server creates a new resource:

```http
HTTP/1.1 201 Created
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Location, ETag
Location: /v1/orders/481
ETag: "order-v1"
Content-Type: application/json

{"id":481,"status":"created"}
```

Frontend:

```js
const response = await fetch('https://api.example.test/v1/orders', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ productId: 42, quantity: 1 })
});

if (response.status === 201) {
  const location = response.headers.get('Location');
  console.log('New resource:', location);
}
```

`Location` in `201` identifies the newly created resource per HTTP semantics; **it does not mean the browser must redirect automatically**. If JavaScript needs to read `Location` from a CORS response, expose that name.

### Contrast with `3xx` redirects

```http
HTTP/1.1 302 Found
Location: https://api-v2.example.test/v1/orders
Content-Length: 0

```

Browser Fetch by default may **follow redirects automatically**, applying CORS/credentials/redirect rules. `Access-Control-Expose-Headers: Location` on an intermediate response **does not guarantee JavaScript can observe the `Location` of every hop**. `Response.url` normally reflects the final URL exposed to JS when fetch succeeds, not an API to read all intermediate `Location` headers.

If the application needs to control redirects upfront, it can use `redirect: 'error'` to **reject redirects**, rather than inspecting `response.redirected` after the request may already have reached the destination.

## 13. `Content-Disposition` and download filenames

A report download API:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Disposition
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Cache-Control: private, no-store

[binary PDF content — illustrative example]
```

JavaScript can read:

```js
const response = await fetch('https://api.example.test/reports/latest');
if (!response.ok) throw new Error('HTTP ' + response.status);
const disposition = response.headers.get('Content-Disposition');
const reportBlob = await response.blob();
console.log(disposition, reportBlob.size);
```

**`Content-Disposition` is not safelisted**, so ACEH is needed if the script must extract the filename itself. If you only need the blob with a client-defined fixed filename, exposing this header is unnecessary.

### Avoid misconceptions when handling filenames

- `Content-Disposition` can include `filename` and `filename*`, with encoding/escaping that must be parsed per standards; it is not always just a string after `=`.
- Filenames from servers are **untrusted data**: sanitize when displaying/saving, stripping path traversal and dangerous characters.
- Allowing reading `Content-Disposition` does not allow downloading content if **CORS body access** or authentication fails.
- A response with `Content-Type: application/pdf` must still match the real body; ACEH does not make the body safe or well-formed.

## 14. `WWW-Authenticate` on `401` responses

A protected API may return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api", error="invalid_token"
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
```

If the CORS response is valid:

```js
const response = await fetch('https://api.example.test/me', {
  headers: { Authorization: 'Bearer <access-token>' }
});

console.log(response.status); // 401
console.log(response.headers.get('WWW-Authenticate')); // Readable if exposed
```

`WWW-Authenticate` **is not among the seven safelisted headers**, so expose it if the frontend genuinely needs to read the challenge. Yet avoid sending **tokens, session secrets, or internal details** in response headers or detailed error messages.

**Do not confuse HTTP `401 Unauthorized` with a CORS failure.** When ACAO is valid, JavaScript reads `response.status === 401`. When ACAO is missing/wrong, the script may only see a Fetch rejection and have no `Response` to access.

## 15. Rate-limit headers and request tracing

An API may return extra metadata:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: RateLimit-Limit, RateLimit-Remaining, RateLimit-Reset, X-Request-ID
RateLimit-Limit: 100
RateLimit-Remaining: 73
RateLimit-Reset: 60
X-Request-ID: req-481
Content-Type: application/json

{"items":[]}
```

JavaScript:

```js
const response = await fetch('https://api.example.test/v1/products');
const remaining = response.headers.get('RateLimit-Remaining');
const requestId = response.headers.get('X-Request-ID');
console.log({ remaining, requestId });
```

The `RateLimit-*` names in the example should be understood according to the **actual implementation contract/standard version**; headers used by systems can vary (e.g., `X-RateLimit-*`). Do not assume every server provides these fields.

**`X-Request-ID` is only diagnostic data**, not authentication or a token. Do not put sensitive info or predictable internal identifiers in request IDs when designing public APIs.

### Exposing headers via CORS can increase observability

Exposing headers helps frontends and monitoring, yet **expose only the fields truly needed**. Exposing a response header holding secret information makes that information readable by JS on permitted origins. **CORS permission does not replace access control over sensitive content.**

## 16. ACEH wildcard `*`: when does it mean "all"?

In WHATWG Fetch, `Access-Control-Expose-Headers: *` can have **wildcard semantics** when **credentials mode is not `include`**:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Access-Control-Expose-Headers: *
Content-Type: application/json
ETag: "catalog-v1"
X-Request-ID: req-100

{"items":[]}
```

For an eligible non-credentialed request, the wildcard can expose response header names **except forbidden response-header names**.

### When `credentials: 'include'`

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

In this case:

```http
Access-Control-Expose-Headers: *
```

**is not interpreted as a wildcard**; `*` is treated as a **literal header name** in the corresponding algorithm, rather than opening every header. To read `ETag`/`Retry-After`, list them explicitly:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: ETag, Retry-After
```

**The deciding factor is the credentials mode**, not whether you observe a `Cookie` on the wire. A `credentials: 'include'` request might have cookies blocked by SameSite/privacy policies, yet wildcard ACEH still does not mean "expose all".

## 17. Comparing ACAO wildcard and ACEH wildcard

| Configuration | Credentials mode is not `include` | Credentials mode is `include` |
|---|---|---|
| `Access-Control-Allow-Origin: *` | May allow reading response if other conditions pass | **Invalid** for credentialed CORS responses |
| ACAO is matching exact origin | May allow reading | Also needs ACAC `true` and other conditions |
| `Access-Control-Expose-Headers: *` | Wildcard for non-forbidden response header names | **Not a wildcard**, only literal `*` |
| `Access-Control-Expose-Headers: ETag` | Exposes ETag | Exposes ETag if the full CORS check passes |
| `Access-Control-Expose-Headers: Set-Cookie` | Does not let JS read Set-Cookie | Does not let JS read Set-Cookie |

Do not confuse `Access-Control-Allow-Headers: *` with ACEH `*`: the former is about **request names** in preflight, the latter is about **response names** readable by JavaScript. `Authorization` also has special rules in Allow-Headers and generally must be declared explicitly.

### Exact origin must match scheme, host, port

```http
Origin: https://app.example.test
```

must be permitted by matching ACAO:

```http
Access-Control-Allow-Origin: https://app.example.test
```

Do not use `https://example.test` or `http://app.example.test` solely because of the same organization/domain. CORS has no rule matching "parent domain" instead of exact origin.

## 18. `Set-Cookie`: why can't it be read even when exposed?

This is an important security exception. `Set-Cookie` is a **forbidden response-header name** in browser Fetch. This header is handled by the browser through the cookie mechanism, and is not exposed to JavaScript via `Response.headers`.

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: Set-Cookie, ETag
Set-Cookie: sid=opaque-value; Path=/; Secure; HttpOnly; SameSite=None
ETag: "account-v3"
Content-Type: application/json

{"ok":true}
```

Frontend:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
console.log(response.headers.get('Set-Cookie')); // null
console.log(response.headers.get('ETag'));       // Readable if CORS is valid
```

**There is no valid way to "enable exposing Set-Cookie" so as to read cookies from Fetch response headers.** Whether the browser accepts/stores/sends the cookie depends on credentials mode, `Domain`/`Path`/`Secure`/`SameSite`, expiry, and third-party-cookie/partitioning policies.

### Cookie-related misconceptions

- `HttpOnly` restricts JavaScript from reading the cookie via `document.cookie`; it does not replace authentication/authorization.
- Cookies are scoped by host/domain/path, not partitioned by port like SOP.
- `SameSite=None; Secure` may be needed for certain cross-site cookie contexts, yet does not guarantee third-party cookies are always allowed by browsers.
- `credentials: 'include'` does not force browsers to send cookies against policy.
- **`Access-Control-Expose-Headers` does not replace `Access-Control-Allow-Credentials`.**

For APIs requiring cookie authentication, coordinate CORS with CSRF protection and resource authorization.

## 19. `Response.type` determines which kind of response script APIs see

Browser Fetch has the concept of a **filtered response**. For JavaScript, this affects both header access and status/body readability.

| `response.type` | Typical context | Header access |
|---|---|---|
| **`basic`** | Standard same-origin response | Headers generally readable, except forbidden response-header names |
| **`cors`** | Cross-origin response that passed CORS | Only safelisted and explicitly exposed headers (or valid wildcard) |
| **`opaque`** | Certain `mode: 'no-cors'` requests | Headers hidden; status `0`; body unreadable |
| **`opaqueredirect`** | Certain `redirect: 'manual'` cases | Redirect headers/status not exposed like a normal response |
| **`error`** | Synthetic response objects representing network errors | Not a server-readable HTTP response |

### Proper logging example

```js
async function inspectResponse(url) {
  try {
    const response = await fetch(url);
    console.log('type:', response.type);
    console.log('status:', response.status);
    console.log('content-type:', response.headers.get('Content-Type'));
    console.log('etag:', response.headers.get('ETag'));
  } catch (error) {
    console.log('Fetch rejected; no Response to read:', String(error));
  }
}
```

**A CORS failure generally causes the Fetch Promise to reject** instead of returning a `Response` with `status === 403`. Never infer an HTTP status solely from `TypeError: Failed to fetch`; that can also be DNS, TLS, CSP, mixed content, abort, or connection failure.

## 20. `mode: 'no-cors'` is not a way to read hidden headers

Sometimes a developer tries:

```js
const response = await fetch('https://api.example.test/private', {
  mode: 'no-cors'
});
console.log(response.type); // Usually 'opaque'
console.log(response.status); // 0 on an opaque filtered response
console.log(response.headers.get('ETag')); // null
```

**`no-cors` does not allow JavaScript to read additional headers.** It generally returns an **opaque response** where the actual HTTP status, headers, or body cannot be read like a valid CORS response. `status === 0` in this example **is not an HTTP 0 status from the server**.

Changing the request mode also imposes restrictions on allowed methods and headers. Do not use `no-cors` to "fix" `Access-Control-Expose-Headers` issues; fix the server-side CORS policy if the origin is trusted and needs to read data.

## 21. `XMLHttpRequest` is also subject to CORS header filtering

With cross-origin XHR:

```js
const xhr = new XMLHttpRequest();
xhr.open('GET', 'https://api.example.test/v1/products/42');

xhr.onload = () => {
  console.log('HTTP status:', xhr.status);
  console.log('Content-Type:', xhr.getResponseHeader('Content-Type'));
  console.log('ETag:', xhr.getResponseHeader('ETag'));
};

xhr.onerror = () => console.log('CORS/network failure');
xhr.send();
```

If the actual response has valid ACAO yet **does not expose ETag**, `xhr.getResponseHeader('ETag')` can return `null` even though DevTools shows ETag. Once the server adds `Access-Control-Expose-Headers: ETag`, XHR can read it.

`getAllResponseHeaders()` is also governed by rules withholding filtered/forbidden header names. **Do not expect XHR to be a way around Fetch restrictions.**

## 22. Response status and body do not need to be listed in ACEH

What browser code can read when a CORS response is valid:

```js
const response = await fetch('https://api.example.test/v1/products');

console.log(response.ok);         // true if HTTP status is 2xx
console.log(response.status);     // e.g., 200, 401, 404, 500 if response is readable
console.log(response.url);        // Final URL of the supplied response
console.log(response.redirected); // Did it follow a redirect?
console.log(response.headers.get('Content-Type'));
const body = await response.text();
```

There is no need for `Access-Control-Expose-Headers: status, body` — **status and body are not HTTP response header names**.

### `204 No Content` and `HEAD`

`204` has no content body; `HEAD` also carries no response content body per HTTP semantics. ACEH can expose metadata headers on these responses, yet **does not cause a body to exist**.

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: X-Request-ID
X-Request-ID: req-204

```

JavaScript:

```js
const response = await fetch('https://api.example.test/operations/481', {
  method: 'DELETE'
});
if (response.status === 204) {
  console.log(response.headers.get('X-Request-ID'));
  // Do not call response.json() when there is no JSON body.
}
```

Cross-origin `DELETE` usually requires preflight in CORS mode; that is a matter **prior to the actual request**, separate from exposing headers on the actual `204`.

## 23. Preflight `OPTIONS` does not use ACEH to permit request headers

Suppose the frontend sends `PUT` with JSON and `If-Match`. Browser preflight:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type, if-match

```

Server returns:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Content-Type, If-Match
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**The header set needed on preflight is ACAO, ACAM, ACAH, and matching credentials conditions.** Do not add ACEH to "let the request send Content-Type/If-Match": ACEH controls **reading response headers**, not permission to send request headers.

Afterward, the actual `PUT` returns:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "product-v8"
Content-Type: application/json

{"id":42,"name":"Blue pen"}
```

Here ACEH lets the frontend read the **new ETag**, for example to use on the next update.

### Preflight cache is not ACEH cache

`Access-Control-Max-Age` governs browser caching of the **preflight result** within applicable limits. `Cache-Control`/`Vary` govern **HTTP representation caching**. ACEH **does not make preflight cached**, does not define JSON lifetime, and does not replace ETag validators.

## 24. CORS error responses also need expose when clients read error metadata

A frontend may want to read `Retry-After` on `429`, `WWW-Authenticate` on `401`, or a request ID on `500`.

| HTTP status | Header to read | Common policy |
|---|---|---|
| `200 OK` | `ETag` | `Access-Control-Expose-Headers: ETag` |
| `201 Created` | `Location` | `Access-Control-Expose-Headers: Location` |
| `206 Partial Content` | `Content-Range` | `Access-Control-Expose-Headers: Content-Range` |
| `401 Unauthorized` | `WWW-Authenticate` | `Access-Control-Expose-Headers: WWW-Authenticate` |
| `412 Precondition Failed` | `ETag` if server emits new validator | `Access-Control-Expose-Headers: ETag` |
| `416 Range Not Satisfiable` | `Content-Range` | `Access-Control-Expose-Headers: Content-Range` |
| `429 Too Many Requests` | `Retry-After` | `Access-Control-Expose-Headers: Retry-After` |
| `503 Service Unavailable` | `Retry-After`, `X-Request-ID` | Expose both names when needed |

**ACEH only works when the actual error response also passes CORS.** A `500` generated by an API gateway without ACAO can prevent JS from reading status/body/`Retry-After`, even if the Java controller configured exposed headers on other responses.

### Gateway error example

```http
HTTP/1.1 503 Service Unavailable
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Retry-After, X-Request-ID
Retry-After: 30
X-Request-ID: edge-503-11
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Temporarily unavailable","status":503}
```

This response lets the frontend read HTTP `503` and retry metadata; **it does not mean automatic retry is safe**. Gateways should limit disclosed details to permitted origins.

## 25. `Vary: Origin`, caching, and response variants

A server might serve two frontends:

```text
Origin: https://app.example.test
  -> ACAO: https://app.example.test

Origin: https://admin.example.test
  -> ACAO: https://admin.example.test
```

If the response is cached and ACAO varies by `Origin`, consider:

```http
Vary: Origin
```

so HTTP caches do not mistakenly serve a variant intended for one origin to another. For sensitive per-user responses, appropriate **HTTP cache controls** such as `Cache-Control: private` or `no-store` are needed; **`Vary: Origin` does not replace authorization or per-user data partitioning**.

### ACEH does not create caching permission

```http
Access-Control-Expose-Headers: ETag
Cache-Control: private, max-age=60
ETag: "user-v7"
```

These headers perform three distinct jobs:

1. ACEH: JavaScript can **read ETag** if CORS is valid.
2. Cache-Control: Caches handle freshness / stored object rules.
3. ETag: Validator for revalidation / conditional requests.

**Do not infer that exposing ETag forces the browser to cache using ETag**, or that every response will be stored by public caches.

### CORS and `304 Not Modified`

When the HTTP cache automatically revalidates a representation, Network may show `304` while Fetch supplies the stored representation. Inspect **cache policy, `Vary`, combined response headers, and the actual Fetch result**. ACEH on the response read by the script remains a condition for exposing `ETag` when present; do not assume every `304` is directly observable by JS.

## 26. Security: expose only what is needed, do not turn headers into a leak channel

Headers can contain **technical or sensitive** information. For example, avoid advertising unnecessarily to the frontend:

- Internal server node IDs or private topology.
- Debug stack traces or secret IDs in custom response headers.
- Access tokens, session secrets, or internal tokens carrying authentication power.
- Information about other users via header metadata.

**`Access-Control-Expose-Headers` does not make a sensitive header safe.** If CORS permits an origin to read a response, code running in that origin (including XSS) can access exposed headers.

### CORS is not authentication or CSRF protection

CORS does not decide whether a user is authorized to read/modify a resource. Another website can make the browser send certain side-effecting requests such as HTML form POSTs under matching cookie conditions, even when it is not permitted to read the response.

The API still needs:

- Authentication and authorization on the server.
- CSRF protection for session-cookie models and side-effecting operations.
- Appropriate `Secure`, `HttpOnly`, and `SameSite` cookie attributes.
- Validation of content type, request bodies, and HTTP preconditions.
- Appropriate rate limiting, logging, and error disclosure.

**Do not use the absence of ACEH as a mechanism to protect secret data** if that data is already in the body or the server still allows non-browser clients to access it. ACAO/ACEH are browser visibility controls, not replacements for API access control.

## 27. JavaScript Fetch: handling missing headers properly

A client should neither assume every error is CORS nor blindly parse nonexistent headers:

```js
async function fetchWithMetadata(url, options = {}) {
  let response;
  try {
    response = await fetch(url, options);
  } catch (error) {
    return {
      kind: 'no_readable_response',
      message: String(error),
      note: 'CORS/network/TLS/CSP/mixed content/abort may be the cause'
    };
  }

  const metadata = {
    status: response.status,
    contentType: response.headers.get('Content-Type'),
    etag: response.headers.get('ETag'),
    retryAfter: response.headers.get('Retry-After'),
    requestId: response.headers.get('X-Request-ID')
  };

  if (response.status === 204) {
    return { kind: 'no_content', metadata };
  }
  if (!response.ok) {
    let problem = null;
    if ((metadata.contentType || '').includes('application/problem+json')) {
      try { problem = await response.json(); } catch { /* body may be empty/invalid */ }
    }
    return { kind: 'http_error', metadata, problem };
  }

  const type = metadata.contentType || '';
  if (!type.includes('application/json')) {
    return { kind: 'unexpected_media_type', metadata };
  }
  try {
    return { kind: 'success', metadata, data: await response.json() };
  } catch {
    return { kind: 'invalid_json_response', metadata };
  }
}
```

### Notes

- `response.status` is the HTTP status **when a `Response` was supplied by the browser**.
- `headers.get(name)` returns `null` when that field name is not exposed; this can be due to absence or CORS filtering.
- Do not treat a `null` ETag as "broken server". Some APIs do not use ETag; others require exposing it.
- Do not blindly retry when Fetch rejects: a `POST` request may have been processed by the server before the response failed CORS/network checks.
- Check `Content-Type` before parsing JSON; `204` responses have no body.
- In browsers, **`Set-Cookie` cannot be read via `response.headers`**, even when ACEH includes that name.

## 28. Java Spring MVC: configuring `exposedHeaders`

Suppose frontend `https://app.example.test` and backend `https://api.example.test` run with Spring Web MVC.

### Centralized CORS configuration

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class ApiCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("https://app.example.test")
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .allowedHeaders("Authorization", "Content-Type", "If-Match")
            .exposedHeaders("ETag", "Location", "Retry-After",
                            "Content-Range", "X-Request-ID")
            .maxAge(600);
    }
}
```

Distinguishing configuration methods:

| Spring MVC API | Related CORS response header | Purpose |
|---|---|---|
| `allowedOrigins(...)` | `Access-Control-Allow-Origin` | Origin granted CORS permission |
| `allowedMethods(...)` | `Access-Control-Allow-Methods` | Methods for preflight |
| `allowedHeaders(...)` | `Access-Control-Allow-Headers` | Request header names for preflight |
| **`exposedHeaders(...)`** | **`Access-Control-Expose-Headers`** | **Response header names JS may read** |
| `maxAge(...)` | `Access-Control-Max-Age` | Preflight cache |

**`exposedHeaders("ETag")` does not make Spring emit ETag automatically.** The controller/filter/gateway must still produce the actual `ETag`; `exposedHeaders` only configures JS readability when present and CORS passes.

### On a controller

If scope is limited to a single endpoint:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {
    @CrossOrigin(
        origins = "https://app.example.test",
        exposedHeaders = {"ETag", "X-Request-ID"}
    )
    @GetMapping("/api/products/42")
    public ResponseEntity<String> getProduct() {
        return ResponseEntity.ok()
            .header(HttpHeaders.ETAG, "\"product-v7\"")
            .header("X-Request-ID", "req-481")
            .header(HttpHeaders.CONTENT_TYPE, "application/json")
            .body("{\"id\":42,\"name\":\"Pen\"}");
    }
}
```

**Choose centralized or controller-level configuration based on architecture**, avoiding multiple layers emitting inconsistent ACAO/ACEH. Returning a JSON string in the example merely illustrates headers, not production serialization practice.

## 29. Spring Security: CORS goes through the filter chain before the controller

With Spring Security, preflight and actual requests can be processed **before the controller**. An alternative way to configure policy via `CorsConfigurationSource`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class SecurityCorsConfig {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.test"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type", "If-Match"));
        cors.setExposedHeaders(List.of("ETag", "Retry-After", "X-Request-ID"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

In `SecurityFilterChain`, enable CORS integration per your Spring Security version:

```java
// Illustrative excerpt in HttpSecurity configuration:
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Authentication, authorization, and CSRF protection remain configured separately.
// Never disable security just to expose a header.
```

**The MVC and Security configurations above are different illustrative approaches**, not an instruction to copy both unconditionally. Establish **one clear CORS policy source**, and check security filters, error handlers, and gateways that may return responses before the controller.

If the server uses session cookies, **`allowCredentials(true)` requires exact allowed origins**, cookie policy, and CSRF protection. Enabling exposed headers **does not verify that a cookie/session is valid**.

## 30. Testing with `curl`: seeing a header does not prove the browser can read it

The `example.test` URLs are purely illustrative; substitute an authorized test endpoint.

### API returns ETag yet lacks ACEH

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/v1/products/42
```

Response might be:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
ETag: "product-v7"
Content-Type: application/json

{"id":42}
```

`curl` prints ETag. Yet cross-origin Fetch JavaScript will **not necessarily be able to read ETag**, because **ACEH is missing**.

### Server adds ACEH

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "product-v7"
Content-Type: application/json

{"id":42}
```

Now the browser can supply ETag to JS when all other CORS conditions are valid.

### Testing a credentialed request

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/account/me
```

`curl` **does not enforce browser credentials mode, CORS checks, opaque responses, or forbidden header filtering like Fetch**. It can read many headers JS cannot read, and can set `Origin` arbitrarily. Use DevTools and real Fetch code to confirm.

## 31. Java `HttpClient`: server-side clients do not need ACEH

Java 11+ `java.net.http.HttpClient` is an HTTP client **not subject to browser Fetch SOP/CORS**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ResponseHeadersProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products/42"))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Status: " + response.statusCode());
        System.out.println("ETag: " +
            response.headers().firstValue("ETag").orElse("(missing)"));
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type").orElse("(missing)"));
    }
}
```

Java `HttpClient` can read `ETag` **even if the server does not send `Access-Control-Expose-Headers`**, because ACEH is a browser CORS visibility rule, not an order forcing all HTTP clients to strip headers.

**This is not a CORS vulnerability:** the backend must protect resources via authentication/authorization; a server-side client or curl can call the API directly if network and access permissions allow.

## 32. DevTools: workflow for finding why a header is `null`

Open **Network** and **Console** in the browser, and check:

| Check | Diagnostic question |
|---|---|
| **Page origin** | Which scheme/host/port is the page actually running on? |
| **Request URL** | Is the API cross-origin? Did it redirect to another origin? |
| **Request mode** | Is Fetch in CORS mode, no-cors, or a special context? |
| **HTTP status** | Does Network show `200`/`206`/`401`/`429`/`503` or a network error? |
| **ACAO** | Does the actual response have an ACAO matching the source origin? |
| **ACAC** | If credentials include, are `true` and a specific ACAO present? |
| **Raw response header** | Are `ETag`/`Retry-After`/`Location` actually on the response? |
| **ACEH** | Is the header name to read listed or covered by a valid wildcard? |
| **`Set-Cookie`** | Are you trying to read a forbidden response header? |
| **Preflight** | Was there an OPTIONS due to non-safelisted method/author headers? |
| **Cache** | Is the browser/CDN serving an old variant, Vary Origin, or HTTP cache revalidation? |
| **Gateway/error path** | Did the error response come from a gateway or Security filter? |
| **Other errors** | CSP, mixed content, DNS/TLS, abort, or browser extensions? |

### Case A — JSON body readable, ETag null

Most likely ACAO is valid yet **ETag was not exposed**, or the server actually emitted no ETag. Check the raw header in Network and compare with ACEH.

### Case B — Content-Type readable, ETag null

No contradiction. **Content-Type is among the seven safelisted response headers**, whereas ETag is not.

### Case C — OPTIONS succeeds, GET/PUT response lacks ACEH

Preflight does not automatically expose response headers on the actual response. Place **ACEH on the actual response** where ETag/metadata needs to be read.

### Case D — ACEH `*` yet ETag still null when using cookies

Check **credentials mode `include`**. Wildcard ACEH does not behave as a wildcard under that credentials mode; list ETag explicitly.

### Case E — ACEH lists Set-Cookie yet reading still returns null

This is **correct Fetch behavior**: `Set-Cookie` is a forbidden response-header name. Do not try to bypass by renaming ACEH.

### Case F — Status 429 yet Retry-After null

Check whether raw `Retry-After` was actually sent and whether the response includes `Access-Control-Expose-Headers: Retry-After`. If an API gateway emitted the error, controller configuration may not apply.

### Case G — Fetch rejects; no Response

There is no `Response.headers` to call. Prioritize checking **ACAO/ACAC/CORS failure or network/TLS/CSP/mixed content/abort**, rather than focusing only on ACEH.

## 33. HTTP/2, HTTP/3, redirects, and proxies

CORS response headers are **HTTP field semantics**, independent of framing.

In HTTP/1.1:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: ETag
ETag: "v7"

```

In HTTP/2/3, field names typically display in lowercase:

```text
:status: 200
access-control-allow-origin: https://app.example.test
access-control-expose-headers: etag
etag: "v7"
```

**HTTP field names are case-insensitive**, so lowercase in DevTools does not stop ETag from being exposed. This is a logical representation, not a raw HTTP/2/3 frame dump.

### Redirects

A `301`/`302`/`307`/`308` response may contain `Location`, yet Fetch follows redirects automatically by default. **ACEH on an intermediate redirect does not guarantee JS can read that hop's Location.** Inspect the redirect chain in DevTools and apply appropriate redirect/CORS policies for the final URL.

### Reverse proxies

If the frontend calls `/api` on the **same origin** and a server-side proxy forwards to another API, the browser sees the hop to the frontend proxy as **same-origin**, usually requiring no CORS header exposure rules for that hop. If the browser calls `https://api.example.test` directly, it remains cross-origin and subject to CORS.

### Gateways and CDNs

Gateways can return `401`, `429`, `502`, or `503` before the Java controller. Those responses must also carry appropriate ACAO/ACEH **if the frontend app is already authorized and needs to read error metadata**. Avoid having multiple layers emit conflicting ACEH/ACAO; designate where configuration lives and test both success and error paths.

## 34. Common misconceptions

| Incorrect claim | Accurate understanding |
|---|---|
| "If Network shows ETag, Fetch can read ETag." | CORS-filtered responses expose only safelisted and declared header names. |
| "ACEH grants permission to read the entire response." | ACEH only opens **response header names**; ACAO/ACAC govern response access. |
| "Without ACEH, Content-Type cannot be read." | Content-Type is a CORS-safelisted response header. |
| "ETag is also safelisted because it's very common." | ETag is not among the seven safelisted response headers. |
| "`Access-Control-Allow-Headers` exposes ETag." | ACAH is for **request headers** in preflight; ACEH is for **response headers**. |
| "`Access-Control-Request-Headers` contains response headers." | It describes intended request header names. |
| "ACEH contains header names along with values." | ACEH lists field names, without values. |
| "Header names differing in letter case are different names." | HTTP field names are case-insensitive. |
| "`Access-Control-Expose-Headers: *` always exposes everything." | Wildcard applies only when credentials mode is not `include`. |
| "Wildcard ACEH also exposes Set-Cookie." | Forbidden response-header names remain filtered out. |
| "Exposing Set-Cookie lets JS read the session." | `Set-Cookie` remains hidden by browser Fetch. |
| "ACAO `*` is valid with credentials include." | No; credentialed CORS responses need specific ACAO and matching ACAC. |
| "ACAC true guarantees cookies are sent." | Cookie policy still checks Domain/Path/SameSite/Secure/privacy controls. |
| "Response status must be listed in ACEH." | `status` is not a response header. |
| "`response.headers.get('ETag') === null` proves the server omitted ETag." | Could be CORS filtering or actual absence of the header. |
| "Being able to read the body means being able to read all headers." | CORS-filtered headers have a separate exposure list. |
| "Preflight passing automatically exposes ETag." | The actual response still needs proper ACEH. |
| "ACEH automatically emits ETag/Retry-After." | ACEH does not generate those header values. |
| "Exposing Retry-After means the client should retry every POST." | Retries must consider idempotency and prior request outcome. |
| "Exposing Location on 302 lets JS inspect all redirect hops." | Redirect responses have separate filtering/handling in Fetch. |
| "Location on 201 is a redirect." | Location in 201 specifies the newly created resource URI, not an automatic redirect. |
| "`Content-Length` is always present on every response." | May be absent or inapplicable under transfer semantics. |
| "`Access-Control-Max-Age` is the ETag cache lifetime." | That is preflight caching, not representation caching. |
| "`Vary: Origin` protects user accounts." | Vary serves cache variants, not auth/authorization. |
| "If CORS withholds the body, the server didn't process the request." | The server may have executed side effects before the browser blocked reading. |
| "`no-cors` lets you see full headers." | Opaque responses generally hide headers/status/body. |
| "XHR can bypass filtered headers." | XHR is also subject to CORS restrictions in browsers. |
| "Curl/Java HttpClient reading headers proves Fetch can read them too." | Server-side clients do not enforce browser SOP/CORS. |
| "HTTP/3 removes CORS expose." | HTTP semantics remain unchanged; framing does not change browser permissions. |
| "Adding ACEH fixes all 401/403/500 errors." | ACEH does not fix authentication, authorization, server errors, or CORS ACAO. |

## 35. Practice exercises with answers

**Scenario 1 — JSON readable, ETag null.** Server has ACAO and ETag; frontend reads the body yet doesn't see ETag. What is missing?

**Answer:** Likely missing **`Access-Control-Expose-Headers: ETag`** on the actual response, or ETag was stripped at another layer. Inspect Network.

**Scenario 2 — Content-Type.** A valid CORS response has `Content-Type: application/json` and no ACEH. Can JS read it?

**Answer:** **Possibly**, because `Content-Type` is among the seven CORS-safelisted response header names, provided the header actually exists.

**Scenario 3 — Last-Modified.** API includes `Last-Modified`, `ETag`, and no ACEH. Which header can JS read by default?

**Answer:** **`Last-Modified`** is safelisted. **`ETag`** is not.

**Scenario 4 — Set-Cookie.** Server adds `Access-Control-Expose-Headers: Set-Cookie`. Can Fetch read the cookie value?

**Answer:** **No.** `Set-Cookie` is a forbidden response-header name.

**Scenario 5 — Body/status.** To read `response.status` and JSON, do you need `Expose-Headers: status, body`?

**Answer:** **No**; status/body are not response header names. Valid CORS response access is what is needed.

**Scenario 6 — ACEH missing ACAO.** Server sends ACEH ETag without ACAO to a cross-origin frontend in CORS mode. Can ETag be read?

**Answer:** **No** if the CORS check fails; ACEH does not replace ACAO.

**Scenario 7 — Credential include and wildcard.** Server has specific ACAO, ACAC `true`, ACEH `*`. Can Fetch with `credentials: 'include'` read ETag via the wildcard?

**Answer:** **No.** ACEH `*` has no wildcard semantics with credentials mode `include`; list ETag explicitly.

**Scenario 8 — Non-include wildcard.** Fetch `credentials: 'omit'`, ACAO `*`, ACEH `*`. Can `X-Request-ID` be read?

**Answer:** **Possibly**, if the header exists and CORS succeeds; `Set-Cookie` remains filtered.

**Scenario 9 — ETag → If-Match.** Reading ETag from GET requires ACEH. What is required to send `If-Match` on a cross-origin PUT?

**Answer:** Preflight may require **`Access-Control-Allow-Headers: If-Match`** and **`Access-Control-Allow-Methods: PUT`**, along with ACAO and other conditions. ACEH does not permit sending request headers.

**Scenario 10 — Stale ETag.** PUT uses `If-Match`, API returns `412`. Does adding ACEH turn the response into `200`?

**Answer:** **No.** `412 Precondition Failed` occurs because the validator mismatched; handle the data conflict.

**Scenario 11 — Retry-After.** API returns 429 with `Retry-After: 30`, frontend reads `null`. What to check?

**Answer:** Whether the header actually exists and whether the server sends **`Access-Control-Expose-Headers: Retry-After`**.

**Scenario 12 — Retry seconds.** How long does `Retry-After: 30` mean to wait?

**Answer:** **30 seconds**, not 30 milliseconds.

**Scenario 13 — Partial content.** API returns 206 with `Content-Range`, yet JS reads only `Content-Length`. Why?

**Answer:** `Content-Length` is safelisted; **`Content-Range` is not**. `Content-Range` must be exposed.

**Scenario 14 — Range 416.** API returns 416 with `Content-Range: bytes */2000`. The frontend needs to read the size; what must be done?

**Answer:** Ensure the error response has valid ACAO and **expose `Content-Range`**.

**Scenario 15 — Link pagination.** `Link` appears on the HTTP response yet `headers.get('Link')` is null. What adjustment is needed?

**Answer:** Expose `Link` if the frontend needs to read it; or design pagination metadata inside the body.

**Scenario 16 — X-Total-Count.** Does exposing `X-Total-Count` make the record total more accurate?

**Answer:** **No.** ACEH only enables reading; count calculation and data authorization belong to the API.

**Scenario 17 — Location 201.** Backend returns `201 Created`, `Location: /orders/42`. Is that a browser redirect?

**Answer:** **No.** Location indicates the new resource URI; expose it so JS can read it if needed.

**Scenario 18 — Location 302.** Server exposes `Location` on an intermediate redirect. Does Fetch following redirects automatically let JS always read the old Location?

**Answer:** **No.** Fetch redirects/filtered responses have their own rules and do not automatically expose all intermediate headers.

**Scenario 19 — File download.** API returns `Content-Disposition`, yet JS cannot read the filename. What is needed?

**Answer:** Expose `Content-Disposition` if it must be read; parse/sanitize the filename properly.

**Scenario 20 — HTTP 401.** Frontend sees status 401 yet cannot read `WWW-Authenticate`. What can be fixed?

**Answer:** Expose **`WWW-Authenticate`** if the API needs the frontend to read the challenge; check security policy and avoid leaking secrets.

**Scenario 21 — HTTP 500.** Controller has ACEH, yet gateway produces 500 without ACAO. Can JS read error metadata?

**Answer:** **Uncertain / no if CORS fails.** Handle CORS consistently at the gateway/error response too.

**Scenario 22 — Preflight.** Server adds `Access-Control-Allow-Headers: ETag` so JS can read the response ETag. Is that right?

**Answer:** **No.** ACEH is needed for the ETag response header; ACAH only permits request header names.

**Scenario 23 — Case-sensitivity.** Server returns `Access-Control-Expose-Headers: etag`, actual response has `ETag`. Do they match?

**Answer:** **Yes**; HTTP header names are case-insensitive.

**Scenario 24 — no-cors.** JS sets `mode: 'no-cors'`, gets `status === 0` and empty headers. Is that status 0 returned by the API?

**Answer:** **No.** It may be an opaque filtered response.

**Scenario 25 — XHR.** `xhr.getResponseHeader('ETag')` returns null even though Network shows ETag. Does XHR ignore CORS?

**Answer:** **No.** XHR is also subject to CORS response header filtering.

**Scenario 26 — Curl.** Curl reads ETag from an API without ACEH. Does that prove browser Fetch can read it too?

**Answer:** **No.** Curl does not enforce CORS header exposure like a browser.

**Scenario 27 — Caching.** ACAO varies by `Origin` yet the CDN caches only by URL. What needs to be done?

**Answer:** Configure **`Vary: Origin`** and an appropriate cache policy; do not use Vary in place of authorization.

**Scenario 28 — Same-origin.** JavaScript on the same origin as the API reads ETag; is ACEH mandatory?

**Answer:** **No** for normal same-origin basic responses; CORS exposure restrictions apply mainly to CORS-filtered responses.

**Scenario 29 — HTTP/2.** Header shows lowercase `access-control-expose-headers: etag`. Is this a bug?

**Answer:** **No.** HTTP field names are case-insensitive, and HTTP/2/3 use lowercase field names.

**Scenario 30 — Side-effecting request.** Fetch POST cannot read the response due to CORS failure. Is it certain the backend did not create the order?

**Answer:** **No.** The request may have been processed; verify outcome/idempotency before retrying.

## 36. Design and debugging checklist

1. **Determine the origins** of page and API by scheme, hostname, port; do not compare parent domains.
2. **Verify ACAO before ACEH:** the script must first be allowed to read the response.
3. **With credentials include**, exact origin/ACAC must match; do not use ACAO wildcard.
4. **Distinguish the seven CORS-safelisted response headers** from headers outside the safelist.
5. **Expose only header names the frontend truly needs:** `ETag`, `Retry-After`, `Location`, `Content-Range`, etc.
6. **Do not include field values in ACEH**, only list the names.
7. **Do not confuse ACEH with ACAH**; response names differ from request names.
8. **If using ETag for If-Match**, expose `ETag` when reading and allow `If-Match` in preflight when sending.
9. **With wildcard ACEH**, check credentials mode; `include` does not accept wildcard semantics.
10. **Never expect JS to read `Set-Cookie` via ACEH**, even `*`.
11. **Do not use `no-cors`** to fix hidden-header errors.
12. **Distinguish `Response.type` `basic`/`cors`/`opaque`/`opaqueredirect`**, avoiding inferring status from opaque responses.
13. **If `headers.get(...)` is null**, check whether the header exists, CORS filtering, ACEH, and gateway.
14. **Read HTTP status independently of header access**, and do not parse a JSON body on `204`/`HEAD`.
15. **With `429`/`503`**, expose `Retry-After` if needed; still verify retry safety.
16. **With `206`/`416`**, expose `Content-Range` when the client needs range boundaries.
17. **With `201`**, expose `Location` if the frontend needs the newly created resource URI.
18. **With file downloads**, expose `Content-Disposition` and parse/sanitize the filename properly.
19. **With `401`/`4xx`**, expose `WWW-Authenticate`/request IDs only when needed and without leaking secrets.
20. **Verify ACEH on both success and error paths** of controllers, security filters, and gateways.
21. **Verify `Vary: Origin` and `Cache-Control`** when ACAO depends on Origin or private data.
22. **Distinguish preflight caching from HTTP caching**; ACEH does not replace Max-Age/ETag/Vary.
23. **Check redirect chains**; ACEH on intermediate hops does not guarantee JS can inspect intermediate Location headers.
24. **Remember HTTP/2/3 do not change CORS semantics**, even though header names are lowercase and framing differs.
25. **Use DevTools to observe real responses**, and curl/Java for HTTP diagnostics without treating them as browser CORS proof.
26. **Keep authentication, authorization, CSRF, and validation independent**; ACEH is not an access-control layer.
27. **Do not blindly retry POST/PUT after CORS/network failures**, because side effects may have occurred.
28. **Establish one CORS policy source** across Spring/gateway, avoiding duplicate or missing headers in error handlers.

**Conclusion:** `Access-Control-Expose-Headers` expands **which response header names cross-origin JavaScript may read** once the browser permits the response under CORS. Seven basic headers — **Cache-Control, Content-Language, Content-Length, Content-Type, Expires, Last-Modified, and Pragma** — are readable by default; useful headers such as **ETag, Retry-After, Content-Range, Location, Link, Content-Disposition, and WWW-Authenticate** must be exposed when applications need them. **`Set-Cookie` remains forbidden**, while wildcard `*` depends on credentials mode. Clearly understanding the boundaries between the **actual HTTP response**, **CORS filtered response**, **preflight request headers**, and **response header read permission** enables frontends to handle caching, retries, downloads, redirects, and API errors with accurate semantics.

### References

- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): rules for ACAO, ACEH, credentials, and CORS checks.
- [WHATWG Fetch Standard — CORS-safelisted response-header name](https://fetch.spec.whatwg.org/#cors-safelisted-response-header-name): the exact seven safelisted response header names.
- [WHATWG Fetch Standard — CORS-exposed header-name list](https://fetch.spec.whatwg.org/#cors-exposed-header-name-list): explicit exposure and wildcard semantics.
- [WHATWG Fetch Standard — Forbidden response-header name](https://fetch.spec.whatwg.org/#forbidden-response-header-name): restrictions on `Set-Cookie` and forbidden field names.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): serialized origins.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): status codes, validators, range requests, Location, Retry-After, and content semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness, validators, cache behavior, and `Vary`.
- [MDN — Access-Control-Expose-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Expose-Headers): response-header exposure and wildcard examples.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): actual/preflight responses, credentials, and troubleshooting.
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API): `Response`, `Headers`, filtered responses, and error handling.
- [MDN — Response.type](https://developer.mozilla.org/en-US/docs/Web/API/Response/type): basic, cors, opaque, opaqueredirect.
- [Spring Security — CORS Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): coordinating CORS with Java security filters.
