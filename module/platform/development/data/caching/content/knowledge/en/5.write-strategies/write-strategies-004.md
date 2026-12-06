# Write-Around Strategy for Rarely Re-Read Data

Not every newly written piece of data will be read back soon. In a system ingesting events, recording transaction histories, or storing analytical records, an application may create hundreds of thousands of records per day, most of which are queried only when a user searches or during an incident. If **every write inserts the data into the cache**, cache capacity gets consumed by entries that yield no *cache hits*, even evicting frequently accessed items from memory.

**Write-around** is the strategy for handling this scenario: **write authoritative data to the primary store and skip populating/updating the cache during the write**. After a successful write, the application must **invalidate any related stale cached values**. When a later read arrives, the read path decides whether to load the data into the cache, typically following the *cache-aside* pattern. Bypassing the cache on the write path avoids fruitless cache operations, though it can make the first read after a write slower.

This lesson belongs to the **Write Strategies** chapter of the **DATA_CACHING** module. It focuses on choosing write-around when data is rarely re-read, consistency bounds, invalidation, cache keys, TTL, eviction, cache stampede prevention, and implementation with Caffeine, Redis, and Spring Cache. The goal is to **reduce latency and data source load** while controlling correctness, freshness, and capacity.

## 1. What Problem Does Write-Around Solve?

Suppose a business logging application has these characteristics:

- Creates **100,000 records** with new IDs per day.
- Only around **5% of records** are read back while the cache entry would remain valid.
- Lookups are primarily by ID; records rarely change once created.
- The cache has limited capacity and also serves critical data such as configuration and popular products.

If the write strategy always **pushes newly created records into the cache**, roughly 95,000 out of every 100,000 created records may generate zero cache hits within the window examined. These figures are **illustrative assumptions**; actual ratios must be measured per key set and TTL interval.

With write-around, these records are written to the primary store, yet **do not occupy a slot in the cache solely because they were just created**. Records that are actually queried are considered for caching on their first read.

| Scenario | Populate Cache Immediately on Write | Write-Around |
| --- | --- | --- |
| New record written and never read | Wastes a cache write and capacity on a zero-hit item | Creates no new cache entry |
| New record read immediately after write | May cache hit if updated accurately | Usually cache misses, must read source |
| Record read repeatedly | Can benefit from pre-warmed cache | After first read, subsequent reads can still hit |
| Continuous writes across many rarely read keys | Can trigger eviction of hot data | Limits cache pollution from new keys |
| Old value already cached during an update write | Must refresh value accurately and in order | Must **invalidate** old value; skipping cache without invalidating is wrong |

**Important distinction:** *not populating the cache on the write path* does not mean *doing nothing with the cache*. For a key that has already been cached, failing to delete/update validity markers after a source change can cause the application to keep reading the old copy until TTL expires.

## 2. Two Practical Flows: Write Path and Read Path

A common write-around deployment combines **write-around for writes** and **cache-aside for reads**.

```mermaid
flowchart TD
    W[Application updates record] --> DB[(Primary data store)]
    DB -->|Commit succeeded| INV[Invalidate related cache keys]
    INV --> WC[Write path complete]
    R[Application needs to read] --> C{Cache has valid value?}
    C -->|Yes| HIT[Return data from cache]
    C -->|No| RD[Read primary store]
    RD --> FILL[Write to cache with appropriate TTL]
    FILL --> RETURN[Return result]
```

**Write path:**

1. Authenticate and authorize the write operation.
2. Write to the primary store with appropriate transactions and business constraints.
3. After commit, invalidate caches holding values **dependent** on that change.
4. Do not proactively call `cache.put(newValue)` merely because the write succeeded.

**Read path:**

1. Verify the reader's permissions before allowing use of cached data.
2. Construct the key using tenant, ID, data variant, and schema version.
3. On a cache hit that still meets freshness requirements, return the result.
4. On a cache miss, read from the authoritative source, populate the cache per read policy, and return the data.

The essence of write-around lies in the **write step**. Populating the cache on the *cache miss of the first read* pairs naturally with write-around; the two mechanisms complement each other.

