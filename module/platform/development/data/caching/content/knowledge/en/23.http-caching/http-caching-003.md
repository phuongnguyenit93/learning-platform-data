# Controlling Cacheability and Freshness with Cache-Control

> **Chapter:** HTTP Caching  
> **Module:** DATA_CACHING  
> **Scope:** Understand and apply Cache-Control across browsers, proxies, CDNs, and Spring Boot origins to reduce latency and source load while controlling cacheability, response lifetime, freshness, privacy, invalidation, and cost.

## Learning Objectives

After this lesson, you will be able to:

1. Read and explain common `Cache-Control` directives: `public`, `private`, `no-cache`, `no-store`, `max-age`, `s-maxage`, `must-revalidate`, `immutable`, `stale-while-revalidate`, and `stale-if-error`.
2. Distinguish **cacheability**, **HTTP freshness**, **revalidation**, and **business freshness** measured from DB commit.
3. Understand the differing behaviors of browser caches, shared reverse proxies/CDNs, and internal caches like Caffeine/Redis.
4. Design HTTP caching for static assets, HTML, public APIs, personalized APIs, authorization data, and transactional decision data.
5. Combine `Cache-Control` with `ETag`/`Last-Modified`, conditional GET, and HTTP 304 to reduce payloads or avoid expensive processing.
6. Assess risks when responses with `Authorization`/`Cookie`/`Set-Cookie` are mis-cached, when `Vary` is missing, or when CDN cache keys mismatch.
7. Use Spring MVC/Spring Boot to set appropriate headers and test with curl, browser DevTools, reverse proxies, or CDNs.
8. Calculate TTLs, hit rates, request volumes, revalidation costs, stale windows, stampede risks, and invalidation/rollout plans.

## 1. Where Does Cache-Control Fit in DATA_CACHING?

A GET request can pass through multiple tiers, each with its own semantics:

```mermaid
flowchart LR
    U["Browser / Mobile HTTP client"] --> CDN["CDN / shared proxy"]
    CDN --> GW["Gateway / reverse proxy"]
    GW --> APP["Spring Boot origin"]
    APP --> L1["Caffeine L1"]
    L1 --> L2["Redis L2"]
    L2 --> DB["DB / upstream source"]
```

A response may be retained in the browser or CDN if HTTP policies permit. Inside Spring Boot, Caffeine or Redis may cache **objects/data** before building the HTTP response. These two cache groups do not share a single policy:

- `Cache-Control` governs how HTTP caches are allowed to **store, reuse, and revalidate responses**.
- `@Cacheable`, Caffeine TTL, and Redis EXPIRE govern caches inside the **application**.
- A fresh HTTP response does not mean Redis is fresh relative to the DB.
- An expired Redis entry does not make browsers immediately forget a still-fresh response.
- A DB UPDATE does not automatically purge all CDN/browser caches.

**Right mindset:** each tier has a time/version contract that must be designed and observed end-to-end.

## 2. HTTP Caching Answers Four Independent Questions

| Question | Example | Avoid confusion |
| --- | --- | --- |
| **May it be stored?** | Does the response have `private`, `public`, `no-store`? | Being storable does not mean currently fresh |
| **For how long without asking origin?** | `max-age=60`, `s-maxage=300` | HTTP TTL is not measured from DB commit |
| **What happens once no longer fresh?** | Send conditional request, get 304/200; may stale be served? | Stale does not automatically mean deleted |
| **Who may reuse it?** | Personal browser, shared CDN, other requests with the same cache key? | Personal data must never be shared because of a wrong header |

An HTTP cache can **store** a response yet **must revalidate before every reuse**. That is the classic case for `Cache-Control: no-cache`.

Conversely, `no-store` instructs caches not to store the response per directive scope; it is not a variant of "TTL equals 0."

## 3. What Is Cache-Control?

`Cache-Control` is an HTTP header containing directives applicable to **requests** or **responses**. A typical response might have:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=300
ETag: "product-list-v42"

{"products":[...]}
```

In this example:

- `public` explicitly states the response may be cached by shared caches unless other constraints forbid it.
- `max-age=60` allows the response to be considered fresh up to roughly 60 seconds of HTTP age when other conditions hold.
- `s-maxage=300` sets a **300-second freshness lifetime for shared caches**, overriding `max-age` at shared caches.
- `ETag` is a validator for querying origin when needed.
- Real responses may traverse multiple proxies and include `Date`, `Age`, `Vary`, `Via`, or CDN-specific headers.

**What it does NOT mean:** that the DB did not change for 300 seconds, or that the CDN is guaranteed to store this response. Cache keys, status codes, `Authorization`, server config, client behavior, and other policies still govern actual behavior.

## 4. Request Directives Differ from Response Directives

Two headers share the same name yet control different layers.

### Response from Origin

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
```

Origin declares the response may be stored/reused under certain conditions. Caching intermediaries must not ignore protocol-mandated directives; in practice, however, CDNs may have custom configurations or policy layers that must be checked.

### Request from Client

```http
GET /catalog HTTP/1.1
Host: shop.example.com
Cache-Control: no-cache
```

The client asks caches along the path **not to return a stored copy without successful revalidation**. This is not a request for origin to enable `no-store` on future responses.

Common request directives:

- `no-cache`: requires validation before using a stored response.
- `no-store`: instructs caches not to store the associated request/response.
- `max-age=N`: accepts cached responses only if age does not exceed N.
- `min-fresh=N`: wants a response that will remain fresh for at least N more seconds.
- `max-stale[=N]`: caller is willing to accept expired responses within limits (if other policies allow).
- `only-if-cached`: asks to look only in cache without contacting origin; may return 504 if unable to satisfy per semantics.

**Trap:** seeing `Cache-Control: no-cache` on a request in DevTools does not mean the server response had `no-store` or that the browser never stored a previous copy.

## 5. no-store: Do Not Store Responses in HTTP Caches

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
```

`no-store` instructs HTTP caches not to store the response per the standard. Suitable when sensitive content must not exist in standard HTTP caches:

- Personal account data.
- Sensitive authentication results.
- Current balances/limits if policy forbids storage.
- Responses containing private info, tokens, or sensitive transaction data.
- Responses where storing an old copy poses security or correctness hazards.

**Note, however:**

1. `no-store` does not prove copies are absent from logs, browser runtime memory, malicious extensions, or non-compliant systems.
2. It is neither encryption nor access control.
3. A new response header does not automatically purge **previously stored** copies in caches/CDNs.
4. It does not clear internal Caffeine/Redis entries.
5. It does not make the origin server faster; every request may have to pass through HTTP caches.

### Do Not Confuse no-store with private

`private` lets private browser caches store the response, whereas `no-store` instructs caches not to store it. When HTTP caching must be strictly avoided, use `no-store`; if browsers may store while shared caches must not, consider `private` with suitable TTL/validation.

## 6. no-cache: Storable, Yet Must Revalidate

```http
HTTP/1.1 200 OK
Cache-Control: no-cache
ETag: "product-42"
```

Despite the name "no-cache," the response **may still be stored**. The condition is that the cache must not reuse the stored response for a subsequent request without successful revalidation with origin per `no-cache` semantics.

Example:

```mermaid
sequenceDiagram
    participant B as Browser
    participant O as Origin / Spring Boot
    B->>O: GET /catalog
    O-->>B: 200, ETag "v42", Cache-Control: no-cache
    B->>O: GET /catalog, If-None-Match: "v42"
    O-->>B: 304 Not Modified (if unchanged)
    Note over B: Reuse stored body, update metadata
    B->>O: GET /catalog, If-None-Match: "v42"
    O-->>B: 200 body rev43 when content changed
