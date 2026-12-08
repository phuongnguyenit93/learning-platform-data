# Vary Origin

> **Chapter:** Advanced CORS  
> **Lesson:** Vary Origin — coordinating CORS with HTTP caching  
> **Module scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and real-world verification.

## Learning Objectives

After this lesson, you can:

1. Explain the HTTP **`Vary`** header and how caches create response variants based on request headers.
2. Understand why a CORS endpoint reflecting an origin from an allowlist normally needs **`Vary: Origin`**.
3. Distinguish CORS responses with fixed origins, wildcards, and request-dependent origins.
4. Design a safe CORS allowlist, handling disallowed origins, absent origins, and `null` values.
5. Configure caching for public resources, credentialed responses, and personalized data.
6. Distinguish actual response caching from the **CORS preflight cache**.
7. Identify CDN/reverse-proxy bugs, cache poisoning, cache fragmentation, and risks from omitting `Vary`.
8. Verify response variants using DevTools and intermediate caches in a test environment.

## 1. The Problem: Same URL, Different CORS Responses

Suppose an API serves catalog data to two applications:

- Frontend A: https://app-a.example
- Frontend B: https://app-b.example
- API: https://api.example

The API server allows only those two origins to read responses. The server selects the CORS header based on the request's `Origin`.

**Request from frontend A:**

```http
GET /catalog HTTP/1.1
Host: api.example
Origin: https://app-a.example
```

**Corresponding response:**

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app-a.example
Content-Type: application/json

{"items":["book","pen"]}
```

When a request arrives from frontend B, the response can be:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app-b.example
Content-Type: application/json

{"items":["book","pen"]}
```

Same URL and same body content, yet **CORS headers differ based on the `Origin` request header**.

If a shared cache stores responses only by URL without distinguishing `Origin`, the response meant for frontend A could be reused when frontend B calls the API. Frontend B then receives A's ACAO. The browser compares this value with the current origin and refuses to let JavaScript read the response.

To inform caches that the response depends on the `Origin` header, the server must declare:

```http
Vary: Origin
```

This is the primary role of **Vary Origin**.

## 2. What Is `Vary`?

**`Vary`** is an HTTP response header describing which request headers influence how a response is selected from a cache.

A response can vary by:

- **`Accept-Encoding`:** the server returns gzip, Brotli, or uncompressed content.
- **`Accept-Language`:** the server returns localized content by language.
- **`Accept`:** the server selects JSON or HTML format.
- **`Origin`:** the server returns CORS headers matching the request's origin.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding, Origin
```

With this response, caches must consider both the `Accept-Encoding` and `Origin` values of a request when deciding whether a stored response can be reused.

### 2.1. Cache Key and Response Variant

An HTTP cache typically identifies responses by request method and target URI, then uses the fields listed in `Vary` to compare an incoming request against the request that produced the stored response.

Conceptual model:

```text
Cache entry:
  Method: GET
  URI: https://api.example/catalog
  Vary: Origin

  Request variant A:
    Origin: https://app-a.example
    Response:
      ACAO: https://app-a.example

  Request variant B:
    Origin: https://app-b.example
    Response:
      ACAO: https://app-b.example
