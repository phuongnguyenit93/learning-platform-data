# Map of Cache Types in Applications and Infrastructure

## 1. Objectives and How to Read the Map

When a request takes 500 ms to return data, you do not necessarily need to optimize SQL queries immediately or add more servers. That data might have already been computed, loaded, or queried earlier. A **cache** stores a reusable copy to cut trips to the data source or repeated expensive work.

However, saying "add Redis to speed it up" is not a complete cache design. A real system contains many cache layers: browser, CDN, proxy, application process, Redis cluster, ORM, database, and operating system. Each layer serves a different audience, stores a different shape of data, and follows different expiration rules.

After this lesson, you can:

- Identify cache layers along the path of an HTTP request as well as caches sitting outside that path.
- Distinguish caches at the client, edge, application, data layer, and infrastructure by **location, sharing scope, content, and source of truth**.
- Choose cache keys, TTL, eviction policies, and invalidation aligned with freshness needs.
- Recognize when to use **Caffeine**, **Redis**, or **Spring Cache**, and the limits of each tool.
- Outline how to measure effectiveness via latency, hit ratio, origin load, memory, and stale-serve counts.

In the **DATA_CACHING** module, the overarching goal is reducing latency and data-source load **while keeping correctness, freshness, and capacity under control**. Caching pays off when maintaining copies costs less than the benefit of reuse; copies never automatically become the source of truth.

### Four Mandatory Questions Before Adding a Cache

1. **What is cached?** HTTP responses, business objects, computed results, records, data pages, or file bytes?
2. **Where is it cached and who sees it?** One tab, one device, one application instance, all instances, or users globally?
3. **How long can the data be stale?** Seconds, minutes, a day, or must it always be verified against the source of truth?
4. **What happens when the cache misses, fails, or is cleared?** The system must have a path to re-fetch data and survive sudden load spikes.

## 2. Overall Map: Which Caches Can a Request Encounter?

Suppose a user visits a product detail page. Possible points that may return cached data are illustrated below:

~~~mermaid
flowchart LR
    U["User"] --> C["Client<br/>Browser / mobile cache"]
    C --> E["Edge<br/>CDN"]
    E --> G["Gateway / reverse proxy"]
    G --> A["Application / API"]
    A --> L1["Local cache<br/>Caffeine"]
    L1 --> L2["Shared cache<br/>Redis"]
    L2 --> D["Database<br/>Source of truth"]
    D --> S["Storage"]
~~~

**How to read this:** this is the lookup path *when deeper traversal is needed*, not a rule that every request passes through every cache. If the browser holds a usable copy, the request may never leave the device; a CDN hit skips calling the API; a Caffeine hit lets the application skip Redis; a Redis hit spares the database that query. In practice, an application may omit a layer or run caches in parallel for different data groups.

Other caches also operate along separate branches:

- **DNS cache** stores domain-name resolution results before a client connects to a server; it does not cache application JSON or HTML.
- **ORM cache** retains entities, query results, or session-scoped data; it sits between data-access code and the database.
- **Database buffer pool**, **OS page cache**, and **storage cache** hold data pages or I/O blocks, reducing disk reads even when the application actually sends SQL.
- **CPU cache** (hardware L1/L2/L3) accelerates memory access in silicon. These "L1/L2" names are **unrelated** to application L1 (local) and L2 (distributed) caching terminology.

To locate a cache quickly, ask: *If this cache hits, which downstream component is spared work?* The answer determines savings in network, CPU, database queries, or disk I/O.

## 3. Grouping Caches by Deployment Location

### 3.1. Client-Side and Network-Edge Caches

