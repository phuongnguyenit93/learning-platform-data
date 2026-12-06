# The `Origin` Header and the Server's Role in Granting Permission

A web page at `https://app.example.test` calls an API at `https://api.example.test`. The request contains the header:

```http
Origin: https://app.example.test
```

This header tells the API the **origin of the request-initiating context**, yet **it is not an identity certificate**. The server can use it to choose a CORS policy, though whether the browser lets JavaScript read the response also depends on response headers, credentials mode, and Fetch rules. If the client has already sent side-effecting data, **lacking CORS permission does not mean the operation definitely did not occur**.

In this lesson, we focus on the question: **How should the server read `Origin`, decide what to permit, and respond with which headers?** This lesson belongs to the **Origins and CORS** chapter of the **HTTP request–response fundamentals** module. Alongside URLs and status codes, we will cover methods, request/response headers, bodies, redirects, caching, HTTP versions, connections, and gateway layers so client–server communication has accurate semantics.

> **Key point:** `Origin` is **request-initiator information**. `Access-Control-Allow-Origin` is **the server's declaration for the browser to check response-read permission under CORS**. **Authentication/authorization** is what determines which resources the caller may view or modify; **CSRF protection** controls the risk of requests causing unintended side effects.

## 1. Read `Origin` accurately before deciding

For ordinary HTTP(S) URLs, an **origin** is the tuple:

> **Origin = (scheme, host, effective port)**.

Example:

```text
URL:    https://app.example.test:8443/orders/42?view=full#details
        └─scheme─┘ └────host────┘ └port┘

Origin: https://app.example.test:8443
```

**Path**, **query**, and **fragment** do not belong to the origin. Nor is the fragment sent in the HTTP request-target.

| URL A | URL B | Same-origin? | Reason |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b?x=1` | **Yes** | Only path/query differ |
| `https://app.example.test` | `https://app.example.test:443` | **Yes** | `443` is the HTTPS default port |
| `http://app.example.test` | `http://app.example.test:80` | **Yes** | `80` is the HTTP default port |
| `https://app.example.test` | `http://app.example.test` | **No** | Different scheme |
| `https://app.example.test` | `https://app.example.test:8443` | **No** | Different port |
| `https://app.example.test` | `https://api.example.test` | **No** | Different host |
| `http://localhost:5173` | `http://localhost:8080` | **No** | Different port |
| `http://localhost:8080` | `http://127.0.0.1:8080` | **No** | Different host |

**Same company, same DNS zone, same IP address, or same TLS certificate does not automatically create same-origin.** Browsers rely on normalized URL components, not corporate ownership.

### How is `Origin` represented?

The typical value is a **serialized origin**:

```http
Origin: https://app.example.test
```

Or with a non-default port:

```http
Origin: https://app.example.test:8443
```

For an **opaque origin**, the value is typically represented as:

```http
Origin: null
```

**`Origin: null` is not an empty string, a hostname `null`, or confirmation of a trusted source.** It can represent distinct opaque origins. In modern browser requests, the value is typically **one serialized origin** or `null`; RFC 6454 described the possibility of carrying a list of origins in certain contexts, so **do not blindly split `Origin` into a list of allowed origins** to configure ACAO.

## 2. What questions does `Origin` help answer—and what does it not answer?

Suppose a user opens `https://shop.example.test` and JavaScript calls `https://api.example.test/v1/products`:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Accept: application/json

```

`Origin` gives the server **information sent by the browser about the request-initiating context**. It is useful when the server needs to make a CORS decision:

> "Is the application at `https://shop.example.test` among the origins for which the API is configured to allow JavaScript to read the response?"

However, `Origin` **does not prove**:

- That the caller is logged in or holds a valid access token.
- That the caller has permission to read `/v1/products` or perform writes on the resource.
- That the request was definitely created by a browser; non-browser clients can forge headers.
- That the initiating website is free of XSS or compromise.
- That the request is not CSRF or has no side effects.
- That the browser will definitely let scripts read the response after the server processes it.

CORS policy is only **one layer** of authorization decisions; other business and security layers remain independent.

## 3. Distinguishing `Origin`, `Host`, `Referer`, and `Sec-Fetch-Site`

A request can contain:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Referer: https://shop.example.test/cart
Sec-Fetch-Site: same-site
Content-Type: application/json

{"productId":42,"quantity":1}
```

| Field | Role | Can it replace authentication? |
|---|---|---|
| **`Host`** | **Target** host/authority of the HTTP/1.1 request | **No** |
| **`Origin`** | Origin of the **request-initiating context**, per browser/Fetch rules | **No** |
| **`Referer`** | Referring URL when sent, subject to `Referrer-Policy` | **No** |
| **`Sec-Fetch-Site`** | Browser indicator of same-origin/same-site/cross-site/none relationship | **No** |
| **`Authorization`** | Credential presented by the client for server verification | Must be **verified by the server**; its mere presence is not enough |

**`Host: api.example.test` does not conflict with `Origin: https://shop.example.test`**: the former is the **target**, the latter is the **initiating source**.

### Same-site does not mean same-origin

```text
Page: https://shop.example.test
API:  https://api.example.test

Different hosts => cross-origin.
Scheme and registrable domain may match => same-site.
```

Browsers still enforce CORS on cross-origin Fetch requests even when `Sec-Fetch-Site: same-site`. Servers should not treat every `same-site` request as "allowed to read data" or "allowed to POST" because a sibling subdomain on the same site may not be trusted.

### HTTP/2 and HTTP/3

In HTTP/2 and HTTP/3, routing fields are expressed using pseudo-headers:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/products
origin: https://shop.example.test
```

This is a **logical representation of header fields**, not a wire-level HTTP/1.1 request line. **CORS and the meaning of `Origin` do not change simply because transport uses HTTP/2 or HTTP/3.**

## 4. Does `Origin` appear in every HTTP request?

**No.** Browsers decide whether to send `Origin` based on the Fetch context, request mode, method, redirects, and related rules. For example:

- A **cross-origin `fetch()` in CORS mode** typically sends `Origin`.
- Certain **`POST` requests** or state-changing requests can carry `Origin` even when same-origin.
- Certain navigations, resource requests, or `GET` requests in other contexts may **omit** `Origin`.
- For documents with an opaque origin, the browser may send **`Origin: null`**.
- A non-browser HTTP client like Java `HttpClient` or `curl` can send requests **without `Origin`**, or set this header arbitrarily.

**Do not infer "missing `Origin` ⇒ same-origin request".** Its absence may stem from the client type or a different request mechanism, not proof of access rights.

### Browser JavaScript cannot arbitrarily set `Origin`

In browser Fetch, `Origin` is a **forbidden request-header name** for application JavaScript. The following snippet is **not** a way to choose another origin:

```js
// DO NOT use this expecting to spoof Origin via browser Fetch.
fetch('https://api.example.test/products', {
  headers: {
    Origin: 'https://trusted.example.test'
  }
});
```

The browser controls `Origin` in the relevant context. **Yet the server must not treat `Origin` as an anti-spoofing signature**, because non-browser clients can construct HTTP requests directly with any syntactically valid value.

## 5. CORS solves "allowing response reads", not granting processing permission

Three behavior categories to separate:

| Behavior | Example | Key rule |
|---|---|---|
| **Cross-origin reads** | `fetch().json()`, reading response headers | Browser enforces SOP/CORS |
| **Cross-origin writes** | HTML form POST, certain side-effecting requests | May be sent; server must enforce auth/CSRF |
| **Cross-origin embeds** | Images, iframes, classic scripts, stylesheets | Have dedicated embedding mechanisms: SOP/CSP/CORP/COEP... |

For example, a cross-origin request not requiring preflight has **reached the API**:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test

```

