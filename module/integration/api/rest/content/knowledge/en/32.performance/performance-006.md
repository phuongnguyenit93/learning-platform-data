# Multi-Tier Caching and Verifying Freshness After Mutations

## 1. Fast Caches Must Never Serve Wrong Data

A Java/Spring application exposes a retail REST API: a user opens a product page, calls `GET /api/products/BOOK-01`, and receives a price of 350,000 VND. To cut database queries, the system caches across browser, CDN, API gateway, and Redis. An administrator updates the price to 320,000 VND, yet some shoppers still see the old price; others send `If-None-Match` and receive `304`, keeping the stale representation.

The issue is not **cache hit ratio** alone: caching succeeds only when it serves the **right representation, to the right principal, at the right time, under the agreed consistency contract**. Performance that leaks another customer's order, validates an old ETag after access revocation, or causes duplicate payment POSTs is unacceptable performance.

In the **INTEGRATION_API_REST** module, this lesson ties resource/URI design, GET/PUT/PATCH, status codes, `Cache-Control`, ETag, idempotency, authentication/authorization, OpenAPI, and Java/Spring testing into one topic: **multi-tier caching and verifying data validity after mutations**.

After this lesson, you should be able to:

1. Map the cache layers, identify who owns each copy, and define staleness bounds.
2. Choose HTTP freshness directives and validators, separating **cache lifetime** from **version correctness**.
3. Design cache keys, tenant scopes, content variants, and policies for private resources.
4. Implement cache-aside and invalidation in Spring with explicit transaction boundaries.
5. Spot races among cache fill, updates, eviction, and CDN purges; apply versioned keys or outbox patterns when needed.
6. Test read-after-write, conditional GET, rollbacks, concurrency, and performance using MockMvc, HTTP clients, and Redis integration tests.

> **Principle:** A cache is an expiring copy of source data, not the source of truth. After any write, define explicitly when copies at **each tier** become invalid and **how to prove** it.

## 2. Multi-Tier Architecture: What Does a GET Pass Through?

~~~mermaid
flowchart LR
    B[Browser cache] --> C[CDN / edge]
    C --> G[API gateway / reverse proxy]
    G --> A[Spring REST application]
    A --> R[Redis / distributed cache]
    R --> D[(Database source of truth)]
    A --> L[Local in-process cache]
    L -.-> D
~~~

This diagram shows **possible locations where copies may live**, not that every request always traverses both Redis and a local cache in sequence. A deployment may use browser/CDN plus **Redis only**, or local cache plus DB; a gateway may not cache at all. On a CDN cache hit, Spring **never receives the request**, so app-only metrics miss that traffic.

| Tier | What can it store? | Refresh mechanism / limits |
|---|---|---|
| **Browser** | GET responses, images, scripts per HTTP policy | Freshness, conditional GET, browser clearing/invalidation |
| **CDN / reverse proxy** | Shared cacheable public representations | TTL, surrogate keys, provider purges, revalidation |
| **API gateway** | Per-route responses, API policies | Gateway cache-key and auth/cache rules |
| **In-JVM local cache** | Objects/DTOs by key | TTL/size caps, per-node eviction; **not shared across pods** |
| **Redis / distributed cache** | Serialized views or query results | TTL, atomic operations, eviction, versioned keys |
| **Database / durable store** | Transactional business state | Source of truth; read replicas may lag |

**One resource can exist in multiple versions simultaneously:**

~~~text
DB revision=19        new price 320000
Redis revision=19     new price 320000
CDN revision=18       old price 350000
Browser revision=17   very old price
~~~

Evicting Redis does not automatically purge the CDN or browsers. A successful CDN purge does not guarantee every open browser tab drops a still-fresh local copy. Define a **maximum staleness contract**: for instance, public catalog entries may lag up to 60 seconds; checkout pricing must be recomputed server-side from sufficiently fresh authoritative data; orders containing PII are never stored in shared CDNs.

### 2.1. Benefits and Costs of a Hit

A **cache hit** reduces network round-trips, CPU, DB queries, and latency. Yet hits at different tiers mean different things:

- **Browser hit:** fastest for the user; may not even send an HTTP request to the edge.
- **CDN hit:** skips the origin service, yet may observe stale data relative to the DB.
- **Redis hit:** spares the DB; still incurs network/serialization cost between app and Redis.
- **Local hit:** skips Redis round-trips; difficult to invalidate across multiple pods.

Track **hit ratios per tier and per route**, rather than citing a single 95% global hit ratio and assuming product GETs and order GETs are both fast and accurate.

### 2.2. Matching Caching Models to Data Sensitivity

| Resource category | Suggested approach | Boundary |
|---|---|---|
| Images/assets with versioned/hashed URLs | Long-lived public CDN cache, immutable | Content changes must change URL/version |
| Public catalog with controlled updates | CDN + Redis, short TTL, purge/version on update | Displayed price may lag within published bounds |
| Personal orders | **Private/no-store** at HTTP; app cache only with strict ACL/keys | Never let another tenant receive the same cached object |
| Account balances / permissions / checkout totals | Favor authoritative sources, cache with extreme care | Never rely on catalog caches to charge money |
| Aggregate reports | Precompute/cache by version/filter | Specify "as-of time" and verify after backfills |

Final choices depend on **sensitivity, write frequency, staleness tolerance, query cost, and consistency requirements**. Never force every route onto the same TTL.

## 3. HTTP Cache Semantics: Freshness and Validation Are Different

HTTP caching applies mainly to storable/reusable responses under HTTP rules; **GET/HEAD** are the primary examples. For REST APIs, `200 OK` GET responses can be cached when policy permits; caches can serve stored content without contacting the origin while still fresh.

### 3.1. Key Directives

| Directive | Practical meaning |
|---|---|
| **Cache-Control: max-age=60** | Maximum freshness of 60 seconds relative to response age |
| **Cache-Control: s-maxage=120** | Freshness for **shared caches** like CDNs, overriding `max-age` on shared caches |
| **Cache-Control: public** | Allows shared caches to store the response when other rules allow; does not make sensitive data safe |
| **Cache-Control: private** | Shared caches **must not store** the response; private browser caches may store it |
| **Cache-Control: no-cache** | **May be stored**, yet must **revalidate successfully** before each reuse |
| **Cache-Control: no-store** | Compliant caches must not store the designated request/response; choose for sensitive data |
| **Cache-Control: must-revalidate** | Never serve stale once revalidation is required and unreachable, per HTTP rules |
| **stale-while-revalidate** | Permits serving stale within a bounded window while revalidating asynchronously, if supported and contract-approved |
| **stale-if-error** | Permits serving stale for a window on origin error, if supported and policy-approved |

