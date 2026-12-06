# Data Flow Between Caller, Cache, and Source of Truth

## 1. The Big Picture

A data read request typically starts at the **caller** (browser, mobile app, another service, or background job), passes through the **business service**, and then reaches the data storage layer. A cache is placed along this path to reuse previously computed or fetched results, thereby reducing latency and load on the data source.

In the **DATA_CACHING** module, the goal is not merely to make requests return faster: the system must also determine **which data may be stale, how stale it may be, who has authority to update it, when copies must be invalidated, and how many resources the cache is allowed to consume**. Those questions are answered first by understanding the data flow across three roles:

| Role | Primary Responsibility | Examples |
| --- | --- | --- |
| **Caller** | Sends requests, receives results, and is affected by latency or staleness | Web client calling GET /products/42; order service looking up price |
| **Cache** | Stores copies or computation results to serve repeated accesses | Caffeine in a single JVM's memory; Redis shared across instances |
| **Source of truth** | Holds the authoritative state that defines correct data | Transactional database; owning service; authoritative event log |

**The source of truth does not have to be an SQL table.** If a catalog service owns product information, that service's API can be the source of truth for another service. A cache inside a service consuming that API is still only a copy. Even though Redis has persistence mechanisms, a Redis instance acting as a cache does not automatically become a source of truth.

~~~mermaid
flowchart LR
    A["Caller"] -->|"Read / write request"| S["Application service"]
    S <-->|"Read / store / delete copy"| C[("Cache")]
    S <-->|"Read / write authoritative data"| D[("Source of truth")]
    S -->|"Result / error"| A
~~~

**Core principle:** the caller receives the result from the cache when policy permits; when the cache lacks the data or cannot be used, the service falls back to the source of truth. Every write operation must have clear rules on the order of updating the source of truth and handling cached copies.

## 2. Common Read Flow: Cache-Aside

**Cache-aside** (also known as lazy loading) is the most common pattern with Caffeine, Redis, and applications using Spring Cache. The application actively checks the cache for data; only when missing does it read from the source of truth and populate the cache.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Caller
    participant S as Service
    participant C as Cache
    participant D as Source of truth
    U->>S: GET /products/42
    S->>C: GET product:shop-7:42
    alt Cache HIT
        C-->>S: Cached product copy
    else Cache MISS
        C-->>S: No usable entry
        S->>D: Read product 42 of shop-7
        D-->>S: Current data (v1)
        S->>C: SET copy v1, TTL = 90 seconds
    end
    S-->>U: Response to caller
~~~

A typical read proceeds as follows:

1. The service validates the request and builds a **cache key** that uniquely represents the data to read. For example: **product:shop-7:42**. If each shop has its own data, omitting the **shop-7** component could return data belonging to the wrong tenant.
2. The service checks the cache. **Hit** means there is an entry usable according to application policy; **miss** means there is no entry or the entry has expired.
3. On a hit, the service returns the cached copy without querying the source of truth for that read.
4. On a miss, the service queries the source of truth, transforms the result into the desired cache format, sets a TTL, and stores the copy. It then returns the result to the caller.
5. If the source of truth returns not found, the service can return 404 without caching, or cache a **"not found"** value for a short duration to limit repeated queries. Do not confuse a 500 error or timeout with genuinely non-existent data.

A cache operates by **key → value**: the same key must carry the same data semantics. The cached copy can be a DTO, a set of search results, aggregated data, or an expensive computation result. Keys should carry the dimensions that affect the result (tenant, ID, schema version, locale, or filters when needed); avoid putting raw sensitive information into keys and avoid generating unbounded keys from arbitrary parameters.

### A Fast Hit Does Not Mean the Latest Data

Suppose product record version **v1** is loaded into the cache at **10:00:00** with a TTL of **90 seconds**. At **10:00:20**, an administrator updates the price in the source of truth to **v2**. Without an update or cache invalidation mechanism, a read request at **10:00:30** may still receive **v1**. The old entry typically expires around **10:01:30** from the time it was loaded; the window for serving a stale copy after the change can be roughly 70 seconds in this example.

TTL only limits the lifetime of a single cache population; it **does not turn a cache into immediately consistent data**. Once an entry expires, the system still needs to re-read the source of truth, and refreshing may lag behind expiration due to how entries are cleaned up or due to access errors.

## 3. Write Flow: Update the Source of Truth, Then Invalidate the Cache