The server can process it normally and return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":42,"name":"Fountain pen"}]}
```

**Missing `Access-Control-Allow-Origin`** can cause the browser to **prevent JavaScript from reading the body**, even though the server processed it and returned `200`. A browser CORS check does not undo a request that has already been processed.

**Therefore, the server must make two distinct types of decisions:**

1. Should it process this request according to **auth, authorization, CSRF, validation, quotas, and method**?
2. Should it advertise **CORS permission** so the browser at the initiating origin can **read the response**?

The two decisions are related in system design, yet **are not identical**.

## 6. Model for how a server decides based on a request `Origin`

For an API supporting browsers, the processing flow can be modeled as follows:

```mermaid
flowchart TD
    A["Server receives HTTP request"] --> B{"Has Origin header?"}
    B -->|"No"| C["Do not infer same-origin; apply endpoint/client policy"]
    B -->|"Yes"| D{"Origin in trusted allowlist?"}
    D -->|"No"| E["Do not grant CORS read permission; may reject per policy"]
    D -->|"Yes"| F{"Is this a valid preflight OPTIONS?"}
    F -->|"Yes"| G{"Method and headers allowed?"}
    G -->|"No"| H["Reject preflight"]
    G -->|"Yes"| I["Return preflight 2xx + appropriate Access-Control-Allow-*"]
    F -->|"No"| J["Check auth/authorization/CSRF and handle request"]
    J --> K["Return real status/body + appropriate ACAO when allowed"]
    C --> L["Handle request per server policy"]
    E --> L
```

The diagram is an **illustrative model**, not a mandatory middleware order for every framework. A server can **reject disallowed origins** at the CSRF defense layer, or still process a public request while **omitting CORS headers**. Application behavior must be governed by an **explicitly designed policy**, not merely the presence of a header.

### Simplified decision table

| Scenario | Execute business logic? | What should the CORS response look like? |
|---|---|---|
| Public `GET`, allowed `Origin` | Yes, if request is valid | ACAO matching origin or appropriate wildcard |
| Public `GET`, disallowed `Origin` | May still return HTTP response | Do not grant ACAO to that origin |
| Sensitive `POST`, disallowed `Origin` | May need to reject per CSRF/security policy | Do not grant CORS permission; return error per policy |
| Preflight for `PUT` with allowed origin/method/headers | Do not execute business `PUT` yet | Return preflight 2xx with ACAO/ACAM/ACAH |
| Preflight `OPTIONS` missing required conditions | Main request not sent via Fetch if it fails | Do not emit false permission; may return error |
| Same-origin `GET` | Process per auth/business rules | CORS generally not needed for same-origin script reads |
| Request without `Origin` | Depends on client and endpoint | Do not emit ACAO or claim trusted by default |

## 7. Simple flow: allowing the frontend to read a `GET` response

Setup:

```text
Frontend: https://app.example.test
Backend:  https://api.example.test
```

JavaScript:

```js
const response = await fetch('https://api.example.test/v1/products', {
  method: 'GET',
  headers: { Accept: 'application/json' }
});
const products = await response.json();
```

Browser sends:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

The API recognizes the origin in its allowlist and returns:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json
Cache-Control: public, max-age=60

{"items":[{"id":42,"name":"Fountain pen"}]}
```

When other CORS conditions match, the browser lets the script read `status`, `Content-Type`, and the body. **`Access-Control-Allow-Origin` (ACAO) must be understood as a response header**, not a field the client sends to request permission.

### What if the origin is not allowed?

Suppose the request has:

```http
Origin: https://untrusted.example.org
```

For a public endpoint, the API can still return HTTP data **without ACAO**. A browser on that origin will not grant CORS-mode read permission. Or the server may return `403` due to a **separate request-rejection policy**. There is no rule that "CORS failure = HTTP `403 Forbidden`".

**Do not call status `200` "CORS succeeded"** when ACAO is missing; the HTTP status and the browser CORS check outcome are two separate steps.

## 8. What values may `Access-Control-Allow-Origin` contain?

For a normal CORS response, ACAO contains **one** specific serialized origin:

```http
Access-Control-Allow-Origin: https://app.example.test
```

Or wildcard:

```http
Access-Control-Allow-Origin: *
```

The value `null` has special meaning for opaque origins:

```http
Access-Control-Allow-Origin: null
```

However, **`null` should not be allowed by default**, especially with credentials.

### Do not list multiple origins separated by commas

**Incorrect** example:

```http
Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test
```

ACAO is not a header that accepts a comma-separated list of origins for the browser to pick from. To allow multiple origins, the server must:

1. Read the `Origin` sent in the request.
2. Compare against the **allowlist**.
3. If matched, return **one** ACAO corresponding to the allowed origin.
4. If the response varies by `Origin`, configure **`Vary: Origin`** appropriately.

Do not confuse ACAO with `Access-Control-Allow-Methods` or `Access-Control-Allow-Headers`, which take lists of method/header names under their own rules.

## 9. Designing a safe server-side allowlist

Suppose a system trusts only three frontends:

```text
https://app.example.test
https://admin.example.test
http://localhost:5173   (for dev environment only)
```

**Production configurations should not accidentally retain localhost or dev-only origins** without an explicit reason and controls.

### Pseudo-code checking exact origins

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test'
]);

function applyCorsHeaders(res, requestOrigin) {
  if (!requestOrigin || !allowedOrigins.has(requestOrigin)) {
    return; // Do not grant cross-origin read permission via CORS.
  }

  res.setHeader('Access-Control-Allow-Origin', requestOrigin);
  res.setHeader('Vary', 'Origin');
}
```

This is **illustrative pseudo-code**, not complete HTTP middleware: you also need to consider preflight, caching, existing `Vary` headers, credentials, and error responses. For a small, fixed set of canonicalized exact origins, string matching is easier to audit than complex pattern rules.

### Dangerous checks

**Avoid using**:

```js
// WRONG: external hosts can contain this substring.
origin.includes('example.test')

