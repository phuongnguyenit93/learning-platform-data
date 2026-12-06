# Distinguishing Application Data Cache from HTTP Response Cache

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **application data cache** in Caffeine/Redis from **HTTP response cache** in a browser, proxy, or CDN.
- Trace the path browser → CDN → Spring API → Caffeine/Redis → database, identifying where a request is served without reaching the next tier.
- Correctly explain `Cache-Control`, `Age`, `Expires`, `Vary`, `ETag`, `Last-Modified`, conditional GET, and `304 Not Modified`.
- Distinguish `no-store`, `no-cache`, `private`, `public`, `max-age`, `s-maxage`, `must-revalidate`, `stale-while-revalidate`, and `stale-if-error`.
- Design safe caching by tenant, locale, currency, `Authorization`, cookie, and business deadline without leaking personalized responses.
- Distinguish invalidation in Redis/Caffeine from CDN purge and HTTP revalidation, protecting against read/write races across multiple tiers.
- Integrate Spring Cache and Spring MVC with proper separation of concerns, and separately measure hit ratio, latency, bandwidth, origin queries, and freshness.

## 1. Two Types of Caches, Two Interception Points in the Read Path

In the **DATA_CACHING** module, the goal of caching is to reduce latency and data source load while preserving correctness, freshness, and capacity. Caffeine or Redis typically helps a service avoid repeating database queries. When an API is served over HTTP, another mechanism comes into play: **HTTP response caching** can intercept requests directly in the browser or CDN before the Java service is even invoked.

Example request:

```http
GET /api/v1/public/products/42?locale=vi HTTP/1.1
Host: shop.example
Accept: application/json
```

Two types of copies can appear:

1. **Application data cache:** the key `product:t9:vi:42` holds a `ProductView` or snapshot with `sourceVersion`, `hardExpiresAt` in Caffeine/Redis. The Spring service uses this copy instead of reading from the Catalog database.
2. **HTTP response cache:** the browser/CDN stores a matching HTTP response including status, headers, and JSON body. Subsequent requests can be served **without invoking the Spring controller**.

```mermaid
flowchart LR
    U[Client] --> B[Browser HTTP cache]
    B --> E[CDN / proxy HTTP cache]
    E --> A[Spring API controller]
    A --> L1[Caffeine L1 data]
    L1 --> L2[Redis L2 data]
    L2 --> DB[(Authoritative database)]
    B -.local hit.-> U
    E -.HTTP hit.-> B
```

Not every request traverses the entire chain above. On a browser hit, the CDN never sees the request. On a CDN hit, Spring is never called. A Caffeine hit can only occur **after the request reaches the application**. A service's Redis hit ratio does not measure how many HTTP origin requests the CDN saved.

## 2. Comparison by Stored Artifact, Location, and Control

| Criterion | Application Data Cache | HTTP Response Cache |
| --- | --- | --- |
| **What is stored** | Object, DTO, snapshot, query result, or business bytes | HTTP representation: body, status, and required metadata/headers |
| **Location** | JVM RAM, Redis, service tier | Browser, reverse proxy, gateway, CDN |
| **Controlling component** | Business code, Caffeine, Redis, `CacheManager` | HTTP semantics, cache directives, and proxy/CDN policies |
| **Cache key** | Tenant, resource ID, locale, version, business parameters | URI/method and request headers affecting representation per `Vary`; optionally CDN cache-key policy |
| **Expiration** | `expireAfterWrite`, Redis EX/PX, soft/hard deadline | `Cache-Control`, `Expires`, `Age`, and HTTP freshness rules |
| **Freshness validation** | SourceVersion, CAS, generation, invalidation event | Conditional requests via `ETag`/`Last-Modified` |
| **Copy removal** | Evict key, DEL, generation, L1 event | Revalidation, expiration, CDN purge, URL versioning; no arbitrary command to wipe all browsers |
| **Privacy** | Keys and loaders must isolate tenant/user and authorization | `private/public/no-store`, `Authorization`/cookie, and proper cache keys |
| **Metrics** | L1/L2 hit, DB QPS, heap/eviction | Browser/CDN HIT/MISS, 304, Age, origin HTTP QPS, bytes/egress |

A Java object can be cached in Redis **even when the HTTP response is not allowed to be stored on a CDN**. For example, Spring may use Redis to cache base price tables per tenant, while the response for a customer with a personal discount code applied must set `Cache-Control: private, no-store`.

## 3. Do Not Add Hit Ratios Across Tiers

For a single request:

```text
Client
  -> Browser HIT?        If yes, stop.
  -> CDN HIT?            If yes, stop.
  -> Caffeine HIT?       If yes, Spring returns from RAM.
  -> Redis HIT?          If yes, do not call DB.
  -> Database            Only when prior tiers cannot serve.
```

Let:

- `R` be total client requests in the period.
- `hB` be the browser valid hit ratio on those requests.
- `hC` be the CDN valid hit ratio **on browser misses**.
- `h1` be the Caffeine valid hit ratio **on requests reaching Spring**.
- `h2` be the Redis valid hit ratio **on Caffeine misses**.

In a simplified one-key-per-request model:

\[
\begin{aligned}
R_{\mathrm{CDN}} &=R(1-h_B),\\
R_{\mathrm{Spring}} &=R(1-h_B)(1-h_C),\\
R_{\mathrm{Redis}} &=R(1-h_B)(1-h_C)(1-h_1),\\
R_{\mathrm{DB,miss}} &=R(1-h_B)(1-h_C)(1-h_1)(1-h_2).
\end{aligned}
\]