With cache-aside, a controllable option for read-heavy data is to **write successfully to the source of truth, then delete the related cached copies**. The next read will miss, fetch the new value, and repopulate the cache.

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Caller
    participant S as Service
    participant D as Source of truth
    participant C as Cache
    U->>S: PUT /products/42 (new price)
    S->>D: UPDATE in transaction
    D-->>S: COMMIT succeeded (v2)
    S->>C: DEL product:shop-7:42
    C-->>S: Delete request processed
    S-->>U: Confirm update
    Note over C,D: Next read will miss and fetch v2
~~~

**Why delete instead of overwriting the cached value?** A product may be represented in multiple forms: product detail, category lists, search results, and cross-sell recommendations. Deleting allows the read logic to reconstruct each copy from the source of truth and reduces the risk of writing an incomplete representation into the cache. Still, deleting the detail key alone is **not enough** if the price also appears in aggregated keys; all affected derived data must be identified.

For **create** or **delete** operations, the same principle applies: the source-of-truth transaction is the primary decision, followed by deleting affected copies, including cached "not found" results and lists containing the record.

There are two milestones that are easy to confuse:

- **A write method returning success** does not necessarily mean **the transaction has committed** if the application uses proxies, transaction hooks, or multiple service layers.
- **Having issued a cache delete** does not necessarily mean every node or region has stopped serving the old copy. An invalidation event may be delayed or fail.

Therefore, the system must clearly define the consequences when a DB update succeeds but cache deletion fails. For data that can tolerate temporary staleness, TTL and retry mechanisms act as a safety net. When you need to guarantee that an update event is dispatched even if the process terminates right after commit, you can use a **transactional outbox**: write the event in the same transaction as the data, then have a worker deliver the invalidation event with retries and deduplication.

## 4. When Do You Need to Change the Read/Write Path?

Cache-aside is not the only model. You should choose the data path based on workload characteristics and consistency requirements.

| Model | Read Flow | Write Flow | Suitability / Notes |
| --- | --- | --- | --- |
| **Cache-aside** | App checks cache; on miss, reads origin and populates cache | Writes source of truth, then invalidates or updates cache | Easy to adopt, flexible control; application is responsible for synchronization |
| **Read-through** | Caller calls a cache layer; this layer loads from origin on miss | Follows the chosen write strategy | Simplifies read code when cache provider supports a loader; still must manage refresh |
| **Write-through** | Reads from cache or origin per design | Write path updates origin and cache as part of a synchronous operation | Makes copies readily available early but adds write overhead; must handle partial failures and atomicity |
| **Write-around** | Read similar to cache-aside | Writes directly to origin and deletes related copies without proactively repopulating | Useful when data is frequently written but rarely read back |
| **Write-behind / write-back** | Usually reads from cache | Accepts writes in cache first, flushes to source of truth later | Reduces write latency but increases risk of data loss, out-of-order writes, or difficult recovery; use only with clear durability design |

**Write-through does not inherently create an atomic transaction between Redis and a database**: if the two systems do not share a transaction protocol, a failure can occur between the two operations. Likewise, write-behind changes the meaning of "write succeeded"; the caller may receive confirmation while the source of truth has not yet received the data.

In addition, systems that tolerate stale data can use **stale-while-revalidate**: temporarily returning a stale copy within an allowed window while refreshing in the background. This rule requires an explicit data age limit, a mechanism to prevent duplicate refreshes, and a fallback path when data becomes too stale.

## 5. How Do Cache Key, TTL, Eviction, and Invalidation Affect the Flow?

These are four distinct mechanisms, even though they all affect whether a request hits or misses:

| Mechanism | Question It Answers | Impact on Flow |
| --- | --- | --- |
| **Cache key** | "Which data does this copy belong to?" | Same key for exact same semantics; wrong key causes record mix-ups or cross-tenant data leaks |
| **TTL (time to live)** | "How long is a loaded entry allowed to live?" | After expiration, a read needs to re-fetch or refresh the data |
| **Eviction** | "If the cache runs short on space, which entry is removed?" | An entry can disappear **before** its TTL due to memory, entry count limits, or eviction policy |
| **Invalidation** | "The source of truth just changed; which copies are no longer valid?" | Deletes/marks related keys as stale so subsequent reads fetch fresh data |

For example, a catalog cache policy might be: key **product:{tenantId}:{productId}**, TTL **90 seconds**, maximum **10,000 entries** per Caffeine instance, and **delete the key immediately after commit** when a product price changes. With Redis, you must also consider the service's memory limit, eviction policy, and total key count across the system.