**`no-cache` does not mean "do not store".** If the goal is keeping confidential order details off browsers and CDNs, **`no-store`** is appropriate. **`private` does not block browser caching**; for sensitive session/user records, consider `no-store`.

~~~http
GET /api/products/BOOK-01 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60, s-maxage=120
ETag: "product-BOOK-01-v18-json"
Vary: Accept-Encoding

{"sku":"BOOK-01","name":"Java API Design","priceMinor":350000}
~~~

Here browsers may treat the representation as fresh for ~60 seconds, while shared CDNs may use `s-maxage=120`. **ETags do not unify two different TTLs.** If shoppers must see price updates immediately, purging the CDN alone is insufficient while browsers hold a fresh copy.

**Actual response age** is also affected by `Date`, `Age`, transit time, heuristics, and HTTP caching rules. Never assume "TTL starts when Spring emits the body" if the response has already sat in a CDN for tens of seconds. Inspect `Age` when investigating shared-proxy cache hits.

### 3.2. Conditional GET with ETag

Once a stored representation becomes stale, clients can ask the server whether the version changed:

~~~http
GET /api/products/BOOK-01 HTTP/1.1
If-None-Match: "product-BOOK-01-v18-json"
Accept: application/json

HTTP/1.1 304 Not Modified
ETag: "product-BOOK-01-v18-json"
Cache-Control: public, max-age=60, s-maxage=120
Vary: Accept-Encoding
~~~

**304 carries no response body.** Caches/clients merge 304 metadata with the matching stored representation to continue using it; 304 **does not prove the data is the latest in the DB** if the server compares ETags against a stale Redis copy.

After updating the price and bumping the version:

~~~http
GET /api/products/BOOK-01 HTTP/1.1
If-None-Match: "product-BOOK-01-v18-json"
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-BOOK-01-v19-json"
Cache-Control: public, max-age=60, s-maxage=120

{"sku":"BOOK-01","name":"Java API Design","priceMinor":320000}
~~~

For GET, `If-None-Match` uses **weak comparison** under HTTP semantics; servers should handle ETag lists and `*` properly rather than naive single-string equality. For **`If-Match`** preventing lost updates, **strong comparison** is required: weak ETags (`W/`) are unsuitable for optimistic updates. ETags must represent the **selected representation**, which can differ by `Content-Encoding`, language, or projection; never reuse one validator across distinct variants.

**`Last-Modified` / `If-Modified-Since`** is an alternative validator; its one-second granularity cannot distinguish two updates within the same second using timestamps alone. For frequent mutations or strict checks, prefer **semantic versioned ETags**. Never use JVM wall-clock time as `Last-Modified` when disconnected from actual data versions.

### 3.3. Caching Differs from Optimistic Concurrency

~~~http
PATCH /api/products/BOOK-01 HTTP/1.1
Authorization: Bearer <admin-token>
Content-Type: application/merge-patch+json
If-Match: "product-BOOK-01-v18-json"

{"priceMinor":320000}
~~~

If the source of truth is already at v19, precondition v18 fails: return **412 Precondition Failed** and **do not overwrite**. If the caller lacks permission to change prices, reject with **403/404 per policy** before disclosing version details. **`If-Match`/412 guards concurrent writes**, whereas **`If-None-Match`/304 trims read transfers**; they complement each other without substituting one for the other.

HTTP caches may automatically invalidate stored responses for the target URI when unsafe methods receive successful responses per HTTP rules, **yet that does not guarantee Redis layers, other CDNs, or browser tabs are purged**. Explicit application invalidation remains essential.

### 3.4. Vary and Representation Variants

For instance, a response differing by **Accept-Language** must declare **Vary: Accept-Language**; otherwise a cache might serve Vietnamese to an English-preferring client. **Vary: Accept-Encoding** may be required for compressed representations; for CORS reflecting an allowlisted origin, consider **Vary: Origin**.

**Do not rely on `Vary: Authorization` as a general mechanism for shared caching of personal data.** Shared caches and authenticated responses have special HTTP rules and product-specific proxy behaviors; safer defaults for private orders or profiles are **`Cache-Control: private/no-store`**, server-side auth and ACL checks, and internal keys scoped by tenant/subject when caching is truly justified.

## 4. After Mutations: Defining "Cache Validity" via Invariants

To evaluate invalidation, define the **commit completion point** and the consistency model the product requires. Three common levels:

1. **Bounded staleness:** data may lag by at most N seconds. Suits versioned catalogs/images where updates need not appear instantaneously.
2. **Read-your-writes:** the actor who just completed a PATCH **must observe the new version** on subsequent reads along guaranteed paths, even if other users briefly see the prior version within bounds. Requires session/version pinning or cache bypass.
3. **Strong/linearizable visibility:** after commit, every subsequent read in scope must observe the new version. Hard across browsers, CDNs, and replicas; may require **no caching**, leader reads, or tight version coordination.

**Saying "the cache is cleared after updates" is not a contract.** Across multiple tiers, deleting tier A may complete after PATCH returns HTTP 200, while reads from tier B still serve old data. Document **propagation latency**, purge-failure behavior, and verification steps.

### 4.1. Policy Matrix by Business Action

| Action | Required freshness | Implementation impact |
|---|---|---|
| GET public product info | Staleness ≤60s acceptable | Finite TTL, best-effort CDN purge |
| Admin PATCHes price and immediately GETs | Read-your-writes for admin | Post-commit read from authoritative version, bypassing stale caches |
| POST checkout using catalog prices | Price **finalized server-side** at checkout time | Never trust browser/CDN prices; recompute from fresh authoritative data |
| GET buyer's own order | Zero cross-tenant leakage, sufficiently fresh status | Per-request authorization, `no-store`/`private`, avoid shared cache |
| GET inventory for reservation | Consistent per reservation rules | Never treat cached stock counts as order-placement guarantees |

A system can maintain two consistency windows: a **public catalog** tolerating tens of seconds of staleness alongside a **checkout path** reading separately verified authoritative data. Extending TTLs to boost hit ratios must never silently alter checkout invariants.

### 4.2. What Tiers Does an Update Traverse?

~~~mermaid
sequenceDiagram
    participant A as Admin client
    participant S as Spring API
    participant D as Database
    participant R as Redis cache
    participant C as CDN
    participant B as Another browser
    A->>S: PATCH product (If-Match v18)
    S->>D: UPDATE price, revision=19
    D-->>S: COMMIT
    S->>R: Evict old key / publish version
    S->>C: Purge path or surrogate key
    S-->>A: 200 v19
    B->>C: GET product
    C-->>B: 200 v18 if purge has not arrived
    Note over S,C: Requires propagation SLA or versioned URL/key
