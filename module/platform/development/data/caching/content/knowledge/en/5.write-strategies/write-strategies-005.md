# Choosing Whether to Update the Value or Delete the Cache Entry After a Write

> **Chapter:** Write Strategies  
> **Module:** DATA_CACHING

When a record in a database changes, its copy in the cache can become stale immediately. The application must decide whether to **update the cached value with the new data** (*cache update*) or **delete the cache entry so the next read reloads it** (*active cache invalidation/eviction*). Both approaches share the goal of avoiding returning stale data, yet differ in cost, complexity, next-read latency, and risk when requests run concurrently.

This lesson belongs to **DATA_CACHING**: designing a cache to reduce latency and data source load while controlling correctness, freshness, and capacity. The focus is on the decision following **a successful write to the authoritative source**, connecting it to cache keys, TTL, eviction, invalidation, cache stampedes, distributed systems, and implementation via Caffeine, Redis, and Spring Cache. Transaction correctness must take precedence over optimizing hit rate.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **updating the cache value** from **deleting the cache entry** after a source data write.
2. Choose a strategy based on reload cost, read/write frequency, dependent key count, and freshness requirements.
3. Explain why cache operations must account for **transaction commit timing** and read–write races.
4. Build a write-then-invalidate or write-then-update cache flow using Caffeine, Redis, and Spring Cache.
5. Handle impacts on lists, search results, negative caches, and multi-instance caches.
6. Measure latency, reload counts, stale rate, and operational cost to evaluate the policy.

## 2. Concrete Problem: A Product Price Changes

Suppose a retail service caches product details:

~~~text
Cache key: tenant:acme:product:42
Value:     {id: 42, name: "Keyboard", price: 159000, version: 8}
TTL:       5 minutes from cache write
Source:    products table in database
~~~

At 10:02, a staff member updates the price to `149000`. The database commits successfully and records version `9`, yet the cache still holds version `8`. A read at 10:03 can return the old price without a post-write policy.

There are two main choices:

- **Update:** replace the value in the cache with the new copy `{price: 149000, version: 9}` after the source updates successfully.
- **Invalidate:** delete the key `tenant:acme:product:42`; the next read request misses, fetches the new version from the database, and refills the cache.

~~~mermaid
flowchart TD
    A[Application receives price update command] --> B[Authorize and write to database]
    B --> C{Transaction commit succeeded?}
    C -->|No| D[Return error; do not publish new record]
    C -->|Yes| E{Cache policy}
    E -->|Update| F[Set new value and TTL]
    E -->|Delete| G[Invalidate all related keys]
    F --> H[Next read request can hit new copy]
    G --> I[Next read request misses and reloads]
    I --> H
~~~

The diagram depicts the desired flow. **Database commit and cache operations normally do not share one atomic transaction**; between the two steps lies a brief window where the cache may be out of sync. Subsequent sections explain how to minimize that window and address remaining race conditions.

## 3. How Do the Two Strategies Differ?

### 3.1. Updating Cache After Source Write

The application updates the database successfully, then **overwrites the cache with the determined new value**. If the key exists, the old copy is replaced by the new copy; with many `put`/`SET` APIs, an absent key can also be **created**.

**Advantages**

- The next read request is likely to **hit immediately**, avoiding reload cost.
- Beneficial for **hot keys** read very frequently, when the new value is already available at low cost.
- Avoids a burst of concurrent requests missing right after invalidation, reducing cache stampede risk.

**Limitations**

- The cached record may be a **DTO/aggregation** different from the written fields; rebuilding the full value can require extra queries or computation.
- Must accurately identify **every related key**, not just the detail key. One price change can invalidate product lists, search results, or reports.
- Concurrent writes can cause an **older value to overwrite a newer one** if completion order differs from commit order.
- If a key has never been read, writing to cache creates an **unnecessary entry**, consuming memory.
- `put` typically resets TTL per configuration; you must determine whether updates should extend lifetime.

