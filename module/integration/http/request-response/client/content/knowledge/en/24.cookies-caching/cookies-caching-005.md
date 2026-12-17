# Cache-Control, Expires, Age, and Response Caching Conditions

> **Chapter:** Cookies and Caching  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, and connection management. Practicing JDK HttpClient, Spring RestClient/WebClient, error handling, observability, and testing abnormal network scenarios.  
> **Scope:** HTTP caching on the client, forward proxy, gateway, and CDN; how to decide whether to **store**, **reuse**, **revalidate**, or **not store** a response. Illustrative examples use Java 17+, JDK HttpClient, Spring Framework 6.1+ (RestClient), and WebClient; semantic rules are based on HTTP caching (RFC 9111) and HTTP semantics (RFC 9110). Each transport/library and cache intermediary may support a different subset of features.

## 1. A 200 response does not mean the next request must hit the network

An integration application calls the Inventory API to fetch product details:

```http
GET /v1/catalog/items/P-42 HTTP/1.1
Host: catalog.partner.example
Accept: application/json

HTTP/1.1 200 OK
Date: Fri, 11 Dec 2026 03:00:00 GMT
Cache-Control: public, max-age=120
ETag: "catalog-p42-v7"
Content-Type: application/json
Content-Length: 46

{"sku":"P-42","name":"Keyboard","active":true}
```

A compliant HTTP cache that has stored a valid response permitted for reuse can serve that response for a GET with the same cache key while the response remains fresh **without sending a new request to the origin**. This reduces network latency, connection count, rate-limit consumption, and upstream load.

However, change the header to:

```http
Cache-Control: private, no-store
```

and a compliant cache must not store that response. If the response contains personal account details and a shared CDN accidentally stores and serves it to another user, the issue is no longer performance—it is **cross-user/cross-tenant data leakage**.

And if the response is:

```http
Cache-Control: no-cache
ETag: "catalog-p42-v7"
```

then `no-cache` **does not mean do not store**. The cache may keep the representation, but must revalidate with the origin before reusing it to satisfy a request.

### Learning objectives

By the end of this lesson, you will be able to:

1. Identify cache types: browser/private, shared proxy, CDN, and application caches.
2. Explain `Cache-Control`, `Expires`, `Age`, `Date`, `ETag`, `Last-Modified`, `Vary`, and their precedence order.
3. Distinguish **cacheable**, **fresh**, **stale**, **reusable**, **requires revalidation**, and **not storable**.
4. Calculate current age and freshness lifetime without confusing `Age` with remaining TTL.
5. Classify cacheable statuses/methods and handle `Authorization` and `Cookie` within proper security boundaries.
6. Revalidate using `If-None-Match`/`If-Modified-Since` and handle `304 Not Modified`.
7. Know that JDK HttpClient/RestClient/WebClient **do not automatically become an HTTP cache** without an appropriate cache implementation/layer.
8. Design cache keys accounting for `Vary`, identity/tenant, and URI without mixing private data.
9. Write and test conditional GET, 304, cache policies, and response headers using a mock HTTP server.
10. Observe cache hits, misses, stale serves, revalidations, and stale-data risks in production.

## 2. Where does an HTTP cache sit in the request/response path?

```mermaid
flowchart LR
    A["OrderService HTTP client"] --> B["Private/client cache<br/>if configured"]
    B --> C["Forward proxy / gateway cache<br/>shared"]
    C --> D["CDN/reverse proxy<br/>shared"]
    D --> E["Catalog API origin"]
    E -. "Cache-Control, ETag, Expires" .-> D
    D -. "Age / cache status" .-> C
    C -. "cached response" .-> B
    B -. "response" .-> A
```

A real path may contain multiple cache layers or none at all. A Java app calling an API via a reverse proxy might receive responses from a CDN without knowing the origin was never contacted.

| Cache type | Example | Sharing boundary | Risk |
| --- | --- | --- | --- |
| Private HTTP cache | Browser profile, HTTP client cache dedicated to one principal | One user or one isolated private scope | Sensitive data retained too long on the machine |
| Shared HTTP cache | Corporate forward proxy, CDN, reverse proxy cache | Multiple callers | User A's data leaked to user B |
| Application data cache | Caffeine/Redis keyed by service or domain | Depends on application design | Does not automatically enforce RFC 9111; easy to mis-key |
| API gateway response cache | Gateway managing caching by route/policy | Usually shared | Query/cookie/Authorization/Vary ignored |
| SDK-embedded cache | Library with its own cache configuration | Usually per-instance/disk | Behavior may differ from standard HTTP caches |

### 2.1. Cache key: not just the path

HTTP caching by default identifies responses by **target URI** and request method (plus `Vary` factors, if any). A URI includes scheme, authority/host, path, and query; two URIs differing in query can represent different resources:

```text
GET https://api.example.test/items?locale=vi
GET https://api.example.test/items?locale=en
GET https://api.example.test/items?page=1
GET https://api.example.test/items?page=2
```

A custom cache keying only on `/items` will return wrong data. A custom cache keying only on URL while dropping tenant/principal can be worse: serving another user's data.

`Vary` adds request headers to inspect when selecting a stored representation. It does not replace cache isolation mechanisms for sensitive data. The distinction between an **HTTP cache key** and a **business authorization boundary** must be designed explicitly.

### 2.2. Cache policies can be interpreted by multiple layers

Origin emits:

```http
Cache-Control: max-age=60
```

A CDN may store the response if cacheable and allowed by policy, a proxy may or may not store it, and raw JDK HttpClient will normally still send a new GET every time unless paired with a cache. Headers are not a mandate that "every client must store"; they govern **caches that implement caching mechanisms**.

### 2.3. Questions to ask before enabling caching

- Is the resource allowed to be reused after some time?
- Does the data vary by principal, tenant, locale, content encoding, query, or scope?
- Is strong consistency required (pricing/inventory/permission policies)?
- Could a response containing `Set-Cookie` or `Authorization` be accidentally stored by a shared cache?
- Who owns invalidation after mutations?
- Does a stale response break business correctness or merely reduce freshness?
- Do we need to measure cache hits at the client, gateway, or origin as well?

**Cacheability is a semantic and security concern before it is a performance optimization.**

## 3. Three separate decisions of a cache

Never collapse every condition into a single `cacheable` boolean.

```mermaid
flowchart TD
    A["Received response"] --> B{"Allowed to store? (store)"}
    B -- "No" --> X["Do not store"]
    B -- "Yes" --> C["Store representation + metadata"]
    C --> D{"Next request matches key/Vary/scope?"}
    D -- "No" --> E["Cache miss / go to origin"]
    D -- "Yes" --> F{"Fresh and directly reusable?"}
    F -- "Yes" --> G["Cache hit, do not call origin"]
    F -- "No" --> H{"Allowed to serve stale per policy?"}
    H -- "Yes" --> I["Serve stale / revalidate as appropriate"]
    H -- "No" --> J["Revalidate / re-fetch"]
    J --> K{"304 Not Modified?"}
    K -- "Yes" --> L["Update metadata; return stored body"]
    K -- "No" --> M["Use new response / handle error"]
```

1. **Store:** is the cache permitted to retain the response and metadata?
2. **Select:** is there an entry matching URI, method, `Vary`, and authorization boundaries?
3. **Reuse:** is the entry fresh enough or permitted to be served stale, or must it revalidate?

Examples:

| Header | Stored? | Immediately reusable? |
| --- | --- | --- |
| `Cache-Control: no-store` | No | No new stored entry to use |
| `Cache-Control: private, max-age=120` | Private cache may | Within 120s if request matches; shared cache must not store |
| `Cache-Control: no-cache` | May be stored | No; must validate before reuse |
| `Cache-Control: public, max-age=120` | Cache may | Yes if other conditions match and response is fresh |
| `Cache-Control: max-age=0` | May be stored | Usually must revalidate immediately because freshness lifetime is 0 |
| `Cache-Control: max-age=60, must-revalidate` | May be stored | Reusable while fresh; once stale, must revalidate successfully |

The rows above assume supported method/status, no `Vary: *`, no conflicting directives, and no other rules forbidding storage/reuse.

## 4. Response Cache-Control: what does each directive mean?

`Cache-Control` contains a list of directives, for example:

```http
Cache-Control: public, max-age=600, s-maxage=60
```

### 4.1. `max-age=N`

Maximum freshness duration of **N seconds** based on the response's age in the HTTP cache. Not "N seconds from when the client just received the response" if the response previously sat in a proxy; `Age` and `Date` can leave the response nearly stale upon arrival at the client.

```http
Cache-Control: max-age=300
```

The cache may reuse the response within the freshness window if no revalidation is required and other conditions hold.

### 4.2. `s-maxage=N`

Intended strictly for **shared caches**, commonly setting a different lifetime from private caches:

```http
Cache-Control: public, max-age=600, s-maxage=30
```

- Private caches use a 600-second freshness lifetime.
- Shared caches use a 30-second freshness lifetime.

`s-maxage` overrides `max-age` and `Expires` when a shared cache determines freshness; it also carries corresponding standard revalidation implications for shared caches. Never use `s-maxage` to "shorten browser TTL," because browser private caches will not treat it as their primary freshness lifetime.

### 4.3. `public`

Indicates that shared caches may store the response even in situations restricted by default, **provided no other rule forbids it** and the cache supports the response. It does not mean "non-sensitive content" by any automatic security check. A developer adding `public` onto personal responses creates a severe risk.

```http
Cache-Control: public, max-age=86400
```

Better suited for public catalogs or versioned assets; never apply carelessly to `/users/me`, statements, or token endpoints.

### 4.4. `private`

**Shared caches must not store** the response; a private cache dedicated to a single user may store it unless `no-store` or other rules forbid it.

```http
Cache-Control: private, max-age=60
```

Content may be stored on the client for 60 seconds, not on a shared CDN. `private` **does not mean do not store in the browser**. If policy forbids storing sensitive data at all, use `no-store` and other storage policies.

### 4.5. `no-store`

Instructs caches **not to store the associated response/request** per semantics, covering both private and shared caches. Use for content like access tokens, sensitive financial data, or data prohibited from caching by policy:

```http
Cache-Control: no-store
```

**Do not over-interpret:**

- `no-store` does not guarantee immediate deletion of data stored before the policy changed.
- It does not control logs, heap dumps, application databases, browser history, or non-compliant custom caches.
- It does not encrypt data in transit; continue using HTTPS and log restrictions.

### 4.6. `no-cache`

Permits storage, yet **must not be reused to satisfy a subsequent request without successful validation with the origin**:

```http
Cache-Control: no-cache
ETag: "v17"
```

A conditional GET can receive `304 Not Modified` and reuse the stored body. Thus `no-cache` saves bandwidth while still verifying freshness every time.

**Terminology warning:** `no-cache` does not mean "no caching"; `no-store` is the explicit choice when caches must not retain the response.

### 4.7. `must-revalidate`

Once an entry becomes stale, the cache must not reuse it to satisfy requests without successful revalidation (per standard semantics). Across disconnected network links, **do not** assume stale data can be served unconditionally.

```http
Cache-Control: private, max-age=30, must-revalidate
```

During the 30 fresh seconds, a private cache may reuse it. Afterward, a conditional GET or full reload is required; if the origin cannot validate, the cache must not serve stale data while this directive applies.

### 4.8. `proxy-revalidate`

Similar revalidation requirement when stale, applying specifically to **shared caches**. It does not force private caches to revalidate the same way. When using it, verify the exact CDN/proxy behavior; many systems only configure a familiar subset of directives.

### 4.9. `immutable`

Hints that the representation will **not change while fresh**, avoiding unnecessary revalidations triggered by reload/refresh requests. Typically appropriate for assets carrying a content hash in the URL:

```http
Cache-Control: public, max-age=31536000, immutable
```

Do not apply to unversioned product URLs if content may change during the TTL. `immutable` does not make a file unchangeable and does not extend freshness past `max-age`.

### 4.10. `stale-while-revalidate` and `stale-if-error`

