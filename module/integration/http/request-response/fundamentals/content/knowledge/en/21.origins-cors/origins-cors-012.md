# Access-Control-Max-Age, Vary: Origin, and Caching Effects

A frontend running at `https://app.example.test` calls the API `https://api.example.test` using `PUT` with `Authorization`. The first time, the Network tab displays two requests:

```text
OPTIONS /v1/products/42   → 204 No Content
PUT     /v1/products/42   → 200 OK
```

The next time, the same operation may only show:

```text
PUT     /v1/products/42   → 200 OK
```

Developers guess: "The browser skipped CORS", "`PUT` no longer needs a preflight", or "`Cache-Control` cached OPTIONS". All three conclusions can be wrong. Browsers have **a dedicated CORS preflight result cache**; the server can allow reusing that result via:

```http
Access-Control-Max-Age: 600
```

In another bug, two frontends `https://app.example.test` and `https://admin.example.test` both call a public API. The backend chooses `Access-Control-Allow-Origin` based on the request `Origin`, yet the CDN returns to admin a response containing app's ACAO. The browser reports a CORS error even though calling the API directly works fine. When a response varies by `Origin`, HTTP caches need to know that, typically via:

```http
Vary: Origin
```

**These are two different caching problems.** `Access-Control-Max-Age` relates to **the browser's CORS preflight check result**; `Vary: Origin` relates to **how HTTP caches distinguish response variants**. Neither replaces authentication, authorization, cookie policy, or personal data protection.

This lesson is part of the **Origins and CORS** chapter in the **HTTP request–response fundamentals** module. We will follow the full journey **URL → Origin/method/headers → OPTIONS preflight → actual request → status/response headers/body → preflight cache, HTTP cache, CDN, ETag/304, redirects, and connection failures**, then practice with JavaScript, Java Spring, `curl`, and DevTools.

> **Key takeaway:** `Access-Control-Max-Age` is **not** `Cache-Control: max-age`. `Vary: Origin` is **not** a list of CORS-allowed origins. **The preflight cache does not store API data; the HTTP cache does not grant CORS permission on its own.**

## 1. Three mechanisms that must be placed in their proper roles

In a browser–API application, there are at least three mechanisms that easily get lumped together as "CORS cache":

| Mechanism | What can be stored | Key signal | Purpose |
|---|---|---|---|
| **CORS-preflight cache** | Permission result for method/header names before the actual request | `Access-Control-Max-Age` | Avoid sending repeated OPTIONS while policy remains valid |
| **HTTP cache** in browser/proxy/CDN | Representation, response headers, and cache metadata per HTTP semantics | `Cache-Control`, `Expires`, `ETag`, `Last-Modified`, `Vary` | Reuse or revalidate a resource response |
| **Application cache** | Data objects, state, HTTP client responses managed by the app | Custom rules in code | Speed up rendering/business logic; **not CORS permission** |

For a public `GET` request, the browser may serve a response from the HTTP cache without hitting the network. For a cross-origin `PUT`, the browser may **skip OPTIONS thanks to the preflight cache while still sending PUT**. An application may also store JSON in memory without using the HTTP cache.

**Do not equate the number of appearances in the Network tab with how many requests the backend actually receives**, because browser caches, service workers, CDNs, and proxies can affect what is observed.

### Journey diagram

```mermaid
flowchart TD
    J["JavaScript cross-origin fetch"] --> B{"Does the request need preflight?"}
    B -->|"No"| A["Actual request"]
    B -->|"Yes"| P{"Matching entry in preflight cache?"}
    P -->|"Yes"| A
    P -->|"No"| O["OPTIONS + Origin + ACRM/ACRH"]
    O --> R{"Does preflight response pass CORS checks?"}
    R -->|"No"| X["Browser rejects, does not send actual request"]
    R -->|"Yes"| C["May store CORS preflight entry per Max-Age"]
    C --> A
    A --> H{"HTTP cache/revalidation/Service Worker?"}
    H -->|"Reusable"| F["Matching representation from cache"]
    H -->|"Needs network"| S["Gateway/Server returns actual response"]
    S --> V["HTTP cache processes Cache-Control/Vary/validators"]
    V --> K["Browser CORS-checks actual response"]
    F --> K
    K --> E{"Valid CORS access?"}
    E -->|"Yes"| Y["JS reads Response"]
    E -->|"No"| Z["No readable response for JS"]
```

The diagram illustrates **the concept**; Fetch, HTTP caches, and service workers have their own detailed algorithms. The transport flow also depends on redirects, CSP, network state, and browser implementations.

## 2. Identify the origin before analyzing caching

For typical HTTP(S) URLs, an **origin** consists of **scheme, hostname, effective port**.

| Source | Target | Cross-origin? | Consequence |
|---|---|---|---|
| `https://app.example.test/a` | `https://app.example.test/b` | No | Different path does not create a new origin |
| `https://app.example.test` | `https://app.example.test:443` | No | 443 is the default port for HTTPS |
| `https://app.example.test` | `https://api.example.test` | **Yes** | Different hostname |
| `https://app.example.test` | `http://app.example.test` | **Yes** | Different scheme |
| `https://app.example.test` | `https://app.example.test:8443` | **Yes** | Different port |
| `http://localhost:5173` | `http://localhost:8080` | **Yes** | Frontend/backend dev on different ports |
| `https://app.example.test/a?x=1` | `https://app.example.test/b?x=2` | No | Path/query are not part of origin |

**Same-site does not mean same-origin.** `https://app.example.test` and `https://api.example.test` may share a schemeful site, yet still be cross-origin. SameSite cookie policy uses a different boundary than SOP/CORS.

```js
const frontend = new URL('https://app.example.test/dashboard');
const backend = new URL('https://api.example.test/v1/products');
console.log(frontend.origin); // https://app.example.test
console.log(backend.origin);  // https://api.example.test
console.log(frontend.origin === backend.origin); // false
```

### Important detail when looking at `Vary`

`Origin` in a CORS request indicates the **source origin** from the browser context; `Host` or HTTP/2 `:authority` describes the **target**. When a CDN selects a variant using `Vary: Origin`, it inspects the `Origin` request header, **not changing how the target URL is identified**.

## 3. Preflight `OPTIONS`: what result gets cached?

The browser wants to send:

```js
await fetch('https://api.example.test/v1/products/42', {
  method: 'PUT',
  headers: {
    Authorization: 'Bearer <access-token>',
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({ name: 'Blue fountain pen' })
});
```

`PUT` is not a CORS-safelisted method; `Authorization` and `Content-Type: application/json` are also not in the corresponding safelisted sets. The browser may ask beforehand:

```http
OPTIONS /v1/products/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

The server allows it:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

**The preflight cache stores permission information corresponding to the origin, URL, method, request header names, and Fetch credentials/network partition conditions.** It **does not store the bearer token value**, JSON body, `PUT` result, or product state.

### The current preflight is `OPTIONS`, the intended request is `PUT`

| Header/element | Example | Meaning |
|---|---|---|
| Current request method | `OPTIONS` | Browser asks CORS policy |
| `Origin` | `https://app.example.test` | Source origin |
| `Access-Control-Request-Method` | `PUT` | HTTP method to be used in the actual request |
| `Access-Control-Request-Headers` | `authorization, content-type` | **Names** of intended unsafelisted headers |
| `Access-Control-Allow-Methods` | `GET, PUT` | Methods permitted by CORS policy |
| `Access-Control-Allow-Headers` | `Authorization, Content-Type` | Permitted request header names |
| `Access-Control-Max-Age` | `600` | Suggested duration to reuse permission in preflight cache |

Preflight **normally does not carry cookies/session or bearer token values**. The actual request carries the required values; authentication and authorization are checked on the actual request.

## 4. What is the syntax of `Access-Control-Max-Age`?

Response header:

```http
Access-Control-Max-Age: 600
```

plain-language meaning: The browser can reuse the CORS preflight result for about **600 seconds** (10 minutes), subject to **the browser's own limits** and preflight cache matching conditions.

| Value | Practical meaning |
|---|---|
| `Access-Control-Max-Age: 0` | Do not retain the result for subsequent requests based on a useful TTL |
| `Access-Control-Max-Age: 5` | May retain the preflight entry for about 5 seconds |
| `Access-Control-Max-Age: 60` | May retain for about 1 minute |
| `Access-Control-Max-Age: 600` | May retain for about 10 minutes |
| `Access-Control-Max-Age: 3600` | Requests caching up to 1 hour, though browsers may cap it lower |
| `Access-Control-Max-Age: 86400` | Does not guarantee browsers will honor the full 24 hours |

**The unit is seconds**, not milliseconds. This header does not share `Cache-Control` syntax; use a valid numeric value rather than writing `max-age=600`.

### Invalid values

```http
# Wrong syntax style:
Access-Control-Max-Age: max-age=600
```

```http
# Not valid duration syntax:
Access-Control-Max-Age: 10 minutes
```

If the value is missing or unparseable, Fetch has its own default/limit rules; **do not assume the browser caches indefinitely**. Per the Fetch algorithm, a short default value is used when no valid max-age is present; browsers may also enforce stricter limits.

### `Max-Age` has no authority to extend auth

During the window while the browser still holds preflight permission, each actual `PUT` **still requires**:

- A valid session or bearer token.
- User permission on the resource.
- Body validation and an appropriate `Content-Type`.
- HTTP preconditions such as `If-Match` if required by the API.
- CSRF protection in cookie-based models.
- Rate limits, quotas, concurrency rules, and audit logging.

**The preflight cache does not grant user permissions, does not store sessions, and does not bypass backend execution of the actual request.**

## 5. Max-Age does not force browsers to cache for the exact time the server wants

`Access-Control-Max-Age` is a **duration suggestion** in the Fetch mechanism; browsers may:

- Apply **their own ceiling** lower than the server's value.
- Evict entries early due to eviction, memory pressure, or browsing context changes.
- Partition the cache by **network partition key** or other information per Fetch.
- Fail to match an existing entry due to differences in URL/method/header names/credentials mode.
- Send a new OPTIONS when permission has expired or needs revalidation.
- Vary behavior across versions, profiles, private browsing modes, or browser policies.

Do not state in an API contract "the server returns Max-Age 86400 so every browser is guaranteed to preflight only once a day".

### No JavaScript switch to read preflight cache TTL

Fetch provides no standard API for JavaScript to ask "how many seconds remain on the current preflight entry?". Observe in DevTools, logs, and controlled tests; do not infer an exact TTL from seeing or not seeing a single OPTIONS request.

## 6. Preflight cache key: not just a URL

Fetch's CORS-preflight cache uses multiple pieces of information to decide whether permission can be reused; conceptually these include **network partition key, origin, URL, credentials mode, method, and header names**.

| Change between two requests | Can it affect reusability? | Explanation |
|---|---|---|
| Change URL from `/products/42` to `/products/43` | **Yes** | Preflight permission does not automatically cover the entire API domain |
| Change source origin from `app` to `admin` | **Yes** | Preflight policy can differ by Origin |
| Change method `PUT` to `DELETE` | **Yes** | Method needs matching permission |
| Add `X-Request-ID` set by JS | **Yes** | Introduces a new unsafelisted request header name |
| Rename `If-Match` to `X-If-Match` | **Yes** | Different header names |
| Change credentials mode to `include` | **Yes** | Fetch applies corresponding credentials conditions |
| Change JSON body while keeping same method/header names | **Not by itself** | Body is not cached in preflight |
| Change bearer token value while keeping `Authorization` name | **Not by itself** | Preflight asks about the header name, does not inspect token value |
| Reload the page | **Not guaranteed to clear** | Preflight cache has its own lifecycle and partitioning |

**Do not invent a naive `URL + Origin` cache key and treat it as equivalent to the Fetch algorithm.** Permitted methods/header names and how entries match have their own details; `credentials` and network partition are key dimensions.

### Header values are not placed into `Access-Control-Request-Headers`

```http
Access-Control-Request-Headers: authorization, content-type, if-match
```

does not contain `Bearer <token>`, `application/json`, or an ETag value. However, **header values can affect whether a request needs preflight**: for example, `Content-Type: text/plain` versus `Content-Type: application/json`.

## 7. Timeline: one OPTIONS and multiple actual requests

Suppose `Access-Control-Max-Age: 600` is accepted by the browser; source origin, URL, credentials mode, method, and corresponding request headers stay the same:

| Illustrative timestamp | Possible behavior | Explanation |
|---|---|---|
| T = 0 seconds | `OPTIONS` → `204`, then `PUT` → `200` | No permission cache entry yet |
| T = 60 seconds | `PUT` → `200` | Can use preflight cache |
| T = 300 seconds | `PUT` → `200` | Can continue using the entry |
| T = 601 seconds | `OPTIONS` → `204`, then `PUT` | Entry may have expired per TTL |
| Anytime | `OPTIONS` appears earlier | Browser may evict/clamp or cache key may differ |

This is **an illustrative assumption**, not a mandatory schedule for every browser.

### Sequence diagram

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as API Server
    Note over B,S: First time, no preflight permission yet
    B->>S: OPTIONS + Origin + ACRM/ACRH
    S-->>B: 204 + ACAO/ACAM/ACAH + Max-Age:600
    B->>S: PUT + JSON + Authorization
    S-->>B: 200/4xx + ACAO
    Note over B,S: Next time, if cache entry is still valid
    B->>B: Match preflight cache entry
    B->>S: PUT + JSON + Authorization
    S-->>B: 200/4xx + ACAO
    Note over B,S: When entry is no longer valid
    B->>S: OPTIONS + Origin + ACRM/ACRH
    S-->>B: 204 + CORS policy
    B->>S: Actual PUT
    S-->>B: HTTP response
```

**What does not change across calls:** every actual `PUT` still reaches the backend if the browser actually sends the request and no other app/network layer intervenes. Permission caching only avoids some **OPTIONS** requests.

## 8. Safety question: the server changes CORS policy mid-TTL

A design problem: an API previously allowed `PUT` from `https://app.example.test` and returned `Access-Control-Max-Age: 3600`. Five minutes later, the server tightens its policy and wants to stop accepting cross-origin PUTs from this origin.

**You cannot rely on changing preflight config and expecting every browser to immediately ask for a new OPTIONS.** Browsers may still hold the preflight permission in cache until expiration/eviction.

However, the backend has multiple protections **on the actual request**:

1. **Authentication/authorization** must still reject operations that are no longer permitted.
2. **Server-side CSRF validation/Origin checks** can reject requests causing side effects.
3. **Actual response ACAO/ACAC** can be tightened so the browser does not read data, though this **does not prevent all side effects** that already occurred.
4. **Rate limiting** and API route policies remain effective independently of the preflight cache.
5. Choose Max-Age in alignment with **policy change frequency** and revocation requirements.

### Tradeoff between duration and load

| Max-Age | Benefit | Tradeoff |
|---|---|---|
| `0` | No expectation of long permission reuse | More OPTIONS requests |
| `30`–`60` | Reduces some preflight traffic | Short TTL, easier to change policy |
| `300`–`600` | Reduces OPTIONS for repeated requests | Must account for policy changes |
| `3600` or longer | Can reduce preflight frequency | Browser caps differ; revocation has latency |

There is no single optimal number for every system. Balance **latency, mobile networks, request volume, CDN/WAF load, CORS policy change frequency, business risk, and authorization of the actual request**.

## 9. A diagnostic test: `Access-Control-Max-Age: 0`

For diagnosis, a test environment can be configured to return:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, Authorization
Access-Control-Max-Age: 0

```

Then send independent `PUT` requests from the browser. When there is no prior cached permission, the browser normally needs to check preflight again for requests requiring preflight.

### Warnings when testing

- Do not generate multiple side-effecting `PUT`s against production data just to count OPTIONS.
- If the browser already holds a previous entry, changing the server's Max-Age **does not immediately invalidate an active entry**.
- Run in a test environment with resettable/clean browser contexts as appropriate.
- Temporarily changing the test URL can create a different cache key, but do not treat that as a general preflight cache-clearing mechanism.
- Do not confuse `OPTIONS 204` with `Max-Age: 0` with `Cache-Control: no-store` on the actual response.

## 10. `Vary: Origin`: metadata for HTTP caches

Consider a server allowing two exact origins:

```text
https://app.example.test
https://admin.example.test
```

When the browser from the first origin calls the API:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json

```

The server returns:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: public, max-age=120
Content-Type: application/json

{"items":[{"id":42,"name":"Fountain pen"}]}
```

For the second origin:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Origin: https://admin.example.test
Accept: application/json

```

A valid server response may be:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://admin.example.test
Vary: Origin
Cache-Control: public, max-age=120
Content-Type: application/json

{"items":[{"id":42,"name":"Fountain pen"}]}
```

The two responses may contain **the exact same JSON body** yet **different ACAO**. `Vary: Origin` tells HTTP caches **the response was selected based on the `Origin` request header value**.

### Correct interpretation of `Vary`

`Vary: Origin` is **not**:

- A list of origins allowed by server CORS.
- How the browser checks ACAC or preflight.
- A mechanism that automatically adds ACAO to responses.
- A command granting user access.
- A mechanism preventing shared caches from storing personal data.

It is **metadata for selecting response variants when using HTTP caching**.

## 11. CDN bug that fails to distinguish origins

Suppose a CDN cache key is based only on request URL without considering `Origin`, even though responses differ:

```mermaid
sequenceDiagram
    participant A as Frontend app
    participant C as CDN / HTTP cache
    participant S as API origin server
    participant D as Frontend admin
    A->>C: GET /v1/catalog, Origin app
    C->>S: GET /v1/catalog, Origin app
    S-->>C: 200 + ACAO app
    C-->>A: 200 + ACAO app
    D->>C: GET /v1/catalog, Origin admin
    Note over C: Cache key is URL only, wrong variant selected
    C-->>D: 200 + ACAO app
    Note over D: Browser CORS check fails
```

The developer sees `200 OK` and valid JSON in Network, yet script at `admin.example.test` cannot read it because ACAO is `https://app.example.test`.

When the server returns `Vary: Origin` and a cache **respects HTTP semantics**, it must check `Origin` matching when selecting a response variant.

### Do not treat `Vary` as a cure-all for every CDN

A CDN/proxy may have **custom cache keys, edge rules, header rewriting**, or settings that ignore `Vary`. In those cases, testing at the edge—not just the origin server—is required. Sometimes the right choice is **not caching private responses**, rather than trying to make `Vary` cover enough dimensions.

### `Origin` is not identical to user

Two accounts A and B on the same frontend both send:

```http
Origin: https://app.example.test
```

`Vary: Origin` **does not distinguish two accounts**. If a CDN/shared cache stores A's JSON and serves it to B, that is a severe cache/access-control bug even if ACAO matches.

## 12. When is `Vary: Origin` unnecessary?

If the server always emits:

```http
Access-Control-Allow-Origin: *
Cache-Control: public, max-age=300
Content-Type: application/json

{"items":[]}
```

for **all origins** on a public, non-credentialed resource, the response **does not vary by Origin** in terms of ACAO. `Vary: Origin` **is not mandatory solely because CORS is used**. Unconditionally adding `Vary` can increase response variants and reduce cache hit ratios.

| Policy | Is `Vary: Origin` usually needed? |
|---|---|
| ACAO is always `*`, content truly identical for all origins | Not solely for ACAO |
| ACAO reflects an **allowlisted origin** | **Yes**, when response varies by Origin and HTTP caching is possible |
| Backend serves only a single fixed origin, ACAO is always identical | Not necessarily solely for ACAO |
| Response content varies by Accept-Language | Consider `Vary: Accept-Language` |
| Response content varies by Accept | Consider `Vary: Accept` |
| Response content varies by Origin and Accept-Encoding | Merge the corresponding fields in `Vary` |
| Response must not be stored via `Cache-Control: no-store` | `Vary` usually brings no direct caching benefit, though CORS policy must still be correct |