### 3.2. Deleting the Cache Entry After Source Write

The application commits the database first, then **deletes/invalidates** affected keys. There is no need to construct a new DTO on the write path. The next read goes through the normal loading path.

**Advantages**

- Simpler when reading the source can reconstruct the right value.
- No need to know the complete new value of every cache entry; only **which keys became invalid**.
- Avoids retaining cold entries that were just updated yet nobody needs to read.
- Suits data involving complex read-time transformations and non-negligible write frequency.

**Limitations**

- The first read after deletion incurs a **cache miss** and reload cost; if the source is slow, latency can rise.
- Many concurrent reads for the just-deleted key can cause a **cache stampede** without single-flight/concurrency limits.
- Still requires identifying **dependent keys**; deleting a detail key does not automatically delete lists or aggregate results.
- Races between an in-flight loader and deletion can put stale data back after invalidation.

| Criterion | **Update cache** | **Invalidate cache** |
| --- | --- | --- |
| After database commit | Write new value into cache. | Delete affected entries. |
| Next read | Likely hits new value. | Misses and loads from source. |
| Need to build new value? | Usually **yes**. | **No** on the write path. |
| Impact on write latency | Adds serialization/cache write, possibly DTO assembly. | Usually just a delete command, though cost depends on key count. |
| Memory risk | May insert new keys never read. | Deletion itself adds no new entries. |
| Concurrency risk | Older update overwrites newer one. | Stale loader refills cache after deletion. |
| Best suited for | Hot keys, complete new value cheap to construct. | Complex values, rare reads, many derived keys to refresh. |

Neither option is always right. Evaluate using **real access patterns** and the freshness/correctness contract of each data type.

## 4. Decision Matrix

Answer sequentially for **a specific key group**:

1. **Is the new value already available?** Does the write return the entire DTO the cache needs, or are joins/queries/recomputations required?
2. **Is the key hot?** Will many reads arrive almost right after the write, or is the key barely used?
3. **How many keys does one write affect?** Only the detail key, or search lists, leaderboards, and reports?
4. **Is the source expensive to reload?** An indexed lookup or a heavy aggregation?
5. **Can writes contend?** Multiple writers, multiple instances, out-of-order events?
6. **Is a stale window acceptable?** Near-instantaneous or allowed to lag by a few seconds?
7. **What if the cache update fails?** Are there retries, an outbox, fallback TTL, or source verification reads?

| Situation | Leaning Choice | Reason |
| --- | --- | --- |
| Single **very hot** detail key, complete new value, few dependencies | **Update** | Reduces misses and reloads after writes. |
| Data rarely re-read | **Invalidate** | Avoids writing and retaining useless entries. |
| Value is a multi-table aggregation without full result at write time | **Invalidate** or controlled refresh | Avoids building partial/wrong values during writes. |
| Many filtered lists depend on one record | **Invalidate dependent groups**; optionally update detail key | Patching every list is error-prone and prone to ordering bugs. |
| Source reload is very slow, key extremely hot, safe versioning exists | **Update** or proactive refresh | Prevents sudden reload spikes and latency surges. |
| Inventory/transaction confirmation requiring strict correctness | **Authoritative source decides** | Do not substitute cached copies for atomic conditional updates at the source. |

A **hybrid strategy** is often effective: update the **detail key** when the new DTO is ready, while invalidating dependent **aggregation/list keys**. The requirement is accurately mapping dependencies and handling event ordering.

## 5. Cost: Update Now or Reload on the Next Read?

Let:

- `C_update`: cost of building the new value and writing the cache immediately after a source write.
- `C_invalidate`: cost of deleting related keys.
- `p_read`: probability the key is read again while the copy remains useful.
- `C_reload`: cost of a miss and reloading the value.
- `C_risk`: cost/risk of data divergence, concurrency coordination, or update failures (not always quantifiable).

A rough model:

~~~text
Extra post-write cost, choosing update
    ~ C_update + consistency coordination cost

