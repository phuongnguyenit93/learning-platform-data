# `Access-Control-Allow-Origin`, `Allow-Methods`, and `Allow-Headers`

A page at `https://app.example.test` wants to send `PUT` to the API `https://api.example.test/v1/products/42` with JSON and a bearer token. The browser may send an `OPTIONS` request to ask ahead, and only then send `PUT`. Along the way, three CORS response headers play distinct roles:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, DELETE
Access-Control-Allow-Headers: Authorization, Content-Type
```

**`Access-Control-Allow-Origin` (ACAO)** answers **which origin is permitted by the browser to read the HTTP response under CORS**. **`Access-Control-Allow-Methods` (ACAM)** answers **which methods are accepted by CORS policy during preflight**. **`Access-Control-Allow-Headers` (ACAH)** answers **which request header names are permitted by preflight**. None of the three **is a credential, grants user authorization**, or replaces backend validation of methods, bodies, or resources.

This lesson belongs to the **Origins and CORS** chapter of the **HTTP request–response fundamentals** module. We will examine the full path across URL, method, request/response headers, body, status codes, caching, redirects, and the browser–gateway–Java API chain to understand this trio accurately without confusing them with authentication, CSRF, or connection errors.

> **Remember:** **ACAO is used on both preflight responses and actual responses when CORS applies.** **ACAM and ACAH primarily serve `OPTIONS` preflight checks.** The browser enforces the policy; the presence of a header does not prove a business request will succeed.

## 1. Starting from origin, not the parent domain

For ordinary HTTP(S) URLs:

> **Origin = (scheme, host, effective port)**.

| Initiating page | API URL | Cross-origin? | Reason |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | No | Different path does not create a new origin |
| `https://app.example.test` | `https://app.example.test:443/api` | No | HTTPS has default port 443 |
| `http://app.example.test` | `http://app.example.test:80/api` | No | HTTP has default port 80 |
| `https://app.example.test` | `http://app.example.test` | **Yes** | Different scheme |
| `https://app.example.test` | `https://api.example.test` | **Yes** | Different hostname |
| `https://app.example.test` | `https://app.example.test:8443` | **Yes** | Different port |
| `http://localhost:5173` | `http://localhost:8080` | **Yes** | Different port despite same machine |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **Yes** | Different hostname despite both being loopback |

Path `/v1/products`, query `?sort=new`, and fragment `#details` **do not belong to the origin**. The fragment is not sent in the HTTP request-target.

### Checking with URL parser

```js
const page = new URL('https://APP.example.test:443/dashboard');
const api = new URL('https://api.example.test/v1/products');
const same = new URL('https://app.example.test/orders');

console.log(page.origin);                 // https://app.example.test
console.log(api.origin);                  // https://api.example.test
console.log(page.origin === api.origin);  // false
console.log(page.origin === same.origin); // true
```

Browsers normalize hostnames and default ports. **Same registrable domain, same company, or same site does not automatically mean same origin.** For instance, `https://app.example.test` and `https://api.example.test` can be *same-site* yet remain *cross-origin*. A cross-origin Fetch in CORS mode must still obey CORS rules even when same-site.

## 2. Three headers answer three different questions

| Header **in response** | Question it resolves | Where does it usually appear? |
|---|---|---|
| **`Access-Control-Allow-Origin`** | "Is the initiating origin allowed by the browser to read this response?" | Actual CORS response and preflight response |
| **`Access-Control-Allow-Methods`** | "Is the method the browser intends to send permitted by CORS policy?" | Primarily preflight response |
| **`Access-Control-Allow-Headers`** | "Are the intended request header **names** permitted by policy?" | Primarily preflight response |

These three response headers correspond to the information the browser places in the **preflight request**:

| Header **in request** | What information does it provide? |
|---|---|
| **`Origin`** | Serialized origin of the initiating context, e.g., `https://app.example.test` |
| **`Access-Control-Request-Method`** | Method of the **intended main request**, e.g., `PUT` |
| **`Access-Control-Request-Headers`** | **Intended** non-safelisted header names, e.g., `authorization, content-type` |

**Do not swap request and response directions.** The browser sends `Access-Control-Request-Method`; the server returns `Access-Control-Allow-Methods`. The browser sends `Origin`; the server returns `Access-Control-Allow-Origin`.

```mermaid
flowchart LR
    B["Browser at app.example.test"] -->| "OPTIONS: Origin + Request-Method + Request-Headers" | S["API at api.example.test"]
    S -->| "204: Allow-Origin + Allow-Methods + Allow-Headers" | B
    B -->| "PUT + JSON + Authorization" | S
    S -->| "HTTP status/body + Allow-Origin" | B
```

This is a **successful preflight** flow. The main request still requires authentication, authorization, and validation and can be rejected by the backend even after preflight passes.

## 3. ACAO: syntax and what exactly it allows

A CORS response may contain:

```http
Access-Control-Allow-Origin: https://app.example.test
```

This value is **one serialized origin**. For responses eligible to be shared publicly under appropriate conditions, the server can use:

```http
Access-Control-Allow-Origin: *
```

Or in special cases involving opaque origins, it may appear as:

```http
Access-Control-Allow-Origin: null
```

**Do not use `null` as a trusted origin by default**; multiple distinct opaque contexts, such as `data:` documents or sandboxed iframes, can all serialize to `null`.

### ACAO is not a URL with a path

```http
# CORRECT: serialized origin.
Access-Control-Allow-Origin: https://app.example.test
```

```http
# WRONG: not the page's valid serialized origin.
Access-Control-Allow-Origin: https://app.example.test/dashboard
```

ACAO does not configure allowlists by `/dashboard` or query strings. If you want to grant access only to certain **API endpoints**, the server must control **routes/paths** in backend policy, while the ACAO header still expresses an origin rather than a full URL.

### Do not separate multiple origins with commas

```http
# WRONG: not a valid ACAO list for the browser to pick from.
Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test
```

If an API wants to allow two origins, it must check the request `Origin` against an **allowlist**, then return **only one matching origin value** for the permitted request. Do not emit two conflicting ACAO fields or a comma-separated list of origins; doing so can cause the browser to reject the response.

### ACAO does not grant cross-origin DOM access

ACAO may allow JavaScript at `app.example.test` **to read an HTTP response** from `api.example.test` via Fetch, yet **does not** let that script read `iframe.contentWindow.document` of a cross-origin iframe or `localStorage` of another origin. SOP also encompasses other Web API boundaries beyond CORS.

## 4. ACAO is used on the actual response, even without preflight

Frontend:

```js
const response = await fetch('https://api.example.test/v1/products', {
  method: 'GET',
  headers: { Accept: 'application/json' }
});
console.log(response.status);
console.log(await response.json());
```

A simple `GET` like this **usually needs no preflight**. The browser can send the request directly:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

Server allows reading:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json
Cache-Control: public, max-age=60

{"items":[{"id":42,"name":"Fountain pen"}]}
```

**`Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` are not needed on the actual response in this case**, because they are not conditions for reading the body on a non-preflight GET. ACAO is the core CORS header, along with other conditions such as credentials mode.

### Server returns 200 yet ACAO is missing

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":42,"name":"Fountain pen"}]}
```