~~~

This diagram **illustrates one ordering**, not a guarantee that Spring waits for Redis/CDN purges before returning 200. If CDN purge lags or fails, other users can still receive v18. **Choose realistic contracts:** e.g., PATCH commits only guarantee DB persistence with public views converging within 60s, or publishing a new price waits for purge/version-switch completion before exposure.

### 4.3. Evict Before or After Commit?

**Evicting before transaction commit** is hazardous:

~~~text
T1: Evict cache key product/BOOK-01
T2: GET cache miss -> reads old DB price v18 -> fills cache with v18
T3: UPDATE commits new price v19
T4: Cache still holds v18
~~~

Evicting **after commit** avoids this simple race, yet another race remains:

~~~text
T1: GET cache miss, starts slow DB read of v18
T2: UPDATE commits v19
T3: Invalidate key v18
T4: Slow GET completes and writes v18 into cache (stale refill)
~~~

This explains why **transactional `AFTER_COMMIT` eviction + TTL** usually yields *eventual consistency*, not guaranteed freshness on every post-commit read. Mitigate with **versioned cache keys**, version checks before filling, optimistic compare-and-set in cache, serializing updates/reads via a coordinator, or bypassing caches on strict paths depending on correctness needs.

### 4.4. Versioned Keys and Generations

Instead of a single mutable key:

~~~text
catalog:BOOK-01             -> overwritten between v18 and v19
~~~

Use:

~~~text
catalog:BOOK-01:revision:18 -> immutable v18
catalog:BOOK-01:revision:19 -> immutable v19
catalog-current:BOOK-01     -> revision 19
~~~

On reads, **fetch the current revision from a sufficiently fresh, trustworthy source**. If the **`catalog-current` pointer itself** is cached stale, versioned keys can still return v18. Atomically update the pointer post-commit or read versions from DB/version service, and enforce TTL/cleanup for old keys.

Versioned asset URLs (like `/static/app.a1b2c3.js`) are simpler: content is immutable, and updates swap URLs in HTML/manifests. For business resources sharing the **same URI with mutating content**, ETags and versions must align with selected representations and invalidation.

### 4.5. Cache-Aside, Write-Through, and Write-Behind

| Pattern | Mechanism | Trade-offs |
|---|---|---|
| **Cache-aside** | Read cache → on miss load DB → put; on write update DB and evict | Simple, common; vulnerable to refill races and miss storms |
| **Write-through** | Update cache + datastore on write path | Needs ordering/atomicity design; cache success does not guarantee DB commit |
| **Write-behind** | Write cache first, flush to DB asynchronously in batches | Boosts throughput yet risks lost writes and source-of-truth divergence |
| **Refresh-ahead** | Proactively reload near TTL expiry | Cuts misses yet can serve stale when upstream changes abruptly |
| **Read-through** | Cache provider invokes loader | Cuts boilerplate; does not solve multi-tier invalidation alone |

For REST APIs handling money, inventory, or order state transitions, avoid treating write-behind caches as **committed transaction state** without explicit durability, ordering, and recovery guarantees.

## 5. Synchronizing Updates Across Replicas and CDNs

When multiple Spring pods share Redis, **evicting Redis** clears the shared copy read by all pods. If pods also maintain local Caffeine caches, invalidation events must broadcast to every pod or rely on short TTLs/versions; if one pod misses an event, it keeps serving stale data.

### 5.1. Transactional Outbox and Event Ordering

When pushing invalidations to a message broker or CDN:

1. Within **one database transaction**, persist v19 **and an outbox event** recording resource ID/revision.
2. After commit, an outbox relay publishes `ProductChanged(sku=BOOK-01, revision=19)`.
3. Cache consumers advance versions/evict **idempotently**; CDN invalidators trigger path or surrogate-key purges.
4. Monitor retries, dead-letter queues, and **invalidation lag**; do not equate publishing an event with CDN purge completion.

~~~text
DB TX: UPDATE products revision=19
       INSERT outbox(product_changed, sku=BOOK-01, revision=19)
       COMMIT

Outbox relay -> Redis invalidation / CDN purge / projection refresh
              -> acknowledge with retry + observability
~~~

Events can arrive **late, duplicated, or out of order**. Never let a delayed `revision=18` event roll the current pointer backward from 19 to 18; check monotonic revisions on apply. Also handle **creates, deletes, restores, and visibility changes**: purging one detail URI misses search collections, aggregates, filters, and paginated lists.

### 5.2. Invalidation Across Resources, Collections, and Variants

Changing BOOK-01's price can affect:

- `GET /api/products/BOOK-01` across locales and encodings.
- `GET /api/products?category=books&sort=price` and search pages.
- "Related products", recommendations, or summary reports.
- CDN-cached HTML/JSON fragments and browser-stored representations.

Two common techniques: **dependency/surrogate-tag purges** (if CDN-supported) or **generation keys** for related sets. Single-URI purges miss query variants, while flushing the entire cache triggers a **cache stampede**. Keep dependency graphs manageable with TTL fallbacks.

### 5.3. Upper Bounds When Invalidation Events Fail

If a catalog permits at most 60s staleness, setting **60s TTL on every tier** serves as a fallback, **yet you cannot simply compare independent TTLs and claim ≤60s staleness from commit**. Lower caches can pull v18 right before expiry, resetting a fresh 60s window at an upper tier and extending staleness across multiple hops.

To guarantee "≤60s from DB mutation", model **end-to-end max staleness**: source version age, per-tier TTLs, refill TTL resets, event/purge latency, and queue delays. Attach verifiable **`updated_at`/revision** or **`data-as-of`** metadata to bound true data age. Avoid renewing age as "fresh for another 60s" at each hop without tracking origin timestamps.

**When purges fail**, choose explicitly: temporarily bypass/disable caching, return stale data with contract-defined warnings, or block sensitive actions. Checkout must never silently trust stale prices just because CDN purges failed.

## 6. Java/Spring: Cache-Aside for a Public Catalog

Suppose **Redis** acts as a shared cache across Spring instances while public product GETs carry a 60s HTTP TTL. Spring's Cache abstraction makes cache-aside concise, though you must understand what annotations **do** and **do not** guarantee.

### 6.1. Read Service with `@Cacheable`

~~~java
import java.util.concurrent.TimeUnit;
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

record CatalogView(
        String sku, String name, long priceMinor, long revision) {}

interface CatalogRepository {
    CatalogEntity getRequired(String sku);
    CatalogEntity getForUpdate(String sku);
}

@Service
class CatalogReadService {
    private final CatalogRepository repository;