// WRONG: hostname could be "evil-example.test" or an unwanted pattern.
origin.endsWith('example.test')

// WRONG: ignores specific scheme/port and over-trusts parent domain.
origin.includes('trusted')
```

In particular, `https://app.example.test` **differs** from `http://app.example.test` and **differs** from `https://app.example.test:8443`. CORS origin checks must inspect the complete **scheme, host, port**.

If dynamic subdomains must be permitted, you need a **verified tenant/domain management mechanism**, standard URL parser, hostname boundary rules, allowed schemes/ports, and Public Suffix List where appropriate. Do not infer that a name with the same DNS suffix shares the same trust level.

### Do not treat `Origin` as a signature

When a browser generates this header, application JavaScript cannot arbitrarily set another `Origin` via Fetch. Yet server-side clients can still spoof it. Therefore, an Origin allowlist only states **which origin the browser is instructed to allow reading**; it does not replace user permissions or request verification.

## 10. Preflight: the server decides in advance on method and request headers

For cross-origin requests using methods or headers outside the CORS-safelisted set, the browser may send a **preflight `OPTIONS`** before sending the main request.

JavaScript example:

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

`PUT`, the `Authorization` header, and content type `application/json` cause this request to go through standard preflight.

### Step 1 — Browser asks the server

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

`Origin` answers **who wants to call**. `Access-Control-Request-Method` and `Access-Control-Request-Headers` answer **which method/headers are intended** in the main request.

### Step 2 — Server checks against policy

The server should check:

1. Is `Origin` in the allowlist for this endpoint/API group?
2. Is method `PUT` allowed by CORS policy from that origin?
3. Are request header names `authorization` and `content-type` allowed?
4. Is the request valid under applicable preflight/route rules?
5. If credentials are expected, does the response require **ACAC** policy and a specific ACAO?

If permitted, the server can return:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

### Step 3 — Browser sends the main request

```http
PUT /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: application/json
Authorization: Bearer <access-token>

{"name":"Blue pen"}
```

The API must **perform authentication, authorization, validation, and updating** as with any normal request, then return an appropriate response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"id":42,"name":"Blue pen"}
```

**Preflight success does not guarantee business success of the main request.** The `PUT` request can still return `401`, `403`, `409`, `412`, or `500`; the actual response also needs appropriate CORS headers if JavaScript needs to read status/body.

### Two-request sequence diagram

```mermaid
sequenceDiagram
    participant J as Frontend JavaScript
    participant B as Browser Fetch
    participant S as API Server
    J->>B: fetch PUT + JSON + Authorization
    B->>S: OPTIONS + Origin + Access-Control-Request-*
    S-->>B: 204 + ACAO/ACAM/ACAH
    alt Valid CORS preflight
        B->>S: PUT + Origin + JSON + Authorization
        S-->>B: HTTP status/body + ACAO
        B-->>J: Response if actual CORS response is valid
    else Invalid preflight
        B-->>J: Fetch/CORS error
        Note over B,S: Main PUT is not sent
    end
```

## 11. Preflight is not user authentication

A common implementation bug is authentication middleware **requiring a session cookie on the preflight `OPTIONS` itself**, and rejecting it before the CORS handler checks `Origin`, method, and request headers.

**Standard CORS preflight does not send cookies/credentials**, even when the main request expects to use `credentials: 'include'`. Therefore, do not require a preflight `OPTIONS` to carry a login cookie just to learn the CORS policy. The browser may never send the main request if preflight fails.

That **does not mean opening the whole API to strangers**:

- The preflight handler only replies with **CORS policy** within allowed origins/methods/headers.
- The main request **still requires authentication, authorization, CSRF validation, quotas, and business logic**.
- The server can scope preflight by route and policy so it does not advertise broader capabilities than necessary.

### `204` is not the only status that can be used

`204 No Content` is common because preflight needs no body. Another successful **2xx HTTP status** can also satisfy Fetch, provided the other CORS conditions are met. **Do not build business JSON in preflight for the browser to "parse the result"**: the browser uses headers and status to decide whether to send the main request.

### `Access-Control-Max-Age`

```http
Access-Control-Max-Age: 600
```

This header tells the browser it may **cache the preflight result** within browser limits—**not the TTL of JSON, tokens, or operation permissions**. Preflight caching is a separate mechanism and is not equivalent to `Cache-Control: max-age=600` on the actual response.

## 12. When is preflight needed, and when is it not?

**Not every cross-origin request triggers preflight.** Requests falling within **CORS-safelisted methods/headers** can be sent directly, after which the browser inspects the response.

| Request from browser | Usually requires preflight? | Notes |
|---|---|---|
| `GET` with `Accept: application/json` | **No** in typical cases | Response still needs valid CORS for script to read |
| `HEAD` with safelisted headers | **No** in typical cases | `HEAD` has no response body |
| `POST` with `Content-Type: application/x-www-form-urlencoded` and safelisted headers | **No** in typical cases | Can cause side effects; needs CSRF policy |
| `POST` with `Content-Type: multipart/form-data` and safelisted headers | **No** in typical cases | Subject to additional header/body conditions |
| `POST` with `Content-Type: text/plain` and safelisted headers | **No** in typical cases | Can also cause side effects |
| `POST` with `Content-Type: application/json` | **Usually yes** | JSON is not among the three commonly safelisted media types |
| `PUT` or `DELETE` | **Yes** in standard CORS flow | Non-safelisted method |
| `GET` with `Authorization` | **Usually yes** | `Authorization` header is not safelisted |
| Request with custom header `X-Trace-Id` | **Usually yes** | Custom headers are usually not safelisted |

This is a guiding table; the Fetch Standard also checks **header values/lengths and other conditions**. Do not use rules like "GET never preflights" or "POST always preflights".

**No preflight does not mean the server approved the request.** It only means the browser may send the main request immediately and then check the CORS response.

## 13. `Access-Control-Allow-*`: what does each header permit?

| Response header | When is it used? | Do not misunderstand |
|---|---|---|
| **`Access-Control-Allow-Origin`** | Tells the browser which origin may read the CORS response | Does not authenticate the user |
| **`Access-Control-Allow-Credentials`** | When allowing the browser to read a credentialed CORS response | Does not guarantee cookies are actually sent |
| **`Access-Control-Allow-Methods`** | Preflight: which HTTP methods are allowed by CORS policy | Does not grant business authorization |
| **`Access-Control-Allow-Headers`** | Preflight: which request header names are allowed | Does not prove a token is valid |
| **`Access-Control-Max-Age`** | Preflight caching | Not an API content TTL |
| **`Access-Control-Expose-Headers`** | Additional response headers JS may read | Cannot expose forbidden `Set-Cookie` |

### `Access-Control-Allow-Methods` differs from `Allow`

```http
Access-Control-Allow-Methods: GET, POST, PUT, OPTIONS
```

This header **serves CORS preflight checks**. By contrast:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD

```

