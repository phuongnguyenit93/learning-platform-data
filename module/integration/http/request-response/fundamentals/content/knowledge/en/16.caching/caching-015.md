# Distinguishing HTTP Caching from Application-Code Caching

In the HTTP request–response journey, a response can be reused **before the request reaches the server**, or the server may still receive the request yet **skip querying the database again**. Both behaviors are commonly called "caching," yet they belong to two different layers:

- **HTTP caching:** protocol-governed reuse of HTTP messages, typically in browsers, proxies, or CDNs. It concerns requests, responses, URLs, methods, status codes, headers, *freshness*, and *revalidation* conditions.
- **Application-code caching:** intermediate data explicitly stored by the application to avoid expensive computation, API calls, or queries. It typically resides in process memory, Redis, or another fast store; application code itself determines keys, TTLs, loading, and deletion.

For example: a user opens `GET /products/42`; the browser might retrieve the data from HTTP cache **without a network call**. If the browser makes a network call, the CDN might return the response **without calling the application server**. If the request reaches the application, the application might still read the product object from Redis **without querying the database**.

The key question is not merely "is caching turned on?", but: **which layer holds the cache, what unit of data is stored, who controls expiration, and which layers must be refreshed when data changes?**

## 1. Where Each Cache Sits on the Request–Response Path

```mermaid
flowchart LR
    U["User / JavaScript"] --> B{"Browser<br/>HTTP cache"}
    B -->|"Miss, stale, or needs revalidation"| C{"CDN / Proxy<br/>HTTP cache"}
    C -->|"Miss, stale, or needs revalidation"| S["HTTP server / controller"]
    S --> A{"Application<br/>cache"}
    A -->|"Miss / TTL expired"| D[("Database / external service")]
    D --> A
    A --> S
    S --> C
    C --> B
    B --> U
```

This diagram illustrates a **logical path**, not an assertion that every application includes every layer. Some systems lack a CDN, some responses are ineligible for HTTP caching, and some endpoints bypass application caches.

An **HTTP cache** handles whole responses or request-specific response variants. An **application cache** typically holds an object, computed result, list, permissions, or data fetched from a backend. A CDN holding HTTP responses is also fast storage, yet when operating under HTTP semantics it belongs to **HTTP caching**, not application-data caching.

### Direct Comparison

| Dimension | HTTP Cache | Application-Code Cache |
|---|---|---|
| Location | Browser, proxy, CDN, HTTP gateway. | Backend process, caching library, Redis/Memcached, fast data store. |
| Stored unit | HTTP response plus required metadata; may include status, headers, and body. | Objects, records, lists, query results, computed values… |
| Cache key | Defined by HTTP rules: at minimum target URI and method; plus variants per `Vary` and cache rules. | Designed by developers, e.g., `product:42:vi:VND`. |
| Time rules | `Cache-Control`, `Expires`, `Age`, heuristic freshness, validators… per cache behavior. | TTL, eviction policies, versions, invalidation events set by the application. |
| Revalidation | Can use `ETag`/`If-None-Match`, `Last-Modified`/`If-Modified-Since`, and `304` responses. | Can reload from DB, check version numbers, use events, or define custom refresh APIs. |
| Who controls it? | Server hints via HTTP headers; each cache enforces per standard and its own configuration. | Application code and cache infrastructure config control it directly. |
| Observable signals | `Age`, `Cache-Control`, `Vary`, `304`, Network panel, CDN-added cache headers. | Hit/miss logs, metrics, traces, Redis commands, database/service call counts. |
| Prominent risks | Serving stale responses, mis-caching private content across users, variant explosion. | Stale data, keys missing context, race conditions, cache stampede, multi-instance desync. |

**Core principle:** the `Cache-Control` header governs how **compliant HTTP caches** store and reuse responses. It **does not automatically expire** a value stored in a `Map`, Redis, or an internal service cache.

## 2. How HTTP Caches Understand Requests and Responses

Consider the public resource `GET /products/42`:

```http
GET /products/42 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

The server replies:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30, s-maxage=120
ETag: "product-42-v7"

{"id":42,"name":"Thermos bottle","price":250000}
```