### Order History Example

```text
T0  POST /orders                -> write order-901 to PostgreSQL
T1  PostgreSQL commit           -> succeeded
T2  Invalidate order and related lists; do not SET order-901 in Redis
T3  Nobody views order-901      -> Redis does not hold order-901
T4  GET /orders/order-901       -> miss, read PostgreSQL, populate Redis
T5  GET /orders/order-901       -> hit Redis while entry remains valid
```

If users **always** view the detail page right after creation, deliberately skipping cache population at write time may offer no benefit. Observe real usage behavior before choosing the policy.

## 3. Distinguishing Write-Around, Write-Through, and Write-Behind

Strategies are named after **how the write path interacts with the cache and primary store**:

| Strategy | Main Write Flow | Typical Benefit | Crucial Trade-Off |
| --- | --- | --- | --- |
| **Write-around** | Write primary store; invalidate stale cache; do not populate new value on write path | Avoids cache pollution on write-heavy, read-rarely data | First read after write may miss; requires accurate invalidation |
| **Write-through** | Write through coordinator updating cache and primary store per defined write-completion contract | Cache typically holds new value once write finishes | Increases cache writes; must handle single-side failures and update ordering |
| **Write-behind / write-back** | Write to cache/queue first; flush to primary store later | Can lower write-path latency | Data not yet durable at primary store can be lost on failure; needs durable log/queue and ordering guarantees |
| **Cache-aside** | Primarily describes **read path**: populate cache from source on miss; application coordinates writes itself | Simple, flexible to read patterns | Does not automatically solve write-path invalidation or races |

**Write-around is not write-behind.** With write-around, the authoritative record must be written to the primary store per the business contract before reporting write success. With write-behind, new data may remain temporarily in a cache/buffer waiting to flush to the source; durability and recovery requirements differ completely.

**Write-around also does not automatically guarantee strong consistency.** If cache deletion runs via an asynchronous event, the interval between commit and event processing can still serve stale data. Ultimate freshness depends on transaction boundaries, invalidation mechanisms, and the read path.

## 4. When Should You Choose Write-Around?

Best suited when many records **are written yet rarely re-read within the TTL window**, or when new values do not need to appear in the cache immediately.

Examples:

| Data Type / Operation | Write-Around Helps When... | Additional Considerations |
| --- | --- | --- |
| Processing logs, event history | Most records are created once and rarely queried | If a dashboard continuously reads the latest list, invalidate properly |
| Invoices and historical documents | Many entities generated in batches, few reopened | Never use cache as final authority for payment decisions |
| Batch data imports | Millions of entities imported without immediate read demand | Unbounded cache warmup can consume RAM and trigger evictions |
| Profiles rarely viewed after update | Frequent updates but low query rate | Must invalidate old copies, including search/list caches |
| Long-tail catalog data | Only a small subset of IDs receive repeated reads | Very popular items may warrant a different policy |
| Newly uploaded images or documents | Avoid pushing all metadata into cache on save | CDNs and HTTP cache layers have separate invalidation |

Cases where you **should not pick it out of habit**:

- Users frequently read right after writing, such as an order-detail page appearing immediately after checkout.
- Data receives heavy reads within the first few seconds after write and misses impose high load.
- Strict read-after-write is required; if reads route to a lagging replica, skipping cache fill on write can expose old copies.
- Primary store queries are too expensive under invalidation-induced read load, whereas write-through/cache update could be safe and cheaper.
- Cached data holds an expensive computation almost certain to be consumed immediately after creation.

**Strategies can vary by data type, not necessarily across the entire system.** For instance, log writing can use write-around, while frequently displayed exchange-rate updates may need active invalidation, refresh, or another write pattern.

## 5. Evaluation Using a Simple Cost Model

Consider a time window with:

- `W` write operations for distinct keys.
- `q` as the fraction of newly written keys **receiving at least one read during the useful lifetime of a cache entry**.
- `S` as the average value size, excluding overhead.
- `C_put` as the cost of one cache write.