    CatalogReadService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "catalogBySku",
               key = "#p0", sync = true)
    public CatalogView find(String sku) {
        CatalogEntity entity = repository.getRequired(sku);
        return new CatalogView(entity.sku(), entity.name(),
            entity.priceMinor(), entity.revision());
    }
}
~~~

This is a **Java fragment**: `CatalogEntity`, repository, and exception mappings must be defined in the app. Enable **`@EnableCaching`** and configure a concrete **`CacheManager`**; otherwise Spring applies no caching interceptor. Never cache session-bound JPA entities; immutable DTOs simplify serialization and prevent leaking internal fields.

- **`key = #p0`** (first argument, SKU) is safe **only because the public catalog** shares an identical representation for all callers. If data varies by tenant/locale/currency/role, include those dimensions in the key or **avoid shared caching**.
- **`sync = true`** asks providers supporting synchronized loading to coalesce concurrent misses for the same key; it limits stampedes **within the provider's lock scope**, not necessarily across all pods/CDNs.
- TTL, max size, serializers, and Redis connection policies **live outside `@Cacheable`**. Configure `CacheManager`/Redis explicitly and test real TTL behavior.
- Spring cache advice relies on **proxies**; self-invocation within the same class can **bypass `@Cacheable`**. Verify through the bean proxy and real hit/miss metrics rather than trusting annotations alone.

### 6.2. GET Controller with Cache-Control and Conditional Requests

~~~java
import java.util.concurrent.TimeUnit;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.context.request.WebRequest;

@RestController
@RequestMapping("/api/products")
class CatalogController {
    private final CatalogReadService catalog;

    CatalogController(CatalogReadService catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{sku}")
    ResponseEntity<CatalogView> get(
            @PathVariable String sku, WebRequest request) {
        CatalogView view = catalog.find(sku);
        String etag = "\"catalog-" + sku
            + "-revision-" + view.revision() + "\"";
        CacheControl policy = CacheControl
            .maxAge(60, TimeUnit.SECONDS).cachePublic();

        if (request.checkNotModified(etag)) {
            return ResponseEntity.status(304)
                .eTag(etag).cacheControl(policy).build();
        }
        return ResponseEntity.ok()
            .eTag(etag).cacheControl(policy).body(view);
    }
}
~~~

**ETag notes:** this assumes `revision` increments whenever **any public JSON field** changes and there are no other selected representation variants. If JSON varies by locale, currency, field selection, or `Content-Encoding`, strong ETags must distinguish **each representation** (or use weak validators where appropriate). Never emit identical strong ETags for two distinct byte representations. When **`CatalogReadService` reads stale v18 from Redis**, `checkNotModified` can erroneously return **304 after the DB is at v19**; Spring implements HTTP conditional syntax accurately without knowing the internal cache is stale.

**`WebRequest.checkNotModified`** handles conditional requests per Spring Web rules instead of manual `If-None-Match` string comparison; explicitly returning `ResponseEntity` 304 above clarifies intent. Controllers do not **enforce** Redis/CDN freshness; that invariant belongs to the data and cache orchestration layers.

For responses carrying personalized prices or account-specific discounts, **never use `cachePublic()`** or share keys across users. Use `private`/`no-store` or a security-scoped, versioned cache design.

### 6.3. Write DB Then Evict After Commit

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.event.TransactionPhase;

record CatalogChanged(String sku, long revision) {}

@Service
class CatalogWriteService {
    private final CatalogRepository repo;
    private final ApplicationEventPublisher events;

    CatalogWriteService(CatalogRepository repo,
                        ApplicationEventPublisher events) {
        this.repo = repo;
        this.events = events;
    }

    @Transactional
    public void updatePrice(
            String sku, long newPriceMinor, long expectedRevision) {
        CatalogEntity product = repo.getForUpdate(sku);
        if (product.revision() != expectedRevision) {
            throw new StaleRevisionException();
        }
        product.setPriceAndIncrementRevision(newPriceMinor);
        // JPA dirty checking/flush or repository save per implementation.
        events.publishEvent(
            new CatalogChanged(sku, product.revision()));
    }
}

@Component
class CatalogEviction {
    private final CacheManager cacheManager;

    CatalogEviction(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void evict(CatalogChanged changed) {
        Cache cache = cacheManager.getCache("catalogBySku");
        if (cache != null) cache.evict(changed.sku());
    }
}
~~~

**`StaleRevisionException`** and `CatalogEntity` are application types; map stale revisions to HTTP **412 Precondition Failed** when clients supply a mismatched `If-Match`. For full HTTP correctness, the controller must also authenticate, authorize scopes/roles/tenants, parse **strong `If-Match`**, and avoid trusting untrusted version inputs. Even for public resources, write access belongs strictly to verified administrators.

Spring's `AFTER_COMMIT` event above is an **in-process event** only; it does not guarantee CDN purges, other pods' local caches, or delivery if the process crashes post-commit. With a shared Redis `CacheManager`, evicting the Redis key clears it for readers sharing that namespace; if local caches exist, pair with distributed invalidation. For reliable cross-process propagation, add a **durable transactional outbox** or equivalent.

**Consistency scope:** this snippet only triggers cache eviction after commit while the listener runs. It **does not** eliminate the stale-refill race in section 4; for immediate visibility requirements, add versioned cache keys, CAS, or operation-level cache bypass. Never equate `@TransactionalEventListener` with strong consistency.

### 6.4. Do Not Neglect Cache Configuration

Sample Redis `CacheManager` config defining TTL and serialization defaults:

~~~java
import java.time.Duration;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
@EnableCaching
class CatalogCacheConfig {
    @Bean
    RedisCacheManager cacheManager(
            RedisConnectionFactory factory) {
        RedisCacheConfiguration config =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(60))
                .disableCachingNullValues();
        return RedisCacheManager.builder(factory)
            .cacheDefaults(config)
            .build();
    }
}
~~~

This **Spring Data Redis illustration** omits complete serializer/type-compatibility settings, TLS/authentication, connection pooling, namespace prefixes, `maxmemory` policies, and DTO schema-change migrations. **Redis TTL is not CDN/browser TTL.** Test record serialization/deserialization against your actual Redis client and Spring Data Redis version; avoid storing JWTs/PII in shared Redis or colliding keys between dev and prod.

## 7. Cache Keys Are Part of the Security and Correctness Boundary

A valid cache key must incorporate every factor that **changes the selected representation** or data visibility. Example request:

~~~http
GET /api/orders?status=OPEN&sort=createdAt,desc&limit=20 HTTP/1.1
Authorization: Bearer <token-of-tenant-A>
Accept-Language: vi
~~~

A naive key like `"/api/orders"` conflates filters, pagination, tenants, and locales. A controlled application key might include:

~~~text
apiVersion=v2
operation=orders.list
verifiedTenant=tenant-A
verifiedSubject=buyer-17 (if permissions are user-scoped)
policyVersion=acl-42
filter=status:OPEN
sort=createdAt:desc,id:desc
cursor=<validated and canonicalized cursor>
limit=20
locale=vi
representation=json-v3
~~~

Tenant, subject, and `policyVersion` must come from **verified identity/policy**, never client-controlled headers or query params. **Never place raw `Authorization` tokens in keys** (risks leaks and key churn); if deriving keys from hashes/tokens, maintain a threat model, log redaction, and revocation strategy. When ACLs are complex, building safe keys often costs more than caching saves: prefer **not caching private lists in shared tiers**.

### 7.1. Canonicalization Prevents Cache Fragmentation and Poisoning

Two semantically equivalent requests may reorder query params:

~~~text
GET /api/products?category=books&limit=20
GET /api/products?limit=20&category=books
~~~

When canonicalizing, account for **duplicate query keys**, **case sensitivity**, percent-encoding, default filters, and cursors. Normalize only when API semantics treat them as identical; never merge distinct queries. Never allow untrusted **`Host`, `X-Forwarded-Host`, or `X-Original-URL`** headers to steer cache namespaces or cached redirect targets.

### 7.2. Permissions Can Change Even When the Object Does Not

Suppose user A had access to order X, and access is later revoked. The order remains at v19 with the same ETag, yet A **must not receive `304`** to keep reading a stale cached body. When supporting private conditional GETs, **authenticate and authorize before comparing validators**, and enforce cache security/invalidation on membership changes.

For strictly private data, return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"ord-17","status":"CONFIRMED"}
~~~