The server returned **HTTP 200 OK**. However, the browser does not allow JavaScript on another origin **to read the response** in CORS mode if ACAO/CORS conditions fail. `fetch()` can reject like a network error at the script interface; **this is not an HTTP 403 returned by the server**.

## 5. ACAO must match the exact request origin

Suppose the browser sends:

```http
Origin: https://app.example.test
```

When returning a specific ACAO, the server must provide the exact origin:

| ACAO value | Result for the request above when no other constraints apply |
|---|---|
| `https://app.example.test` | **Matches** |
| `https://api.example.test` | **Does not match** |
| `https://example.test` | **Does not match**, despite same parent domain |
| `http://app.example.test` | **Does not match** due to scheme |
| `https://app.example.test:8443` | **Does not match** due to port |
| `https://app.example.test/dashboard` | **Invalid as a serialized origin to match** |
| `https://app.example.test, https://admin.example.test` | **Invalid** as an ACAO list |
| `*` | May be valid if credentials mode and other conditions permit |
| `null` | **Does not match** this specific HTTPS origin |

Servers must not match solely by hostname, solely by parent domain, or infer trust from sharing a DNS zone. When using an allowlist, determine the **scheme + host + effective port** of the supported origins.

### Ports to pay attention to

`https://app.example.test` and `https://app.example.test:443` share the same origin after normalization. Yet `https://app.example.test:8443` is a different origin. In production configuration, do not assemble strings manually without understanding URL normalization and IPv6/IDN cases.

## 6. Choosing between a specific ACAO and a wildcard

| API / use case | Suggested ACAO | Notes |
|---|---|---|
| Truly public data, no credentials needed | `*` may be used | Still enforce method/quota controls and data classification |
| User data backed by session cookies | Exact allowed origin | Usually needs ACAC `true` and cookie/CSRF policy |
| API for two known frontends | Return the matching one of the two exact origins | Check request `Origin` against allowlist; consider `Vary: Origin` |
| Local frontend `http://localhost:5173` | Exact local origin in dev environment | Never accidentally leave local origins open in production |
| Opaque origins `Origin: null` | Do not allow by default | Only enable with dedicated security design if genuinely needed |
| Missing `Origin` | Do not infer same-origin | Handle request per auth, endpoint, and non-browser client policies |

### A CORS allowlist is not authentication

A non-browser client can send:

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/account
```

`curl` can spoof `Origin` and read the HTTP response even if the server emits no ACAO. **`Origin` is not a password or proof the request came from a trusted app.** The server requires independent authentication/authorization.

### Arbitrary reflection mistake

Pseudo-code **you must not use**:

```js
// DANGEROUS for private data:
response.setHeader('Access-Control-Allow-Origin', request.headers.origin);
response.setHeader('Access-Control-Allow-Credentials', 'true');
```

If every `Origin` is echoed and credentials are enabled, an unwanted website can be allowed by the browser to read session-backed responses under matching conditions. **Allowlist exact origins** before emitting ACAO.

## 7. Wildcard ACAO and credentials: a mandatory limit

A frontend may call:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

If the server returns:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

then the browser **does not allow JavaScript to read the credentialed CORS response**. With **credentials mode `include`**, ACAO cannot be `*`; a matching **specific origin** and ACAC `true` (when needed) must be used:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"User"}
```

**`credentials: 'include'` does not guarantee cookies will be sent.** Cookies must still satisfy `Domain`, `Path`, `Secure`, `SameSite`, expiry, browser privacy policies, and partitioning mechanisms.

### Credentials mode and wildcard are separate from "were cookies sent?"

| Client | Response ACAO | Readable by browser if other conditions pass? |
|---|---|---|
| Fetch `credentials: 'omit'` | `*` | **Possibly** |
| Fetch `credentials: 'same-origin'` on a cross-origin request | `*` | **Possibly** per CORS rules for non-include modes |
| Fetch `credentials: 'include'` | `*` | **No** |
| Fetch `credentials: 'include'` | Specific origin + ACAC `true` | **Possibly** |
| Fetch `credentials: 'include'` | Specific origin without ACAC `true` | **No** |

It is the **credentials mode** that governs the CORS wildcard check, even when a specific cookie is blocked by the browser and absent from the wire.

## 8. Preflight: where ACAM and ACAH actually take effect

Frontend wants to update a product:

```js
await fetch('https://api.example.test/v1/products/42', {
  method: 'PUT',
  headers: {
    'Content-Type': 'application/json',
    Authorization: 'Bearer <access-token>'
  },
  body: JSON.stringify({ name: 'Blue pen' })
});
```

`PUT` is not a CORS-safelisted method, and `Authorization`/`Content-Type: application/json` are not safelisted. The browser may send an **OPTIONS preflight**:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

The API replies:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, PUT
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

The browser checks **origin**, **intended method**, and **intended header names**. If they pass, it sends the actual `PUT`. The `PUT` response **still needs an appropriate ACAO** if JavaScript wants to read it.

```mermaid
sequenceDiagram
    participant JS as JavaScript
    participant B as Browser
    participant A as API
    JS->>B: fetch PUT JSON + Authorization
    B->>A: OPTIONS + Origin + Request-Method + Request-Headers
    A-->>B: 204 + ACAO + ACAM + ACAH
    alt Pre-check passes
        B->>A: PUT + JSON + Authorization
        A-->>B: HTTP 200/4xx/5xx + ACAO
        B-->>JS: Response if actual CORS check passes
    else Pre-check fails
        B-->>JS: CORS/network-like error
        Note over B,A: Main PUT is not sent
    end
```

### Note on status `204`

`204 No Content` is common because preflight needs no response body. Another **eligible 2xx HTTP success status** can also be used if the remaining Fetch/CORS requirements are met. **`204` alone is not sufficient**: missing required ACAO, ACAM, or ACAH still causes preflight to fail.

## 9. ACAM: permits the intended HTTP method, not the current method

Preflight request:

```http
OPTIONS /v1/products/42 HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
```

Response:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PATCH, DELETE
```

**The preflight's method is `OPTIONS`**, yet the **intended method is `PATCH`**. The browser uses `Access-Control-Request-Method` to check the list in ACAM.

### Table of methods

| Intended method | CORS-safelisted method? | When does it typically need preflight? |
|---|---|---|
| **`GET`** | Yes | If custom/request headers are not safelisted or another condition triggers it |
| **`HEAD`** | Yes | If request headers/other conditions trigger preflight |
| **`POST`** | Yes | If using `Content-Type: application/json` or a non-safelisted header |
| **`PUT`** | No | Standard cross-origin CORS request requires preflight |
| **`PATCH`** | No | Standard cross-origin CORS request requires preflight |
| **`DELETE`** | No | Standard cross-origin CORS request requires preflight |

**Do not say "GET never preflights" or "POST always preflights".** Evaluate method **and** request headers/values along with other Fetch conditions.

### Is listing `OPTIONS` in ACAM mandatory?

**It is not mandatory to list `OPTIONS` merely because preflight uses OPTIONS.** What the browser checks is the **intended main request method**, such as `PUT` or `PATCH`.

```http
Access-Control-Allow-Methods: GET, PUT
```

This header can be sufficient for a `PUT` preflight regarding methods. The server must still **accept and handle `OPTIONS`** in routing/middleware, yet those are two distinct concerns.

## 10. ACAM differs from HTTP `Allow` and authorization

Do not confuse:

```http
Access-Control-Allow-Methods: GET, POST, PUT
```

with a response:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Length: 0

```