```

Two requests with the same URL but different `Origin` headers are treated as different variants for response-reuse purposes.

`Vary` does not mandate a specific internal cache-key data structure across all caches. It defines **response variant selection criteria** under HTTP caching semantics. CDNs, reverse proxies, and browser caches must be configured to respect this condition.

### 2.2. What Does `Vary: Origin` Do?

```http
Access-Control-Allow-Origin: https://app-a.example
Vary: Origin
```

This header indicates that the response was selected based on `Origin`. If a new request has a different `Origin`, a cache must not treat the old response variant as a match merely because the URL matches.

This prevents the following scenario:

1. Browser A receives a response carrying A's ACAO.
2. A shared cache stores that response.
3. Browser B calls the same URL and receives A's ACAO back.
4. Browser B rejects the response because the origin does not match.

**`Vary: Origin` does not grant CORS permission.** Read permission is still checked by the browser against CORS response headers, particularly `Access-Control-Allow-Origin` and the corresponding credentials conditions.

## 3. When Is `Vary: Origin` Needed?

The answer depends on how the server generates responses.

| How ACAO Is Returned | Does Response Vary by Origin? | Is `Vary: Origin` Needed? |
|---|:---:|:---:|
| Always returns `Access-Control-Allow-Origin: *` for public resources | No | Usually no |
| Always returns one fixed origin for all requests | No | Not required because ACAO does not depend on request Origin |
| Picks ACAO from an allowlist based on request Origin | Yes | Yes |
| Reflects Origin after allowlist verification | Yes | Yes |
| Returns ACAO for allowed origins; omits ACAO for others | Yes | Yes |
| Body or headers differ by Origin | Yes | Yes, in addition to other required cache dimensions |

### 3.1. Fixed Origin Case

If an endpoint always returns:

```http
Access-Control-Allow-Origin: https://app.example
```

for all requests, the response does not change depending on the `Origin` value. The browser only lets the matching origin read the response; other origins cannot read it.

In this case, `Vary: Origin` is not mandatory solely to describe ACAO because the header is static.

### 3.2. Wildcard Case

For truly public resources, the server can return:

```http
Access-Control-Allow-Origin: *
```

The wildcard value does not depend on the request's `Origin`, so `Vary: Origin` is usually unnecessary.

**Do not use wildcards for responses requiring credentials.** Browsers reject `Access-Control-Allow-Origin: *` when requests use credentials mode `include`.

### 3.3. Dynamic Allowlist Case

Suppose a server allows only two frontends:

- https://app-a.example
- https://app-b.example

If the server picks ACAO per request, the response varies by `Origin`. It must return the matching ACAO and:

```http
Vary: Origin
```

`Vary` is needed even when requests from disallowed origins receive a response without ACAO, because the decision to include or omit ACAO also depends on `Origin`.

## 4. Designing Safe CORS Allowlists and `Vary`

An endpoint typically performs two separate tasks:

1. Determine whether `Origin` is in the list permitted to read the response.
2. Declare to caches whether the response depends on `Origin`.

Pseudocode example:

```js
const allowedOrigins = new Set([
  'https://app-a.example',
  'https://app-b.example',
]);

function applyCorsHeaders(request, response) {
  const origin = request.headers.origin;

  // The endpoint response varies by Origin,
  // even when Origin is disallowed.
  appendVary(response, 'Origin');

  if (typeof origin === 'string' && allowedOrigins.has(origin)) {
    response.setHeader('Access-Control-Allow-Origin', origin);
  }
}
```

`appendVary` here is an illustrative helper: it must **preserve existing `Vary` values**, add `Origin` if not already present, and avoid overwriting fields like `Accept-Encoding`.

### 4.1. Exact Origin Matching

A normal Origin has the form:

```text
scheme://host[:port]
```

For example:

- https://app.example
- https://app.example:8443
- http://app.example

These are three distinct origins.

Avoid checks like:

```js
// Unsafe: overly broad suffix check.
if (origin.endsWith('example')) {
  allowOrigin(origin);
}
```

That check can accept unintended hosts. Similarly, matching with `startsWith` can accept https://app.example.attacker.test.

Prefer an allowlist of full serialized origins with the expected scheme, host, and port. Never assemble origins by concatenating user-supplied host strings.

### 4.2. Handling Absent `Origin` and `Origin: null`

Not every HTTP request carries an `Origin` header. Some same-origin requests, navigations, or non-browser clients may not send this header in the same way.

The `Origin: null` value can also appear in opaque-origin contexts such as sandboxed documents or `data:` URLs. Never treat `null` as a specific partner or trusted source.

Safe rules:

- Add ACAO only for verified, permitted Origins.
- Do not reflect `null` indiscriminately.
- Do not treat a missing `Origin` as proof that a request is safe.
- Authentication, authorization, and CSRF must be verified independently.

### 4.3. Do Not Return Multiple `Access-Control-Allow-Origin` Values

A CORS response must have only **one valid ACAO value** for that request. Never return:

```http
Access-Control-Allow-Origin: https://app-a.example, https://app-b.example
```

Browsers do not interpret this as a valid origin list in that manner. The server must pick one matching verified origin for the request, or use a wildcard for public non-credentialed resources.

### 4.4. Always Preserve Existing `Vary` Headers

An endpoint might already return:

```http
Vary: Accept-Encoding
```

After adding dynamic CORS, the response should have:

```http
Vary: Accept-Encoding, Origin
```

Do not overwrite `Vary: Accept-Encoding` with `Vary: Origin`. Doing so can cause caches to reuse the wrong compression variant in addition to CORS errors.

If the header already includes `Origin`, do not add duplicates. HTTP field names are case-insensitive; merging should use standard header-handling mechanisms in your framework/proxy.

## 5. Response Examples by Origin

Suppose an API permits https://shop.example and https://admin.example to read catalog data.

### 5.1. Request from shop

```http
GET /api/catalog HTTP/1.1
Host: api.example
Origin: https://shop.example
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://shop.example
Vary: Origin
Cache-Control: public, max-age=60