If an eager policy updates cache on every write to create a new entry, in a simple scenario cache write costs are roughly:

```text
write-through-style eager population: ~ W cache puts
write-around on write path:           ~ 0 cache puts to warm new values
read-driven population:               ~ q × W cache puts if each key is read at least once
```

**This is only an approximation** for mostly unique new keys without premature eviction or concurrent reads on the same key; you must also include **invalidation**, cache misses, serialization, and source-read costs. If the same key is updated repeatedly, or each key receives many reads, the math changes.

Example with `W = 100,000` new keys and `q = 0.05`:

- Eager population at write time creates **100,000 puts**.
- With write-around, at most roughly **5,000 keys** are populated by re-reads under a cache-aside read policy.
- Warming puts drop by about **95,000**, while first-time reads of those keys query the source.

If each payload is **8 KiB**, 95,000 unread keys correspond to roughly **742 MiB of nominal payload data** avoided from eager caching. This is **not guaranteed saved RAM**: TTL, eviction, key/metadata overhead, key reuse, and overlap of coexisting entries determine actual peak memory.

Conversely, if `q` approaches 1 and users read immediately after writing, write-around can increase cache misses and reduce efficiency. Weigh the **benefit of skipping puts and reducing cache pollution** against the **cost of first-miss latency and source load**.

## 6. Invalidation Is Mandatory When Data Was Previously Cached

A common misconception is “write-around never touches the cache”. In practice, write-around avoids **populating new data on write**, yet must still **invalidate old data if it might exist in the cache**.

Suppose:

```text
Redis:
product:v2:t:tenant-A:id:p-42 -> {price: 250000}, remaining TTL 30s

PostgreSQL:
product p-42 -> price = 250000
```

When an administrator changes the price to 240,000 VND:

```text
1. UPDATE product SET price = 240000 WHERE tenant_id = A AND id = p-42;
2. COMMIT;
3. DEL product:v2:t:tenant-A:id:p-42;
4. Do not SET the new value into cache on the write path.
5. Subsequent GET misses -> SELECT source -> populate {price: 240000}.
```

Omitting step 3 lets reads continue receiving 250,000 VND until TTL expires. That is a **predictable freshness violation** if the business requires prices to reflect changes faster than the remaining TTL.

### Invalidation Scope Extends Beyond a Single Detail Key

The same price update can affect:

```text
productById:v2:t:tenant-A:id:p-42
categoryPage:v4:t:tenant-A:category:backpacks:page:1
searchResult:v3:t:tenant-A:q:backpack:sort:price:page:1
productCount:v1:t:tenant-A:category:backpacks
```

If the price is embedded in listings, filters, or search results, deleting only `productById` is insufficient. You must identify the **dependency graph between source changes and derived cache keys**.

For multi-tenant applications, every key and source query must preserve the proper `tenantId`; clearing an entire shared namespace can chill other tenants' caches and spike source load, whereas missing tenant scoping risks data leakage if keys were flawed from the start.

### How Create, Update, and Delete Differ

| Write Operation | Related Cache Entries to Consider |
| --- | --- |
| **CREATE** | Negative `NOT_FOUND` markers if negative caching exists; lists, counters, searches that include the new entity |
| **UPDATE** | ID-based cache, locale variants, lists/filters/aggregations containing dependent data |
| **DELETE** | Positive cached detail entries; lists/aggregations; negative cache should only be written once source confirms non-existence |
| **BULK IMPORT / BATCH UPDATE** | Many keys and dependent lists; requires batch invalidation plan or namespace versioning |

**Never treat “this key was never read” as an excuse to skip invalidation for derived results.** The ID-keyed record might not be cached, yet a tenant's aggregate list could already be cached and become wrong the moment a new record is inserted.

## 7. Invalidation Timing and Races to Handle

### Mistake 1: Deleting Cache Before the Transaction Commits

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant C as Cache
    participant R as Reader
    W->>DB: Begin update transaction
    W->>C: DEL key (too early)
    R->>C: GET -> miss
    R->>DB: SELECT
    DB-->>R: Old value (write not yet committed)
    R->>C: SET old value
    W->>DB: COMMIT new value
    Note over C: Cache holds old copy again