In a compliant HTTP caching scenario:

- `public` permits storage in shared caches if other conditions are also valid.
- `max-age=30` sets maximum response age for general caches, typically browser caches.
- `s-maxage=120` specifies a separate lifetime **for shared caches** (such as CDNs), taking precedence over `max-age` at shared caches.
- `ETag` identifies the representation version so caches can **revalidate** when the response is stale or revalidation is required.

Thus, the browser may need to hit the network after roughly 30 seconds, while the CDN still holds a fresh response under its shared-cache lifetime. If the CDN returns the stored copy, the backend application is not called.

Whether a response is cacheable depends on many factors: request method, status code, headers, and HTTP rules. **GET and HEAD** are typical cases; never assume all POST requests or all responses are stored. Some statuses such as `200`, `301`, and `404` can be cached under protocol conditions; both error responses and redirects must be considered.

### Easily Confused Directives

| Response Header | Effect at HTTP Layer |
|---|---|
| `Cache-Control: no-store` | Compliant caches must not store that response for reuse; suited for sensitive info. |
| `Cache-Control: private` | Only private caches, such as browser caches, may store; **shared caches** must not store. |
| `Cache-Control: no-cache` | May store, yet **must revalidate** before reusing the stored response; does not mean "do not store". |
| `Cache-Control: max-age=60` | Sets response freshness lifetime based on response age. |
| `Cache-Control: s-maxage=300` | Sets freshness lifetime applicable to shared caches. |
| `Cache-Control: must-revalidate` | Once stale, caches must not reuse the stale copy without successful revalidation per the directive. |
| `Vary: Accept-Language` | Caches must distinguish responses based on the `Accept-Language` header value in the request. |

`Expires` can specify an absolute freshness deadline, yet when a valid `max-age` is present, `max-age` takes precedence. The `Age` header in a cached response indicates the estimated seconds the response has existed; therefore, you cannot conclude "just received `200`" means the response was just generated.

Additionally, `Cache-Control: no-cache` on a **request** tells caches not to use stored responses without successful revalidation; it does not mean the backend must bypass its application cache.

### Revalidation with ETag and 304 Status

Suppose the stored entry is stale. The client or cache can send:

```http
GET /products/42 HTTP/1.1
Host: shop.example.com
If-None-Match: "product-42-v7"
```

If the current representation still matches the validator and applicable conditions are met, the server returns:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-v7"
Cache-Control: public, max-age=30, s-maxage=120
```

`304 Not Modified` **does not resend the resource body**; the HTTP cache uses its stored body and updates metadata per HTTP rules. If the product has changed to version `v8`, the server normally returns `200 OK` with the new body and validator.

`Last-Modified`/`If-Modified-Since` is another validator pair, typically based on modification time. `ETag` is often more convenient when representations have clear versions/hashes; neither mechanism guarantees the application sees the latest data if the underlying data source read by the server is already stale.

**Key point:** A `304` can be produced when the server compares a validator against **stale data in an application cache**. In that case, the HTTP request was revalidated, yet the underlying database data may have changed. The two caching layers still need separate update policies.

### Distinguishing Fresh vs. Stale Cache

A response is considered *fresh* while its freshness lifetime has not elapsed under age rules. Once stale, the cache may revalidate or handle it under valid directives/exceptions such as `stale-while-revalidate` or `stale-if-error` if supported and configured. Do not treat "data exists in cache" as an assertion that the data is still fresh.

When a URL changes, normal HTTP caches treat it as a different request. Therefore, asset filenames containing a content hash, such as `/assets/app.a91c.js`, pair well with long cache lifetimes; a new version gets a new URL, avoiding waiting for the old version's TTL to expire.

## 3. What Does an Application Cache Store and How Is It Refreshed?

Suppose endpoint `GET /products/42` invokes a Java service, which must read multiple tables or call an inventory service to aggregate info. The application can store the computed result in a cache:

```text
HTTP controller receives GET /products/42
    -> ProductService.getProduct(42)
        -> Cache key: product:42
        -> Hit: return stored Product
        -> Miss: read database, build Product, store with TTL, then return
    -> Controller serializes Product to JSON and sets HTTP headers