Suppose `R=10,000 requests/second`, `hB=30%`, `hC=60%`, `h1=75%`, `h2=90%`:

| Destination | Rate/second |
| --- | ---: |
| Served locally by browser | 3,000 |
| Requests received by CDN | 7,000 |
| Served from CDN cache | 4,200 |
| Requests received by Spring API | **2,800** |
| Lookups in Redis | **700** |
| Database misses | **70** |

This is a steady-state estimate, **excluding HTTP revalidation, background refresh, cache stampede, retries, and multiple keys per request**. A `304` response can still be an HTTP request to Spring and an origin check, so measure actual origin QPS rather than inferring everything solely from hit ratios.

## 4. HTTP Stores Representations, Not Java Entities

A cacheable HTTP response might look like:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: W/"catalog-42-vi-v18"

{"id":42,"name":"Bàn làm việc","version":18}
```

An HTTP cache stores the body and metadata of **a specific representation**. Meanwhile, Caffeine may store a `ProductSnapshot` containing internal fields that do not appear in the JSON response.

The same database row can produce multiple representations: Vietnamese/English JSON, different API schemas, content encodings, markets, or currencies. Therefore:

- Application keys must include all parameters that affect the business result.
- HTTP keys and `Vary` must include all parameters that cause the HTTP representation to differ.
- The ETag must reflect the selected representation, not merely state that "the database row has not changed."
- Invalidation of database projections and HTTP response caches have **different scopes**.

Do not use an HTTP cache to store intermediate business logic computations or treat an HTTP response body as a transactional source of truth.

## 5. Browser, CDN, Gateway, and Service: Who Owns the Copy?

**Browser private HTTP cache** typically stores responses according to protocol policy; while still fresh, the browser may send no request at all. The browser back/forward cache (bfcache) is a separate mechanism that can store document/page state; do not conflate bfcache with the HTTP cache.

**CDN/shared reverse proxy** can share a single response across multiple clients. It must handle `Authorization`, `Cookie`, URL/headers, content variants, and caching policies. CDNs also have provider-specific rules such as bypass, cache-key customization, purge, stale serving, and request collapsing. Do not assume every CDN behaves identically across all configurations.

**API gateway/service mesh** can perform HTTP caching when configured. The mere presence of a gateway does not mean it caches responses by default.

**Application service** uses `@Cacheable`, Redis, or Caffeine to cache source read results; doing so **does not automatically set `Cache-Control`, `ETag`, or `Vary`** on the response.

Evaluating a multi-tier cache requires knowing how many places actually store copies, each tier's policy, which source is authoritative, and from what point TTL is calculated.

## 6. Cache-Control: no-store and no-cache Are Not the Same

| Response directive | Meaning | Common misconception |
| --- | --- | --- |
| `no-store` | Prohibits compliant caches from storing the response for reuse | "This is just TTL equal to 0" |
| `no-cache` | May store the response, but must validate with origin before reuse | "Nothing may be stored" |
| `private` | Private caches may store; shared caches must not store the complete response | "This header encrypts the body" |
| `public` | Allows shared caches to store when other conditions are met | "CDN is guaranteed to HIT" |
| `max-age=60` | Freshness lifetime of 60 seconds for applicable caches | "After 60 seconds the copy auto-deletes everywhere" |
| `s-maxage=300` | Freshness lifetime of 300 seconds for shared caches, overriding max-age where applicable | "Browser also uses 300 seconds" |
| `must-revalidate` | Once stale, must successfully revalidate before reuse per relevant semantics | "Fresh hits still always call origin" |

Example account response that must not be stored:

```http
Cache-Control: private, no-store
```

Example allowed to be stored, but requiring validation before each reuse:

```http
Cache-Control: no-cache
ETag: W/"product-v18"
```

With `no-cache`, the browser may keep the body, send `If-None-Match`, and receive `304` to reuse it; it does not necessarily have to re-download the body. With `no-store`, do not interpret it as a command to merely delete a Redis entry; it is an HTTP directive for protocol-compliant caches and does not guarantee deletion of copies in logs, screenshots, or storage outside the HTTP cache.

### When to Choose private vs. public?

An endpoint returning the **exact same data for everyone** within a variant can be considered for `public`. An endpoint personalized by user/permission should avoid shared caching using `private` or `no-store` as required; if the data must not be stored in HTTP caches, `no-store` is clearer than `private` alone.

## 7. max-age, s-maxage, Age, and Source Deadlines

Example:

```http
HTTP/1.1 200 OK
Date: Sat, 05 Dec 2026 02:00:00 GMT
Cache-Control: public, max-age=60, s-maxage=300
ETag: W/"catalog-v18"
```

In the absence of other constraints:

- The browser private cache has a 60-second freshness lifetime from `max-age`.
- Shared caches have a 300-second lifetime from `s-maxage`.
- `Age` represents the response age per HTTP caching calculation, not the remaining seconds.
- `Expires` can set an HTTP-date freshness deadline; applicable `Cache-Control` freshness directives take precedence under protocol rules.

If the CDN returns:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=300
Age: 120
ETag: W/"catalog-v18"
```

The CDN may still consider the response fresh under a 300-second lifetime, but a browser receiving a response with `Age: 120` **should not reset its age to 0** and assume a full 60 seconds of `max-age` remain. Effective freshness considers corrected age, resident time, and related metadata.

### Application TTL Does Not Control CDN TTL