| Header | Purpose |
|---|---|
| `Access-Control-Request-Method` | Browser asks about the **intended method** |
| `Access-Control-Allow-Methods` | Server declares **methods permitted by CORS policy** |
| `Allow` | HTTP indicates **methods currently supported by the target resource**, especially with `405` |

ACAM **does not** authenticate users, guarantee a route exists, or grant business execution rights. A `PUT` preflight can succeed while the real `PUT` request returns `401` (unauthenticated), `403` (unauthorized), `405` (target resource does not support the method), `409` (conflict), `412` (ETag precondition failed), or `415` (unsupported media type).

### Do not open ACAM as a list of "user permissions"

Different user roles can come from the same frontend origin. The server cannot rely on `Access-Control-Allow-Methods: DELETE` to infer the caller has a role allowed to delete. **Authorization must be checked on the actual request**, against the specific identity and resource.

## 11. ACAM wildcard `*`: check credentials mode

Per Fetch, `*` can have wildcard meaning in ACAM **when credentials mode is not `include`**, provided other conditions hold:

```http
Access-Control-Allow-Methods: *
```

When credentials mode is `include`, **do not expect `*` to stand in for an explicit list of methods**; it is not interpreted as a wildcard in that case. Requests using cookies/sessions should declare explicitly:

```http
Access-Control-Allow-Methods: GET, POST, PUT
```

Even when wildcard is syntactically valid in CORS, **the API is not forced to support every method**. A CORS method allowlist should reflect what the frontend truly needs; server routes and authorization still govern main requests.

### Method names are not header names

HTTP method tokens have case-sensitive semantics; `PUT` and `put` should not be treated as arbitrary variants of the same method in a security policy. Conversely, **HTTP field names** such as `authorization` and `Authorization` are compared case-insensitively.

## 12. ACAH: permits intended request header names

Frontend wants to send:

```http
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "product-v7"
```

Preflight announces **non-safelisted header names**:

```http
Access-Control-Request-Headers: authorization, content-type, if-match
```

Server returns:

```http
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match
```

Distinctions to keep clear:

- `Access-Control-Request-Headers` is a **request header** generated by the browser.
- `Access-Control-Allow-Headers` is a **response header** generated by the server.
- Both speak about **header names**, not **header values**.
- Header names compare **case-insensitively**.
- Allowing the name `authorization` **does not prove the token is valid**.
- Allowing the name `if-match` **does not prove the ETag matches**.

### Why is the token absent from preflight?

```http
Access-Control-Request-Headers: authorization
```

does not carry `Bearer <access-token>`. The browser only asks whether the server **permits using that header name** in the main request. The token value is sent in the **actual request**, where the backend authenticates and authorizes.

## 13. Headers that commonly cause the browser to require ACAH

| Request header set by application | Usually CORS-safelisted? | Needs checking in ACAH on preflight? |
|---|---|---|
| `Accept: application/json` | Potentially yes, if value valid | Usually no |
| `Accept-Language: vi-VN` | Potentially yes, if value valid | Usually no |
| `Content-Language: vi-VN` | Potentially yes, if value valid | Usually no |
| `Content-Type: text/plain` | Potentially yes, if value valid | Usually no |
| `Content-Type: application/x-www-form-urlencoded` | Potentially yes | Usually no |
| `Content-Type: multipart/form-data` | Potentially yes, when value valid | Usually no |
| `Content-Type: application/json` | **No** | **Yes: content-type** |
| `Authorization: Bearer ...` | **No** | **Yes: authorization** |
| `X-Requested-With: XMLHttpRequest` | **No** | **Yes: x-requested-with** |
| `X-CSRF-Token: ...` | **No** | **Yes: x-csrf-token** |
| `X-Trace-Id: ...` | **No** | **Yes: x-trace-id** |
| `If-Match: "v7"` | **No** | **Yes: if-match** |
| `If-None-Match: "v7"` set by script | **No** | **Yes: if-none-match** |
| `Range: bytes=0-499` | Potentially yes: single byte range | Usually no |
| `Range: bytes=0-99,200-299` | **No** per single-range rule | **Yes: range** |

**A safelisted name does not mean every value is safelisted.** Fetch also checks syntax, unsafe bytes, and length limits. For instance, an `Accept` header with an oversized or invalid value can still require preflight.

### `Content-Type` is the most commonly misunderstood

For CORS-safelisted request headers, the MIME essences commonly accepted for `Content-Type` are:

```text
application/x-www-form-urlencoded
multipart/form-data
text/plain
```

`application/json` is not on this list. **`Accept: application/json`** describes the desired response type and can be safelisted; **`Content-Type: application/json`** describes the request body and usually triggers preflight.

## 14. ACAH wildcard `*` and the `Authorization` exception

ACAH has wildcard rules under certain conditions, yet **`Authorization` is a case not automatically covered by wildcard**. Declare it explicitly:

```http
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match
```

For credentialed CORS requests, `*` is also **not interpreted as a wildcard for header names** in a simple way. Therefore avoid:

```http
Access-Control-Allow-Headers: *
```

if the API needs `Authorization` or uses credentials mode `include` expecting the browser to allow all headers.

**Practical rule:** For APIs authenticating or updating resources, **use an explicit allowlist of header names** such as `Authorization`, `Content-Type`, `If-Match`, `X-CSRF-Token` if the business flow truly needs them. This keeps the contract transparent and maintainable.

### Is ACAH needed if no header names ask for permission?

Example of a cross-origin `DELETE` with no custom headers:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: DELETE

```

Preflight is still required because **method `DELETE` is not safelisted**, yet **`Access-Control-Request-Headers` may be absent**. When no header names need permission, **ACAH does not necessarily have to appear**. The server must still allow the intended method in ACAM and the origin in ACAO.

## 15. Supporting headers you cannot ignore when using this trio

This lesson's three headers are the core, yet a CORS response may also need:

| Header | Role |
|---|---|
| **`Access-Control-Allow-Credentials`** | Permits credentialed CORS responses under eligible conditions |
| **`Access-Control-Max-Age`** | Lets browser cache preflight results, in seconds, within browser limits |
| **`Access-Control-Expose-Headers`** | Lets JavaScript read certain response headers outside the safelist |
| **`Vary: Origin`** | HTTP cache checks `Origin` when response depends on Origin |
| **`Vary: Access-Control-Request-Method, Access-Control-Request-Headers`** | Consider when preflight responses vary by intended method/headers |

### ACAC when the browser uses `credentials: 'include'`

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
```

Only emit credentials policy if the API is truly designed for it. CORS does not validate cookies; the browser still applies cookie policies and the server must still verify sessions/CSRF.