```

This lifecycle does not require the client to know whether the server runs Redis; **HTTP semantics and application caching are two independent decisions**.

### Illustrating Cache-Aside in Java

```java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

class ProductService {
    private record Entry(Product product, Instant expiresAt) {}

    private final ConcurrentMap<Long, Entry> productCache =
            new ConcurrentHashMap<>();
    private final ProductRepository repository;

    ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    Product getProduct(long id) {
        Entry cached = productCache.get(id);

        if (cached != null && Instant.now().isBefore(cached.expiresAt())) {
            return cached.product();  // Cache hit: skips database read
        }

        Product fresh = repository.findById(id).orElseThrow();
        productCache.put(
                id,
                new Entry(fresh, Instant.now().plus(Duration.ofMinutes(2)))
        );
        return fresh;                 // Cache miss: just read database
    }

    void invalidateProduct(long id) {
        productCache.remove(id);
    }
}
```

This is an **example illustrating application cache responsibilities**, not a production implementation: concurrent requests can miss simultaneously and query together (*cache stampede*); each JVM sees only its own local cache; read/write cache operations can race against data updates. Real systems need concurrency control, post-transaction invalidation, metrics, memory bounds, and appropriate error policies.

Points to notice in the example:

1. **Cache key:** product `id`. If prices differ by customer tier, store, or currency, a key containing only `id` will be wrong; all dimensions determining the output must be included.
2. **TTL:** 2 minutes chosen by the application. `Cache-Control: max-age=30` on the response cannot change this TTL.
3. **Cache hit:** the service returns an object, and the controller still builds a `200` response. Outsiders do not see the skipped database query.
4. **Cache miss:** the service queries the data source, then populates the cache.
5. **Invalidation:** when a product changes, the application must delete/update the corresponding cache entry; external HTTP caches are not automatically refreshed.

Common application caching strategies:

| Strategy | Idea | Trade-off |
|---|---|---|
| **Cache-aside (lazy loading)** | Read cache first; on miss, fetch from DB and store. | Simple to implement, but must manage stale data and stampedes. |
| **Read-through** | Cache/data layer takes responsibility for loading data on miss. | Simplifies caller, yet depends on cache API. |
| **Write-through** | Updates cache inline with data write per design policy. | Easier to keep data fresh right after write, at the cost of added latency/failure points. |
| **Write-behind / write-back** | Writes to cache/queue first and flushes to durable store later. | Requires handling durability, ordering, data loss, and consistency; not suitable indiscriminately. |

Application caches commonly use **TTLs combined with event-driven invalidation**. A TTL sets an upper bound for a cached entry when no dedicated refresh or stale logic exists; it does not ensure every node sees changes immediately. Across multiple instances, deleting from a `Map` on instance A does not delete it on B. Using a shared cache like Redis also does not automatically decide what needs invalidation; the application still must design keys and update at the right moment.

## 4. Two Cache Layers Interact Without "Managing Each Other"

Trace request `GET /products/42` traveling from browser through CDN to service:

| Case | Browser HTTP Cache | CDN HTTP Cache | Application Cache | Outcome |
|---|---|---|---|---|
| A | **Hit** and fresh | Not queried | Not queried | Browser uses stored response. |
| B | Miss or must hit network | **Hit** and fresh | Not queried | CDN returns stored response; backend does not run. |
| C | Miss | Miss/origin revalidation required | **Hit** | Backend runs yet avoids querying DB. |
| D | Miss | Miss | Miss | Backend reads DB, then may populate caches across layers. |

To be clear, distinguish four concepts:

- **HTTP cache hit:** an HTTP response is reused per caching policy; the request may never reach the origin.
- **Application cache hit:** the service returns stored data; the request still reached the application and can still yield a fresh `200` response at the HTTP layer.
- **HTTP revalidation:** a cache verifies validity of a stale response using validators; may receive `304`.
- **Application invalidation:** application code deletes or updates a stored object by key; stored responses in browsers/CDNs do not vanish automatically.

### Why Changing Cache-Control Still Fails to Show New Data

Example timeline:

```text
10:00:00  Database: Product v1
10:00:01  App cache stores v1, TTL = 5 minutes
10:00:02  Origin emits HTTP 200 with Cache-Control: max-age=30
10:00:10  Staff updates database to Product v2
10:00:32  Browser HTTP TTL expires, sends new request
10:00:32  App cache hasn't expired 5 minutes -> service still returns v1
10:00:32  Browser receives a new response, yet body is still v1
```

The HTTP cache expired right on schedule, yet the backend read a stale application cache. Similarly, switching to `Cache-Control: no-store` only instructs HTTP caches not to store the response per the directive; it **does not tell the backend to reread the database**.

The reverse happens too: the application invalidated Redis and returns v2, yet the CDN holds a fresh v1 response so user requests have not yet reached the backend.

**Consequence:** data changes usually require examining both **application-cache** invalidation and **HTTP cache** freshness/purge/URL versioning strategies together. Chained TTLs can keep serving stale data even after one layer expires. You cannot deduce when the entire system updates from any single TTL alone.

## 5. Designing Cache Keys, Response Variants, and Private Data

Same URL does not mean same content. Content can vary by:

- `Accept-Language`: Vietnamese/English translation.
- `Accept-Encoding`: gzip/br compressed representations (for compressed responses).
- `Authorization` or `Cookie`: user/session-owned data.
- URL parameters, tenant, locale, currency, permissions, or business-rule version.

### In HTTP Caches: Use Vary and Proper Storage Policies

If `GET /greeting` returns different languages based on a header:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: public, max-age=60
Vary: Accept-Language

Hello
```