Suppose Redis has `hardExpiresAt=10:02:00` because that product snapshot is only valid until then, while the HTTP CDN `s-maxage=300` started at `10:00:00`. At `10:03:00`, the CDN can still serve the stale JSON **without calling Redis at all**, even though the Redis entry has already expired.

If business rules forbid serving stale copies past a hard deadline, **HTTP freshness must be bounded compatibly with business validity**, or you need sufficiently reliable purge/validator/bypass mechanisms. Setting a 120-second Redis TTL does not automatically force the CDN to expire after 120 seconds.

## 8. Fresh, Stale, and Revalidation

```mermaid
flowchart TD
    R[HTTP request] --> A{Stored response matching key/Vary?}
    A -->|No| O[Forward to HTTP origin]
    A -->|Yes| F{Response still fresh?}
    F -->|Yes| H[Return cached body]
    F -->|No| V{Suitable validator?}
    V -->|Yes| Q[Conditional GET to origin]
    V -->|No| O
    Q --> T{304 Not Modified?}
    T -->|Yes| U[Update metadata; use stored body]
    T -->|No| N[Receive new representation if valid]
    O --> N
```

An HTTP response whose freshness expires is not necessarily deleted from disk/RAM immediately; it can be retained for **revalidation**. An HTTP `304` response enables reusing the stored body, potentially reducing transferred bytes and body construction work.

**However, a `304` is still a request to the HTTP origin** whenever revalidation must reach Spring. The controller or validator service may still call Redis/DB to confirm the version. Therefore, measure **HTTP origin request count**, **304 count**, **origin DB read count**, and **bytes sent** separately.

## 9. ETag, Conditional GET, and 304 Not Modified

An ETag is a validator for a representation, for example:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
ETag: W/"product-42-vi-v18"
Content-Type: application/json

{"id":42,"name":"Bàn làm việc"}
```

A client/cache can send:

```http
GET /api/v1/public/products/42?locale=vi HTTP/1.1
Host: shop.example
If-None-Match: W/"product-42-vi-v18"
```

When the condition matches and the representation has not changed, the origin can return:

```http
HTTP/1.1 304 Not Modified
ETag: W/"product-42-vi-v18"
Cache-Control: public, max-age=60
```

A `304` response **does not carry the full JSON body**; the cache/client uses the matching stored body and updates metadata per the protocol. If the client has not stored the body, a standalone `304` response does not supply the needed body.

### Strong and Weak Validators

| Kind | Example | Suitable for |
| --- | --- | --- |
| Strong ETag | `ETag: "hash-of-exact-representation"` | Comparing representations under strong validator semantics |
| Weak ETag | `ETag: W/"product-42-v18"` | Semantically equivalent even if bytes differ; GET/HEAD revalidation |

`If-None-Match` uses weak comparison for matching checks; `If-Match` uses strong comparison for update preconditions. Do not treat a weak ETag as verifying exact bytes or as a database fencing token.

If the body differs by locale, schema, compression, or field selection, the validator must accurately represent the **representation**; a strong ETag containing only the database row version can be wrong if bytes change while the DB version does not.

An ETag **is not authorization**. A server must not return `304` to someone whose permissions were revoked just because the ETag matches, if the contract requires checking authorization for that request.

## 10. Last-Modified and If-Modified-Since

A response can use a timestamp validator:

```http
HTTP/1.1 200 OK
Last-Modified: Sat, 05 Dec 2026 01:59:00 GMT
Cache-Control: public, max-age=60
```

Next time:

```http
GET /api/v1/public/products/42 HTTP/1.1
If-Modified-Since: Sat, 05 Dec 2026 01:59:00 GMT
```

`Last-Modified` depends on the reliability of `updatedAt` and the one-second resolution of HTTP-date. Two consecutive updates within the same second can be hard to distinguish; changing response-building logic even when the row is unchanged can also alter the representation.

If `If-None-Match` is present in the request, HTTP defines precedence rules prioritizing the ETag validator—do not write custom code that evaluates `If-Modified-Since` first. For snapshots with a post-commit `sourceVersion`, a properly representation-scoped ETag is usually easier to manage than timestamps; however, `sourceVersion` must also account for locale/schema.

## 11. Vary and Multiple Variants of the Same URI

If the same URL returns different bodies based on `Accept-Language`:

```http
GET /api/v1/products/42 HTTP/1.1
Accept-Language: vi
```

Response:

```http
HTTP/1.1 200 OK
Vary: Accept-Language
Cache-Control: public, max-age=120
Content-Type: application/json

