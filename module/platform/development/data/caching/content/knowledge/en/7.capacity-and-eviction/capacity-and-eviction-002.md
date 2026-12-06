# Bounding Caches by Entry Count, Memory Capacity, or Weight

> **Chapter:** Capacity and Eviction  
> **Module:** DATA_CACHING

Suppose a Java service sets `maximumSize(10_000)` on a cache and assumes memory is protected. That is only reasonable if every entry is roughly uniform in size. When 9,999 small entries and one huge entry appear together, **a 10,000-entry limit provides no guarantee of a small total byte count**. Conversely, setting an overly tight memory cap can cause the cache to continually evict hot keys and reload from the database, **increasing** rather than reducing operational cost.

This lesson belongs to **DATA_CACHING**: designing caches to reduce latency and data source load while controlling correctness, freshness, and capacity. We will distinguish three common bounding approaches—**entry count**, **memory capacity**, and **weight**—and connect them to cache keys, TTL, eviction, invalidation, stampede prevention, Caffeine, Redis, Spring Cache, and the metrics to measure before broad rollout.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how bounds based on **entry count**, **memory bytes**, and **application-defined weights** differ.
2. Estimate working sets, overhead, headroom, and the impact of instance count on cache budgets.
3. Choose an appropriate bounding approach for a given value size distribution, access frequency, and recomputation cost.
4. Configure `maximumSize` and `maximumWeight`/`weigher` in Caffeine, and `maxmemory`/`maxmemory-policy` in Redis.
5. Distinguish capacity eviction from TTL expiration and change-driven invalidation.
6. Recognize thrashing, high key cardinality, and stampedes, and measure net cache benefit.

## 2. Why Does a Cache Need Bounds?

A cache is not an infinite-resource data store. Each entry can occupy:

- **Key:** key string or identifier structure, sometimes embedding tenant, filters, and version.
- **Value:** DTO, collection, computed result, JSON payload, or byte array.
- **Metadata:** write/access timestamps, TTL, eviction management structures, pointers, references.
- **Platform overhead:** JVM object headers and alignment, allocators, fragmentation, Redis metadata.
- **Auxiliary system costs:** temporary memory during serialization/deserialization, in-flight load results, network buffers; distributed caches also incur copies on replicas or across tiers.

An unbounded cache can increase JVM GC pauses or even trigger `OutOfMemoryError`; Redis can face RAM pressure, aggressive eviction, or write failures upon hitting `noeviction`. Even without running out of RAM, constant entry replacement causes **low hit rates**, overloaded data sources, and degraded p95/p99 latency.

**The goal of bounding a cache is not merely "do not exceed N"**, but to retain the set of results **most worth reusing** within an allowable resource budget.

## 3. Three Bound Types: Entry Count, Bytes, and Weight

| Type | Unit | Model | Strengths | Limitations to Remember |
| --- | --- | --- | --- | --- |
| **Entry count** | Entry / key-value mapping | `entries <= N` | Simple, cheap, fits similarly sized values | One huge entry counts the same as a tiny entry |
| **Memory capacity** (*memory/byte budget*) | Byte / KiB / MiB | Total resources managed by the system in bytes | Closer to RAM targets; useful when sizes vary widely | Byte measurement is non-trivial: metadata, allocator, fragmentation, and replicas matter |
| **Weight** (*weighted capacity*) | Application-defined unit | `sum(weight(entry)) <= budget` | Flexible: can approximate bytes or favor small entries | Weight does not automatically equal real bytes; `weigher` must be designed and validated |

**Byte bounds are often a use case of weighted bounds**, when each entry is assigned a weight approximating its byte usage. However, inside a JVM, you cannot assume `weight = length(value)` equals total heap footprint; objects, keys, and management structures also count. A Redis system with `maxmemory` likewise uses its own memory accounting, not a promise that process RSS will never exceed the configured number.

### Intuitive Example

~~~text
4-entry limit:
  A = 1 KiB
  B = 1 KiB
  C = 1 KiB
  D = 500 KiB
  ----------------
  Total payload = 503 KiB, still only 4 entries.

If the payload/weight budget is 128 KiB:
  A + B + C fits.
  D is too large and may not be retained depending on cache policy.
~~~

If bounded solely by entry count, adding `D` stays within the limit of 4, yet total footprint far exceeds what the operator intended. If bounded by byte-approximating weight, one large result might not be worth consuming the whole budget, even if loading it from source is expensive.