### Expose-Headers differs from Allow-Headers

```http
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Expose-Headers: ETag, Retry-After
```

- **Allow-Headers:** allows **request headers** the browser intends to send.
- **Expose-Headers:** allows JavaScript to read specific **response headers**.

Do not use `Access-Control-Allow-Headers: ETag` expecting `response.headers.get('ETag')` to read the response ETag. That requires `Access-Control-Expose-Headers: ETag` on the response.

## 16. Preflight response and actual response are not the same

A single update can consist of **two HTTP exchanges**:

### Exchange A — OPTIONS preflight

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

### Exchange B — Actual PUT

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"name":"Blue fountain pen"}
```

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"id":42,"name":"Blue fountain pen"}
```

In **Exchange A**, the server replies with **policy**. In **Exchange B**, the backend executes business logic and returns the **real status/content**. The browser checks CORS at the appropriate steps; ACAO on `OPTIONS` **does not replace** ACAO on the actual response.

### Case where OPTIONS passes yet PUT still gets `403`

The backend can return:

```http
HTTP/1.1 403 Forbidden
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Access denied","status":403}
```

CORS can still **succeed**, allowing the frontend to read status `403`. The cause here is **authorization**, not CORS. **Do not "fix `403`" by opening ACAO/ACAM/ACAH.**

## 17. Cases where ACAM/ACAH are missing or mismatched

### Case A — Missing method

Browser asks:

```http
Access-Control-Request-Method: DELETE
```

Server returns:

```http
Access-Control-Allow-Methods: GET, POST
```

**`DELETE` is not permitted by CORS policy**; the browser does not send the actual `DELETE` under the failed-preflight flow.

### Case B — Missing request header name

Browser asks:

```http
Access-Control-Request-Headers: authorization, if-match
```

Server returns:

```http
Access-Control-Allow-Headers: authorization, content-type
```

**`if-match` is not permitted**, so preflight fails. Do not fix this by removing `If-Match` from the API if the precondition is part of the contract against lost updates; configure the policy properly for the endpoint.

### Case C — Only letter-case difference in field name

Browser asks for `authorization`, response permits `Authorization`. This **is not** an error, because HTTP header names are case-insensitive.

### Case D — No ACAH when only the method caused preflight

Browser asks for `DELETE`, with no `Access-Control-Request-Headers`. ACAH may be unnecessary because there are no non-safelisted header names needing permission. **Do not treat every preflight response without ACAH as broken.**

### Case E — Preflight with a safelisted method and a non-safelisted header

Browser asks for `GET` with `authorization`. When preflight occurs due to a header, what matters is **ACAO and ACAH permitting that header**. Under the Fetch algorithm, for a **CORS-safelisted method** like `GET`, omitting the method in ACAM does not necessarily fail the way it does for `PUT`/`DELETE`; nevertheless, **configuring ACAM explicitly per route keeps policy clear and consistent**.

## 18. Prefer exact lists over arbitrary reflection

Pseudo-code illustrating a CORS policy:

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);
const allowedMethods = new Set(['GET', 'POST', 'PUT']);
const allowedHeaders = new Set([
  'authorization', 'content-type', 'if-match'
]);

function isPreflightAllowed(origin, method, requestHeaders) {
  if (!allowedOrigins.has(origin)) return false;
  if (!allowedMethods.has(method)) return false;
  return requestHeaders.every(name =>
    allowedHeaders.has(name.toLowerCase())
  );
}
```

This is **illustrative pseudo-code**, not complete CORS middleware: production must also safely parse/canonicalize `Origin` and field names, handle missing/null `Origin`, credentials, OPTIONS responses, `Vary` caching, gateway errors, HTTP header constraints, and security policy.

### Is echoing `Access-Control-Request-Headers` always safe?

You should not automatically emit:

```js
// SHOULD NOT be used as an unchecked policy.
res.setHeader(
  'Access-Control-Allow-Headers',
  req.headers['access-control-request-headers']
);
```

without checking which request header names are actually permitted. **Blind reflection** can make the policy broader than designed, especially when combined with an overly broad origin allowlist and credentials. ACAM should also reflect only methods the endpoint intentionally supports.

## 19. Preflight does not send the bearer token value and usually sends no cookies

When JavaScript intends to send:

```js
await fetch('https://api.example.test/v1/orders', {
  method: 'POST',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    Authorization: 'Bearer <access-token>'
  },
  body: JSON.stringify({ productId: 42, quantity: 1 })
});
```

Typical preflight:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type

```

**Preflight carries no JSON body, no bearer token value, and typically no cookies/credentials**, even though the actual request may use them. The server must reply with **CORS policy**, rather than demanding business credentials on `OPTIONS`.

If middleware demands a session cookie on `OPTIONS` and returns `401` before CORS runs, the browser may reject preflight and **never send the main `POST`**. Configure CORS before/in the right place in gateways and security filters; **never drop authentication on the main request** to solve it.

### Preflight credentials policy must still match the actual request

For `credentials: 'include'` with preflight, even though standard `OPTIONS` carries no cookies, the preflight response still needs a specific ACAO and ACAC `true` when CORS rules require it:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600

```

The backend continues enforcing auth/CSRF/authorization on the **actual `POST`**, not on the preflight header list.

## 20. `Access-Control-Max-Age` and `Vary`: two different types of caching

The server may emit:

```http
Access-Control-Max-Age: 600
```

This tells the browser it may **cache the CORS preflight result** for the supported/capped duration—not cache JSON for 600 seconds.

### Browser preflight cache

```text
First time:
  OPTIONS /v1/products/42 -> 204 + ACAO/ACAM/ACAH
  PUT /v1/products/42     -> 200

Next time shortly after:
  Browser may use preflight cache
  PUT /v1/products/42     -> 200
  May not see a new OPTIONS
```

**Not seeing `OPTIONS` does not prove `PUT` is preflight-exempt.** Preflight caching has its own Fetch mechanism/key and can be capped by the browser.

### HTTP response cache and `Vary`

If the server varies ACAO by request `Origin`:

```http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
```

`Vary: Origin` helps HTTP caches recognize that the response can depend on `Origin`. For preflight responses varying by intended method/headers, consider:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

**`Access-Control-Max-Age` is not equivalent to `Cache-Control: max-age=600`.** `Vary` is used in HTTP caching; browser preflight caching is a separate mechanism.

### Cache protection for private data

Do not treat `Vary: Origin` as an authorization mechanism. Responses depending on sessions/tokens must obey dedicated cache rules, usually requiring `Cache-Control: private` or `no-store` as appropriate. ACAO only controls response-read permission in browser CORS mode; it cannot fix a backend returning the wrong account or a shared cache leaking data.

## 21. Which headers require `Access-Control-Expose-Headers`?

Response headers such as `Cache-Control`, `Content-Language`, `Content-Length`, `Content-Type`, `Expires`, `Last-Modified`, and `Pragma` generally belong to the **CORS-safelisted response-header names**.

If JavaScript needs to read `ETag`, `Retry-After`, `Content-Range`, or `X-Request-ID`, the server can expose them:

```http
HTTP/1.1 206 Partial Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Content-Range, ETag, X-Request-ID
Content-Range: bytes 0-499/2000
ETag: "file-v7"
X-Request-ID: req-481
Content-Type: application/octet-stream
Content-Length: 500