Extensions permitting controlled use of stale responses **when supported by the cache and permitted by other cache constraints**:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

After 60 seconds of freshness, a supporting cache may serve stale for an additional 30-second window while revalidating (usually in the background), reducing latency. Not guaranteed to be supported by every HTTP client/proxy.

```http
Cache-Control: public, max-age=60, stale-if-error=120
```

A supporting cache may return stale within an allowed window upon eligible origin/path errors. This is an availability–freshness trade-off; pricing/inventory/payment data may not tolerate staleness like images/logos.

**Avoid arbitrarily combining** `must-revalidate` with serve-stale policies: revalidation directives prohibit serving stale without validation; verify exact semantics and implementation support instead of assuming extensions override them.

### 4.11. `no-transform`

Instructs intermediaries not to transform payloads in certain ways (e.g., compression optimization or image reformatting) when processing responses; it does not make a response fresh or stale. It provides no anti-caching protection and does not stop confidential data from leaking.

### 4.12. Summary of commonly confused directives

| Response directive | Applies to? | Store? | Fresh/reuse |
| --- | --- | --- | --- |
| `public` | Private/shared | May store | Does not determine TTL alone |
| `private` | Shared forbidden; private allowed | Private may | Depends on freshness |
| `no-store` | Compliant caches | No | No new entry stored |
| `no-cache` | Compliant caches | May store | Revalidate before reuse |
| `max-age=120` | Private/shared | May store | 120s freshness unless overridden |
| `s-maxage=30` | Shared | May store | 30s shared freshness |
| `must-revalidate` | Private/shared | May store | Must validate successfully when stale |
| `proxy-revalidate` | Shared | May store | Must validate successfully when stale |
| `immutable` | Extension-aware caches | May store | Does not change TTL; curbs revalidation while fresh |
| `stale-while-revalidate=30` | Supporting caches | May store | Conditional serve-stale window |
| `stale-if-error=120` | Supporting caches | May store | Conditional stale on error |

Do not read this table as an absolute whitelist: method/status, `Authorization`, `Vary`, request directives, and response metadata can all alter the outcome.

## 5. Request Cache-Control: callers also have a voice

Clients can include directives in the **request** to tell caches how to serve the response; request directives **do not rewrite the cache policy of an already-stored response**.

| Request directive | Practical meaning |
| --- | --- |
| `Cache-Control: no-cache` | Do not satisfy with a cached response unless successfully validated |
| `Cache-Control: no-store` | Cache must not store the request or associated response |
| `Cache-Control: max-age=N` | Accept only responses whose age does not exceed N seconds per semantics |
| `Cache-Control: min-fresh=N` | Require response to remain fresh for at least N more seconds |
| `Cache-Control: max-stale=N` | Permit certain stale entries up to N seconds if other policies allow |
| `Cache-Control: only-if-cached` | Do not contact origin; if cache cannot satisfy, may return `504 Gateway Timeout` |

Example requesting fresh verification of a representation:

```http
GET /v1/catalog/items/P-42 HTTP/1.1
Cache-Control: no-cache
```

A compliant cache will attempt to revalidate rather than simply returning a fresh stored entry (when applicable). At the Java application layer, adding this header alone does not give a transport **lacking a cache** an automatic cache or validation engine.

### 5.1. `max-age=0` and `no-cache` differ

`max-age=0` asks for a response no older than 0 seconds; in practice, the entry is usually deemed insufficiently fresh and revalidated. `no-cache` directly expresses the requirement to validate before reuse. Do not treat them as **strictly identical in every edge case**.

### 5.2. `Pragma: no-cache` and legacy compatibility

`Pragma: no-cache` is a historical mechanism tied to HTTP/1.0 requests; it does not replace modern `Cache-Control`. When talking to legacy proxies, it may be added for compatibility, while new policies should rely on `Cache-Control` HTTP caching semantics.

### 5.3. `only-if-cached` is not offline storage magic

If the cache lacks a matching representation, an implementation supporting `only-if-cached` may return `504` without contacting the origin. Raw JDK HttpClient/RestClient/WebClient have no built-in cache engine to interpret "cache-only" and serve local data.

## 6. Expires and Date: lifetime via absolute timestamp

`Expires` is an HTTP-date specifying when the response stops being fresh:

```http
HTTP/1.1 200 OK
Date: Fri, 11 Dec 2026 03:00:00 GMT
Expires: Fri, 11 Dec 2026 03:05:00 GMT
```

Without higher-precedence freshness directives, freshness lifetime from explicit expiry is approximately:

\[
freshness\_lifetime=\max(0,\ Expires-Date)
\]

In the example: 300-second lifetime. Yet **a response does not automatically stay fresh until 03:05 merely because the client received it at 03:04**: time spent in intermediaries must be factored into current age.

### 6.1. Freshness lifetime precedence order

Typically:

1. **Shared cache** with valid `s-maxage` -> use it.
2. Otherwise, valid `max-age` -> use it.
3. Otherwise, valid `Expires` -> use `Expires` relative to `Date` per HTTP semantics.
4. If no explicit freshness exists -> **may** apply heuristic freshness in permitted cases, not for every response.

```http
Date: Fri, 11 Dec 2026 03:00:00 GMT
Expires: Fri, 11 Dec 2026 04:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=10
```

- Shared cache: freshness lifetime **10 seconds**.
- Private cache: freshness lifetime **60 seconds**.
- One-hour `Expires` **loses** to the corresponding `max-age` or `s-maxage`.

### 6.2. Expires in the past

An `Expires` earlier than or equal to `Date` usually marks the response immediately stale. However, when a valid `max-age` takes precedence, a past `Expires` cannot override `max-age`; apply precedence rules.

### 6.3. Clocks and HTTP-dates

`Date` and `Expires` are HTTP-date timestamps. Caches must not simply take local wall-clock time and subtract naively while ignoring network transit/`Age`. Clock skew across origin, proxy, and client is one reason the standard computes **corrected age** rather than naive clock subtraction.

## 7. Age: how "old" is this response?

`Age` is a header reflecting the **estimated age of a response in seconds** per HTTP caching, normally updated by a cache intermediary when serving a stored response:

```http
HTTP/1.1 200 OK
Date: Fri, 11 Dec 2026 03:00:00 GMT
Cache-Control: max-age=120
Age: 75
```

You cannot conclude "120 seconds left" upon receiving this header. With a current age around 75 seconds, remaining freshness is roughly **45 seconds** (before accounting for transit/waiting delays and other adjustments).

### 7.1. Age is not remaining lifetime

| Header | Meaning |
| --- | --- |
| `max-age=120` | 120-second freshness lifetime |
| `Age: 75` | Estimated response age of 75 seconds at the relevant point |
| `Expires` | Expiration timestamp, not age |
| `Date` | Time the message was originated or per HTTP semantics |

A response with `Age: 0` is not automatically cacheable. A response without `Age` also **does not guarantee it was generated just now**; consider `Date`, network delay, and cache state.

### 7.2. Formula for current age per the HTTP caching model

In the RFC 9111 model, denote timestamps at the cache:

- `request_time`: when the cache sent the request to upstream.
- `response_time`: when the cache received the response from upstream.
- `date_value`: `Date` header value (if present).
- `age_value`: `Age` header value (if absent, handle per standard).
- `now`: current time at the cache.

\[
apparent\_age=\max(0,\ response\_time-date\_value)
\]

\[
response\_delay=response\_time-request\_time
\]

\[
corrected\_age\_value=age\_value+response\_delay
\]

\[
corrected\_initial\_age=
\max(apparent\_age,\ corrected\_age\_value)
\]

\[
resident\_time=now-response\_time
\]

\[
current\_age=corrected\_initial\_age+resident\_time
\]

Time quantities use uniform units, normally seconds. The formula captures a **conservative minimum age** plus time spent inside the cache, rather than just subtracting `now - Date`.

### 7.3. Hand-calculated example

A proxy sends a request at 10:00:01 and receives the response at 10:00:02. Headers:

```http
Date: Fri, 11 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=60
Age: 30
```

At 10:00:22 (20 seconds after the proxy received it):

```text
apparent_age        = max(0, 10:00:02 - 10:00:00) = 2s
response_delay      = 10:00:02 - 10:00:01 = 1s
corrected_age_value = 30s + 1s = 31s
corrected_initial_age = max(2s, 31s) = 31s
resident_time       = 20s
current_age         = 31s + 20s = 51s
freshness_lifetime  = 60s
remaining_freshness ≈ 9s
```

The response has roughly 9 seconds of freshness left under these assumptions. If the caller must be certain of the latest data, it can request revalidation per contract.

### 7.4. Never manually add Ages across multiple layers

If a reverse proxy returns `Age: 30` and a forward proxy holds the response for 20 seconds, the forward proxy updates the age per HTTP caching semantics. A downstream client **must not add 30 + 20 again** after receiving an already-updated `Age`, nor mechanically add `Date` on top. Use a single consistent algorithm and know which timestamp reference is being measured.

### 7.5. Freshness can differ between shared caches and private caches

```http
Cache-Control: public, max-age=600, s-maxage=60
Age: 45
```

Assuming reuse conditions are satisfied:

- Shared cache: 60 − 45 ≈ **15 seconds** of remaining freshness.
- Private cache: 600 − 45 ≈ **555 seconds** of remaining freshness.

`Age` measures response age, whereas `s-maxage`/`max-age` establish **different freshness thresholds** per cache type.

## 8. Basic conditions for storing and serving a response from an HTTP cache

A cache must not rely on the `Cache-Control` header alone. It must evaluate **method, status, directives, authorization, and content understanding**, while controlling the cache key.

### 8.1. Storage conditions typically required

A compliant cache checks conditions such as:

- The request's HTTP method is understood by the cache and permitted to be stored.
- The response has a final status understood by the cache and permitted to be stored.
- No `Cache-Control: no-store` is present on the relevant request/response.
- If it is a shared cache, the response does not contain `private` forbidding shared storage.
- If the request carries `Authorization`, shared caches must follow stricter rules; see section 10.
- The response is storable via explicit freshness, default cacheability, or conditions defined by HTTP semantics; never cache arbitrary statuses unconditionally.
- The cache stores required metadata such as method/URI, `Date`, `Age`, `Vary`, validators, and cache directives.

### 8.2. Reuse conditions are even stricter

Even once stored, a cache only reuses an entry if:

1. Request method, target URI, and representation selection fields match.
2. `Vary` permits matching, and there is no `Vary: *` blocking selection.
3. The response was not invalidated by a related unsafe request or policy change.
4. The response is fresh enough **or** eligible to be served stale.
5. Request/response directives do not mandate revalidation before reuse.
6. Principal/tenant/authorization boundaries are not crossed.

### 8.3. Status codes and cacheability

Statuses commonly having **default cacheability under HTTP semantics** include 200, 203, 204, 206, 300, 301, 308, 404, 405, 410, 414, and 501 (method/metadata conditions must still align). Never overgeneralize to "all 2xx are cacheable" or "only 200 is cacheable."

| Response | Key caching implication |
| --- | --- |
| `200 OK` | Commonly cacheable if request and directives allow |
| `203 Non-Authoritative Information` | Cacheable per semantics; watch out for transformed payloads |
| `204 No Content` | Has default cacheability as applicable, **no body to reuse** |
| `206 Partial Content` | Cacheable under dedicated **range/partial response** rules; do not treat as a full body |
| `301/308 Redirect` | Has default cacheability; redirect targets also require security policy |
| `302/307` | Lack the same default cacheability as 301/308; storable only if explicit policy meets rules |
| `304 Not Modified` | Updates/validates stored responses, not a new representation with a body |
| `404 Not Found` | Has default cacheability; risks **negative caching** after resource creation |
| `410 Gone` | Has default cacheability; long TTLs can preserve stale gone state |
| `429 Too Many Requests` | Not inherently cacheable merely because `Retry-After` is present |
| `500/502/503/504` | Not inherently cacheable; may trigger eligible stale-on-error policies from an old entry |

### 8.4. 404 can also serve stale state