`Vary: Accept-Language` helps HTTP caches pick the matching variant based on the request header. This is a **variant description for the HTTP response**. If a CDN uses custom cache keys, check whether that configuration honors the required variant dimensions.

For personalized data:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"accountId":"u123","balance":125000}
```

Do not use `public` for responses holding private data merely because the endpoint uses `GET`. `private` permits storage in private caches while forbidding shared caches; for sensitive data, `no-store` is typically preferred. `Set-Cookie` headers or request `Cookie` headers **do not automatically** forbid all HTTP caches from storing responses; explicit policies must be set. Responses to requests with `Authorization` carry additional HTTP rules restricting shared caches, yet caching for protected content must still be designed proactively.

### In Application Caches: Keys Must Include Real Context

If a service computes prices based on store, currency, and customer tier:

```text
Wrong:   product:42
Right:   product:42:store-7:VND:tier-gold
```

If an object also contains user- or tenant-dependent data, the key may need `userId`, `tenantId`, permissions, or an appropriate permission version; in some cases **not caching** is safer. Never store full `Authorization` headers or secret tokens in cache keys/logs needlessly; prefer authenticated identifier keys with clear access scopes.

`Vary: Accept-Language` **does not automatically alter** a Redis cache key. Conversely, a locale-scoped Redis key **does not automatically add** `Vary` to an HTTP response. Both layers must handle variants properly if both cache data.

**Authorization must be checked on the appropriate request**—never treat a cache hit as proof that the caller is still permitted to view the data.

## 6. Refreshing, Consistency, and Removing Stale Data

A cache design can choose consistency guarantees per feature:

| Data Type | Typically Suitable Strategy | Why |
|---|---|---|
| Content-hashed CSS/JS, public icons | Long-lived HTTP cache; app cache usually unnecessary. | Content is immutable at a given versioned URL. |
| Public product catalog | Short/medium HTTP cache + TTL app cache, optional purge on edit. | Significantly cuts load while tolerating brief staleness. |
| Infrequently changing display config | Versioned/invalidated app cache; HTTP cache if shared response. | Requires explicit update policy on release. |
| User profiles, login sessions | HTTP `private` or `no-store` per sensitivity; app cache with strict keys/TTL/authorization. | Data leak risk if responses or keys are shared. |
| Balances, limits, inventory at checkout | High consistency priority; never trust stale cached data for transaction decisions. | Business decisions must rely on sufficiently fresh data/concurrency controls. |

A typical data-update workflow:

1. Write to the primary data source and complete the transaction per business rules.
2. Delete or update affected application cache keys; across multiple instances, use a consistent propagation mechanism.
3. If HTTP responses were cached at CDNs/browsers, apply an appropriate strategy: short TTL, CDN purge, changing URLs when representations change, or proper revalidation.
4. Verify users across different paths read the new data; document acceptable lag.

Depending on requirements, step 2 may need transactional events/outbox or synchronization to prevent "database committed yet invalidation failed." Concurrent requests must also be handled: an older request loading v1 and caching v1 back after an update deleted the key. Versioned keys, per-key locking, or freshness checks may be necessary.

### Characteristic Operational Scenarios

**Cache stampede:** A key expires, and hundreds of requests miss simultaneously and hit the DB together. Solutions include single-flight/loading locks per key, proactive early refresh, jittered TTLs, or controlled stale serving per business rules.

**Cache penetration:** Many requests look up non-existent IDs, all falling straight through to the DB. If caching "not found" results, use a short TTL and account for cases where the resource will be created soon afterward.

**Eviction differs from expiration:** An application cache can evict keys before TTL due to memory/LRU limits. An HTTP cache can also drop stored entries anytime due to resource limits. Therefore, cache hits are never guaranteed purely by TTL.

**Backend cache outage:** Redis going down does not have to make HTTP responses fail if the application has a controlled fallback path. However, simultaneous fallback can overload the DB; timeouts, load shedding, and metrics are required.

**No default "purge everywhere":** Clearing Redis does not clear users' HTTP caches; a CDN purge does not reliably clear fresh copies inside private browser caches; returning `no-store` on new responses does not immediately revoke previously cached copies.

## 7. Complete Example: Choosing a Strategy for an Endpoint

Suppose `GET /api/catalog/items/42` returns shared product info updated a few times per hour.

**Functional requirements:** users tolerate ~1 minute lag on changes; backend runs multiple instances; product page receives heavy traffic.

An illustrative design:

- **Application cache:** Redis with key `catalog:item:42:vi:VND`, 2-minute TTL, invalidated when admins edit; if needed, add versioned keys to avoid stale overwrites.
- **CDN HTTP cache:** `Cache-Control: public, max-age=20, s-maxage=60`; 60-second shared lifetime, 20-second browser lifetime. Include `Vary` for headers that actually alter representations (if locale comes from the URL, `Vary: Accept-Language` is unnecessary).
- **HTTP validator:** `ETag` matching representation version; if the server checks versions using stale Redis data, fix the invalidation flow before trusting `304` to confirm fresh data.
- **On critical updates:** invalidate Redis and purge CDN by URL/cache key if edits must appear faster than caching lifetimes. Browsers can still keep fresh copies until TTL expires, unless the URL/version changes or an appropriate revalidation mechanism forces a check.

Do not read 2-minute/60-second/20-second TTLs as a **guarantee** that final data will be fresh within exactly 2 minutes: chained reloads of stale responses can align unfavorably at different times. To establish a freshness SLA, model the entire chain and test updates occurring right at TTL boundaries.

For endpoint `GET /api/me` returning personal details, the design differs:

```http
GET /api/me HTTP/1.1
Host: app.example.com
Cookie: __Host-session=opaque
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"u123","displayName":"An"}
```

The server may use an application cache keyed strictly **per user/tenant** to cut DB reads, yet must never turn this response into a shared URL-keyed public cache entry. Application cache usage must also respect logout, permission changes, and freshness requirements.

## 8. Debugging: Identifying Which Cache Serves Stale Data

When someone says "I updated the database yet the API still returns old data," inspect from **outside in**, tracing an actual request.

| Observation | Likely Cache Layer | How to Verify |
|---|---|---|
| Page reload generates no network request for that URL. | Browser HTTP cache or client-side mechanism like service worker. | DevTools → Network, Size/Transfer column and source; check service worker if present. |
| Network request occurs yet origin has no logs; `Age` increases or CDN reports HIT. | CDN/shared HTTP cache. | Read `Age`, `Cache-Status` if present, CDN headers like `X-Cache` (non-standard), CDN/origin logs. |
| Origin receives request yet logs show no repository/DB call. | Application cache hit. | Logs/traces `appCacheHit`, Redis hits/misses, DB query count. |
| Origin returns `304`, client keeps showing old version. | HTTP revalidation; origin may be evaluating validator from stale data. | Compare `If-None-Match`, `ETag`, and versions in DB/app cache. |
| Disabling browser cache still gives stale data. | CDN or application cache may still be hitting. | Inspect CDN and service one by one; "Disable cache" in DevTools mainly affects browser-side caching. |
| Requests to same URL return wrong data to different users/languages. | Cache key or `Vary` missing a variant dimension; flawed cache scoping. | Compare response headers, request headers, app cache keys, and CDN config. |

### Using curl Properly

```bash
# View response headers and status.
curl -i https://shop.example.com/api/catalog/items/42