{"items":["book","pen"]}
```

### 5.2. Request from admin

```http
GET /api/catalog HTTP/1.1
Host: api.example
Origin: https://admin.example
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://admin.example
Vary: Origin
Cache-Control: public, max-age=60

{"items":["book","pen"]}
```

A cache can store two response variants by `Origin`. The body content in this example is identical, while the CORS headers differ.

### 5.3. Request from a Disallowed Origin

```http
GET /api/catalog HTTP/1.1
Host: api.example
Origin: https://unknown.example
```

The server can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Origin
Cache-Control: public, max-age=60

{"items":["book","pen"]}
```

Because ACAO is absent, the browser will not allow that origin's JavaScript to read the response. The server may also actively return an error per application policy, but **do not confuse the browser blocking reads with server-side authentication or authorization**.

`Vary` is still required because whether the response includes ACAO depends on `Origin`.

## 6. `Vary: Origin` and Shared Caches

In practice, responses may pass through multiple caching layers:

```mermaid
flowchart LR
    A["Browser A<br/>Origin A"] --> CDN["CDN / Shared cache"]
    B["Browser B<br/>Origin B"] --> CDN
    CDN --> RP["Reverse proxy"]
    RP --> API["API server<br/>Dynamic CORS"]
```

Layers can include:

- Browser HTTP cache.
- Application-managed Service Worker cache.
- Reverse proxy or API gateway.
- CDN edge cache.
- Hosting platform cache.

Each layer has its own rules and configuration. `Vary: Origin` is an HTTP signal for caches; a CDN may also have custom **cache key policies**.

### 6.1. When Caches Ignore `Vary`

If an API reflects valid Origins without declaring `Vary: Origin` on the response, a shared cache may reuse the wrong response variant.

Example:

1. First request from shop produces a response with shop's ACAO.
2. The CDN caches the response under the shared URL.
3. A request from admin reuses shop's response.
4. Admin's browser receives shop's ACAO and refuses to read the response.

The common symptom is **intermittent CORS errors depending on request order**: the first user works, the next fails, or errors appear depending on which edge node serves the cache.

This is usually a correctness and availability issue. In complex cache setups, if the body also depends on personal data or credentials yet cache keys fail to isolate the relevant dimensions, the impact can be worse and lead to data leakage. **`Vary: Origin` does not replace cache policies for personal data.**

### 6.2. Custom Cache Keys at the CDN

Some CDNs allow configuring custom cache keys, such as including only the URL and certain query parameters. If the CDN ignores the `Vary` header or omits `Origin` from the cache key under its policy, merely adding the header in the application may not be enough in that specific setup.

When deploying, verify:

- Does the CDN respect `Vary` from the origin server?
- Is any rule stripping or overwriting `Vary`?
- Does the cache key include `Origin` on endpoints that distinguish `Origin`?
- Is any cache rule ignoring cookies or authorization?
- Is any response transform dropping ACAO or `Vary`?
- Do edge caches and browser caches behave consistently?

Do not blindly include every request header in the cache key. Select only needed dimensions, control cardinality, and test cacheability.

### 6.3. `Vary` Can Increase Cache Variant Count

If an endpoint echoes responses for arbitrary Origins without restriction, caches can create numerous variants for the same URL.

This can:

- Lower cache hit ratios.
- Increase cache memory and storage consumption.
- Increase origin server hits.
- Create opportunities for cache fragmentation using many distinct `Origin` values.

A strict origin allowlist is both a security decision and a way to bound variant count. For truly public resources, consider using a fixed wildcard where appropriate instead of unnecessary origin reflection.

## 7. `Vary: Origin` Is Not Authentication or Authorization

This distinction is mandatory:

| Mechanism | Responsibility |
|---|---|
| `Access-Control-Allow-Origin` | Tells the browser which origin may read the response under CORS |
| `Vary: Origin` | Tells caches that response variants depend on the `Origin` request header |
| Authentication | Identifies the user/client |
| Authorization | Determines whether that identity may perform an action or read a resource |
| CSRF protection | Verifies that a state-changing request was sent in a valid context |
| `Cache-Control` | Governs whether, by whom, and for how long a response may be stored and reused |
| `SameSite` cookie | Controls cookie transmission in same-site/cross-site contexts |

An HTTP client such as curl or a backend service is not bound by browser CORS enforcement. It can send requests and read responses regardless of ACAO. Therefore, never use a CORS allowlist as the sole barrier for private data.

### 7.1. `Origin` Is Not User Identity

The `Origin` header states the request's source in applicable browser contexts. It does not prove:

- That a user is logged in.
- That the sender owns the account.
- That the request was not forged by a non-browser HTTP client.
- That the user is authorized to read or modify the resource.

The server must verify tokens/sessions and business permissions on every endpoint.

## 8. CORS with Credentials and Caching Personal Data

An API may allow a frontend to read data using a session cookie:

```js
const response = await fetch('https://api.example/account', {
  credentials: 'include',
});

const account = await response.json();
```

Corresponding response:

```http
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Credentials: true
Vary: Origin
```

This is a valid CORS configuration once the origin is allowlisted. However, you must also consider **whether the response content depends on the user**.

### 8.1. `Vary: Origin` Does Not Separate Users

Suppose two users log in from the same frontend origin:

- User A has session cookie A.
- User B has session cookie B.
- Both call the same `/account` URL.

Both requests carry the same `Origin` https://app.example, so `Vary: Origin` does not distinguish them.

If the response contains personal data, `Vary: Origin` alone is **insufficient**. Cache policies must prevent responses from being shared between users.

Typically, sensitive account/session responses should use:

```http
Cache-Control: private, no-store
Vary: Origin
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Credentials: true
```

`private` prevents shared caches from storing the response under HTTP semantics; `no-store` instructs caches not to store the response at all. Choose specific policies according to product requirements and platform caching capabilities.

### 8.2. Do Not Use `Vary: Cookie` as a Default Solution

One might think of using `Vary: Cookie` to separate responses by cookie, yet this usually generates huge numbers of variants, is hard to control, and is error-prone when caches/proxies handle cookies inconsistently.

For personalized responses, prefer `Cache-Control: private` or `no-store` depending on sensitivity. Do not try to cache user-specific data in shared caches simply by adding another `Vary` field.

### 8.3. `Cache-Control` and `Vary` Answer Different Questions

- **`Vary`:** which requests may reuse the same response variant?
- **`Cache-Control`:** may the response be stored, by whom, and for how long?

Public resource example:

```http
Cache-Control: public, max-age=300
Access-Control-Allow-Origin: https://app.example
Vary: Origin
```

Account data example:

```http
Cache-Control: private, no-store
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Credentials: true
Vary: Origin
```

No single set of headers fits every API. Classify responses by publicity, user dependency, and performance requirements.

## 9. CORS Errors, Error Responses, and `Vary`

An endpoint can return different status codes:

- 200 OK
- 401 Unauthorized
- 403 Forbidden
- 404 Not Found
- 429 Too Many Requests
- 500 Internal Server Error

If the frontend is permitted to read API errors to display messages, error responses also need matching CORS headers. If only 200 responses have ACAO while 401/403 omit it, the frontend may see only an opaque CORS error instead of reading the error status/body.

Example:

```http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example
Vary: Origin
Content-Type: application/json
Cache-Control: no-store

{"error":"authentication_required"}
```