Suppose `GET /items/new-product` returns 404 with `max-age=300`. Two minutes later the product is created, yet a shared cache can keep serving the cached 404 until freshness expires or invalidation/revalidation occurs. This is **negative caching**.

For frequently created resources, pick an appropriate 404 policy (e.g., short TTL or `no-store` depending on use case) and design post-mutation invalidation. Do not optimize caching only for 200s.

## 9. No max-age/Expires: heuristic freshness may apply

Not every response lacking `Cache-Control` is strictly uncacheable. HTTP permits **heuristic freshness** under certain conditions, especially for responses whose status/semantics grant default cacheability and lack explicit freshness.

A cache may estimate a freshness duration from `Date` and `Last-Modified`, such as taking a small fraction like 10% of the resource's age:

```http
HTTP/1.1 200 OK
Date: Fri, 11 Dec 2026 03:00:00 GMT
Last-Modified: Wed, 02 Dec 2026 03:00:00 GMT
ETag: "catalog-v9"
```

This is **one heuristic a cache might apply**, not a mandatory HTTP algorithm requiring every cache to take 10% or store the entry. Check implementation limits/`Warning` (if applicable by version) and freshness behaviors per cache.

### 9.1. Why not rely on heuristics for business data?

- CDN A has different heuristics from proxy B or client C.
- Old 404s can get negatively cached right as a new resource appears.
- Inventory and pricing typically need tight freshness unsuited to inferring from `Last-Modified`.
- `/users/me` APIs may contain personal data and should never leave privacy up to heuristics.

If the producer controls the API, emit explicit `Cache-Control` and a validator like `ETag`; if storage is undesired, use `no-store` instead of simply omitting freshness headers.

### 9.2. Query strings are not a cache-disable switch

```text
GET /products?category=keyboard
GET /products?category=mouse
```

Query parameters generally belong to the target URI/cache key. Never assume `?` prevents caching. Conversely, when URLs contain signed tokens/PII in query strings, sensitive data can end up in caches/logs; design APIs without secrets in URLs and apply `no-store` plus data minimization where needed.

### 9.3. A cache entry is not an infinite guarantee

Even when a response is cacheable, a cache may:

- Decline to store due to resource limits, internal policy, or disabled caching.
- Evict early due to capacity pressure.
- Store partially when streaming/range protocols allow.
- Revalidate more frequently than the maximum freshness lifetime.
- Lack support for extensions like `immutable` or `stale-while-revalidate`.

Therefore, **producers must never design functional correctness assuming a cache is guaranteed to exist**. Caching is fundamentally an optimization with well-defined semantics.

## 10. Authorization, Cookies, and personal data

This is the most critical section when deploying shared caches for outbound API integrations.

### 10.1. Requests carrying Authorization

Under HTTP caching, a **shared cache** must not use a stored response for a request carrying `Authorization` unless the response includes a permitting directive per standard rules, such as `public`, `s-maxage`, or `must-revalidate` in the corresponding cases.

This does not mean "adding `public` to a bearer-token response makes it safe." On the contrary, if an API returns different data per principal, `public` can allow shared caches to store/reuse responses dangerously if cache keys and policies fail to isolate identity.

Risky example:

```http
GET /v1/account/summary HTTP/1.1
Authorization: Bearer <token-of-user-A>

HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Content-Type: application/json

{"accountId":"A","balance":12345}
```

If a shared cache returns A's representation to B, that is a severe privacy/security incident. For personal or financial APIs, the safe default is typically:

```http
Cache-Control: private, no-store
```

Exact directives depend on the threat model and business requirements: `private` forbids shared caches while allowing private caches; `no-store` is the choice when **no cache may retain the response**. Never use `Vary: Authorization` to justify storing sensitive data in a shared CDN cache without verified authorization/cache isolation.

### 10.2. Cookies do not automatically make a response uncacheable

HTTP does not state that whenever `Cookie` or `Set-Cookie` is present, every cache must skip the response. A proxy/CDN may store content if other conditions permit. Therefore:

- Personal responses with cookies/sessions must emit explicit appropriate policies (`private`/`no-store`).
- Never use a path-only shared cache key when content varies by session.
- Never slap `public` onto a cookie-dependent endpoint to "fix cache misses."
- Check the exact caching behavior of your CDN/gateway; many vendors enforce custom rules around `Set-Cookie`.
- Never cache responses containing access tokens, session secrets, or refresh tokens in shared caches.

### 10.3. Cookie jars differ from HTTP response caches

Cookie jars save `Set-Cookie` instructions and attach `Cookie` on requests matching domain/path/security attributes. HTTP response caches store **representations** and manage freshness/revalidation.

| Component | What does it store? | What is it used for? |
| --- | --- | --- |
| CookieHandler/CookieManager | Cookies/session state | Sending scoped cookies on subsequent requests |
| HTTP response cache | Response body + cache metadata | Reusing representations or revalidating |
| Access-token cache | Token/expiry/scope/audience | Avoiding calling the IdP too frequently |
| Domain data cache | DTOs/data tables | Reducing calls/DB hits per application policy |

A `CookieManager` on JDK HttpClient **does not enable HTTP response caching**; conversely, an HTTP client caching library does not automatically manage login sessions.

### 10.4. Tenant isolation in service-to-service HTTP

Suppose OrderService uses a shared HTTP client calling:

```http
GET /v1/stock?sku=P-42
Authorization: Bearer <service-token>
X-Tenant-ID: tenant-A
```

And tenant B calls the same URL with `X-Tenant-ID: tenant-B`. If the server returns tenant-specific stock yet the cache key omits `X-Tenant-ID`, B may receive A's data. Returning `Vary: X-Tenant-ID` helps HTTP caches select more accurately, but:

- Tenant headers must be authenticated, never trusted arbitrarily from callers.
- The cache must actually honor `Vary` without faulty key normalization.
- Shared caches may still be unsuitable for sensitive data.
- Authorization/access permissions must be enforced upstream, never offloaded to the cache.

**Practical choice:** tenant/user-specific endpoints usually use `private`/`no-store` or an application cache explicitly partitioned by identity, tenant, scopes, resource, and controlled invalidation.

### 10.5. Anti-pattern: `defaultHeader("Authorization", ...)` with a shared cache

An HTTP client with a global default bearer token reused across downstreams risks both token leakage and cache partition collisions:

```java
// Anti-pattern: broad token, unpartitioned cache, reused across origins.
RestClient shared = RestClient.builder()
        .defaultHeader("Authorization", "Bearer shared-admin-token")
        .build();
```

Use typed clients/gateways scoped per service and audience; each service's response cache (if needed) must have proper namespaces and permission boundaries.

## 11. Vary: multiple representations of the same URL

An origin can return different content for the same target URI depending on request headers:

```http
GET /v1/catalog/items/P-42 HTTP/1.1
Accept-Language: vi
Accept-Encoding: gzip

HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Vary: Accept-Language, Accept-Encoding
Content-Language: vi
Content-Encoding: gzip
ETag: "p42-vi-gzip-v2"
```

If the next caller sends `Accept-Language: en`, the cache must not arbitrarily reuse the Vietnamese representation. `Vary` declares which request fields affect selection.

### 11.1. Same URL, multiple variants

| URI | Accept-Language | Accept-Encoding | Representation |
| --- | --- | --- | --- |
| `/items/P-42` | vi | gzip | Vietnamese JSON, compressed |
| `/items/P-42` | en | gzip | English JSON, compressed |
| `/items/P-42` | vi | identity | Vietnamese JSON, uncompressed |

Caches must compare request header values using HTTP-allowed equivalence semantics. A hand-written application cache generally **does not honor Vary** if it keys solely on URI.

### 11.2. `Vary: *`

```http
Vary: *
```

Meaning: the cache cannot select a stored response using ordinary incoming request matching under Vary rules. Never use `Vary: *` as a substitute for `Cache-Control: no-store` when the policy is **do not store**.

### 11.3. `Vary: Authorization` is not security magic

Setting `Vary: Authorization` tells caches to differentiate requests by that header's value, yet:

- Shared caches still remain bound by `Authorization`-specific rules.
- Logging bearer tokens inside cache keys/metrics creates vulnerabilities.
- Token rotation changes the key even for the same principal.
- Different scopes/tenants might not map cleanly to a single header.
- Cache vendors may be configured to ignore `Vary` or `Authorization`.

For personal data, a **no-shared-cache policy** or audited application-layer identity partitioning is usually simpler, safer, and more reliable.

### 11.4. Vary and CORS/Origin

If responses vary by `Origin` for CORS, `Vary: Origin` may be required when caches share responses across multiple origins. However, browser CORS policies are not authorization for server-to-server clients. Never use CORS headers as API access control on the server.

### 11.5. Vary and invalidation

When a resource changes, not only the Vietnamese variant needs updating. You may need to invalidate all variants (`vi`/`en`, `gzip`/identity, tenant segments) per origin policy. Otherwise, some clients will see fresh data while others keep seeing stale data.

## 12. ETag and Last-Modified: validating a stored copy

`Cache-Control` determines when to reuse/revalidate; **validators** let you ask the origin whether a representation changed without re-downloading the body.

### 12.1. Strong and weak ETags

```http
ETag: "catalog-p42-v8"
```

A strong ETag is an opaque validator for a specific representation; the example above need not be an actual hash. Weak ETag:

```http
ETag: W/"catalog-p42-semantic-v8"
```

Weak validators suit cases that are semantically equivalent without necessarily being byte-for-byte identical. **Never assume ETag is always the SHA-256 of the JSON** or file. Servers can change representation encoding, serializers, versioning schemes, and validators.

### 12.2. Conditional GET with If-None-Match

First request:

```http
GET /v1/catalog/items/P-42 HTTP/1.1

HTTP/1.1 200 OK
Cache-Control: public, max-age=30
ETag: "p42-v8"
Content-Type: application/json

{"sku":"P-42","price":120}
```

When revalidation is needed:

```http
GET /v1/catalog/items/P-42 HTTP/1.1
If-None-Match: "p42-v8"
```

If the representation has not changed:

```http
HTTP/1.1 304 Not Modified
Date: Fri, 11 Dec 2026 03:03:00 GMT
ETag: "p42-v8"
Cache-Control: public, max-age=30
```

No new representation body is returned. The cache updates metadata from `304` and reuses the stored body to serve the caller per policy. If changed, the origin returns `200` with the new representation and validator.

### 12.3. Conditional GET with If-Modified-Since

If no ETag is present yet `Last-Modified` exists:

```http
GET /v1/catalog/items/P-42 HTTP/1.1
If-Modified-Since: Wed, 09 Dec 2026 05:00:00 GMT
```

The server may return 304 if the representation was not modified after the stated time. Timestamps have limited resolution and may miss multiple updates within a single second; when an ETag is available, prefer `If-None-Match` for conditional GET.

### 12.4. Sending both conditional headers

```http
If-None-Match: "p42-v8"
If-Modified-Since: Wed, 09 Dec 2026 05:00:00 GMT
```

Under applicable conditions, `If-None-Match` takes precedence over `If-Modified-Since` per HTTP semantics. Clients must not combine two checks and guess changed/unchanged themselves; the origin evaluates preconditions.

### 12.5. `If-None-Match: *` differs from ETag equality on ordinary GETs

`If-None-Match: *` conditions on whether any representation currently exists for the target resource, useful in certain conditional creation operations. Never use `*` as an "ETag wildcard" expecting 304 or bypassing checks. Semantics depend on method and resource state.

### 12.6. ETags and optimistic concurrency are two different use cases

- `If-None-Match` on GET checks **whether a cached representation is still usable**.
- `If-Match` on PUT/PATCH acts as a **precondition preventing overwriting** a modified version.

Both mechanisms involve validators yet serve opposite goals: one optimizes reads, the other protects concurrent writes. Never swap `If-None-Match` for `If-Match` casually.

## 13. 304 Not Modified: receive metadata, keep old body

### 13.1. 304 is not empty JSON

`304 Not Modified` is a conditional request response **carrying no 200 representation content body**. Code like:

```java
// Anti-pattern: treating 304 as an empty DTO and overwriting cache.
if (response.statusCode() == 304) {
    cache.put(key, "");
}
```

...destroys the cached representation. Instead:

1. Locate the stored response that the conditional request validated.
2. Preserve the **stored body**.
3. Use relevant fields from `304` to **update metadata** on the matched entry.
4. Refresh freshness/age per cache rules and serve the response from the stored representation.

### 13.2. 304 can update cache directives

An origin can change TTL without changing the representation:

```http
GET /items/P-42
If-None-Match: "v12"

HTTP/1.1 304 Not Modified
ETag: "v12"
Cache-Control: public, max-age=120
Date: Fri, 11 Dec 2026 03:04:00 GMT
```

If the prior stored response had `max-age=30`, a compliant cache updates metadata from the matching 304 response; never hard-code `max-age=30` in custom app code while ignoring updated origin policies.

### 13.3. What if 304 arrives with no stored body?

If a client sent `If-None-Match` yet **no longer holds a matching representation**, 304 cannot reconstruct the body. This happens when:

- The cache evicted the entry between building the conditional request and handling 304.
- The conditional validator belonged to another principal/tenant.
- An application restart lost the body while retaining the ETag.
- `Vary` variant mismatch.

The application must **never return an empty body and claim success**. Per policy, execute an unconditional GET within the remaining deadline or return an appropriate error; never loop on 304 indefinitely.

### 13.4. Race between 200 and 304

Two requests concurrently revalidate the same key:

```text
T0: cache holds body v1, ETag "v1"
T1: revalidation A sends If-None-Match "v1"
T2: request B receives 200 body v2, updates cache
T3: revalidation A receives 304 for "v1" (from earlier observed state)
```

If A writes v1 metadata over entry v2 without checking **ETag/version and generation**, the cache becomes corrupt. Real caches need atomic CAS updates or per-key single-flight, verifying the returned validator matches the entry being updated.

### 13.5. 304, 412, and 428 are not interchangeable

| Status | Primary meaning |
| --- | --- |
| `304 Not Modified` | Conditional GET/HEAD response confirming representation; no body |
| `412 Precondition Failed` | Request precondition failed during method processing |
| `428 Precondition Required` | Server requires the client to supply an appropriate precondition |

Never lump every ETag-related status together as a cache hit; `412` on PUT/PATCH is a write concurrency guard, not a substitute for GET 304.

## 14. When stale: serve old data or call origin?

**Stale** means `current_age >= freshness_lifetime` (loosely speaking), not that data is business-invalid; it merely no longer meets the cache's freshness promise. A cache can:

- Revalidate via conditional request.
- Re-fetch if no validator exists or the request demands it.
- Serve stale when permitted by policy/extensions within bounds.
- Return an error if requirements cannot be met and serving stale is prohibited.

### 14.1. Freshness policies by use case

| Resource | Example policy | Explanation |
| --- | --- | --- |
| Content-hashed JS/CSS | `public, max-age=31536000, immutable` | New URL whenever content changes |
| Infrequently changing public catalog | `public, max-age=300`, ETag | Cuts GETs, allows revalidation after TTL |
| Locale-specific catalog | `public, max-age=300` + `Vary: Accept-Language` | Multiple representations per URI |
| User preferences | `private, max-age=30` or `no-store` per sensitivity | Never shared via CDN |
| Personal account statement | `private, no-store` | Avoids storing sensitive data in HTTP caches |
| Payment response | `no-store` | Never stores sensitive state/secrets |
| Inventory for order placement | Usually `no-store` or very short TTL + server confirmation at commit | Never trust cached stock to guarantee reservations |
| Public search suggestions | Short TTL + stale extension if allowed | Degraded UX acceptable |
| 404 for newly created resource | Short TTL or `no-store` | Prevents negative caching from hiding new products |

These are **design suggestions**, not mandatory rules for every partner. Server/provider contracts and business consistency needs dictate whether data may be cached/served stale.

### 14.2. `stale-if-error` does not replace a circuit breaker

When upstream returns 503, a cache supporting `stale-if-error` may serve an older stored body within an allowed window. However:

- Only if the old response was legitimately stored.
- Must not violate stricter policies/directives forbidding stale responses.
- Must not disguise origin failures as 200s in origin metrics.
- Can return outdated inventory or pricing, causing bad business decisions.
- Requires dedicated degraded/stale metrics.

Circuit breakers protect callers from failing upstreams; stale caches cushion impact yet **do not fix data or confirm side effects**. If a cache serves stale inventory on reads, checkout must still verify stock on the server.

### 14.3. `stale-while-revalidate` and cache stampedes

When an entry expires, 1,000 concurrent calls revalidating simultaneously can crush the origin. Supporting caches can use:

- `stale-while-revalidate` within an appropriate window.
- Single-flight: one revalidation request per key while others wait or receive permitted stale responses.
- Request coalescing/collapsed forwarding at CDNs.
- TTL jitter in application caches (without violating HTTP directives).
- Rate limits/bulkheads/timeouts for revalidation.

Never build infinite stale fallbacks or fire 1,000 parallel background revalidations for the same key.

### 14.4. Invalidation after writes

An API mutation updates a product:

```text
PUT /v1/catalog/items/P-42  -> 200
GET /v1/catalog/items/P-42  -> previously cached for 300s
```

HTTP caches define invalidation rules for unsafe methods and associated URIs, yet applications must still check:

- Did the PUT request pass through the **same cache**? If it took another route, does the cache even know about the mutation?
- Does the CDN expose a purge/invalidation API?
- Do `Vary` variants, locales, or aggregate endpoints share the same resource dependency?
- Does post-write consistency demand read-your-writes?

Never rely on long TTLs in an isolated cache when business logic requires immediate visibility of updates. You may need event-driven invalidation, versioned URLs, explicit revalidation, or disabling caching for that data.

## 15. Special cases: HEAD, POST, Range, redirects, and errors

### 15.1. HEAD and cached GET metadata

HEAD normally returns the same representation-related response headers as GET **without a message body**. A cache can use HEAD to update metadata on a stored GET response under certain conditions; never treat a HEAD response as an empty JSON body overwriting saved GET data.

```http
HEAD /v1/catalog/items/P-42 HTTP/1.1

HTTP/1.1 200 OK
ETag: "v22"
Cache-Control: public, max-age=60
Content-Type: application/json
```

If HEAD returns a different ETag from the stored GET, the cache must invalidate/update per HTTP caching semantics; never attach v22 metadata to a v21 body.

### 15.2. POST is not "GET with a body"

HTTP allows caching POST responses under explicit conditions—such as **explicit freshness** and matching `Content-Location` per semantics—yet never assume any shared proxy supports replaying POSTs. Most real-world caches focus on GET/HEAD.

Specifically:

- Never cache payment/order creation responses.
- Never assume `POST + Cache-Control: max-age=60` suffices for every cache to reuse it like GET.
- If a provider wants to expose cacheable computation results, consider a new GET resource with a stable URI and explicit cache policy.
- HTTP POST has side effects and distinct retry/idempotency semantics that must not be inferred from GET cacheability.

### 15.3. HTTP 206 Partial Content and Range requests

A `GET` with `Range` requests a slice of a representation:

```http
GET /videos/tutorial.mp4 HTTP/1.1
Range: bytes=0-999

HTTP/1.1 206 Partial Content
Content-Range: bytes 0-999/100000
ETag: "file-v3"
```

A range-aware cache can store/combine partial responses under HTTP caching rules while checking validators and completeness. **Never take 1,000 bytes from a 206 and claim you hold all 100,000 bytes** merely because URI/ETag match.

When resuming downloads, `Range`/`If-Range` reads partial representations; it **differs** from resumable POST/PATCH uploads and carries risks if the file mutates between ranges.

### 15.4. Cached redirects can preserve stale routing

`301` or `308` responses carry default cacheability under HTTP semantics when conditions match. If an upstream changes endpoints while a cache keeps the old redirect, clients can be routed to an obsolete URL.

For service integration HTTP clients:

- Never auto-follow redirects to unapproved origins.
- Never forward Bearer tokens to another host.
- Evaluate how redirect caching impacts cache keys, authentication, and URI allowlists.
- Re-test 301/302/307/308 redirects after upgrading HTTP clients or proxies.
- Never use redirect caches as a substitute for service discovery/egress policies.

### 15.5. `Retry-After` is not a cache TTL

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

`Retry-After` tells callers how long to wait before the next request per response semantics; it is not equivalent to `Cache-Control: max-age=30`. Never cache 429 merely because `Retry-After` is present, and never use `Age` to compute retry backoff. Retries and caching are related policies with separate responsibilities.

## 16. Having an HTTP client ≠ having an automatic HTTP response cache

### 16.1. JDK HttpClient

JDK `java.net.http.HttpClient` provides runtime connection pooling, HTTP/1.1/HTTP/2, TLS, redirects, CookieHandler, and request body handling. It **does not provide a built-in automatic general-purpose HTTP response cache** handling `Cache-Control`, `Vary`, `304`, and freshness for every GET merely because you called:

```java
HttpClient client = HttpClient.newHttpClient();
client.send(request, HttpResponse.BodyHandlers.ofString());
```

If caching is required, options include:

- Placing a compliant HTTP cache in a controlled forward proxy/CDN.
- Using a vetted HTTP caching implementation.
- Or writing an **application cache** with a dedicated business contract; in that case, explicitly handle cache keys, freshness, validators, and security.

Never claim "JDK always sends requests to origin": requests can still be answered from proxy/CDN caches even when JDK has no local cache.

### 16.2. Spring RestClient/RestTemplate

Spring `RestClient` is a synchronous HTTP client API. Caching is not enabled automatically by `RestClient.builder()`, and exact behavior depends on `ClientHttpRequestFactory` and the underlying transport. A `ClientHttpRequestInterceptor` can implement caching, yet must be engineered as a real cache rather than storing Strings by URL.

### 16.3. Spring WebClient

`WebClient` is a reactive HTTP client; it uses a Reactor Netty connection pool, yet connection reuse **is not response reuse**. Calling `Mono.cache()` is also **not a standard HTTP cache**: it caches publisher signals per Reactor semantics without handling `Cache-Control`, `Age`, `Vary`, `Authorization`, or 304 metadata.

```java
// This is Reactor signal caching, NOT an RFC 9111 HTTP cache.
Mono<ProductDto> cachedPublisher =
        webClient.get()
                .uri("/v1/catalog/items/P-42")
                .retrieve()
                .bodyToMono(ProductDto.class)
                .cache(Duration.ofSeconds(60));
```

If this publisher is shared across principals/tenants, data can be reused across wrong scopes. `Mono.cache` also has specific semantics for success/error/empty signals; never treat it as equivalent to origin `Cache-Control`.

### 16.4. CookieStore and connection pools do not cache bodies

| Component | What does it hold? |
| --- | --- |
| HTTP connection pool | Sockets/connections for reuse, not JSON response bodies |
| JDK `CookieManager` | Cookie/session state; does not automatically save GET responses |
| Reactor Netty pool | HTTP connections; does not automatically save representations |
| Spring Cache abstraction | Application values keyed by application keys |
| HTTP cache implementation | Responses/metadata/freshness/revalidation/Vary/authorization rules |

Before implementing, explicitly designate **which layer owns caching**. When CDN, gateway, and app all run uncoordinated caches, diagnosing why stale data persists becomes difficult.

## 17. JDK HttpClient: illustrative conditional GET, not pretending to be a full cache engine

A client can save bandwidth by retaining a **verified representation** and sending validators on the next GET. This is a valuable practice, though the code below **does not implement a full RFC 9111 cache** (lacking Age, Vary variants, Authorization partitioning, eviction, 206, and concurrent writes).

### 17.1. DTO storing body and validators

```java
public record StoredCatalogItem(
        String json,
        String etag,
        String lastModified,
        String cacheControl) {}
```

A production implementation would add keys, tenant/principal scope if applicable, `Vary` data, `Date`, `Age`, request/response times, generation, and additional metadata. In this example, the object serves **a single fixed public resource**.