## 4. Understanding "Entry", "Weight", and "Memory" Correctly

### 4.1. Entry Count Is Not Unique Request Count

An entry is a mapping currently stored in the cache. 10,000 requests for the same `product:42` can still use just **one entry**. Conversely, 10,000 requests with 10,000 different query parameter combinations can create **10,000 keys**.

Overly granular keys (using millisecond timestamps, random tokens, or high-cardinality filters) make the working set bloat quickly. Do not fix keys by dropping tenant, permissions, or essential filters just to boost hit rate, as that risks returning wrong data or leaking information.

### 4.2. Weight Does Not Have to Be Bytes

Weights can represent:

- Estimated bytes of key + serialized value + fixed overhead.
- Number of elements in a collection, such as records in a search result.
- Business budget units: normal value = 1, large report = 20, thumbnail image = 5.
- A proxy estimating storage cost when individual objects are not measured directly.

If you choose arbitrary units, a `maximumWeight(100_000)` budget must be interpreted as **100,000 custom units**, not declared as 100,000 bytes.

### 4.3. Actual Bytes Are Hard to Measure Exactly

Suppose `String.length()` returns 1,000 characters; you cannot deduce it will always take exactly 1,000 heap bytes. Footprint depends on encoding, object graph, JDK, representation, and allocator. For Redis, the serialized value, key, metadata, and internal encoding can differ widely from the Java DTO size.

**Best practice:** define a budget model with explicit assumptions, calibrate it via measurements on real workloads, and leave **headroom** for loading, GC, buffers, size fluctuations, or replication.

## 5. Working Set and Headroom Estimation Example

Suppose there are 100,000 useful keys with an average payload of 2 KiB:

~~~text
Key count = 100,000
Average payload = 2 KiB

Raw payload = 100,000 × 2 KiB
            = 200,000 KiB
            ≈ 195.3 MiB
~~~

This is only **raw payload**, not total RAM. To illustrate a planning model, **assume** overhead for keys, metadata, structures, and allocator adds 30% on top of the payload:

~~~text
Estimated footprint = 195.3 MiB × 1.30 ≈ 253.9 MiB

If this cache should occupy at most 75% of the allocated budget:
Budget to consider ≈ 253.9 / 0.75 ≈ 338.5 MiB
~~~

The 30% and 75% figures above are **for example calculation only**. They are **not default overhead ratios** for Redis or Caffeine. In practice, measure sizes across the value distribution and monitor heap/RSS, metadata, fragmentation, replication, and peak load margins.

### Do Not Look Only at the Mean

Size distributions are often skewed:

| Hypothetical Value Group | Key Count | Payload/Key | Total Payload |
| --- | ---: | ---: | ---: |
| Small entries | 90,000 | 1 KiB | 90,000 KiB |
| Medium entries | 9,000 | 10 KiB | 90,000 KiB |
| Very large entries | 1,000 | 200 KiB | 200,000 KiB |
| **Total** | **100,000** | — | **380,000 KiB ≈ 371.1 MiB** |

Just **1% of keys** in the large group account for **more than half of the payload** (200,000 / 380,000 ≈ 52.6%). A cache capped at 100,000 entries can still have its memory dominated by large values. Measure size percentiles (p50/p95/p99), total payload by key type, and outliers.

## 6. Bounding by Entry Count: When Simple Is Enough

Bounding by entry count is usually suitable when:

- Values are small and vary little in size, e.g., lookup code → short description.
- Data is cached locally with a relatively predictable footprint.
- You want to cap live entry count to prevent unbounded key cardinality growth.
- Separate overall memory/heap limits exist and are monitored independently.

Caffeine example:

~~~java
Cache<String, ProductDto> products = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(10))
    .recordStats()
    .build();
~~~

`maximumSize(20_000)` limits the **approximate number of cache mappings**, while `expireAfterWrite` governs expiration by time since write. Caffeine's eviction mechanism chooses which entries to keep/remove based on its admission/eviction policy, not simply "the oldest entry is always deleted."

**Warning:** `maximumSize` **does not bound heap by bytes**. A `ProductDto` accidentally holding a multi-hundred-MB byte array can cause memory pressure even when the entry count is very low.

## 7. Bounding by Weight: Caffeine maximumWeight and weigher

Caffeine supports `maximumWeight` with `weigher` to cap the total application-defined weight.

