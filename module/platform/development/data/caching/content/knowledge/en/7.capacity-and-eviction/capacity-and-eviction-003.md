# Least Recently Used (LRU) Eviction Policy

## 1. Why Does a Cache Need the LRU Policy?

In the **Capacity and Eviction** chapter of the **DATA_CACHING** module, the goal is to design caches that reduce latency and data source load while keeping correctness, freshness, and capacity under control. Once we can store read results in Caffeine or Redis, the next question is: **when there is not enough room for new data, which entry should the cache keep and which should it remove?**

Suppose `GET /products/{id}/summary` is called 2,000 times per second. There are millions of products, yet most requests target a subset of products recently viewed by users. Not every product can fit in each JVM's RAM. Random removal might accidentally delete a product being accessed continuously. **Least Recently Used (LRU)** uses access recency to choose which entry to evict: when the cache needs space, it prioritizes evicting **the entry unused for the longest time**.

LRU rests on a useful assumption: *an item accessed recently tends to be accessed again in the near future* (temporal locality). This is a workload assumption, not a law. An application scanning millions of keys sequentially once can cause LRU to perform poorly.

After this lesson, learners should be able to:

- Interpret hits, misses, and usage order accurately under LRU; manually trace which entry is evicted.
- Understand how to implement LRU with a hash map and a doubly linked list, along with time/memory costs.
- Distinguish **capacity eviction** from **TTL/expiration** and change-driven **invalidation**.
- Recognize that theoretical LRU is not synonymous with every eviction policy in Caffeine and Redis.
- Choose cache bounds and measure effectiveness via hit rate, p95/p99, DB QPS, memory, and realistic load tests.

## 2. How Does LRU Work?

An LRU cache has a defined **capacity**, such as at most three keys. Whenever:

1. **Key read hits:** return the value and mark the key as *most recently used*.
2. **Key read misses:** data must be loaded from the source; if cached, the new entry becomes *most recently used*.
3. **Existing key written/updated:** in a common LRU implementation, the key moves to the *most recently used* position.
4. **New key written when cache is full:** evict the **least recently used** key, then insert the new key.

Visualize the order from **LRU** (left, unused longest) to **MRU** (right, most recently used):

~~~text
Capacity = 3
Initial:             [ ]
put(A):              [ A ]
put(B):              [ A, B ]
put(C):              [ A, B, C ]
get(A) => hit:       [ B, C, A ]
put(D) => evict B:   [ C, A, D ]
get(C) => hit:       [ A, D, C ]
put(E) => evict A:   [ D, C, E ]
~~~

| Operation | Hit/Miss | LRU → MRU Order After Operation | Evicted Entry |
| --- | --- | --- | --- |
| `put(A)` | New write | A | None |
| `put(B)` | New write | A, B | None |
| `put(C)` | New write | A, B, C | None |
| `get(A)` | Hit | B, C, A | None |
| `put(D)` | New write, cache full | C, A, D | B |
| `get(C)` | Hit | A, D, C | None |
| `put(E)` | New write, cache full | D, C, E | A |

A common misconception: LRU **does not pick the earliest inserted element**; it picks the element *unused for the longest time*. Above, A was inserted before B but was read again, so B was evicted when D arrived. A policy relying solely on initial insertion order is called FIFO (First In, First Out).

A **miss** does not always lead to caching. Applications may skip caching errors, oversized data, sensitive data, rarely used results, or `null`. Admission rules (whether to admit a value) are distinct from eviction (which item to remove).

### LRU Measures Recency, Not Access Count

A key read 1,000 times in the past yet idle for a long time can be evicted ahead of a key read just once recently. **LFU (Least Frequently Used)** values frequency; hybrid variants combining recency and frequency often work better for workloads with long-lived hot keys.

If you do not know which data will be requested next, LRU is a simple, explainable baseline, though it should be verified against request traces and live metrics.

## 3. Data Structures for O(1) LRU

A "standard" LRU typically combines two structures:

- **Hash map:** maps key to node in expected `O(1)` time.
- **Doubly linked list:** places newly used nodes at the MRU end; the node at the other end is LRU. Given a node pointer, detaching and moving it to the front takes `O(1)`.

~~~mermaid
flowchart LR
    H[Hash map: key → node] --> N2[Node B]
    L[LRU head] <--> N1[Node A]
    N1 <--> N2
    N2 <--> N3[Node C]
    N3 <--> M[MRU tail]
~~~