**Do not overwrite `Vary` needed for content negotiation/compression** just to add Origin. Merge it using whatever mechanism your HTTP framework supports.

## 13. `Vary` can list multiple request header names

Suppose an API returns JSON or HTML based on `Accept` and compression based on `Accept-Encoding`, while reflecting ACAO based on `Origin`. A response might use:

```http
Vary: Origin, Accept, Accept-Encoding
```

Corresponding variations:

| Request header that changes | Where the response may change |
|---|---|
| `Origin` | `Access-Control-Allow-Origin`, CORS policy |
| `Accept` | `Content-Type` and JSON/HTML representation |
| `Accept-Encoding` | `Content-Encoding`, compressed/uncompressed payload |
| `Accept-Language` if used by server | `Content-Language`, localized content |

### Do not overwrite existing `Vary`

For example, the response framework already outputs:

```http
Vary: Accept-Encoding
```

After configuring dynamic CORS, the result should preserve both dimensions:

```http
Vary: Accept-Encoding, Origin
```

**Do not turn it into only `Vary: Origin` by replacing the whole field and making caches forget `Accept-Encoding`.** Use an API that appends/merges `Vary` instead of calling an overwriting `setHeader` carelessly.

### Optimize the number of variants

For example, 5 origins, 3 languages, 2 content types, 2 encodings can combinatorially produce many variants. Not every cache stores all of them, but unnecessary `Vary` fields can lower hit rates. Therefore only vary on request headers that **actually affect response selection**.

### `Vary: *` differs from ACAO `*`

```http
Vary: *
```

does not mean "all origins allowed". `Vary: *` is a special signal in HTTP caching preventing a cache from using a stored response to satisfy subsequent requests under normal variant selection. Do not confuse it with:

```http
Access-Control-Allow-Origin: *
```

which is the **CORS wildcard ACAO**, usable only under appropriate conditions.

## 14. `Cache-Control` governs the HTTP representation cache

A response may carry:

```http
Cache-Control: public, max-age=120
```

to instruct HTTP caches to reuse permitted responses per HTTP semantics, or:

```http
Cache-Control: private, no-store
```

for personal data whose storage must be restricted.

| Directive/header | Primary purpose | How it differs from `Access-Control-Max-Age` |
|---|---|---|
| `Cache-Control: max-age=120` | HTTP response freshness for 120 seconds | Does not grant preflight permission |
| `Cache-Control: s-maxage=120` | Freshness for shared caches per HTTP semantics | Does not control preflight cache |
| `Cache-Control: private` | Prevents shared caches from storing private responses per semantics | Does not clear preflight permission |
| `Cache-Control: no-store` | Instructs caches not to store that response | Not syntax for invalidating preflight cache |
| `Cache-Control: no-cache` | May store but must validate before reuse | Does not force browser to send OPTIONS |
| `ETag` | Representation validator | Does not authenticate CORS |
| `Last-Modified` | Time-based validator | Does not set preflight TTL |
| `Vary` | Select response variant by request header names | Does not contain an origin allowlist |

### Public cacheable example

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Cache-Control: public, max-age=300
ETag: "catalog-v17"
Content-Type: application/json

{"items":[{"id":42,"name":"Fountain pen"}]}
```

This non-personalized response can be reused by caches when appropriate. `ETag` is a validator; if a cross-origin frontend wants to **read `ETag` via `Response.headers`**, `Access-Control-Expose-Headers: ETag` is required because ETag is not among CORS-safelisted response headers.

### Private example

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"id":7,"displayName":"User"}
```

`private`/`no-store` here is a cautious choice for sensitive account data, **not a mandatory condition for every credentialed endpoint**. Caching policy must be based on data sensitivity and HTTP standards.

## 15. Cookies, Authorization, and caching personal content

Two requests can carry the same `Origin` yet different credentials:

```http
GET /account/me HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-A>

```

and:

```http
GET /account/me HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Cookie: sid=<session-B>

```

**`Vary: Origin` does not distinguish A and B**, because both requests have `Origin: https://app.example.test`. If the API returns data per session cookie, misconfigured shared caching can cause user B to see user A's data.

### Is `Vary: Cookie` sufficient?

Do not assume adding `Vary: Cookie` solves every risk. It can create huge numbers of cache variants, hurt efficiency, fail to align with shared-cache policies, or fail to guarantee all data-dependent headers/identities are handled safely. For private data, **`private` or `no-store` and controlled cache design** are usually clearer and less risky.

### `Authorization` and HTTP shared caching

HTTP caching imposes specific constraints on requests containing `Authorization`. Do not treat a response to an Authorization request as public-cacheable merely because it has ACAO `*` or `Vary: Origin`; apply the proper standards and directives permitting shared caching only when appropriate.

```http
GET /private/report HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>

```

Example private response:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: private, no-store
Content-Type: application/json

{"report":"sensitive-data"}
```

**CORS decides which origin's browser JavaScript can read a response, not whether the user is authorized to view the report.** Never use ACAO/`Vary` in place of authentication and authorization.

## 16. Credentials mode changes ACAO and preflight

JavaScript at `https://app.example.test`:

```js
await fetch('https://api.example.test/account/me', {
  credentials: 'include'
});
```

Headers needed when the server intentionally supports credentialed CORS:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

**`Access-Control-Allow-Origin: *` is invalid when Fetch credentials mode is `include`**, even if the browser does not actually send cookies because `SameSite` or privacy policies block them.

### Comparing CORS credentials

| Credentials mode | ACAO | ACAC | CORS outcome if other conditions pass |
|---|---|---|---|
| `omit` | `*` | Absent | Can be read |
| `same-origin` with cross-origin request | `*` | Absent | Can be read |
| `include` | `*` | `true` | **Cannot be read** |
| `include` | Exact matching origin | Absent | **Cannot be read** |
| `include` | Exact matching origin | `true` | Can be read |
| `include` | Different origin | `true` | **Cannot be read** |

### Caching does not make wildcard valid

If an HTTP cache or CDN stored a response with ACAO `*`, a browser using `include` mode still runs the CORS check and will reject that response. **A cache hit cannot turn an invalid ACAO config into a valid one.**

Conversely, exact ACAO + ACAC true does not force cookies to be sent or mean the user is authorized; the browser also evaluates cookie policies and the server still validates the session.

## 17. `Vary: Origin` must be right on responses that change by Origin

An allowlist:

```text
https://app.example.test
https://admin.example.test
```

When a server emits different ACAO by Origin—including when **disallowed origins receive a response without ACAO**—caches may need to distinguish these response variants.

Allowed origin example:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: public, max-age=60
Content-Type: application/json

{"status":"public"}
```

A request from a non-allowlisted origin may still be processed per HTTP policy without emitting ACAO:

```http
HTTP/1.1 200 OK
Vary: Origin
Cache-Control: public, max-age=60
Content-Type: application/json

{"status":"public"}
```

**If response selection depends on `Origin`, `Vary: Origin` should be considered even when one variant omits ACAO.** If a cache stores a no-ACAO variant and serves it to an allowed origin, the authorized client may also get blocked by CORS.

### Denying CORS does not require status `403`

No CORS rule forces a server to return `403` to a disallowed origin. The server may process the HTTP request per auth/business policy without issuing CORS permission; the browser refuses to share the response with cross-origin JavaScript.

**For requests with side effects**, merely omitting ACAO does not prevent the server from processing the request. To protect write operations, use authentication, authorization, appropriate CSRF validation/Origin checks, and business rules.

## 18. `304 Not Modified` and Origin-based cache variants

Suppose the frontend at `https://app.example.test` received:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: public, max-age=60
ETag: "catalog-v17"
Content-Type: application/json

{"items":[{"id":42,"name":"Fountain pen"}]}
```

When the response becomes stale and the cache decides to revalidate, a conditional request may be sent:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
If-None-Match: "catalog-v17"

```

If the representation has not changed, the server may return:

```http
HTTP/1.1 304 Not Modified
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
ETag: "catalog-v17"
Cache-Control: public, max-age=60

```

The HTTP cache can **update metadata and combine the 304 response with the stored body** to provide the appropriate representation. Therefore, in DevTools you may see a `304` on the network while JavaScript Fetch receives a **cache-processed response**, not necessarily seeing status 304 directly.

### Relationship between `304` and CORS

1. **ETag** checks whether the representation changed, **not** whether the origin is authorized.
2. **Vary: Origin** helps select **the right variant** before and after revalidation.
3. **ACAO/ACAC** must still be appropriate when the browser applies CORS to the provided response.
4. When returning `304` directly in a CORS context, the server should emit appropriate CORS headers to avoid losing permission when caches update headers or responses are processed.
5. **`304` carries no response content body**; it does not mean "new JSON was returned" from the server.

### Application-set `If-None-Match` vs browser cache auto-revalidation

If JavaScript **explicitly attaches** `If-None-Match` to a cross-origin request, that header name is **not a CORS-safelisted request header** and may trigger a preflight. When the **HTTP cache automatically issues a revalidation request** under Fetch mechanisms, behavior does not necessarily match a script manually adding the header. **Do not conclude that every `If-None-Match` on the network always requires OPTIONS.**

### Does `ETag` need exposing?

If JavaScript needs to read `response.headers.get('ETag')` from a CORS response, the server needs `Access-Control-Expose-Headers: ETag` when appropriate; ETag is not among the seven CORS-safelisted response header names. **Exposing ETag** does not replace HTTP cache validators or `Vary`.

## 19. `Last-Modified` and content negotiation

A response may use:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin, Accept-Language
Cache-Control: public, max-age=120
Last-Modified: Sun, 29 Nov 2026 09:00:00 GMT
Content-Language: vi
Content-Type: application/json