```

In this example, **pre-commit deletion** allows a reader to reload old data and keep it cached after the writer commits. Therefore, invalidation must occur **after a successful commit** or via a consistency mechanism controlling ordering and versions.

### Mistake 2: Post-Commit Deletion Still Does Not Eliminate All Races

```text
T0  Reader R misses; SELECT returns product version 5
T1  Writer W commits version 6
T2  Writer W invalidates key successfully
T3  Reader R (running since T0) SETs cache with version 5
T4  New reader GETs -> sees version 5
```

This is a **stale fill after invalidation**: an in-flight read request can overwrite the cache after deletion completes. A single post-commit `DEL` **does not prove** all subsequent reads see the new version.

Mitigations depending on consistency level:

1. **Short TTL, explicit staleness bound** if business tolerates eventual consistency latency.
2. **Check revision/generation before filling** and use conditional/versioned operations to prevent old results from writing after invalidation.
3. **Authoritative read path when read-after-write is required**, bypassing unverified cache, especially for transactional decisions.
4. **Per-key coordination or true fencing** when strong guarantees are required; single-instance locks do not protect across multiple instances.

When using Redis to coordinate multiple writers, evaluate atomicity of version conditions and correctness on node failures. A plain `GET revision` followed by `SET` **is not atomic**. You may need a Lua script, appropriate transaction, or cache keys embedded with source revisions.

### Mistake 3: Invalidation Arrives Before the Replica Catches Up

```text
T0  Primary commits product p-42 version 6
T1  Invalidation event reaches Redis, key deleted
T2  Reader misses, reads replica still at version 5
T3  Reader caches version 5 again
T4  Replica finally applies version 6
```

Write-around protects the primary-store write path, yet the **post-write read path** must still choose a sufficiently fresh source. If read-your-writes is required, route reads to the primary or wait for the replica to reach the required replication position; TTL is only a fallback for stale-tolerant data.

## 8. What If Redis or the Invalidation Channel Fails After Commit?

The primary store and Redis normally **do not participate in the same atomic transaction**. This can happen:

```text
T0  PostgreSQL commit succeeded
T1  Process crashes before emitting invalidation
T2  Redis retains stale cache copy until TTL or reconciliation
```

Putting deletion inside an `AFTER_COMMIT` callback avoids pre-commit deletion, yet **does not guarantee the notification is sent if the process crashes after commit**.

Solution tiers:

| Need | Commonly Considered Mechanism | Limitation |
| --- | --- | --- |
| Low-risk data, tolerates seconds/minutes stale | Best-effort invalidation + fallback TTL | Stale window occurs when deletion channel fails |
| Must reliably deliver change events | **Transactional outbox** persists event in source transaction, worker retries until success | Must handle retries, duplicate events, out-of-order delivery, and consumer failures |
| Must enforce latest copy on read | Source revision/version; conditional cache read/write | Adds verification cost and sync complexity |
| Cannot tolerate decisions on stale data | Verify at authoritative transactional path | May reduce availability when source is unreachable |

With **write-around**, write outcome equals the **primary-store commit result**, not cache warming. However, if the API promises “every GET after a successful PUT sees the new copy”, that contract also depends on the **read path and invalidation**. Clearly state how long users may observe old data and what the system does if it cannot guarantee that bound.

## 9. Java/Spring Example: Write-Around with Cache-Aside on Read

The example has two parts: a write layer that **updates only the source** and publishes an event; a read layer using `@Cacheable` that **populates the cache on read misses**. Both use the same key builder function.

The code below is an **illustrative skeleton**; project-specific imports, constructors, entity/DTO/repository definitions, transaction configuration, and authorization checks must be added:

```java
package com.example.catalog.cache;

import java.util.UUID;

public final class ProductCacheKeys {
    private ProductCacheKeys() {}