{"name":"Bàn làm việc"}
```

`Vary` indicates which request headers affect representation selection, helping HTTP caches avoid reusing a Vietnamese response for an English request.

Common examples include `Vary: Accept`, `Vary: Accept-Language`, and `Vary: Accept-Encoding`, depending on how the service selects representations. If the locale is in the URI query `?locale=vi`, the URI already distinguishes the variant; verify that the CDN **does not strip that query parameter** from its cache key.

**Vary does not replace authorization.** `Vary: Authorization` or `Vary: Cookie` can cause cardinality explosion, leak information if cache keys/logs are unprotected, and still depend on shared cache rules. For personalized responses, prefer appropriate `private/no-store` policies.

`Vary: *` has special semantics regarding request matching; do not use it instead of `no-store` as a security measure.

## 12. HTTP Methods and Statuses Have Different Cacheability

| Method/status | Case | Key considerations |
| --- | --- | --- |
| `GET 200` | Most common for HTTP caching | Still requires correct policy, variants, and authorization |
| `HEAD 200` | Metadata response | Has no GET body to arbitrarily store as a substitute |
| `304 Not Modified` | Revalidation | Not a new body; uses matching stored response |
| `301/308 redirect` | Cacheable under HTTP semantics | Avoid caching redirects across wrong tenants/environments |
| `GET 404` | Can be cached if eligible | Newly created resources can be masked by negative caching |
| `GET 206` | Partial Content and ranges | Requires dedicated rules for ranges/validators |
| `POST` | Cacheable only under protocol conditions | Do not assume CDNs cache all POSTs by default |
| `PUT/PATCH/DELETE` | State-mutating | Do not implicitly purge all related category/search URLs |

A `POST /products` creating a product does not automatically let the CDN deduce that `/products?category=desk` or `/search?q=desk` must be purged. Similarly, caching 404 for too long can cause a newly created ID to still appear non-existent. Design **HTTP invalidation, TTL, revisioned URLs, and negative caching** to match actual dependencies.

## 13. Authorization, Cookie, Set-Cookie, and Data Safety

**The security boundary of a shared HTTP cache differs from a private application cache.** A service-managed Redis cache might store part of shared data keyed by tenant, yet the HTTP response may have merged in discounts, shopping cart, account details, or caller permissions.

### 13.1. Public Endpoints

```http
GET /api/v1/public/products/42?locale=vi HTTP/1.1

HTTP/1.1 200 OK
Cache-Control: public, max-age=60, s-maxage=180
Content-Type: application/json

{"id":42,"name":"Bàn làm việc"}
```

Suitable only when the same URI/variant truly has identical content for every caller permitted to reuse it and the CDN does not drop cache-key inputs. `public` does not mean the CDN is guaranteed to cache if the provider has bypass rules.

### 13.2. Personalized Endpoints

```http
GET /api/v1/me/orders HTTP/1.1
Authorization: Bearer <redacted-token>

HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"orders":[{"id":"o-123"}]}
```

Under HTTP caching semantics, shared caches have restrictions on responses to requests containing `Authorization`, unless the response explicitly permits reuse under standardized conditions. However, **being protocol-permitted does not mean business-safe**: for orders, balances, and permissions, do not enable shared response caching.

### 13.3. Cookie and Set-Cookie

- `Cookie` can alter the representation; if the body depends on session, do not cache publicly under a shared key.
- `Set-Cookie` **does not automatically forbid caching in all cases under HTTP semantics**. Do not rely solely on the presence of this header as protection.
- Do not put raw cookies, access tokens, user IDs, or session IDs into uncontrolled CDN cache keys, metrics, or logs.
- `Vary: Cookie` can separate variants, but has high cardinality and does not replace `private/no-store` for sensitive responses.
- Before enabling HTTP caching on cookie-using APIs, check whether CDN rules strip cookies/`Authorization` from the cache key or bypass caching.

**Do not store user-specific responses in a shared cache merely because the endpoint uses GET.** If a request returns 304, the server must still enforce appropriate authorization policies before confirming the representation for the caller.

## 14. Application Cache Keys and HTTP Cache Keys Must Be Semantically Aligned

Suppose internal data requires:

```text
ProductDataKey:
  tenantId = tenant-9
  productId = 42
  locale = vi
  currency = VND
  schemaVersion = 3
```

At the HTTP layer, a URI can reflect these parameters:

```text
/api/v3/tenants/tenant-9/products/42?locale=vi&currency=VND
```

However, if the tenant in the URI is client-supplied, you must **verify tenant access permissions before generating a response**. The same product ID across two tenants may return different data; the CDN/provider must not merge them into one shared entry.

| Input | Bug if omitted |
| --- | --- |
| Tenant/market | Returning data across wrong customers or regions |
| Currency | Displaying VND prices for USD requests |
| Locale | Returning wrong language |
| Authorization/role | Leaking data or allowing use of revoked responses |
| API schema/version | Old and new clients receiving incompatible JSON |
| Query filter/sort/page | Returning wrong list for different URLs |
| Content negotiation | Returning wrong media type or encoding |

For HTTP caches, URI and `Vary` are standard components; many CDNs also allow custom key configuration. **A CDN configured to ignore query strings does not mean application keys ignore them too**, so test all real variants.

Do not treat `Vary` as a fix for a response that should not be shared in the first place. User isolation must not rely on a client-supplied header.

## 15. Stale-while-revalidate and stale-if-error in HTTP

Two directives can allow bounded stale handling when supported by an HTTP cache:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30
```

After the 60-second lifetime, a supporting cache may serve the stale response during the 30-second window **while revalidating**; it does not mean stale responses can be served indefinitely if the origin remains slow.

```http
Cache-Control: public, max-age=60, stale-if-error=120
```

A supporting cache may use the stale response for an additional window when the origin encounters errors matching the directive and deployment policy. This is **not** permission to bypass business hard deadlines, revoke-access checks, or allow stale data for payment decisions.

### Two Different SWR Mechanisms

| HTTP SWR | Caffeine refresh |
| --- | --- |
| Caches representations at browser/proxy/CDN | Caches application objects in the JVM |
| Revalidates HTTP origin, e.g., Spring API | Loader reads Redis L2 or database |
| Based on HTTP cache directives/validators | Based on `refreshAfterWrite`, executor, and policy |
| Can avoid synchronous origin wait if stale is allowed | Can avoid waiting for loader if old value is allowed |
| Does not automatically check sourceVersion in Redis | Does not automatically emit `ETag` and `Vary` |