Example storing `byte[]` values, estimating from UTF-8 encoded key bytes, payload length, and a fixed overhead:

~~~java
import java.nio.charset.StandardCharsets;
import java.time.Duration;

static int estimatedWeight(String key, byte[] value) {
    long keyBytes = key.getBytes(StandardCharsets.UTF_8).length;
    long estimate = keyBytes + value.length + 128L; // assumed overhead
    return (int) Math.min(Integer.MAX_VALUE, Math.max(1L, estimate));
}

Cache<String, byte[]> payloadCache = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024) // 64 MiB ESTIMATED weight
    .weigher((String key, byte[] value) ->
        estimatedWeight(key, value))
    .expireAfterWrite(Duration.ofMinutes(15))
    .recordStats()
    .build();
~~~

### Code Explanation

- `maximumWeight(64L * 1024 * 1024)` sets a limit of **67,108,864 weight units**.
- `weigher` returns a non-negative `int`. The example assigns at least 1 per entry to avoid zero-weight entries and prevents overflow on large estimates.
- Because weights approximate bytes, we call this **64 MiB of estimated weight**, **not** a guarantee that the JVM uses at most 64 MiB of RAM.
- `128L` overhead is strictly an **illustrative assumption**; calibrate it against real heap/payload measurements.
- A `byte[]` payload can be mutated externally. In production, use immutable values or defensive copies where needed, avoiding in-place mutation of a weighed entry.

**Common pitfall:** Caffeine computes weight when an entry is **created or updated**; weights are **not continuously recomputed when the inner object mutates**. If you insert a 10-element `List` and later mutate that list to 10,000 elements without replacing the entry, the weight will not reflect the new footprint. Prefer immutable values or `put` a new value to re-apply weighting.

### Do Not Combine maximumSize and maximumWeight Arbitrarily

Within the **same Caffeine cache**, `maximumSize` and `maximumWeight` are **mutually exclusive** ways to configure capacity limits, not two independent thresholds you can enable simultaneously on one builder. If you need to bound both item count and bytes:

1. Include a minimum per-entry overhead component in the weight to indirectly cap both key count and payload.
2. Partition caches by data type, giving each cache its own budget.
3. Enforce per-value size limits and key cardinality bounds at the application layer alongside `maximumWeight`.

If a single entry's weight exceeds capacity, the cache may **not retain** that entry under its eviction policy. Thus, do not assume a loaded result will hit on the next request; test oversize cases and monitor load counts.

## 8. Bounding by Actual Memory Capacity: Redis maxmemory

Redis manages memory at the **Redis instance** level. When using Redis as a cache, you can configure memory limits and eviction policies on the server:

~~~conf
# Example configuration in redis.conf; operational headroom must also be included.
maxmemory 1gb
maxmemory-policy allkeys-lfu
~~~

`maxmemory` is a threshold per Redis's memory accounting for key eviction policies. It is **not equivalent** to a promise that process RSS or system RAM stays strictly below 1 GiB: fragmentation, buffers, and other memory areas can push RSS higher. Beyond the dataset, reserve RAM for the OS, network buffers, persistence, replication, and peak traffic per your deployment architecture.

When Redis approaches or exceeds its limit under its management mechanism, **`maxmemory-policy`** determines which keys are eligible for eviction or whether new writes must be rejected. Redis also performs separate TTL expiration; expired keys may be cleaned up by the expiration mechanism even before hitting `maxmemory`.

### Notable Redis Policies

| Policy | Eligible Key Set | Idea |
| --- | --- | --- |
| `noeviction` | Does not remove keys solely for hitting the memory limit | Write commands requiring additional memory may error instead of proactively evicting keys |
| `allkeys-lru` | All keys | Prioritizes removing less recently used keys (approximate LRU) |
| `allkeys-lfu` | All keys | Prioritizes removing less frequently accessed keys (approximate LFU) |
| `allkeys-random` | All keys | Evicts keys randomly when memory must be freed |
| `volatile-lru` | **Only keys with a TTL** | LRU among keys that have an expiration |
| `volatile-ttl` | **Only keys with a TTL** | Prioritizes keys with shorter remaining lifetime |

Redis's LRU/LFU policies use sampling/metadata algorithms, **not an exact global ordering of all keys**. `volatile-*` policies only consider keys with an expiration set; if no eligible keys can be removed, Redis may **reject write commands** upon hitting the limit.

### Choosing allkeys vs. volatile?