Extra post-write cost, choosing invalidate
    ~ C_invalidate + p_read * C_reload
~~~

If the same key is read many times, a single reload suffices **once the cache fills successfully and subsequent reads hit**. If many requests miss concurrently, source cost can exceed one load without single-flight. If the key is never read again, `p_read` approaches 0 and invalidate usually avoids wasted work.

This is a **directional model**, not an exact financial formula. Measure CPU, I/O, latency, and memory separately; do not add quantities with different units. Furthermore, updating on the write path raises update latency if done synchronously, whereas invalidation shifts that cost onto a subsequent read request.

### Hypothetical Numerical Example

A key is updated 100 times/hour:

- Building the new DTO and writing cache takes 8 ms each time.
- Invalidating the key takes 1 ms.
- If deleted and later read, reloading takes 40 ms.
- Only 10% of writes trigger a re-read before becoming stale; assume at most one reload each.

~~~text
Immediate update: 100 * 8 ms                   = 800 ms of work/hour
Invalidate:       100 * 1 ms + 10 * 40 ms     = 500 ms of work/hour
~~~

Under these assumptions, invalidate saves total work while **the first 10 reads** experience a slower miss. If the key is read after **100%** of writes, invalidate costs roughly `100 + 4,000 = 4,100 ms` and update becomes potentially better. Conclusions must rely on workload metrics, not merely “the database query is expensive”.

## 6. Source and Cache Write Order: The Commit Point Matters

The database is usually the **source of truth**. Two operations—“database commit” and “cache SET/DEL”—are rarely protected by a shared ACID transaction. Therefore distinguish **program order** from **the order in which committed data is actually visible for reads**.

### Common Bug: Invalidating Before Commit

~~~text
T1: Transaction updates price 159000 -> 149000 but HAS NOT COMMITTED.
T2: Application DELs product:42 from cache.
T3: Another request misses, reads database, and sees 159000.
T4: That request caches 159000 again.
T5: First transaction commits 149000.

Result: cache keeps holding the old price.
~~~

**Invalidating after a successful commit** avoids this exact race. Do not assume “a `@Transactional` method finished” means every cache interceptor observed the commit; interceptor order and transaction boundary placement must be inspected in the real configuration.

### Another Bug: Cache Updated Yet Transaction Rolls Back

~~~text
T1: Application SETs cache price 149000.
T2: Database UPDATE fails and transaction rolls back.
T3: Database remains 159000; cache holds 149000.
~~~

Hence never publish a new cached copy as confirmed data before database commit. If correctness stronger than a stale window is needed, design an explicit consistency protocol rather than relying solely on SET or DEL commands.

### Post-Commit Still Has an Unsynchronized Gap

~~~text
Database COMMIT succeeds  ->  [delay]  ->  Cache DEL/SET
                                 |
                         Requests may read old copy
~~~

If the process stops right after commit and before updating cache, the cache sync operation can **be lost**. TTL caps maximum lifetime in many designs, yet does not guarantee users see the new copy immediately. When delivery of sync events must be assured, consider a **transactional outbox, CDC, or durable event stream** with retries and safe duplicate handling.

## 7. Cache-Aside: Write Database Then Delete Key

In the common cache-aside strategy, the application manages cache reads/writes while the database acts as authoritative source.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Service
    participant DB as Database
    participant K as Cache
    C->>S: PUT /products/42 (price=149000)
    S->>DB: UPDATE price; COMMIT
    DB-->>S: Committed version 9
    S->>K: DEL product:42
    K-->>S: Processing acknowledged
    S-->>C: Success (per API contract)
    C->>S: GET /products/42
    S->>K: GET product:42
    K-->>S: MISS
    S->>DB: SELECT product:42
    DB-->>S: Version 9
    S->>K: SET product:42 = version 9 + TTL
    S-->>C: New price
~~~