**Never store private responses in public CDNs** merely because the method is GET. **`Cache-Control: no-store`** is usually simpler and safer than solving multi-tenant caching with dynamic ACLs.

**Switching responses to `no-store` does not erase copies already stored under older policies.** When remediating a caching misconfiguration that leaked data, evaluate active CDN/browser purges/revocations and follow incident response procedures rather than assuming a header deploy fixes existing cached copies.

### 7.3. Caching and Side-Effecting Requests

**GET must be safe**; cancelling orders or mutating state on GET lets prefetches, CDNs, and crawlers trigger unintended side effects. On **POST**, `Idempotency-Key` handles **retries of the same business intent**, not HTTP GET response caching. Never use request-body cache keys to "deduplicate" payments in place of a **durable idempotency ledger** with request fingerprints, scope, and transactions.

For **PUT/PATCH/DELETE**, enforce authentication, authorization, and concurrency control, emitting invalidations only after commit. Deletions can return **`404` or `410`** per contract; negative caching of "not found" requires short TTLs and invalidation on re-creation.

## 8. Verification Procedure After PATCH/PUT/DELETE

An engineer cannot simply hit GET on the **same app instance that performed the write** and declare multi-tier caching valid. Verification needs **baselines, writes, visibility checkpoints, multiple read paths, and pass/fail conditions**.

### 8.1. Read-After-Write Verification Protocol

Suppose public product GET returns **v18**, an authorized admin issues PATCH, and the DB commits **v19**:

1. **Baseline:** call GET through browser/edge/gateway and origin; record ETag, price, `Age`, `Cache-Control`, `Vary`, and CDN cache status headers if exposed.
2. **Write:** execute PATCH or PUT with **`If-Match: "catalog-BOOK-01-revision-18"`** and a valid admin token; verify `200`/`204`, transaction commit, and DB `revision=19`.
3. **Origin check:** read via a route **allowed to bypass caches in test**, verifying `revision=19`, `priceMinor=320000`.
4. **Application cache check:** hit multiple pods sharing Redis/local caches, confirming v18 is not returned past the contracted consistency window.
5. **Edge check:** GET through the CDN across multiple edge POPs if applicable, testing both plain requests and **conditional** requests with ETag v18.
6. **Client check:** a browser holding v18 must receive **200 v19** upon revalidation, or observe v18 only within its remaining freshness window if allowed.
7. **Negative/security check:** unauthorized callers must receive `401`/`403`/`404` as specified, **never `304` leaking existence or preserving revoked data**.
8. **Recovery check:** simulate Redis timeouts, CDN purge failures, or duplicate events; verify deadlines, self-healing, and alerts.

**Avoid "cache busting" like `?random=...` to pretend invalidation passed.** That creates a brand-new cache key instead of proving the old key expired or invalidated. Cache busting helps diagnose where a response originates, yet tests must verify the **actual user-facing URI/key**.

### 8.2. Conditional GET Outcomes Matrix After Mutation

| Scenario | Client `If-None-Match` | Expected outcome |
|---|---|---|
| Source still v18, caller authorized, validator matches | ETag v18 | **304** with no body |
| Source is v19, cache updated properly | ETag v18 | **200 v19**, ETag v19 |
| Source is v19, client sends ETag v19 | ETag v19 | **304** with no body |
| Client sends no validator | None | **200** body per freshness/cache policy |
| User lost access to order even though representation unchanged | Prior ETag | **403/404** per policy, never 304 |
| Resource deleted | Pre-delete ETag | **404/410** per contract, never 304 |
| Gateway/Redis still knows only v18 | ETag v18 | May return a **freshness-violating 304** — bug that tests must catch |

**Verifying freshness** does not mean 304 must always flip to 200 instantaneously after every change. If the API specifies **bounded staleness**, the CDN may serve v18 within its published TTL. Tests should assert **when v19 must appear**, not fail over a response inside a legitimate staleness window.

### 8.3. Read-Your-Writes for Editors

A practical strategy right after an admin updates a price:

~~~text
PATCH /api/products/BOOK-01  -> DB commits revision 19
Server returns revision/ETag 19 -> Admin holds expectedMinVersion=19
Admin immediately GETs       -> Bypasses stale shared cache or
                                requests version >=19 at origin
If cache holds only revision 18 -> Refuse stale, read sufficiently fresh source
~~~

This requires **read paths aware of expected versions** and trustworthy version sources—not inventing a custom header and hoping CDNs honor it. Implement via a dedicated admin API with **`Cache-Control: no-store`**, primary reads, or versioned resource endpoints. **Never let clients declare what data is valid**: the server must verify the minimum version against authoritative state.

### 8.4. Delete and Re-Create: Often-Forgotten Negative Caching

If `GET /api/products/BOOK-99` caches `404` for 5 minutes and `POST` creates `BOOK-99` 10 seconds later, clients may keep seeing `404` from negative caches. Therefore:

- Set short **negative TTLs** with narrow key scopes.
- Invalidate negative cache entries upon successful create or restore.
- Never cache `404`s produced by **authorization hiding a resource** as a shared negative entry across principals.
- Distinguish `404` vs. `410` per contract; **`410 Gone`** also requires deliberate caching rules.

For `304` after delete, test carefully that old ETags **are never revalidated** because a Redis key was not evicted. When strong read-after-delete is promised, bypass any tier that could still hold the deleted version.

## 9. Optimizing Performance Without Creating Load Outages

### 9.1. Latency, Hit Ratio, and Cost

Suppose before caching, product GET p95 was **180 ms**; with Redis, p95 drops to **35 ms** under the same traffic load. Good sign—yet also track:

| Metric | Why it matters |
|---|---|
| **Hit ratio by tier/route** | Shows whether browser, CDN, Redis, or local cache drives gains |
| **Miss latency/p95/p99** | Misses may be slower than before due to lock contention or serialization |
| **Backend QPS & DB connection pool** | Confirm caching actually reduces origin load |
| **Eviction/invalidation lag** | Verify post-write staleness stays within contract |
| **Stale responses after commit** | Rate/duration of returning v18 after DB reaches v19 |
| **Cache memory, evictions, key count** | Detect churn, thrashing, or capacity overflow |
| **Redis errors/timeouts, CDN origin errors** | Confirm failure modes do not spike tail latency |
| **Business correctness** | Count of wrong prices, cross-tenant leaks, stale auth, duplicate charges |

**Hit ratio = hit / (hit + miss)** within the measured tier; when CDNs serve hits, the origin app never sees those requests. Never use cache hit ratio as a quality SLI for checkout; **p95/p99 and correctness** matter far more.

If a DB miss takes 150 ms, a Redis hit takes 3 ms, and hit ratio is 90%, ideal expected latency at that tier is near **17.7 ms** (excluding other overheads). That is only a simplified expectation; tail latency under load, queues, and stampedes violate independence assumptions.

### 9.2. Cache Stampede and Synchronized Loading

When a hot key's TTL expires, 1,000 concurrent requests can slam the database simultaneously. Mitigations:

- **Single-flight / per-key coalescing:** one loader executes while others wait/share the result; verify local vs. distributed lock scope.
- **TTL jitter:** stagger expiration times to prevent synchronized mass expiry.
- **Refresh-ahead:** refresh before expiry when bounded staleness is allowed and origin capacity tolerates it.
- **Bounded stale serving:** bounded `stale-while-revalidate` / `stale-if-error` **where contractually acceptable**.
- **Concurrency limiter:** cap concurrent misses hitting the DB with bounded queues/timeouts instead of unbounded pass-through.

Never use `stale-if-error` for revoked permissions, sensitive balances, or checkout totals just to boost availability metrics. When using **`stale-while-revalidate`**, measure actual staleness duration and refresh-failure behavior; every caching layer can stretch staleness beyond expectations.

### 9.3. Negative Caches and Cache Poisoning

**Negative caching** of 404/empty results reduces lookups for nonexistent IDs, yet risks stale errors after creation, backfills, or permission grants. **Cache poisoning** occurs when untrusted request inputs influence cache keys or cached responses, causing other users to receive corrupted content. Defend with canonicalization, `Host`/forwarded-header validation, key-size caps, strict `Content-Type`, and origin/currency/language validation; never embed `Authorization`-derived data in public responses.

When Redis is unavailable, systems may **fall back to the DB** behind circuit breakers/concurrency limits, avoiding turning a Redis outage into a DB stampede. On sensitive paths where freshness/authorization cannot be guaranteed, **failing closed or returning 503** is safer than serving unverified stale copies.

### 9.4. Load Tests Must Mix Reads, Writes, and Faults

A benchmark firing repeated GETs for a single SKU creates a **100% hot cache** unrepresentative of production. Include:

1. **Warm-up:** clarify cold/warm cache state and reset metrics cleanly.
2. **Traffic mix:** hot and cold SKUs, varied queries, and realistic PATCH/DELETE/CREATE rates.
3. **Variants:** locales, pagination, and tenants (within safe synthetic fixtures).
4. **Faults:** slow Redis, slow DB, CDN purge failures, cache restarts.
5. **Correctness assertions:** updated versions appear within freshness bounds, zero cross-tenant leakage.
6. **Per-tier metrics:** p50/p95/p99, QPS, error rates, hit/miss, backend load, and invalidation lag.

Set thresholds from product requirements rather than assuming **90% hit** or **50 ms** p95 is always the right goal. Never run load tests that overload production outside authorized maintenance windows.

## 10. Spring/HTTP Testing: From ETags to Real Invalidation

### 10.1. MockMvc Verifying Conditional GET and HTTP Headers

The controller from section 6 can be tested with **MockMvc**. Below is a **JUnit fragment** mocking `CatalogReadService` (not testing Redis):

~~~java
@Test
void unchangedRepresentationReturns304WithoutBody() throws Exception {
    given(catalog.find("BOOK-01"))
        .willReturn(new CatalogView(
            "BOOK-01", "Java API Design", 350000, 18));

    mvc.perform(get("/api/products/BOOK-01")
            .header("If-None-Match",
                "\"catalog-BOOK-01-revision-18\""))
        .andExpect(status().isNotModified())
        .andExpect(header().string(
            "ETag", "\"catalog-BOOK-01-revision-18\""))
        .andExpect(content().string(""));
}

@Test
void changedRepresentationReturns200AndNewVersion() throws Exception {
    given(catalog.find("BOOK-01"))
        .willReturn(new CatalogView(
            "BOOK-01", "Java API Design", 320000, 19));

    mvc.perform(get("/api/products/BOOK-01")
            .header("If-None-Match",
                "\"catalog-BOOK-01-revision-18\""))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "ETag", "\"catalog-BOOK-01-revision-19\""))
        .andExpect(header().string(
            "Cache-Control",
            org.hamcrest.Matchers.containsString("max-age=60")))
        .andExpect(jsonPath("$.priceMinor").value(320000));
}
~~~

**Test fixture notes:** add `@WebMvcTest(CatalogController.class)`, `MockMvc`, `@MockitoBean CatalogReadService`, JUnit/Mockito/Spring Test imports, and appropriate security/filter setup. On older Spring Boot/Spring Framework versions, the mock override annotation may differ. Running a slice without auth/security filters **only proves HTTP handling against mocked data**, not access control or Redis invalidation.

Never write a test asserting `304` when the mocked backend returns v18 for `If-None-Match` v18 and conclude all caches are up to date: that exact test **cannot detect stale internal caches**.

### 10.2. Cache-Aside and Transaction Integration Tests