### 17.2. Sending If-None-Match and distinguishing 200/304

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class ConditionalCatalogClient {
    private final HttpClient http;
    private final URI uri;

    public ConditionalCatalogClient(HttpClient http, URI uri) {
        this.http = http;
        this.uri = uri; // URI comes from approved configuration.
    }

    public StoredCatalogItem revalidate(StoredCatalogItem previous)
            throws IOException, InterruptedException {
        HttpRequest.Builder builder = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET();

        if (previous != null
                && previous.etag() != null) {
            builder.header("If-None-Match", previous.etag());
        } else if (previous != null
                && previous.lastModified() != null) {
            builder.header(
                    "If-Modified-Since",
                    previous.lastModified());
        }

        HttpResponse<String> response = http.send(
                builder.build(),
                HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 304) {
            if (previous == null) {
                throw new IllegalStateException(
                        "304 without a stored representation");
            }
            // Keep old body; update present validator/cache metadata.
            return new StoredCatalogItem(
                    previous.json(),
                    response.headers().firstValue("ETag")
                            .orElse(previous.etag()),
                    response.headers().firstValue("Last-Modified")
                            .orElse(previous.lastModified()),
                    response.headers().firstValue("Cache-Control")
                            .orElse(previous.cacheControl()));
        }

        if (response.statusCode() == 200) {
            return new StoredCatalogItem(
                    response.body(),
                    response.headers().firstValue("ETag")
                            .orElse(null),
                    response.headers().firstValue("Last-Modified")
                            .orElse(null),
                    response.headers().firstValue("Cache-Control")
                            .orElse(null));
        }

        throw new IOException(
                "Unexpected catalog status: "
                + response.statusCode());
    }
}
```

### 17.3. Explaining what the code does and does not do

What the code does:

- Sends `GET` to the configured URI.
- If an ETag exists, sends `If-None-Match`; otherwise, if `Last-Modified` exists, sends `If-Modified-Since`.
- On 200, builds a new representation.
- On 304, **keeps the old body** and updates some returned metadata.
- Never saves a 304 body as an empty string.

What the code does **not** do:

- Evaluate cacheability or freshness using `Cache-Control`/`Date`/`Age`/`Expires`.
- Enforce `no-store`: **never store this object in a real system if the response specifies no-store**.
- Handle `Vary` or partition by tenant/Authorization.
- Merge all 304 metadata per the HTTP caching algorithm.
- Synchronize concurrent updates across multiple revalidations.
- Handle 404/429/503, retries, redirects, size limits, or trust policies.

**Therefore, this is an example of conditional HTTP requests, not a production-ready RFC 9111 cache implementation.**

### 17.4. Integrating with a real cache implementation

A proper full HTTP cache must track:

```text
primaryKey:
  target URI + method
varySelection:
  selected request headers + values
securityScope:
  private/shared + principal/tenant/audience policy
storedResponse:
  status + headers + body bytes/representation
validators:
  ETag + Last-Modified
timing:
  Date + Age + requestTime + responseTime + residentTime
state:
  generation + invalidation + freshness + concurrency control
```

Building all of these properly costs far more than a `Map<String, String>`. If you only need to cache business DTOs, define a separate **domain cache contract** rather than calling it an RFC-compliant HTTP cache before it meets the semantics.

## 18. Spring RestClient: checking status and ETag in a synchronous client

Spring `RestClient` can send request headers and inspect status/headers via `ResponseEntity`. Example **without automatic local caching**:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

public final class RestCatalogGateway {
    private final RestClient rest;

    public RestCatalogGateway(RestClient rest) {
        this.rest = rest;
    }

    public ResponseEntity<String> conditionalRead(
            String sku, String previousEtag) {
        return rest.get()
                .uri("/v1/catalog/items/{sku}", sku)
                .headers(headers -> {
                    headers.setAccept(
                            java.util.List.of(
                                    org.springframework.http.MediaType
                                            .APPLICATION_JSON));
                    if (previousEtag != null) {
                        headers.set(
                                HttpHeaders.IF_NONE_MATCH,
                                previousEtag);
                    }
                })
                .retrieve()
                .toEntity(String.class);
    }
}
```

Caller handling:

```java
ResponseEntity<String> response =
        gateway.conditionalRead("P-42", oldEtag);

if (response.getStatusCode().value() == 304) {
    // Use matching cached body; NEVER overwrite with body=null.
    // Revalidation metadata must merge per cache policy.
} else if (response.getStatusCode().value() == 200) {
    // New body present; evaluate Cache-Control/Vary/scope before storing.
} else {
    // 4xx/5xx usually go through default RestClient exception handling.
}
```

`RestClient.retrieve()` applies default error handling for HTTP 4xx/5xx; 304 is not 4xx/5xx, though exact behavior should be verified per version/request factory. `toEntity(String.class)` makes distinguishing statuses and inspecting headers easier than calling `body(String.class)`.

### 18.1. When a personal API returns no-store

An application must not insert a response into an application HTTP cache solely because it received `200`. Before wiring a generic caching interceptor, inspect:

```http
Cache-Control: private, no-store
```

When `no-store` appears, **do not store the response in an HTTP cache**. If business logic deliberately persists data in a database for other purposes, that falls under separate data-retention/access-control rules—never assume `Cache-Control` manages it automatically.

### 18.2. Do not add request Cache-Control to override origin policy

```java
rest.get()
    .uri("/v1/catalog/items/P-42")
    .header(HttpHeaders.CACHE_CONTROL, "no-cache");
```

This header is a **request directive**, instructing intermediaries to revalidate; it does not force the origin to switch its response `Cache-Control` to `no-cache`, does not give the client a body cache, and does not replace service-side access control.

## 19. Spring WebClient: reactive conditional GET without blocking the event loop

When distinguishing a bodyless 304 from a 200 with JSON, `exchangeToMono` expresses status-driven branching cleanly:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

sealed interface ConditionalCatalogResult
        permits CatalogUnchanged, CatalogModified {}

record CatalogUnchanged(
        String etag, String cacheControl)
        implements ConditionalCatalogResult {}

record CatalogModified(
        String body, String etag, String cacheControl)
        implements ConditionalCatalogResult {}

public final class ReactiveCatalogGateway {
    private final WebClient client;

    public ReactiveCatalogGateway(WebClient client) {
        this.client = client;
    }

    public Mono<ConditionalCatalogResult> revalidate(
            String sku, String previousEtag) {
        return client.get()
                .uri("/v1/catalog/items/{sku}", sku)
                .headers(headers -> {
                    if (previousEtag != null) {
                        headers.set(
                                HttpHeaders.IF_NONE_MATCH,
                                previousEtag);
                    }
                })
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();
                    HttpHeaders h = response.headers().asHttpHeaders();
                    String etag = h.getETag();
                    String policy = h.getFirst(
                            HttpHeaders.CACHE_CONTROL);

                    if (status == 304) {
                        return Mono.just(
                                new CatalogUnchanged(etag, policy));
                    }
                    if (status == 200) {
                        return response.bodyToMono(String.class)
                                .<ConditionalCatalogResult>map(
                                        body -> new CatalogModified(
                                                body, etag, policy));
                    }
                    return response.createException()
                            .flatMap(Mono::error);
                });
    }
}
```

**Explanation:**

- `exchangeToMono` lets you branch on status before attempting body decoding.
- `304` emits an **unchanged** signal so the cache layer retains the old body and handles metadata.
- `200` decodes the new body; unexpected empty bodies must be checked per API contract.
- Other statuses convert into WebClient error signals.
- Never call `block()` on the WebFlux event loop.
- `exchangeToMono` manages releasing unconsumed bodies per WebClient semantics once the publisher completes; with lower-level APIs or custom streaming bodies, still verify release/discard behavior.

### 19.1. Do not call `subscribe()` yourself to "refresh cache"

Anti-pattern:

```java
Mono<ConditionalCatalogResult> pending =
        gateway.revalidate("P-42", previousEtag);

pending.subscribe();    // Fire-and-forget lacking ownership.
return pending;         // Framework subscribes a second time.
```

Two subscriptions to a cold Mono normally trigger **two HTTP GETs**. Revalidation requires clear lifecycle/ownership with per-key single-flight if multiple requests await the same entry.

### 19.2. `Mono.cache(Duration)` does not honor HTTP directives

```java
Mono<ProductDto> product =
        sourceMono.cache(Duration.ofMinutes(5));
```

This retains and replays a Reactor signal rather than caching metadata by `Age`/`Date`/`max-age` or partitioning by `Vary`. If the source returns 401/500/error, signal caching follows its own semantics; avoid unintentionally caching errors and partition by caller identity.

### 19.3. Deadlines and revalidation

Revalidation must not hold an entire inbound request indefinitely. Enforce:

- Connect/response timeouts on the WebClient connector.
- An overall deadline covering auth token acquisition, network, revalidation, and decoding.
- Retries only for transient transport/HTTP failures on idempotent GETs, with jitter and retry budgets.
- Never blindly retry `CallNotPermittedException`/`BulkheadFullException`.
- When the deadline expires, cancel the HTTP subscription and emit the appropriate outcome/fallback per business policy.
- Never serve stale personal/account data upon origin errors when caching policy forbids it.

## 20. OkHttp and Apache HttpClient 5: caching is a separate component

### 20.1. OkHttp Cache (illustrative)

With OkHttp, a disk cache can be configured on the client:

```java
import java.io.File;
import java.io.IOException;
import okhttp3.Cache;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

File directory = new File("/var/app/cache/http-public");
Cache cache = new Cache(directory, 20L * 1024 * 1024);

OkHttpClient http = new OkHttpClient.Builder()
        .cache(cache)
        .build();

Request request = new Request.Builder()
        .url("https://catalog.partner.example/v1/public/items/P-42")
        .get()
        .build();