| Type | What It Typically Holds | Scope | Impact and Notes |
| --- | --- | --- | --- |
| **Browser HTTP cache** | HTML, CSS, JavaScript, images, cacheable HTTP responses | One browser / user profile | Reduces requests and traffic; behavior depends on HTTP cache headers. |
| **Service worker / offline cache** | Assets, responses, or app-managed data | One origin on a device | Enables offline strategies, stale-while-revalidate; app must manage cache lifecycle and versioning. |
| **Mobile app local cache** | JSON, images, metadata, sync results | One app / device | Reduces network use and supports offline mode; must consider sensitive data and reconnect sync. |
| **CDN / edge cache** | Static assets, transformed images, public HTML or API responses | Multiple edge PoPs near users | Cuts origin RTT and server load; must design cache keys, TTL, purge, and public vs. personalized separation. |
| **Reverse proxy / API gateway cache** | HTTP responses, fragments, or microcaches | One gateway or gateway cluster | Absorbs repeated hits before the app; must handle headers, query strings, authorization, and cache poisoning. |
| **DNS resolver cache** | DNS records and their lifetimes | Device, resolver, network | Cuts DNS lookups; DNS TTL does not govern business data freshness. |

**HTTP example:** static files with content-hashed names like `app.a82f1.js` can use long cache lifetimes because new builds generate new URLs. Conversely, APIs returning balances, personalized pricing, or account info must be evaluated carefully regarding shared proxy/CDN caching; typically avoid storing them in shared caches.

Key headers:

~~~http
Cache-Control: public, max-age=60, s-maxage=300
ETag: "catalog-v7"
Vary: Accept-Language
~~~

- `max-age` defines maximum freshness (in seconds) for regular caches; `s-maxage` applies to shared caches when supported.
- `ETag` allows clients to revalidate via `If-None-Match` and receive `304 Not Modified` when content is unchanged. **Revalidation** still sends a request to the server.
- `Vary` indicates that responses differ by the listed request headers; CDNs may also require explicit cache-key configuration.
- `private` allows only private caching (if appropriate), while `no-store` forbids storing the response. `no-cache` does **not** mean "do not store"; it requires revalidating before reuse.
- `stale-while-revalidate` can allow serving a stale copy for a defined window during revalidation, if supported by the cache. Use it when business tolerates brief staleness.

**Distinction:** CDN HTML caching and CDN image caching both sit at the edge, yet typically need completely different policies. Versioned-URL assets can be cached long-term; HTML pointing to new assets usually needs short TTLs or revalidation.

### 3.2. Caches Inside and Across Application Instances

| Type | Common Data | Shared By | Pros | Main Weaknesses |
| --- | --- | --- | --- | --- |
| **Local in-process cache** (e.g., Caffeine) | Catalogs, config, function results, small lookups | Threads within **the same instance** | Ultra-fast access, zero network round trip | Each instance holds a separate copy; memory multiplies and multi-node invalidation is harder |
| **Distributed / shared cache** (e.g., Redis, Memcached) | Suitable sessions, serialized objects, query results, rate-limit state | Multiple instances accessing together | Shared data, centralized expiration rules, scales well | Network latency, serialization and ops cost; can become a bottleneck or failure point |
| **Application computation cache / memoization** | Computed output from identical inputs | Per object, process, or backing store | Avoids repeated computation, helpful for CPU-heavy work | Functions must be deterministic on inputs; easy to forget access control or algorithm version |
| **Framework abstraction** (Spring Cache) | Method call results via a cache provider | Depends on configured provider | Decouples business logic from get/put/evict calls | Abstraction is **not** a storage engine; does not automatically handle multi-layer sync or transactions |

**Caffeine** is sensible when ultra-low latency is required, the working set fits inside one instance's memory, and data can be reloaded. **Redis** makes sense when multiple instances must share copies or multiple services need cache access. **Spring Cache** provides annotations like `@Cacheable`, `@CachePut`, and `@CacheEvict` and picks a provider via `CacheManager`; choosing Spring Cache does not automatically build a local + Redis architecture.

A Redis cache can be clustered and replicated, yet it remains cached data. If Redis becomes temporarily unreachable, the application must have a fallback strategy, origin rate limits, and sensible timeouts.

### 3.3. Data-Access, Operating System, and Hardware Caches