[500 binary bytes — illustration]
```

Browser Fetch:

```js
const response = await fetch('https://api.example.test/files/report.bin', {
  headers: { Range: 'bytes=0-499' }
});
console.log(response.status);                       // 206 if CORS valid
console.log(response.headers.get('Content-Range')); // Readable if exposed
```

**`Access-Control-Allow-Headers: Content-Range` does not replace `Access-Control-Expose-Headers`.** One header governs request permission, the other governs response visibility.

**`Set-Cookie` cannot be read by JavaScript via Fetch simply by adding Expose-Headers**: it is a forbidden response-header name. Cookies are handled under browser credentials mode and cookie policies.

## 22. Errors and HTTP statuses: preflight success is not API HTTP 200

| Observation | Likely meaning |
|---|---|
| `OPTIONS 204` + valid ACAO/ACAM/ACAH | Browser may send actual request |
| `OPTIONS 204` but ACAO mismatch | Preflight fails despite successful HTTP status |
| `OPTIONS 401` | Authentication filter may be blocking preflight |
| `OPTIONS 404` / `405` | Gateway/route does not handle preflight properly |
| `OPTIONS 500` / `503` | Backend/gateway error during preflight step |
| `PUT 401` after OPTIONS pass | Actual authentication failed |
| `PUT 403` after OPTIONS pass | Actual authorization failed |
| `PUT 409` / `412` | Actual resource state/preconditions not met |
| `PUT 415` | Actual request media type not accepted |
| `PUT 200` missing ACAO | Browser may withhold response from JavaScript |

**Browsers have no fixed "CORS error HTTP status".** A CORS failure usually manifests as a network error in the Fetch interface; the server may have returned `200`, `401`, or `500` without JS having a `Response` to read.

### Error responses can still need ACAO

```http
HTTP/1.1 422 Unprocessable Content
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Validation failed","status":422}
```

If a frontend on an allowed origin needs to read and display validation errors, **error responses from controllers, security filters, and gateways** must handle CORS consistently. This does not mean exposing stack traces or sensitive information.

## 23. CORS does not replace authentication, authorization, and CSRF

Different verification layers:

| Mechanism | Question |
|---|---|
| **CORS ACAO** | "Which origin's browser may read the response?" |
| **CORS ACAM/ACAH** | "Which method/header names may the browser use on the main request after preflight?" |
| **Authentication** | "Who is calling, and is the credential valid?" |
| **Authorization** | "Is that person allowed to read/modify/delete this resource?" |
| **CSRF protection** | "Is another website triggering an operation via ambient credentials against the user's intent?" |
| **HTTP validation/concurrency** | "Are the body, media type, ETag, and resource state valid?" |

### CORS does not stop all cross-origin writes

An HTML form can submit a cross-origin `POST` under permitted browser/cookie conditions:

```html
<form action="https://account.example.test/settings" method="post">
  <input name="theme" value="changed">
  <button type="submit">Submit</button>
</form>
```

The browser can **send the request without preflight**, then restrict response reading. If the server relies on a session cookie and lacks CSRF controls, side effects can occur. **Missing ACAO is not a complete anti-CSRF defense.**

### Coordinated controls

APIs should use authentication, authorization, CSRF tokens or `Origin`/`Referer` checks where appropriate, `SameSite`/`Secure`/`HttpOnly` cookies, Fetch Metadata such as `Sec-Fetch-Site`, and risk-based validation. Never treat `Origin` as an unforgeable credential because `curl`/Java clients can set that header manually.

**Allowing `Authorization` in ACAH does not mean the bearer token was verified.** The actual token sent on the main request must still be validated.

## 24. Java Spring MVC: centralized configuration of ACAO, ACAM, ACAH

Suppose:

```text
Dev frontend: http://localhost:5173
Dev Java API: http://localhost:8080

=> Cross-origin due to different ports.
```

In a **Spring Web MVC** application, illustrative centralized configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class ApiCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("http://localhost:5173")
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .allowedHeaders("Authorization", "Content-Type", "If-Match")
            .exposedHeaders("ETag", "Retry-After", "X-Request-ID")
            .maxAge(600);
    }
}
```

Mapping to the three headers:

- `allowedOrigins` specifies the source for issuing **ACAO** when request origin matches.
- `allowedMethods` specifies CORS-allowed methods via **ACAM**.
- `allowedHeaders` specifies permitted request header names via **ACAH**.
- `exposedHeaders` creates the **`Access-Control-Expose-Headers`** policy, not replacing ACAH.
- `maxAge` corresponds to preflight caching via **`Access-Control-Max-Age`**.

This example is solely for the `:5173` frontend scenario; it does not enable credentialed CORS. **If the API uses cookies/sessions and `credentials: 'include'`**, allow credentials with exact origins, cookie policies, and separate CSRF controls.

### Must ACAM list OPTIONS in Spring?

You do not need to add `OPTIONS` to the list of **main request methods** solely because browsers use `OPTIONS` for preflight, provided the framework handles CORS preflight properly. However, security filters/gateways must accept `OPTIONS` requests rather than blocking them before the CORS handler.

## 25. Spring Security and gateways: processing order determines success

In Java applications, a request may traverse:

```text
Browser
   |
CDN / reverse proxy / API gateway
   |
Spring Security filter chain
   |
Spring MVC handler / controller
   |
Database / downstream services
```

If a security filter returns `401` on `OPTIONS` before the CORS handler evaluates it, preflight fails. If a gateway returns `502` or `504` without ACAO, JavaScript may see only a CORS error instead of the real error HTTP status.