A CDN revalidation request may reach Spring, yet Spring might return stale data from Caffeine/Redis. Thus, **successful HTTP revalidation does not prove the latest database state was read**. End-to-end freshness design must establish which cache is a trustworthy source of validators and when the authoritative source must be queried.

## 16. Invalidation: Redis DEL Does Not Purge CDN or Browser

Assume every tier currently holds version 17:

```mermaid
sequenceDiagram
    participant W as Write API A
    participant DB as Database
    participant R as Redis L2
    participant L as Caffeine L1 B
    participant C as CDN
    participant U as Browser
    W->>DB: COMMIT Product version 18
    W->>R: Evict product key
    Note over L: Instance B still holds version 17
    Note over C: CDN still holds HTTP response version 17
    U->>C: GET product
    C-->>U: 200 v17 if CDN is still fresh
    Note over W: Redis DEL does not purge CDN/browser
```

| Copy location | Refresh/invalidation method | Limitations |
| --- | --- | --- |
| Source database | Commit new version | Does not automatically update caches |
| Redis data cache | DEL, version floor, generation | Delayed events; old loaders can refill after evict |
| Caffeine L1 | Local invalidate, fan-out event, TTL, version check | Offline JVMs can miss pub/sub |
| CDN/reverse proxy | TTL/revalidation, provider purge, or revisioned URL | Purge can lag; does not clear browser private cache |
| Browser | Freshness timeout, validator, switching to new URL | Origin cannot force all browsers to delete immediately |

### Commit-Then-Invalidate Still Has a Window

```text
T1: Database v17, Redis/Caffeine/CDN v17
T2: Writer COMMIT v18
T3: HTTP client may still HIT CDN v17
T4: Outbox consumer evicts Redis and notifies L1
T5: CDN purges/revalidates per policy
T6: Browser may still HIT private cache within its lifetime
```

**Acceptable staleness bounds must be defined per read path.** Product catalog descriptions may tolerate tens of seconds; permission revocation or checkout pricing must use authoritative sources or bypass HTTP caching per contract.

If invalidation intent must not be lost after database commit, `@TransactionalEventListener(AFTER_COMMIT)` is only an in-process callback; a transactional outbox/CDC allows persisting the event in the same DB transaction and retrying if the publisher crashes. However, **an outbox does not create an atomic commit across the database and all CDNs/browsers**, and delayed or out-of-order events still must be handled.

## 17. Cache Stampede and Stale Refill Can Propagate from App to CDN

A dangerous race in cache-aside applications:

```text
T1 Reader R: Redis MISS, reads source version 17.
T2 Writer W: COMMIT version 18, invalidates Redis and L1.
T3 Reader R: paused before SET, then PUTs Redis value version 17.
T4 Spring controller returns HTTP body version 17.
T5 CDN caches response version 17 with max-age/s-maxage.
```

Thus a bug in the application data cache can be **amplified** into an incorrect HTTP cache entry with a longer lifetime.

Mitigations depending on the consistency contract:

- **Version floor/tombstone:** on committing v18, record minimum acceptable sourceVersion 18 in a protected location; reject v17 loaders.
- **Generation:** requests/loaders use the proper generation, preventing older-generation workers from writing into newer-generation keys.
- **CAS at the cache sink:** compare versions and write atomically on the appropriate Redis slot; plain client-side `GET` then `SET` is insufficient.
- **Sufficiently fresh source reads:** when read replicas lag, wait/read primary or return an error if v18 is required.
- **Single-flight/backpressure:** avoid thousands of duplicate loaders for the same key when CDN/L1/L2 miss together.
- **TTL/validators:** prevent HTTP responses from outliving business freshness bounds.

A Redis key deleted via `DEL` **no longer has a value to compare versions against**; hence solutions that only compare against an existing entry cannot block every stale refill. Version floors/generations need proper lifecycle, durability, and failure handling.

HTTP `ETag` does not act as CAS for Redis; it is a validator for **conditional HTTP requests**, not a guard against regressive writes in a data cache.

## 18. Spring Cache: Caching Objects in Services

A service can use Spring Cache to store published snapshots:

```java
@Service
public class PublicCatalogService {
    private final CatalogRepository repository;

    public PublicCatalogService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "publicCatalogData",
        key = "#productId + ':' + #locale",
        unless = "#result == null"
    )
    public CatalogSnapshot getSnapshot(long productId, String locale) {
        return repository.loadPublishedSnapshot(productId, locale);
    }
}
```

`@Cacheable` interacts with the configured `CacheManager` (Caffeine/Redis depending on the system). This example **assumes a public product snapshot** independent of tenant/currency. If the application is multi-tenant or returns market-specific pricing, the key must include the full scope. `CatalogRepository` and `CatalogSnapshot` are application-defined domain types.

`@Cacheable` **does not automatically generate `Cache-Control`, `Vary`, or `ETag`**. Do not call a cache manager an "HTTP cache" merely because the method is ultimately invoked by a controller over HTTP.

## 19. Spring MVC: The Controller Decides HTTP Policy

Controller returning a public response and HTTP validator:

```java
@RestController
@RequestMapping("/api/v1/public/catalog")
public class PublicCatalogController {
    private final PublicCatalogService catalog;

    public PublicCatalogController(PublicCatalogService catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{id}")
    public ResponseEntity<CatalogSnapshot> get(
            @PathVariable long id,
            @RequestParam(defaultValue = "vi") String locale,
            WebRequest request) {
        CatalogSnapshot snapshot = catalog.getSnapshot(id, locale);

        // Weak ETag based on public representation, locale, and schema.
        // If body changes due to DTO logic while sourceVersion does not,
        // the schema key/version must be updated accordingly.
        String etag = "W/\"catalog-v3-" + locale
            + "-" + id + "-v" + snapshot.sourceVersion() + "\"";

        CacheControl policy = CacheControl
            .maxAge(Duration.ofSeconds(60))
            .cachePublic()
            .sMaxAge(Duration.ofSeconds(180));

        if (request.checkNotModified(etag)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                .cacheControl(policy)
                .eTag(etag)
                .build();
        }

        return ResponseEntity.ok()
            .cacheControl(policy)
            .eTag(etag)
            .body(snapshot);
    }
}
```

This snippet illustrates Spring MVC `WebRequest.checkNotModified` and `ResponseEntity` without providing complete imports/beans/domain types to run standalone. Testing against actual Spring MVC with conditional headers, security filters, and compression is mandatory before production.

### Limitations of the Example

1. `locale` is in the **query string**, so the URI distinguishes the representation; verify that the CDN does not strip this parameter. If using `Accept-Language` instead of query, add `Vary: Accept-Language` appropriately.
2. The weak ETag must change whenever the **representation** changes by schema, locale, or `sourceVersion`; a strong ETag must uphold strong comparison semantics matching exact bytes.
3. This example is only appropriate for a **public Catalog** whose stale contract allows `max-age=60` and `s-maxage=180`; do not copy this policy to order responses.
4. Revalidation still calls `catalog.getSnapshot` before comparing the ETag, even if that method hits Redis/Caffeine. A 304 does not mean zero DB reads if the cache misses.
5. Application data cache TTLs are configured **separately** in Caffeine/Redis; the controller does not adjust them automatically.
6. When access control applies, check permissions and tenant before deciding to return 304; validators do not prove authorization.
7. If the data source's hard deadline is shorter than 180 seconds, do not use this CDN policy when business rules prohibit stale data past the deadline.

### Controller Returning Personalized Responses

```java
@GetMapping("/api/v1/me/orders")
public ResponseEntity<OrderSummary> myOrders(
        Authentication authentication) {
    OrderSummary data = orderService.forUser(authentication);
    return ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(data);
}
```

`CacheControl.noStore()` governs the **HTTP response**; the Spring service can still cache non-sensitive auxiliary data in Redis under its own policy. Never use shared HTTP caching for responses that depend on user/permission.

## 20. Invalidation with Spring @Transactional: There Is No Cross-CDN Transaction

Suppose a writer updates a product description:

```java
@Transactional
public void renameProduct(long id, String name) {
    catalogRepository.updateName(id, name);
    events.publishEvent(new CatalogChanged(id));
}

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void afterCommit(CatalogChanged event) {
    applicationCache.evict(event.productId());
}
```

This is an **in-process post-commit** example. It does not automatically:

- Purge the CDN.
- Invalidate Caffeine L1 on other JVMs.
- Guarantee the event is not lost if the process crashes after commit.
- Prevent stale refills after eviction.
- Add HTTP headers for browsers.

When crash durability is required, store the change intent in a **transactional outbox** within the source transaction so a publisher/consumer can perform idempotent retries. If immediate CDN purge is required, a consumer/adapter must call the provider's purge API with retries, lag monitoring, and fallback handling when purges fail. Use event `sourceVersion` and guards to block stale reloads.

A response with `Cache-Control: no-store` does not mean the database or application cache was cleared; it only governs HTTP caches at the protocol layer.

## 21. Investigating HTTP Caching with curl and DevTools

### Step 1. Fetch Response and Headers

```bash
curl -i "https://shop.example/api/v1/public/catalog/42?locale=vi"
```

Inspect `Cache-Control`, `ETag`, `Vary`, `Age`, `Content-Type`, and any unintended `Set-Cookie`. Headers like `X-Cache`, `CF-Cache-Status`, or `Cache-Status` can aid investigation if the specific proxy/CDN emits them; do not assume all systems share identical names or semantics.

### Step 2. Send If-None-Match

Suppose the actual response from the previous step had `ETag: W/"catalog-42-vi-v18"`:

```bash
curl -i \
  -H 'If-None-Match: W/"catalog-42-vi-v18"' \
  "https://shop.example/api/v1/public/catalog/42?locale=vi"
```

When the representation is unchanged and the condition is valid, you can receive `304 Not Modified` **without a JSON body**. When it has changed, the origin returns the appropriate response with the new representation. Avoid copying sample ETags during hands-on testing; copy the actual validator.

### Step 3. Request Cache Revalidation

```bash
curl -i \
  -H 'Cache-Control: no-cache' \
  "https://shop.example/api/v1/public/catalog/42?locale=vi"
```

Request `Cache-Control: no-cache` instructs compliant caches not to reuse a stored response without proper validation. It does not `DEL` Redis, force a database query, or purge the CDN.

### Step 4. Inspect Variants, Sessions, and Layers

```bash
curl -i "https://shop.example/api/v1/public/catalog/42?locale=vi"
curl -i "https://shop.example/api/v1/public/catalog/42?locale=en"
```

Compare bodies, validators, statuses, and HTTP cache hits. In browser UIs, watch the Network tab and memory/disk cache indicators. DevTools **Disable cache** mode does not represent normal browser behavior. A 304 request in Network can be revalidation rather than fetching a new body.