```

**Benefit:** avoids retransmitting large bodies over the network when unchanged while still requiring origin confirmation.

**Cost:** every reuse still incurs a validation request/network RTT and may require a source revision lookup.

**Do not use `no-cache` for private data thinking "it doesn't store."** If data must not be stored in HTTP caches, use `no-store` rather than misreading the directive's name.

## 7. private and public: Which Cache Is Permitted to Store?

### private

```http
Cache-Control: private, max-age=60
```

Core meaning:

- Browser/private caches may store the response and treat it as fresh up to 60 seconds, if other conditions hold.
- Shared caches such as CDNs/proxies **must not store a `private` response** for shared reuse.

Suitable for personalized responses that policy permits browsers to retain short-term. For highly sensitive data, `no-store` is usually more appropriate.

### public

```http
Cache-Control: public, max-age=60
```

States the response may be cached by caches, including shared caches, within policy limits and protocol conditions.

**Risk:** putting `public` on a response whose content varies by `Authorization`/`Cookie` can cause one user to receive another user's data if cache keys/config do not isolate them.

Never assume a `GET` endpoint is inherently public. "Public" is a **data classification and reusability property**, not a knob to increase hit rates.

## 8. max-age: Acceptable HTTP Age

```http
Cache-Control: public, max-age=120
```

`max-age=120` expresses a **120-second** freshness lifetime, not 120 ms or a Unix timestamp.

A response cached upon receipt does not necessarily start at "age 0." If it passed through an upstream cache, `Age` and `Date` values may show the response was served earlier.

### Simple Example

```text
Origin returns response at t=00s, max-age=120.
Browser receives directly at t≈00s, Age≈0.
t=80s: entry is typically still fresh.
t=121s: entry is stale per freshness lifetime,
        must validate or serve stale if policy permits.
```

*HTTP* freshness is computed from response age. If the DB commits a new revision right after the response is issued, that response may still be treated as fresh until the 120 seconds expire.

### max-age=0

```http
Cache-Control: max-age=0
```

This does not command "do not store." The response has a freshness lifetime of 0; to reuse it as a cached response, the cache normally must validate, absent policy-allowed exceptions.

Compared with `no-cache`:

- `no-cache` mandates **revalidation before every reuse**.
- `max-age=0` makes the response immediately stale, though not strictly identical to `no-cache` in every situation.

If your primary goal is forbidding reuse without confirmation, use `no-cache` explicitly rather than expecting every cache to treat `max-age=0` like `no-store`.

## 9. s-maxage: Policy Dedicated to Shared Caches

A response can specify different TTLs for browsers and CDNs:

```http
Cache-Control: public, max-age=30, s-maxage=300
```

Interpretation:

- Browser/private caches use a 30-second freshness lifetime.
- Shared caches may use `s-maxage=300` as a 300-second freshness lifetime instead of `max-age`, if caching is permitted and the cache is compliant.
- `s-maxage` can affect revalidation requirements on shared caches when stale and should not be treated merely as an alias for browser TTL.

**Do not infer backward:** `s-maxage=300` does not mean browsers wait 300 seconds, nor that Redis L2 has a 300-second TTL.

### When Does This Make Sense?

For instance, a public catalog page that changes infrequently and can remain stale longer at the CDN than in the browser per display contract.

### When Is It Dangerous?

If updates must appear globally within 10 seconds yet you set `s-maxage=300`, that 10-second freshness requirement cannot rely on that TTL. You need CDN purges/versioned URLs, path classification, or appropriate validation.

**Security trap:** `s-maxage` is one of the directives that can permit a shared cache to reuse responses to requests containing `Authorization` under protocol rules. Never add it to personalized resources without controlling authorization and cache keys.

## 10. must-revalidate, proxy-revalidate, and Stale Boundaries

```http
Cache-Control: public, max-age=60, must-revalidate
```

`must-revalidate` requires caches **not to use a stale response** without successful revalidation, even if the origin is unreachable under standard semantics. This is particularly important when expired data must never be served.

`proxy-revalidate` has a similar meaning for **shared caches**, without applying to private caches like `must-revalidate`. In many cases involving `s-maxage`, shared-cache revalidation is already implied by the standard; avoid stacking endless directives just to be "stricter."

If the origin suffers an outage after TTL:

- With `must-revalidate`, caches must not serve stale merely to respond quickly in violation of the directive.
- With other freshness extensions, evaluate precedence and actual CDN behavior; do not assume `stale-if-error` always has authority to override `must-revalidate`.
- Transactional decision data must never use stale fallbacks contrary to contract, even if headers do not forbid it.

**Important:** `must-revalidate` does not require revalidating while the response is still fresh; if validation is needed on every reuse, use `no-cache`.

## 11. Age, Date, and Expires: Response Age vs. Receipt Time

Beyond `Cache-Control`, HTTP includes these headers:

```http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 03:00:00 GMT
Age: 90
Cache-Control: public, max-age=300
Expires: Sat, 05 Dec 2026 03:05:00 GMT
```

In an idealized example, `Age: 90` indicates the response is already roughly 90 seconds old as calculated by the forwarding cache. With `max-age=300`, remaining freshness is close to 210 seconds, before accounting for delays and exact age calculation.

Principles:

- `Date` is the response origination timestamp and participates in age calculation.
- `Age` lets intermediaries report response age when serving from cache.
- `Expires` is an absolute timestamp acting as freshness lifetime in certain cases.
- `Cache-Control: max-age` generally takes precedence over `Expires` when both are validly provided.
- Network delay, apparent age, and resident time must be accounted for per the HTTP caching algorithm; do not just compute `Date.now - Date` if implementing an HTTP cache.
- `Age` does not indicate source DB revision or time since DB commit.

**Do not emit `Expires` with a misconfigured server clock** and expect clients/CDNs to be unaffected. For relative TTLs, `max-age` is generally easier to apply.

## 12. Revalidation with ETag and If-None-Match

An ETag is a validator attached by the origin to a representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "catalog-rev-42"
Cache-Control: no-cache

{"revision":42,"items":[...]}
```

Next read:

```http
GET /api/catalog HTTP/1.1
Host: shop.example.com
If-None-Match: "catalog-rev-42"
```