When responses vary by `Origin`, `Vary: Origin` must be preserved across applicable status codes, not only success paths. Middleware and error handlers must ensure headers are not dropped.

### 9.1. Redirects and 304 Responses

- Redirect responses can carry CORS headers depending on request type and Fetch rules; inspect both intermediate and final responses.
- `304 Not Modified` is used in conditional caching. When a cache updates metadata from a 304, fields such as `Vary` must be handled consistently per HTTP caching rules.
- Do not assume a 304 response carries a body like a 200 response; the body is typically served from the stored cache entry.

When debugging, observe `Age`, `ETag`, `Cache-Control`, `Vary`, `Via`, or CDN-specific headers if present.

## 10. `Vary: Origin` and Preflight Cache

CORS involves two distinct caching behaviors that must be separated:

1. **HTTP response cache:** stores actual responses like `GET /catalog`, potentially using `Vary: Origin` to distinguish variants.
2. **CORS preflight cache:** the browser stores allowed methods/headers from preflights in its own mechanism, partly governed by `Access-Control-Max-Age`.

Example preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Key points to remember:

- `Access-Control-Max-Age` controls how long the browser may reuse preflight permission within browser limits.
- The preflight cache is not the regular HTTP cache for API responses.
- `Vary: Origin` on an actual response does not alter `Access-Control-Max-Age`.
- When shared caches/proxies may cache `OPTIONS` responses, distinguish `Origin`, requested method, and requested headers. Specific configuration must align with the platform's caching behavior.
- Browsers may enforce a lower preflight cache cap than the value suggested by the server.

Do not confuse "preflight was cached" with "GET response was cached." The two caches have different purposes and keys.

## 11. Implementation Example: Dynamic CORS Middleware and `Vary`

Below is Express-style pseudocode focusing on the principles. Helper names and header-appending mechanics may need adjustment per framework.

```js
const allowedOrigins = new Set([
  'https://app.example',
  'https://admin.example',
]);

function appendVary(res, fieldName) {
  const current = res.getHeader('Vary');

  if (current === '*') return;

  const fields = String(current || '')
    .split(',')
    .map((field) => field.trim())
    .filter(Boolean);

  const exists = fields.some(
    (field) => field.toLowerCase() === fieldName.toLowerCase()
  );

  if (!exists) fields.push(fieldName);

  res.setHeader('Vary', fields.join(', '));
}

function corsForApi(req, res, next) {
  const origin = req.headers.origin;

  // Endpoint policy depends on Origin.
  appendVary(res, 'Origin');

  if (typeof origin === 'string' && allowedOrigins.has(origin)) {
    res.setHeader('Access-Control-Allow-Origin', origin);
    res.setHeader('Access-Control-Allow-Credentials', 'true');
  }

  next();
}
```

In real systems:

- Middleware must execute before responses are sent, including error branches.
- Do not overwrite existing `Vary` values from compression or the framework.
- Do not emit duplicate ACAO headers.
- If the response contains user data, set an appropriate cache policy such as `private, no-store`.
- Enable credentials only if the application genuinely needs them and the cookie policy is designed accordingly.
- Handle `OPTIONS` preflight in appropriate middleware/routes; do not assume actual-response middleware alone suffices.

### 11.1. A Note on `Vary: *`

`Vary: *` indicates the response cannot be reused via normal request-header matching. If a response already has `Vary: *`, there is no need to append `Origin` to the list; `*` already has a broader meaning.

However, do not use `Vary: *` as a quick fix for broken CORS cache configuration. It usually defeats caching benefits and does not replace `Cache-Control`, a CORS allowlist, or personal-data controls.

## 12. Real-World Scenario: CDN Returning Intermittent CORS Errors

Suppose an API uses a dynamic allowlist with a CDN in front of the server.

Symptoms:

- Frontend A can occasionally read data.
- Frontend B intermittently encounters CORS errors.
- Failures vary by time or edge node.
- The API origin server always returns the right ACAO when tested directly.

One possible cause is the CDN caching responses by URL without separating `Origin`.

### Investigation Procedure