try (Response response = http.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException("HTTP " + response.code());
    }
    String json = response.body() == null
            ? ""
            : response.body().string();
    // Cache uses HTTP response headers; never bypass privacy/scope.
}
```

Notes:

- `Cache` requires lifecycle management and dedicated filesystem directory permissions; never share the same directory across multiple cache instances/processes unless supported by the library.
- For private data, never place responses into a cache shared across multiple principals/tenants.
- Never assume having a disk cache automatically supports every extension or stale policy.
- `Response.cacheResponse()` and `networkResponse()` in OkHttp distinguish cache vs. network contributions; 304 revalidation can populate both cached representation and network validation.
- Always close response bodies so connections are released.
- Select library/versions per your BOM and security patch policy.

If client-side HTTP caching is not needed, do not attach `Cache` merely to "test performance," because storing data on disk introduces privacy and data-retention risks.

### 20.2. Apache HttpClient 5

Apache HttpClient 5 can be used as an HTTP transport with pooling/TLS/redirects. **HTTP response caching usually requires a dedicated caching module/layer**; using `CloseableHttpClient` does not automatically cache every GET. When choosing a caching implementation, inspect:

- Module/version compatibility with HC5 core and the request factory.
- Cache key/Vary/Authorization handling.
- Disk/memory storage, eviction, and max object sizes.
- Age/Date/Expires/max-age/s-maxage, 304 merging, and heuristic policies.
- Invalidation on unsafe methods.
- Security and egress boundaries.

A connection pool of 100 keep-alive connections **does not replace** a response cache; it reuses sockets, not JSON bodies.

## 21. Observing HTTP caching at client, proxy, and origin

### 21.1. Never measure only "200 responses"

A caller can observe HTTP 200 in all three situations:

1. Origin actually returned HTTP 200, and the client downloaded the body over the network.
2. A shared cache served a fresh stored 200 without calling origin.
3. A shared cache revalidated with origin (origin returned 304) and served the stored 200 to the caller.

Measuring only client-side status makes all three look like identical successes even though latency, upstream load, cache hits, and freshness differ drastically.

### 21.2. Useful metrics

| Metric/event | Meaning |
| --- | --- |
| `logical_requests_total` | Count of application-level operations |
| `http_attempts_total` | Count of HTTP attempts at the connector |
| `cache_hit_total` | Responses served entirely from cache |
| `cache_miss_total` | No matching stored entry found |
| `cache_revalidation_total` | Conditional requests sent upstream |
| `cache_revalidation_304_total` | Origin confirmed representation unchanged |
| `cache_stale_served_total` | Stale responses served per policy |
| `cache_bypass_total` | Requests bypassed due to policy, auth, no-store, or explicit request |
| `cache_eviction_total` | Evicted due to capacity/TTL/custom rules |
| `age_seconds` | Estimated response age per observed cache |
| `remaining_freshness_seconds` | Remaining freshness from lifetime and current age |
| `origin_requests_total` | Actual requests reaching origin, measured at server or proxy |
| `conditional_status_304_total` | Actual 304s received from origin |

Metric names in the table are **suggestions**, not standard meter names built into every SDK. Use the real names from Micrometer/CDN/Envoy/OkHttp and bound label cardinality.

### 21.3. Diagnostic cache headers

- `Age`: estimated response age forwarded by a cache intermediary.
- `Date`: reference timestamp.
- `Cache-Control`, `Expires`: freshness policy.
- `ETag`, `Last-Modified`: validators.
- `Vary`: selection by request headers.
- `Cache-Status`: implemented by some caches/gateways to describe how a response was served, per standard and vendor support.
- `Via`: added by some proxies to describe intermediaries per HTTP semantics.
- Vendor headers like `X-Cache` can be helpful yet **are not uniformly standardized**; never hard-code business logic on one vendor's `"HIT"` string.

### 21.4. Cache hits must never replace authentication

If the origin checks permissions on GET, yet a proxy serves a cached response **before authz is properly enforced**, a new caller can receive another user's old data. Tracing must clarify where authentication decisions happen and whether cache selection partitions by security scope.

### 21.5. Never record URLs containing secrets in metrics/logs

URLs carrying `token`, `signature`, `key` query parameters or PII create high-cardinality labels and leak data if logged verbatim:

```json
{
  "operation": "catalog.read",
  "cache_layer": "shared-gateway",
  "cache_outcome": "revalidated",
  "http_status_to_caller": 200,
  "origin_validation_status": 304,
  "age_seconds": 15,
  "freshness_lifetime_seconds": 120,
  "target_alias": "catalog-partner",
  "request_id": "redacted-correlation-id"
}
```

Use service aliases and route templates, never raw Authorization, Cookies, session IDs, signed URLs, secret-bearing ETags, or full response bodies. `ETag` is typically opaque; do not assume it is non-sensitive in logs.

### 21.6. A high cache hit ratio is not an absolute goal

A high hit ratio can come from an overly long TTL serving stale pricing/inventory. Certain data must always be fresh or never stored. Monitor simultaneously:

- Hit/miss/revalidate/304.
- End-to-end p95/p99 latency.
- Origin load and error rates.
- Business freshness violations and read-your-writes correctness.
- Stale responses served during outages.
- Security incidents/cross-tenant leakage.

**Performance is only one dimension of cache design; correctness and privacy must be protected first.**

## 22. Testing freshness math without the network

Before testing HTTP connectors, extract `current_age` calculation into a testable pure function. The function below uses the quantities from section 7 and assumes **valid timestamps/headers are already parsed**:

```java
import java.time.Duration;
import java.time.Instant;

public final class CacheAgeMath {
    private CacheAgeMath() {}

    public static long currentAgeSeconds(
            Instant requestTime,
            Instant responseTime,
            Instant dateValue,
            long ageValueSeconds,
            Instant now) {

        long apparentAge = Math.max(0,
                Duration.between(
                        dateValue, responseTime).toSeconds());
        long responseDelay = Math.max(0,
                Duration.between(
                        requestTime, responseTime).toSeconds());
        long correctedAgeValue =
                Math.max(0, ageValueSeconds) + responseDelay;
        long correctedInitialAge =
                Math.max(apparentAge, correctedAgeValue);
        long residentTime = Math.max(0,
                Duration.between(
                        responseTime, now).toSeconds());

        return correctedInitialAge + residentTime;
    }

    public static boolean fresh(
            long currentAgeSeconds,
            long freshnessLifetimeSeconds) {
        return currentAgeSeconds < freshnessLifetimeSeconds;
    }
}
```

This helper does not handle parsing `Cache-Control`, malformed/duplicate directives, missing `Date`, huge ages, or integer overflow; a production cache must handle HTTP semantics properly and cap untrusted values. The goal here is **testing the formula**, not replacing a caching library.

### 22.1. JUnit verifying the 51-second Age example

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class CacheAgeMathTest {
    @Test
    void ageIncludesUpstreamAgeTransitAndResidentTime() {
        Instant date = Instant.parse(
                "2026-12-11T10:00:00Z");
        Instant request = Instant.parse(
                "2026-12-11T10:00:01Z");
        Instant response = Instant.parse(
                "2026-12-11T10:00:02Z");
        Instant now = Instant.parse(
                "2026-12-11T10:00:22Z");

        long currentAge = CacheAgeMath.currentAgeSeconds(
                request, response, date, 30, now);

        assertEquals(51, currentAge);
        assertTrue(CacheAgeMath.fresh(currentAge, 60));
        assertFalse(CacheAgeMath.fresh(currentAge, 30));
    }
}
```

This is a deterministic unit test without `Thread.sleep` or network calls. It demonstrates summing upstream `Age`, network response delay, and resident time using the chosen formula.

### 22.2. Testing s-maxage/max-age/Expires precedence

Design a dedicated test suite for the parser/freshness policy:

```text
Headers:
  Date: 10:00 GMT
  Expires: 11:00 GMT
  Cache-Control: public, max-age=600, s-maxage=60
  Age: 45

Expected:
  shared lifetime = 60s
  private lifetime = 600s
  Expires is not selected
  at age 45:
    shared remaining ≈ 15s
    private remaining ≈ 555s
```

Specifically test cases such as:

- Missing `Date` or malformed `Expires`.
- Missing, invalid, or out-of-range `Age`.
- Repeated/conflicting `Cache-Control` directives.
- `no-store` and `private` appearing together.
- `no-cache` with `ETag`: storable, yet never reused before revalidation.
- `max-age=0` and `must-revalidate`.
- Past `Expires` alongside valid `max-age`.

Never design parsers with naive `split(",")` when quoted field values/extension parameters can appear; use an implementation conforming to HTTP field grammar.

## 23. Testing JDK HttpClient: 200 -> conditional GET -> 304

A reliable test runs an actual loopback HTTP server, verifying **request headers and statuses** rather than only mocking Java methods.

### 23.1. JUnit + JDK HttpServer

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class ConditionalCatalogClientHttpTest {
    @Test
    void conditionalGetKeepsOldBodyOn304AndRefreshesOn200()
            throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        AtomicInteger requests = new AtomicInteger();
        AtomicReference<String> currentEtag =
                new AtomicReference<>("\"v1\"");
        AtomicReference<String> currentBody =
                new AtomicReference<>("{\"name\":\"v1\"}");

        server.createContext("/catalog", exchange -> {
            try {
                requests.incrementAndGet();
                String actualValidator =
                        exchange.getRequestHeaders()
                                .getFirst("If-None-Match");

                exchange.getResponseHeaders()
                        .set("ETag", currentEtag.get());
                exchange.getResponseHeaders()
                        .set("Cache-Control",
                                "public, max-age=30");

                if (currentEtag.get().equals(actualValidator)) {
                    exchange.sendResponseHeaders(304, -1);
                } else {
                    byte[] body = currentBody.get()
                            .getBytes(StandardCharsets.UTF_8);
                    exchange.getResponseHeaders().set(
                            "Content-Type", "application/json");
                    exchange.sendResponseHeaders(
                            200, body.length);
                    exchange.getResponseBody().write(body);
                }
            } finally {
                exchange.close();
            }
        });
        server.start();

        try {
            URI uri = URI.create(
                    "http://127.0.0.1:"
                    + server.getAddress().getPort()
                    + "/catalog");
            HttpClient http = HttpClient.newBuilder()
                    .followRedirects(
                            HttpClient.Redirect.NEVER)
                    .build();
            ConditionalCatalogClient gateway =
                    new ConditionalCatalogClient(http, uri);

            StoredCatalogItem first =
                    gateway.revalidate(null);
            assertEquals("{\"name\":\"v1\"}", first.json());
            assertEquals("\"v1\"", first.etag());

            StoredCatalogItem unchanged =
                    gateway.revalidate(first);
            assertEquals(first.json(), unchanged.json());
            assertEquals(2, requests.get());

            // Simulate change at origin.
            currentEtag.set("\"v2\"");
            currentBody.set("{\"name\":\"v2\"}");
            StoredCatalogItem changed =
                    gateway.revalidate(unchanged);
            assertEquals("{\"name\":\"v2\"}", changed.json());
            assertEquals("\"v2\"", changed.etag());
            assertEquals(3, requests.get());
        } finally {
            server.stop(0);
        }
    }
}
```

**What the test proves:** for a public resource, the first GET receives 200/body/ETag; the second GET sends the validator, receives 304, and preserves the body; when origin changes ETag, the next GET receives 200/new body.

**What the test does not prove:** automatic HTTP caching, accurate Age/Expires math, Vary variants, shared cache security, proxy caching, no-store retention, or concurrent revalidation. It tests only the example's **conditional GET logic**.

### 23.2. Control case without ETag or Last-Modified

If the origin emits no validator, the client lacks a useful `If-None-Match`/`If-Modified-Since` to revalidate. The cache must re-fetch a full response when stale. Test:

```text
Origin 200:
  Cache-Control: max-age=0
  (no ETag, no Last-Modified)

Expected:
  - Client cannot create a meaningful conditional validator.
  - On required refresh, fetch a full representation.
  - Do not invent an ETag from local JSON bytes and assume origin understands it.
```

### 23.3. 304 without a stored entry

If the app keeps an ETag yet lost the body after a restart, test the server returning 304 for the validator:

```text
Client storage:
  etag="v1"
  body=null
Server:
  304 Not Modified

Expected:
  - Do not return body=null as successful JSON.
  - Perform unconditional GET within deadline or report cache-state error.
  - Never loop indefinitely between missing body and 304.
```

## 24. Testing a real cache: OkHttp + MockWebServer + Vary

To prove a **cache implementation** genuinely reuses responses without calling origin, you can use OkHttp's disk cache in an isolated test. Example with OkHttp 4.x, MockWebServer 4.x, and JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Path;
import okhttp3.Cache;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class CacheVaryHttpTest {
    @TempDir Path tempDir;

    @Test
    void reusesViButNotEnRepresentation() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Cache-Control",
                        "public, max-age=60")
                .addHeader("Vary", "Accept-Language")
                .setBody("{\"lang\":\"vi\"}"));
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Cache-Control",
                        "public, max-age=60")
                .addHeader("Vary", "Accept-Language")
                .setBody("{\"lang\":\"en\"}"));
        server.start();

        Cache cache = new Cache(
                tempDir.resolve("http-cache").toFile(),
                5L * 1024 * 1024);
        OkHttpClient client = new OkHttpClient.Builder()
                .cache(cache)
                .build();

        try {
            String url = server.url("/catalog").toString();
            Request vi = new Request.Builder()
                    .url(url)
                    .header("Accept-Language", "vi")
                    .build();
            Request en = new Request.Builder()
                    .url(url)
                    .header("Accept-Language", "en")
                    .build();

            try (Response a = client.newCall(vi).execute()) {
                assertEquals(200, a.code());
                assertEquals("{\"lang\":\"vi\"}",
                        a.body().string());
            }
            try (Response b = client.newCall(vi).execute()) {
                assertEquals(200, b.code());
                assertEquals("{\"lang\":\"vi\"}",
                        b.body().string());
                assertNotNull(b.cacheResponse());
            }
            try (Response c = client.newCall(en).execute()) {
                assertEquals(200, c.code());
                assertEquals("{\"lang\":\"en\"}",
                        c.body().string());
            }

            // Only 2 HTTP requests hit the mock server.
            assertEquals(2, server.getRequestCount());
        } finally {
            cache.close();
            server.shutdown();
        }
    }
}
```

