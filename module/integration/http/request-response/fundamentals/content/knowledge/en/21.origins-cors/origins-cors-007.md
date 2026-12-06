# Preflight with `OPTIONS` and Intended Method and Header Information

A frontend at `https://app.example.test` sends a `PUT` to update product details on the API `https://api.example.test`. In the Network tab, you see **two HTTP requests**: first `OPTIONS /v1/products/42`, and only afterward `PUT /v1/products/42`. The `OPTIONS` request carries neither the update JSON nor the bearer token value; instead it contains:

```http
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type
```

This is a **CORS preflight**: the browser **asks the server in advance** whether the intended cross-origin request is allowed to be sent with that **method** and those **request header names**. The server replies with `Access-Control-Allow-*` fields; if the browser accepts, it proceeds to send the **actual business request**. Preflight success **does not mean** the product update succeeded, whereas preflight failure generally means **the actual `PUT` was never sent**.

This lesson belongs to the **Origins and CORS** chapter in the **HTTP request–response fundamentals** module. The goal is to accurately understand the flow **URL → method → request headers/body → preflight OPTIONS → actual request → response status/headers/body → cache, redirect, and connection errors**, especially how to read the *"intended method and header"* fields in preflight without confusing them with API authentication/authorization permissions.

> **Key message:** `Access-Control-Request-Method` describes the **HTTP method about to be used**. `Access-Control-Request-Headers` describes the **intended request header names**, and **does not contain header values**. Neither field is a credential; they allow the server to advertise **CORS policy**, and do not replace authentication, authorization, or CSRF protection.

## 1. Why does the browser need to ask first using `OPTIONS`?

The **Same-Origin Policy (SOP)** restricts JavaScript on one origin from reading data belonging to another origin. **CORS** lets servers declare which origins may read cross-origin responses in the browser. For certain requests outside the CORS-safelisted set, the browser also performs a **preflight** to check whether the server permits the intended method and header names.

Typical scenario:

```text
Frontend: https://app.example.test
Backend:  https://api.example.test

Frontend origin: https://app.example.test
API origin:      https://api.example.test

=> Different origins because hosts differ.
=> Cross-origin Fetch may be subject to CORS and preflight.
```

The browser should not assume an API wants to receive every `PUT`, `DELETE`, or `Authorization`-bearing request from any website. For requests requiring a pre-check, it exchanges **`OPTIONS` first**, then sends the main request if policy is approved.

### Preflight is not a promise of business outcome

```mermaid
sequenceDiagram
    participant J as Frontend JavaScript
    participant B as Browser Fetch
    participant S as API Server
    J->>B: fetch PUT /v1/products/42 + JSON + Authorization
    B->>S: OPTIONS + Origin + Access-Control-Request-*
    S-->>B: 204 + Access-Control-Allow-*
    alt Valid preflight
        B->>S: PUT /v1/products/42 + body + Authorization
        S-->>B: 200/401/403/409/500 + CORS headers
        B-->>J: Response if actual CORS check passes
    else Preflight failed
        B-->>J: Fetch/CORS error
        Note over B,S: Business PUT is not sent in this flow
    end
```

**Preflight checks browser policy**, while the actual request is subject to **authentication, authorization, validation, resource state, quotas, idempotency**, and other server conditions.

## 2. Determine cross-origin before looking for `OPTIONS`

For ordinary HTTP(S) URLs, **origin** consists of **scheme, host, effective port**. Path, query, and fragment **are not** part of the origin.

| Page | Target URL | Cross-origin? | Why? |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | **No** | Only path differs |
| `https://app.example.test` | `https://app.example.test:443/api` | **No** | `443` is the default HTTPS port |
| `http://app.example.test` | `https://app.example.test` | **Yes** | Different scheme |
| `https://app.example.test` | `https://api.example.test` | **Yes** | Different host |
| `http://localhost:5173` | `http://localhost:8080` | **Yes** | Different port |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **Yes** | Different host despite both being loopback |
| `https://app.example.test` | `https://app.example.test:8443` | **Yes** | Different effective port |

**Standard same-origin requests do not need CORS preflight**, even if the method is `PUT` and content type is JSON. However, the server may still enforce its own security checks.

**Same-site does not mean same-origin.** `https://app.example.test` and `https://api.example.test` can share a *schemeful site* yet remain cross-origin. `SameSite` cookies and SOP/CORS use different boundaries.

### Comparing URLs with a parser

```js
const page = new URL('https://app.example.test/dashboard');
const api  = new URL('https://api.example.test/v1/products');

console.log(page.origin); // https://app.example.test
console.log(api.origin);  // https://api.example.test
console.log(page.origin === api.origin); // false
```

Do not split URLs manually on dots or colons to check origin; IPv6, default ports, and URL normalization also apply.

## 3. Which `OPTIONS` requests are CORS preflights?

**`OPTIONS` is a standard HTTP method** with semantics for querying communication capabilities/options of a target resource. CORS preflight **uses the `OPTIONS` method** with characteristic headers, yet **not every `OPTIONS` request is a preflight**.

Example **browser-generated preflight**:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

Example **ordinary `OPTIONS`** sent by an HTTP client to query a resource:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test