`Allow` indicates which HTTP methods the target resource currently supports under `405` semantics. A server can **permit `PUT` in CORS preflight** and then reject the business `PUT` because the resource/role/conditions do not permit it.

### `Access-Control-Allow-Headers` and `Authorization`

When the main request includes `Authorization`, declare this header explicitly if policy allows it:

```http
Access-Control-Allow-Headers: Authorization, Content-Type
```

Do not rely vaguely on a wildcard for all headers/credentials; under Fetch, certain cases and sensitive header names like `Authorization` have special rules. Header names are matched case-insensitively per HTTP rules, independent of the capitalization shown in examples.

## 14. Credentials: cross-origin, same-site, and cookies

Example:

```text
Frontend: https://app.example.test
API:      https://api.example.test

Cross-origin because hosts differ.
May be same-site because registrable domains match.
```

A session cookie may be eligible to be sent to the API under cookie rules, yet `fetch()` defaults to **credentials mode `same-origin`**:

```js
// Does not automatically carry cookies to another origin under default mode.
await fetch('https://api.example.test/account/me');
```

If the API is designed for cross-origin session cookies:

```js
const response = await fetch('https://api.example.test/account/me', {
  credentials: 'include',
  headers: { Accept: 'application/json' }
});
```

The server must return an appropriate credentialed CORS response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"User"}
```

### Wildcard ACAO is invalid with credentials mode `include`

Incorrect configuration example for credentialed Fetch:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

The browser **does not allow JavaScript to read the response under CORS** if ACAO is `*` when credentials mode is `include`. This holds under credentials-mode rules regardless of whether any cookie was actually sent.

### Cookie policies still apply independently

`credentials: 'include'` **does not guarantee cookies are sent**. The browser also checks:

- `Domain` or host-only cookie.
- `Path` and `Expires`/`Max-Age` lifetime.
- `Secure` and connection type.
- `SameSite=Lax`, `Strict`, or `None` per site context.
- Privacy / third-party-cookie blocking / partitioning mechanisms.

**Same-site does not waive CORS**, and successful CORS does not force the browser to send cookies against its policies.

## 15. `Origin: null` and special origins

A request may originate from an **opaque origin**, such as certain `data:` documents or sandboxed iframes lacking `allow-same-origin`.

```http
GET /private HTTP/1.1
Host: api.example.test
Origin: null

```

Do not interpret `null` as "no CORS", "localhost", "from our own file", or "no authentication needed". Two distinct opaque origins **can both serialize to `null`** even though they are not same-origin with each other.

### Why shouldn't `null` be allowed by default?

If an API returns:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

... then opaque contexts represented by the browser as `null` can fall within the allowed CORS scope when other conditions match. This is **very easy to make overly broad** if the server treats `null` as a privileged origin. Only allow it after a **specific risk model and concrete need**; by default, do not treat `null` as trusted.

### `file:`, `about:blank`, and `blob:`

- `file:` URLs are subject to special/browser-dependent origin rules; do not assume all local files are same-origin.
- `about:blank` in certain contexts **inherits the origin** of its creator document; it is not always opaque.
- `blob:` URLs generally carry the origin of the environment that created the Blob URL under specific rules.

For special cases, **do not parse a bare `Origin` string alone to certify document identity**.

## 16. Missing `Origin` and spoofing `Origin` from non-browser clients

Scenario where the server receives:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Accept: application/json

```

No `Origin` is present. This could be because:

- It is a non-browser client.
- It is a request/navigation type for which the browser does not send this header.
- A special proxy/client context.

You cannot conclude "the request came from same-origin" or "the request is safe". For a public API, the server can still respond; for a sensitive API, it must still check auth/authorization, CSRF rules, and request provenance per appropriate policy.

### Comparing with `Origin: null`

| Request header | Meaning |
|---|---|
| Missing `Origin` | Header **is absent**; do not infer context |
| `Origin: null` | Header has a serialized opaque origin/`null` value |
| `Origin: https://app.example.test` | Browser/client provided a specific serialized origin |

**Do not treat a missing header and the value `null` as equivalent.**

### `curl` can set `Origin` manually

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  https://api.example.test/v1/products
```

`curl` does not enforce SOP/CORS like a browser; it can read the response even if the API does not allow that origin via ACAO. It can also send an `Origin` reflecting no real web page at all. Thus **`Origin` can never be the sole basis for granting data access**.

## 17. When the server rejects: it doesn't always have to be `403`

Distinguish two meanings of "not allowed":

1. **Not allowing the browser to read a cross-origin response:** The server does not emit a valid ACAO for that origin, so the browser's CORS check fails.
2. **Not allowing the request to execute business logic:** The server enforces authentication, authorization, CSRF, method, or validation and may return a status like `401`, `403`, `405`, or `422`.

For example, for a public `GET` from a non-allowlisted origin, the server can still return `200` without ACAO. The browser will not let scripts read the response in CORS mode.

For a sensitive `POST`, the server can **actively refuse processing** if CSRF policy does not accept the initiating source, even if the request carries a session cookie. This must be enforced **on the server side**, not merely by relying on the browser to block reading the response.

### `401`/`403` must be understood independently of CORS

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Authentication required","status":401}
```

This response shows that **CORS can allow the script to read status `401`** while authentication still failed. Conversely, an HTTP `403` lacking ACAO can manifest in the browser as a CORS/network error, hiding useful diagnostic information from the frontend.

**Do not try to "fix `401`" by changing ACAO**, or "fix CORS" by opening resource permissions.

## 18. `Origin` and CSRF defense: usable as a signal, not a replacement for all layers

**CSRF (Cross-Site Request Forgery)** is the risk that the browser automatically attaches ambient credentials like cookies while an unwanted website triggers a side-effecting request.

SOP/CORS can restrict the initiating page from **reading the response**, yet certain cross-origin requests like HTML form POSTs **can still be sent** under permitted web conditions.

### Example form that does not need to read the response

```html
<form action="https://account.example.test/settings" method="post">
  <input name="setting" value="changed">
  <button type="submit">Submit</button>
</form>
```

The server should not process a sensitive mutation **merely because the browser sent a valid session cookie** without appropriate CSRF defenses.

### The server can verify `Origin` under a CSRF defense policy

For side-effecting HTTP methods (`POST`/`PUT`/`PATCH`/`DELETE`), an application can:

1. Check authentication and authorization.
2. Require a CSRF token or appropriate equivalent measure.
3. Where appropriate, check `Origin`/`Referer` against **trusted origins** and handle missing/null headers explicitly.
4. Use `SameSite` cookies and Fetch Metadata (`Sec-Fetch-Site`) as **defense-in-depth layers**.
5. Enforce idempotency/outcome checks on operations prone to duplication during timeouts or CORS errors.