### One way to configure policy in Spring Security 6

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class ApiSecurityCorsConfig {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(List.of(
            "https://app.example.test",
            "https://admin.example.test"
        ));
        policy.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "DELETE"
        ));
        policy.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "If-Match"
        ));
        policy.setExposedHeaders(List.of("ETag", "Retry-After"));
        policy.setAllowCredentials(true);
        policy.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", policy);
        return source;
    }
}
```

In `SecurityFilterChain`, integrate the CORS processor per your version/project:

```java
// Illustrative excerpt inside SecurityFilterChain:
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Authentication, authorization, and CSRF must still be configured separately.
// Never disable business protections just to make OPTIONS succeed.
```

This is an **alternative/different-context approach** from the MVC configuration above; do not copy both into production and let multiple places emit conflicting CORS headers. Establish **one clear policy source** across gateway, security, and controller; test actual responses on every error branch.

## 26. JavaScript Fetch: distinguishing three response categories

### Simple request without preflight

```js
const publicData = await fetch('https://api.example.test/v1/products', {
  method: 'GET',
  headers: { Accept: 'application/json' }
});
console.log(publicData.status);
```

If the server allows the origin, **ACAO** is the essential header for reading. Do not require ACAM/ACAH just because the client wants JSON.

### JSON request needing preflight

```js
const edit = await fetch('https://api.example.test/v1/products/42', {
  method: 'PUT',
  headers: {
    'Content-Type': 'application/json',
    Authorization: 'Bearer <access-token>'
  },
  body: JSON.stringify({ name: 'Blue pen' })
});
console.log(edit.status);
```

When preflight is required, the server needs appropriate ACAO/ACAM/ACAH; the actual response also needs ACAO.

### Distinguishing HTTP errors from Fetch rejections

```js
async function loadProducts() {
  let response;
  try {
    response = await fetch('https://api.example.test/v1/products');
  } catch (error) {
    return {
      kind: 'no_readable_response',
      possibleCauses: ['CORS', 'network', 'TLS', 'CSP', 'mixed content', 'abort'],
      message: String(error)
    };
  }

  if (response.status === 204) {
    return { kind: 'no_content', status: 204 };
  }
  if (!response.ok) {
    return { kind: 'http_error', status: response.status };
  }
  return { kind: 'success', body: await response.json() };
}
```

`fetch()` **does not reject merely because of `401`/`403`/`500`** when the browser exposes the response to JS. Yet a CORS check failure can make the Promise reject **with no `Response` to read a status**; do not guess a specific HTTP error.

### Do not use `mode: 'no-cors'` to "fix ACAO"

```js
const response = await fetch('https://api.example.test/v1/private', {
  mode: 'no-cors'
});
console.log(response.type);   // Usually opaque
console.log(response.status); // 0 for an opaque filtered response
```

An opaque response **does not let JavaScript read the body or real HTTP status**. `status === 0` is not an HTTP 0 status sent by the API. `no-cors` does not grant permission to bypass SOP/CORS.

## 27. Testing with `curl`: observing the three headers in real HTTP

The examples below use the illustrative domain `example.test`. Run only against test endpoints you are authorized to inspect.

### Inspecting ACAO on an actual GET

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json' \
  https://api.example.test/v1/products
```

Expected:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"items":[]}
```

### Simulating preflight for PUT + Authorization + JSON

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

Expected:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

### Testing a disallowed origin

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://untrusted.example.org' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

The server may omit an eligible ACAO or reject per its own policy. **No CORS rule forces the server to always return `403`**; the browser is the side checking permission.

**Important:** `curl` does not enforce SOP/CORS like a browser. It can read the HTTP body even when browser JavaScript is blocked by CORS. Curl simulates requests/responses, and **does not prove the browser will definitely preflight or be allowed to read the response**.

### Java `HttpClient` is also not a browser

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CorsPreflightProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products/42"))
            .method("OPTIONS", HttpRequest.BodyPublishers.noBody())
            .header("Origin", "https://app.example.test")
            .header("Access-Control-Request-Method", "PUT")
            .header("Access-Control-Request-Headers",
                    "authorization, content-type")
            .build();
        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        System.out.println(response.statusCode());
        System.out.println(response.headers().map());
    }
}
```

This code **sends `OPTIONS` manually**; it is not Java automatically running browser CORS checks. It is helpful for observing HTTP behavior, yet real Fetch testing still requires a browser.

## 28. DevTools: header-by-header debugging workflow

In Network and Console, read in order:

| Step | What to inspect | Explanation |
|---|---|---|
| 1 | **Page origin** | What is `window.location.origin`? |
| 2 | **Request URL** | After redirects, what are target scheme/host/port? |
| 3 | **Request method** | GET/POST/PUT/DELETE? |
| 4 | **Request `Origin`** | Which origin did the browser send; is it `null`? |
| 5 | **Preflight OPTIONS** | Are `Access-Control-Request-Method` and `Access-Control-Request-Headers` present? |
| 6 | **Preflight status** | 2xx status? Was OPTIONS blocked by gateway/auth filter? |
| 7 | **ACAO** | Exact origin match or invalid wildcard for credentials mode? |
| 8 | **ACAM** | Is the intended method permitted by policy? |
| 9 | **ACAH** | Are all requested header names allowed? |
| 10 | **ACAC** | If credentials include, are `true` and specific ACAO present? |
| 11 | **Actual response ACAO** | Did OPTIONS pass while PUT/GET response lacked ACAO? |
| 12 | **Cache** | Is preflight cache, `Vary`, or a CDN-served response involved? |
| 13 | **Other errors** | DNS/TLS, CSP `connect-src`, mixed content, redirect, timeout? |

### Symptom 1 — `OPTIONS 204` yet `PUT` is not sent

Check:

- Does ACAO match `Origin`?
- Does ACAM allow `PUT`?
- Does ACAH allow `authorization` and `content-type`?
- Is an appropriate ACAC present when credentials mode is `include`?

**Status `204` alone does not prove CORS preflight passed.**

### Symptom 2 — `GET` succeeds at HTTP yet Fetch still errors

Check ACAO on the **actual response**. `GET` may skip preflight; missing ACAO causes the browser to block JS reading even when the API returned `200`.

### Symptom 3 — OPTIONS passes, actual `401`/`403`

Address authentication or authorization on the actual request. If the error response has valid ACAO, the frontend will read the error status. Do not open method/header policies to fix a permission error.

### Symptom 4 — `OPTIONS` gets `401` before the controller

Look for a gateway or Spring Security filter demanding credentials on preflight. Handle CORS in the right order, keeping auth on the actual request.

### Symptom 5 — `PUT` has no OPTIONS this time

The browser may be using **preflight cache** from earlier, not that `PUT` became a safelisted method.

### Symptom 6 — Fetch rejects yet there is no HTTP response

Inspect DNS/TLS, CSP, mixed content, HTTP/2 stream or QUIC connection, client abort, and network failure. **Do not infer HTTP status 408/504 from a `TypeError` alone.**

## 29. HTTP/1.1, HTTP/2, and HTTP/3 do not change the meaning of the three headers

HTTP/1.1 preflight:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

In HTTP/2 or HTTP/3, pseudo-headers represent the method and request target:

```text
:method: OPTIONS
:scheme: https
:authority: api.example.test
:path: /v1/products/42
origin: https://app.example.test
access-control-request-method: PUT
access-control-request-headers: authorization, content-type
```

This is a **logical description of header fields**, not a wire dump of HTTP/2/3 frames. `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers` retain the exact same meaning across HTTP versions.

**Connection, TLS, or stream reset errors are not CORS status codes.** When no HTTP response exists, JavaScript cannot obtain a valid HTTP status by guessing.

## 30. Redirects, proxies, and multi-layer policy

### Redirects can change the origin

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-v2.example.test/v1/products/42
Content-Length: 0

```

If the browser follows the redirect, the destination origin may differ; CORS/credentials/method/body across redirects are governed by Fetch rules. Do not inspect ACAO only on the initial URL and assume the final URL allows it too. With `307` or `308`, clients preserve the method when following redirects and must assess the risk of re-sending sensitive bodies.

### Reverse proxies differ from redirects

```mermaid
sequenceDiagram
    participant B as Browser localhost:5173
    participant F as Dev reverse proxy :5173
    participant A as Java API :8080
    B->>F: PUT /api/products/42
    Note over B,F: Same-origin to browser
    F->>A: Proxy PUT /api/products/42
    A-->>F: HTTP response
    F-->>B: HTTP response