```

**Do not look solely at the `OPTIONS` method to declare a request a CORS preflight.** For CORS preflight, the `Origin` and `Access-Control-Request-Method` fields are key indicators of the pre-check mechanism.

### `Access-Control-Request-Method` is not the current request's method

In a preflight request:

```http
OPTIONS /v1/products/42 HTTP/1.1
Access-Control-Request-Method: PUT
```

- The HTTP method **currently being sent** is **`OPTIONS`**.
- The HTTP method **intended for the main request** is **`PUT`**.

If a backend logs every `OPTIONS` request as having updated a product or routes it into a `PUT` controller, that is an incorrect processing flow.

## 4. Structure of a complete preflight request

A preflight can look like this:

```http
OPTIONS /v1/orders/481 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type, if-match
Accept: */*

```

| Component | Example value | Meaning |
|---|---|---|
| **Request line** | `OPTIONS /v1/orders/481` | Browser is querying policy for the target URL |
| **`Host`** | `api.example.test` | Target host in HTTP/1.1 |
| **`Origin`** | `https://app.example.test` | Origin of the request-initiating context |
| **`Access-Control-Request-Method`** | `PATCH` | Method the browser **intends to send next** |
| **`Access-Control-Request-Headers`** | `authorization, content-type, if-match` | Non-safelisted **header names** the main request intends to use |
| **Body** | Typically none | Preflight carries no business body |

In practice, browsers may add connection-control fields or Fetch Metadata. Not all of them are application headers "asking permission" inside `Access-Control-Request-Headers`.

### Header names, not header values

Preflight:

```http
Access-Control-Request-Headers: authorization, content-type
```

**Does not transmit**:

```text
authorization: Bearer eyJhbGci...
content-type: application/json
```

in the value of `Access-Control-Request-Headers`. This header holds a **list of names**, not the bearer token or the JSON content-type value.

**The main request is what sends the actual values**, after the browser accepts preflight and other network/security checks permit.

## 5. `Access-Control-Request-Method`: reading an intended method

The header:

```http
Access-Control-Request-Method: PUT
```

tells the server that the browser wants to send **a main request using `PUT`**. It is not an instruction asking the server to execute `PUT` right now.

| Preflight request | Meaning |
|---|---|
| `OPTIONS` + `Access-Control-Request-Method: PUT` | Wants to send `PUT` |
| `OPTIONS` + `Access-Control-Request-Method: PATCH` | Wants to send `PATCH` |
| `OPTIONS` + `Access-Control-Request-Method: DELETE` | Wants to send `DELETE` |
| `OPTIONS` + `Access-Control-Request-Method: POST` | Wants to send a `POST` with another preflight-triggering condition |
| `OPTIONS` + `Access-Control-Request-Method: GET` | Wants to send a `GET` with another preflight-triggering header/condition |

**`GET` and `POST` can still require preflight** even though they belong to the CORS-safelisted methods, for instance due to `Authorization` or `Content-Type: application/json`.

### HTTP method names must be distinguished accurately

An HTTP method is a **case-sensitive** token under HTTP semantics. `GET` is the standard method; do not arbitrarily normalize method names to grant permissions for methods outside the policy.

In practice, the browser sends the exact method token in `Access-Control-Request-Method`; the server compares it against the **allowed methods list** per CORS/framework rules.

### Distinguishing from `Access-Control-Allow-Methods`

Browser request:

```http
Access-Control-Request-Method: PATCH
```

Server response:

```http
Access-Control-Allow-Methods: GET, PATCH, OPTIONS
```

One is the **intended method**, while the other is the **list of methods allowed by CORS policy**. Having `OPTIONS` in the allow-list is not the main condition making `PATCH` valid; what matters is that the **intended method `PATCH` is permitted**.

## 6. `Access-Control-Request-Headers`: list of intended header names

For example, the frontend wants to send:

```http
Authorization: Bearer <access-token>
Content-Type: application/json
If-Match: "order-v3"
```

Preflight typically advertises only **non-safelisted header names**:

```http
Access-Control-Request-Headers: authorization, content-type, if-match
```

**There is no bearer token, ETag value, or JSON body** in the preflight. This lets the server decide policy on field names, not validate business values.

### Commas and letter case

- `Access-Control-Request-Headers` is a comma-separated list of **header names**.
- Browsers typically emit names in **lowercase** and sorted in this header's representation.
- **HTTP field names are case-insensitive** when matched: `authorization` and `Authorization` are the same name.
- **Do not equate field names with field values**: method `PUT`, content type `application/json`, bearer tokens, and `If-Match` validators each have distinct semantics.

### `Access-Control-Request-Headers` may be absent

A cross-origin `DELETE` with only standard headers triggers preflight **because of the method**, even though the request has no non-safelisted author headers. Preflight then only needs:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: DELETE

```

**`Access-Control-Request-Headers` is not required to appear in every preflight.** Do not write server logic assuming its absence makes the request invalid.

## 7. When does the browser generate a preflight?

A cross-origin request sent in CORS mode typically requires preflight if **the method or request headers fall outside the CORS-safelisted set**, or if a preflight-forcing condition applies under Fetch.

### Methods that do not trigger preflight on their own

The **CORS-safelisted methods** are:

```text
GET
HEAD
POST
```

The methods **`PUT`, `PATCH`, and `DELETE`** are not in this set, so in standard browser CORS flows they **require preflight** unless a valid preflight cache entry applies.

### Commonly safelisted headers, with value constraints

| Header | Illustrative value | Notes |
|---|---|---|
| `Accept` | `application/json` | Value must meet Fetch limits |
| `Accept-Language` | `vi-VN,vi;q=0.9` | Has valid character rules |
| `Content-Language` | `vi-VN` | Has valid character rules |
| `Content-Type` | `text/plain;charset=UTF-8` | Only certain MIME essences are safelisted |
| `Range` | `bytes=0-499` | Must be a valid single-byte-range |

**A safelisted name is not enough**: Fetch also checks values, syntax, unsafe bytes, and length limits. A long `Accept` header or one with disallowed characters can still trigger preflight.

### Commonly safelisted MIME essences for `Content-Type`

```text
application/x-www-form-urlencoded
multipart/form-data
text/plain
```

`Content-Type: application/json` **does not belong to these three MIME essences**, so cross-origin JSON `POST` typically requires preflight.

### Custom headers that commonly trigger preflight

| Header | Why noteworthy? |
|---|---|
| `Authorization` | Not a CORS-safelisted request header |
| `X-Requested-With` | Custom header, not safelisted |
| `X-CSRF-Token` | Custom header, not safelisted |
| `X-Request-ID` | Custom header, not safelisted |
| `If-Match` | HTTP conditional request header, not safelisted |
| `If-None-Match` | Not safelisted when explicitly set by script |
| `Content-Type: application/json` | Non-safelisted media type |

**Preflight can occur even when the method is `GET`.** Being safelisted means satisfying **all relevant conditions**, not just the method.

## 8. 20-request decision table: does preflight appear?

Assume frontend `https://app.example.test` calls API `https://api.example.test` in browser Fetch CORS mode; no preflight cache yet, no additional browser policy, and unlisted headers are normal.

| # | Intended main request | Typical preflight? | Cause |
|---|---|---|---|
| 1 | `GET` without custom headers | **No** | Method and headers safelisted |
| 2 | `HEAD` without custom headers | **No** | Method safelisted |
| 3 | `GET` + `Accept: application/json` | **No** | `Accept` with normal value |
| 4 | `GET` + `Accept-Language: vi-VN` | **No** | Eligible header and value |
| 5 | `POST` + `URLSearchParams` | **No** | `application/x-www-form-urlencoded` |
| 6 | `POST` + normal `FormData` | **No** | `multipart/form-data` generated by browser |
| 7 | `POST` + `Content-Type: text/plain` | **No** | Safelisted media type |
| 8 | `POST` + `Content-Type: application/json` | **Yes** | Non-safelisted Content-Type |
| 9 | `GET` + `Authorization` | **Yes** | Non-safelisted header |
| 10 | `POST` form + `X-CSRF-Token` | **Yes** | Non-safelisted custom header |
| 11 | `GET` + `X-Requested-With` | **Yes** | Non-safelisted custom header |
| 12 | `PUT` + `Content-Type: text/plain` | **Yes** | Non-safelisted method |
| 13 | `PATCH` + `Content-Type: application/json` | **Yes** | Method and Content-Type |
| 14 | `DELETE` without custom header | **Yes** | Non-safelisted method |
| 15 | `GET` + `Range: bytes=0-499` | **No** | Valid single byte range |
| 16 | `GET` + `Range: bytes=0-99,200-299` | **Yes** | Multi-range not safelisted |
| 17 | `GET` + JS-set `If-None-Match` | **Yes** | Non-safelisted conditional header |
| 18 | `PUT` + `If-Match` | **Yes** | Method and precondition header |
| 19 | `POST` + FormData + upload event listener | **Potentially yes** | CORS-preflight flag |
| 20 | `GET` + `credentials: 'include'` without custom headers | **No from credentials alone** | Credentials mode alone does not require preflight |

**Seeing no `OPTIONS` does not prove the request is safelisted.** The browser may be using a valid **preflight cache**. And a request needing no preflight **must still pass the actual response CORS check** if JavaScript wants to read the data.

## 9. Example 1: `PUT` requires preflight solely because of the method

Application request:

```js
await fetch('https://api.example.test/v1/products/42', {
  method: 'PUT',
  headers: { 'Content-Type': 'text/plain' },
  body: 'Blue fountain pen'
});
```

Although `text/plain` belongs to the safelisted media types, **`PUT` is not a safelisted method**.

Preflight may be:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT

```

Server permits:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Max-Age: 300
Vary: Origin, Access-Control-Request-Method

```

**`Access-Control-Request-Headers` is not required** if the browser has no non-safelisted header names needing permission. Here `PUT` alone is sufficient reason to ask ahead.

When preflight succeeds, the browser sends:

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: text/plain

Blue fountain pen
```

The server can return `200`, `204`, `400`, `401`, `403`, `409`, or `415` depending on the API. **CORS permitting a method does not mean the endpoint accepts any media type, user, or body.**

## 10. Example 2: `GET` with `Authorization` must also ask ahead

Frontend:

```js
const response = await fetch('https://api.example.test/v1/private/profile', {
  method: 'GET',
  headers: {
    Authorization: 'Bearer <access-token>',
    Accept: 'application/json'
  }
});
```

`GET` is safelisted and `Accept: application/json` is typically safelisted, yet `Authorization` **is not**. The browser may generate:

```http
OPTIONS /v1/private/profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

Server responds:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: authorization
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**The bearer token does not appear in preflight.** The token is sent in the actual `GET`, where the server validates signature, expiration, scopes, and permissions.

If the token is expired, the actual response might be:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
```

Preflight succeeding and authentication failing **are not contradictory**: they are two distinct decisions.

## 11. Example 3: JSON `POST` and intended request headers

Frontend:

```js
await fetch('https://api.example.test/v1/orders', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'X-Request-ID': 'req-481'
  },
  body: JSON.stringify({ productId: 42, quantity: 1 })
});
```

`POST` is in the safelisted methods list, yet `Content-Type: application/json` and `X-Request-ID` are not safelisted. Preflight:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type, x-request-id

```

Policy response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: content-type, x-request-id
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Actual request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: application/json
X-Request-ID: req-481

{"productId":42,"quantity":1}
```

Actual response might be:

```http
HTTP/1.1 201 Created
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Location, X-Request-ID
Location: /v1/orders/481
X-Request-ID: req-481
Content-Type: application/json

{"id":481,"status":"created"}
```

**`Location` in `201 Created` does not mean redirect**, and **`Access-Control-Expose-Headers` belongs to the actual response**, not to requesting request-header names in preflight.

## 12. How does the server decide from preflight?

A clear policy model:

1. **Identify the target route/URL** and API group being queried.
2. **Read `Origin`** and match against the list of **exact allowed origins**.
3. **Read `Access-Control-Request-Method`** and check whether that method is permitted by CORS policy for this route/origin.
4. **Read `Access-Control-Request-Headers` if present** and check the header names the browser intends to use.
5. **Determine the credentials policy** required by frontend/server; if credentialed requests apply, configure ACAO/ACAC accordingly.
6. **Return a 2xx HTTP status and CORS response headers** when approved, or an appropriate rejection response if not.
7. **Do not perform business operations on preflight**; only after the main request arrives should auth/authorization/validation and application logic run.

```mermaid
flowchart TD
    A["OPTIONS + Origin + Access-Control-Request-Method"] --> B{"Origin in allowlist?"}
    B -->|"No"| X["Do not grant CORS permission"]
    B -->|"Yes"| C{"Intended method allowed by policy?"}
    C -->|"No"| X
    C -->|"Yes"| D{"Intended header names allowed?"}
    D -->|"No"| X
    D -->|"Yes"| E["Preflight 2xx + appropriate ACAO/ACAM/ACAH"]
    E --> F["Browser evaluates response"]
    F --> G{"Passed CORS preflight check?"}
    G -->|"No"| H["Do not send main request"]
    G -->|"Yes"| I["Send main request"]
    I --> J["Backend authenticates, authorizes, processes"]
    J --> K["Actual response + CORS check"]
```

**How the server handles disallowed origins does not have a single mandatory status.** The server can omit CORS permission or apply a dedicated request-rejection policy. The browser is where the **CORS check** runs; a "CORS error" is not a fixed HTTP status like `403`.

### Server decision table

| `Origin` | Intended method | Intended headers | CORS decision |
|---|---|---|---|
| `https://app.example.test` | `GET` | `authorization` | Allow if route allows GET and authorization header |
| `https://app.example.test` | `PUT` | `content-type` | Allow if route allows PUT and content-type header |
| `https://app.example.test` | `DELETE` | None | Allow only if route allows DELETE |
| `https://untrusted.example.org` | `PUT` | `authorization` | Do not grant permission if origin not in allowlist |
| `https://app.example.test` | `PATCH` | `x-secret-internal` | Do not grant permission if this header is not allowed |
| `null` | `GET` | `authorization` | Do not trust automatically; requires explicit policy for opaque origins |

**Allowing a method/header in CORS does not grant permission on the resource.** An unauthorized user must still be rejected on the main request, even when CORS policy lets the frontend send that method.

## 13. Preflight response headers and their purposes

| Response header | Example | Role |
|---|---|---|
| **`Access-Control-Allow-Origin`** | `https://app.example.test` | Origin permitted by the browser in the CORS check |
| **`Access-Control-Allow-Methods`** | `GET, PUT, PATCH` | Methods permitted under CORS policy |
| **`Access-Control-Allow-Headers`** | `authorization, content-type, if-match` | Permitted **request header names** |
| **`Access-Control-Allow-Credentials`** | `true` | Permits credentialed CORS request/response when other conditions match |
| **`Access-Control-Max-Age`** | `600` | Suggested preflight cache duration, in seconds |
| **`Vary`** | `Origin, Access-Control-Request-Method, Access-Control-Request-Headers` | Guides HTTP caches when policy responses vary by request headers |

Typical successful response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, PUT
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**`204 No Content` is a common choice, not the only valid success status.** Fetch evaluates the preflight status and CORS headers. Preflight needs no response body; `204` must not carry content.

### Several headers are not used in the same place

`Access-Control-Expose-Headers` is used to let JavaScript read **response headers on the actual response**, not to permit **request header names** on preflight.

`Allow` in HTTP `405 Method Not Allowed` also differs from `Access-Control-Allow-Methods`. Learners must understand that **HTTP semantics** and **CORS semantics** are two separate verification layers.

## 14. How does `Access-Control-Allow-Methods` differ from `Allow`?

The browser wants to send:

```http
Access-Control-Request-Method: PUT
```

The server grants CORS:

```http
Access-Control-Allow-Methods: GET, PUT, OPTIONS
```

In another scenario, the target resource actually forbids `PUT`:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
Content-Length: 0

```

| Header | Context | Question answered |
|---|---|---|
| `Access-Control-Request-Method` | Browser preflight request | "Which **method** do I want to send next?" |
| `Access-Control-Allow-Methods` | Server preflight response | "Which **methods** does CORS policy allow?" |
| `Allow` | HTTP response, especially `405` | "Which **HTTP methods** does the target resource support?" |

**Preflight must not be used in place of endpoint authorization.** If CORS policy is broader than the resource's real capabilities, the actual request may be sent and then return `405`. Conversely, an endpoint supporting `PUT` does not mean any arbitrary frontend may read cross-origin responses.

## 15. `Access-Control-Allow-Headers` and sensitive headers

Example browser request:

```http
Access-Control-Request-Headers: authorization, content-type, if-match
```

The server can allow:

```http
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match
```

Field names are compared case-insensitively per HTTP rules. **Do not assume the server already validated the bearer token or ETag value** during preflight: they have not been sent yet.

### Wildcard and the `Authorization` header

Some `Access-Control-Allow-*` headers support `*` under Fetch rules, yet **do not rely on wildcard to allow `Authorization`**. `Authorization` is a header name with rules such that **it is not automatically covered by wildcard** in critical cases; the safest and clearest practice is to **declare `Authorization` explicitly** when the endpoint truly permits it.

```http
Access-Control-Allow-Headers: Authorization, Content-Type, If-Match
```

For credentialed requests, wildcard rules have even stricter limits. **Do not use `Access-Control-Allow-Headers: *` as a substitute for controlling header names and trusted origins.**

### Do not let clients arbitrarily inject sensitive headers

Allowing `Authorization` or `X-CSRF-Token` in CORS preflight **does not verify the header value**. The main request is where credentials/CSRF tokens are checked; headers sent by the client remain untrusted input requiring validation and authorization.

## 16. Preflight does not carry business body or credentials like the main request

For a JSON `POST`:

```js
await fetch('https://api.example.test/v1/orders', {
  method: 'POST',
  headers: {
    Authorization: 'Bearer <access-token>',
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({ productId: 42, quantity: 2 })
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

No **JSON request body** is sent, and no **bearer token value** is sent. Standard CORS preflight **does not carry credentials**, even when the main request expects to use cookies/sessions.

### When preflight gets `401` from authentication middleware

If a security filter requires a session cookie on every `OPTIONS` request and returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Content-Length: 0

```

the browser can reject the preflight and **never send the actual `POST` or `PUT` request**. Separate handling of **CORS preflight** from **actual request** authentication according to your framework and API model; **never turn off system-wide authentication** just to make `OPTIONS` succeed.

### Rare implementation exceptions

Some browsers historically exhibited differences regarding **TLS client certificates** on preflight. Do not build preflight authentication relying on these inconsistent behaviors. Under the standard model, preflight is designed to verify CORS policy **without requiring the ambient credentials** of the business request.

## 17. Credentials and the `Access-Control-Allow-Credentials` response header

A frontend calls a cross-origin API with cookies/sessions:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include',
  headers: {
    Accept: 'application/json'
  }
});
```

**`credentials: 'include'` does not trigger preflight by itself.** If method and headers are safelisted, the browser can send `GET` directly without `OPTIONS`. However, for JavaScript to read a **credentialed CORS response**, the server needs to return the appropriate policy:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"User"}
```

### Preflight for a credentialed request

If the method/headers still cause the main request to require preflight, the preflight response needs matching policy, including a specific ACAO and `Access-Control-Allow-Credentials: true` where required by credentials mode:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Standard preflight **carries no cookies/sessions**, yet its reply policy must match the credentials mode of the **main request**.

### Wildcard ACAO is invalid with credentials mode `include`

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

When browser Fetch uses `credentials: 'include'`, ACAO `*` **does not allow JavaScript to read the credentialed response**. Use the **exact allowed origin** when the API intentionally supports credentials.

**Whether cookies are sent also depends on `Domain`, `Path`, `Secure`, `SameSite`, expiry, and browser privacy/partitioning policies.** Valid ACAO/ACAC do not guarantee valid cookies or user permissions.

## 18. Preflight cache: next time you might not see `OPTIONS`

The server can return:

```http
Access-Control-Max-Age: 600
```

Browsers are allowed to cache CORS preflight results under their own conditions and limits, so requests can use the **preflight cache** instead of sending a new `OPTIONS`.

```text
Attempt 1:
    OPTIONS /v1/products/42  -> 204, policy for PUT
    PUT /v1/products/42      -> 200

Attempt 2 shortly after:
    (Uses valid preflight cache if browser permits)
    PUT /v1/products/42      -> 200
    May not have a new OPTIONS
```

**Not seeing `OPTIONS` does not mean the method/header became safelisted.** Cache usage also depends on origin, URL, method, request headers, network partition, and browser implementation details; do not guess the exact cache key from a single field.

### Comparing caching mechanisms

| Mechanism | What does it store/control? |
|---|---|
| `Access-Control-Max-Age` | Browser **preflight** result |
| `Cache-Control: max-age=60` | Freshness of the **HTTP response** |
| `ETag` and `If-None-Match` | Conditional request to revalidate a cached representation |
| `Vary: Origin` | How HTTP caches select response variants by request `Origin` |

**`Access-Control-Max-Age` is not the TTL for API data, bearer tokens, or modification permissions.** Browsers may cap cache duration below the value sent by the server.

### How to verify when debugging

A `PUT` request not emitting `OPTIONS` right now may be using a cached entry from earlier. Test in a fresh browser context or appropriate test setup, comparing headers and URLs. **Do not assume merely enabling "Disable cache" in Network clears all preflight caches**, because preflight caching is distinct from standard HTTP caching.

## 19. `Vary` and intermediary caches when preflight responses vary

If a server responds with CORS policy **depending on `Origin`**, it may need:

```http
Vary: Origin
```

If the preflight policy/response also varies by requested method and headers, the server can use:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

This prevents **intermediary HTTP caches** from accidentally reusing a CORS response variant belonging to a different origin/request. **Browser preflight caching** remains a separate mechanism; do not equate `Vary` with `Access-Control-Max-Age`.

### Do not use CORS headers to protect private data in caches

For user-specific responses, follow HTTP cache semantics and consider `Cache-Control: private` or `no-store`. `Vary: Origin` **does not replace authentication or authorization**, and does not by itself prevent a misconfigured shared cache from serving personal data.

## 20. Preflight failures: common failure modes

| Symptom | Likely cause | Impact |
|---|---|---|
| `OPTIONS` returns `401` | Auth filter requires cookie/token too early | Browser does not send main request |
| `OPTIONS` returns `404` | Route/gateway does not handle preflight | Browser rejects CORS flow |
| `OPTIONS` returns `405` | Server rejects `OPTIONS` in route/policy | Main request is not sent |
| `OPTIONS` returns `301`/`302` | Preflight redirect or unexpected routing | Can cause errors/browser discrepancies; avoid relying on it |
| `OPTIONS` returns `204` without ACAO | Missing origin allowance | Browser rejects preflight |
| ACAO does not match `Origin` | Allowlist has wrong origin/port/scheme | Preflight fails |
| ACAM lacks intended method | Method not allowed by CORS policy | Main request is not sent |
| ACAH lacks requested header name | Insufficient header configuration | Main request is not sent |
| ACAC missing/wrong for matching credentials mode | Credentialed CORS not permitted | Browser rejects under CORS |
| `OPTIONS` returns `500`/`502`/`503` | Application, gateway, or upstream error | Preflight fails |

**`204 No Content` alone is not enough.** The browser still inspects ACAO/ACAM/ACAH and other CORS conditions.

### Distinguishing CORS failures from HTTP errors on the actual request

If preflight succeeds, the server receives the main request. The actual request can return `401 Unauthorized`, `403 Forbidden`, `405 Method Not Allowed`, `409 Conflict`, `412 Precondition Failed`, `422 Unprocessable Content`, or `500 Internal Server Error`.

**An HTTP error response can still be read by JavaScript when actual response CORS is valid.** If an error response lacks ACAO, the script may only see a network-like CORS error even though the server returned a real status.

## 21. CORS preflight does not guarantee CSRF protection

A dangerous misconception is thinking: **"External websites cannot send side-effecting requests because the browser must preflight and their preflight will fail."**

This is untrue for all HTTP requests:

- Certain **cross-origin `POST`s via HTML forms** fall into the category that can be sent **without CORS preflight**.
- The browser may **already send a request** and only afterward block JavaScript from reading the response.
- A server-side client does not enforce SOP/CORS like a browser.
- A sibling subdomain on the same site but a different origin may not be trustworthy.

### Example form sent directly

```html
<form action="https://account.example.test/settings" method="post">
  <input name="theme" value="changed">
  <button type="submit">Submit</button>
</form>
```

If the endpoint relies on a session cookie to mutate data and lacks proper defenses, the request can cause side effects under permitted browser/cookie conditions—**even though the initiating website cannot read the response via CORS**.

### Server-side defense layers

| Defense layer | Function |
|---|---|
| Authentication | Verifies session or token |
| Authorization | Checks user permissions on the resource |
| CSRF token / appropriate `Origin`/`Referer` check | Protects side-effecting operations |
| Cookie `SameSite` / `Secure` / `HttpOnly` | Controls certain cookie sending/reading conditions |
| Fetch Metadata such as `Sec-Fetch-Site` | Supporting signal about site/request context |
| CORS preflight | Policy pre-check for method and request headers in browser |
| Actual CORS check | Decides whether scripts can read the response |

**Preflight does not replace CSRF validation, and CSRF validation does not replace authentication or authorization.**

### Do not dodge preflight by using the wrong `Content-Type`

If the server expects `application/json`, do not change the request to `text/plain` and parse disguised JSON solely to skip `OPTIONS`. Doing so breaks the API contract, can open safelisted request paths with side effects, and makes CSRF control harder.

## 22. `Origin` is not a credential, and preflight is not a user permission channel

Preflight carries:

```http
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type
```

The server uses this information to determine **CORS policy**, not to confirm a user is logged in.

**The browser** controls `Origin` and `Access-Control-Request-*` per Fetch rules, yet **non-browser clients** such as `curl` or Java `HttpClient` can craft arbitrary HTTP requests. Thus servers **must not use an Origin allowlist in place of user authentication**.

### `Origin: null` and missing `Origin`

| Situation | Meaning |
|---|---|
| `Origin: https://app.example.test` | Specific serialized origin present |
| `Origin: null` | May come from an opaque origin; not trusted by default |
| Missing `Origin` | Cannot safely infer same-origin; may be another client/request type |

If the server responds with:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

then distinct opaque origins serializing to `null` can access the response if other CORS/credentials conditions align. **Do not allow `null` by default** in an API holding private data.

## 23. How does preflight relate to redirects, reverse proxies, and HTTP versions?

### Redirects

An initial request can redirect:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-v2.example.test/v1/products/42
Content-Length: 0

```

Preflight and actual requests can encounter redirects or origin changes; browser behavior is governed by Fetch rules, compatibility history, and security. **Do not design APIs relying on preflights redirecting across multiple hosts**; have an endpoint handle CORS directly at the URL the browser calls whenever possible.

`307`/`308` also mean **preserving the method** when clients follow redirects automatically, so for requests with bodies consider the destination and credentials.

### Reverse proxy differs from redirect

```mermaid
sequenceDiagram
    participant B as Browser http://localhost:5173
    participant F as Frontend proxy :5173
    participant A as Backend :8080
    B->>F: PUT /api/products/42
    Note over B,F: Same-origin to the browser
    F->>A: Proxy PUT /api/products/42
    A-->>F: HTTP response
    F-->>B: HTTP response
```

When the browser calls `/api/products/42` on the frontend's own origin and a **server-side proxy** forwards it to the backend, the browser → proxy hop is **same-origin**; no CORS preflight is needed for that hop. If the server returns `302 Location: http://localhost:8080/api/products/42` causing the browser to follow to a different port, the new request becomes **cross-origin**.

### HTTP/2 and HTTP/3

HTTP/1.1 uses a request line:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT

```

In HTTP/2 and HTTP/3, the request target is represented using pseudo-headers:

```text
:method: OPTIONS
:scheme: https
:authority: api.example.test
:path: /v1/products/42
origin: https://app.example.test
access-control-request-method: PUT
access-control-request-headers: authorization, content-type
```

This is a **logical** representation, not a raw HTTP frame dump. **Preflight/CORS semantics do not change** across HTTP/1.1, HTTP/2, and HTTP/3; connection, TLS, or QUIC issues belong to a lower layer that can cause Fetch to fail before any HTTP response exists.

## 24. Java Spring Web MVC: configuring policy for OPTIONS preflight

Suppose:

```text
Frontend: http://localhost:5173
Java API: http://localhost:8080
```

The two URLs are **cross-origin because their ports differ**. In an application using **Spring Web MVC**, you can define a CORS policy for the API:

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
            .allowedHeaders("Content-Type", "Authorization", "If-Match")
            .exposedHeaders("ETag", "Retry-After", "X-Request-ID")
            .maxAge(600);
    }
}
```

Note:

- Configure the **full origin**, not just `localhost` or a parent domain.
- Methods in `allowedMethods` are the **intended main request methods**; you do not necessarily have to add `OPTIONS` to the allowlist just for the browser to perform preflight.
- `allowedHeaders` corresponds to the **request header names** checked in `Access-Control-Request-Headers`.
- `exposedHeaders` applies to **response headers JavaScript needs to read**, not headers permitted to be sent.
- This example **does not enable credentials**; APIs using session cookies need a separate policy and proper CSRF protection.

**Do not configure CORS merely hoping errors vanish:** the API must still accept the right methods/bodies and enforce token/session checks, authorization, and validation.

## 25. Spring Security: handling preflight before authentication properly

With Spring Security, `OPTIONS` may pass through security filters before reaching controllers. If a filter demands a cookie/login on preflight, the request can be blocked.

An illustrative example using **Spring Security 6** with `CorsConfigurationSource`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class ApiCorsPolicy {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.test"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "If-Match"
        ));
        cors.setExposedHeaders(List.of("ETag", "Retry-After"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

In the security filter chain, enable CORS integration as appropriate for your project version, for example:

```java
// Illustrative snippet in HttpSecurity configuration:
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Authentication, authorization, and CSRF are still configured separately.
// Never disable CSRF system-wide just to make OPTIONS succeed.
```

**Do not copy both the MVC and Security configurations simultaneously without analyzing ordering/policy source.** Pick one clear source of policy, test across gateway/security/controller, and test error responses.

### Tracing a route requiring a bearer token in practice

1. `OPTIONS` only queries policy and typically **carries no bearer token value**.
2. The server returns `204` with ACAO/ACAM/ACAH if origin/method/headers are allowed.
3. The browser sends `PUT` with `Authorization`.
4. Security filters check the token, roles, scopes, and resource permissions.
5. The controller handles the request and returns the actual HTTP status.
6. The response emitted by filter/controller/gateway must include appropriate CORS headers if the frontend needs to read status/body.

**Passing preflight does not mean the token is valid or the controller ran.**

## 26. JavaScript Fetch: comparing three real requests

Suppose the frontend runs on `https://app.example.test`:

```js
const base = 'https://api.example.test/v1/products';

// A. GET with valid Accept: typically NO preflight.
const list = await fetch(base, {
  method: 'GET',
  headers: { Accept: 'application/json' }
});

// B. GET with Authorization: typically HAS preflight.
const privateList = await fetch(base + '/private', {
  method: 'GET',
  headers: { Authorization: 'Bearer <access-token>' }
});

// C. PATCH JSON + If-Match: typically HAS preflight.
const edit = await fetch(base + '/42', {
  method: 'PATCH',
  headers: {
    'Content-Type': 'application/json',
    'If-Match': '"product-v7"'
  },
  body: JSON.stringify({ name: 'Blue pen' })
});

console.log(list.status, privateList.status, edit.status);
```

These calls can throw **before any `Response` exists**, e.g. due to CORS/network/TLS/CSP. Only execute side-effecting examples in authorized test environments.

### Handling HTTP status separately from unreadable response errors

```js
async function readProduct(url) {
  let response;
  try {
    response = await fetch(url, {
      headers: { Accept: 'application/json' }
    });
  } catch (error) {
    return {
      kind: 'no_readable_response',
      possibleCauses: ['CORS', 'network', 'TLS', 'CSP', 'mixed content', 'abort'],
      detail: String(error)
    };
  }

  if (!response.ok) {
    return { kind: 'http_error', status: response.status };
  }
  return { kind: 'success', data: await response.json() };
}
```

**`fetch()` does not reject merely for HTTP `401`/`403`/`500`** when the browser lets the script read the response. Conversely, a CORS failure usually manifests as a network error at the JavaScript API, **with no dedicated "CORS status" HTTP code**.

## 27. Using `curl` to simulate OPTIONS without mistaking it for a browser

The `example.test` hosts are **illustrative addresses**; when practicing, substitute an authorized environment and check safety before sending side-effecting requests.

### Preflight for `PUT` + JSON + token

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

Expected response in the example:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

### Preflight when only method `DELETE` triggers the pre-check

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: DELETE' \
  https://api.example.test/v1/products/42
```

There is no `Access-Control-Request-Headers` in the example because there are no non-safelisted application headers to list.

### Preflight for `GET` + bearer token

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: GET' \
  -H 'Access-Control-Request-Headers: authorization' \
  https://api.example.test/v1/private/profile
```

**Curl does not enforce CORS like a browser.** It merely simulates HTTP requests/responses; curl printing JSON when ACAO is missing **does not prove browser JavaScript can read it too**.

### Java `HttpClient` is an HTTP client, not a browser

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class PreflightDiagnosticClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products/42"))
            .method("OPTIONS", HttpRequest.BodyPublishers.noBody())
            .header("Origin", "https://app.example.test")
            .header("Access-Control-Request-Method", "PUT")
            .header("Access-Control-Request-Headers", "authorization, content-type")
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        System.out.println(response.statusCode());
        System.out.println(response.headers().map());
    }
}
```

This is a **manual simulation**, not a browser automatically sending a preflight. A Java client can send `OPTIONS` at any time per code, does not automatically check CORS policy like browser Fetch, and still requires working TLS/network.

## 28. DevTools: identifying why OPTIONS appeared

Open **Network** and **Console** in the browser. Inspect the `OPTIONS` request and main request **for the relevant URL/route**, then read each field:

| Indicator in DevTools | Question to answer |
|---|---|
| **Page origin** | What is `window.location.origin` of the current page? |
| **Request URL** | Which origin does the target URL belong to after resolution/redirects? |
| **Request method of OPTIONS** | Is this a preflight or an app-invoked OPTIONS? |
| **`Origin`** | Which source origin did the browser send? Is it `null`? |
| **`Access-Control-Request-Method`** | What is the intended main method? |
| **`Access-Control-Request-Headers`** | Which request header names are asking permission? |
| **`Access-Control-Allow-Origin`** | Does it match the exact source origin? |
| **`Access-Control-Allow-Methods`** | Does it include the intended method? |
| **`Access-Control-Allow-Headers`** | Does it cover all intended header names? |
| **`Access-Control-Allow-Credentials`** | Does it match the credentials mode? |
| **Preflight status** | Did HTTP 2xx and CORS checks succeed? |
| **Actual request** | Did it appear after OPTIONS or not? |
| **Actual response** | Does it have appropriate ACAO for JS to read status/body? |
| **Cache** | Are `Access-Control-Max-Age`/preflight cache affecting it? |
| **Other errors** | Are there TLS, DNS, CSP `connect-src`, mixed content, or gateway timeouts? |

### Scenario A — `OPTIONS` succeeds, yet `PUT` is `403`

This may be an **authorization failure on the main request**, not a CORS preflight error. If the `403` response has appropriate ACAO, the frontend can read the status and report the permission issue.

### Scenario B — `OPTIONS` gets `401` and `PUT` never appears

Most likely an auth filter/gateway blocked the preflight. Check middleware ordering and CORS policy; never send tokens inside `Access-Control-Request-Headers`.

### Scenario C — `OPTIONS` returns `204` yet frontend still reports CORS

Check whether ACAO matches `Origin`, ACAM includes the method, ACAH covers all header names, ACAC matches credentials mode, or the actual response lacks ACAO.

### Scenario D — `PUT` appears without seeing `OPTIONS`

The browser may be reusing the **preflight cache**. Do not conclude `PUT` suddenly became safelisted.

### Scenario E — `GET` also has `OPTIONS`

Check `Authorization`, `If-None-Match`, custom `X-*` headers, non-safelisted `Range` values, streaming, or other browser conditions.

### Scenario F — No readable HTTP response

A Fetch error can stem from DNS/TLS, CSP, mixed content, abort, or connectivity—not just CORS. Do not translate a JavaScript `TypeError` into HTTP `408` or `504` when no real status exists.

## 29. Misconceptions to avoid

| Misconception | Accurate understanding |
|---|---|
| "Every `OPTIONS` is a CORS preflight." | `OPTIONS` is also a normal HTTP method; check `Origin` and `Access-Control-Request-Method`. |
| "The preflight's method is PUT because of ACRM: PUT." | The current request is **OPTIONS**; PUT is the **intended** main request. |
| "`Access-Control-Request-Headers` contains the bearer token." | It contains only **header names**, not values. |
| "Preflight sends the JSON body for the server to validate." | Preflight carries no business body; the main request sends it. |
| "`Access-Control-Request-Headers` must appear on every preflight." | It can be absent if only the method triggers preflight. |
| "GET never preflights." | GET with `Authorization`/custom headers can still require it. |
| "POST always preflights." | POST with safelisted headers/media type may not need it. |
| "`Content-Type: application/json` is safelisted." | No; the three common MIME essences are form-urlencoded, multipart, text/plain. |
| "`Accept: application/json` and `Content-Type: application/json` are the same." | `Accept` describes the desired response; `Content-Type` describes the request body. |
| "`Access-Control-Allow-Methods` must always contain OPTIONS." | What matters is that the **intended method** is allowed by policy; OPTIONS in the list is not always mandatory. |
| "`Access-Control-Allow-Methods` grants PUT permission on the resource." | No; auth/permissions/resource semantics are checked on the main request. |
| "`Access-Control-Allow-Headers` contains token/ETag values." | It lists permitted **names**, without validating values. |
| "Wildcard ACAH always allows Authorization." | `Authorization` has special rules and should be declared explicitly. |
| "`204` alone proves preflight succeeded." | CORS also checks ACAO/ACAM/ACAH and other conditions. |
| "Preflight succeeding means the DB update succeeded." | The main request has not even been sent when preflight completes. |
| "Preflight must have cookies for auth." | Standard preflight carries no credentials; the main request requires auth. |
| "`credentials: include` forces the browser to preflight." | Credentials mode alone does not trigger preflight. |
| "ACAO `*` is valid with `credentials: include`." | Browsers do not allow reading a credentialed CORS response with wildcard ACAO. |
| "Not seeing OPTIONS means the request is safelisted." | Preflight cache may be in use. |
| "`Access-Control-Max-Age` is the TTL for JSON." | It is for preflight caching, not HTTP representation caching. |
| "CORS preflight stops all CSRF." | Forms or certain requests can be sent without preflight; a separate CSRF policy is required. |
| "The Origin header is an unforgeable credential." | Non-browser clients can craft requests and headers arbitrarily. |
| "`Origin: null` means trusted localhost." | It can be an opaque origin; do not trust by default. |
| "CORS errors are always HTTP `403`." | Browser CORS checks have no fixed HTTP status code. |
| "`curl -X OPTIONS` proves the browser will preflight." | Curl only simulates a request; it does not decide browser Fetch behavior. |
| "HTTP/2 and HTTP/3 have no preflight." | CORS operates independently of HTTP version framing. |

## 30. Practice exercises and answers

**Scenario 1 — Recognizing preflight.** Network shows `OPTIONS` to `/v1/products/42` with `Origin` and `Access-Control-Request-Method: PUT`. Does that mean `PUT` already ran?

**Answer:** **Cannot conclude that.** That is the preflight asking permission for `PUT`. Only after preflight passes does the browser send the actual PUT request.

**Scenario 2 — Header names.** Preflight has `Access-Control-Request-Headers: authorization, content-type`. Where is the bearer token?

**Answer:** **Not in preflight.** That header only lists names; the token can be sent in the main request.

**Scenario 3 — Absent ACRH.** Browser preflights for `DELETE`, yet `Access-Control-Request-Headers` is missing. Did the browser send it wrong?

**Answer:** **No.** `DELETE` triggers preflight itself because the method is not safelisted; there may be no request headers needing to be listed.

**Scenario 4 — GET + Authorization.** Why does a cross-origin GET still produce OPTIONS?

**Answer:** `Authorization` is not in the safelisted request-header set, so it can trigger preflight.

**Scenario 5 — POST JSON.** `POST` is method-safelisted; so why does `Content-Type: application/json` trigger OPTIONS?

**Answer:** Media type JSON is not among the three safelisted MIME essences. Method safelisting **is not enough**.

**Scenario 6 — POST form.** Does `POST` with a `URLSearchParams` body and no custom headers typically require preflight?

**Answer:** **Typically no**, because method and content type can be safelisted; the actual response still needs valid CORS to be read.

**Scenario 7 — ACRM GET.** Preflight contains `Access-Control-Request-Method: GET`. Is this asking the browser to send OPTIONS to read a list of methods?

**Answer:** **No.** It means the main request intends to use GET; the reason for preflight usually lies in headers or another condition.

**Scenario 8 — Method disallowed.** Browser wants `PATCH`, yet ACAM only has `GET, POST`. Is the main PATCH sent?

**Answer:** **No** under the rejected-preflight flow; the browser rejects the intended method.

**Scenario 9 — Missing header.** Browser asks for `authorization, if-match`, yet ACAH only has `content-type, authorization`. Is that enough?

**Answer:** **Not yet**, because `if-match` must also be allowed by policy.

**Scenario 10 — Name vs. value.** Preflight has `if-match` in ACRH. Has the server checked the `"v7"` validator yet?

**Answer:** **Not** via preflight; the real value is sent in the actual request, where the server applies HTTP preconditions.

**Scenario 11 — Wrong ACAO origin.** Request is from `https://app.example.test`, yet preflight returns ACAO `https://example.test`. Is that sufficient?

**Answer:** **No**, not just because they share a parent domain. ACAO must match the sent origin.

**Scenario 12 — Status `204` missing ACAO.** OPTIONS returns 204 without ACAO. Can the browser send PUT?

**Answer:** **No** under standard CORS preflight checks, because permission for the origin is missing.

**Scenario 13 — OPTIONS omitted in ACAM?** Browser wants PUT, response has `Access-Control-Allow-Methods: PUT`. Must `OPTIONS` also be listed?

**Answer:** **Not necessarily.** Preflight requires the intended method to be allowed; OPTIONS is the method of the pre-check itself.

**Scenario 14 — ACAM ≠ Allow.** CORS preflight allows PUT, yet the actual response returns `405 Allow: GET, HEAD`. Does this contradict HTTP?

**Answer:** **Not necessarily a protocol contradiction.** CORS permission and methods currently accepted by the target resource are two different checks; configure policies consistently.

**Scenario 15 — Cookie on preflight.** The API requires a session cookie on OPTIONS, and the browser does not send one. Consequence?

**Answer:** Preflight can be blocked and the actual request never sent. Handle CORS before/separately from auth per framework.

**Scenario 16 — Credentialed CORS.** Frontend uses `credentials: 'include'`, ACAO `*`. Will the browser allow reading the response?

**Answer:** **No.** With credentials mode `include`, wildcard ACAO is invalid.

**Scenario 17 — Preflight 204 then 403.** OPTIONS passes, actual PUT returns 403. Is CORS the cause?

**Answer:** Not necessarily; `403` may be **authorization**. Actual response ACAO is still needed if the frontend wants to read the error.

**Scenario 18 — OPTIONS 401.** Network shows OPTIONS 401 and no PUT. Where to fix?

**Answer:** Inspect the policy/gateway/security filter handling preflight; do not disable authentication globally.

**Scenario 19 — Preflight cache.** First PUT has OPTIONS, next one does not. Has PUT become a safelisted method?

**Answer:** **No.** The browser may have cached the preflight result.

**Scenario 20 — Max-Age.** Does `Access-Control-Max-Age: 600` mean the bearer token remains valid for 10 minutes?

**Answer:** **No.** It only suggests caching the preflight for 600 seconds, subject to browser limits.

**Scenario 21 — Vary.** API returns different ACAO values per `Origin` while a shared cache ignores `Origin`. Risk?

**Answer:** It could serve the wrong CORS response variant. Check `Vary: Origin` and HTTP cache policy.

**Scenario 22 — Cross-site POST form.** An HTML form can submit POST without preflight. Why is CORS insufficient to stop CSRF?

**Answer:** The browser can send side-effecting requests while blocking response reading. CSRF controls and auth/authorization are required.

**Scenario 23 — `Origin: null`.** Should a server return `Access-Control-Allow-Origin: null` for all requests by default?

**Answer:** **No.** Multiple distinct opaque origins serialize to null; a very specific trust policy is required.

**Scenario 24 — Curl.** Curl simulates OPTIONS successfully. Does that prove the browser will always send OPTIONS?

**Answer:** **No.** The browser decides preflight per Fetch; curl only sends manually.

**Scenario 25 — GET without OPTIONS, Fetch fails.** Browser sees HTTP 200 yet frontend receives TypeError. One possible cause?

**Answer:** The actual response lacks a valid ACAO, causing the CORS check to block JavaScript from reading the response.

**Scenario 26 — Redirect.** Preflight receives 302 to another host. Should you depend on this for the API to work across browsers?

**Answer:** **You should not.** Redirects in preflight have specific Fetch/compatibility rules and break easily; prefer having the endpoint handle CORS directly.

**Scenario 27 — HTTP/2.** Preflight request has pseudo-header `:method: OPTIONS` and `access-control-request-method: PATCH`. What is the current request's method?

**Answer:** **OPTIONS**. PATCH is the intended main request method; HTTP/2 does not change this semantics.

**Scenario 28 — Request header case.** Browser sends `access-control-request-headers: authorization`, server permits `Access-Control-Allow-Headers: Authorization`. Do they differ due to capitalization?

**Answer:** **No.** HTTP header names are compared case-insensitively.

**Scenario 29 — Range.** Does `GET` with `Range: bytes=0-499` necessarily preflight?

**Answer:** **Not necessarily**; a valid single-byte-range can be CORS-safelisted if other conditions match.

**Scenario 30 — Broken connection.** Fetch fails due to a TLS handshake failure. Can you conclude OPTIONS received `504`?

**Answer:** **No.** When no HTTP response exists, do not assign an HTTP status; inspect network/TLS and DevTools.

## 31. Practical checklist before fixing preflight errors

1. **Determine the origins of page and API.** Full scheme, host, port; same-site does not automatically waive CORS.
2. **Distinguish preflight OPTIONS from normal OPTIONS.** Check `Origin` and `Access-Control-Request-Method`.
3. **Read the intended method from ACRM**, not from the preflight's OPTIONS method.
4. **Read header names from ACRH**, without assuming token/Content-Type/ETag values were sent.
5. **Remember ACRH can be absent** if only the method or another condition triggered preflight.
6. **Check the cause of preflight:** PUT/PATCH/DELETE, Authorization, JSON Content-Type, custom headers, unusual Range, upload listeners, or streaming.
7. **Verify ACAO** permits the exact origin, not just the parent domain.
8. **Verify ACAM** permits the intended method; do not confuse with `Allow` from `405`.
9. **Verify ACAH** covers all intended request header names and handles `Authorization` explicitly.
10. **Verify 2xx preflight status**, yet never treat `204` alone as sufficient.
11. **With credentials**, verify specific ACAO origin, ACAC, and cookie policies; wildcard ACAO is invalid for credentials mode include.
12. **Do not require session cookies/tokens in standard preflight.** Main request must still pass auth/authorization/CSRF.
13. **If OPTIONS succeeds yet the main request fails**, inspect HTTP status and API contract.
14. **Actual responses must also carry appropriate CORS headers**, including `401`/`403`/`422`/`500` responses from gateways/security layers.
15. **If OPTIONS is missing**, consider preflight cache before claiming the method/header is safelisted.
16. **Check `Access-Control-Max-Age` and `Vary`**, while distinguishing them from HTTP representation caching.
17. **Do not use `no-cors` or mislabel Content-Type to dodge preflight** expecting to still read JSON.
18. **Do not treat preflight as protection against all CSRF**; retain CSRF controls and auth/authorization.
19. **Check redirect chains, reverse proxies, and HTTP versions** when errors appear in only one environment.
20. **Use DevTools to observe the browser**, and curl/Java to check headers, without equating the two client types.
21. **Do not infer an HTTP status from a Fetch/network error** when JavaScript received no `Response`.
22. **Designate one place responsible for CORS** across gateway/Spring Security/MVC, avoiding conflicting headers or missed error paths.

**Conclusion:** CORS preflight is a **pre-check `OPTIONS` request** carrying `Origin`, **`Access-Control-Request-Method`**, and, when needed, **`Access-Control-Request-Headers`**. The browser uses **`Access-Control-Allow-Origin`**, **`Access-Control-Allow-Methods`**, **`Access-Control-Allow-Headers`**, and other credential/cache conditions in the response to decide whether to send the **main request**. **Preflight carries no business body or token values, does not prove the main request will succeed, and does not replace server security.** Reading the differences accurately between the **current method OPTIONS**, **intended method PUT/POST/GET**, and **intended header names** enables accurate, secure, and consistent client–server debugging across HTTP/1.1, HTTP/2, and HTTP/3.

### References

- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): CORS checks, preflight, and Access-Control headers.
- [WHATWG Fetch Standard — CORS preflight fetch](https://fetch.spec.whatwg.org/#cors-preflight-fetch): algorithm for sending OPTIONS and evaluating preflight responses.
- [WHATWG Fetch Standard — CORS-safelisted request-header](https://fetch.spec.whatwg.org/#cors-safelisted-request-header): headers/values requiring no pre-check under eligible conditions.
- [WHATWG Fetch Standard — CORS preflight cache](https://fetch.spec.whatwg.org/#cors-preflight-cache): how browsers can reuse preflight results.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): scheme, host, port, and serialized origins.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): OPTIONS, Allow, status codes, content, and conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Vary` and HTTP cache semantics.
- [MDN — CORS preflight request](https://developer.mozilla.org/en-US/docs/Glossary/Preflight_request): explanation of OPTIONS/Origin/Access-Control-Request-*.
- [MDN — Access-Control-Request-Method](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Request-Method): intended method.
- [MDN — Access-Control-Request-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Request-Headers): list of intended request header names.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): preflight, credentials, and debugging.
- [Spring Security — CORS Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): handling CORS with the security filter chain in Java.