The diagram idealizes a single request; under concurrency or cache failures, extra coordination is required. **Deletion does not automatically refresh every copy**. If a price change also affects `category:keyboard:products`, `search:price-range`, or `homepage:popular`, those keys must also be handled.

### When Can You Keep Deletion Simple?

- Source data can be re-read at acceptable cost.
- Reads do not necessarily follow immediately after writes.
- Related keys can be identified.
- Subsequent misses are protected from thundering herds via single-flight, timeouts, and load limits.
- The unsynchronized window between commit and delete is tolerable, or stronger guarantees are already in place.

If you invalidate only the detail key and neglect query caches, users can see **two conflicting versions**: viewing the product shows the new price, while opening the list shows the old price.

## 8. Cache Update: Write Source Then Set New Value

If a **complete new copy** is available immediately after commit, the application can write it to the cache:

~~~text
PUT /products/42 (price=149000)
  -> Database UPDATE and COMMIT succeed -> version 9
  -> Build ProductDetails DTO version 9
  -> Cache SET product:42 = DTO version 9, TTL 300s
  -> Next GET /products/42 can HIT version 9
~~~

**Suitable case:** updating a small configuration read by many requests, where all value fields are already known after commit and serializing/writing to cache is cheaper than re-querying the source.

**Caution:** an update command might return only a few fields, e.g., `UPDATE products SET price = ...`. If the cache stores category, stock, and promotions too, never assemble a new value from **old fields that may no longer be valid**. Fetch the full DTO after commit or invalidate so the next read rebuilds it.

### Updating Values Can Refresh TTL

With Redis, `SET key newValue EX 300` usually resets remaining lifetime to 300 seconds. With Caffeine, `cache.put` updates the write timestamp used by `expireAfterWrite`. This works well if the new copy is genuinely fresh across all fields; if you only patch part of a value without updating dependent data, TTL can prolong stale fields.

Do not treat `put` as a lifecycle-neutral edit. Set TTL policy based on the data's nature and every field inside the value.

## 9. Caffeine: Updating or Invalidating Local Cache

**Caffeine** is an in-memory cache inside a single JVM process. You can replace a value or delete an entry:

~~~java
Cache<String, ProductDto> details = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

String key = "tenant:acme:product:42";

// After database commits and full DTO is available:
details.put(key, updatedProduct);  // Update strategy

// Or after commit, choose deletion:
details.invalidate(key);           // Invalidation strategy
~~~

In the example, the last two statements are **alternatives**, not sequential steps. `updatedProduct` is assumed to be a trustworthy, non-null new value matching the key. Caffeine does not store null values directly; caching “not found” requires a non-null sentinel with an appropriate TTL.

### Limitations Across Multiple Instances

Suppose three Spring Boot instances use Caffeine:

~~~text
Instance A: caches product:42 version 8
Instance B: caches product:42 version 8
Instance C: caches product:42 version 8

UPDATE goes through instance A
  -> A calls invalidate("product:42")
  -> B and C still hold version 8 without a sync mechanism
~~~

Thus Caffeine's `invalidate` or `put` **affects only the local cache**. If using multi-instance near-caching, publish invalidation/update events over a message bus or use Redis as a shared cache; you must then handle delayed, duplicate, or out-of-order events. Never pick Caffeine solely for speed while ignoring cross-node consistency requirements.

## 10. Redis: DEL or SET with TTL

Redis lets instances operate on one shared cache store:

~~~redis
# Assume DB committed the new version.

# Option A: delete key so the next read reloads.
DEL tenant:acme:product:42

# Option B: overwrite with confirmed new version data.
SET tenant:acme:product:42 '{"id":42,"price":149000,"version":9}' EX 300
~~~

These two commands express **different choices**. `SET ... EX 300` sets value and TTL in one Redis command. `DEL` deletes the key if present, without requiring it to exist. Never run both `DEL` and `SET` unconditionally without a clear objective.

### Shared Redis Does Not Make Source and Cache Updates Atomic