{"message":"Hello"}
```

If the server returns an English version for `Accept-Language: en-US`, `Vary: Accept-Language` helps caches select variants by request language. Likewise `Vary: Origin` serves the ACAO policy.

**Content-Language, Last-Modified, Content-Type, Cache-Control** belong to the seven CORS-safelisted response header names. When present in a valid CORS response, JavaScript can normally read them by default without adding `Access-Control-Expose-Headers`.

### Do not let `Vary: Origin` hide `Vary: Accept`

A practical API example:

```http
Vary: Origin, Accept, Accept-Language, Accept-Encoding
```

Not every API needs all four fields; include only the dimensions along which the response actually changes. **CORS Vary and content negotiation Vary share the same HTTP caching field**, not two independent caches.

## 20. Redirects and caching causing hard-to-find CORS errors

HTTP redirects also have their own caching semantics. A `301 Moved Permanently` or `308 Permanent Redirect` response may be stored/reused under HTTP caching conditions; other redirects can also be cacheable with suitable metadata.

Example:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api-v2.example.test/v1/catalog
Cache-Control: public, max-age=300
Vary: Origin
Content-Length: 0

```

If redirect policy depends on source Origin or the target URL changes by Origin, caches need to select the right variant. **The redirect location and final origin must be re-evaluated under Fetch/CORS rules.** Do not assume a valid ACAO on the initial URL automatically permits the final response from `api-v2.example.test`.

### `307`/`308` and requests with a body

When a client follows `307`/`308`, the HTTP method is preserved. For `PUT`/`POST` carrying sensitive bodies, assess redirect destination, credential forwarding, and idempotency. Errors in cached redirects should not be "fixed" by disabling CORS or blindly sending credentials to another host.

### Debugging a cached redirect

In DevTools, inspect the **redirect chain, final URL, cache source, ACAO on the actual response, and `Vary`**. A redirect cache hit can prevent you from seeing a request to the original URL; that is **completely different** from the browser reusing preflight permission.

## 21. Preflight `OPTIONS` is not an HTTP representation cache

A CORS preflight `OPTIONS`:

```http
OPTIONS /v1/products/42 HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type

```

The server returns `204` and:

```http
Access-Control-Max-Age: 600
```

The browser may store **CORS preflight permission** per the Fetch algorithm. That is **not** "the HTTP cache stored the OPTIONS response as a representation". Under HTTP semantics, **responses to OPTIONS are not ordinary cacheable responses**; the preflight cache is a specialized Fetch mechanism.

### Non-equivalent configurations

| Configuration | Meaning |
|---|---|
| `Access-Control-Max-Age: 600` on preflight | Suggests caching preflight permission |
| `Cache-Control: max-age=600` on GET 200 | Freshness of GET representation |
| `Cache-Control: no-store` on GET 200 | Do not store that representation |
| `Vary: Origin` on GET response | HTTP cache selects variant by Origin |
| `Cache-Control: no-store` on actual PUT response | Does not clear preflight permission |
| `ETag: "v7"` on GET response | Representation validator, not preflight TTL |

**To reduce OPTIONS**, tune `Access-Control-Max-Age` sensibly alongside method/header design. **To reduce GET backend traffic**, design `Cache-Control`/validators/CDN policy. These are two different goals.

## 22. Browser HTTP cache differs from CDN/shared cache

A **private browser HTTP cache** may retain resource responses for a user and partition them per browser policy. A **shared cache/CDN** can serve many users and origins, making cache keys and private content protection major concerns.

| Property | Browser HTTP cache | CDN/shared cache |
|---|---|---|
| Users served | Typically within browser/profile context | Multiple users/clients |
| `Cache-Control: private` | May store if other directives allow | Normally must not store private responses |
| `Cache-Control: no-store` | Must not store per directive | Must not store per directive |
| `Vary: Origin` | Selects response matching request Origin | Must comply or use equivalent edge config |
| Cookie/session content | Requires policy and browser protections | Risk of cross-user data leak if misconfigured |
| `Access-Control-Max-Age` | **Not HTTP cache control** | Not a shared-cache OPTIONS mechanism |

### CDNs can ignore headers per configuration

A CDN custom rule sometimes deliberately strips `Origin` from the cache key or appends ACAO `*` after fetching the body from origin. This can:

- Cause admin to receive app's ACAO and fail CORS.
- Produce multiple ACAO fields when both CDN and Spring emit them.
- When combined with misconfigured caching of private data, lead to **data leaks** regardless of CORS.
- When CDN-generated error responses omit ACAO/ACAC, leave the frontend with only a CORS/network-like error.

**The solution is proper caching and security configuration at every layer**, rather than relying solely on browser CORS.

## 23. Service Worker and Cache API: another layer to check

A Service Worker can intercept Fetch and serve responses from the **Cache API**, which is a different mechanism from both the **HTTP cache** and the **CORS-preflight cache**.

An application may use:

```js
// Illustrative Cache API usage in a supported context.
const cache = await caches.open('catalog-v1');
const request = new Request('https://api.example.test/v1/catalog', {
  mode: 'cors',
  credentials: 'omit'
});
const response = await fetch(request);
if (response.ok) {
  await cache.put(request, response.clone());
}
```

**The Cache API does not automatically enforce `Vary`/freshness the way an HTTP cache does in every usage.** The app/service worker must design versioning/selection policies and avoid mixing responses across credentials/origins/users. `CacheStorage` is not a "bypass CORS" switch.

### Common mistakes

- Service worker caches an account response under too broad a key and serves it to someone else.
- Application caches a response lacking valid ACAO and assumes caching fixes permission.
- Seeing no new request in Network and concluding the preflight cache is active, when the Service Worker served it from Cache API.
- Disabling HTTP cache yet seeing stale behavior because the Service Worker is still intercepting.

When debugging, **check the service worker controller, Application/Storage, Cache Storage, and Network response source**, rather than attributing every cache hit to `Access-Control-Max-Age`.

## 24. Java Spring Web MVC: configuring `maxAge` and origins

Suppose:

```text
Frontend 1: https://app.example.test
Frontend 2: https://admin.example.test
Backend:    https://api.example.test
```