| Type | Cached Unit | Operated / Controlled By | Key Things to Remember |
| --- | --- | --- | --- |
| **ORM first-level cache** | Entities in persistence context / session | ORM (e.g., Hibernate) | Usually scoped to a single session/transaction; does not replace cross-request caching. |
| **ORM second-level cache** | Entities / collections by cache region | ORM + cache provider | Can be shared across sessions; must understand concurrency strategies and writes outside the ORM. |
| **ORM query cache** | Query references or results by criteria | ORM | Struggles with highly variable filters; must evaluate freshness and invalidation. |
| **Database buffer pool** | Data pages / index pages | Database engine | Cuts disk reads, yet SQL, locking, and CPU still incur costs. |
| **Database result cache** (if offered by engine/service) | Query result sets | Database engine or DB service | Not available in every database; policies vary by engine and version. |
| **OS page cache / filesystem cache** | File pages / blocks | Operating system | Reduces disk I/O; apps do not control TTL like a key-value cache. |
| **SSD / storage controller cache** | Block I/O | Hardware / storage stack | Speeds physical I/O, provides no business freshness guarantees. |
| **CPU L1/L2/L3 cache** | Memory cache lines | CPU/hardware | Managed by hardware; not controlled via TTL, keys, or Redis. |

Example: a Redis miss forces the database to run SQL, yet that SQL may read index pages already sitting in the buffer pool. Thus **a cache miss at one layer does not mean a miss at every layer**; nor can you compute database savings solely from Redis hit rates while ignoring actual SQL and I/O costs.

## 4. Classification Axes Independent of Location

Two caches sitting inside the application can still behave very differently. When designing, classify across additional axes:

| Axis | Common Choices | Design Question |
| --- | --- | --- |
| **Scope** | Private client, process-local, cluster-shared, public edge | Which users or instances are permitted to share the copy? |
| **Shape** | Full HTTP response, object, query result, fragment, page/block, computed result | Cache full output or a reusable intermediate piece? |
| **Source of truth** | Database, another service, object storage, config, deterministic computation | When copies disagree, which value is authoritative? |
| **Population** | Lazy/on demand, warmup/preload | What load will a cold cache create? |
| **Updates** | TTL, explicit invalidation, versioned key, event-driven, revalidation | Who invalidates the copy, and when? |
| **Replacement** | LRU, LFU, TinyLFU/frequency estimation, size/weight, random | When memory fills up, which entry is dropped? |
| **Consistency model** | Eventual consistency acceptable; origin recheck; tighter sync mechanisms | How stale may returned data be? |
| **Access pattern** | Cache-aside, read-through, write-through, write-behind | Does the app or cache layer handle loads/writes? |

**TTL differs from eviction.** TTL defines until when an entry remains eligible for use under an expiration policy. Eviction removes entries to free room or satisfy capacity policies, even before expiration. A system needs both TTL/invalidation conditions and memory limits.

**Hit ratio differs from correctness.** A 99% hit ratio does not mean 99% of data is right. Serving the same outdated copy repeatedly can also achieve a very high hit ratio.

## 5. Three Scenarios for Choosing the Right Layer

### Scenario A: Static Website Assets

Input: `app.a82f1.js` from the current release, served to users across many countries.

- **Suitable layers:** browser cache and CDN cache.
- **Key:** versioned or content-hashed URL; include only truly needed variant dimensions.
- **Freshness:** long TTL is viable because content changes produce new URLs.
- **Invalidation:** publish a new URL; minimize reliance on manual purges.
- **Benefits:** cuts origin bandwidth, RTT, and requests reaching the backend.

If an old file is overwritten at the same URL while keeping a long TTL, users may keep receiving old code. The flaw lies in the versioning strategy, not merely the TTL setting.

### Scenario B: Read-Heavy, Rarely Updated Product Catalog API

A system runs six application instances serving product detail lookups. Requests repeat over several minutes.

- **L1 Caffeine (per instance):** keeps "hot" copies briefly, e.g., 15 seconds, to trim latency to Redis.
- **L2 Redis (shared):** keeps copies longer, e.g., 120 seconds, to cut database queries cluster-wide.
- **Database:** source of truth holding confirmed catalog records.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API instance
    participant L as L1 Caffeine
    participant R as L2 Redis
    participant D as Database
    C->>A: GET /products/123
    A->>L: get(key)
    alt L1 hit
        L-->>A: Product
    else L1 miss
        A->>R: GET key
        alt L2 hit
            R-->>A: Product
        else L2 miss
            A->>D: SELECT product
            D-->>A: Product
            A->>R: SET key EX ttl
        end
        A->>L: put(key, Product)
    end
    A-->>C: Product response