1. Open DevTools Network and record request `Origin`, response ACAO, `Vary`, `Age`, `Via`, and CDN cache headers.
2. Call the same URL sequentially from origin A and B.
3. Compare responses on cache cold vs cache hit.
4. Check whether the CDN configuration respects `Vary: Origin`.
5. Check for custom cache-key rules or response header transforms stripping `Vary`/ACAO.
6. Add or fix `Vary: Origin` on the origin response if the response varies by `Origin`.
7. Configure CDN cache keys to include `Origin` if the platform requires explicit configuration.
8. Purge stale response variants after updating the cache policy.
9. Re-test from all allowlisted origins and one disallowed origin.

### Comparison Example

| Call | Request Origin | Received ACAO | Browser Outcome |
|---|---|---|---|
| 1 | app-a.example | app-a.example | Readable |
| 2, cache serves wrong variant | app-b.example | app-a.example | Blocked by CORS |
| 3, proper cache key | app-b.example | app-b.example | Readable |
| 4 | unknown.example | No ACAO | Unreadable |

This is an example of a **variant selection bug**. Never assume every intermittent CORS error is caused by `Vary`: it can also stem from proxies, duplicate headers, redirects, credentials, browser caches, or other CDN settings.

## 13. Hands-On A — Observing `Vary: Origin` with Two Frontends

Perform this across two demo origins you control:

```text
Frontend A: http://localhost:3000
Frontend B: http://localhost:3001
API:        http://localhost:4000
```

These three URLs share a host but differ in port, making them distinct origins.

### Preparing the API

Create a `/catalog` endpoint returning JSON and selecting ACAO from an allowlist:

- Allowed Origin A: return ACAO as Origin A.
- Allowed Origin B: return ACAO as Origin B.
- Other origins: omit ACAO.
- All responses include `Vary: Origin`.

### Steps

1. Open frontend A, open DevTools Network, and call `/catalog`.
2. Record `Origin`, `Access-Control-Allow-Origin`, `Vary`, status, and body.
3. Open frontend B and call the same endpoint.
4. Verify ACAO changes by origin and `Vary` still contains `Origin`.
5. Test a third disallowed origin and confirm ACAO is absent.
6. If testing with a CDN/cache, run multiple calls and inspect `Age` or cache status.

### Expected Results

- Origin A and B receive matching response variants.
- Responses contain `Vary: Origin`.
- Origins outside the allowlist cannot read the response in JavaScript.
- The browser still performs the CORS check even without preflight when the request is simple.

## 14. Hands-On B — Testing Failure When Omitting `Vary`

Perform this only on your demo cache.

1. Temporarily omit `Vary: Origin` in the dynamic response.
2. Clear the cache.
3. Call the API from frontend A so the cache stores A's ACAO response.
4. Call the same URL from frontend B through the same cache.
5. Observe whether B receives A's response variant.
6. Restore `Vary: Origin`, purge the cache, and test again.

**Not every browser cache or CDN behaves identically when `Vary` is missing.** Results depend on cache-key configuration. The experiment aims to verify your system's specific caching layer.

## 15. Hands-On C — Distinguishing `Vary` from `Cache-Control`

Create two demo endpoints:

**Public endpoint:**

```http
Access-Control-Allow-Origin: https://app.example
Vary: Origin
Cache-Control: public, max-age=300
```

**Personalized endpoint:**

```http
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
```

Observations:

- The public endpoint can be cached according to the declared policy.
- The personalized endpoint should not be reused across users by a shared cache.
- `Vary: Origin` distinguishes origins; it does not distinguish user A from user B when both share the same Origin.
- `Cache-Control` governs storage and reuse; it does not replace a CORS allowlist.

## 16. Hands-On D — Inspecting Error Responses and Preflight

1. Create a demo endpoint returning 401 or 403.
2. Allow the frontend origin via ACAO and add `Vary`.
3. Call via Fetch to verify whether the frontend can read the error status/body.
4. Remove ACAO from the error-handler branch and compare the CORS error.
5. Make a `PUT` or JSON `POST` request to trigger preflight.
6. Inspect the `OPTIONS` response and `Access-Control-Max-Age`.
7. Distinguish the preflight response cached by the browser from the API response stored by the HTTP cache.

Never use real session info or production business endpoints in lab exercises.

## 17. Pre-Deployment Checklist