    public static String byId(UUID tenantId, UUID productId) {
        if (tenantId == null || productId == null) {
            throw new IllegalArgumentException("Tenant/product ID required");
        }
        return "t:" + tenantId + ":p:" + productId;
    }
}
```

Read path:

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    // Actor must be authorized BEFORE calling the cached method.
    @Cacheable(
        cacheNames = "productByIdV2",
        key = "T(com.example.catalog.cache.ProductCacheKeys).byId(#p0, #p1)",
        unless = "#result == null"
    )
    public ProductView read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductView::from)
            .orElse(null);
    }
}
```

Write path:

```java
public record ProductChanged(UUID tenantId, UUID productId, long revision) {}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    @Transactional
    public void changeName(UUID tenantId, UUID productId, String newName) {
        Product product = repository.findByTenantIdAndId(tenantId, productId)
            .orElseThrow(ProductNotFoundException::new);

        product.rename(newName);
        repository.save(product);

        // In-process event; AFTER_COMMIT listener handles it post-commit.
        events.publishEvent(new ProductChanged(tenantId, productId,
                                               product.revision()));
        // Do not call cache.put(...) on write path: that is write-around.
    }
}
```

Listener invalidating the detail key post-commit:

```java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("productByIdV2");
        if (cache != null) {
            cache.evict(ProductCacheKeys.byId(
                event.tenantId(), event.productId()));
        }

        // Also invalidate related list/aggregation caches,
        // through a mechanism matching the system's dependency map.
    }
}
```

What the example demonstrates:

- `changeName` writes to the **primary source first**; it does not use `@CachePut` to populate the new value on write.
- `@TransactionalEventListener(AFTER_COMMIT)` avoids deleting before commit and does not run the listener on rolled-back transactions under standard transactional usage.
- `@Cacheable` populates the cache only on the **cache miss** branch. Because key logic is identical on both branches, the listener deletes the exact entry read by queries.
- `repository.findByTenantIdAndId` still filters by tenant; a correct cache key cannot compensate for a source query missing tenant isolation.
- Any permission check required on **every read** must sit at a boundary invoked for both hits and misses, since `@Cacheable` can skip executing the body of `read`.

**Limitations of the example:** internal Spring events exist only within **one process**, so a listener on node A does not automatically clear Caffeine L1 on node B. With shared Redis, a Redis deletion is visible to all nodes on the Redis read path, yet does not clear each node's local cache. Internal listeners also do not guarantee processing after a crash or when Redis fails; when reliability is required, add an outbox/bus and retry/idempotency. The `revision()` value illustrates metadata; it does not by itself create version enforcement.

### Why Not Simply Put `@CacheEvict` on the Write Method?

```java
@CacheEvict(cacheNames = "productByIdV2", key = "...", beforeInvocation = false)
@Transactional
public void updateProduct(...) { ... }
```

This can suit simple requirements, yet **proxy advice ordering and actual transaction commit timing** must be verified. `beforeInvocation=false` means eviction runs after the method returns normally per interceptor mechanics; it is not a general guarantee that the transaction has already committed at deletion time. Hence, for business rules requiring “invalidate after commit”, make that boundary explicit via appropriate callbacks/events or a more reliable mechanism.

## 10. Caffeine, Redis, and Multi-Tier Caches

Write-around is a **write-path policy**, independent of a specific cache product. However, cache placement affects how invalidation works.

### Caffeine: Local Cache Inside the JVM

If a service has 8 instances, each has a separate Caffeine cache. After an update write, invalidation on the instance handling the write **does not clear the caches of the other 7 instances**.

Options include:

- Broadcast events to every instance to delete the exact key; account for duplicate and dropped deliveries.
- Keep TTLs relatively short for data accepting eventual consistency.
- Use shared Redis as L2 and policies ensuring L1 does not retain stale values beyond the threshold.
- For data requiring immediate fresh reads, bypass local cache or verify version before use.

Caffeine can cap size via `maximumSize` or `maximumWeight`, combined with `expireAfterWrite`. Write-around reduces entries loaded by writes, yet **does not automatically bound** keys populated by reads; eviction is still necessary.

### Redis: Shared Cache