In this test:

- First `vi` request: network miss; cache stores the response.
- Second `vi` request: fresh cache hit; origin **receives no** second HTTP request.
- `en` request: `Vary: Accept-Language` does not match the stored `vi` representation, so it goes to the network.

Do not extrapolate from this test that every CDN/shared cache is protected. OkHttp cache is a **local client cache**, not simulating a shared proxy serving multiple users, Authorization policies, or gateway rewrites.

### 24.1. Testing no-store

Another fixture:

```text
Response #1:
  HTTP 200
  Cache-Control: no-store
  Body: {"version":1}

Response #2:
  HTTP 200
  Cache-Control: no-store
  Body: {"version":2}

Client:
  two identical GETs, same configured OkHttp disk cache

Expected:
  - Second GET receives version 2.
  - Origin requestCount == 2.
  - No first response stored for reuse by compliant cache.
```

### 24.2. Testing private and user isolation

Do not test `Cache-Control: private` only with OkHttp's local cache and declare shared caches safe. Use an HTTP proxy/CDN fixture or real staging environment:

1. Caller A with its own token requests `/account/summary`.
2. Caller B with its own token calls the same URL with different headers.
3. Response A contains unique data for A.
4. Shared cache **must not** store/reuse A's response for B when `private`/`no-store` applies.
5. Verify upstream authentication and logs/cache status, not only the final HTTP status.
6. If `Set-Cookie` is present, verify cookies/sessions do not leak via cache.
7. Repeat with `Vary: Authorization` and misconfigured caches to ensure tests catch leaks.

### 24.3. Testing 304 from origin yet 200 to caller

With a cache implementation supporting ETag:

```text
Origin response #1: 200, ETag "v1", max-age=0, body B
Caller request #1: receives 200, body B
Caller request #2: same URI
Cache -> origin: If-None-Match "v1"
Origin response #2: 304 Not Modified, Cache-Control max-age=60
Caller request #2: receives stored body B (often as 200 response)
Origin requestCount == 2
Bytes downloaded from origin on validation << full body length
```

Inspect `Age`/freshness metadata after 304, not only the body. The 304 response carries no new representation body, yet the caller may receive a **cache-served 200 representation**.

### 24.4. Testing stale-on-error if permitted by policy

If `stale-if-error` is enabled and observable:

```text
Origin #1: 200, public, max-age=1, stale-if-error=30
Wait until stale using fake clock / deterministic scheduler if possible
Origin #2: 503

Expected:
  - Cache may serve stored body during allowed stale-if-error window.
  - Mark response degraded/stale in observability.
  - After stale window, cache must not serve stale merely by wishful thinking.
```

Avoid testing with `Thread.sleep` right near the TTL edge in CI if you can use a fake clock or stable margin. Exact `stale-if-error` handling also depends on implementation and other directives; never treat a cache lacking extension support as an automatic HTTP protocol violation.

## 25. Response caching conditions and failure testing matrix

| Scenario | Origin headers/status | Expected cache action |
| --- | --- | --- |
| Fresh public catalog | 200, `public, max-age=120` | May store and reuse while fresh |
| Hidden/private from shared cache | 200, `private, max-age=60` | Shared cache must not store; private cache may |
| Do not store | 200, `no-store` | Do not store representation in HTTP cache |
| Always revalidate | 200, `no-cache`, ETag | May store, yet must validate before reuse |
| Different shared vs. client TTL | 200, `max-age=600, s-maxage=30` | Shared lifetime 30s; private 600s |
| Expires wins without Cache-Control freshness | Valid `Date` + `Expires` | Lifetime computed from those timestamps |
| Cache-Control beats Expires | `max-age=60`, `Expires` 1 hour later | Use 60s, not 1 hour |
| Age exceeds max-age | `max-age=60, Age: 90` | Stale; check revalidation/serve-stale allowance |
| Missing Age | Old `Date` | Do not assume fresh; compute age from metadata |
| Stale + ETag | `If-None-Match` -> 304 | Keep old body, update metadata accurately |
| Stale + Last-Modified | `If-Modified-Since` -> 304 | Keep old body after validation |
| ETag changed | Conditional GET -> 200 new body | Replace representation and corresponding metadata |
| 304 yet entry evicted | 304 without stored body | Never return empty success; unconditional fetch or error |
| Vary by language | `Vary: Accept-Language` | Never mix vi/en variants |
| Vary by encoding | `Vary: Accept-Encoding` | Never serve gzip body to non-supporting client |
| `Vary: *` | 200 + `Vary: *` | Do not match stored response for ordinary reuse |
| Authenticated request | `Authorization` and private data | Never shared-store/reuse against policy |
| Set-Cookie with public caching | 200, `Set-Cookie`, `public` | **Security review**: cookies do not forbid caching automatically |
| 404 negative cache | 404 + freshness | May retain 404; check TTL after resource creation |
| 302 redirect | `302` without explicit freshness | Do not assume default cacheability |
| 301/308 redirect | Default cacheability | Cacheable, yet destination policy must be verified |
| 206 partial | `Content-Range` | Never treat partial body as full resource |
| 429 + Retry-After | 429, `Retry-After: 30` | Retry delay ≠ freshness TTL |
| 503 with stale-if-error entry | Origin failure | Serve stale only within allowed window/policy |
| 503 under strict must-revalidate | Stored response already stale | Never serve stale against directive |
| GET with request no-cache | `Cache-Control: no-cache` | Revalidate rather than reusing unvalidated entry |
| GET with only-if-cached | Request `only-if-cached` | Do not hit origin; if unsatisfied, may return 504 |
| PUT modifying item | Unsafe request + related caches | Invalidation/revalidation per HTTP rules and architecture |
| Shared cache wrong tenant key | Tenant A/B same URI | Never return A's data to B |
| Concurrent 200/304 | Two racing revalidations | Never overwrite newer entry with old metadata |

### 25.1. Origin errors differ from local cache states

To investigate accurately, distinguish:

```text
ORIGIN_503            : Origin actually returned HTTP 503
REVALIDATION_304      : Origin confirmed representation unchanged
CACHE_MISS            : No matching stored entry found
CACHE_STALE           : Entry exists but is ineligible for direct reuse
LOCAL_CACHE_ERROR     : Cache store/disk/serialization error
CACHE_POLICY_BYPASS   : no-store/private/auth/no-cache policy
PROXY_DENIED          : Gateway/egress policy rejected; no origin response
UPSTREAM_TIMEOUT      : HTTP transport timeout calling origin
```

Never lump `CACHE_STALE` into "origin down" or treat `304` as an HTTP error. A `504` response can come from an intermediary due to `only-if-cached` or proxy timeout; identify which layer generated the status.

### 25.2. Test with the exact proxy/CDN you will deploy

MockWebServer/HttpServer verify headers and Java flows. However, if production uses a CDN or gateway response cache, run integration tests against the **same proxy/cache type**:

1. Verify default behavior for statuses 200, 404, 301, 302.
2. Verify `s-maxage` vs. `max-age` across shared/private caches.
3. Verify `Authorization` and `Cookie` cause zero cross-user leakage.
4. Verify `Vary: Accept-Language, Accept-Encoding`.
5. Verify `Age` updates when served from cache.
6. Verify 304 merging/cache revalidation and ETag transitions.
7. Verify mutations or purges invalidate exact variants.
8. Verify stale extensions activate only within permitted thresholds.
9. Verify policies are not broken by route overrides/normalization/regexes.
10. Measure actual network request counts at the origin rather than inferring from caller statuses.

## 26. Common anti-patterns

### 26.1. "no-cache means do not store"

```http
Cache-Control: no-cache
```

**Wrong:** "Enabled no-cache so browsers/CDNs won't store the data."  
**Right:** Caches may store it; before reuse they must revalidate. If policy forbids storing, use `no-store`.

### 26.2. "private means browsers do not retain it"

```http
Cache-Control: private, max-age=3600
```

**Wrong:** "private blocks all caching."  
**Right:** Shared caches do not store it, yet private caches may retain the body for an hour while freshness conditions hold. Use `no-store` for sensitive content that must not be stored.

### 26.3. "Age 90, max-age 120 means 120 seconds left"

**Wrong:** TTL resets every time a client receives the response.  
**Right:** Age is elapsed time per HTTP caching; 120s lifetime minus ~90s current age leaves roughly 30 seconds (before adjustments).

### 26.4. "Expires always beats max-age"

```http
Date: Fri, 11 Dec 2026 03:00:00 GMT
Expires: Fri, 11 Dec 2026 04:00:00 GMT
Cache-Control: max-age=60
```

**Wrong:** Cache stays fresh until 04:00.  
**Right:** `max-age=60` is explicit freshness taking precedence over `Expires`.

### 26.5. "Put public on endpoints with Bearer tokens to speed up the CDN"

This can leak data across principals, tenants, and scopes. Shared-cache rules around `Authorization` are protocol semantics, **not** a substitute for access control audits. Choose cache policies based on sensitivity, partitioning, and provider contracts.

### 26.6. "With Set-Cookie, caches automatically treat it as private"

There is no blanket HTTP rule forbidding caching on every `Set-Cookie` response. Emit proper `private`/`no-store` directives and test shared proxies/CDNs.

### 26.7. "Same URL means identical response"

`Vary: Accept-Language` or `Vary: Accept-Encoding` produces distinct representations. Tenant/resource permissions can demand stronger partitioning than Vary. Path-only cache keys are dangerous.

### 26.8. "304 should save an empty body"

`304` confirms the stored representation has not changed and carries no new body. Retain the old body and merge metadata accurately. If the body was evicted, run an unconditional GET or raise an error.

### 26.9. "If ETag matches, no need to check principal/variant"

ETag is an origin-generated validator for a representation. It does not prove the caller is authorized to read the resource, does not replace `Vary`, and does not replace authorization.

### 26.10. "I set Cache-Control, yet JDK HttpClient still calls again"

Raw JDK HttpClient has no built-in general-purpose HTTP response cache. The header only takes effect if an actual cache is deployed on the client or an intermediary.

### 26.11. "Mono.cache equals HTTP Cache-Control"

Reactor `Mono.cache` holds publisher signals and does not honor HTTP freshness/304/Vary/Authorization. Using it can share sensitive DTOs or cache errors unintentionally.

### 26.12. "404 doesn't need caching or can be cached indefinitely"

404 is cacheable per semantics, causing negative caching when the resource is created later. Pick TTL/invalidation aligned with the resource lifecycle.

### 26.13. "stale-if-error lets us serve old data forever"

The extension has finite windows and policies; shared/private restrictions, revalidation directives, and business consistency still apply. Never use indefinite stale fallbacks for payment or stock-reservation decisions.

### 26.14. "Response Age header from the CDN is all we need"

Age may be missing or require adjustment for network delay, `Date`, and resident time. Proxy layers may behave differently; accuracy requires implementing the right algorithm.

### 26.15. "A cache hit means TLS/auth are no longer needed"

No. Caching never replaces network security, origin authorization, tenant isolation, TLS/mTLS, or egress policies. If a cache serves responses before valid authz, that is a design flaw.

### 26.16. "A successful PUT automatically clears every CDN cache everywhere"

HTTP caches have invalidation rules, yet mutation paths, cache topologies, and related URLs may diverge. Verify purging/versioning/invalidation on real CDNs/gateways, especially for aggregate resources and `Vary` variants.

### 26.17. "Enabling caching at the proxy is enough; no tests needed"

CDNs may normalize queries, strip headers, or override TTLs; rules can accidentally make private data public. Run negative tests with two principals/tenants, cookies, and authorization.

### 26.18. "Cached 206 can satisfy a full GET"

A partial response holds only one byte range. It cannot substitute for a full body unless all ranges are assembled cleanly with matching validators and range cache semantics.

## 27. Worked scenario exercises with answers

### Case A — max-age and Age

Origin sends `Cache-Control: public, max-age=180`. A shared cache returns `Age: 150`. Ignore small network delays.