- Dedicated Redis cache: `allkeys-lru` or `allkeys-lfu` are typically the two candidates to benchmark, depending on hot/cold structure and access patterns.
- Mixing TTL cache keys with data that must not be lost in the same Redis: `allkeys-*` can cause **critical keys to be evicted**. Prefer **separating instances/datasets** rather than relying on a policy to protect system-of-record data.
- Using `volatile-*` requires ensuring evictable keys **have a TTL**. If most keys lack TTLs, memory pressure can trigger write errors and needs monitoring.
- `noeviction` suits workloads prioritizing against automatic key deletion, but **cannot be treated as an infinite cache**: applications must handle write errors and plan memory.

Do not change `maxmemory`/policy directly in production solely because of an example; evaluate the instance's full role, persistence, replication, and deployment resource limits.

## 9. Measuring Redis Memory: Seeing Payload Does Not Show Footprint

Common observation commands:

~~~redis
INFO memory
INFO stats
MEMORY USAGE tenant:acme:product:42
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
~~~

Specifically:

- `INFO memory` reports Redis memory figures by category and metrics such as `used_memory` and `used_memory_rss` depending on version.
- `INFO stats` can provide `evicted_keys`, `keyspace_hits`, and `keyspace_misses`; read them over the same window and compute deltas rather than looking at a single cumulative value.
- `MEMORY USAGE key` estimates the memory Redis uses for a key and its value, including overhead as measured by Redis; it is not equal to JSON string length.
- `CONFIG GET` verifies the active limits and policy; operators require appropriate permissions.

When measuring, remember that one Redis `GET` does not equal an application-wide cache hit, due to Caffeine near-caches, application-level fallbacks, non-Redis queries, and negative caching. Also track application metrics: cache hit/miss by business group, origin load count, cache write errors, eviction rate, and request latency.

## 10. Spring Cache: Capacity Belongs to the CacheManager/Provider

Spring Cache provides annotations such as `@Cacheable`, `@CachePut`, and `@CacheEvict`, yet **there is no single standard annotation** controlling entry count or bytes across all providers. Capacity configuration lives in the provider and `CacheManager`.

### 10.1. CaffeineCacheManager Bounded by Entry Count

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productDetails");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(10))
            .recordStats());
        return manager;
    }
}

@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#p0")
    public ProductDto getById(Long productId) {
        return repository.loadDetail(productId);
    }
}
~~~

The illustrative code assumes the corresponding imports, dependencies, and application types exist. With a Caffeine backend, `maximumSize(20_000)` bounds the entry count for **the local `productDetails` cache of one JVM**; each Spring Boot instance has its own entries and footprint. In multi-tenant setups, the key must include tenant context when IDs are not globally unique across tenants.

### 10.2. CaffeineCacheManager Bounded by Weight

You can configure a cache dedicated to storing byte payloads of varying sizes:

~~~java
CaffeineCacheManager manager = new CaffeineCacheManager("binaryPayloads");
manager.setCaffeine(Caffeine.newBuilder()
    .maximumWeight(32L * 1024 * 1024)
    .weigher((Object key, Object value) -> {
        byte[] payload = (byte[]) value;
        return Math.max(1, payload.length + 128);
    })
    .expireAfterWrite(Duration.ofMinutes(10)));
~~~

**Important limitation of the example:** casting to `byte[]` is safe only if **every value routed through this cache** is genuinely a byte array; if null adapters, other value types, or `payload.length` near `int` limits are possible, check types and guard addition against overflow. In production, use `Cache<String, byte[]>` directly with a typed weigher or a dedicated cache configuration with explicit typing/validation. `maximumWeight` remains an **estimated weight**, not directly measured heap bytes.

### 10.3. RedisCacheManager and Redis Budgets

With Spring Data Redis, `RedisCacheManager` can configure TTL and key prefixes per cache group, whereas `maxmemory` and eviction policies are managed at the **Redis server/instance**, not created merely by `@Cacheable`:

~~~java
RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(10))
        .computePrefixWith(name -> "app:" + name + ":");

RedisCacheManager manager = RedisCacheManager
    .builder(redisConnectionFactory)
    .cacheDefaults(config)
    .build();
~~~

Separating namespaces aids observability and grouping, but **does not automatically create per-cache-name hard memory quotas** on a Redis instance. If one key group dominates memory, consider separating instances or storage tiers, capping payloads, or building an appropriate admission policy.

## 11. Capacity Bounds Are Not TTL, Invalidation, or Admission