```

If the browser calls `http://localhost:5173/api/products/42` and the dev server **proxies server-side** to `:8080`, the browser → proxy hop is **same-origin**. No CORS preflight is needed on that hop. If the server returns a redirect sending the browser to `http://localhost:8080`, the request becomes **cross-origin** again.

### CORS policy must be consistent across gateway/security/controller

A gateway can return `502` before the Java controller runs. A security filter can return `401` before CORS middleware applies. If each layer independently adds ACAO/ACAM/ACAH, duplicate or conflicting headers risk being emitted. **Designate the layer responsible for CORS and test all error paths**, rather than testing only controller `200` responses.

## 31. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "ACAO and ACAM are two names for the same policy." | ACAO is for origin; ACAM is for methods in preflight. |
| "ACAH lists response headers JS may read." | ACAH is for **request header names**; Expose-Headers is for **response headers**. |
| "ACAO uses the full URL with path." | ACAO uses a serialized origin, with no path/query. |
| "ACAO accepts multiple comma-separated origins." | No; return one specific origin or `*` when eligible. |
| "With the same parent domain, the parent domain's ACAO is accepted." | CORS checks the exact origin, including scheme/host/port. |
| "Having ACAO lets JS read cross-origin iframe DOMs." | No; DOM SOP is distinct from the Fetch CORS mechanism. |
| "Wildcard ACAO works with credentials include." | No; use exact origin + ACAC `true` when appropriate. |
| "ACAC true guarantees cookies travel with the request." | Cookies remain subject to SameSite, Secure, Domain, privacy policy. |
| "GET doesn't need ACAO because it doesn't preflight." | Cross-origin CORS-mode GET still needs actual ACAO for JS to read. |
| "Preflight 204 alone is enough." | Must satisfy ACAO/ACAM/ACAH and applicable credentials conditions. |
| "OPTIONS is a method that must appear in ACAM." | What matters is the **intended method**, not always OPTIONS. |
| "ACAM permits the user to delete products." | ACAM does not authorize users; authorization happens on the actual request. |
| "`Allow` in 405 is the same as ACAM." | `Allow` states resource methods; ACAM states CORS policy. |
| "ACAH uses the bearer token value during preflight." | Only the name `authorization` is sent, without the token value. |
| "Header names differing in case fail to match." | Field names are compared case-insensitively. |
| "ACAH is always mandatory on every OPTIONS preflight." | May be omitted if no request header names ask for permission. |
| "GET never preflights." | GET with Authorization/custom headers can preflight. |
| "POST always preflights." | Form POST with safelisted headers can be sent directly. |
| "ACAH `*` always allows Authorization." | `Authorization` requires explicit handling; wildcard has restrictions. |
| "ACAM `*` always allows every method with cookies." | Wildcard does not act as a wildcard when credentials mode is `include`. |
| "Preflight succeeding proves the bearer token is valid." | Preflight does not validate token values/roles. |
| "Not seeing OPTIONS means no preflight is needed." | Preflight cache may be in use. |
| "`Access-Control-Max-Age` is the JSON body TTL." | It caches preflight results, not HTTP responses. |
| "`Vary: Origin` replaces authentication." | Vary is cache metadata, not permission protection. |
| "CORS replaces CSRF." | Forms/requests can cause side effects without preflight. |
| "`Origin: null` is always safe." | Can be an untrusted opaque origin. |
| "CORS error is HTTP 403." | CORS failures generally have no dedicated HTTP status for JS to read. |
| "Curl reading the API proves CORS is right." | Curl does not enforce browser SOP/CORS. |
| "HTTP/2 removes CORS headers." | CORS semantics do not change across HTTP versions. |

## 32. Practice exercises and answers

**Scenario 1 — ACAO and URL.** Page `https://app.example.test/dashboard` calls an API. Server returns `Access-Control-Allow-Origin: https://app.example.test`. Does this value contain the path?

**Answer:** **No**, that is a serialized origin, with no path/query. It matches the page's source origin.

**Scenario 2 — ACAO wrong subdomain.** Browser sends `Origin: https://app.example.test` yet response ACAO is `https://api.example.test`. Can the browser read it?

**Answer:** **No**, because ACAO does not match the source origin, even though both are under `example.test`.

**Scenario 3 — ACAO multiple origins.** Server returns `Access-Control-Allow-Origin: https://a.example.test, https://b.example.test`. Does this allow both?

**Answer:** **No.** Check an allowlist and return **one** matching serialized origin, or a wildcard when eligible.

**Scenario 4 — Simple GET.** Cross-origin GET without preflight. Does the server need ACAO for JavaScript to read the JSON?

**Answer:** **Yes**, in CORS mode the actual response still needs an appropriate ACAO.

**Scenario 5 — OPTIONS asking PUT.** Preflight has `Access-Control-Request-Method: PUT`. ACAM returns `GET, POST`. Does the browser send the actual PUT?

**Answer:** **No** under the failed-preflight flow, because method `PUT` is not permitted.

**Scenario 6 — OPTIONS omitted in ACAM.** Browser asks for PUT. Response ACAM is only `GET, PUT`. Is it wrong solely for not listing OPTIONS?

**Answer:** **No.** What matters is that the intended method PUT is allowed and the server handles OPTIONS preflight.

**Scenario 7 — HTTP `Allow`.** Server returns `405 Method Not Allowed` with `Allow: GET, HEAD`. Can that value be used in place of ACAM?

**Answer:** **No.** `Allow` describes the target resource's methods; ACAM is the CORS response header for preflight.

**Scenario 8 — Authorization.** Browser asks `Access-Control-Request-Headers: authorization`, server returns `Access-Control-Allow-Headers: Content-Type`. Result?

**Answer:** **Fails** because allowance for `authorization` is missing.

**Scenario 9 — Letter case.** Browser asks `authorization`, server allows `Authorization`. Is there an error due to case?

**Answer:** **No**, HTTP field names compare case-insensitively.

**Scenario 10 — Token.** Server returns ACAH `Authorization`. Does that mean the bearer token is valid and the user has PUT permission?

**Answer:** **No.** ACAH only permits the header name; the actual request must verify token and authorization.

**Scenario 11 — POST JSON.** Browser wants to POST JSON without Authorization. Why is ACRH `content-type` present?

**Answer:** `Content-Type: application/json` is not CORS-safelisted, so the `content-type` header name must be checked in preflight.

**Scenario 12 — GET Authorization.** GET is a safelisted method yet still has OPTIONS. Why?

**Answer:** The `Authorization` header is not safelisted, so it can trigger preflight.

**Scenario 13 — DELETE without headers.** Preflight asks for DELETE without `Access-Control-Request-Headers`. Must ACAH be returned?

**Answer:** **Not necessarily**, if no non-safelisted header names ask permission; matching method and origin are still needed.

**Scenario 14 — Wildcard credentials.** Fetch uses `credentials: 'include'`, server returns ACAO `*` and ACAC `true`. Can script read the response?

**Answer:** **No**, wildcard ACAO is invalid for credentials mode include.