If the corresponding representation has not changed, the origin can return:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-rev-42"
Cache-Control: no-cache
```

The cache uses the stored body along with updated metadata from the validation response.

### Points You Must Not Misinterpret

1. `304` generally **contains no new representation body**; it is not a `200` with an empty body.
2. If no stored body exists and only `304` is received, the client lacks a full representation to display; conditional request lifecycles must be handled properly.
3. The ETag must match the **actual representation**. JSON payloads differing in fields, locale, or authorization must not share an ETag merely because the product ID matches.
4. Weak ETags like `W/"rev42"` serve semantic equivalence in validation; strong ETags are required for certain byte-level operations like ranges.
5. Do not equate ETag with **source revision** by default. An ETag may be a representation hash, compression variant, content version, or opaque token.
6. If content changes without the ETag changing, caches can wrongly trust `304`. Verify ETag generation and every data dependency.
7. Even without a CDN/browser cache, ETags can support conditional requests, though they do not automatically make DB queries free.

### When Does ETag Actually Reduce Load?

- If checking revision at origin is very cheap while building/transmitting the body is expensive, `304` saves serialization/network.
- If computing the ETag requires rendering the entire DB response every time, it cuts payload size yet may **not reduce DB load**.
- If a CDN coalesces validation by hitting origin once for multiple clients, it can reduce upstream bandwidth depending on the CDN.

## 13. Last-Modified and If-Modified-Since

Alongside ETag:

```http
HTTP/1.1 200 OK
Last-Modified: Fri, 04 Dec 2026 09:00:00 GMT
Cache-Control: no-cache
```

Client can send:

```http
GET /assets/config.json HTTP/1.1
If-Modified-Since: Fri, 04 Dec 2026 09:00:00 GMT
```

If the representation has not changed since that timestamp, origin can return `304`.

### Limitations of Last-Modified

- HTTP-dates have one-second resolution; multiple changes within the same second can be missed if the timestamp is too coarse.
- Clock skew and timestamps sourced from application hosts rather than the data source can break validation.
- It does not fully encode variations by locale or authorization.
- For versioned content, ETag is usually a more convenient validator.

When a request contains both `If-None-Match` and `If-Modified-Since`, `If-None-Match` takes precedence in conditional request evaluation under HTTP semantics. Do not mix conflicting validators and invent non-standard precedence.

## 14. Fresh, Stale, Validated, and Invalidated Do Not Mean the Same Thing

```mermaid
flowchart TD
    A["Origin emits HTTP response"] --> B["Cache stores response if permitted"]
    B --> C{"HTTP age <= freshness lifetime?"}
    C -- "Yes" --> D["FRESH: reusable if policy permits"]
    C -- "No" --> E["STALE: requires revalidation or valid exception"]
    E --> F{"Origin returns?"}
    F -- "304" --> G["Use old body + update metadata"]
    F -- "200" --> H["Replace body with new representation"]
    F -- "Error/unreachable" --> I["Stale extension only if permitted"]
    D --> J["Response to user"]
    G --> J
    H --> J
    I --> J
```

**Fresh** refers to HTTP response age. **Validated** means the origin checked the validator during a revalidation attempt. **Stale** means the response exceeded its freshness lifetime. **Invalidated/purged** means the mapping was removed or barred from use by an explicit operation.

Business data freshness is a separate axis: a fresh HTTP response can still carry an old source revision because the origin read a lagging Redis L2 or because a DB invalidation event has not arrived yet.

### Example from a DB Commit

```text
t=0  CDN receives product revision 10 response, max-age=300.
t=10 DB COMMITs product revision 11.
t=20 Browser GET; CDN returns revision 10 as a fresh hit.
t=300 HTTP freshness nears expiry; CDN may revalidate.
```

If business rules require changes to appear within 30 seconds, `max-age=300` is insufficient without purges, versioning, or another contract.

## 15. stale-while-revalidate: Serving Stale While Refreshing in the Background

The extension directive `stale-while-revalidate=N` allows an HTTP cache holding a stored response, within a bounded window **after freshness expires**, to serve the stale copy while attempting asynchronous revalidation.

Example for public content that tolerates staleness:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
ETag: "catalog-v42"
```

Conceptual timeline:

```text
t=0       Cache receives response.
t=0..60   Response is fresh.
t=60..90  Within SWR window:
          Cache can return old body fast and trigger background validation.
          If 304: update metadata and keep body.
          If 200: swap in new body.
t>90      Can no longer rely solely on stale-while-revalidate
          to keep serving stale.
```

**Important warnings:**

- SWR is a **permitted mechanism**, not a guarantee that every browser/CDN always performs background refreshes.
- If traffic is idle, nothing guarantees a refresh happens right at second 60.
- Some caches ignore, do not support, or cap the directive via config.
- If the response has `no-cache` or policies forbidding stale reuse, do not assume SWR lets you skip mandatory validation.
- The 30-second window follows freshness lifetime in this illustrative model; it does not mean "add 30 seconds to DB TTL."
- If origin itself is stale relative to the DB, SWR may keep preserving **an already outdated data source**.

### Distinguishing Caffeine refreshAfterWrite

Caffeine `refreshAfterWrite` is an in-process loading cache policy; SWR is HTTP response semantics in HTTP caches. Both provide "return existing value, refresh in background," yet they do not synchronize TTLs or loaders with each other.

## 16. stale-if-error: Fallback When Origin Fails

`stale-if-error=N` allows a cache within a bounded window to serve a stale response instead of an error when encountering eligible origin errors per HTTP semantics/cache support.

```http
Cache-Control: public, max-age=60, stale-if-error=120
```

An idealized example:

```text
t=0     Public response stored.
t=60    Freshness ends.
t=80    Origin returns 503. Cache can use stale response if
        policy permits and still within stale-if-error window.
t=181   Past max-age + stale-if-error under assumed age calculation;
        cache can no longer rely on this directive to return stale.
```

Conditions:

1. Applies only to a response **previously validly cached**.
2. Requires an origin error recognized by the cache under semantics.
3. Does not mean the cache may serve stale indefinitely during origin outages.
4. Does not replace application retry budgets or circuit breakers.
5. Must not be used for data where staleness compromises safety, access control, or transactions.
6. Test whether the specific CDN supports the directive, how it calculates `Age`, and precedence.

**Do not combine `must-revalidate` with stale extensions assuming they complement each other.** A strict revalidation-on-stale directive can forbid stale reuse; choose a consistent policy and test the provider.

### Classify Data Before Enabling

| Data | Can SWR/SIE fit? | Conditions |
| --- | --- | --- |
| Public catalog | Possibly | Stale limits, update source, purge |
| Marketing pages | Possibly | Delayed content acceptable |
| Images/versioned assets | Usually no need for SWR if URL is immutable | Use long max-age + immutable |
| Access permissions | Usually no | Never authorize based on stale state |
| Checkout pricing | Should not be used as final decision | Verify authoritative transactional price |
| Sessions/tokens | No | `no-store` header / authoritative source |

## 17. immutable and Fingerprinted URLs

A static asset such as:

```text
/assets/app.62b19e8a.js
/assets/site.82d7c3f1.css
/images/banner.1f2e9a.webp
```

can be generated by **content hash**. When content changes, the filename/URL changes too. Thus you can use:

```http
Cache-Control: public, max-age=31536000, immutable
```

`immutable` is a hint/cache extension indicating the representation will not change during its freshness lifetime; supporting clients can avoid redundant revalidations while fresh, even on certain reloads.

**Vital condition:** the URL must genuinely be immutable. If you overwrite `app.62b19e8a.js` with different content, clients holding the old copy for a long time may not fetch the new version.

### Deployment Strategy

1. Build and emit assets with new hashes.
2. Upload versioned assets first.
3. Deploy the HTML manifest referencing the new URLs.
4. Retain old URLs during rollback windows and while older clients still run.
5. Clean up old assets per retention policy—never delete immediately upon deploy.
6. Attach `no-cache` or short TTL to the HTML shell/manifest that must pick up new URLs.

**Never apply `immutable` to `/api/product/17` or `/index.html` if content at that same URL changes regularly.**

## 18. Vary: Same URL, Multiple Representations

HTTP cache keys typically rely on URL/method alongside other policy factors. When a response varies by a **request header**, the origin must declare `Vary` appropriately.