**TTL does not replace invalidation**: if the system needs an updated price shortly after a write, merely waiting for TTL creates a window serving stale data. **Invalidation also does not replace TTL**: missing a key or losing an update event can let a copy live indefinitely without expiration or reconciliation.

Absolute TTL from write time (such as Caffeine's **expireAfterWrite**) differs from access-based expiration (such as **expireAfterAccess**). An access-based policy can extend the lifetime of a very hot entry; it is unsuitable as a staleness bound if the origin data can change independently.

Do not apply a single TTL to all data. Catalog descriptions may tolerate a few minutes of staleness, whereas access permissions, checkout prices, or remaining inventory may require verification from the source of truth at decision time.

## 6. Concurrency: Even One Miss and One Cache Delete Can Cause Incorrect Data

### 6.1. Cache Stampede

When a hot key expires, hundreds of requests can miss simultaneously and all query the DB together. Even though each request is functionally correct, the query spike can slow down or overload the source of truth.

~~~mermaid
flowchart TD
    R["Many requests read an expired key together"] --> M["All encounter MISS"]
    M --> Q["Query source of truth simultaneously"]
    Q --> O["Higher latency, DB load, and timeout risk"]
    M --> L["Limit to one load request per key"]
    L --> F["One origin read; remaining requests wait/share result"]
~~~

Mitigations must be chosen according to the deployment environment:

- **Single-flight / request coalescing:** one request loads the value per key, and other requests for the same key reuse that result. Caffeine's `LoadingCache` or some cache adapters can support equivalent behavior within **a single process**.
- **Distributed lock with timeout:** when multiple instances share Redis, coordinate loading a hot key; must account for lock hold time, lock ownership, process crashes, and re-checking the cache after acquiring the lock.
- **TTL with jitter:** add a bounded random offset to TTLs so many keys do not expire at the exact same moment.
- **Proactive warming/refresh, rate limiting, and origin protection:** suitable for very hot keys or right after redeployment.

A lock in instance A's Caffeine **does not lock** process B. Conversely, a distributed lock only limits concurrent loads; it does not by itself guarantee that the loaded data is the latest version.

### 6.2. Race Between Stale Read and New Write

A subtler bug occurs even when the system already "writes DB then deletes cache":

~~~text
Time        Read Request R                          Write Request W
T1          Cache MISS
T2          DB returns version v1
T3                                                  DB writes v2 and COMMITS
T4                                                  DEL key in cache
T5          SET key = v1, TTL = 90 seconds
T6          Subsequent readers may receive v1 even though DB is v2
~~~

The **DEL** operation at T4 cannot delete a copy written **after** T4. Consequently, invalidation plus TTL yields eventual consistency in many designs rather than guaranteeing reads of the new version immediately after commit.

Depending on requirements, you can combine **data version/generation in the key**, check versions before writing to the cache, use appropriate compare-and-set mechanisms, track change events and reconcile, or remove caching from sensitive read paths. Versioning only helps when the place tracking the **current version** is itself maintained consistently; appending "v2" to a key without a version-transition process does not solve the race.

## 7. Single-Layer or Multi-Layer Cache?

For applications running multiple instances, the data path can have two levels:

~~~mermaid
flowchart LR
    U["Caller"] --> S["Instance A"]
    S --> L[("L1: Caffeine in JVM A")]
    L -->|"L1 miss"| R[("L2: Shared Redis")]
    R -->|"L2 miss"| D[("Source of truth")]
    D -->|"Repopulate"| R
    R -->|"Repopulate"| L
    L -->|"Return result"| S
~~~

| Component | Advantage | What Must Be Controlled |
| --- | --- | --- |
| **Caffeine (L1)** | In-process memory access, negligible network overhead | Each instance holds its own copy; an update on node A does not automatically remove the copy on node B |
| **Redis (L2)** | Multiple instances share keys and values; can reduce memory duplication across nodes | Network dependency, connection limits, Redis capacity, connection errors, and data serialization |
| **Source of truth** | Provides authoritative data, handles business transactions | Higher query cost; needs protection against mass cache misses |

The read flow is typically **L1 → L2 → source of truth**. The write flow is typically **commit at source of truth → invalidate L2 and related L1 copies**. Events can be broadcast to each instance to clear L1; however, event delivery can be delayed or lost, so shorter TTLs and reconciliation remain useful. Plain Redis Pub/Sub is not a guaranteed-delivery event queue when a consumer disconnects.

Do not assume two layers are always faster. L1 adds synchronization complexity; if L2 is already fast enough and freshness requirements are high, a single Redis layer can be easier to operate. Where a cache is placed must be based on latency, access frequency, and the cost of maintaining consistency.

## 8. Illustrations in Java and Spring

### 8.1. Read Flow with Spring Cache

Spring Cache provides an abstraction for **key lookup → hit/miss → invoke method on miss → store result**. Illustrative example:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productById",
        key = "#tenantId + ':' + #productId",
        unless = "#result == null"
    )
    public ProductDto getProduct(String tenantId, long productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
                .map(ProductDto::from)
                .orElse(null);
    }
}
~~~