The database and Redis are two separate systems: a successful DB commit does not mean `DEL` or `SET` will definitely execute. Redis `MULTI/EXEC` only groups **Redis commands**, excluding database transactions. If a cache operation fails, you need retry/reconciliation and TTL limits aligned with business requirements.

### When Multiple Writers Contend

~~~text
Writer A: DB commits version 9; prepares cache SET version 9.
Writer B: DB commits version 10; SETs cache version 10.
Writer A: delayed by network, SETs cache version 9 after B.

Cache regresses to version 9, even though DB is at version 10.
~~~

A Redis `SET` is atomic for **that individual command**, yet does not guarantee **version ordering** across multiple writers. For data needing regression protection, consider version/generation compare-and-set in Redis via a script or equivalent protocol; accept updates only if the incoming version is no older than the held entry. Also handle **expired or evicted keys**: comparing only against an existing entry cannot reveal the source's latest version if the key is empty. Fencing/generation mechanisms, ordered outboxes, or well-designed invalidation help reduce risk.

## 11. Spring Cache: `@CachePut` or `@CacheEvict`?

Spring Cache is an abstraction layer. Annotations express intent; actual TTL/eviction/synchronization depend on `CacheManager` and the provider (Caffeine, Redis...). Two commonly used annotations:

- `@CachePut`: **always executes the method**, then stores its **return value** in the cache under the key.
- `@CacheEvict`: deletes the configured key; with default `beforeInvocation = false`, runs deletion after the method returns normally.

Illustrative example:

~~~java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#p0")
    public ProductDto getProduct(Long id) {
        return repository.findDetail(id);
    }

    // UPDATE option: method must return the complete NEW DTO.
    @CachePut(cacheNames = "productDetails", key = "#p0")
    public ProductDto updatePriceAndPut(Long id, BigDecimal price) {
        return repository.updatePriceAndReturnDetail(id, price);
    }

    // INVALIDATE option: no need to build DTO on write path.
    @CacheEvict(cacheNames = "productDetails", key = "#p0")
    public void updatePriceAndEvict(Long id, BigDecimal price) {
        repository.updatePrice(id, price);
    }
}
~~~

The two update methods are **alternatives to compare**, never called sequentially for one request. The code assumes the repository writes valid data. In production, **cache operations must be bound to database commit**, especially with `@Transactional` or outer transactions: `@CachePut`/`@CacheEvict` annotations **do not automatically guarantee** the cache changes only after an outer transaction commits. With multiple dependent caches, evicting one detail key is insufficient.

Another default Spring proxy caveat: invoking a cached method from **within the same object** can bypass the proxy, skipping the annotation. Route through an appropriate bean/proxy or place cache coordination in a separate component.

### Coordinating Post-Commit Invalidation

With Spring transactions and internal events, you can publish an event inside the write method and handle it at the `AFTER_COMMIT` phase:

~~~java
public record ProductChanged(String tenantId, Long productId) {}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    public ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public void updatePrice(String tenantId, Long id, BigDecimal price) {
        repository.updatePrice(tenantId, id, price);
        publisher.publishEvent(new ProductChanged(tenantId, id));
    }
}

@Component
public class ProductCacheListener {
    private final CacheManager cacheManager;