Four concepts to keep separate:

| Mechanism | Reason an Entry Is No Longer Used | Example |
| --- | --- | --- |
| **Expiration** | Expired by time | `expireAfterWrite(5m)`, Redis `EX 300` |
| **Capacity eviction** | Cache lacks budget and must pick an entry to drop | Caffeine reaches `maximumWeight`, Redis hits `maxmemory` |
| **Invalidation** | Application knows data changed / is no longer valid | Deleting product key after database commits a price update |
| **Admission** | Deciding whether a newly loaded value **is worth keeping** | Refusing to retain a massive one-off read payload |

A key with a 30-minute TTL can still be evicted **after a few seconds** if memory is full. An unexpired key can still be invalidated when the source changes. Conversely, a cache may **refuse to keep** an oversized value even if the loader succeeded. Thus:

> **TTL is not a capacity guarantee; capacity bounds are not a freshness guarantee; admission does not replace correctness checks.**

Caffeine selects which entries to keep based on access patterns, not just total count. Do not assume every newly loaded value is guaranteed to stay cached until TTL ends.

## 12. Why Choosing Which Key to Evict Matters as Much as the Bound

Suppose two entries have roughly equal weight:

- `A` is read 1,000 times/minute; each miss takes 80 ms to query the source.
- `B` is read once per day; each miss takes 5 ms to query the source.

If forced to drop one entry, keeping `A` is usually far more beneficial. Therefore, **eviction policy choice** directly impacts performance.

### Core Approaches

- **LRU** (*Least Recently Used*): favors keeping recently used items; fits workloads with temporal locality. Scanning a large batch of keys can push out previously hot keys in some variants.
- **LFU** (*Least Frequently Used*): favors keeping frequently accessed items; fits stable hot sets, though frequency decay is needed to adapt to shifts.
- **Random**: minimal decision metadata, yet prone to dropping high-value keys.
- **Frequency-aware admission**: not every new value immediately displaces proven useful keys; Caffeine uses a modern policy informed by access history.

**No policy is optimal for every workload.** Under sequential scans across many one-off keys, keeping every arriving key causes churn. When hot sets shift quickly by campaign, policies must adapt. When value sizes vary widely, weigh **value per unit of memory** alongside recency/frequency.

### A Clear Limit: Small Entries vs. Large Entries

An 8 MiB report is read once per hour, while thousands of 2 KiB values are read every second. Even if the report takes significant CPU to recompute, retaining it can evict thousands of small values. Options include:

1. Excluding reports from the same cache as small hot entries.
2. Setting a maximum size cap for a **single value**.
3. Using separate caches by size class or access pattern.
4. Measuring **avoided recomputations × recomputation cost** per MiB to determine which group is worth keeping.

## 13. Cache Thrashing: When Bounds Make the System Costlier

**Thrashing** occurs when the useful working set exceeds capacity, causing requests to continually load and evict one another's entries.

~~~text
Capacity fits only 3 entries, yet each cycle accesses A B C D:

Read A -> miss -> store A
Read B -> miss -> store B
Read C -> miss -> store C
Read D -> miss -> evict one entry, store D
Read A -> may miss again because A was evicted
Read B -> may miss again ...
~~~

This is an intuitive sketch; exact results depend on the admission/eviction policy. Operational symptoms of thrashing:

- Hit rate drops while miss rate and eviction rate rise together.
- Origin QPS, database CPU, or external API calls spike abnormally.
- Many keys are reloaded much faster than expected TTL.
- The cache remains near full capacity yet **fails to prevent many source reads**.
- p95/p99 latency climbs, especially when multiple requests miss a hot key together.

Adding RAM helps if the working set only slightly exceeds the budget. However, if the root issue is unbounded **key cardinality**, huge payloads, or non-repetitive accesses, adding RAM only delays the incident. Optimize keys, partitioning, admission, and value structure before merely raising capacity.

## 14. Cache Stampedes When Hot Keys Are Evicted

Eviction does not just cost one hit. If a **hot key** is evicted and 500 requests read it right after, they can all miss simultaneously and hit the source—a form of **cache stampede** similar to TTL expiration.

One mitigation flow:

~~~mermaid
flowchart TD
    A[Read key request] --> B{Cache hit?}
    B -->|Yes| C[Return cached data]
    B -->|No| D{In-flight load exists for key?}
    D -->|Yes| E[Follow as waiter, await result]
    D -->|No| F[Register as leader and load source]
    F --> G{Value worth keeping and valid?}
    G -->|Yes| H[Write cache per capacity and TTL]
    G -->|No| I[Return result or appropriate error only]
    H --> J[Complete shared task]
    I --> J
    E --> J
~~~

Combined measures:

- **Per-key single-flight:** coalesce concurrent requests within a JVM or provider-supported scope.
- **Concurrency limits:** prevent thousands of distinct missing keys from exhausting source connections.
- **TTL jitter / controlled refresh:** avoid synchronized expirations.
- **Admission / oversize guards:** stop one-off or huge results from displacing the hot set.
- **Bounded negative caching:** avoid repeated queries for non-existent keys; cap TTL and key count so random ID requests cannot exhaust memory.

Across multiple instances, local single-flight **does not guarantee one cluster-wide load**; shared Redis does not solve this automatically either if applications issue plain `GET` then `SET`.

## 15. Multi-Instance Capacity and Multi-Tier Caching

A Caffeine cache with a 64 MiB weight budget running on **5 instances** does not mean the application consumes only 64 MiB overall:

~~~text
Instance 1: cache budget ~64 MiB weight
Instance 2: cache budget ~64 MiB weight
Instance 3: cache budget ~64 MiB weight
Instance 4: cache budget ~64 MiB weight
Instance 5: cache budget ~64 MiB weight

Total configured weight budget: 5 × 64 = 320 MiB weight.
Actual RAM footprint must still be measured per JVM.
~~~

If instances store the same working set, copies multiply. Yet local caches typically offer very low read latency and cut Redis calls; the trade-off is memory, independent warm-up, freshness, and cross-instance invalidation.

A two-tier architecture:

~~~text
Request -> Caffeine local (L1) -> Redis shared (L2) -> Database/API
~~~

**L1** can use a small weight limit for the hot set. **L2** holds a `maxmemory` budget and eviction policy for the cluster-wide key set. Measure L1 hits, L2 hits, and source misses separately; an L1 hit does not issue a Redis `GET`. When the source changes, invalidation must propagate across tiers; deleting only Redis can leave L1 serving stale copies until TTL.

Resource bounds must account for **total memory**, replication, peak load, heap/GC, Redis memory, and infrastructure budgets. You cannot sum `maximumWeight` and `maxmemory` and treat that as exact total RSS because accounting models differ.

## 16. Impact on Correctness and Freshness

Capacity eviction does **not** mean data has changed, and TTL expiration does **not** mean the database lacks a record. On any cache miss, the application must load from an authoritative source or apply a defined fallback.

When source data updates, the application must still:

1. Identify dependent cache keys (details, lists, reports).
2. Invalidate or update after the appropriate commit point.
3. Handle races between older loaders and update/invalidation operations to prevent stale repopulation.
4. Use TTL/versioning to bound staleness if business rules allow.

Never try to preserve hit rates by skipping invalidation. A small, accurate cache beats a large cache that keeps returning stale data at critical business steps.

## 17. Measuring to Choose Bounds and Know When to Adjust

A useful monitoring set for **each cache group**:

| Metric | Question Answered |
| --- | --- |
| `cache_entries` or `estimatedSize` | How many mappings currently exist? |
| Estimated retained bytes / weight | How much of the defined budget is the cache using? |
| Payload size p50/p95/p99 and max | Are outlier values consuming most of the memory? |
| Hit/miss rate by API / key group | Is the cache meaningfully reusing data? |
| Eviction count/rate and cause | How many entries are dropped due to capacity pressure? |
| Origin load count, source latency, DB QPS | Is eviction driving load back to the source? |
| p50/p95/p99 response latency | Are users benefiting or suffering more misses? |
| JVM heap/GC/RSS, Redis memory/RSS | Is there real memory pressure or fragmentation? |
| Cache write errors / Redis `OOM`, timeouts | Is the capacity policy breaking functionality or degrading APIs? |
| TTL expiration, invalidation rate | Distinguish expired, explicitly deleted, and evicted keys |
| Stale-read incidents | Ensure freshness/correctness is not traded away for hits |

With Caffeine, `recordStats()` exposes `cache.stats()` including hits, misses, and eviction counts. Supplement this with actual weight/heap measurement if bytes are the goal, since `estimatedSize()` only estimates **mapping count**, not memory. With Redis, sample `INFO memory`, `INFO stats`, and `MEMORY USAGE`; evaluate deltas over time, not just cumulative totals.