If the cache has a value, Spring returns it directly from the cache; on a miss, the repository query method runs and a non-null result is stored. This example **does not cache non-existent results**; if negative caching is needed, you must design a sentinel value and a separate short TTL. The cache key includes the tenant to keep data scoped properly, though access permission checks remain the application's responsibility.

Example configuration for a **single Caffeine layer** with a capacity limit and TTL:

~~~java
@Bean
CacheManager cacheManager() {
    CaffeineCacheManager manager =
            new CaffeineCacheManager("productById");
    manager.setCaffeine(
            Caffeine.newBuilder()
                    .maximumSize(10_000)
                    .expireAfterWrite(Duration.ofSeconds(90))
                    .recordStats()
    );
    return manager;
}
~~~

When switching to Redis, the flow in the **getProduct** method stays essentially the same, but you need to configure `RedisCacheManager` (TTL, serializer, key prefix, and null-value behavior). Caffeine stores values inside the JVM; Redis stores values over the network and requires attention to payload size and serialization format. Each cache manager must be configured consistently with the semantics of the cache name.

Notes when using Spring Cache:

- Enable caching (typically via **@EnableCaching**) and invoke methods through the Spring proxy; **self-invocation of a @Cacheable method from the same object** can bypass cache advice in standard proxy configurations.
- **@CacheEvict** executes by default after the method completes normally, which **does not necessarily** mean the DB write transaction has committed. If commit-accurate timing is required, use an appropriate after-commit mechanism or a transaction-aware cache manager, and check transaction advice ordering.
- **@Cacheable(sync = true)** can help coordinate loading the same key if the cache provider supports it; do not assume it creates a lock across multiple instances. The **sync** attribute also has restrictions when combined with other cache options (such as **unless**).

### 8.2. Post-Commit Invalidation

The following pseudocode emphasizes business order, independent of framework:

~~~text
updateProduct(tenantId, productId, newPrice):
    BEGIN TRANSACTION
    UPDATE source_of_truth SET price = newPrice, version = version + 1
    write ProductChanged event to outbox in same transaction (if reliability needed)
    COMMIT

afterCommit / outbox worker:
    DEL cache["productById", tenantId + ":" + productId]
    invalidate related lists/aggregations
    retry or alert if invalidation fails
~~~

If using in-process events via **@TransactionalEventListener(phase = AFTER_COMMIT)**, the handler runs after the corresponding transaction commits successfully. However, in-memory events can be lost if the process stops; a **persistent outbox** is necessary when missed invalidations are unacceptable. With Redis, delete specific keys rather than scanning with wildcards on the write path to avoid unpredictable costs.

## 9. Data Flow When Errors Occur

Caching speeds things up, but it also introduces new failure paths. Behavior must be defined for each data type before going to production.

| Situation | Risk | Common Handling |
| --- | --- | --- |
| Cache unreachable | Every request falls through to the DB, causing a load spike | Short timeouts, circuit breaker, origin query throttling; can bypass cache if origin can handle it |
| Cache miss and source of truth times out | Cannot load a new copy | Return error or serve stale data **only if** business logic defines a stale fallback rule |
| DB write committed but cache delete fails | Readers continue seeing old values | Retry/outbox, fallback TTL, invalidation lag metrics |
| Many requests miss simultaneously | Cache stampede overloads origin | Single-flight, appropriate locking, TTL jitter, load shedding |
| Cache contains copy from another tenant | Wrong access control, potential data leak | Scope keys by tenant/context, verify permissions before returning, test data isolation |
| Incompatible serialized data / schema version | Read errors or misinterpretation | Version keys/schemas, concurrent deployment rules, and clean up old values |

**Fail-open** (bypassing the cache to query the origin) can make sense for standard catalog content if load is bounded; **fail-closed** or querying the source of truth directly may be required for permissions, balances, or order decisions. Never arbitrarily serve stale copies on business paths requiring high correctness.