~~~

This is **multi-layer cache-aside**. Caches are used only where needed; Redis and database reads must have timeouts, error handling, and appropriate concurrency limits. The same product may exist in L1 across multiple instances. Therefore:

- Evicting Redis **does not automatically clear** every L1 Caffeine cache.
- After updating the database, you need an invalidation strategy for related copies: emit events, bump key versions, or accept short TTLs per business requirements.
- A 15-second L1 TTL and 120-second L2 TTL **do not mean** data is stale for at most 15 seconds. If L1 loads an old copy from Redis right before Redis expires, stale serving time can stretch further.
- With multiple regions/tenants/locales, cache keys must properly distinguish variants affecting output.

Example of a clear structured key:

~~~text
catalog:v3:tenant:42:product:123:locale:vi-VN
~~~

`catalog` denotes the domain; `v3` supports schema/logic changes; `tenant` and `locale` prevent mixing data across entities. Do not place access tokens, secrets, or unnecessary PII into keys. Do not concatenate unbounded raw input strings without normalization, length caps, and clear delimiters.

### Scenario C: Continuously Changing Inventory and Balances

Suppose one unit of stock remains and two customers place orders simultaneously. Both seeing "in stock" in the cache does not mean both may deduct inventory. For data with strict invariants:

- Caches may serve **reference display**, if the product allows it.
- **Order placement, stock deduction, or money transfers** must rely on correctness mechanisms at the source of truth: transactions, optimistic locking, database constraints, or equivalent coordination.
- Short-TTL caching only lowers the probability of seeing stale data; **it does not prove** consistency.
- Personalized responses need dedicated cache policies and access verification at each layer.

When accuracy matters more than saving a few milliseconds, read directly from the source of truth at the decision point. Caching is not the default answer for every query.

## 6. Read and Write Strategies Through a Cache

| Pattern | Read / Write Path | When Suitable | Risks to Control |
| --- | --- | --- | --- |
| **Cache-aside / lazy loading** | App reads cache; on miss, reads origin and populates cache. Writes origin then evicts/updates copy. | Common with Caffeine, Redis, and read-heavy data | Race between read-fill and update; cold misses; stampedes |
| **Read-through** | Cache component invokes loader on miss | When library/wrapper supports it | Easy to hide origin load costs; needs timeouts and error control |
| **Write-through** | Writes pass through cache and update origin under a defined contract | When cache layer explicitly supports it | Must know commit order and partial failure handling |
| **Write-behind / write-back** | Writes cache first, flushes to origin asynchronously | High write volume tolerating delay | Can lose un-flushed data; requires durability/retries/ordering/idempotency |
| **Refresh-ahead** | Proactively refreshes frequently used entries | Hot keys, expensive loaders | Raises background load; may serve old copy during refresh |
| **Versioned key** | Creates new key when data version or algorithm changes | Static assets, snapshots, configs, evolving schemas | Old keys still need TTL/cleanup to avoid capacity leaks |

**Be careful with write and invalidation ordering:** "update DB then delete cache" can race with a concurrent request reading an old value and repopulating the cache. For stronger guarantees, consider revisions/versions, compare-and-set, post-commit events, outbox, or suitable transaction design. Deleting cache inside a business method is not necessarily synchronized with when the transaction actually commits.

### Cache Stampede: One Miss Turns Into Thousands of Queries

Suppose 4,000 concurrent requests hit a "hot" product at the exact moment its Redis entry's TTL expires. If all miss and query the database together, the cache reduced steady-state load only to trigger a spike at expiration time.

Mitigations:

1. **Single-flight / request coalescing:** only one loader executes work for a given key within a coordination scope; remaining requests wait for the result. Distinguish local locks from distributed locks/coordination.
2. **TTL jitter:** add bounded random offsets so keys do not expire en masse.
3. **Stale-while-revalidate:** temporarily serve old copies when business allows and refresh in a controlled manner.
4. **Prewarm:** preload keys expected to become hot, rather than unconditionally preloading everything.
5. **Bound origin load:** timeouts, concurrency limits, backpressure, circuit breakers, and intentional fallback on cache failure.