**Do not rely solely on `SameSite=Strict` to stop every request from sibling subdomains.** Two subdomains can be **same-site yet cross-origin**, and a compromised subdomain can still initiate same-site requests.

### Difference between a CORS Origin allowlist and CSRF validation

| Decision | Goal | Does it guarantee the user has business authorization? |
|---|---|---|
| CORS allowlist based on `Origin` | Allow the browser **to read the HTTP response** | **No** |
| Checking `Origin` in CSRF policy | Reject certain side-effecting requests from unwanted sources | **No**, auth/authorization still required |
| CSRF token | Bind the request to a valid session/flow per policy | **No**, resource permissions must still be checked |
| Authentication + authorization | Verify caller identity and resource access rights | **Direct role**, alongside other controls |

Using `Origin` in **CSRF** is sound when properly designed, but does not mean treating the header as a credential.

## 19. CORS across multiple layers: gateway, security filter, and controller

An HTTP request can travel along:

```text
Browser
   |
   v
CDN / WAF
   |
   v
Reverse Proxy / API Gateway
   |
   v
Authentication / CSRF filter
   |
   v
Java Controller
   |
   v
Database / Upstream services
```

If the gateway **generates a `502` or `504` response**, the Java controller never gets a chance to add ACAO. If an authentication filter returns `401` before the controller, controller CORS annotations may also fail to apply as intended.

### Cross-layer configuration contract

| Layer | Risk | What to check |
|---|---|---|
| CDN/cache | Reuses ACAO of another origin | `Vary: Origin` or equivalent cache policy |
| API gateway | Emits `502`/`503`/`504` without CORS | Error handling and CORS policy at the gateway |
| Security filter | Blocks `OPTIONS` preflight as an unauthenticated request | Ordering of CORS and authentication handling |
| Controller | Declares CORS on one route, omits another | Configured API/path/method scope |
| Origin server | Reflects every `Origin` with credentials | Exact allowlist, CSRF, auth |

**Do not emit conflicting ACAO headers from both the gateway and backend.** If two layers add different `Access-Control-Allow-Origin` values, the browser may reject the response. Designate the layer **responsible for CORS** per endpoint and ensure error paths are consistent too.

### What does CORS on error responses mean?

If the frontend needs to read `401`/`422`/`429`/`500` errors, the layer emitting the response must advertise appropriate CORS for allowed origins. **Allowing error information to be read** does not mean relaxing permissions; error bodies must still avoid leaking stack traces, tokens, or sensitive data.

## 20. Java Spring MVC: deciding origins, methods, and headers

Suppose the Java API is at `https://api.example.test` and the frontend is at `https://app.example.test`. In a project using **Spring Web MVC**, CORS can be configured centrally:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class WebCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins("https://app.example.test",
                            "https://admin.example.test")
            .allowedMethods("GET", "POST", "PUT", "DELETE", "OPTIONS")
            .allowedHeaders("Content-Type", "Authorization", "If-Match")
            .exposedHeaders("ETag", "Retry-After", "X-Request-ID")
            .allowCredentials(true)
            .maxAge(600);
    }
}
```

This example applies when the framework/dependencies and routing match. Settings in the example:

- Allows only **two exact HTTPS origins**.
- Specifies methods and request headers the browser may use via CORS.
- Allows JavaScript to additionally read `ETag`, `Retry-After`, and `X-Request-ID` when CORS is granted.
- Enables credentialed CORS via `allowCredentials(true)` **without using wildcard ACAO**.
- Provides a preflight cache duration within browser limits.

**CORS configuration does not implement authentication, authorization, or CSRF protection.** If endpoints use bearer tokens, tokens must still be verified. If using session cookies for mutations, evaluate CSRF thoroughly.

### With Spring Security

Spring Security can process requests **before the controller runs**. Integrate CORS into the security filter chain according to your framework version so preflight is handled properly and not blocked by authentication middleware at the wrong layer.

Example with Spring Security 6 / Spring Boot 3 using a clear CORS configuration source:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.cors.CorsConfigurationSource;

@Configuration
public class ApiCorsPolicy {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(List.of(
            "https://app.example.test",
            "https://admin.example.test"
        ));
        policy.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "DELETE", "OPTIONS"
        ));
        policy.setAllowedHeaders(List.of(
            "Content-Type", "Authorization", "If-Match"
        ));
        policy.setExposedHeaders(List.of(
            "ETag", "Retry-After", "X-Request-ID"
        ));
        policy.setAllowCredentials(true);
        policy.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", policy);
        return source;
    }
}
```

The security filter chain should **enable proper CORS integration**, e.g. in project configuration:

```java
// Illustrative snippet inside SecurityFilterChain:
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Never disable CSRF or open all routes just to "stop CORS errors".
// Configure authentication, authorization, and CSRF per the API model.
```

The two examples are **two configuration approaches for different contexts**, not an instruction to copy both into one project and create duplicate policies. Choose one configuration consistent with how Spring Security/MVC is wired in the app, check any upstream gateway, and test real responses.

## 21. JavaScript Fetch: reading responses when permitted by CORS

### Public API using tokens? Not always needing cookies

Example reading a public endpoint without sending credentials:

```js
async function fetchCatalog() {
  let response;
  try {
    response = await fetch('https://api.example.test/v1/products', {
      method: 'GET',
      credentials: 'omit',
      headers: { Accept: 'application/json' }
    });
  } catch (error) {
    // Could be CORS, DNS/TLS, CSP, mixed content, abort...
    // No readable HTTP Response for JS to infer a status.
    return { kind: 'no_readable_response', detail: String(error) };
  }

  if (!response.ok) {
    return { kind: 'http_error', status: response.status };
  }

  const type = response.headers.get('Content-Type') || '';
  if (!type.includes('application/json')) {
    return { kind: 'unexpected_content_type', type };
  }

  return { kind: 'success', data: await response.json() };
}
```

Fetch **does not automatically reject the Promise merely because HTTP status is `401`, `403`, `500`, or `503`**; when the browser lets JS read the response, code uses `response.ok`/`response.status` to classify it. When the CORS check fails, the application may **have no `Response` to read a status**.

### API using cookie/session

```js
async function fetchAccount() {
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
  return { kind: 'success', account: await response.json() };
}
```

This snippet assumes the endpoint returns JSON on success and the browser allows reading the response under CORS and cookie policies. Callers need `try/catch` to handle CORS/network errors since `fetch` can reject before `response.status` exists.

### Do not use `mode: 'no-cors'` to read JSON

```js
const response = await fetch('https://api.example.test/private', {
  mode: 'no-cors'
});

console.log(response.type);   // Usually 'opaque'
console.log(response.status); // 0 for an opaque response
```