To confirm a **CDN HIT**, correlate provider logs/metrics with origin HTTP request counts; a fast response alone does not prove whether the hit came from the CDN or Caffeine.

## 22. Metrics: Saving Bytes Differs from Reducing Database QPS

| Metric | Tier | Question |
| --- | --- | --- |
| Browser HTTP hit (if measurable) | Client | How many requests never hit the network? |
| CDN `HIT/MISS/BYPASS` | CDN/shared cache | How many requests are served at the edge? |
| HTTP revalidation/`304` | CDN → origin or browser → origin | How many stale entries needed validation? |
| Response `Age` and freshness | HTTP | How old is the served copy? |
| `HTTP origin requests` | Spring | How many requests actually reach the API? |
| `HTTP 200/304/4xx/5xx` | HTTP origin | How are revalidations, errors, and new bodies distributed? |
| `response_bytes_sent` / egress | HTTP | Are bandwidth savings real? |
| Caffeine valid hit ratio | JVM | What fraction of requests reaching the app hit within deadline/version? |
| Redis hit ratio given L1 miss | Shared data cache | L2 effectiveness on L1 misses |
| DB read QPS/CPU/p99 | Authoritative source | Is DB load actually reduced? |
| Commit→invalidation lag | App & CDN | How long after source changes before each tier stops serving old copies? |
| `sourceVersion mismatch/stale_response_rate` | End-to-end | Are wrong versions or expired business deadlines served? |
| Redis eviction/heap/GC, CDN storage | Infrastructure | Is the cost of retaining copies appropriate? |

**HTTP 304 can still cause Spring to run validator logic and call Redis/DB**; it mainly avoids transmitting a new body. Conversely, a CDN 200 HIT may not touch Spring at all. Do not collapse both scenarios into a single "cache hit" when quantifying savings.

Avoid putting bearer tokens, cookies, user IDs, product IDs, or unbounded cache keys into metric labels. Use cache namespace, tier, outcome, endpoint class, instance/shard, and HTTP status; for specific keys, use protected sampled traces/logs.

## 23. Common Design Mistakes and How to Detect Them

| Mistake | Impact | Fix |
| --- | --- | --- |
| Assuming `@Cacheable` enables HTTP caching | Clients still send every HTTP request | Set proper HTTP policies at controller/gateway |
| Assuming `Redis DEL` clears CDN/browser too | Stale responses remain fresh at edge/client | HTTP TTL/revalidation, purge/versioned URLs |
| Using `no-cache` to forbid storing secrets | Body can still be stored/revalidated | `no-store` per security contract |
| `public` on user-specific responses | Cross-user data leak | `private/no-store`, authorization, and CDN bypass |
| Omitting `Vary` for header-based representations | Returning wrong language/encoding | Appropriate `Vary` or variant in URL |
| CDN stripping currency/locale query parameters | Cache collision | Configure complete keys, test multi-variant |
| Strong ETag not tied to representation bytes | Incorrect conditional requests/304 | Hash representation or use appropriate weak validator |
| Assuming 304 means DB is not called | Source QPS can remain high | Measure HTTP QPS and DB QPS separately |
| HTTP TTL longer than business hard deadline | Expired entries still served by CDN | Contract-aligned TTL, purge/bypass/validator |
| Caching 404 for too long | Newly created records stay "not found" | Short negative TTL, invalidate after create |
| Using `stale-if-error` for authorization decisions | Serving revoked access | Fail closed or read sufficiently fresh source |
| Enabling HTTP SWR and Caffeine refresh without version control | Multiple tiers reuse stale data | SourceVersion/generation/CAS and tests |
| Testing only with warm caches, not cold/expiry | Misses stampede and origin overload | Fault injection/scale-out/load testing |

## 24. End-to-End Test Suite

| Test | Setup | What to verify |
| --- | --- | --- |
| **L1 hit** | Warm Caffeine, call Spring directly | No Redis/DB calls on valid L1 hit |
| **L2 hit** | Clear L1, valid entry in Redis | No DB call; L1 refill does not extend source hard deadline |
| **Browser hit** | Repeat request in same browser while response is fresh | No network request sent if browser cache serves |
| **CDN hit** | Two clients call same public URL | Provider HIT observed; Spring not called on second request |
| **304** | Send matching `If-None-Match` | No body; metadata updates properly, not confused with 200 |
| **Validator change** | Commit new version | ETag reflects new representation |
| **Vary/locale** | Different query or `Accept-Language` | No cross-variant mix-up |
| **User isolation** | User A/B with different tokens | Shared HTTP cache never serves A's data to B |
| **Set-Cookie** | Response contains session cookie | Explicit policy prevents unintended shared caching |
| **404 → record create** | Cache NOT_FOUND then create resource | Record appears within allowed freshness bound |
| **Commit → CDN** | DB v18, Redis evicted, CDN holds v17 | Old copy does not exceed freshness/business contract |
| **Stale refill** | v17 loader paused, writer commits v18 and evicts | Guard rejects v17 loader |
| **Replica lag** | Primary v18, replica v17 | Read path requiring v18 does not receive v17 |
| **CDN failure** | Bypass edge cache | HTTP origin absorbs increased load within budget |
| **Redis failure** | App misses L1/L2, Redis timeout | Bounded source fallback, no forbidden stale served |
| **SWR/stale-if-error** | Origin slow/failing after HTTP TTL | Stale served within window and provider behavior |
| **Header middleware** | Pass through auth filter/compression/gateway | Final headers reaching client match design |
| **Cache poisoning** | Vary query/host/variant headers | Attacker-controlled response not served to other users |