# Ask HTTP caches to revalidate before using stored copies.
curl -i -H 'Cache-Control: no-cache' \
  https://shop.example.com/api/catalog/items/42

# Send a validator to check 304 behavior.
curl -i -H 'If-None-Match: "product-42-v7"' \
  https://shop.example.com/api/catalog/items/42
```

Standard `curl` **does not run an automatic browser HTTP cache** between those commands. If identical responses keep appearing, investigate the CDN and application rather than blaming browser cache. A request `Cache-Control: no-cache` header can force HTTP caches to revalidate, **not** force a Java service to flush Redis. `304` only means the representation is deemed unchanged under the checked validator; it does not prove the database itself did not change.

When debugging production systems, add trace IDs and measure at minimum:

- CDN hit/miss ratios and revalidation counts (if used), along with `Age`/cache status.
- Hit/miss ratios in Redis or local caches, DB query latency, and invalidation frequency.
- Source data version/timestamp versus app cache version and HTTP validator.
- Differences across requests with differing/matching `Cookie`, `Authorization`, `Accept-Language`, or URL queries when those dimensions affect responses.

## 9. How to Choose the Right Caching Layer

Not all data belongs at every layer. Choose based on **computation cost**, **change frequency**, **sharing scope**, **privacy requirements**, and **acceptable staleness lag**.

- Use **HTTP caching** when many requests can receive the exact same response and cutting network bandwidth/origin load is valuable: static assets, public content, resources with stable URLs/versions.
- Use **application caching** when requests still need processing yet an expensive backend step can be reused: aggregate queries, reference data, computed results, downstream service calls.
- Use **both** for heavily accessed public resources with clear invalidation policies; identify variant dimensions accurately and measure staleness end-to-end.
- Consider **no caching** or very short TTLs for transactions requiring real-time accuracy, highly sensitive data, or outputs with complex permission dependencies.

### Self-Check Exercises

**Scenario 1.** `GET /me` carries `Cache-Control: no-store`, yet after changing a user's name, the response still shows the old name. Server logs confirm the new request entered the controller, while Redis holds a user object from 10 minutes ago. **Why?** Because `no-store` governs HTTP caches while the service still hits Redis; update or invalidate the user cache and inspect the read path.

**Scenario 2.** Redis deleted `product:42`, yet the price change has not appeared on the page. Network tab shows `Age: 40` and CDN still has `s-maxage=120`. **Why?** The response may still be served by the CDN during its freshness window; requests have not reached the service yet, so deleting Redis has no effect on the current request path.

**Scenario 3.** An API returns product names per `Accept-Language`. The HTTP response includes `Vary: Accept-Language`, yet the application cache uses key `product:42`. A user switches from Vietnamese to English and still gets Vietnamese. **Where to fix?** Include locale in the application cache key and ensure the server actually generates the appropriate content. `Vary` only helps HTTP caches select responses; it does not repair cached objects inside the application.

**Scenario 4.** A CDN returns account A's private response to B because it caches by URL `/account`. **Where to fix?** Do not merely change a Redis key; forbid shared HTTP caches from storing personalized responses (typically `private` or `no-store`), review CDN configuration, and purge improperly cached responses.

When analyzing any caching bug along the HTTP request–response journey, determine **where the request stopped**, **what was cached**, **which key distinguishes the data**, **who decides freshness**, and **which event invalidates stale content**. Only by answering separately for HTTP caching and application caching can you speed up systems cleanly without compromising correctness or user privacy.