**`status === 0` on an opaque filtered response is not an HTTP 0 status from the server.** JavaScript cannot read the body, status, or headers as with an allowed CORS response. `no-cors` is not a switch to bypass SOP.

## 22. Exposing response headers: the server decides what JavaScript can read

Even when CORS lets the browser read the response body, scripts **do not automatically see every response header**.

Common CORS-safelisted response headers include `Cache-Control`, `Content-Language`, `Content-Length`, `Content-Type`, `Expires`, `Last-Modified`, and `Pragma`.

To read additional headers such as `ETag`, `Retry-After`, or request IDs, the server can return:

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
console.log(response.headers.get('ETag'));        // Readable if exposed
console.log(response.headers.get('X-Request-ID')); // Readable if exposed
```

When the API returns `429` or `503`:

```http
HTTP/1.1 503 Service Unavailable
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Retry-After
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Service temporarily unavailable","status":503}
```

`Retry-After: 30` means **30 seconds**, not 30 ms. Exposing the header does not mean the client may retry indiscriminately regardless of method, idempotency, or server load.

### `Set-Cookie` is a special case

In browser Fetch, `Set-Cookie` is a **forbidden response-header name** and **cannot be read by JS** merely by adding `Access-Control-Expose-Headers: Set-Cookie`. Whether the browser accepts the cookie depends on credentials mode, cookie policy, and related conditions; **it is not permission to read the `Set-Cookie` value from `response.headers`**.

## 23. Caching: `Vary: Origin` is not an authorization mechanism

Suppose a server inspects `Origin` and emits different ACAO values for two frontends:

```text
Origin: https://app.example.test
  -> Access-Control-Allow-Origin: https://app.example.test

Origin: https://admin.example.test
  -> Access-Control-Allow-Origin: https://admin.example.test
```

If a response is stored by an HTTP cache and **reused without checking `Origin`**, a client of one frontend could receive a variant with the wrong ACAO of the other frontend.

The server should consider:

```http
Vary: Origin
```

If a preflight response also varies by requested method/headers, consider:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

`Vary` helps caches know which request headers affect response selection. However:

- **`Vary: Origin` does not replace authentication/authorization**.
- An API with personal data still must protect shared caches, e.g. `Cache-Control: private` or `no-store` depending on context.
- `Access-Control-Max-Age` for preflight caching **differs** from HTTP representation freshness.
- A wildcard ACAO `*` response identical for every `Origin` may not need `Vary: Origin` if neither the representation nor policy changes with Origin.

### CORS does not stop the server from returning the wrong data

If the backend has an authorization bug, browser CORS is only a read-restriction layer between web origins; **it does not fix business logic flaws**. Non-browser clients, scripts running on a trusted origin via XSS, or unauthorized users can still pose risks. Never use `Vary`, ACAO, or `Sec-Fetch-Site` in place of resource permission checks.

## 24. Redirects, request bodies, and retries

Suppose `POST /api/orders` from `https://app.example.test` hits a gateway and receives a redirect:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-v2.example.test/api/orders
Content-Length: 0

```

`307` requires preserving the method when a client follows the redirect automatically; this can lead to **re-sending `POST` and its body** to another origin. The browser will enforce redirect/CORS rules, and policies for sending credentials/authorization must also be evaluated.

**Do not redirect requests carrying credentials or sensitive bodies to arbitrary hosts** without validating the destination. In browser Fetch, `redirect: 'error'` can be used when the app wants to reject redirects upfront instead of checking `response.redirected` after the fact.

### Timeout/CORS errors do not confirm the operation did not run

```text
Browser POST /orders --> Gateway --> Order Service
                                      |
                                      +--> Order saved successfully
Gateway returns response lacking ACAO or times out
Browser cannot read response or sees 504
```

The client **cannot be sure** of the order state from a CORS error or `504 Gateway Timeout` alone. Retrying a `POST` can create duplicate orders. The API contract should provide an idempotency key or outcome-lookup endpoint where appropriate.

## 25. Testing with `curl`: inspecting HTTP headers without fully simulating a browser

The `example.test` addresses below are illustrative, not live endpoints. Substitute only addresses in authorized test environments.

### Case where origin is in the allowlist

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json' \
  https://api.example.test/v1/products
```

Illustrative response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

{"items":[]}
```

### Origin not in the allowlist

```bash
curl -i \
  -H 'Origin: https://untrusted.example.org' \
  https://api.example.test/v1/products
```

The server may return HTTP data **without granting ACAO** to this origin, or actively reject it per policy. **Curl can still display the body even when browser Fetch is not allowed to read it.**

### Simulating preflight

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

Expected fields per example:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**Do not treat curl as testing the entire CORS policy:** curl does not apply browser SOP/CORS preflight caching, credentials restrictions, or JavaScript response filtering. Always verify with DevTools.

## 26. Java `HttpClient`: reading a response does not prove browser CORS is right

Java 11+ example:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class OriginDiagnosticClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products"))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status = " + response.statusCode());
        System.out.println("Body = " + response.body());
    }
}
```

`java.net.http.HttpClient` does not enforce browser SOP/CORS to block Java code from reading responses the way `fetch()` does. However, it is still subject to DNS/TCP/TLS, HTTP semantics, and API authentication/authorization.

**The server must not grant data access solely because a request has an allowlisted `Origin`**, because Java/curl clients can set the header manually and read responses even without ACAO.

## 27. DevTools: step-by-step diagnosis of `Origin` and CORS decisions

When the browser reports *blocked by CORS policy*, open **Network** and **Console**, then check:

| What to inspect | Question |
|---|---|
| **Initiating page** | What is `window.location.origin`? Is there an iframe/sandbox/opaque origin? |
| **Request URL** | After resolution/redirects, what are the target scheme, host, and port? |
| **Request `Origin`** | Did the browser send `https://app...`, `null`, or omit it? |
| **`Host` / `:authority`** | Which gateway/backend is the actual target of the request? |
| **Preflight `OPTIONS`** | Are `Access-Control-Request-Method`/`Headers` present? |
| **Preflight response** | 2xx status? Are ACAO/ACAM/ACAH/ACAC accurate? |
| **Actual response** | Real status/body? Is ACAO valid for the initiating origin? |
| **Credentials** | `credentials`, cookie Domain/Path/SameSite/Secure, ACAO/ACAC? |
| **Exposed headers** | Are `ETag`/`Retry-After`/`X-Request-ID` exposed? |
| **Cache** | Are `Vary: Origin` and `Cache-Control` sensible? |
| **Redirect chain** | Did it change origin/HTTP scheme or resend a body? |
| **Other errors** | CSP `connect-src`, mixed content, TLS, DNS, abort, timeout? |

### Case A — HTTP `200` but missing ACAO