## 10. Measure Effectiveness End-to-End, Not Just Hit Rate

Because caching impacts both the caller and the source of truth, measure at least three dimensions: **latency**, **origin load**, and **correctness/freshness**.

| Category | Metrics to Track | How to Interpret |
| --- | --- | --- |
| Cache reads | Hit, miss, **hit rate = hits / (hits + misses)** | Reuse rate of copies; track per cache/key group, not only aggregate numbers |
| Caller experience | p50, p95, p99 latency, timeout/error rate | Misses or cache failures can still keep tail latency high |
| Source of truth | Queries/second, query duration, CPU/connection pool | Is the cache truly reducing load or just adding an extra layer? |
| Cache memory | Entry count, bytes, evictions, load/refresh time, saturation | Do TTL and capacity limits cause constant churn? |
| Data consistency | Invalidation lag, copy age, detected stale reads | A high hit rate can still mean the system serves stale values |
| Operations | Redis/Caffeine loader errors, lock contention, concurrent loads per key | Spot stampedes, network dependencies, and failure modes |

Example: a system receives **1,000 read requests/second** with a **90%** cache hit rate. In a simple scenario where each miss corresponds to one DB read and no extra queries occur, the source of truth drops to roughly **100 reads/second** instead of 1,000. In practice, you must also factor in stampedes, proactive refreshes, queries per miss, and evictions causing hot keys to be reloaded.

If a hit takes **3 ms** and a miss (including reading the origin) takes **40 ms**, the **ideal average latency** is close to **0.9 × 3 + 0.1 × 40 = 6.7 ms** (excluding other overhead). However, **p95** can still remain near the slow miss group because 10% of requests fall into that branch. Therefore, deciding on TTL or adding L1 must rely on latency distribution, DB cost, and staleness metrics, not on averages or hit rate alone.

A simple operational verification test:

1. Issue a first read for a key not yet in the cache: observe **MISS → source of truth → SET**.
2. Call again before expiration: expect **HIT**, generating no origin read from that cache-aside path.
3. Update the data through the authoritative write path and wait for invalidation to finish; read again and verify the new version is returned.
4. Send concurrent requests after key expiration, during cache failure, and during origin failure. Observe query volume, response time, and actual responses.

For tracing/logging, record result types such as **HIT/MISS/BYPASS**, cache name, and load duration; avoid putting tokens, personal information, or full sensitive payloads into metric labels or logged cache keys.

## 11. Putting It Together: Product Detail Page

Suppose a storefront page needs to display a product's name, description, images, and reference price; this data is read far more often than it is written.

**On read:** the application constructs a key using tenant and product ID, checks the cache, and loads from the source of truth on a miss. The copy gets a TTL of around 90 seconds as an initial value to test; tune this based on edit frequency and real freshness requirements.

**When an admin edits the product:** the service updates the DB in a transaction, then triggers invalidation for the detail key and list results containing the product. Reads after the copies are deleted will reload the data. The update event can be written to an outbox if reliable delivery is needed.

**When a customer clicks checkout:** confirming the active selling price, reserving stock, and deducting inventory must be checked or executed using transactional/synchronized mechanisms at the source of truth. Do not rely on a cached product-page copy as the sole basis for deciding stock availability or the price to charge.

**When traffic spikes:** measure concurrent misses for the same product, add single-flight or appropriate stampede protection, and inspect whether Redis, the DB, or the network path is the bottleneck.

### Design Checklist Before Enabling a Cache

1. **Who owns the authoritative data?** Which write path has authority to modify it?
2. **How long may the caller see stale data?** Which actions require reading fresh from the source of truth?
3. **What exact data does the key represent?** Are tenant, filters, version, and access permissions accounted for?
4. **Which copies are deleted on a successful write?** Does deletion happen after commit, and does it have retries?
5. **What happens on cache failure, mass misses, or concurrent reads/writes?** Can the source of truth survive the increased load?
6. **What is measured to prove effectiveness?** Are latency, origin load, capacity, miss rate, invalidation lag, and consistency errors instrumented?

Understanding the three paths—**read**, **write**, and **error handling**—is the foundation for deciding cache keys, TTL, eviction, invalidation, stampede prevention, and tool choices. **Caffeine, Redis, and Spring Cache** help implement parts of the data path; ultimate correctness depends on how the system defines the source of truth, update ordering, and the degree of staleness acceptable to the business.