The diagram shows **logical ordering**, not a mandatory layout. Implementations may put MRU at the list head and LRU at the tail; consistent updates are what matter.

On `get(B)`, the algorithm locates node B via the hash map, unlinks B from its current position, and moves it to the MRU end. When adding D while full, it simply takes the LRU node at the designated end, removes it from the list, and deletes its key from the hash map.

| Operation | Expected Time | Notes |
| --- | --- | --- |
| Lookup `get(key)` | `O(1)` | Hash map, then update order |
| `put(key, value)` | `O(1)` | May need to evict LRU node |
| Delete a key | `O(1)` | With node looked up via hash map |
| Find eviction victim | `O(1)` | From the LRU end of the list |
| Memory | `O(C)` | C is max entries; plus map and node overhead |

This is the **expected complexity** of an idealized implementation. Hash collisions, thread contention, object allocations, and GC can make real latency diverge from textbook `O(1)`. Exact LRU also updates metadata on every read, creating contention under high concurrency.

### Implementing a Small LRU with `LinkedHashMap`

Java provides `LinkedHashMap` with `accessOrder = true`. It maintains access-based ordering and allows removing the eldest entry via `removeEldestEntry`. This is a clean educational example for testing LRU behavior:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

public final class LruMap<K, V> {
    private final Map<K, V> entries;

    public LruMap(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }

        entries = new LinkedHashMap<K, V>(16, 0.75f, true) {
            @Override
            protected boolean removeEldestEntry(Map.Entry<K, V> eldest) {
                return size() > capacity;
            }
        };
    }

    public synchronized V get(K key) {
        return entries.get(key);
    }

    public synchronized void put(K key, V value) {
        entries.put(key, value);
    }

    public synchronized int size() {
        return entries.size();
    }
}
~~~

~~~java
LruMap<String, Integer> cache = new LruMap<>(3);

cache.put("A", 10);
cache.put("B", 20);
cache.put("C", 30);
cache.get("A");          // A becomes MRU
cache.put("D", 40);      // B is evicted

System.out.println(cache.get("B")); // null (miss)
System.out.println(cache.get("A")); // 10 (hit)
~~~

Limitations of the example:

- `synchronized` protects an `LruMap` from unsafe concurrent access, yet all reads/writes contend on a single lock and can bottleneck under heavy load. It does not coalesce source loads across concurrent misses.
- `LinkedHashMap` lacks built-in TTL, weighting, statistics, stampede protection, or cross-JVM distribution. Returning `null` from `get` does not distinguish an absent key from a stored null value; the example avoids storing nulls.
- `capacity` bounds **entry count**, not RAM bytes. A 10 MB payload entry and a 100-byte entry count identically.
- This is a model for learning the algorithm, not advice to hand-roll a production cache. For Spring/Java applications, evaluate battle-tested libraries handling concurrency and resource limits such as Caffeine.

## 4. Eviction Differs from Expiration and Invalidation

All three mechanisms can cause the next read to miss, yet their **causes and purposes differ**.

| Mechanism | When Does It Happen? | Purpose | Example |
| --- | --- | --- | --- |
| **Eviction (LRU)** | Cache needs to free capacity | Resource control, retaining recent entries | Adding D to a 3-entry cache evicts B |
| **Expiration (TTL)** | Entry exceeds policy lifetime | Bounding data age or copy retention | Product name older than 5 minutes since write |
| **Invalidation** | Application knows data changed | Stop using stale values after updates | Committing product edit and deleting key |

**LRU does not determine whether data is right or wrong.** A recently read entry holding stale data can still be MRU and remain in cache. Hence, systems typically combine capacity limits with TTL and invalidation.

A common point of confusion in Caffeine:

- `expireAfterWrite` measures age from write/replacement time. Hit reads **do not extend the record's lifetime**.
- `expireAfterAccess` measures age from the latest read/write. Continuously read keys can stay alive indefinitely unless another age bound exists.
- Recency-based LRU decides **which item to push out when space is needed**; it does not mean automatic expiration after a fixed duration.

For data with freshness requirements, relying solely on `expireAfterAccess` with LRU can let hot keys retain stale versions far too long. Define a staleness window, pick an appropriate TTL, and emit invalidations after successful source updates.

In Redis, a normal `GET` updates recency metadata for LRU policies but **does not automatically extend the key's TTL**. This is a notable difference from access-based expiration in JVM caches.

## 5. LRU in Practice with Caffeine and Spring Cache