The server returned a successful response, and the browser **prevents the script from reading** under CORS. Fix CORS configuration for allowed origins; **do not change `200` to `403` just to fix a browser error**.

### Case B — Preflight blocked by auth middleware

Network shows `OPTIONS` returning `401`/`403` without CORS permission; the main `PUT` request **was not sent** under the failed-preflight flow. Inspect gateway/security/CORS ordering and preflight policy.

### Case C — `401` with valid ACAO

JavaScript sees `response.status === 401`; this is an **authentication failure**, not a CORS failure. Handle `WWW-Authenticate`/login flow per the contract.

### Case D — HTTP `500` without ACAO

An error handler or gateway layer may return `500` while the frontend sees only a Fetch/CORS error. You need to **investigate the server error** and, if the frontend needs to read status/body, configure appropriate ACAO **on error paths as well**.

### Case E — Fetch rejects with no HTTP response

`TypeError: Failed to fetch` can also result from TLS/DNS, CSP, mixed content, request abort, or network failure. **Do not infer status `500`, `502`, or `504` from the exception alone.** Combine Network timing, gateway logs, and trace IDs.

## 28. Common misconceptions

| Incorrect claim | Accurate understanding |
|---|---|
| "`Origin` is the target API URL." | `Origin` describes the initiating source; `Host`/`:authority` describes the target. |
| "`Origin` contains the page path." | A serialized HTTP(S) origin consists of scheme, host, port; no path/query. |
| "`Origin` proves the user is logged in." | No; separate authentication and authorization are required. |
| "A request without `Origin` is definitely same-origin." | A missing header does not allow that conclusion. |
| "`Origin: null` means trusted localhost." | It can be an opaque origin; do not allow by default. |
| "Browser JavaScript can set any `Origin`." | `Origin` is a forbidden request-header name for browser Fetch. |
| "`Origin` cannot be spoofed." | Non-browser clients can emit this header arbitrarily. |
| "The server must return `403` when CORS denies access." | The browser enforces the CORS check; the server may omit ACAO or reject per its own policy. |
| "Missing ACAO means the server never processed the request." | Some requests are sent and processed before the browser blocks reading. |
| "ACAO can be a comma-separated list of origins." | ACAO uses one matching origin or wildcard per specification rules. |
| "CORS allowlist only needs to compare hostname." | Must evaluate **scheme, host, port** of the origin. |
| "Two same-site subdomains pass CORS automatically." | CORS relies on origin, not whether they share a site. |
| "Preflight `OPTIONS` must carry cookies to be permitted." | Standard preflight carries no credentials; main request auth remains separate. |
| "Preflight `204` means `PUT` will succeed." | Only indicates preflight CORS conditions match. |
| "`Access-Control-Allow-Methods` grants permission to modify resources." | No; the backend must still enforce authorization. |
| "`Authorization` with a token avoids preflight." | `Authorization` usually triggers preflight, and tokens must be verified by the server. |
| "`GET` never preflights." | A `GET` with non-safelisted headers can preflight. |
| "Every `POST` preflights." | A `POST` with safelisted headers/content type can be sent directly. |
| "`Access-Control-Allow-Origin: *` allows Fetch `credentials: include`." | Browsers do not accept wildcard ACAO for credentialed CORS responses. |
| "`credentials: include` guarantees cookies reach the API." | Cookie policies/partitioning/third-party restrictions still apply. |
| "`Vary: Origin` replaces authorization." | `Vary` serves caching, not auth. |
| "`Access-Control-Expose-Headers` reads `Set-Cookie`." | `Set-Cookie` is a forbidden response-header name. |
| "CORS blocks all CSRF." | Some requests still get sent and can cause side effects; CSRF controls are required. |
| "CORS exists in HTTP/1.1 but not HTTP/2." | CORS semantics do not change across HTTP versions. |
| "`no-cors` lets you read JSON." | Usually yields an opaque response whose real body/status cannot be read. |
| "Curl reading the body proves browser CORS works." | Curl does not enforce SOP/CORS like a browser. |
| "Configuring the controller alone covers every response." | Gateways, security filters, and error handlers can also emit responses. |

## 29. Practice scenarios and answers

**Scenario 1 — Identifying headers.** A browser at `https://app.example.test` calls `https://api.example.test/v1`. What are `Host` and `Origin` in a typical HTTP/1.1 request?

**Answer:** `Host: api.example.test` is the target; `Origin: https://app.example.test` is the initiating source.

**Scenario 2 — Missing `Origin`.** The server receives a `GET` with no `Origin`. Can it conclude the browser made a same-origin call?

**Answer:** **No.** It could be a non-browser client or a request type that does not emit `Origin`.

**Scenario 3 — Different port.** `http://localhost:5173` calls API `http://localhost:8080`. Are the origins identical?

**Answer:** **No**, different ports even on the same host/machine.

**Scenario 4 — ACAO value.** The browser sends `Origin: https://app.example.test`; the API returns `Access-Control-Allow-Origin: https://example.test`. Accepted?

**Answer:** **No**, not merely for sharing a parent domain; ACAO must match the actual origin.

**Scenario 5 — ACAO list.** The server returns `Access-Control-Allow-Origin: https://a.example.test, https://b.example.test`. Is that valid for permitting two origins?

**Answer:** **No.** Check an allowlist and return **one** matching serialized origin.

**Scenario 6 — Public GET blocked by CORS.** The server returns `200` JSON to a disallowed origin without ACAO. Did the request reach the server?

**Answer:** **It may have reached and been processed**; the browser prevents JavaScript from reading the response.

**Scenario 7 — No preflight.** Can a safelisted form `POST` be sent cross-origin before the browser checks CORS?

**Answer:** **Yes, potentially**, if the request meets safelist conditions; hence CSRF protection is required for write operations.

**Scenario 8 — PUT JSON.** The browser sends `PUT` with `Content-Type: application/json` and `Authorization`. Why is there an `OPTIONS` request?

**Answer:** The browser is performing a **CORS preflight** to check origin, method, and request headers.

**Scenario 9 — Preflight `204`.** The server accepts preflight and then the `PUT` request receives `403`. Is there a contradiction?

**Answer:** **No.** CORS allows the browser to send the request/headers, while the backend rejects it per authorization policy.

**Scenario 10 — Middleware blocking OPTIONS.** `OPTIONS` returns `401` due to missing cookie. Why is this a problem?

**Answer:** Standard preflight does not carry credentials; the browser may not send the main request if preflight fails.

**Scenario 11 — Bearer token.** Does `Authorization` in a request prove the client is permitted to execute `PUT`?

**Answer:** **No.** The server must verify the token, scopes, and resource permissions; CORS does not replace that.

**Scenario 12 — Credentialed CORS.** Can `credentials: 'include'` with ACAO `*` and ACAC `true` read the body?