Cache penetration occurs when requests repeatedly query non-existent keys, causing every lookup to miss and hit the origin. You can use **negative caching** for "not found" with a short TTL, while separating "does not exist" from "unauthorized" and transient errors. A Bloom filter can help at large scale, though it still has false positives and does not replace checking the source of truth.

## 7. Hands-On Recognition: Caffeine, Redis, and Spring Cache

The examples below illustrate these tools in **different roles**. They are not drop-in configuration for a complete two-layer cache cluster.

### 7.1. Caffeine: Cache Inside a Single Java Process

~~~java
Cache<String, ProductDto> localCache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(15))
    .recordStats()
    .build();

ProductDto product = localCache.get(
    "catalog:v3:tenant:42:product:123",
    key -> loadProductFromSource(key)
);
~~~

This snippet creates a cache capped at roughly 10,000 entries and expiring 15 seconds after write. The loader function runs only when a missing or invalid value must be fetched; Caffeine coalesces computations for the same key within **a single cache instance** when using the appropriate load method. `recordStats()` helps observe hits/misses and evictions, though metrics must be exported to the app's monitoring system.

Do not infer that `maximumSize(10_000)` maps to a fixed RAM footprint: objects vary in size. For large payloads, consider `maximumWeight` and an appropriate `weigher`, then watch heap/GC. Caffeine does not synchronize caches across JVMs.

### 7.2. Redis: Shared Network Cache

~~~redis
SET catalog:v3:tenant:42:product:123 "{\"id\":123,\"name\":\"Bàn phím\"}" EX 120
GET catalog:v3:tenant:42:product:123
TTL catalog:v3:tenant:42:product:123
DEL catalog:v3:tenant:42:product:123
~~~

`EX 120` sets a 120-second TTL alongside the write. `TTL` reports remaining seconds (or special codes if missing/no expiry); `DEL` removes the key. Every instance using the same key name against the same Redis deployment accesses the same copy. Production usage requires designing serializers, schema versions, value size limits, and storage policies.

Redis key expiration and **maxmemory eviction** are two separate mechanisms. Eviction policies take effect only upon hitting configured memory limits; modes like `allkeys-lru` and `volatile-ttl` differ in which keys they target. Do not assume "setting a TTL guarantees Redis never runs out of RAM," or enable eviction without understanding its impact on non-cache keys.

### 7.3. Spring Cache: Abstraction for Method Caching

Spring Boot example using Redis as provider for a cache named `productDetails`:

~~~java
@Configuration
@EnableCaching
class CacheConfiguration {
    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(90))
                .disableCachingNullValues();

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .build();
    }
}

@Service
class ProductQueryService {
    private final ProductRepository repository;

    ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productDetails",
        key = "'v1:tenant:' + #p0 + ':product:' + #p1"
    )
    public ProductDto findProduct(String tenantId, String productId) {
        return repository.findView(tenantId, productId);
    }
}
~~~

The system needs the cache and Spring Data Redis dependencies, connection settings, serializers, and environment-appropriate error handling. The example leaves simple default serialization for illustration; real applications need upgradeable, safe, and observable value formats. TTL should be configured **per cache** when data groups have different freshness needs.

When calling `findProduct` **through the Spring proxy**, Spring Cache reads from Redis if present and invokes the repository on a miss. Common pitfalls:

- **Self-invocation:** another method in the same object calling a `@Cacheable` method directly generally bypasses the proxy.
- **Key names and parameters:** `#p0`, `#p1` are the first and second arguments; ensure they include every dimension affecting output, including tenant, role, or locale if applicable.
- **`@CacheEvict`:** deletes cache entries when data changes, yet verify transaction commit timing and other local instances.
- **`@Cacheable(sync = true)`:** depends on the provider and deployment scope; do not treat it as a unified distributed lock across all JVMs.
- **Two cache managers:** registering a `CaffeineCacheManager` alongside a `RedisCacheManager` does not automatically build an L1 → L2 chain. Two-layer caching requires custom or library-backed composite logic, invalidation, and failure behavior verified explicitly.