### 5.1. Do Not Equate Caffeine with Pure LRU

Caffeine is a high-performance JVM in-memory cache. When configured with `maximumSize`, **Caffeine's capacity eviction policy is not an exact LRU queue**. Caffeine uses a smart selection policy combining both recency history and access frequency (commonly described as Window TinyLFU) to protect items likely to be reused.

That means:

- `maximumSize(10_000)` defines an entry-count budget; it **does not guarantee "the longest-unused key will definitely be evicted next"**.
- Do not write tests asserting Caffeine must evict specifically B in the A–B–C LRU example; use `LruMap` above for exact-LRU algorithm tests.
- With Caffeine, verify bounds, hits/misses, evictions, TTL behavior, and effectiveness under real workloads. Modern policies can achieve better hit rates than basic LRU.

### 5.2. Configuring Capacity Limits

Example Spring Boot configuration for caching product summaries:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-cache")
    implementation("com.github.benmanes.caffeine:caffeine")
}
~~~

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class ProductCacheConfig {

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productSummary");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofMinutes(5))
            .recordStats());

        return manager;
    }
}
~~~

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productSummary",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductSummary getSummary(String tenantId, long productId) {
        return repository.findSummary(tenantId, productId);
    }
}
~~~

Add imports for the service, repository interface, and `ProductSummary` type in a real project. `key` includes the tenant from an authenticated context plus the ID to avoid cross-tenant data mixing. `@Cacheable` caching behavior requires calls through a Spring bean/proxy; internal calls on the same object can bypass the interceptor.

Experiment: call popular keys repeatedly mixed with many rarely used keys, measure `hitRate`, `missCount`, and `evictionCount`; observe the effect of changing `maximumSize` from 1,000 to 10,000 and 50,000. Do not conclude the largest configuration is best before measuring heap, GC, and DB load.

### 5.3. When Entry Sizes Vary Greatly

`maximumSize` bounds **count**, not memory footprint. If a cache stores both summaries of a few hundred bytes and reports of several MB, an entry-count budget easily skews.

Caffeine also supports `maximumWeight` with `Weigher` to assign per-entry weights and cap total weight. Weights can be byte estimates or business costs. However:

- `maximumSize` and `maximumWeight` are mutually exclusive bounding methods on a single builder; do not combine them.
- Weight is calculated when an entry is created/updated; do not mutate cached payloads and assume weight updates automatically.
- Weights and actual Java bytes are not identical: object overhead, references, hash tables, and GC must still be measured.

Start with an entry budget if values are similarly sized; choose weights when variance is large enough to affect resources.

## 6. LRU in Redis: Approximate Algorithms and Scope of Impact

Redis can act as a shared cache across multiple Spring instances. When memory is bounded by `maxmemory`, Redis offers key eviction policies. Two LRU-related settings:

| Policy | Eligible Keys for Removal | When to Consider |
| --- | --- | --- |
| `allkeys-lru` | All keys | Redis is dedicated to evictable cache data |
| `volatile-lru` | Only keys with expiration/TTL | Want eviction only within TTL keys, understanding the risk of lacking eligible keys |
| `allkeys-lfu` | All keys, based on estimated access frequency | Workloads with durable hot keys |
| `noeviction` | Does not proactively evict keys to free memory | Data must not be lost to eviction; memory-allocating writes may fail at the limit |

Example in `redis.conf` for a **test environment**:

~~~conf
maxmemory 256mb
maxmemory-policy allkeys-lru
maxmemory-samples 10
~~~

`maxmemory` is the Redis memory budget used to trigger eviction; in operation, leave **headroom** for overhead, buffers, replication/AOF, and spikes. `maxmemory-samples` adjusts how many keys are sampled when picking victims; raising samples brings selection closer to exact LRU at higher CPU cost.

**Redis does not implement exact LRU with a full list across all keys.** `allkeys-lru` and `volatile-lru` use **sampling-based approximate LRU** to avoid tracking every access globally. Hence, do not predict with certainty that Redis will evict the single longest-unused key across the entire keyspace.

Three important caveats:

1. Eviction policies operate at the **Redis instance scope**, not per namespace like `productSummary::` or per application. If multiple data groups share Redis, `allkeys-lru` can evict another group's keys. Separate cache workloads from durable data or enforce clear boundaries.
2. `volatile-lru` only considers keys with TTL. If non-TTL keys occupy nearly all RAM, Redis may fail to find enough eligible victims and memory-allocating writes may fail.
3. TTL/expiration remains independent of eviction: a recently read key can still expire; an unexpired key can still be evicted under memory pressure. If Redis fails or loses keys, applications need a source-reload path with proper load limits.