A meaningful test needs a **real Spring context + Redis + database**, such as Redis/Testcontainers and a test DB instance. Scenario:

~~~text
Given: DB product=BOOK-01 revision=18, empty cache
When:  1st GET via CatalogReadService
Then:  DB query count +1, Redis holds revision=18

When:  2nd GET via same service
Then:  Zero additional DB queries; data is revision=18

When:  Authorized PATCH, If-Match v18 -> DB COMMIT revision=19
Then:  AFTER_COMMIT event processed / invalidation acknowledged

When:  GET again across multiple application instances
Then:  Current cache key does not serve v18 past contracted consistency bound
       Response 200 revision=19; updated ETag
~~~

**Do not call GET again before the transaction commits** and mistake it for read-after-write. In tests annotated `@Transactional`, the test transaction may **not have committed**, preventing `@TransactionalEventListener(AFTER_COMMIT)` from firing; use **`TestTransaction.end()`**, deliberate commit setup/cleanup, or real HTTP calls against a running server to observe true boundaries.

Redis TTL tests must run against a **real Redis client/cache** to verify expiration and serializers. Use **fake `Clock`/virtual time** in app logic where supported; when waiting on real TTLs, use bounded polling with deadlines rather than unbounded `Thread.sleep`. For multi-pod behavior, an in-memory `CacheManager` never proves cross-instance eviction.

### 10.3. Race Condition: GET Miss Concurrent with PATCH

Coordinate concurrency using `CountDownLatch`/barriers or a controllable repository:

~~~text
T1: GET cache miss, pause before putting v18
T2: PATCH commits v19, emits invalidation v19
T3: Release T1; stale loader attempts to put v18
T4: Subsequent GET right after consistency checkpoint
~~~

If the contract mandates **strong read-after-write**, the test must observe v19 and the implementation needs version checks/CAS or cache bypass. Under **eventual consistency** and TTLs, assert v18 disappears within published staleness bounds while logging/measuring lag. Repeat race tests multiple times in CI, as races depend on thread scheduling.

Test **out-of-order event delivery** similarly: apply revision 19 then revision 18; cache/version pointers **must not regress** to 18. Also test **duplicate events**, Redis restarts, purge `429`/`503`s, and outbox retries. A perfect mock event publisher never proves real relay resilience.

### 10.4. Security: Cache Keys Must Enforce ACLs

For private orders, write integration tests with **two genuinely differently authorized principals**:

| Case | Outcome |
|---|---|
| User A reads order A first | `200` with accurate body |
| User B knows order A's ID | **`403`/`404`** per policy, never receives A's cached body |
| Admin revokes A's access | A never receives `200`/`304` for revoked data |
| User B changes query filters/cursor | Never receives A's cached list |
| Browser cookie/session request | `Cache-Control: private/no-store`, CSRF/auth per model |
| Expired JWT retries GET | Never relies on a prior cached `200` to bypass auth |
| Order GET with stale `If-None-Match` | Authorization runs **before** deciding `304` |

Spring Security Test's `jwt()` **does not verify JWT signatures, issuers, or audiences**. Test JWT decoder/security integration separately. To test real CDN/browser paths, send requests through the actual edge with two clients holding distinct tokens; **cURL and Java `HttpClient` do not enforce SOP/CORS like browsers**, so add browser tests and check `Access-Control-Expose-Headers` if frontend code needs `ETag` or `Location`.

### 10.5. CDN and Browser: Testing Through the Real Path

Additional end-to-end checks:

1. Read a public product through the edge domain, recording `ETag`, `Age`, and CDN cache-status headers.
2. Mutate with admin credentials and confirm the new DB revision.
3. Re-read the **exact same URI** from edge POPs A and B, not just the internal origin host.
4. Send `If-None-Match` with the old ETag and assert `200 v19` **after the freshness bound**.
5. On a browser holding v18, verify when it revalidates; if read-your-writes is required, use the dedicated path rather than waiting out browser TTL.
6. Simulate purge failure and recovery; verify **invalidation lag** alerts and TTL fallback.

**Do not assert every GET immediately after PATCH returns v19 if the contract specifies bounded staleness.** Conversely, if the contract promises read-your-writes or strong visibility, receiving v18 after commit/checkpoint is a bug even if the 60s TTL has not expired.

## 11. HTTP Contract: Describing and Using Cache Validators from Java Clients

### 11.1. OpenAPI Describes ETag/304, Without Implementing Caching

**OpenAPI 3.1** fragment for product GET:

~~~yaml
paths:
  /api/products/{sku}:
    get:
      operationId: getProduct
      parameters:
        - name: sku
          in: path
          required: true
          schema: {type: string}
        - name: If-None-Match
          in: header
          required: false
          description: ETag validator of previously stored representation
          schema: {type: string}
      responses:
        '200':
          description: Product representation
          headers:
            ETag:
              schema: {type: string}
            Cache-Control:
              schema: {type: string}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/CatalogView'}
        '304':
          description: Not modified; no response body
          headers:
            ETag:
              schema: {type: string}
            Cache-Control:
              schema: {type: string}
        '404': {description: Product not found}
~~~

This is a **fragment**; complete specs add `openapi`/`info`/`components`, `CatalogView` schema, write authorization, and error responses. When `PATCH`/`PUT` require **`If-Match`**, document the precondition header and **`412`** response on those operations. **OpenAPI only documents the HTTP contract**; it does not purge CDNs, keep DB revisions current, or enforce revalidation/tenant ACLs. **Contract tests** must verify real `200`/`304`/`412` responses and headers through the gateway.

### 11.2. A Java HTTP Client Checking Validators Per Contract

A Java backend using **`java.net.http.HttpClient`** has no built-in shared HTTP response cache like a browser or CDN. It may store ETags and bodies in an **application-owned store**, provided it enforces scope, freshness, versioning, and security:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

// Fragment: storedEtag and storedJson come from a secure cache
// keyed to the EXACT URI, principal/tenant, and selected representation.
HttpRequest.Builder builder = HttpRequest.newBuilder(
        URI.create("https://api.example.test/api/products/BOOK-01"))
    .GET();
if (storedEtag != null && !storedEtag.isBlank()) {
    builder.header("If-None-Match", storedEtag);
}

HttpResponse<String> result = httpClient.send(
    builder.build(), HttpResponse.BodyHandlers.ofString());

if (result.statusCode() == 304) {
    if (storedJson == null) {
        throw new IllegalStateException(
            "304 without matching stored representation");
    }
    // Reuse storedJson only under proper cache/identity policy.
} else if (result.statusCode() == 200) {
    String newEtag = result.headers()
        .firstValue("ETag").orElse(null);
    // Validate JSON schema, content type, policy; update stored body.
} else {
    // 401/403/404/412/429/5xx require distinct handling.
}
~~~