Shared Redis across instances reduces the number of cache stores to clear, yet `DEL`/`UNLINK` operations must still target the right keys and data scopes. When writing large volumes of new records, a write-around path primarily uses Redis to invalidate **entries that may already exist**, rather than calling `SET` for every new record.

When using Spring's Redis CacheManager, cache names may be composed into physical prefixes such as `productByIdV2::<key>`, depending on configuration. **Do not hand-craft Redis delete commands** based on assumed keys without knowing prefix and serialization behavior; prefer sharing the same `CacheManager`/`KeyGenerator` across reads and invalidation.

### Two-Tier Caffeine L1 + Redis L2

```text
Application -> Caffeine L1 (TTL 10s) -> Redis L2 (TTL 60s) -> PostgreSQL
```

An event deleting Redis L2 while skipping Caffeine L1 allows instances to keep returning stale values until L1 expires. If L1 misses while L2 still holds a stale value, L1 can **reload the stale value with a fresh TTL**. The system must factor invalidation lag, multi-tier caching, and replication into its staleness allowance, rather than assuming the shortest TTL caps the whole system.

## 11. Write-Around with Negative Caching

The read path may have cached a negative result:

```text
productByIdV2:t:tenant-A:p:p-909 -> NOT_FOUND (remaining TTL 8s)
```

If a `CREATE` command just created `p-909` while the write-around path **does not populate the new value**, subsequent reads may keep seeing `NOT_FOUND`, unless the negative marker is invalidated.

Therefore, when creating a new record:

1. Commit source data.
2. Invalidate the **negative entry** under the exact key plus related list/counter caches.
3. No need to call `put(FOUND)` if following write-around.
4. On the next GET, the miss reads the new source and populates the cache if appropriate.

Concurrency bugs still exist: a GET request that started before CREATE can write `NOT_FOUND` **after** CREATE's invalidation. Short negative TTLs, versioning, or race controls per contract are needed. Never cache timeouts or `403 Forbidden` as if they were `NOT_FOUND`.

Write-around often pairs well with short-TTL negative caching when **not found** queries repeat, provided you measure the risk of masking newly created entities.

## 12. Write Correctness: Retries, Idempotency, and Ordering

Write-around **does not replace primary-store guarantees**. Specify:

- **Write failure:** do not invalidate based on an uncommitted update; return error or retry per policy.
- **Write succeeds but response is lost:** client may retry; create operations should use idempotency keys or unique constraints to avoid duplicate records.
- **Concurrent writers editing one record:** the primary store must enforce versioning/optimistic locking, transactions, or update ordering rules; the cache is not where business conflicts are resolved.
- **Out-of-order invalidation events:** repeated deletions are usually harmless to value correctness, whereas events combining *refresh* or *cache update* must verify revisions to avoid writing old data.
- **Batch writes:** ensure aggregate caches are invalidated for the latest change; consider namespace generation/versioning if dependent key counts are very large.
- **When Redis fails:** the primary store can still commit; read-path consistency depends on invalidation recovery, TTL, and fallback paths.

For critical operations like inventory holds, quotas, and payment confirmations, **the final decision must occur at an authoritative mechanism**, not solely from a cached value just read. Write-around does not alter that principle.

## 13. Measuring Write-Around Effectiveness in Production

A sound strategy must prove both the **benefit of skipped wasteful cache operations** and the **cost of extra source reads**.

| Metric | How to Use It |
| --- | --- |
| **Post-write re-read rate within TTL** | Measure by cohort of newly written keys: how many receive a first read within 10s/60s/5m? |
| **Cache puts per source write** | Confirm write-around does not populate cache on the write path; separate puts caused by read misses |
| **Cache hit/miss by data type** | Observe hit rates before and after switching strategies |
| **Primary store QPS and p95/p99 latency** | Measure added load from first reads after writes |
| **GET p95/p99 latency** | Ensure users tolerate first-read misses |
| **Entry count, memory, evictions, key cardinality** | Assess cache pollution and RAM pressure |
| **Invalidation success/lag/failure** | Detect when source updates succeed yet stale cache was not invalidated |
| **Stale-read rate / new-version visibility lag** | Ensure business freshness requirements are still met |
| **Cache stampede and duplicate per-key loads** | Detect multiple instances querying the source together after bulk invalidation |