Inspect state via Redis CLI:

~~~text
INFO stats
INFO memory
CONFIG GET maxmemory maxmemory-policy maxmemory-samples
~~~

Metrics to watch include `keyspace_hits`, `keyspace_misses`, `evicted_keys`, `expired_keys`, and `used_memory`. These counters are typically **cumulative at the Redis instance level**; measure deltas over intervals rather than interpreting them directly as metrics for one application cache.

In Spring Cache, `RedisCacheManager` handles Redis reads/writes and TTL; choosing `allkeys-lru` sits in **Redis configuration**, not as an attribute on `@Cacheable`. With Caffeine L1 + Redis L2, each tier has its own budget and eviction policy.

## 7. Choosing Capacity Based on Working Set and Memory Budget

The **working set** is the set of keys genuinely accessed repeatedly within a meaningful window, such as the last 15 minutes. A well-sized cache retains frequently reused keys without needing to hold the entire source dataset.

Suppose an application has 200,000 products, yet over 15 minutes only 12,000 IDs are read repeatedly. A 10,000-entry limit might absorb most accesses if the hot-key distribution is sufficiently skewed. Still, hit rate cannot be predicted solely from 12,000: inspect **frequency distribution, access order, value size, and key variants**.

### 7.1. Initial Memory Estimation

Example of 15,000 entries averaging 1.5 KiB for stored key + value:

~~~text
15,000 × 1.5 KiB = 22,500 KiB ≈ 22 MiB raw data
~~~

This is only estimated payload. Actual memory can be higher due to cache metadata, object headers, references, allocators, hash structures, fragmentation, and GC. Across three instances, each has its own Caffeine cache: total RAM across copies can approach three times the per-instance budget; traffic routing across instances also affects how much duplicates.

For Redis, factor in key/value overhead, data structures, expiration metadata, fragmentation, and buffers. Never set `maxmemory` equal to total available physical RAM without headroom for the process and infrastructure.

### 7.2. Balancing Hit Rate and Cost

| Cache Capacity | Possible Impact | What to Measure |
| --- | --- | --- |
| Too small | Hot keys evicted constantly, misses rise, DB takes load | Misses, evictions, DB QPS, p95/p99 |
| Fits working set | Hit rate rises, reasonable memory cost | Latency and memory under steady load |
| Very large | Minimal hit rate gain, higher heap/GC or Redis RAM | Marginal benefit of each capacity tier |
| Unbounded | Risk of OOM, swapping, or system pressure | Do not choose as a production configuration |

Practical selection: measure the same workload across multiple capacities, plot **hit rate / DB QPS / p95 against memory**, and locate the point where adding capacity yields negligible gains. A 95% hit rate is not necessarily good if the remaining 5% misses fall on the costliest requests and degrade p99.

In multi-tenant setups, a high-traffic tenant can push smaller tenants' data out of cache. If fairness is required, consider separating namespaces/caches with dedicated limits, per-tenant quotas, or admission policies; shared LRU does not enforce fairness automatically.

## 8. Common Failure Modes of LRU

### 8.1. One-Time Scans Polluting the Cache (Scan Pollution)

A hot set `{A, B, C}` is read continuously in a 3-entry cache. Now the system scans `X1, X2, X3, X4`, using each key only once. Standard LRU admits the new keys and sequentially pushes A, B, C out. When requests return to the hot set, all of them miss.

~~~text
Initial hot set:     [ A, B, C ]
Scan X1, X2, X3:     [ X1, X2, X3 ]
Return to A, B, C:   must reload from source
~~~

Possible remedies include **not caching one-time scan data**, using an admission policy favoring keys likely to be re-accessed, or using frequency-aware eviction like Window TinyLFU/LFU. Caffeine is generally better suited than a rigid hand-rolled LRU for such workloads.

### 8.2. Cache Thrashing When the Working Set Exceeds Capacity

If requests cycle through 1,001 keys against a 1,000-entry LRU cache in an unfavorable sequential order, nearly every request can miss: the just-evicted key is requested next. This is thrashing.

The fix is not merely "add one more entry": inspect key distribution, cache partitioning, tenant contention, actual caching value, and proper resource limits.

### 8.3. One Huge Key Displacing Many Small Entries