**Scenario 15 — Wildcard ACAH.** API uses `Authorization` yet returns only ACAH `*`. Is preflight guaranteed to succeed?

**Answer:** **No.** `Authorization` must be explicitly permitted per Fetch rules.

**Scenario 16 — Wildcard ACAM.** Credentialed request wants PUT, ACAM is only `*`. Should you expect the browser to treat this as all methods?

**Answer:** **No.** Wildcard does not have wildcard effect for credentials mode include; list `PUT` explicitly.

**Scenario 17 — OPTIONS 204, wrong ACAO.** Preflight returns `204` yet ACAO is a different origin. Does the browser send the actual request?

**Answer:** **No**, the preflight CORS check fails despite status 204.

**Scenario 18 — OPTIONS pass, PUT 403.** Is this an ACAM method-list error?

**Answer:** Not necessarily. **Authorization may have rejected the actual PUT**; inspect the actual status and response.

**Scenario 19 — Preflight cache.** First PUT has OPTIONS, next one does not. Why?

**Answer:** The browser may be using **preflight cache**; PUT is still not a CORS-safelisted method.

**Scenario 20 — Vary.** ACAO varies by `Origin` yet CDN caches only by URL. What to check?

**Answer:** `Vary: Origin` and the full cache policy; personal data specifically requires appropriate private/no-store controls.

**Scenario 21 — Expose ETag.** API returns ETag yet `response.headers.get('ETag')` is null. Can adding ACAH ETag fix it?

**Answer:** **No**; `Access-Control-Expose-Headers: ETag` is needed for response headers.

**Scenario 22 — Set-Cookie.** Can JS read `Set-Cookie` using Expose-Headers?

**Answer:** **No.** `Set-Cookie` is a forbidden response-header name in Fetch.

**Scenario 23 — Origin null.** Preflight sends `Origin: null`. Should it be treated as localhost and granted credentials?

**Answer:** **No.** It can be an untrusted opaque origin; an explicit policy is required.

**Scenario 24 — CSRF.** Cross-origin page submits a form POST, API lacks ACAO. Is it certain the server did not modify data?

**Answer:** **No.** The form may have been sent; the backend needs independent auth/authorization and CSRF protection.

**Scenario 25 — Gateway error.** Gateway returns HTTP 502 without ACAO. Frontend sees only a Fetch/CORS error. Can you conclude the Java controller returned 502?

**Answer:** **No**. The gateway can emit a response without the controller ever running; trace/log at the right layer.

**Scenario 26 — Curl.** Curl with a spoofed Origin receives JSON while the browser gets CORS. Is there a contradiction?

**Answer:** **No**. Curl does not enforce browser SOP/CORS; inspect requests/responses in DevTools.

**Scenario 27 — HTTP/2.** Preflight in HTTP/2 has `:method: OPTIONS` and `access-control-request-method: PUT`. What is the current method?

**Answer:** **OPTIONS**. PUT is the intended main request method; framing does not alter semantics.

**Scenario 28 — Same-origin.** Page `http://localhost:8080` calls `PUT http://localhost:8080/api/products`. Is CORS preflight needed?

**Answer:** **No** in standard same-origin cases, yet the actual PUT must still satisfy server auth/validation/CSRF.

## 33. Configuration and verification checklist

1. **Determine the origins** of the page and API URL: scheme, host, effective port.
2. **Distinguish same-site from same-origin**; sharing a parent domain does not waive CORS.
3. **Check `Origin` on requests**, do not confuse it with `Host`/`:authority`.
4. **Check ACAO on actual responses**, even non-preflight GETs.
5. **If ACAO is a specific origin**, require a full source-origin match; do not add path/query.
6. **If ACAO is `*`**, check credentials mode and the public nature of the data.
7. **With credentials include**, use an exact allowed origin and ACAC `true` when needed.
8. **If preflight occurs**, read `Access-Control-Request-Method` and `Access-Control-Request-Headers`.
9. **ACAM must permit the intended method**, not to be confused with method OPTIONS or HTTP `Allow`.
10. **ACAH must permit intended request header names**, and contains no token/body/ETag values.
11. **Specifically permit `Authorization` explicitly** when the API truly needs it; do not rely on wildcards.
12. **Do not blindly reflect arbitrary Origins, methods, or headers** without checking an allowlist.
13. **2xx preflight status is insufficient** if ACAO/ACAM/ACAH are invalid.
14. **Actual response must still pass the CORS check**, even after OPTIONS passes.
15. **Do not require session cookies on standard preflight**; auth/CSRF belong on the actual request.
16. **When reading non-safelisted response headers**, add Expose-Headers; do not confuse with ACAH.
17. **Check `Access-Control-Max-Age` and preflight cache** before assuming missing OPTIONS is a bug.
18. **Use `Vary: Origin` when ACAO varies by Origin**, along with appropriate HTTP cache policies.
19. **Keep authentication, authorization, CSRF, and rate limiting separate** from CORS.
20. **Check error responses from gateways/security/controllers**, not just controller `200`s.
21. **Check the redirect chain, proxies, and final scheme/port**, especially for credentialed requests.
22. **Verify with DevTools and compare with curl/Java**, remembering those do not enforce CORS like browsers.
23. **Do not use `mode: 'no-cors'` expecting to read JSON**; opaque responses do not grant that right.
24. **Do not map every Fetch rejection to HTTP `403` or `504`** without an actual `Response`/status.

**Conclusion:** **`Access-Control-Allow-Origin`** is the centerpiece for **reading cross-origin HTTP responses in the browser**; **`Access-Control-Allow-Methods`** and **`Access-Control-Allow-Headers`** are the server's reply regarding the **intended method and request header names** in a CORS preflight. The browser decides based on Fetch conditions, including credentials and preflight caching. **No header in this trio authenticates users, authorizes resources, or stops all CSRF.** Mastering the distinctions across **Origin – Method – Header names**, as well as **OPTIONS preflight – actual request**, is foundational for configuring Java APIs and diagnosing HTTP client–server errors accurately.

### References

- [WHATWG Fetch — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): CORS checks, ACAO, ACAM, ACAH, credentials, and response filtering.
- [WHATWG Fetch — CORS-preflight fetch](https://fetch.spec.whatwg.org/#cors-preflight-fetch): OPTIONS preflight verification conditions.
- [WHATWG Fetch — CORS-safelisted request-header](https://fetch.spec.whatwg.org/#cors-safelisted-request-header): list and constraints of safelisted headers.
- [WHATWG Fetch — CORS-preflight cache](https://fetch.spec.whatwg.org/#cors-preflight-cache): how browsers store and use preflight results.
- [WHATWG URL — Origin](https://url.spec.whatwg.org/#origin): origin normalization and serialization.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): OPTIONS, Allow, HTTP methods/statuses, field semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Vary, Cache-Control, and representation cache management.
- [MDN — Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin): syntax and wildcard cases.
- [MDN — Access-Control-Allow-Methods](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Methods): methods in preflight.
- [MDN — Access-Control-Allow-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Headers): permitted request header names.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): full explanation of preflight, actual response, and credentials.
- [Spring Security — CORS Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): coordinating CORS with filter chains in Java applications.