Example:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Vary: Accept-Language
Content-Language: vi
```

Request:

```http
GET /public/articles/17 HTTP/1.1
Accept-Language: vi
```

Must not serve the Vietnamese representation to this subsequent request:

```http
GET /public/articles/17 HTTP/1.1
Accept-Language: en
```

if the response actually varies by `Accept-Language`.

### Common Vary Headers

| Header in Vary | Used when | Caution |
| --- | --- | --- |
| `Accept-Encoding` | Compressed vs. uncompressed responses | Cache/ETag must handle variants |
| `Accept-Language` | Representation translated per request | Normalize languages to prevent variant explosion |
| `Origin` | CORS response reflects Origin from allowlist | Must align with `Access-Control-Allow-Origin` |
| `Accept` | JSON/HTML/content negotiation | Can generate many variants |
| `Cookie` | Response varies by Cookie | Extremely easy to explode cache keys; for private data, use `private/no-store` |
| `Authorization` | Response depends on auth credentials | Never rely on Vary alone as a shared-cache security strategy |

**Vary is not itself access control.** A shared cache configured to ignore `Vary`, use custom cache keys, or mis-normalize headers can still serve the wrong copy. Personalized data should use `private`/`no-store` and explicit security checks.

### Vary: *

`Vary: *` indicates that the cache cannot determine a matching response using named request headers; compliant caches cannot select the stored response for reuse via normal matching. It is not a universal replacement for `no-store`.

## 19. Authorization, Cookie, Set-Cookie: High-Risk Zone

### Authorization

A request:

```http
GET /api/me HTTP/1.1
Authorization: Bearer example-token
```

must not be marked public-cacheable just because its status is 200. Under HTTP shared-cache rules, responses to requests with `Authorization` face specific restrictions; certain **explicit response directives** such as `public`, `s-maxage`, or `must-revalidate` can create exceptions allowing shared-cache reuse if standard conditions hold. Therefore, never treat the presence of `Authorization` as an **absolute guarantee** that the CDN will not store it.

For account data:

```http
Cache-Control: no-store
```

is the clearer choice, paired with CDN/routing controls.

### Cookie

HTTP Cookies can make responses personalized. **Having `Cookie` in the request does not automatically force every shared cache not to store the response.** Some CDNs bypass caching by default when cookies exist, yet that is provider/config behavior, not a protocol guarantee across all deployments.

### Set-Cookie

A response containing `Set-Cookie` is also **not automatically shielded from all shared caching solely by that header**. Depending on policy and CDN config, the response can still be stored without proper restrictive directives.

**Dangerous bad example:**

```http
HTTP/1.1 200 OK
Cache-Control: public, s-maxage=300
Set-Cookie: session=...
Content-Type: application/json