**Do not optimize cache hit rate alone.** Hit rate may fall when write-time puts are removed, yet total system cost improves markedly through lower memory, fewer evictions, and less serialization work. Conversely, modest put savings do not justify bursts of first reads overloading the primary store.

### A/B or Canary Testing

1. Pick a resource group with low re-read rate, keeping a control group on the current policy.
2. Enforce the **same freshness contract**, permissions, TTL, and invalidation across both groups.
3. Monitor long enough to capture load cycles (such as weekdays and peak hours).
4. Compare cache write cost, memory, miss latency, source QPS, and stale rate.
5. Expand gradually if net impact is positive without violating data quality.

When enabling write-around across a cluster simultaneously, **do not flush the entire cache by default**. You can transition the write policy gradually, let old entries expire naturally, and preserve full invalidation on source changes.

## 14. Common Design Mistakes

1. **“Write-around means never deleting from cache.”** False: source writes can make cached items stale; invalidation is needed.
2. **“Skipping cache on the write path means reads always hit the DB.”** False: the read path can use cache-aside, loading once and serving many cache hits.
3. **“Delete only by ID.”** Can miss lists, counters, search results, tenant/locale variants, or derived values.
4. **“Delete cache before commit to reduce latency.”** Can allow readers to populate old data while the transaction is uncommitted.
5. **“Deleting after commit eliminates all races.”** In-flight read requests can still stale-fill after deletion; replicas can also lag.
6. **“Switching to write-around always reduces database load.”** Can **increase source read load** if users read immediately after writes.
7. **“Rarely read data needs no TTL or eviction.”** Every cache needs bounded memory, lifecycle, and freshness.
8. **“One post-commit Spring event clears every Caffeine instance.”** In-process events do not propagate across nodes; need a distribution channel or bounded staleness.
9. **“The cache can authorize transactions because it was just invalidated.”** Cache state still has races; transactions need independent guarantees at the source.

## 15. Design Exercise: Importing Order History

A system imports **200,000 historical orders every night**. In the 24 hours after import:

- Only **2%** of orders have their detail page opened by users.
- Users must be able to see new orders within **at most 30 seconds** after the import commits.
- The “10 most recent orders” page is accessed very frequently.
- Both shared Redis and local Caffeine caches exist; several services read from replicas.

Determine:

1. **Write-path strategy:** Should detail caches be populated for all 200,000 orders? When is write-around better?
2. **Invalidation scope:** Besides `orderById`, which “10 most recent orders” views and counters need refreshing?
3. **Freshness budget:** Given the 30-second commitment, how should TTL, post-commit invalidation, replica reads, and fallbacks be chosen?
4. **Performance impact:** Without populating details at import time, how many keys will the first 2% of reads load (assuming each key is read at least once)?
5. **Failures and races:** If an invalidation event is lost or a reader writes old data after commit, how is it handled?
6. **Measurement:** Which metrics prove write-around saves cache capacity while still serving order views adequately?

**Handling hints:** roughly `200,000 × 2% = 4,000` orders are opened, so **proactively populating 200,000 detail entries is unnecessary** if data can be read back from the source at acceptable cost. However, the “10 most recent orders” page may require explicit invalidation or refresh because every import alters its result. Rate-limit loads if many initial GETs arrive concurrently and account for replication lag within the 30-second commitment.

## Conclusion

**Write-around fits when populating the cache during writes is costly while the probability of early re-reads is low.** The application writes to the primary store, invalidates stale cached values, and refills the cache only on read demand. This strategy reduces cache pollution and capacity pressure at the expense of extra misses after writes. Safe use requires controlling post-commit invalidation, read–write races, replica lag, Caffeine/Redis tiers, TTL, eviction, and cold-cache source load. The final decision should rely on **post-write re-read rates and operational metrics** alongside data correctness and freshness requirements, not merely the strategy's name.