    public ProductCacheListener(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void invalidate(ProductChanged event) {
        Cache cache = cacheManager.getCache("productDetails");
        if (cache == null) {
            throw new IllegalStateException("Cache productDetails is not configured");
        }
        String key = event.tenantId() + ":" + event.productId();
        cache.evict(key);
    }
}
~~~

The example assumes Spring transaction management is enabled, the method is invoked via Spring proxy, and the listener runs in the same application. `@TransactionalEventListener(AFTER_COMMIT)` avoids deleting cache on transaction rollback. **This is not a durable delivery guarantee**: if the process crashes right after commit before the listener runs, or cache eviction fails, the event can be lost. To guarantee eventual convergence across process failures, use an outbox/durable events, idempotent retries, and error observability.

With versioned cache update events, you must also enforce **proper ordering**; never assume events arrive in commit order across every consumer.

## 12. Dependent Keys: A Harder Problem Than Updating One Entry

A product can appear in multiple caches:

~~~text
tenant:acme:product:42
tenant:acme:category:keyboards:page:1
tenant:acme:search:q=mechanical:sort=price
tenant:acme:promotions:featured
tenant:acme:dashboard:inventory-summary
~~~

When the product price changes:

- **Product detail** can be updated if the full DTO is already available.
- **Lists sorted by price** can change **order** or membership, so patching one price field inside a cached list is usually **insufficient**.
- **Price-range search results** may need items **added/removed**, not merely edited in value.
- **Aggregations** such as revenue, stock counts, and promotions have separate dependencies; identify what is truly affected.

### Three Ways to Manage Derived Keys

1. **Deterministic dependency list:** record mappings from change types → cache groups/keys to evict.
2. **Group namespace/generation:** rotate a logical version so new reads target differently versioned keys; plan cleanup of old keys and memory.
3. **Short TTL for hard-to-invalidate results:** accept bounded staleness, paired with proactive refresh if needed.

Never scan and delete across all of Redis by pattern on the write request path; broad scans are expensive and risk touching unrelated keys. Designing keys/dependencies upfront keeps invalidation tightly scoped.

### Empty Results and Negative Caches Also Depend on Writes

If `product:900` was previously negative-cached as `ABSENT` and is then newly created, **the negative entry must be invalidated or updated** so 404 is not served throughout the TTL. Similarly, an empty list `[]` becomes non-empty after an insertion. Do not look only for keys holding materialized DTOs.

## 13. Read–Write Race Conditions and Limitations of Invalidation

Even when deleting cache **after commit**, **stale repopulation** can occur:

~~~text
T1  Read request A misses, begins loading product:42 version 8 (slow).
T2  Write request B commits product:42 version 9.
T3  B deletes cache product:42.
T4  A finishes its stale load and SETs product:42 version 8.
T5  Request C hits cached version 8.
~~~

The `DEL` at T3 cannot remove a value that will be written at **T4**. This is a different race from “deleting before commit”. Suitable mitigations depend on requirements:

- **Tolerate bounded staleness:** TTL, monitoring, and authoritative reads at critical business steps.
- **Generation/token:** every data change bumps a generation; a loader may publish only if the generation read before loading remains valid. Requires atomic check-and-write in the corresponding store.
- **Version check:** load versioned values, accepting only copies no older than known versions; also handle empty-key cases.
- **Per-key read–write coordination:** serialize loads with updates where load intensity permits, though local locks do not protect across instances.
- **Repeated or delayed invalidation:** can reduce stale windows in some systems, though not an absolute guarantee without a consistency protocol.

Raising hit rate via cache updates does not eliminate races: two writers updating the cache in network order different from commit order create **stale overwrites**. TTL does not immediately fix wrong values before expiration.

## 14. Coordinating with Cache Stampede, TTL, and Eviction

Deleting a newly committed **hot key** turns it into a miss. If 1,000 requests arrive before the first loader writes the result, all may query the database without coordination.

| Technique | Objective |
| --- | --- |
| **Per-key single-flight** | Concurrent missing requests share one load task. |
| **Concurrency limit / backpressure** | Prevent too many distinct keys loading simultaneously and saturating the source. |
| **TTL jitter** | Prevent entries from expiring simultaneously. |
| **Proactive refresh** | Preload or spread load when business rules allow. |
| **Bounded stale fallback** | Cushion slow/failing source, only when freshness permits. |
| **Update hot keys** | Avoid a post-write miss when the new value is complete and published in order. |

Distinguish capacity `eviction`, TTL `expiration`, and business-change `invalidation`. All three can make the next read miss, yet **none imply the source data does not exist**.

In Caffeine, `maximumSize` can evict recently updated keys early under pressure. In Redis, `maxmemory` and `maxmemory-policy` dictate behavior when memory fills. Hence a successful `SET` does not guarantee an entry survives its full TTL.

## 15. When Post-Commit Cache Operations Fail

Suppose the database committed the new price, yet Redis is timing out:

~~~text
Database: version 9 saved successfully.
Redis DEL/SET: timed out; uncertain whether cache changed.
~~~

You cannot mechanically roll back committed database data just because the cache errored. Clearly define the API contract and recovery strategy:

1. **Classify failures:** database write failures differ from cache sync failures. Log/metric separately; never report “not saved” if the DB committed.
2. **Controlled retries:** bounded duration, backoff, and idempotent operations; avoid retry storms.
3. **Ensure eventual sync:** for strict requirements, write an outbox event **inside the database transaction**, letting a consumer invalidate/update and retry when cache recovers.
4. **Fallback TTL:** caps maximum age of stale copies in bounded-stale designs.
5. **Critical business decisions:** read/write at the authoritative source instead of trusting a potentially unsynchronized cache copy.

**Invalidation is usually easier to retry idempotently than updating with an old payload:** repeated `DEL key` calls rarely corrupt final state, though a late `DEL` arriving **after a fresh copy loaded** causes extra misses and higher source load. For updates, ordering and versioning matter more: a late old payload can regress the cache. Design for real impact rather than assuming every retry is harmless.

## 16. Measuring Effectiveness and Detecting Stale Data

Before locking in a long-term policy, measure on representative key groups and traffic:

| Metric | What It Reveals |
| --- | --- |
| **Write QPS, read QPS per key group** | How often are keys re-read after writes? |
| **Cache hit/miss per endpoint** | Does update genuinely lower misses? Does invalidate create miss spikes? |
| **Source load count / load latency** | How many reloads stem from cache deletions? |
| **Cache SET/DEL latency, error rate** | Cost and reliability of post-commit operations. |
| **Read and write p50/p95/p99 latencies** | Is cost placed on writes or shifted to reads? |
| **Stale hits / version mismatches (if measurable)** | Does cache serve older versions than source? |
| **Invalidation lag / outbox retry backlog** | How long from commit until cache converges? |
| **Eviction count, memory, key cardinality** | Does updating create cold entries that evict hot ones? |
| **Stampede/coalescing metrics** | How many followers share one load after invalidation? |

Version-based measurement example:

~~~text
DB version:     32
Cache version:  31
Post-commit:    180 ms until cache invalidated
Stale hits:     12 requests during lag window (hypothetical measurement)
~~~

You need not query the DB to reconcile **every request**, which defeats caching; use sampling, async telemetry, or versions emitted by the write stream. Observing staleness must account for the authoritative source, commit timestamp, and clock skew. Never put sensitive data or unbounded per-ID keys into metric labels.

**A sound before/after report** cites not only hit rate gains, but also changes in read p95/p99, write p95/p99, source query count, cache memory, error frequency, invalidation lag, and freshness bound violations.

## 17. Three Decision Scenarios

### Scenario A: Shared Configuration Updates

A small feature-flag config is read tens of thousands of times/minute, changing only a few times/day. The new data after write can be built immediately as a small object, and many requests will likely read right after changes.

**Suggested choice:** updating cache post-commit avoids miss bursts on hot keys. However, with multiple Caffeine instances, notify every instance or use a shared cache. For security-gating flags, specify consistency requirements explicitly; never tolerate staleness beyond business bounds.

### Scenario B: Product Prices and Search Listings

Product prices change frequently; detail keys are hot, alongside cached lists filtered by price range and sorted ascending. After a write, the app has the complete new detail DTO yet does not immediately know every list containing the product.

**Suggested choice:** version-conditionally update the detail key; invalidate dependent list groups or design indexes/generations for search results. Patching only a price attribute inside a cached list JSON still leaves sort order and membership wrong.

### Scenario C: Expensive Aggregate Reports Rarely Read

A monthly financial report takes 2 seconds to recompute; underlying data updates frequently, yet users open the report only a few times/day. Rebuilding the report after **every** transaction change wastes compute.

**Suggested choice:** invalidate the report key on changes and reload on demand; if multiple users open it concurrently, use single-flight to curb load. When strict freshness is required, ensure recomputation queries observe committed data.

## 18. Testing Failure-Prone Paths

| Test | Expected Result |
| --- | --- |
| Database commit succeeds then invalidate | Old key deleted; next read loads new copy. |
| Database rollback | No cache value published for failed transaction. |
| Cache update with full DTO | Subsequent read receives new version without reloading. |
| Cache update with incomplete DTO | Detected or rejected; never mixes half-old, half-new data. |
| Two writers commit sequentially, SETs arrive out of order | Old version prevented from overwriting newer if contract demands it. |
| Loader reads old copy before writer invalidates | Old copy not re-inserted contrary to consistency policy. |
| Insert product with negative cache `ABSENT` | Negative entry deleted/updated; no 404 past limit. |
| Price change alters filtered/sorted lists | List keys cleanly invalidated/updated. |
| Redis timeout after DB commit | Sync failure recorded with retry/reconciliation. |
| One Caffeine instance evicts, another retains entry | Invalidation scope evaluated explicitly; no over-limit staleness. |
| Burst of reads right after DEL on hot key | Single-flight/load limits keep source within bounds. |
| Cache near memory limit | Updates do not trigger abnormal evictions exceeding budget. |

For concurrency testing, use barriers/latches to deterministically interleave **load start, commit, invalidate, and cache write**, then assert the final version. Plain sequential tests miss interleaving races.

## 19. Self-Assessment Exercises

**Question 1.** A key is updated every minute, yet read only once per day. Why might invalidation fit better than updating?

*Hint:* Updating continuously constructs/writes values rarely reused, wasting memory and write-path cost; invalidating reloads only when needed.

**Question 2.** Database commits price = 149000, yet cache `SET` arrives late after another writer committed price = 139000. Why is `SET` being atomic still insufficient?

*Hint:* Atomicity of one command does not guarantee version ordering across transactions; you need version/generation checks or ordered event protocols.

**Question 3.** Is a `@Transactional` method annotated with `@CacheEvict` guaranteed to delete from cache after commit?

*Hint:* Not by default. Inspect transaction boundaries, interceptors, and providers; consider `AFTER_COMMIT` or an appropriate transaction-aware/outbox mechanism.

**Question 4.** Deleting `product:42`—does `search:category:keyboards` expire automatically?

*Hint:* No. The cache has no knowledge of business dependencies; additional invalidation, generations, or freshness-bounded TTL is required.

**Question 5.** For a hot key, why can post-write invalidation overload the database even though DEL is very fast?

*Hint:* Many requests read the same key before the first load completes; you need per-key coalescing, concurrency limits, or controlled refresh.

**Question 6.** After DB commit, Redis does not respond to DEL. Can you report that the data was not updated?

*Hint:* Never claim that: the DB committed. Separate cache failures, API response semantics, and retry/outbox/TTL recovery per guarantee level.

## Summary

Choose **cache update** when the new value is **complete, trustworthy, and cheap to write** and the key is likely to be read immediately; choose **invalidation** when data is complex, rarely read, has many dependent keys, or you want to avoid extra work on the write path. A hybrid approach can update detail caches and delete list/aggregation caches. In all cases, **commit timing, read–write races, multi-instance synchronization, and post-commit failures** determine whether data stays correct and fresh. Caffeine, Redis, and Spring Cache provide `put`/`SET`/`DEL`/`invalidate`/`@CachePut`/`@CacheEvict`, yet do not solve cross-store transactions on their own. Choose policies from real read/write telemetry and measure **hit rate, post-write misses, source load, p95/p99, capacity, and stale lag** to confirm operational effectiveness.