An illustrative **Spring Web MVC** configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class ApiCorsConfig implements WebMvcConfigurer {
    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/api/**")
            .allowedOrigins(
                "https://app.example.test",
                "https://admin.example.test"
            )
            .allowedMethods("GET", "POST", "PUT", "PATCH", "DELETE")
            .allowedHeaders(
                "Content-Type", "Authorization", "If-Match", "X-CSRF-Token"
            )
            .exposedHeaders("ETag", "Retry-After", "X-Request-ID")
            .allowCredentials(true)
            .maxAge(600);
    }
}
```

### Meaning of each setting

| Spring MVC API | HTTP CORS header/behavior |
|---|---|
| `allowedOrigins(...)` | Selects `Access-Control-Allow-Origin` from permitted origins |
| `allowedMethods(...)` | `Access-Control-Allow-Methods` on preflight |
| `allowedHeaders(...)` | `Access-Control-Allow-Headers` on preflight |
| `exposedHeaders(...)` | `Access-Control-Expose-Headers` on actual response |
| `allowCredentials(true)` | `Access-Control-Allow-Credentials: true` |
| **`maxAge(600)`** | **`Access-Control-Max-Age: 600`** on preflight response |

Spring handles CORS response headers per the framework; **inspect the actual response**, including `Vary`, when deploying behind a gateway/CDN or alongside other filters.

### `maxAge(600)` is not an HTTP cache annotation

`maxAge(600)` in CORS config is **not** equivalent to `@Cacheable`, `Cache-Control: max-age=600`, or Spring Cache Abstraction. It configures **preflight permission caching**, not controller entity JSON caching.

### Account data needs separate cache controls

A controller can define:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class AccountController {
    @GetMapping("/api/account/me")
    public ResponseEntity<String> me() {
        // Hard-coded body only to illustrate response headers.
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .contentType(MediaType.APPLICATION_JSON)
            .body("{\"id\":7,\"displayName\":\"Demo\"}");
    }
}
```

In production, you need session/token authentication, authorization, and real serialization; this snippet cannot replace a security system. `CacheControl.noStore()` instructs **HTTP caches not to store the representation**, totally distinct from `CorsRegistry.maxAge(600)`.

## 25. Spring Security: preflight must run in the right order

With Spring Security, preflight `OPTIONS` normally **carries no cookie or bearer token value**. If an auth filter requires a session on OPTIONS and returns `401` before the CORS processor runs, the browser may never send the actual request.

A Spring Security 6 config using `CorsConfigurationSource`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class ApiSecurityCorsPolicy {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration policy = new CorsConfiguration();
        policy.setAllowedOrigins(List.of(
            "https://app.example.test",
            "https://admin.example.test"
        ));
        policy.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE"
        ));
        policy.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "If-Match", "X-CSRF-Token"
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

In `SecurityFilterChain`, integrate CORS appropriately for your version/architecture:

```java
// Illustrative excerpt inside HttpSecurity configuration:
http.cors(org.springframework.security.config.Customizer.withDefaults());

// Authentication, authorization, and CSRF protection must still
// be designed separately for the actual request.
```

**These Spring Web MVC and Spring Security examples show ways to organize policy**, not instructions to copy two separate CORS sources into production. Check framework integration and avoid multiple filters/gateways emitting conflicting ACAO or `Vary`.

### Passing preflight does not mean the user is allowed to PUT

`Access-Control-Max-Age: 600` may prevent the browser from asking OPTIONS again for a while. Yet when `PUT` is sent, Spring Security **still validates session/token/role/CSRF**. An unauthorized user can still receive `403 Forbidden`.

## 26. Java code: HTTP cache headers and `Vary` on responses

A controller returning a public catalog with relevant headers:

```java
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CatalogController {
    @GetMapping("/api/catalog")
    public ResponseEntity<Map<String, Object>> catalog() {
        return ResponseEntity.ok()
            .header(HttpHeaders.VARY, "Origin, Accept-Encoding")
            .header(HttpHeaders.CACHE_CONTROL, "public, max-age=120")
            .eTag("\"catalog-v17\"")
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of("items", List.of("Pen", "Notebook")));
    }
}
```

**This is a technical example of cache headers**, not advice to add `Vary: Origin` to every API. When using **Spring CORS integration**, the framework may already add `Vary`; if a controller sets `Vary` itself, inspect the final output so you do not overwrite, duplicate, or omit variant dimensions.

### Why not add `Access-Control-Allow-Origin` manually in the controller?

If a CORS filter, controller, and gateway all emit ACAO, it easily creates **multiple conflicting ACAO headers**. In practice, choose **one authoritative CORS policy source**, and ensure cache metadata coordinates cleanly across layers.

### Especially with HTTP compression

A proxy may compress the body and add:

```http
Content-Encoding: gzip
Vary: Accept-Encoding
```

If the response also varies ACAO by Origin, merge it into:

```http
Vary: Accept-Encoding, Origin
```

**Do not let Java CORS config wipe out the gateway's Vary**, nor let the gateway strip Vary Origin while optimizing compression.

## 27. JavaScript Fetch: observing repeated requests without side effects

When testing the preflight cache, use a **test endpoint that does not mutate data**, even though `PUT` or `PATCH` normally carry write semantics.

An example targeting a staging endpoint built strictly for test probing:

```js
async function probeCors() {
  const url = 'https://api.example.test/test/cors-probe';
  const response = await fetch(url, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      'X-Diagnostic-ID': 'cors-demo'
    },
    body: JSON.stringify({ ping: true })
  });

  return {
    status: response.status,
    contentType: response.headers.get('Content-Type'),
    body: response.status === 204 ? null : await response.text()
  };
}
```

Call `probeCors()` a few times in DevTools **only when the endpoint is truly authorized for testing and causes no side effects**. Observe:

1. Did an `OPTIONS` precede `PUT` on the first call?
2. Did the OPTIONS response include `Access-Control-Max-Age`?
3. Did subsequent calls reuse preflight permission?
4. If you change the URL or add a custom header name, does OPTIONS reappear?
5. Does the actual `PUT` still reach the backend/logs every time it is sent?

### `cache: 'no-store'` on Fetch is not "disable preflight cache"

```js
await fetch('https://api.example.test/test/cors-probe', {
  method: 'PUT',
  cache: 'no-store',
  headers: {
    'Content-Type': 'application/json',
    'X-Diagnostic-ID': 'cors-demo'
  },
  body: JSON.stringify({ ping: true })
});
```

`Request.cache` tunes **HTTP cache behavior** in Fetch, **not a dedicated API to clear the CORS-preflight cache**. Do not assume `cache: 'no-store'` guarantees OPTIONS appears every time.

### Adding a header name to understand cache matching

```js
await fetch('https://api.example.test/test/cors-probe', {
  method: 'PUT',
  headers: {
    'Content-Type': 'application/json',
    'X-Diagnostic-ID': 'cors-demo',
    'X-Correlation-ID': 'corr-001'
  },
  body: JSON.stringify({ ping: true })
});
```

The browser may need permission for the added name `x-correlation-id` if no cache entry covers it yet. **Do not assume every header value change causes a cache miss**; preflight asks for **header names**, though safelist eligibility can depend on values.

## 28. `curl` to inspect preflight policy: an HTTP tool, not a browser

The `example.test` domains in examples are **illustrative**, not meant to point to live servers. Substitute only authorized test endpoints; never send write operations to production just to probe caching.

### Send OPTIONS manually

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

The server may respond:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PUT
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Running `curl` twice **does not verify browser preflight caching**, because curl sends OPTIONS each time you invoke it.

### Send OPTIONS with a different Origin

```bash
curl -i -X OPTIONS \
  -H 'Origin: https://admin.example.test' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: authorization, content-type' \
  https://api.example.test/v1/products/42
```

If two origins are allowlisted, ACAO must be chosen properly per origin (or per separate policy), not emitting another origin's ACAO. `Vary` should reflect request headers that make preflight responses differ when HTTP caching could be involved.

### Inspect actual GET response and `Vary`

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'Accept: application/json' \
  https://api.example.test/v1/catalog
```

Compare:

```bash
curl -i \
  -H 'Origin: https://admin.example.test' \
  -H 'Accept: application/json' \
  https://api.example.test/v1/catalog
```

Verify **exact ACAO, `Vary: Origin`, Cache-Control, ETag, and status**, especially when passing through a CDN.

### Check conditional revalidation

```bash
curl -i \
  -H 'Origin: https://app.example.test' \
  -H 'If-None-Match: "catalog-v17"' \
  https://api.example.test/v1/catalog
```

The server may return `304 Not Modified` if the validator matches, provided the route/representation/conditions match the example. **Curl does not substitute for a browser HTTP cache**; it sends verbatim the request you specify.

## 29. Java `HttpClient` and distinguishing cache layers

`java.net.http.HttpClient` (Java 11+) lets you inspect HTTP response headers:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class CorsCacheProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest options = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/v1/products/42"))
            .method("OPTIONS", HttpRequest.BodyPublishers.noBody())
            .header("Origin", "https://app.example.test")
            .header("Access-Control-Request-Method", "PUT")
            .header("Access-Control-Request-Headers",
                    "authorization, content-type")
            .build();

        HttpResponse<String> result = client.send(
            options, HttpResponse.BodyHandlers.ofString());
        System.out.println("OPTIONS status: " + result.statusCode());
        System.out.println("CORS Max-Age: " +
            result.headers().firstValue("Access-Control-Max-Age")
                .orElse("(missing)"));
        System.out.println("Vary: " +
            result.headers().firstValue("Vary").orElse("(missing)"));
    }
}
```

**This is a manual OPTIONS sent by a Java client.** Java HttpClient **does not execute browser SOP/CORS-preflight caching** like Fetch; printing response headers does not imply browsers will cache or read them identically.

In Java server-to-server calls, use library/proxy HTTP caching according to their own design; **do not expect `Access-Control-Max-Age` to govern an ordinary Java client**.

## 30. DevTools: investigating "missing OPTIONS"

A concrete workflow:

| Step | What to inspect | Possible conclusion |
|---|---|---|
| 1 | URL, `Origin`, and HTTP method of actual request | Is it genuinely cross-origin and in need of preflight? |
| 2 | Request headers set by JS | Authorization, Content-Type JSON, X-* or If-Match? |
| 3 | Initial OPTIONS | Are `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers` present? |
| 4 | OPTIONS response | Are status, ACAO, ACAM, ACAH, and Max-Age appropriate? |
| 5 | Subsequent actual request | Was it sent after preflight? What is its real status? |
| 6 | Does repeat share the same cache context? | Same URL, origin, credentials mode, method/header names? |
| 7 | `Access-Control-Max-Age` | How long the server suggests; browser may cap |
| 8 | Service Worker | Is it intercepting requests or using Cache API? |
| 9 | Network cache source | Did response come from network, memory cache, disk cache, or service worker? |
| 10 | Browser/profile/test isolation | Is a stale entry present from an earlier run? |

**Enabling "Disable cache" in DevTools does not always clear or disable the CORS-preflight cache.** It typically affects the normal HTTP cache, whereas the preflight cache is separate. Cross-check with a clean browser context when needed, without using production writes for testing.

### When OPTIONS is absent yet the server receives PUT

That **can be valid behavior** thanks to the preflight cache. Do not treat it as a CORS bypass vulnerability merely because OPTIONS did not hit the server this time.

### When both OPTIONS and network GET are absent

That could be the **HTTP cache**, a service worker, or a response already held in application memory. `Access-Control-Max-Age` does not explain every "missing network request" case.

## 31. DevTools: investigating "CORS failing intermittently between two frontends"

An API returns ACAO based on `Origin`, yet the app frontend works while the admin frontend works intermittently.

1. Open Network in each frontend.
2. Record the request `Origin` of app and admin.
3. Read the actual response's `Access-Control-Allow-Origin`, not just preflight headers.
4. Check whether responses include `Vary: Origin` when ACAO changes by Origin.
5. Check whether the response came from a **CDN/shared HTTP cache** or directly from origin.
6. Read `Age`, `Cache-Control`, and CDN cache status headers if present.
7. Ensure the edge cache key or `Vary` genuinely distinguishes Origin.
8. Check whether Spring/gateway emits two conflicting ACAO fields.
9. Check error responses (401/403/500), redirects, and 304—not just 200.
10. For account data, verify shared caches **never store or mix responses across users**.

### A symptom of wrong cache variant

Admin request:

```http
Origin: https://admin.example.test
```

Response from cache:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Age: 90
Cache-Control: public, max-age=120
Content-Type: application/json

{"items":[]}
```

`Age: 90` can indicate the response was cached/reused; **do not rely solely on Age to conclude caching is broken**. Compare ACAO, Vary, and source origin across multiple requests to verify.

### Preflight failures can also stem from cache variants

If OPTIONS responses/policies change by `Origin`, `Access-Control-Request-Method`, or `Access-Control-Request-Headers`, inspect `Vary` and edge behavior when HTTP intermediaries sit in between. However, the **browser CORS-preflight cache** still differs from CDN HTTP caching; do not use `Cache-Control` as a substitute switch for `Access-Control-Max-Age`.

## 32. Status codes and caching/CORS along the path

| HTTP status | Cache/CORS relevance | Key point to remember |
|---|---|---|
| `200 OK` | May be used by HTTP caches per policy | ACAO/ACAC on actual response must still be valid |
| `201 Created` | Often carries `Location` and its own response body/metadata | `Location` does not mean redirect; CORS does not create resources |
| `202 Accepted` | Asynchronous processing | Max-Age is not job completion state |
| `204 No Content` | Commonly used for successful OPTIONS/DELETE | Carries no content body; preflight 204 is insufficient without CORS headers |
| `206 Partial Content` | Byte-range representation/Content-Range | HTTP range/cache rules are not preflight cache |
| `301`/`308` | Redirects with cache semantics | Check destination origin and final ACAO |
| `302`/`307` | Temporary redirects, may carry caching metadata | Check method/body and redirect chains |
| `304 Not Modified` | Updates cached representation metadata | No body; Vary/ETag/ACAO must remain consistent |
| `400 Bad Request` | Input error | Valid CORS does not make an invalid body valid |
| `401 Unauthorized` | Authentication | Error response may still need ACAO/ACAC for JS to read it |
| `403 Forbidden` | Authorization/policy | Not a default "CORS error status" |
| `404 Not Found` | Missing/hidden resource | HTTP cache semantics may apply depending on policy |
| `405 Method Not Allowed` | HTTP `Allow` methods | Different from CORS `Access-Control-Allow-Methods` |
| `409 Conflict` | State conflict | Preflight cache does not resolve concurrency |
| `412 Precondition Failed` | ETag/If-Match mismatch | Do not drop preconditions to dodge preflight |
| `416 Range Not Satisfiable` | Invalid byte range | `Content-Range` may need exposing |
| `429 Too Many Requests` | Rate limiting | `Retry-After` may need exposing to JS |
| `500 Internal Server Error` | Backend error | Do not assume CORS is always the culprit |
| `502 Bad Gateway` | Gateway/upstream failure | Gateway may generate responses lacking ACAO |
| `503 Service Unavailable` | Temporarily unavailable | Retry/Cache-Control follow their own semantics |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | Do not label every Fetch rejection a `504` |

### A failed CORS check is not a status code

The browser may have received `HTTP/1.1 200 OK` or `HTTP/1.1 502 Bad Gateway` while JavaScript **is denied a readable `Response`** because ACAO/ACAC failed. Do not map every Fetch error to `403`; status `403` exists only when the server actually returns that HTTP response.

### Example `429` with metadata

```http
HTTP/1.1 429 Too Many Requests
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Retry-After, X-Request-ID
Retry-After: 30
X-Request-ID: req-429
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Rate limit reached","status":429}
```

`Retry-After: 30` suggests waiting **30 seconds** before retrying if retrying is safe. `Access-Control-Max-Age` **does not** replace Retry-After, backoff, jitter, or idempotency rules.

## 33. CORS, security, and caching: boundaries not to break

**The preflight cache optimizes performance; it is not a security layer blocking all malicious requests.** Certain HTTP requests can be sent cross-origin by browsers without preflight (e.g., certain HTML form submissions), and non-browser clients like curl/Java do not enforce SOP/CORS like browsers.

### Form POST and CSRF

```html
<form action="https://api.example.test/account/settings" method="post">
  <input name="theme" value="changed">
  <button type="submit">Submit</button>
</form>
```

Under permissive cookie/browser conditions, a form can send a side-effecting request **without CORS preflight**. The browser may block the initiating site from **reading the response**, yet the backend may already have altered the account.

### Responsibility table

| Mechanism | Function |
|---|---|
| `Access-Control-Max-Age` | Temporarily caches CORS preflight permissions |
| `Access-Control-Allow-Origin` | Browser CORS permission allowing source origin to read response |
| `Access-Control-Allow-Credentials` | Condition for credentialed CORS responses |
| `Vary: Origin` | HTTP cache selection by request Origin |
| `Cache-Control: private/no-store` | Restricts HTTP caching of private data |
| Authentication | Verifies user/session/token |
| Authorization | Checks permission on resource |
| CSRF token, Origin/Referer check, Fetch Metadata | Defense layers against cross-site state-changing requests |
| Cookie `SameSite`/`Secure`/`HttpOnly` | Cookie conditions and mitigation of certain risks |
| HTTP preconditions like `If-Match` | Protects concurrent updates |
| Rate limiting and audit | Controls load, abuse, and traceability |

**`Origin` is not a secret credential**: non-browser clients can spoof Origin. Origin checks are part of browser/CSRF defense within an appropriate threat model, not a replacement for user authentication.

### Cache poisoning and permissions

If a response carries ACAO for an untrusted origin or a shared cache ignores `Vary`, a **CORS mismatch** can occur. If a cache also ignores **identity** and serves private data to someone else, that is a **data-exposure flaw far worse than a CORS mismatch**.

Do not rely on CORS as the sole wall protecting data; non-browser clients can call endpoints directly if network and credentials permit.

## 34. Decision table for 30 diagnostic cases

Assuming requests are browser Fetch calls to a cross-origin API, unless noted otherwise in a row:

| # | Observation | Layer to check first | Conclusion |
|---|---|---|---|
| 1 | First PUT has OPTIONS, second does not | CORS preflight cache | Permission may have been reused |
| 2 | GET never has OPTIONS | Safelisted method/headers | Preflight may not be needed |
| 3 | GET has `Authorization` and OPTIONS | CORS preflight | Authorization is not safelisted |
| 4 | POST JSON triggers OPTIONS | Request Content-Type | `application/json` is not safelisted |
| 5 | Max-Age 600, yet OPTIONS repeats after 1 minute | Cache key/browser eviction/clamp | Full 600 seconds is not guaranteed |
| 6 | Max-Age 86400, yet OPTIONS repeats after 2 hours | Browser cap | Server does not dictate absolute TTL |
| 7 | Max-Age 0, frequent OPTIONS | CORS preflight cache | Matches not retaining useful permission |
| 8 | URL changes from /42 to /43, OPTIONS returns | Cache key | Different URL may need separate entry |
| 9 | Bearer token value changes, no OPTIONS | Header-name permission | Token value is not in ACRH |
| 10 | Added `X-Diagnostic-ID`, OPTIONS returns | Header-name permission | Cache lacks the new name |
| 11 | Source origin changes app → admin, OPTIONS returns | Cache origin/partition | Two source origins do not automatically share permission |
| 12 | Credentials mode switches to include | CORS cache/credentials | Wildcard rules and cache matching differ |
| 13 | Preflight `204` yet PUT not sent | ACAO/ACAM/ACAH/ACAC | Status 204 alone is insufficient |
| 14 | GET returns 200, JS Fetch rejects | Actual CORS check | Missing/wrong ACAO/ACAC may be the cause |
| 15 | Wildcard ACAO with credentials include | Actual/preflight CORS | Invalid |
| 16 | App reads catalog, admin hits CORS | `Vary: Origin`, CDN | Wrong cache variant may be served |
| 17 | CDN adds ACAO `*`, Spring adds exact | Multiple CORS headers | Browser may reject |
| 18 | Response has only `Vary: Accept-Encoding` | HTTP cache variants | May be missing Origin if ACAO varies |
| 19 | CORS response always ACAO `*`, public | HTTP cache | Vary Origin not needed solely for ACAO |
| 20 | GET 200 personal body shared-cached | Identity/cache controls | Vary Origin is insufficient |
| 21 | `Cache-Control: no-store` yet PUT skips OPTIONS | Separate preflight cache | HTTP no-store does not purge permission |
| 22 | Network sends no GET even with cache no-store? | App/service worker/actual config | Inspect other layers, do not blame CORS |
| 23 | GET revalidation shows 304 | HTTP cache and ETag | 304 is not preflight permission |
| 24 | JS-set `If-None-Match` causes OPTIONS | Header safelist | Script-set conditional header is not safelisted |
| 25 | ETag reads `null` even though visible in Network | ACEH | ETag is not in response safelist |
| 26 | OPTIONS `401` due to missing cookie | Security filter | Preflight normally carries no credentials |
| 27 | OPTIONS passes, actual PUT `403` | Authorization | Preflight does not grant resource permission |
| 28 | Gateway returns 502 without ACAO | Gateway/error response | JS may be unable to read status |
| 29 | Java/curl reads body without ACAO | Non-browser client | Does not prove browser CORS succeeds |
| 30 | Fetch POST rejects yet order was created | Actual side effect | Do not retry blindly |

## 35. Common misconceptions to avoid

| False claim | Accurate understanding |
|---|---|
| "Access-Control-Max-Age is Cache-Control max-age." | One is preflight cache, the other is HTTP representation cache. |
| "Max-Age 600 means JSON is cached for 10 minutes." | No; it only suggests the preflight permission TTL. |
| "Max-Age is session cookie TTL." | No; cookies have their own expiry/Max-Age. |
| "Max-Age 86400 guarantees browsers never send OPTIONS for 1 day." | No; browsers have caps, eviction, and matching rules. |
| "Seeing no OPTIONS means PUT no longer needs CORS." | Preflight cache may still be valid. |
| "Seeing no OPTIONS means the browser skips checking ACAO on actual response." | Actual CORS check still applies. |
| "The browser caches the PUT body when caching OPTIONS." | Preflight cache does not store business request/response bodies. |
| "Changing bearer token value always triggers a new preflight." | Permission checks header names; token value is not listed in preflight. |
| "Preflight cache only needs the URL." | Also source origin, method, headers, credentials, and partitioning. |
| "Every page refresh clears the preflight cache." | Not guaranteed. |
| "Enabling Disable cache in DevTools always clears the preflight cache." | Preflight cache differs from HTTP cache; behavior varies by browser. |
| "Cache-Control: no-store forces OPTIONS every time." | Not necessarily; it does not govern preflight cache. |
| "Vary: Origin is a CORS allowlist." | No; it is HTTP cache variant metadata. |
| "Vary: Origin itself lets JavaScript read the response." | ACAO/ACAC and the CORS check decide that. |
| "Always-`*` ACAO requires Vary: Origin." | Not if the response truly does not vary by Origin. |
| "Vary: Origin isolates two accounts." | The same Origin can host many users; cache privacy/auth are required. |
| "Vary: Cookie always replaces private/no-store." | No; there are distinct cache constraints and threat models. |
| "Cache-Control: public is safe for any response with ACAO `*`." | No; data and identity govern cache sharing. |
| "`Vary: *` means all origins are allowed." | No; `Vary: *` is HTTP caching semantics distinct from ACAO wildcard. |
| "Vary Origin replaces Vary Accept-Encoding." | Keep both if both affect the response. |
| "CDNs always honor Vary just like browsers." | Check edge config/custom cache keys. |
| "ETag is a CORS credential." | ETag is a representation validator. |
| "304 contains fresh JSON body." | 304 carries no response content; caches may use stored body. |
| "JS always sees 304 if Network shows 304." | Browser HTTP cache can merge and deliver a different status. |
| "ETag is readable by default in CORS responses." | No; typically requires Access-Control-Expose-Headers. |
| "If JS adds If-None-Match it never preflights." | That header is not CORS-safelisted when set by script. |
| "Passing preflight means the token is valid." | Backend auth only validates on the actual request. |
| "Preflight cache preserves a user's PUT permission." | Authorization must be checked on every actual request. |
| "Missing ACAO means the server never executed POST." | Side effects may already have occurred. |
| "OPTIONS must carry a session cookie for policy validation." | Preflight normally carries no credentials. |
| "ACAO `*` + ACAC true works with include if cookies are empty." | No; Fetch CORS check inspects credentials mode. |
| "CORS completely prevents CSRF." | Some cross-origin form requests can cause side effects without preflight. |
| "Status 204 alone suffices for preflight." | ACAO/ACAM/ACAH/credentials are still checked. |
| "401/403 are CORS status codes." | Those are actual HTTP statuses, not browser CORS statuses. |
| "Java HttpClient automatically uses Access-Control-Max-Age." | Non-browser Java clients do not implement Fetch preflight cache. |
| "HTTP/2/3 introduces a new CORS cache with different semantics." | Core CORS/HTTP cache semantics do not change with framing. |
| "Disabling CORS is how you optimize latency." | No; use proper policy, appropriate Max-Age, and sensible preflight reduction. |

## 36. Scenario exercises and answers

**Scenario 1 — Distinguishing two TTLs.** Preflight returns `Access-Control-Max-Age: 600`, actual GET returns `Cache-Control: max-age=60`. Which holds OPTIONS permission, and which holds the representation?

**Answer:** **600 seconds** suggests the preflight cache TTL; **60 seconds** is the freshness of the GET response in the HTTP cache. Two independent mechanisms.

**Scenario 2 — Missing OPTIONS.** A second repeated PUT shows no OPTIONS. Did the browser bypass CORS policy?

**Answer:** **Not necessarily**; it may be using a matching CORS-preflight cache entry. The actual response CORS check still has to pass.

**Scenario 3 — Token changed.** Two PUTs use different bearer tokens under the same `Authorization` header name, still with only one OPTIONS. Suspicious?

**Answer:** **Not necessarily**; ACRH lists **header names**, not token values. The backend still verifies each token on the actual request.

**Scenario 4 — URL changed.** PUT `/products/42` hits preflight cache, PUT `/products/43` sends OPTIONS again. Why?

**Answer:** The target URL is a key part of preflight cache matching; permission does not automatically apply to all URLs.

**Scenario 5 — Origin changed.** App and admin frontends share an API, yet each origin can have separate OPTIONS. Why?

**Answer:** Preflight policy can differ by source origin; entries are not automatically shared between two origins.

**Scenario 6 — New header name.** Adding `X-Correlation-ID` makes OPTIONS reappear. Does this make sense?

**Answer:** **Yes**. The browser needs permission for the new request header name if no matching cache entry already allows it.

**Scenario 7 — Body changed.** The JSON body differs while method and headers remain identical; is a new OPTIONS mandatory?

**Answer:** **Not solely due to the body changing.** Preflight cache does not store JSON bodies; other match/cache conditions still apply.

**Scenario 8 — High Max-Age.** The server sets 86400 yet browsers still send OPTIONS sooner. Is the server violating the spec?

**Answer:** **Cannot conclude that.** Browsers may clamp TTL, evict entries, or use different cache keys; Max-Age does not guarantee an absolute duration.

**Scenario 9 — Max-Age 0.** An API sets `Access-Control-Max-Age: 0` for debugging. Does this expire HTTP GET response caching?

**Answer:** **No**. It affects preflight permission, not GET's `Cache-Control`.

**Scenario 10 — No-store.** Actual GET has `Cache-Control: no-store`, yet PUT still skips OPTIONS on the second try. Contradiction?

**Answer:** **No**. No-store controls HTTP representation caching; the preflight cache is separate.

**Scenario 11 — Two origins.** GET from `app` and `admin` has identical JSON yet different ACAO. Should `Vary: Origin` be considered?

**Answer:** **Yes** when responses are stored by HTTP caches and ACAO varies by Origin; Vary helps caches choose the right variant.

**Scenario 12 — Wildcard ACAO.** A public catalog always returns ACAO `*` for all origins. Is `Vary: Origin` always required?

**Answer:** **Not** merely because CORS is used, if the response does not change with request Origin.

**Scenario 13 — Wrong cache variant.** Admin receives ACAO `https://app.example.test` from CDN. Does the browser let it read?

**Answer:** **No**, because ACAO does not match admin's source origin. Inspect Vary, CDN cache key, and header rewriting.

**Scenario 14 — Vary on content negotiation.** An API already sends `Vary: Accept-Encoding` and wants to add Origin. What should it do?

**Answer:** **Merge** into `Vary: Accept-Encoding, Origin` if both affect the response; do not overwrite the existing dimension.

**Scenario 15 — Vary wildcard.** Is `Vary: *` equivalent to `Access-Control-Allow-Origin: *`?

**Answer:** **No**. `Vary: *` is HTTP cache selection metadata; wildcard ACAO is a CORS permission under appropriate conditions.

**Scenario 16 — Personal data.** A and B share the app origin; server emits `Vary: Origin`. Can a shared cache leak A's data to B if misconfigured?

**Answer:** **Yes**, because the same Origin does not distinguish users. Cache privacy controls/private data isolation and auth are required.

**Scenario 17 — Authorization.** `GET /private/report` carries Authorization, ACAO `*`, and Cache-Control public. Is it automatically safe?

**Answer:** **No**. Token handling, private data, CORS trust model, and HTTP shared caching rules for Authorization must be evaluated.

**Scenario 18 — 304.** Network shows `304 Not Modified`, JavaScript receives previously cached JSON. Contradiction?

**Answer:** **No**. An HTTP cache can combine 304 metadata with the stored representation.

**Scenario 19 — 304 and ACAO.** Cache revalidates by Origin yet the 304 lacks appropriate CORS metadata. Could errors arise?

**Answer:** **Possibly.** `Vary: Origin` and headers on cached/304 responses must be handled consistently so browser-delivered responses pass CORS.

**Scenario 20 — ETag.** Cross-origin JavaScript reads `ETag` as null even though ETag appears in the response. Does `Vary: Origin` fix that?

**Answer:** **No**. If the CORS response is valid, `Access-Control-Expose-Headers: ETag` is needed to read non-safelisted response header names.

**Scenario 21 — If-None-Match.** Script manually sets `If-None-Match` on cross-origin GET. Could this require OPTIONS?

**Answer:** **Yes**, because a script-set header does not belong to CORS-safelisted request headers.

**Scenario 22 — Preflight pass, PUT 412.** PUT has `If-Match`, browser skips OPTIONS, yet backend returns 412. Max-Age bug?

**Answer:** **No**. ETag precondition failed; preflight cache does not adjudicate state concurrency.

**Scenario 23 — Wildcard ACAO and include.** Credentialed GET receives a response from HTTP cache with ACAO `*`. Can the browser read it?

**Answer:** **No**. A cache hit does not make wildcard ACAO valid with credentials mode include.

**Scenario 24 — Cache and CSRF.** Cached OPTIONS still allows PUT, user loses permission. Must the backend permit PUT?

**Answer:** **No**. The server checks authorization/CSRF on actual PUT; preflight cache grants no user permissions.

**Scenario 25 — Form POST.** An HTML form can submit POST without preflight. Is `Access-Control-Max-Age` a CSRF defense?

**Answer:** **No**. Independent CSRF protection is required.

**Scenario 26 — `OPTIONS 401`.** Security filter demands cookies on preflight and returns 401. Where to fix?

**Answer:** Configure CORS handling/security filter ordering properly; keep auth/authorization/CSRF on actual requests.

**Scenario 27 — Gateway error.** Backend has valid ACAO, yet gateway generates a 502 lacking ACAO. Frontend sees Fetch rejection. Can we conclude the controller returned 502?

**Answer:** **No**. The gateway may have generated the response; check error handling and logs at the right layer.

**Scenario 28 — Service worker.** GET skips the network even with HTTP cache disabled. Is it necessarily the preflight cache?

**Answer:** **No**. A Service Worker/Cache API or application state may be serving the response.

**Scenario 29 — Curl.** Curl manually sends OPTIONS twice and gets Max-Age 600 both times. Does that mean a browser will send OPTIONS twice?

**Answer:** **No**. Curl does not execute the browser CORS-preflight cache. Test in a browser.

**Scenario 30 — Retry.** POST already created an order yet the response was blocked by CORS. Should we auto-retry?

**Answer:** **Not blindly.** Verify outcome, idempotency key, and retry policy to avoid duplicate orders.

## 37. A comprehensive three-round lab

To clearly see all three layers—**preflight permission → HTTP cache variant → actual API response**—use an **authorized staging API**, never mutating production data.

### Round A — Testing the CORS preflight cache

Configure a test backend:

```text
PUT /test/cors-probe
Accept source Origin: https://app.example.test
Accept method PUT
Accept Content-Type and X-Diagnostic-ID
OPTIONS response: 204 + Access-Control-Max-Age: 60
PUT response: 200 + appropriate ACAO, mutating no system state
```

1. Open the frontend page in a browser on the allowed origin.
2. Invoke test PUT the first time and record OPTIONS + PUT.
3. Invoke PUT a second time with the same URL/method/header names and observe whether OPTIONS is skipped.
4. Change the **value** of `X-Diagnostic-ID` without changing its name, and observe.
5. Add the **name** `X-Correlation-ID` and configure the server to allow it, and observe whether fresh permission is needed.
6. Change the test URL from `/test/cors-probe` to `/test/cors-probe-v2`, and observe.
7. Record **browser, profile, context, Max-Age, timestamp, and result**; never assume every browser shares identical timelines.

**Lesson learned:** Preflight cache depends on context and method/header-name permissions, not JSON bodies or cached representations.

### Round B — Testing ACAO varying by Origin and HTTP caching

Configure a public endpoint:

```text
GET /test/catalog
Allow app.example.test and admin.example.test
Same JSON body for both
ACAO echoes the exact allowlisted Origin
Vary: Origin
Cache-Control: public, max-age=120
```

1. Call from the app page, recording ACAO/Vary/Cache-Control.
2. Call from the admin page, recording ACAO/Vary/Cache-Control.
3. Observe CDN cache-hit/miss if present, without deliberately breaking production caches.
4. Verify both requests receive the ACAO matching their respective source origin.
5. Verify `Vary` still retains `Accept-Encoding` or `Accept` if the actual response depends on those fields.
6. To reproduce a variant bug, simulate only in a dedicated test environment; **never cause CDNs to leak personal data in production**.

**Lesson learned:** HTTP caches must select response variants using whichever request headers alter the response; `Vary: Origin` neither grants CORS permission nor identifies users.

### Round C — Distinguishing GET cache, ETag, and error responses

Configure a test endpoint with ETag:

```text
GET /test/catalog
ETag: "catalog-v17"
Vary: Origin
Cache-Control: public, max-age=30
ACAO per Origin
```

1. First GET returns `200` and JSON.
2. After freshness expires, observe revalidation behavior if used by browser/cache.
3. When the server returns `304 Not Modified`, record response headers and how browser Fetch exposes data.
4. Test a `401` or `503` response on an allowed route to see whether ACAO is emitted by error handlers/gateways.
5. Compare `Cache-Control` and `Access-Control-Max-Age`: toggle each within test scope and record differing behaviors.
6. Check whether Service Worker/Cache API is intervening before drawing conclusions.

**Lesson learned:** ETag/revalidation, HTTP cache, and CORS preflight cache operate at distinct layers. Caching helps performance, yet **proper response access and security policies** remain mandatory.

## 38. Implementation and debugging checklist

1. **Identify source origin and target origin** using scheme, host, effective port.
2. **Distinguish same-site from same-origin**, especially frontend and API on different subdomains.
3. **Classify whether a request needs preflight**, checking method and CORS-safelisted request headers/values.
4. **Inspect `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`** on OPTIONS.
5. **Understand ACRM is the intended method**, not the current OPTIONS method.
6. **Understand ACRH lists intended header names**, not tokens, media type values, or body.
7. **Configure ACAO/ACAM/ACAH** properly per policy before tuning caching.
8. **With credentials include**, use exact-origin ACAO + ACAC `true` as needed; never use wildcard ACAO.
9. **Do not assume cookies appear in preflight**, because OPTIONS normally carries no credentials.
10. **Choose Max-Age only within a range suitable** for load/latency and CORS policy change cadence.
11. **Do not treat Max-Age as a mandatory browser TTL**; browser caps, eviction, partitioning, and matching rules exist.
12. **Do not confuse Access-Control-Max-Age with Cache-Control**.
13. **Do not infer missing OPTIONS means CORS was bypassed**; preflight cache may be active.
14. **If debugging re-preflight, use a staging/test context** and avoid write requests to production.
15. **Do not use `Request.cache: 'no-store'` as a command to clear preflight cache**.
16. **Determine whether ACAO changes by request Origin**.
17. **If ACAO varies by Origin and the response may be cached**, check `Vary: Origin`.
18. **If ACAO is always `*` for public responses**, do not add Vary Origin out of habit when the response does not depend on Origin.
19. **Merge existing `Vary`**, keeping `Accept-Encoding`/`Accept-Language`/`Accept` if needed.
20. **Verify CDN/custom cache keys** since edges may handle Vary differently than expected.
21. **Prevent gateways and Spring from emitting conflicting multiple ACAO fields**.
22. **Do not use `Vary: Origin` as a cache key to distinguish users**.
23. **Set appropriate `Cache-Control: private/no-store`** for personalized responses.
24. **Check shared caching constraints with Authorization** and private data.
25. **Understand `304` revalidates metadata**, not a new JSON response.
26. **Keep ACAO/Vary/ETag consistent** across `200` responses and `304` revalidation paths.
27. **If JS needs to read `ETag`, consider `Access-Control-Expose-Headers: ETag`**.
28. **Do not confuse manual script-set If-None-Match with HTTP cache auto-revalidation**, since preflight behavior can differ.
29. **Inspect redirect chains and final URLs**, not just the initial URL's origin.
30. **Check ACAO on error responses too**, including `401`/`403`/`429`/`500`/`502`/`503`/`504` when frontend needs to read them.
31. **Enforce authentication, authorization, and CSRF protection** on actual requests, regardless of preflight caching.
32. **Do not rely on omitting ACAO to block all side effects**, since the server may still execute requests.
33. **Check Service Workers and CacheStorage** when Network/HTTP cache cannot explain behavior.
34. **Use DevTools to verify real browser behavior**; curl/Java only inspect HTTP responses.
35. **Do not blame every Fetch rejection on CORS**; consider DNS/TLS/CSP/mixed content/abort.
36. **Do not assign fake HTTP statuses like `403`/`504`** if JavaScript never received a Response.
37. **Do not auto-retry POST/PUT after CORS/network failure** without checking outcome and idempotency.
38. **Measure performance via OPTIONS counts, latency, and backend load**, rather than tuning Max-Age by guesswork.
39. **Review policy when onboarding new frontend origins/tenants**, never echoing arbitrary Origins.
40. **Test across HTTP/1.1, HTTP/2, HTTP/3 where supported**, remembering CORS/cache semantics do not depend on framing.

## 39. Quick decision rules by scenario

| Goal | What to adjust/check | What not to use as a substitute |
|---|---|---|
| Reduce OPTIONS for cross-origin PUT/PATCH/DELETE | `Access-Control-Max-Age` + preflight permission policy | `Cache-Control` on GET |
| Reduce GET bandwidth/backend load | `Cache-Control`, ETag/`304`, proper CDN policy | `Access-Control-Max-Age` |
| Return accurate ACAO for two origins | Exact origin allowlist + `Vary: Origin` when cacheable and variants differ | Echoing arbitrary Origins |
| Prevent CDN from serving app's ACAO to admin | `Vary: Origin`, CDN cache key, gateway headers | Increasing Max-Age |
| Prevent caching user A's account data for B | Auth/authorization, `Cache-Control: private/no-store`, identity-aware cache design | `Vary: Origin` alone |
| Explain 304 in Network | HTTP cache revalidation and ETag | CORS preflight cache |
| JS reading ETag of cross-origin response | Valid ACAO + `Access-Control-Expose-Headers: ETag` | `Access-Control-Allow-Headers: ETag` |
| Handling `401` after preflight passes | Authentication/session/token | Opening wildcard ACAO |
| Handling `403` on actual PUT | Authorization/CSRF/resource policy | Increasing Max-Age |
| Handling frontend unable to read gateway `502` | CORS headers on error responses for trusted origins | Disabling security |
| Preventing duplicate writes after network error | Idempotency key, outcome verification, retry policy | Preflight Max-Age |

**Conclusion:** In HTTP request–response, `Access-Control-Max-Age` tells the browser **how long a CORS preflight result can be reused**, while `Vary: Origin` instructs **HTTP caches to select the right response variant when ACAO or content changes by source Origin**. These two mechanisms **do not replace each other**, nor do they replace `Cache-Control`, `ETag`, authentication, authorization, or CSRF protection. If OPTIONS disappears, check the **preflight cache**; if two origins receive the wrong ACAO, check **`Vary: Origin` and the CDN**; if users receive someone else's account data, check **cache privacy and access control** first. Understanding each layer keeps Java API systems both performant and compliant with CORS and HTTP caching semantics.

### References

- [WHATWG Fetch Standard — CORS-preflight fetch](https://fetch.spec.whatwg.org/#cors-preflight-fetch): OPTIONS, response checks, and caching result lifetime.
- [WHATWG Fetch Standard — CORS-preflight cache](https://fetch.spec.whatwg.org/#cors-preflight-cache): cache entries, matching, and browser lifecycle.
- [WHATWG Fetch Standard — CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): ACAO/ACAM/ACAH/ACAC and credentials conditions.
- [WHATWG Fetch Standard — CORS-safelisted request-header](https://fetch.spec.whatwg.org/#cors-safelisted-request-header): conditions for requiring or skipping preflight.
- [WHATWG URL Standard — Origin](https://url.spec.whatwg.org/#origin): scheme, host, port, and serialized origins.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): OPTIONS, `Vary`, conditional requests, redirects, and status codes.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, shared/private caches, `Vary`, revalidation, and `304`.
- [MDN — Access-Control-Max-Age](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Max-Age): header, unit, and browser limits.
- [MDN — Vary](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary): HTTP cache variant selection.
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control): freshness, privacy, and cache directives.
- [MDN — CORS preflight request](https://developer.mozilla.org/en-US/docs/Glossary/Preflight_request): preflight cache and OPTIONS.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): CORS headers, preflight, credentials, and common errors.
- [MDN — HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching): HTTP cache, freshness, validators, and `Vary`.
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API): browser Fetch behavior and response visibility.
- [Spring Framework — CORS configuration](https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html): configuring origins, methods, maxAge, and Web MVC.
- [Spring Security — CORS integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): handling CORS with the security filter chain.