**Answer:** **No.** Wildcard ACAO is invalid for credentialed Fetch.

**Scenario 13 — Cookie not arriving.** The API has valid ACAO/ACAC, yet no cookie appears. Next step?

**Answer:** Check `credentials`, Domain/Path, Secure, SameSite, expiry, and browser privacy/partitioning policies.

**Scenario 14 — `Origin: null`.** Two distinct sandboxed iframes both send `Origin: null`. Does that prove they share an origin?

**Answer:** **No.** Distinct opaque origins can both serialize identically to `null`.

**Scenario 15 — Java client.** A `curl` call sends `Origin: https://app.example.test` and reads the response. Does that header prove the request came from the app's browser?

**Answer:** **No.** Non-browser clients can attach `Origin` manually; the server must still authenticate and authorize.

**Scenario 16 — CSRF from subdomain.** `https://promo.example.test` and `https://account.example.test` can be same-site. Should CSRF checks be skipped because `Sec-Fetch-Site: same-site`?

**Answer:** **No.** Same-site does not mean trusted; a compromised subdomain can initiate dangerous requests.

**Scenario 17 — CORS on error responses.** A Java controller returns `422` with validation details, yet the gateway emits no ACAO. Can the frontend read the error body?

**Answer:** **Not guaranteed.** The browser may block the response due to CORS; inspect the error-emitting layer and header policy.

**Scenario 18 — `Retry-After`.** The API returns `429` with valid ACAO and `Retry-After`, yet JavaScript reads the header as `null`. Why?

**Answer:** `Access-Control-Expose-Headers: Retry-After` may be missing; that header is not among CORS-safelisted response headers.

**Scenario 19 — `Set-Cookie`.** Does adding `Access-Control-Expose-Headers: Set-Cookie` let browser JS read cookies from response headers?

**Answer:** **No.** `Set-Cookie` is a forbidden response-header name in Fetch.

**Scenario 20 — Caching.** Two allowlisted origins receive different ACAOs, while the CDN caches solely by URL. Risk and fix?

**Answer:** It can reuse the wrong ACAO variant; configure `Vary: Origin`/proper cache policy, and protect private data separately.

**Scenario 21 — Gateway response.** A gateway returns `504` without ACAO, and the frontend sees only a Fetch/CORS error. Is it certain the backend never ran `POST`?

**Answer:** **No.** The upstream may have executed the operation. Inspect logs, idempotency, and outcome.

**Scenario 22 — `no-cors`.** A script uses `mode: 'no-cors'` and observes `response.status === 0`. Did the server return HTTP status 0?

**Answer:** **No.** This can be an opaque filtered response, which does not expose the real HTTP status to JS.

**Scenario 23 — Same-origin request.** Page and API share `https://app.example.test:443` after normalization. Must the server return ACAO for the browser to read `fetch('/api')`?

**Answer:** **No**, a standard same-origin Fetch does not need CORS permission to read the response.

**Scenario 24 — CORS policy vs. auth policy.** The server grants ACAO to `https://app.example.test`, and the user lacks permission to delete data. What is the right response?

**Answer:** The server still returns an appropriate error such as `403 Forbidden`; CORS only helps the frontend read the error, not elevate user privileges.

## 30. Checklist for API implementers and operators

1. **Identify the origins of the page and target URL.** Compare normalized scheme, host, port; different port/subdomain is cross-origin.
2. **Understand that `Origin` describes the request initiator**, not the target host; do not confuse it with `Host` or `Referer`.
3. **Never use the presence or absence of `Origin` as authentication.** Non-browser clients can spoof or omit it.
4. **Allow only trusted exact origins**, unless a strict subdomain/tenant authorization model is in place.
5. **Do not blindly reflect arbitrary `Origin` values**, especially when credentials are enabled.
6. **Return exactly one serialized origin or a valid wildcard in ACAO**, never a comma-separated list of origins.
7. **Never issue wildcard ACAO for credentialed Fetch.** When cookies/sessions are needed, use a specific origin and ACAC `true` in the right policy.
8. **For preflight**, validate `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`.
9. **Do not require session cookies on standard preflight.** Wire CORS before the appropriate auth layer, while keeping auth/CSRF on the main request.
10. **Never treat preflight success as business authorization for the operation.**
11. **Verify CORS on actual responses**, including error responses emitted by gateways/security filters.
12. **Expose necessary response headers** such as `ETag`/`Retry-After`/request ID; never try to expose `Set-Cookie`.
13. **Configure `Vary: Origin` and proper caching** when ACAO is dynamic; prevent private data from entering shared caches.
14. **Do not treat CORS as CSRF protection.** Requests can cause side effects before the browser checks read permission.
15. **Use `SameSite`, CSRF tokens, `Origin`/`Referer`, and Fetch Metadata** as coordinated risk-based controls.
16. **Do not trust `Origin: null` by default.** Handle opaque origins and missing `Origin` explicitly.
17. **Distinguish HTTP status, CORS failure, and network/TLS/CSP timeouts.** A rejected Fetch provides no specific HTTP status.
18. **Check the redirect chain and potential body retransmission**, especially for sensitive `POST`/`PUT` calls.
19. **When using Java Spring**, establish a single unified CORS policy across Spring Security and any gateway.
20. **Use curl/Java to inspect HTTP, then verify in the browser** with Network/Console and request-ID logs.

**Conclusion:** `Origin` helps the server identify the **request-initiating source under the web protocol** and choose an **appropriate CORS policy**. The server can let the browser read responses via **`Access-Control-Allow-Origin`**, govern preflight methods/headers, and support credentials when configured correctly. However, **CORS only controls browser response-read permission**; the server must still independently decide **whether to process a request and grant data/business access** via authentication, authorization, CSRF protection, validation, and independent policies. Understanding each step clearly prevents overly broad permissions, yields accurate troubleshooting, and builds secure HTTP client–server systems.

### References

- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): `Origin`, CORS preflight, credentials, header checks, and response filtering.
- [WHATWG Fetch Standard — Forbidden request-header name](https://fetch.spec.whatwg.org/#forbidden-header-name): browser JavaScript restrictions on `Origin` and certain headers.
- [RFC 6454 — The Web Origin Concept](https://www.rfc-editor.org/rfc/rfc6454.html): origin definition and `Origin` request header.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): URL origin serialization/canonicalization.
- [WHATWG HTML Standard — Origin](https://html.spec.whatwg.org/multipage/browsers.html#origin): tuple/opaque origins and document contexts.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, request headers, status codes, and response semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Vary`, freshness, private caches, and response reuse.
- [MDN — Origin header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Origin): meaning and scenarios where browsers send `Origin`.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): ACAO, credentials, preflight, and debugging.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): distinguishing cross-origin reads, writes, and embeds.
- [Spring Security — CORS Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): coordinating CORS with the security filter chain in Java applications.