## 8. Designing Cache Key, TTL, Eviction, and Invalidation as a Contract

### Cache Key: Enough Dimensions to Prevent Mis-Sharing

A useful key typically contains: **business domain + schema/logic version + tenant/access scope + identifier + output-affecting variants**.

Example:

~~~text
pricing:v2:tenant:42:sku:SKU-123:currency:VND:segment:retail
~~~

If price depends on effective time, sales region, or customer tier, those factors must also appear in the key or have invalidation ensuring the copy stays valid. Overly broad keys return wrong data; overly granular keys cause high cardinality, lower hit ratios, and larger memory footprints.

### TTL: Decided from Business Freshness

| Data | Reference Starting Point | Additional Conditions Needed |
| --- | --- | --- |
| Content-hashed JS/CSS | Long TTL in browser/CDN | URL must change whenever content changes |
| Rarely changing catalog metadata | Tens of seconds to a few minutes | Events/purge if updates must appear sooner |
| Feature flag configuration | Short TTL or push updates | Define rollout, rollback, and fail-safe requirements |
| Display inventory | Short TTL if delay is acceptable | Order-confirmation decisions still verify at source of truth |
| Money, limits, permissions | Consider not caching or strong consistency mechanisms | Never use TTL as a transactional or authorization guarantee |
| "Not found" results | Short TTL | Avoid turning transient failures into "no data" |

These are **examples to form test hypotheses**, not universal TTLs for every system. Real TTLs must reflect data mutation rates, stale tolerance, load, hit rate, and invalidation capabilities.

In multi-layer systems, total stale serving duration can exceed the user-facing layer's TTL because a front layer can fetch from a back layer right before the back layer expires. To tightly bound freshness, propagate metadata such as `updatedAt`/revision, absolute expiration, or verify version at the source of truth instead of refilling with a full fresh TTL.

### Eviction and Capacity

- **LRU** favors retaining recently accessed entries; **LFU** favors frequently accessed entries. Caffeine uses frequency/recency-based algorithms and should not be treated as pure LRU.
- Cap **entry count or weight**, and monitor value sizes, heap, GC, key count, memory fragmentation, and eviction rate.
- Long TTLs with high-cardinality keys bloat memory; overly short TTLs lower hit ratio and push load to the origin.
- Unbounded caches can turn a performance issue into a memory outage.

### Invalidation: Know Who Triggers It, When, and Where

Three approaches are often combined:

1. **Time-based:** set TTL so copies expire after a duration.
2. **Event-based:** after source-of-truth changes, send events so layers/instances evict or update. Handle late, duplicate, dropped events, and disconnects.
3. **Version-based:** bump key/data revision so new requests ignore old copies; old keys still require TTL or cleanup.

For updates spanning services, "emitting an event" does not by itself guarantee consistency. If business rules forbid stale data after a transaction finishes, design appropriate consistency contracts and read points—potentially disallowing cache usage on the decision path.

## 9. Characteristic Incidents and How to Spot Them

| Symptom | Likely Cause | How to Investigate and Address |
| --- | --- | --- |
| High hit ratio yet users see stale data | TTL too long, missing layer invalidation, wrong variant in key | Inspect age/revision and update propagation from DB to L1/CDN |
| Database QPS spikes abruptly at specific times | Simultaneous key expiration, hot-key stampede | Single-flight, TTL jitter, prewarm, concurrency limits |
| High Redis hits yet API stays slow | Network RTT, huge values, serialization, other downstream calls | Measure hop-by-hop latency, payload size, p95/p99, and CPU |
| Every deploy causes slowness | Cold local caches, changed key versions, uncontrolled warmup | Measure cold-start behavior, consider partial warmup |
| Adding instances increases RAM without noticeably cutting DB load | Duplicated local caches, divergent working sets | Compare per-instance hit ratio and consider L2 |
| User A's data appears to User B | Missing tenant/user dimension, CDN caching private responses | Stop shared caching for private responses, fix key/policy, verify permissions |
| Cache outage takes down database too | All requests fall back simultaneously | Timeouts, circuit breaker, rate limits, controlled degradation |
| Redis constantly evicts hot keys | Insufficient RAM, unreasonable TTL/cardinality, wrong eviction policy | Inspect maxmemory, policy, keyspace, value sizes, and hit ratio |