**Answer:** Remaining freshness is roughly 30 seconds, not 180 seconds. Afterward, revalidation/fresh fetch or eligible stale serving is required.

### Case B — s-maxage and browser

Response contains:

```http
Cache-Control: public, max-age=1200, s-maxage=45
```

**Answer:** Shared cache freshness lifetime is 45 seconds; private cache is 1200 seconds. Never use `s-maxage` to give browsers a shorter TTL than `max-age`.

### Case C — Expires differing from max-age

`Date` 10:00, `Expires` 11:00, `Cache-Control: max-age=90`.

**Answer:** For private/shared caches without `s-maxage`, freshness lifetime uses `max-age=90`, not one hour.

### Case D — no-cache and no-store

A profile API requires client revalidation every time while allowing private caches to retain representations; a refresh-token API forbids HTTP caches from storing anything.

**Answer:** Profile can use `private, no-cache` if security policy allows; the token endpoint uses `no-store` (optionally with `private`, though `no-store` is central). HTTPS and secret redaction remain mandatory.

### Case E — 304 after cache eviction

The app holds only ETag `"v5"`, while the body was evicted. Conditional GET returns 304.

**Answer:** Cannot reconstruct representation from 304. Send an unconditional GET within deadline or return a cache-state error; never return an empty body.

### Case F — Vary by language

Two GETs hit the same URI, one with `Accept-Language: vi` and the other with `Accept-Language: en`. Response has `Vary: Accept-Language`.

**Answer:** Cache must keep/compare variants and never reuse the Vietnamese body for English requests. A path-only application cache is wrong.

### Case G — Cookies and public responses

`GET /account/summary` returns user A's info alongside `Set-Cookie` and `Cache-Control: public, max-age=300`.

**Answer:** Shared-cache leak risk. `Set-Cookie` does not automatically block caching. Fix origin policy—typically `private, no-store` for sensitive data—and test A/B through the shared proxy.

### Case H — 404 right after resource creation

At 09:00 `GET /items/new` returns 404 cached for 10 minutes. At 09:02 admin creates the resource. At 09:03 GET still returns 404.

**Answer:** Negative caching. Adjust 404 TTL, post-create cache invalidation, revalidation, or `no-store` for fast-creation lifecycles.

### Case I — 503 and stale-if-error

Cache holds a stored public catalog entry `max-age=60, stale-if-error=120`. The entry is 90 seconds old. Origin returns 503.

**Answer:** The entry is 30 seconds stale, within the 120-second `stale-if-error` window. Supporting caches **may** serve stale if no other directive forbids it; emit a degraded metric. Never apply to data requiring strict freshness.

### Case J — must-revalidate while offline

Entry has `max-age=30, must-revalidate` and is stale; origin is unreachable.

**Answer:** Never serve stale violating `must-revalidate`. Return an error or apply a separate transparent business fallback—never pretend it is a valid HTTP cache hit.

### Case K — JDK HttpClient misses cache

Two identical GETs on the same `HttpClient`; origin returns `Cache-Control: max-age=300`, yet origin request count is two.

**Answer:** Raw JDK HttpClient does not automatically store an HTTP response cache. Add a cache implementation or proxy; this is not a `Cache-Control` bug.

### Case L — Age 0 yet old Date

Response returns `Age: 0` while `Date` is hours in the past. Cache proxy/client records request/response timestamps.

**Answer:** Never see `Age: 0` and conclude fresh. Compute current age from `apparent_age`, `response_delay`, `corrected_initial_age`, and `resident_time`; investigate clock skew and upstream behavior.

### Case M — Conditional GET across two tenants

Cache A and B share a URI; A's validator is `"v1"`. Tenant B sends `If-None-Match: "v1"` and the server returns 304 without checking scope.

**Answer:** B must never receive A's body; authorization, tenant partitioning, and validator selection must bind strictly. Never let ETag substitute for authentication. Treat as a security incident requiring investigation.

### Case N — High CDN hit ratio yet wrong pricing

Catalog has `max-age=3600`. Promotional prices change multiple times per hour, and orders calculate totals from cached data.

**Answer:** TTL mismatches business freshness; separate public catalog metadata from pricing/checkout validation, using short TTLs/revalidation/invalidation or `no-store` for pricing decisions. Hit ratio is not the sole KPI.

### Case O — 206 response for file download

Client cached `206 Content-Range: bytes 0-999/50000`, then receives a full GET for the URI.

**Answer:** A 206 lacks the bytes to answer a full GET. Only combine ranges under cache/range rules when complete and validators align; otherwise fetch full or missing ranges.

### Case P — Retries and caching 429

Origin returns 429 with `Retry-After: 30`. A developer wants to cache the response for 30 seconds and auto-retry after 1 second.

**Answer:** `Retry-After` is not a TTL; do not cache 429 as an ordinary representation. Retry policies must honor server-requested wait time, deadlines, retry budgets, and idempotency.

### Case Q — HTTP cache sees 304 yet caller gets 200

Proxy holds a cached 200 and ETag; proxy sends conditional GET to origin and gets 304. Client receives 200.

**Answer:** Completely valid: the proxy revalidated and served the stored 200 body to the caller. Track origin validation status and cache outcomes separately rather than assuming every 200 came from origin.

### Case R — Cache hit after permissions were revoked

User previously had access to a document, and the proxy publicly cached the response for 10 minutes. One minute later the user's access is revoked, yet the proxy keeps serving the body.

**Answer:** Broken authorization/cache boundary. Private responses must never be carelessly shared-cached; permission changes require proper enforcement/invalidation. Never put `public` on content needing per-request permission checks.

## 28. HTTP cache design checklist for outbound clients

### Cache scope and data

- [ ] Clearly distinguished private HTTP cache, shared proxy/CDN, or application data cache.
- [ ] Never confused CookieManager/connection pool/Mono.cache with an HTTP response cache.
- [ ] Defined policies for personal, financial, token, PII, and tenant-sensitive resources.
- [ ] Shared caches never serve user/tenant A's data to B.
- [ ] Cache keys include URI/method/`Vary` and identity scope where appropriate.
- [ ] Broad-privilege bearer tokens never set as default headers on shared cached clients.
- [ ] Never log secret URLs, tokens, cookies, or private response bodies.

### Cache-Control and Expires

- [ ] Distinguished `no-store` from `no-cache` and `private`.
- [ ] Understood `public` is caching permission per semantics, not a statement that data is safe to expose.
- [ ] `max-age` tracks response age, never resetting at each cache hop.
- [ ] Shared caches prioritize `s-maxage` over `max-age`/`Expires`.
- [ ] When valid `max-age` exists, `Expires` does not override it.
- [ ] `must-revalidate`/`proxy-revalidate` enforced when stale within matching scope.
- [ ] Stale extensions disabled whenever business logic requires strict freshness.
- [ ] Without explicit freshness, evaluated heuristic policies rather than assuming all responses are non-cacheable.
- [ ] Never treated `Retry-After` as a freshness TTL.

### Age and freshness

- [ ] Computed `current_age` using `Date`, `Age`, response delay, and resident time.
- [ ] Never treated `Age: 0` as proof a response was freshly generated.
- [ ] Never added `Age` across multiple layers manually to double-count age.
- [ ] Added deterministic tests for freshness lifetime and `current_age`.
- [ ] Used appropriate clocks/timestamps, handling clock skew and malformed timestamps.
- [ ] Never served stale beyond policy or indefinitely during upstream outages.

### Validation and representations

- [ ] Used `ETag`/`If-None-Match` when appropriate; fell back to `Last-Modified`/`If-Modified-Since`.
- [ ] `304` retains stored body and updates metadata rather than storing an empty body.
- [ ] Never reused validators/bodies across principals, tenants, or `Vary` variants.
- [ ] If stored body is missing upon 304, executes a safe unconditional fetch/error path.
- [ ] Concurrent revalidation uses single-flight/CAS/generation to prevent stale metadata overwriting fresh content.
- [ ] `206` handled strictly as a partial response, never as a full resource.
- [ ] `404` negative caching configured with TTL/invalidation aligned to resource lifecycle.
- [ ] Tested mutations/unsafe requests and CDN purges to control stale data.

### Java and Spring implementation

- [ ] Aware that JDK HttpClient does not enable a general-purpose HTTP response cache automatically.
- [ ] Verified RestClient request factory/transport and proxy cache layers.
- [ ] WebClient does not substitute `Mono.cache` for an RFC 9111 cache when HTTP semantics are needed.
- [ ] Conditional GET distinguishes 200, 304, 4xx, 5xx, and missing-stored-body cases.
- [ ] Configured HTTP timeouts, GET-safe retry policies, connection pooling, and response body cleanup.
- [ ] Cache implementation version/patches managed, never sharing disk caches across unsafe scopes.
- [ ] Handlers/interceptors never ignore `Vary`, `no-store`, or Authorization semantics.

### Testing and operations

- [ ] Tested 200->304 preserving body, updating ETag/Cache-Control, and fresh 200 when resource changes.
- [ ] Tested `Age` 30 + network delay + resident time and remaining freshness.
- [ ] Tested `s-maxage` vs. `max-age` across shared/private caches.
- [ ] Tested `no-store` is never cached; `no-cache` revalidates.
- [ ] Tested `Vary` for language/encoding/Origin where used.
- [ ] Tested two principals/tenants via a real shared proxy/CDN or equivalent fixture.
- [ ] Tested 404 negative caching, 301/308 redirects, and post-write invalidation.
- [ ] Tested `stale-if-error`, `must-revalidate`, and disconnects per real policy.
- [ ] Monitored hits, misses, revalidations, 304s, stale serves, origin attempts, and business freshness errors.
- [ ] Able to purge/invalidate immediately upon detecting a cache data leak or misconfigured policy.
- [ ] Rolled out cache TTL/policies via canary, tracking p95/p99 alongside privacy/correctness.

## 29. Final decision diagram: store, reuse, validate, or skip?

```mermaid
flowchart TD
    A["Receive HTTP response"] --> B{"Method/status storable per policy?"}
    B -- "No" --> X["Do not cache response"]
    B -- "Yes" --> C{"no-store?"}
    C -- "Yes" --> X
    C -- "No" --> D{"Shared cache?"}
    D -- "Yes" --> E{"private or Authorization rule forbids?"}
    E -- "Yes" --> X
    E -- "No" --> F["Store representation + metadata"]
    D -- "No" --> F
    F --> G["Next request: select URI/method/Vary/security scope"]
    G --> H{"Matching stored entry?"}
    H -- "No" --> I["Fetch from origin"]
    H -- "Yes" --> J{"Fresh and revalidation not forced?"}
    J -- "Yes" --> K["Serve cached representation"]
    J -- "No" --> L{"Stale permitted in this situation?"}
    L -- "Yes" --> M["Serve stale within limits + observe"]
    L -- "No" --> N["Conditional GET if validator exists"]
    N --> O{"Origin returns 304?"}
    O -- "Yes" --> P["Keep body, update metadata"]
    O -- "No" --> Q["New 200 or handle 4xx/5xx"]
    P --> K
```

The steps in this diagram form a **learning model**, not a complete replica of every RFC 9111 condition. A real implementation must account for both request and response cache directives, default cacheability, validation rules, partial responses, invalidation, and auth/tenant isolation.

**Conclusion:** Safe HTTP caching is more than setting `max-age`. You must separate three decisions: **can it be stored**, **does it match the requested representation**, and **can it be reused right now**. `Cache-Control` sets policy, `Expires` provides freshness via an absolute timestamp when no higher-precedence directive applies, `Age` tells how old a response already is, and `ETag`/`Last-Modified` plus `304` enable validation without re-downloading bodies. Caching reduces latency and upstream load, yet **must never cross Authorization/Cookie/tenant boundaries**, never treat stale data as fresh for critical business decisions, and never confuse connection pooling or `Mono.cache` with a semantically sound HTTP cache. Verify with HTTP request counts, freshness calculations, conditional GETs, shared-cache negative tests, and real cache observability in production.