**Controlled experimentation:** change one bound (e.g., 32 MiB → 64 MiB weight) under the same traffic slice, measuring during warm-up and steady state; inspect hit rate, origin QPS, p95/p99, evictions, memory, and errors. If raising capacity no longer significantly lowers source load or latency, you may have reached diminishing returns. Never use cache keys or user IDs as metric labels due to cardinality explosion and data exposure risks.

## 18. Design Scenarios

### A. One 50 MiB Entry in a 1,000-Entry Cache

A cache holds 100 entries of 1 KiB and one 50 MiB value, configured with `maximumSize(1_000)`. The system still runs out of RAM. Why?

**Hint:** `maximumSize` bounds mapping count, not bytes. Try `maximumWeight` with a size-estimating weigher, cap single-value size, or separate large payloads.

### B. Weight of a Mutated List

`weigher` relies on `list.size()`. At write time the list has 10 elements; other code appends to **the same object** until it has 50,000 elements. Why does the cache still consider the entry lightweight?

**Hint:** Caffeine does not continuously re-weigh objects after every mutation. Use immutable values or defensive copies and replace the entry via `put` when data changes.

### C. Redis volatile-lru Policy with Many Keys Lacking TTL

Redis hits `maxmemory`, yet most keys have no expiration. Why can write errors occur even though an eviction policy is enabled on the server?

**Hint:** `volatile-lru` only considers keys with a TTL. Keys without TTL are ineligible under this policy; configure TTLs properly, reconsider the policy, or separate datasets.

### D. High Hit Rate but Frequent Stale Reads

Operations increased TTL and capacity, boosting hit rate from 80% to 98%. However, cached product prices regularly lag the database by 30 minutes. Should this be considered a success?

**Hint:** No. Goals include freshness and correctness. Measure data age, verify invalidation/refresh, and do not treat hit rate as the sole success metric.

### E. Five Instances Caching the Same Data

Each JVM uses Caffeine `maximumWeight(64 MiB)`. Can we report the cluster's total cache memory as exactly 64 MiB?

**Hint:** No. The total configured weight limit is roughly 5 × 64 MiB across the JVMs, while actual RAM bytes depend on the weight model and overhead. Measure each instance.

### F. Cache with Uneven Reload Costs

Entry A is read 100 times/minute and costs 80 ms on a miss; entry B is read once/day and costs 5 ms. When capacity is insufficient, which group should be prioritized?

**Hint:** Prioritize A based on avoided source work, while also factoring in per-entry weight/bytes and correctness. Do not select purely by cache insertion order.

## 19. Production Deployment Checklist

- [ ] Profiled key count, value size p50/p95/p99, and working set by business group.
- [ ] Chose **entry count** for relatively uniform values; **weight** when sizes vary; **memory limit** per Redis infrastructure.
- [ ] Understood that weight is not real bytes unless the weigher is measured and calibrated.
- [ ] Left headroom for heap/GC/allocator, buffers, replication, and peak load.
- [ ] Set a single-value size limit and a policy for high-cardinality keys.
- [ ] Selected eviction policy from hot/cold ratios and access patterns, not habit.
- [ ] Did not confuse eviction with TTL and invalidation.
- [ ] Protected sources with single-flight, timeouts, and concurrency limits during mass misses.
- [ ] Scoped cache keys accurately by tenant, permissions, and all parameters affecting output.
- [ ] Summed local limits across instances; coordinated both L1 and L2 if multi-tier.
- [ ] Tested oversize entries, Redis memory pressure, cache write failures, and fallbacks.
- [ ] Measured hit/miss, eviction, origin load, memory, p95/p99, and freshness before/after.

## Summary

**Entry-count bounds** budget by number of entries—simple, yet offering no protection against oversized values. **Memory capacity bounds** budget by system byte accounting, such as Redis `maxmemory`, requiring real overhead and headroom calculations. **Weighted bounds** like Caffeine `maximumWeight` let applications convert each entry's size or consumption into a unified unit, though they do not measure exact heap directly. Choosing a bound type must rest on **size distribution, useful key count, reuse level, and recomputation cost**, combined with TTL, eviction policy, invalidation, single-flight, and multi-instance architecture. A good cache is not the one holding the most entries, but the one that **within its capacity budget avoids the most source work, maintains good latency, and returns accurate, sufficiently fresh data**.