This fragment requires concrete `httpClient`, `storedEtag`, `storedJson`, error handling, timeouts, and backing store; **it is not a copy-paste standalone program**. For private data, always send proper `Authorization` and **never reuse cached representations across scope/tenant/ACL changes**. On bodyless `304`, do not feed the empty body to a JSON decoder as on `200`.

Production Java HTTP clients also need timeouts, connection pooling, retry budgets, and unknown-outcome handling: **never retry payment POSTs unconditionally** assuming `304`/ETag handles deduplication. ETags validate reads; `Idempotency-Key` governs repeated write intents.

## 12. Applied Exercises and Answers

**Exercise 1 — Same ETag, Changed Price.** A browser caches product v18; the DB updates to v19. The client sends `If-None-Match` v18 and the CDN, still holding v18, returns `304`. Can we conclude Spring has a bug? **Answer:** Not yet. Check whether the CDN is still within its allowed freshness bound, which representation it revalidated, and `Age`/TTL/purge status; if past the bound or if strong visibility was promised, it is a freshness bug. A `304` from an outdated cache never proves the DB is still at v18.

**Exercise 2 — Evict Before Commit.** A service deletes the Redis key and then commits the DB. In between, a GET miss reads v18 and populates the cache. Post-commit users see v18. **Answer:** Invalidation-before-commit race. Move eviction after commit, add version checks or stale-refill guards, and write concurrency tests. `AFTER_COMMIT` alone does not prevent every race.

**Exercise 3 — Multiple Pods.** Each pod uses a local cache with a 20-minute TTL; admin evicts only pod A's local key. Other pods serve stale prices. **Answer:** Local caches do not share invalidations. Use shared Redis, acknowledged broadcast events/short TTLs, versioned keys, or remove local caching; verify across all pods.

**Exercise 4 — Browser and CDN Have Different TTLs.** Browser `max-age=60`, CDN `s-maxage=300`. After purging the CDN at t=10s, a user's browser still shows v18 until t=60. **Answer:** Purging the CDN does not evict fresh browser copies. For immediate visibility, shorten TTLs, version URLs, use targeted revalidation, or route through read-your-writes paths; never claim a "global purge" from CDN purge alone.

**Exercise 5 — Cross-Tenant Access.** Spring `@Cacheable` uses `key = orderId`; user A reads order X, then user B (holding `orders.read` scope in another tenant) requests the same ID and hits the cache. **Answer:** Authorization/BOLA vulnerability. Never place private data under shared ID-only keys; check permissions before serving, partition keys by verified tenant/subject/policy, or use `no-store` and bypass shared caches.

**Exercise 6 — DELETE and 404 Cache.** `GET BOOK-99` returned `404` and the CDN cached it for 5 minutes. `POST` creates `BOOK-99` successfully, yet `GET` still returns `404`. **Answer:** Negative caches need short TTLs and invalidation on create/restore as well. Do not evict only on PATCH/DELETE; test post-create existence using the exact URI/key.

**Exercise 7 — Versioned Keys with a Stale Pointer.** `catalog:sku:revision:19` exists, yet `catalog-current:sku` still points to 18, so GET returns v18. **Answer:** Versioned keys only work when **the latest revision comes from an authoritative source**; update pointers atomically/monotonically, invalidate pointers, or read versions from a fresh source.

**Exercise 8 — Language and Price ETags.** English and Vietnamese responses have different JSON, yet the server emits the same strong ETag per SKU without `Vary`. **Answer:** Wrong selected representation; add `Vary: Accept-Language`, include language in cache keys, and emit strong ETags per byte representation (or adjust validators per semantics).

**Exercise 9 — Benchmark.** A load test of 10,000 GETs on one SKU gets a 99.9% hit rate and 10 ms p95; the report claims "caching optimized the entire REST API". **Answer:** Insufficient. Test realistic traffic mixes, cold misses, writes, ACL variants, Redis outages, invalidation lag, p99, and DB throughput. High hit rates can mask stale data or hot-key skew.

**Exercise 10 — Final Checkout Price.** The UI takes `priceMinor` from a publicly cached product response and POSTs it to checkout; the server trusts the client's price. **Answer:** Security and business logic flaw. Final prices must be computed or verified server-side against authoritative sources/policies, independent of display catalog cache freshness.

## 13. Design, Implementation, and Acceptance Checklist

- [ ] Does every resource have a clear **source of truth**, cache tiers, TTLs, owners, and maximum staleness bounds?
- [ ] Are **browser/CDN request caches** clearly distinguished from **Redis/local object caches** and DB/read-replica caches?
- [ ] Are HTTP `Cache-Control` `public`/`private`/`no-cache`/`no-store`/`s-maxage` matched to data sensitivity?
- [ ] Do `ETag`/`Last-Modified` reflect selected representations, are `304`s bodyless, and does authorization run before validator checks?
- [ ] Do sensitive resources enforce tenant/subject/ACL keys or **skip shared caching** altogether?
- [ ] Do cache keys distinguish filters, sorts, cursors, locales, API versions, and representations accurately?
- [ ] Do PUT/PATCH/DELETE enforce auth + `If-Match`/versions where needed, with `412` leaving the DB untouched?
- [ ] Does eviction run after commit, with safeguards for stale refills and delayed/duplicate/out-of-order events?
- [ ] Are CDNs, collections, searches, and negative caches purged or managed via versions/generations and TTL fallbacks?
- [ ] Are **read-your-writes / strong / bounded staleness** guarantees expressed as timed assertions?
- [ ] Are replica lag, browser TTL, CDN `Age`, and Redis TTL all accounted for in end-to-end staleness?
- [ ] Are stampede protection, TTL jitter, clear lock scopes, miss concurrency caps, and outage policies in place?
- [ ] Do per-tier metrics track hits/misses, p95/p99, DB QPS, invalidation lag, and **stale responses**?
- [ ] Have MockMvc conditional GETs, Redis/DB integration tests, concurrency races, and live CDN HTTP checks passed?
- [ ] Is POST idempotency enforced by a dedicated ledger/transaction rather than GET caching?
- [ ] Do security tests prove zero cross-user leakage and zero `304` responses after permission revocation?

**Conclusion:** multi-tier caching lowers latency and cost only when **every copy has sound freshness, cache-key, and invalidation policies**. The most valuable verification is not staring at a single hit-ratio number, but **writing versioned mutations, reading across tiers with old/new ETags, measuring staleness windows, and testing authorization**. Only when post-mutation invariants hold does a higher cache hit ratio represent real REST API optimization.