| Item | Question | Expectation |
|---|---|---|
| CORS allowlist | Is the full serialized origin verified? | Exact match on scheme/host/port |
| ACAO | Is there a single valid value per response? | One allowed origin, or wildcard for public data |
| Vary | Does ACAO vary by `Origin`? | `Vary: Origin` present if response depends on Origin |
| Vary merge | Does response already have `Accept-Encoding` or other fields? | Preserve existing fields |
| Invalid Origin | Is there arbitrary reflection? | Do not add ACAO for disallowed sources |
| `null` origin | Is it unconditionally allowed? | No |
| Credentials | Is wildcard combined with credentials? | No; use specific origin and ACAC `true` when needed |
| Personal data | Can shared caches store it? | `private`/`no-store` per sensitivity |
| CDN | Does it respect `Vary`/cache keys? | Test edge nodes and cache hits |
| Error responses | Do 401/403/500 branches have matching CORS headers? | Consistent with policy |
| Preflight | Is `Access-Control-Max-Age` confused with HTTP cache? | Distinguish the two caches |
| Server authorization | Does it rely on `Origin` to grant permissions? | No; independent authentication and authorization |

## 18. Self-Check Questions

**1.** Is `Vary` a response header or a request header?  
**Answer:** `Vary` is a response header; its value lists request headers that caches must inspect when selecting a response variant.

**2.** When a server reflects an `Origin` from an allowlist, why is `Vary: Origin` needed?  
**Answer:** Because ACAO varies with the request's `Origin`; caches need to separate response variants.

**3.** If an endpoint always returns wildcard ACAO for public resources, is `Vary: Origin` needed?  
**Answer:** Usually no, because the response does not depend on `Origin`.

**4.** What if an endpoint always returns one fixed ACAO for every request?  
**Answer:** `Vary: Origin` is not mandatory solely for CORS, since ACAO does not change with request `Origin`. The browser still only lets the matching origin read the response.

**5.** Does `Vary: Origin` grant permission to a non-allowlisted origin?  
**Answer:** No. `Vary` only controls cache variant selection; ACAO and the browser CORS check decide read permission.

**6.** Does `Vary: Origin` distinguish two users calling from the same frontend origin?  
**Answer:** No. Both share the same `Origin`. Personalized responses need dedicated cache policies such as `private`/`no-store`.

**7.** Why must `Vary: Accept-Encoding` be preserved when adding `Vary: Origin`?  
**Answer:** Because caches also need to distinguish compressed and uncompressed responses; overwriting `Vary` can serve the wrong content variant.

**8.** What can happen if a cache ignores `Vary`?  
**Answer:** It can return the wrong ACAO variant, causing intermittent CORS errors; if other personal data dimensions are also mis-cached, serious leakage risks can arise.

**9.** Does `Access-Control-Max-Age` replace `Vary: Origin`?  
**Answer:** No. It governs the browser's preflight cache; `Vary` pertains to HTTP response variant selection.

**10.** Should `Origin: null` be reflected for credentialed APIs?  
**Answer:** No. `null` can represent many different opaque origins and does not identify a trusted partner.

**11.** Does a CORS allowlist replace authentication/authorization?  
**Answer:** No. Non-browser clients are not bound by browser CORS enforcement; the server must still authenticate and authorize.

**12.** Do 401 responses need CORS headers?  
**Answer:** If the frontend is allowed to read error status/bodies, the 401 branch also needs matching CORS headers and consistent `Vary` when the response depends on `Origin`.

## Key Takeaways

**`Vary: Origin` connects dynamic CORS policies with HTTP caching.** When a server chooses `Access-Control-Allow-Origin` based on the request's `Origin`, the response must declare `Vary: Origin` so caches separate variants. If ACAO is static or a wildcard for public data and does not depend on `Origin`, `Vary: Origin` is generally unnecessary.

`Vary` does not grant CORS permission, authenticate users, or protect personal data. Combine an exact origin allowlist, preserve existing `Vary` fields, configure CDNs properly, use `Cache-Control: private, no-store` for sensitive responses where appropriate, distinguish preflight caches from HTTP caches, and verify both success and error responses. This is how you prevent cache-induced CORS errors and protect data when multiple applications share an API.