{"name":"User A","role":"admin"}
```

If a shared cache stores this response and serves it to another user, session/data leakage is possible. Do not attempt to fix this merely by adding `Vary: Cookie` when sharing is prohibited; set `no-store` or `private` appropriately and audit the entire CDN config.

## 20. Cases Where "No Cache-Control" Can Still Be Cached

Another misconception:

> Without returning Cache-Control, browsers/CDNs definitely will not store it.

False. HTTP caches can use **explicit freshness** from other headers or **heuristic freshness** when responses qualify by status/semantics. Some response types, including certain `404`s, can be heuristically cached where eligible.

For example, `GET /api/items/new-id` returns 404 because the item does not exist yet. Without caching controls, a cached 404 can cause users to keep seeing NOT_FOUND even after the item is created.

### API Lessons

- For sensitive endpoints, emit explicit directives, typically `no-store`.
- For public cacheable data, set deliberate TTLs and validators.
- For negative responses, define TTLs and invalidation on CREATE/RESTORE.
- For responses varying by query/headers, configure exact keys/`Vary`.
- Never turn a 404 caused by DB timeout or permission error into an accidental negative cache.

**Never skip 3xx/4xx/5xx** during caching reviews. Caching behavior depends on status code, request method, explicit cache directives, and standard rules.

## 21. Methods and Status Codes: Do Not Cache Every Response Blindly

GET and HEAD are where HTTP caching is most common. Some responses to other methods/statuses may be cacheable under specific HTTP semantic conditions, yet never automatically cache POST/PUT/DELETE or side-effecting responses under GET assumptions.

| Response | Reasonable starting policy | Notes |
| --- | --- | --- |
| GET static hashed asset 200 | `public, max-age=31536000, immutable` | Immutable URL |
| GET HTML shell 200 | `no-cache` + validator | Must pick up new asset URLs |
| GET public catalog 200 | `public` + controlled short/CDN TTL | Invalidate when source changes |
| GET user profile 200 | `no-store` or `private` per policy | Never `public` |
| GET item not found 404 | Explicit directive, short negative TTL if appropriate | CREATE/RESTORE |
| HTTP 304 | Metadata for conditional validation | No new representation body |
| Redirect 301/308 | Cacheable under semantics | Plan URL migrations/TTLs when changing URLs |
| Temporary error 500/503 | Never turn temporary errors into cached business data | Consider `stale-if-error` where domain-appropriate |

**Never define a global filter like "every 200 is public, every 404 caches for 1 hour"** in a system with multi-tenancy, authentication, and mutable data.

## 22. no-transform and Representation Mutation Risks

```http
Cache-Control: public, max-age=300, no-transform
```

`no-transform` tells intermediaries not to transform the payload representation in ways prohibited by the directive, such as image transcoding or content optimizations covered by the protocol definition.

Useful when:

- Byte representation must stay intact.
- Application-level signatures/hashes depend on exact bytes.
- Data formats forbid proxy modification.
- Altering content encoding/format breaks validators/ETags.

It does not prevent an origin server itself from generating multiple representations via content negotiation; controlling variants still requires proper `Vary` and ETags.

**Do not add `no-transform` blindly** if you intentionally want the CDN to optimize images or apply appropriate compression. Weigh bandwidth/CPU trade-offs against correctness.

## 23. Cache-Control Alongside CDN-Specific Policies

Some CDNs/reverse proxies offer custom policies such as:

- CDN edge TTL overrides.
- Caching by query/headers/cookies.
- Route-based bypass/force-cache.
- Purge by URL/tag/surrogate key.
- Origin shield/collapsed forwarding.
- Provider-implemented stale-while-revalidate / stale-on-error.
- CDN-targeted headers like `CDN-Cache-Control` or `Surrogate-Control` on supporting systems.

Example targeting a CDN that understands `CDN-Cache-Control`:

```http
Cache-Control: public, max-age=30
CDN-Cache-Control: public, max-age=300
```

Verify whether your specific CDN/proxy recognizes this header, which cache tier it applies to, and its precedence relative to `Cache-Control`/custom rules. **Never claim every CDN will use 300 seconds** merely because origin emitted the header.

### Source Freshness Constraints

If product updates must appear across all clients within 30 seconds, a 300-second CDN edge TTL is safe only with reliable purging/versioning and measured read paths, or when business contracts allow 300 seconds of staleness. An edge override rule can silently break a policy carefully reviewed in Spring Boot.

## 24. CDN Cache Keys Do Not Necessarily Match Redis Keys

A URL:

```text
https://shop.example.com/products?tenant=t42&locale=vi&sort=price
```

may be configured in the CDN to:

- Ignore all query parameters.
- Include only selected query parameters.
- Normalize query parameter ordering.
- Differentiate or ignore specific headers.
- Bypass cache when `Cookie` is present.
- Normalize request paths/trailing slashes.

If the origin returns different results based on `tenant`/`locale`/`sort`, omitting any of those inputs from the CDN cache key can return wrong responses—or leak data.

**End-to-end key design:**

| Tier | Logical key | What to check |
| --- | --- | --- |
| Browser cache | URL + `Vary` matching, policy | Locale/content negotiation |
| CDN | Custom normalized URL/header key | Tenant, query, auth, edge rules |
| Spring Cache | Cache region + SpEL key | Tenant, locale, permissions |
| Redis | Service/schema/region/key prefix | Collisions, serialization/version, TTL |
| DB | Source identity/revision | Row/transaction consistency |

All keys must include every dimension that genuinely affects the response. Yet putting user-specific inputs into a shared key **does not automatically make private data safe to share**; access control must still be evaluated independently.

## 25. Sample Policy Designs for Four Content Types

### A. Fingerprinted Static Assets

```http
Cache-Control: public, max-age=31536000, immutable
```

Condition: URL changes when bytes change; deploys/rollbacks retain old files long enough.

### B. Mutable HTML Shell

```http
Cache-Control: no-cache
ETag: "index-build-451"
```

Browsers may store yet revalidate; `304` when build has not changed. If containing sensitive user data, switch to `no-store`/`private` as appropriate.

### C. Public Catalog API

```http
Cache-Control: public, max-age=20, s-maxage=90, stale-while-revalidate=15
ETag: "catalog-v128-vi"
Vary: Accept-Language, Accept-Encoding
```

Use only if the catalog is genuinely non-personalized, keys/variants are exact, and business tolerates the stale window; if updates must reflect faster, add CDN purge/revalidation.

### D. User Account API

```http
Cache-Control: no-store
```

Do not rely on CDN `Vary`/cookies to protect personal responses. If browser caching is chosen for performance, document clear privacy/security criteria and pick `private`/validation rather than defaulting to `public`.

### E. Payment Decisions

```http
Cache-Control: no-store
```

The header prevents standard HTTP caching, yet the server must still verify price, limits, promotions, authorization, and DB transactions from the authoritative source. **`no-store` does not create ACID.**

## 26. Interaction Between HTTP Cache-Control and Caffeine/Redis

Suppose:

```text
CDN: s-maxage=120
Spring Redis L2: expireAfterWrite equivalent TTL 30s
Caffeine L1: TTL 10s
DB: product changes in real time
```

Requests can stop at the CDN for 120 seconds, so Caffeine/Redis expiring at 10/30 seconds **does not make the CDN refresh automatically**. Conversely, when the CDN expires, the origin might read a Redis L2 entry just refilled from a lagging source read replica.

Ask three questions:

1. What is the maximum HTTP freshness at the edge/browser?
2. How quickly does a source revision propagate to each tier upon DB commit?
3. If an invalidation event is lost or a stale loader publishes an old copy, what reconciliation/version guard exists?

**Do not mechanically add/subtract TTLs** and claim a strict absolute staleness bound. Freshness from DB commit depends on publication/invalidation lag, replication lag, tier count, retries, every refill path, and error policies.

## 27. CDN Purge and Versioned URLs: Avoiding Waiting for TTL on Updates

A system needing to push public content updates to the CDN quickly can use:

- **Versioned URLs:** change the URL when the representation changes; ideal for static assets.
- **Purge/invalidate by URL:** instruct the CDN to drop matching cached responses.
- **Purge by cache tags/surrogate keys:** when provider-supported, ideal when one change affects many URLs.
- **Soft purge/SWR:** CDN-dependent; may serve stale while refreshing if business-approved.
- **Short TTL:** reduces worst-case staleness simply, at the cost of more validation/origin traffic.

### Source Race Example

```text
t0 DB COMMIT rev21.
t1 Purge CDN /product/17.
t2 CDN requests origin to refill.
t3 Origin Redis L2 still holds rev20 (event hasn't arrived).
t4 CDN re-caches rev20 with s-maxage=300.
```

Purge **alone** does not guarantee the CDN fetches the new value. You need DB → origin cache publication/invalidation ordering, source revision guards, or authoritative source reads on post-update refills.

### Do Not Flush the Entire Cache

A global purge can send thousands of edge locations simultaneously to origin, Redis, and DB, causing a cache avalanche. Define blast radius and warm-up/traffic-ramping plans within source load budgets.

## 28. Vary Cannot Fix an Improperly Cached Auth Mechanism

A team proposes:

```http
Cache-Control: public, s-maxage=300
Vary: Authorization, Cookie
```

for `GET /api/me`, believing each user gets an isolated variant.

Problems:

- Cache keys keyed by auth headers/cookies can grow huge and retain tokens/PII.
- CDN/custom `Vary` normalization may not behave as the team assumes.
- Some proxies strip or customize `Authorization`/`Cookie`.
- Credential rotation and logout do not automatically purge all variants.
- Access permissions change while the response remains HTTP-fresh.
- A single variant-sharing bug causes a severe data leak.

**Safer approach:** personalized/authorization-sensitive responses use `private` or `no-store` per data classification; cache only clearly defined truly public projections.

A public endpoint may require login at a network gateway while returning identical responses to all users. In that case, shared caching can be designed conditionally—requiring verification of response independence, `Authorization` handling, `Cache-Control`, and specific CDN rules; never blindly turn on `public` across all authenticated endpoints.

## 29. HTTP Caching and Cache Poisoning

Cache poisoning occurs when a cache stores a representation based on an input inadequately represented in the cache key, then serves that representation to other requests.

Examples:

- Origin uses `X-Forwarded-Host` to generate absolute links.
- CDN omits that header from the cache key.
- A crafted request produces a malicious redirect/link.
- The shared cache retains and serves it to other users.

Or:

- Origin reads query `locale=vi` to return Vietnamese.
- CDN is configured to strip query parameters.
- Edge cache hits return the wrong language.

### Prevention Measures

1. Normalize URLs/queries before caching.
2. Allowlist trusted forwarding headers; never trust client-supplied ones.
3. Ensure the cache key includes every input that alters public representations.
4. Never shared-cache user-specific data.
5. Never use wildcard caching on endpoints reflecting untrusted input.
6. Test with two different users/tenants/cookies/headers.
7. Monitor CDN `HIT/MISS` and cache-key debugging without leaking secrets.
8. Audit `Vary` response headers and CDN configuration after every routing change.

**Cache poisoning severity is not mitigated by a short TTL.** Even a few seconds can impact huge volumes of requests on a hot path.

## 30. Spring Boot: Setting Cache-Control for a Public API

Example Spring MVC endpoint reading a public catalog with an explicit cache policy:

```java
import java.time.Duration;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

@RestController
public class PublicCatalogController {
    private final CatalogService catalog;

    public PublicCatalogController(CatalogService catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/public/catalog/{id}")
    public ResponseEntity<ProductView> get(
            @PathVariable String id,
            @RequestHeader(value = "Accept-Language", required = false)
            String acceptLanguage,
            WebRequest webRequest) {

        String locale = normalizeLocale(acceptLanguage);
        ProductView view = catalog.loadPublicView(id, locale);

        // ETag must uniquely identify the actual representation.
        String etag = "\"catalog-" + locale + "-"
            + view.revision() + "-schema2\"";

        CacheControl policy = CacheControl
            .maxAge(Duration.ofSeconds(45))
            .cachePublic();

        if (webRequest.checkNotModified(etag)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                .cacheControl(policy)
                .eTag(etag)
                .varyBy("Accept-Language")
                .build();
        }

        return ResponseEntity.ok()
            .cacheControl(policy)
            .eTag(etag)
            .varyBy("Accept-Language")
            .body(view);
    }

    private String normalizeLocale(String header) {
        return (header != null && header.startsWith("en"))
            ? "en" : "vi";
    }
}
```

`CatalogService` and `ProductView` are hypothetical application types. The naive language normalization is strictly illustrative; production must implement content negotiation matching supported locales and cache keys.

**Test on your actual Spring Framework version** how `WebRequest.checkNotModified` interacts with `ResponseEntity`/headers, especially when filters or security middleware write response headers.

### Why Is This Not Complete Origin Optimization Yet?

In the code above, `catalog.loadPublicView` executes **before** checking the ETag. Thus even when origin returns 304, the request may still pay DB read / DTO rendering costs.

A more optimal design:

1. Fetch a cheap revision/representation validator from an authoritative cache/source.
2. Evaluate conditional headers.
3. If Not Modified, return 304 without building the full body.
4. If modified, build the body and return 200.
5. Never use an overly stale revision to return a false 304 for a changed response.
6. The revision token must incorporate dependencies affecting output such as locale, pricing scope, or projection schema.

**The benefit of 304 depends on where validator checking sits, not merely the presence of an ETag header.**

## 31. Spring Boot: Sensitive Responses Must Set no-store

A personal profile API:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class AccountController {
    private final AccountService accounts;

    public AccountController(AccountService accounts) {
        this.accounts = accounts;
    }

    @GetMapping("/api/me")
    public ResponseEntity<AccountView> me() {
        AccountView profile = accounts.currentAuthenticatedProfile();
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(profile);
    }
}
```

The account must still be properly authenticated/authorized; `no-store` only governs HTTP cache reuse.

### Spring Security and Security Headers

Spring Security often supplies conservative default cache-control headers for responses within its security configuration scope when the application has not written cache headers. However:

- Applicability and override behavior depend on Spring Security version/config.
- A public endpoint with an explicit cache header may be configured differently.
- Global security filters can override or append headers, causing conflicts.
- Never disable protective defaults across **all endpoints** just so a CDN can cache one public route.
- Always inspect **responses after the entire filter chain/reverse proxy**, not just controller code.

Tests must confirm `/api/me` is never shared-cached, while `/public/catalog/...` is public-cached only when genuinely non-personalized.

## 32. Separate HTTP Cache Policies by Route, Not Across All GETs

A clear strategy:

| Route | Response data | Response Cache-Control |
| --- | --- | --- |
| `/assets/app.a1b2.js` | Versioned immutable bytes | `public, max-age=31536000, immutable` |
| `/index.html` | Shell referencing new assets | `no-cache` + ETag |
| `/public/catalog` | Public catalog | `public, max-age=30, s-maxage=90` |
| `/api/me` | User data | `no-store` |
| `/api/orders/{id}` | Personal order status | `no-store` or `private` per approved policy |
| `/api/checkout/quote` | Authoritative or expiring price | `no-store`, authoritative source |
| `/public/feature-flags/v17` | Versioned public projection | Long TTL possible if content is immutable |

Not every endpoint needs a separate Spring controller to configure this; a filter/interceptor or gateway can apply headers by route allowlist. Still, avoid overwriting explicit policies from sensitive endpoints and verify filter ordering.

### Do Not Forget Error Responses

A `404` or `500` can pass through an error controller/filter and receive headers different from the happy path. Check `200`, `304`, `404`, `500`/`503`, redirects, and auth error responses where relevant.

**A public GET route can still leak private data in debug errors or redirects**, so security reviews must cover every branch.

## 33. Testing with curl: Observe Headers While Understanding Limits

Hypothetical origin examples:

```bash
curl -sS -D - -o /dev/null \
  "https://shop.example.com/public/catalog/17"

curl -sS -D - -o /dev/null \
  -H 'If-None-Match: "catalog-vi-42-schema2"' \
  "https://shop.example.com/public/catalog/17"
```

Expected outcomes depending on state:

- First request returns `200`, `Cache-Control`, `ETag`, `Vary` appropriately.
- Conditional request with matching representation ETag can return `304 Not Modified`.
- If representation changed, origin/CDN must return `200` and new ETag/body.
- Inspect other headers like `Age` and CDN-specific hit indicators if present.
- Verify final status/headers through the gateway/CDN, not just localhost.

**Very important:** `curl` by default **is not a browser HTTP cache** and does not retain cached representations across invocations in this example. Running `curl` GET twice does not prove a browser cache hit. It helps observe origin/CDN responses, conditional requests, and emitted headers.

### Testing Request no-cache

```bash
curl -sS -D - -o /dev/null \
  -H 'Cache-Control: no-cache' \
  "https://shop.example.com/public/catalog/17"
```

This request instructs caches along the path to validate before reusing a cached response, yet does not force origin to return `Cache-Control: no-store`.

### Testing Private Endpoints

```bash
curl -sS -D - -o /dev/null \
  -H 'Authorization: Bearer TEST_TOKEN' \
  "https://shop.example.com/api/me"
```

Never put real tokens into terminal history, CI logs, or documentation. For authenticated tests, use managed secrets and redaction. Inspect only needed headers; never print PII.

## 34. Browser DevTools: Distinguish Memory/Disk Cache from CDN Hit

In Chrome/Firefox developer tools, the Network panel can show:

- Requests served from memory cache or disk cache.
- 200 responses from the network.
- Conditional requests resulting in 304.
- Request headers sent on reload.
- CDN headers indicating HIT/MISS per provider.
- Transfer size vs. resource size.

### Testing Pitfalls

1. Enabling **Disable cache** in DevTools makes browser cache behavior differ from real users.
2. Hard reload or navigation reload may send different request cache directives than normal navigation.
3. Service Workers may intercept or use Cache Storage, whose semantics differ from regular HTTP caching.
4. Browser back/forward cache is a separate mechanism, not identical to `Cache-Control` HTTP response caching.
5. A memory cache hit does not prove CDN/Redis were uninvolved in other requests.
6. A CDN HIT may have been warmed by a previous user, not proving freshness relative to the DB.

For production-like testing, record DevTools state, cache settings, network path, user identity, request method, and response headers. Never take a single screenshot of `(from disk cache)` as proof that the policy is safe.

## 35. Privacy Testing: Two Users, Multiple Tenants, Multiple Variants

An essential security test requires at least two identities:

```text
User A, tenant A -> GET /api/me -> response A
User B, tenant B -> GET /api/me -> must be response B
User A -> GET /public/catalog?locale=vi -> public vi
User B -> GET /public/catalog?locale=en -> public en
```

Verify:

1. Shared CDN never serves A's profile to B.
2. Private responses have appropriate `private`/`no-store`.
3. No unintended `public`/`s-maxage` on authenticated endpoints.
4. CDN cache keys and `Vary` match when locale/representation changes.
5. CORS reflection includes `Vary: Origin` when applicable.
6. Query params/headers that alter results are not stripped by the CDN.
7. Logout/revocation/updates do not leave browsers/CDNs serving contract-violating representations.
8. Backend Redis/Spring cache keys also include tenant/locale/permissions where required.
9. No secrets/tokens appear in cache keys, logs, or metric labels.
10. Negative 404/403 responses are not wrongly shared-cached across users.

**Security tests must inspect the actual returned data**, not just check whether a `Cache-Control` line exists.

## 36. Testing Stale Windows and Revalidation with Fake Origin/CDN

An integration test can use a fake origin and a controlled proxy/cache:

```text
T0:
  Origin version = 10
  GET -> 200 Cache-Control: max-age=10
  ETag: "rev10"

T5:
  Origin version = 11
  GET if cache still fresh -> may receive rev10

T11:
  GET -> revalidate
  If-None-Match: "rev10"
  Origin -> 200 rev11 with ETag: "rev11"

T22:
  GET -> revalidate
  Origin unchanged -> 304
  Cache uses body rev11
```

This test verifies **HTTP policy**, not DB transactions.

If `stale-while-revalidate=5` is enabled, add a test verifying requests during the 5 seconds post-expiry can receive stale while triggering background validation per CDN behavior; test beyond the window to ensure stale is not served indefinitely.

If `stale-if-error=30` is enabled, simulate origin 503, 502, and network timeouts to confirm the provider honors the policy as expected. Use a fake clock/ticker or time-controlled test cache proxy where available, avoiding brittle `Thread.sleep` near boundaries.

## 37. Math: How Many Origin Requests Does Hit Rate Save?

Assume:

- Public catalog receives 12,000 GET/s at the CDN.
- Edge hit rate is 94% on cache-eligible GETs.
- Each 200 response body is 8 KiB.
- Origin has Redis L2 with a 90% hit rate on GETs reaching origin.
- Temporarily ignore 304 revalidations, retries, background refreshes, and cache bypasses.

Requests reaching origin:

\[
Q_{\text{origin}}=12,000(1-0.94)=720/s
\]

Loads reaching DB in this simple model:

\[
Q_{\text{DB}}=720(1-0.90)=72/s
\]

Without a CDN and keeping the same 90% Redis hit ratio:

\[
Q_{\text{DB,noCDN}}=12,000(1-0.90)=1,200/s
\]

Under this model, the CDN substantially cuts requests to origin and DB. However, **hit rates across tiers are conditional**—never add 94% + 90%.

### Payload Transfer

If all 12,000 requests received 8 KiB bodies from origin (no-CDN model):

\[
B_{\text{origin,noCDN}} =
12,000 \times 8\text{ KiB}
\approx 93.75\ \text{MiB/s}
\]

With 94% CDN hit rate and 720 origin 200 responses/s:

\[
B_{\text{origin,CDN}} \approx
720 \times 8\text{ KiB}
\approx 5.625\ \text{MiB/s}
\]

**Calculation limits:** 304 revalidations still consume network requests and headers without sending full bodies; CDN shields, compressed payloads, stale-while-revalidate, misses, negative caching, and traffic skew alter actual numbers.

## 38. Math: Raising TTL Cuts Load Yet Can Increase Staleness

A public response with `max-age=300` is cached at `t=0`, and the DB updates at `t=1`. There is no purge or validation until freshness expires.

In an idealized edge cache model:

\[
S_{\text{potential}} \approx 300-1=299\ \text{seconds}
\]

Meaning the cache may serve the old copy for nearly 299 seconds while remaining HTTP-"fresh."

With `stale-while-revalidate=30`, requests in the stale window can also receive the old copy during background validation, depending on cache behavior. Thus lowering Redis TTL to 30 seconds alone cannot guarantee the CDN stops serving copies older than 30 seconds.

### A Proposed Policy

- Business requires catalog updates to appear within 20 seconds.
- CDN `s-maxage=10`, with no contract-violating stale extensions.
- After-commit purge events by key or versioned URL.
- Redis/Caffeine invalidated or protected by revision guards.
- SLO measured end-to-end from DB commit → actual API/CDN response.

**Do not claim 10 seconds as a hard bound** if events can be dropped or sources lag; design failure handling and verify empirically to establish real limits.

## 39. Cache Stampede When TTLs Expire Together

Suppose many HTTP responses share:

```http
Cache-Control: public, s-maxage=60
```

and are cached around the same time after a deploy. At second 60, many hot URLs go stale simultaneously. If the CDN does not coalesce validations/refills, thousands of requests can hit origin.

At origin, Redis TTLs may also expire simultaneously, creating a DB miss burst.

### Protective Layers

- CDN request collapsing/origin shield when provider-supported.
- TTL jitter on internal caches where appropriate; HTTP `max-age` can vary by content group or staggered rollouts rather than random TTLs that make policies hard to measure.
- Budgeted prewarming of hot URLs.
- Properly scoped Caffeine/Redis per-key single-flight.
- Global DB source QPS budgets and bounded fallbacks.
- Timeouts/retries with backoff and jitter.
- Circuit breakers when origin/DB are overloaded.
- Never purge all URLs at once without a warm-up plan.

An edge cache policy with "exact right TTLs" can still cause an **availability issue** if many keys change freshness state together.

## 40. Which Metrics Actually Evaluate HTTP Caching?

| Metric | Purpose |
| --- | --- |
| `http_cache_hit_ratio` per edge/browser route | Origin request savings |
| `http_cache_status` HIT/MISS/BYPASS/EXPIRED/REVALIDATED | Why responses hit origin |
| `http_response_age_seconds` | HTTP age of served responses |
| `http_revalidation_304_total` | How many conditional checks kept old bodies |
| `http_200_body_bytes_total` | Payload from origin to edge/client |
| `origin_requests_per_sec` | Actual origin load |
| `origin_api_latency_p95_p99` | Latency on cache misses/validations |
| `db_load_qps` | Whether origin misses impact the DB |
| `cdn_purge_requests/errors/lag` | Whether invalidation is executing |
| `source_revision_mismatch_total` | Responses serving older-than-required versions |
| `stale_served_total / stale_age_seconds` | Age relative to DB commits/business source |
| `cache_cross_tenant_violation_total` | Security incident signal; highest priority |
| `edge_5xx_rate / fallback_rate` | Impact when origin fails |

**Do not substitute HTTP `Age` for source staleness.** `Age` can be 0 even while origin rendered a Redis entry that is minutes behind the DB.

Never put user IDs, access tokens, raw URLs containing PII, or raw cache keys in metric labels. Choose low-cardinality route templates/cache groups, statuses, and variant categories.

## 41. Case Study: Catalog, Accounts, and Static Assets on One Site

An e-commerce platform has:

- 15,000 GET/s to public catalog pages.
- 4,000 GET/s to authenticated profile/account APIs with `Authorization`.
- 8,000 GET/s for static JS/CSS.
- A CDN in front of Spring Boot origins.
- Origins using Caffeine L1 and Redis L2.
- Catalog updates multiple times per minute, needing updates visible within a stated budget.
- User profiles with access control and personal data.
- Fingerprinted URLs for assets.

### Initial Design

**Static assets**

```http
Cache-Control: public, max-age=31536000, immutable
```

Apply only when URLs change whenever content changes.

**HTML shell**

```http
Cache-Control: no-cache
ETag: "build-934"
```

Ensures fresh manifests while reusing bodies via 304 when unchanged.

**Public catalog**

```http
Cache-Control: public, max-age=15, s-maxage=30
ETag: "catalog-vi-rev123"
Vary: Accept-Language
```

Paired with source-revision publication/invalidation/versioning. If stale fallback on errors is needed, confirm business acceptance before adding SWR/SIE.

**Account**

```http
Cache-Control: no-store
```

Verify CDN bypass and avoid caching private responses.

### Items That Must Be Verified

1. Is the catalog truly independent of user role or price tier?
2. Does tenant belong in the URL/edge key? If output varies by tenant yet HTTP shared caching is unsafe, switch to `private`.
3. Do currency, language, filters, and sort affect representations and cache keys?
4. Does CDN `s-maxage` violate the freshness SLO on DB updates?
5. Does ETag revalidation read the true revision or rely on stale L2?
6. Do user profile responses emit `Set-Cookie` or `Authorization` that a global cache rule marks `public`?
7. During a Redis L2 outage, does origin dump the full load onto the DB?
8. When deploying new assets, does the HTML shell reference new fingerprinted URLs without deleting old ones too soon?

**A good HTTP policy is per data class**, not a global one-liner saying "cache everything for 5 minutes."

## 42. Practice: Read HTTP Responses and Predict Behavior

Consider six independent responses:

```http
A) Cache-Control: no-store

B) Cache-Control: no-cache
   ETag: "v17"

C) Cache-Control: private, max-age=120

D) Cache-Control: public, max-age=30, s-maxage=180

E) Cache-Control: public, max-age=60,
                  stale-while-revalidate=20,
                  stale-if-error=100

F) Cache-Control: public, max-age=31536000, immutable
   URL: /assets/app.72af4d3a.js
```

**Questions:**

1. Which response must HTTP caches not store per its directive?
2. Which response may be stored yet must validate before every reuse?
3. Which response may browsers store while shared CDNs may not?
4. For D, do browser and CDN share the same TTL?
5. For E, at age 65 seconds while origin is healthy and a request arrives, what can the cache do?
6. For E, origin returns 503 at age 130 seconds: is the cache guaranteed to return stale?
7. For F, if a deploy overwrites the same URL with different bytes, what bug occurs?
8. If A is a user profile yet a CDN rule forces caching, how must this be classified?
9. If E also includes `must-revalidate`, should you assume stale fallback still works?
10. If response D contains the authenticated user's name under `Authorization`, how can `public` and `s-maxage` be dangerous?

### Reference Answers

1. **A:** `no-store` directs HTTP caches not to store.
2. **B:** `no-cache` allows storage for 304 yet requires validation before reuse.
3. **C:** `private` allows private caches and forbids shared caches from storing the response.
4. **D:** Browser uses `max-age=30`; shared cache uses `s-maxage=180` per semantics.
5. **E:** At 65s (5s stale), if the cache supports SWR and no directive forbids it, it may return stale and validate in the background.
6. **E:** Not guaranteed; depends on support, error kind, `currentAge`, other policies, and availability.
7. **F:** Clients keep the old asset for a long time; fingerprinted filenames must be immutable.
8. **A:** Cache misconfiguration/privacy incident; investigate/fix immediately, purge cached data, and assess impact per incident procedures.
9. **E + must-revalidate:** Do not assume so; stale reuse conflicts exist—pick an explicit policy and test.
10. **D with Authorization:** Shared caching of personalized data can cause cross-user response leaks. Never set `public`/`s-maxage` on that endpoint without safe policies and cache keys.

## 43. Pre-Production Checklist Before Enabling HTTP Caching

- [ ] Responses classified as public, private, sensitive, or transaction-related.
- [ ] `public` never applied to responses carrying unsharable user/tenant data.
- [ ] `no-cache` not mistaken for `no-store`.
- [ ] `max-age` and `s-maxage` set to TTLs appropriate for each cache tier.
- [ ] Edge/CDN overrides reviewed so they do not silently extend TTLs.
- [ ] SWR/SIE used only when stale responses are business-permitted.
- [ ] `must-revalidate`/`no-cache` tested when origin is unavailable.
- [ ] Content-hashed static assets use `immutable` and proper content-addressed URLs.
- [ ] HTML shell/manifest not held too long across deploys.
- [ ] ETag/Last-Modified genuinely change whenever the representation changes.
- [ ] Conditional GET returns 304 properly with a stored body available for reuse.
- [ ] `Vary` matches locale/content encoding/content negotiation properly.
- [ ] CDN cache keys do not strip queries/headers affecting public responses.
- [ ] `Authorization`/`Cookie`/`Set-Cookie` and cross-tenant responses security-tested.
- [ ] Error/404/redirect headers reviewed, not just 200 responses.
- [ ] Redis/Caffeine TTLs not conflated with HTTP TTLs.
- [ ] Source revisions/invalidation present to satisfy post-DB-commit freshness.
- [ ] CDN purge/versioned URLs ordered properly with source publication.
- [ ] Backpressure handles simultaneous edge TTL expiry or purges.
- [ ] Cache outages do not cascade into DB avalanches.
- [ ] Real browser caching, CDN HIT/MISS, and conditional requests tested separately.
- [ ] Team knows `curl` does not retain an HTTP cache across separate runs by default.
- [ ] Metrics track `Age`, 304, edge hit/miss, origin load, DB QPS, and stale-served.
- [ ] Runbook exists for cache poisoning/privacy incidents and rollbacks.

## 44. Runbook When Users See Stale Data or Wrong Accounts

On receiving a report that "DB was updated yet the page is still old":

1. **Verify source:** did the new record/revision commit?
2. **Verify URL and cache key:** are query, locale, tenant, and content negotiation correct?
3. **Observe CDN:** was the response HIT, MISS, REVALIDATED, BYPASS, or stale fallback?
4. **Read actual Cache-Control:** browser TTL, shared TTL, SWR/SIE, `Age`, `Expires`.
5. **Check CDN override rules:** is a rule forcing TTLs, dropping queries, dropping `Vary`, or caching authenticated paths?
6. **Check origin revision:** does Spring Boot return the latest value when bypassing the CDN?
7. **Check L1/L2:** are Caffeine/Redis stale from missed invalidation, replica lag, or loader races?
8. **Check ETag:** is it falsely returning 304 despite representation changes?
9. **Check event/purge:** did DB commit → invalidate Redis/L1 → purge CDN run in the right order?
10. **Bound remediation blast radius:** purge affected URLs/tags or adjust the broken route's policy; avoid global flushes.
11. **If cross-user leak:** immediately stop shared reuse, revoke cached entries, audit logs/scope, and follow security incident response.
12. **If origin overloaded:** enable source load shedding/circuit breakers, rate-limited warm-up, and monitor p99/DB QPS.
13. **Post-fix:** add regression tests for two users, multi-tenancy, conditional 304, and deploy migrations.

Reacting by "raising `max-age` to protect the DB" while serving wrong revisions makes the incident worse.

## 45. Anti-Patterns to Avoid

| Anti-pattern | Why it is wrong | Alternative |
| --- | --- | --- |
| "no-cache means do not store" | May store, must revalidate | `no-store` when storage is forbidden |
| "max-age=0 means no-store" | Can still store/validate | Pick the directive matching intent |
| "s-maxage sets browser TTL" | Shared caches only | `max-age` for browsers |
| "HTTP Age equals time since DB commit" | Origin may already be stale | Source revision/freshness metrics |
| "public on all GETs to raise CDN HIT" | Leaks user/tenant data | Data classification and `private/no-store` |
| "Authorization/Cookie means CDN surely won't cache" | Explicit overrides/behaviors exist | Explicit cache policies + security tests |
| "Set-Cookie prevents shared caching by itself" | Not a guarantee | `no-store`/`private`, proper CDN config |
| "Vary: Cookie makes personalized data safe" | Key explosion and config risk remains | Never shared-cache private data |
| "ETag unchanged when locale/schema changes" | 304 for wrong representation | Variant-scoped validators |
| "CDN TTL 5m but Redis TTL 30s so fresh within 30s" | CDN can hit for 5m | End-to-end freshness contract |
| "CDN purged means origin surely returns new data" | Origin L2 may not be invalidated yet | Source revision/ordering/read guards |
| "SWR = cron refresh" | Access/provider-triggered | Test real behavior and prewarm if needed |
| "stale-if-error for all APIs" | Stale responses break business rules | Only for stale-tolerant data |
| "Add Redis nodes for one hot key" | Hotspot does not distribute automatically | L1/CDN, redesign, capacity planning |
| "Re-running curl proves browser caching" | curl has no local HTTP cache by default | Browser DevTools/proxy tests |
| "No Cache-Control means definitely uncached" | Heuristic/status caching exists | Explicit response policies |
| "FLUSHALL to fix one broken URL" | Triggers global miss storm | Targeted purge/versioning |

## Conclusion

**`Cache-Control` controls HTTP response storage and reuse, not directly confirming the latest database state.** `no-store` instructs HTTP caches not to store; `no-cache` permits storage yet mandates revalidation before reuse; `private`/`public` determine caching scope; `max-age`/`s-maxage` govern freshness per cache type; and stale extensions must only be used within bounds and when business logic permits.

For DATA_CACHING, a reliable system coordinates **`Cache-Control`, `ETag`/304, `Vary`, CDN cache keys, and purges/versioned URLs** with **Caffeine/Redis TTLs, source revisions, after-commit invalidation, source load budgets, p95/p99 metrics, and multi-user/multi-tenant security tests**. When you know precisely what each cache layer controls, you can reduce network/DB load and latency without sacrificing correctness, freshness, or privacy.