### Cross-Tier Hard Deadline Test

```text
Given:
  Product v18 is only valid until 10:02:00
  Redis hardExpiresAt = 10:02:00
  CDN s-maxage = 300 seconds starting at 10:00:00

When:
  At 10:03:00 client GETs via CDN and still gets CDN HIT v18

Then:
  If business rules forbid serving v18 after 10:02:00, this is a FAIL.
  Properly expiring Redis does not help because the request never reached Redis.
  Must reduce HTTP freshness, purge/version URLs, or bypass
  for read paths requiring current data.
```

## 25. Practice Exercise: Product API and Orders API

A system has **6 Spring Boot instances** with Caffeine L1, Redis L2, PostgreSQL Catalog, and a CDN in front of the API. Product descriptions are public and change a few times per hour. The Orders API returns private data per bearer token.

The team proposes:

```http
GET /api/v1/public/products/42?locale=vi
Cache-Control: public, max-age=60, s-maxage=300
ETag: W/"product-42-vi-v18"
```

Meanwhile, the Redis data cache has a 120-second hard deadline and Caffeine L1 TTL is 20 seconds.

**Requirements:**

1. Diagram browser → CDN → Spring → Caffeine → Redis → PostgreSQL, distinguishing the four hit types.
2. Why doesn't `@Cacheable` on a service automatically make the CDN cache HTTP responses?
3. Why can HTTP `s-maxage=300` violate the source data's 120-second hard deadline? Redesign the freshness policy.
4. Distinguish `no-cache` and `no-store`. Which policy should the Orders API use?
5. If locale is in the query, what must the CDN cache key preserve? If selected via `Accept-Language`, which `Vary` is needed?
6. Construct a version 18 ETag scoped by product, locale, and schema. When should weak vs. strong validators be used?
7. Write an `If-None-Match` request and explain when 304 vs. 200 is returned. Why does 304 not necessarily save DB CPU?
8. Writer commits v19 and evicts Redis, while Caffeine B and CDN still hold v18: what is needed at each tier?
9. A loader reads v18 before v19 commits and puts it after eviction: design `sourceVersion` floor/generation/CAS and test with a latch.
10. With 10,000 requests/second, 30% browser hits, 60% CDN hits on browser misses, 75% L1 hits on requests reaching the app, and 90% L2 hits on L1 misses: calculate Spring QPS, Redis QPS, and DB miss QPS.
11. Why is `Vary: Authorization` not considered a security substitute for not shared-caching Orders responses?
12. Design a dashboard combining CDN HIT, HTTP 304, byte egress, Redis/L1 hit, DB QPS, version mismatch, and API p99.

**Suggested answer for question 10:** 7,000 requests/second to CDN, 2,800 to Spring, 700 Redis lookups, and 70 misses to the source, **before accounting for refreshes/retries**.

## 26. Pre-Deployment Checklist

- [ ] Clearly identified whether what is cached is an application object or an HTTP response representation.
- [ ] Diagrammed browser/CDN/Spring/Caffeine/Redis/source with per-tier metrics.
- [ ] Understood that `@Cacheable` does not automatically emit `Cache-Control` or purge the CDN.
- [ ] Hit ratios use an explicit denominator and count only valid hits meeting freshness and permission rules.
- [ ] Public data is marked `public` only when every request matching the same variant may share it.
- [ ] Personal/permissioned data uses `private`/`no-store` per policy and is never shared-cached.
- [ ] `no-cache` is not confused with disallowing storage; `no-store` is not confused with Redis `DEL`.
- [ ] `max-age`, `s-maxage`, `Age`, and `Expires` have been verified on actual responses.
- [ ] HTTP freshness does not exceed contractual business hard deadlines.
- [ ] `Vary` or URI/CDN keys reflect locale, currency, schema, and relevant variants.
- [ ] Raw `Authorization` or `Cookie` values are never used as metric labels or unsafe proxy keys.
- [ ] ETag/`Last-Modified` match the representation; `304` responses carry no full body.
- [ ] Negative `404` and redirect responses have suitable TTLs/invalidation.
- [ ] SWR/`stale-if-error` are enabled only when supported by the provider and allowed by business logic.
- [ ] Separate invalidation exists for Redis, multi-JVM Caffeine instances, and the CDN if needed.
- [ ] Version/generation/CAS guards protect against stale refills and handle replica lag.
- [ ] Commit-to-invalidation lag has been examined per tier, with an outbox designed if event durability is required.
- [ ] Endpoints finalizing inventory, pricing, balances, and permissions still confirm at the authoritative source.
- [ ] Tested browser/CDN hits, `304`, `200`, `Vary`, cookies, authorization, cold start, and failover.
- [ ] Dashboards measure bytes, HTTP origin QPS, DB QPS, p95/p99, staleness, and cost.

## Conclusion

**Application data caching and HTTP response caching are two independent optimization layers that can both sit on a single read path.** Caffeine and Redis store business values to reduce source queries once a request reaches Spring, whereas HTTP caches store response representations so a browser, proxy, or CDN can serve them **even before reaching the application**. Therefore, Redis eviction does not automatically delete HTTP responses, `@Cacheable` does not automatically create HTTP caching policies, and HTTP ETag/`304` does not replace `sourceVersion`/CAS on cached data. To optimize without returning wrong results, design keys, TTLs, validators, authorization, and invalidation **tier by tier**, then measure HTTP QPS, DB QPS, bytes, latency, and freshness; critical business decisions still belong to the authoritative source.