When bounded purely by entry count, a 20 MB value is treated the same as a 200-byte value. The cache can hit heap limits even at low entry counts. Cap maximum payload size, consider weighting, and avoid caching oversized or low-reuse responses.

### 8.4. Eviction Amplifying Stampedes

When a hot key is evicted or hits TTL, hundreds of concurrent requests can miss together and hit the DB (**cache stampede**). LRU does not solve this.

Measure per-key source loads and consider single-flight within a JVM, concurrency limits, TTL jitter, or distributed coordination where truly needed. `@Cacheable(sync = true)` synchronizes value loading depending on the cache provider, **does not synchronize across multiple JVMs**, and cannot be combined with `unless` on the same annotation.

### 8.5. Using LRU to Mask Stale Data Bugs

LRU retains recently read values **even after the source has changed**. Invalidation must follow business update events, and TTL must match freshness requirements. Across multiple instances, deleting Redis L2 does not automatically clear every Caffeine L1. Use multi-instance invalidation strategies, fallback TTLs, or revisions according to allowable staleness.

## 9. Comparing LRU with Other Policies

| Policy | Selection Basis | Strengths | Notable Limitations |
| --- | --- | --- | --- |
| **LRU** | Most recent access | Easy to understand, fits temporal locality | Vulnerable to scan pollution and thrashing |
| **FIFO** | Insertion time | Simple | Does not protect recently reused items |
| **LFU** | Access count, usually with aging | Retains long-term hot keys | Can adapt slowly when hot sets shift |
| **Random** | Random pick from eligible set | Low metadata, simple implementation | Does not exploit recency/frequency |
| **Window TinyLFU** | Combines recency window and frequency sketches for admission/eviction | Typically scan-resistant, fits diverse workloads | Harder to predict the exact key evicted next |

**No single policy is best for all workloads.** If reads follow time sequences with strong locality, LRU may suffice. For request streams mixing durable hot keys with large numbers of one-off keys, frequency-aware admission can help. Form a hypothesis, then measure.

## 10. Measuring LRU and Its Operational Impact

### 10.1. Essential Metrics

| Group | Metric | How to Interpret |
| --- | --- | --- |
| Cache serviceability | `hits`, `misses`, hit rate | Is the cache avoiding source reads? |
| Eviction | Eviction count and growth rate | Is it constantly dropping keys under steady load? |
| Expiration | Expired key count | Separate expiry misses from capacity misses |
| Capacity | Entry count/weight, heap, Redis used memory | Are we near budget, or are values oversized? |
| Latency | API p50/p95/p99; cache hit/miss latency | Are users actually seeing faster responses? |
| Source load | DB reads/sec, query p95, connection pool | Are evictions pushing pressure onto the DB? |
| Correctness | Stale reads, key-sharing bugs, post-update results | Is the cache upholding the data contract? |

Simple formulas:

~~~text
hit_rate = hits / (hits + misses)

miss_rate = misses / (hits + misses)

database_reads_from_misses ≈ requests × miss_rate
~~~

The final approximation **holds only** if every miss causes exactly one source read; reality includes multi-tier caches, negative caching, batch loading, single-flight, background refresh, and uncached requests. Measure actual DB QPS instead of treating the formula as an authoritative result.

In Redis, compute hit rate using **counter deltas** over a measurement interval:

~~~text
interval_hit_rate =
    Δkeyspace_hits / (Δkeyspace_hits + Δkeyspace_misses)
~~~

If Redis serves multiple applications, this is the **instance-wide** hit rate; to analyze a single feature, also measure at the application layer. With Caffeine `recordStats()`, inspect hit/miss/eviction counts on the cache, or export metrics to Micrometer/Actuator in Spring if monitoring is configured.

### 10.2. Verification Experiment Scenario

Hold a fixed workload: 100,000 possible keys, 80% of requests hitting 10% popular keys and 20% spread across the rest; read-heavy; fixed request count and concurrency. This is a **hypothetical practice load**, not representative of every system.

Run these cases:

1. **No cache:** measure baseline p50/p95/p99 and DB QPS.
2. **Reference LRU:** use `LruMap` or single-threaded simulation at capacities 100, 1,000, 10,000; inspect hits/misses and eviction order.
3. **Caffeine:** keep the same key set and corresponding capacities; measure performance and hit ratio of its actual policy. Do not expect Caffeine to evict the exact same keys as reference LRU.
4. **Redis:** run with `allkeys-lru` in a dedicated test Redis; set a memory limit with headroom and measure keyspace hits/misses, evicted keys, used memory, and network latency.
5. **Workload shift:** inject a scan of 30,000 single-read keys; measure scan pollution severity and hit rate recovery time.
6. **Failure test:** force a hot key eviction and send concurrent requests; check DB QPS and duplicate loads. Then update source data to verify invalidation/TTL still hold.