## 10. Measuring Effectiveness: Fast Hits Are Not Enough

Pick a real workload and measure before/after enabling caching under comparable conditions. Minimum metrics:

| Metric | Meaning | Why Measure Per Layer? |
| --- | --- | --- |
| **Cache hit ratio** = hits / (hits + misses) | Share of requests finding valid copies | High L1 hits can mask poor L2 hits; wrong aggregation misleads optimization |
| **p50/p95/p99 latency** | Typical experience and tail latency | Caches help averages while misses/stampedes can worsen p99 |
| **Origin/database QPS and CPU** | True load reduction | One miss may trigger multiple SQL queries or auxiliary requests |
| **Cache lookup latency** | Cost of fetching copies | Redis has network/serialization; local caches have GC and lock contention |
| **Memory, key count, evictions, expirations** | Capacity and cache health | A cache with good hit ratio can still be near OOM |
| **Age/revision mismatch, stale serves** | Freshness and correctness | Prevents trading correctness for pretty latency numbers |
| **Error/timeout/fallback rate** | Fault tolerance | An unstable cache can amplify system-wide load |

For example, out of 10,000 lookup requests for a product group, 8,000 are cache hits and 2,000 are misses:

~~~text
Hit ratio = 8,000 / (8,000 + 2,000) = 80%
~~~

If each miss triggers exactly one database call and no auxiliary refreshes occur, database requests fall from roughly 10,000 to 2,000 in an ideal comparison. In production, warmups, revalidations, updates, error probes, and concurrent misses also exist; measure actual origin QPS before claiming savings.

A simple testing plan:

1. Record baseline with caching off: percentile latency, database QPS, CPU, errors, and freshness.
2. Enable one cache layer for **one endpoint group** with suitable data; define keys and TTL.
3. Break down hit/miss and latency by layer; test cold and warm states.
4. Test updates, access permissions, missing keys, concurrent hot keys, and Redis failures.
5. Expand scope only once benefits are measured and the data contract remains intact.

## 11. Applied Exercise: Drawing the Cache Map for Your Service

A hypothetical system has these endpoints:

- `GET /assets/app.abc123.js` — content-hashed static build file.
- `GET /catalog/products/123` — product info changing a few times per hour.
- `GET /accounts/me` — logged-in user's account data.
- `POST /orders` — order creation requiring accurate inventory checks and updates.

Build a table for each endpoint with columns **source of truth, proposed cache layers, cache key, TTL/allowed staleness, invalidation, miss/error behavior, and success metric**. You can compare against these directions:

| Endpoint | Reasonable Design Direction | Reason |
| --- | --- | --- |
| Hashed asset | Browser + CDN with long TTL | Content is immutable per URL |
| Catalog | Short L1 Caffeine + L2 Redis with TTL; event/version on update | Frequent repeated reads, defined update lag acceptable |
| Personal account | Avoid shared HTTP cache; private cache only with strict requirement and tight permission scoping | Copies must never be shared across users |
| Order creation | Verify inventory and commit at source of truth; cache only safe auxiliary data | Transaction correctness outweighs hit ratio |

Then answer three comprehension checks:

1. If Redis just received `DEL` while one Caffeine instance still holds a copy, what does the next request to that instance return?
2. If the CDN has a 5-minute TTL while JSON updates every minute, is deleting Redis alone enough for users to see new data?
3. If an endpoint has 95% hits yet p99 doubles during peak hours, which cache layer and metric would you check first?

**Completion criteria:** you can pinpoint where each copy lives, which component a hit avoids, when it becomes invalid, who deletes or refreshes it, and prove benefits with data. That is the foundation for diving deeper into cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, and operating Caffeine/Redis/Spring Cache in later lessons.