Suggested results table:

| Configuration | Capacity/Memory | Hit Rate | Evictions/s | API p95 | DB reads/s | Memory Used |
| --- | --- | --- | --- | --- | --- | --- |
| No cache | N/A | 0% | 0 | Measure | Measure | Measure |
| Small Caffeine | 1,000 entries | Measure | Measure | Measure | Measure | Measure |
| Medium Caffeine | 10,000 entries | Measure | Measure | Measure | Measure | Measure |
| Redis LRU | 256 MiB (example) | Measure | Measure | Measure | Measure | Measure |

**Criteria:** evaluate over identical run windows and request sets; observe both cold start and warmed steady state. Capture p95/p99 and DB QPS to ensure higher hit rates do not accompany abnormal memory, GC, or source errors.

## 11. Self-Check Exercises and Final Lab

### Exercise 1 — Tracing LRU by Hand

A cache has capacity 4. Execute sequentially:

~~~text
put(A), put(B), put(C), put(D),
get(B), get(A), put(E), get(C), put(F)
~~~

Before checking the answer, write down the LRU → MRU order after each operation and predict the two evicted items.

**Explained Answer:**

~~~text
After put A, B, C, D: [A, B, C, D]
After get(B):         [A, C, D, B]
After get(A):         [C, D, B, A]
After put(E):         [D, B, A, E]    evict C
After get(C):         [D, B, A, E]    miss, not reloaded
After put(F):         [B, A, E, F]    evict D
~~~

Note: `get(C)` here is simply a missed lookup and **does not automatically reload C**. If the application uses cache-aside and reloads C from the DB into cache, subsequent ordering and evictions change. When simulating LRU, always state miss behavior explicitly.

### Exercise 2 — Algorithm Analysis

Write tests for `LruMap` with capacity 3:

- Re-read A to protect it before inserting D; verify B is evicted.
- Update existing B in cache and observe B become MRU.
- Increase keys to 10 while asserting `size() <= 3` after every operation.
- Run across multiple threads to observe `synchronized` protecting data integrity while creating contention; do not treat these results as a Caffeine benchmark.

### Exercise 3 — Choosing a Policy for a Real Service

Suppose a product API runs on three JVMs, each allowed at most 128 MiB for cache; data changes daily, though a few products update multiple times per hour. Design:

1. Keys containing product identifier and tenant if tenant-partitioned; do not put the entire request into the key.
2. Entry or weight limits calibrated to actual value sizes, leaving headroom for heap and GC.
3. TTL or invalidation matching freshness requirements for names/categories; state boundaries for prices/inventory.
4. Metrics plan for hits/misses/evictions, DB QPS, p95/p99; hypothesis on whether LRU suffices or frequency-aware admission is needed.
5. Scenarios for large one-time scans, hot-key stampedes, and single-JVM restarts.

Multi-tier caching is not mandatory. Add Redis only when cross-instance sharing, measured latency, and operational cost demonstrate clear benefit. If combining Caffeine L1 and Redis L2, manage eviction, TTL, and invalidation for **each tier**, without assuming deletion in one tier automatically clears the other.

## 12. Key Takeaways

- **LRU evicts the item unused for the longest time**, not necessarily the earliest inserted item or the lowest all-time access count.
- Standard LRU can be implemented with a **hash map + doubly linked list** for expected `O(1)` `get/put/evict`; `LinkedHashMap(accessOrder=true)` illustrates this in Java.
- **Eviction controls capacity**; **TTL controls data age**; **invalidation reacts to source data changes**. They complement one another.
- **Caffeine does not guarantee exact LRU** under `maximumSize`; Redis `allkeys-lru` is **approximate LRU**. Test behavior per provider.
- Capacity limits must be chosen from working set, entry size, and latency/DB QPS targets; LRU can degrade under scan pollution, thrashing, or stampedes.
- The ultimate goal of **DATA_CACHING** remains **reducing latency and data source load while preserving committed correctness, freshness, and memory budgets**. Select eviction policies from workloads and metrics, not algorithm names alone.
