# Combining Recency and Frequency

## 1. Why Must a Cache Decide Which Items to Keep?

In the **Capacity and Eviction** chapter of the **DATA_CACHING** module, the challenge is not merely setting a TTL per cache key, but choosing **which items are worth retaining when capacity is limited**. A recently accessed key might appear only once; a key accessed thousands of times yesterday might have zero users today. Relying on only one of these two signals easily causes the cache to retain the wrong data and increases source reads.

Two core signals:

- **Recency:** how recently was the key read or used?
- **Frequency:** how often was the key accessed within an observation window?

**Access recency is not data freshness.** A stale product snapshot could still have been read one millisecond ago. Conversely, a freshly loaded snapshot not yet queried again can have low recency. Recency/frequency guide **retention vs. eviction decisions**, while freshness/TTL/invalidation govern **content validity**.

Suppose cache memory holds at most three products:

- Product A was accessed continuously in the morning yet received no requests in the past few minutes.
- Product B just received one single request from a catalog-scanning bot.
- Product C has been queried steadily all day.

When D is requested, which item should leave? Dropping A for being idle may make sense if demand has shifted. Dropping C because B was just read risks losing a high-frequency item. **Combining recency and frequency protects keys genuinely likely to be reused**.

After this lesson, you can:

1. Read the pros and cons of **LRU, LFU, and hybrid mechanisms**, especially W-TinyLFU.
2. Distinguish **admission** (whether to admit a new item) from **eviction** (which item to remove).
3. Understand Caffeine's and Redis's eviction policies and the limits of the Spring Cache abstraction.
4. Choose entry-count or weighted capacity bounds, handling hot keys, sequential scans, and workload shifts.
5. Measure **hit ratio, byte hit ratio, miss cost, latency, memory, evictions, and source load** to tune caches.
6. Maintain clear boundaries between eviction, TTL, invalidation, stampede prevention, and business correctness.

## 2. Decision Map: Space Available, Admit New Item, or Evict?

Every cache read leads down one of these branches:

~~~mermaid
flowchart TD
    A["Request for key K"] --> B{"Does K have a<br/>valid copy?"}
    B -->|Yes| C["Cache hit: return value"]
    C --> D["Update access signals<br/>per policy"]
    B -->|No| E["Cache miss: load from source"]
    E --> F{"Should K be kept<br/>in cache?"}
    F -->|No| G["Return result without<br/>retaining K"]
    F -->|Yes| H{"Enough space?"}
    H -->|Yes| I["Insert K snapshot into cache"]
    H -->|No| J["Select victim to evict<br/>per eviction policy"]
    J --> I
~~~

This is a **conceptual diagram**. Providers implement admission and eviction differently: some insert the new entry first and evict another; others estimate benefit to decide whether to admit the new entry at all. Do not treat each arrow as a separate API call.

Three commonly confused mechanisms:

| Mechanism | Trigger Event | Primary Criterion | Consequence |
| --- | --- | --- | --- |
| **Expiration** | Entry passes TTL or time condition | Time elapsed since write/access per config | No longer a usable copy |
| **Eviction** | Cache must free capacity or enforce removal policy | Recency, frequency, size, candidate set, policy | Can remove **before TTL expires** |
| **Invalidation** | Source data is known to have changed, or copy must be revoked | Business events, versions, explicit evict calls | Stale copy must no longer be served |

If a cache loses a key to eviction, the next read may trigger a database query even though source data **has not changed**. If a key hits TTL, the cause is freshness policy; if invalidated, the cause is a business change. To optimize the right problem, metrics must distinguish where misses originate when the provider exposes that visibility.

## 3. LRU: Retaining Recently Used Items

**Least Recently Used (LRU)** prioritizes removing the entry with the oldest valid access time. Recency predicts **temporal locality**: what was just used may soon be used again.

Suppose a cache has three slots, all keys equal in size, starting empty:

~~~text
Access sequence:   A   B   C   A   D
After A:          [A]
After B:          [A, B]
After C:          [A, B, C]
After A:          [B, C, A]    # A is most recently used
After D:          [C, A, D]    # B is least recently used -> evicted
~~~

The bracketed order runs from **least recent** to **most recent**. LRU is simple, intuitive, and often strong when the working set exhibits temporal locality.

### 3.1. Strengths

- Adapts fairly quickly when users shift to a new key set.
- Requires no long-term per-key access counters in the theoretical model.
- Highly intuitive: items unused recently yield space first.

### 3.2. Weakness: Sequential Scans Flush the Working Set

Suppose a three-slot cache holds A, B, and C, all regularly queried in normal traffic. A sequential report reads D, E, F, and G—each key used **only once**:

~~~text
Before scan:      A B C
Scan D -> E -> F -> G
After LRU scan:   E F G    # illustrates pure LRU
~~~

When requests for A, B, and C return, all three miss despite high reuse value. This is **scan pollution**: a stream of low-reuse items fills the cache and flushes the hot set.

LRU can also evict a very popular item if it briefly sees no accesses during the latest window. Thus, recency alone falls short for systems mixing **hot keys** and **one-off keys**.

## 4. LFU: Protecting Frequently Used Items

**Least Frequently Used (LFU)** prioritizes removing items with low usage counts under the policy's counting scheme. Theoretical LFU keeps an integer counter per key.

Suppose memory holds A, B, and C with access history:

~~~text
Key:            A     B     C
Access count: 100     3     2

New key D was just read once.
~~~

Ideal LFU favors keeping A because it was read far more often, whereas LRU might drop A if newer requests touched B, C, and D more recently.

### 4.1. Strengths

- Retains items with strong proof of reuse.
- Can resist sequential scans of single-read keys.
- Fits skewed access distributions where a few keys drive most requests.

### 4.2. Weakness: Stale History Can Dominate the Present

Suppose A was queried 10,000 times last week, yet today that feature was retired. If counters grow forever without decaying or forgetting old history, A can keep beating every newly hot item. This is **history-induced cache pollution**.

A practical LFU policy considers:

- **Frequency decay / aging:** diminish the weight of accesses far in the past.
- **Measurement window:** counting the past hour differs from counting a key's entire lifetime.
- **Tie-breaking:** when frequencies tie, consider recency or another rule.
- **Metadata cost:** counters and tracking structures also consume memory/CPU.

"LFU" cannot be treated as one immutable algorithm across all libraries: Redis uses approximate frequency estimation with decay; Caffeine blends recency and frequency estimates within its own policy.

## 5. Pairing Recency and Frequency: Keeping Likely-Reused Items

### 5.1. Two Signals Complement Each Other

| Key State | Recency | Frequency | Common Interpretation |
| --- | --- | --- | --- |
| Just read once | High | Low | Could be a new key or a one-time scan |
| Read steadily throughout the day | High | High | Strong retention candidate |
| Once very hot, idle for a long time | Low | Historically high | Risk of obsolescence; needs aging |
| Rare and long unread | Low | Low | Easy eviction candidate |

Systems do not necessarily compute a linear score like `score = recency + frequency`. In practice, they use **multiple storage regions, admission policies, frequency estimators, and replacement rules** to balance both signals. A naive additive score would also need units, normalization, weights, and history age defined, so never attribute such a formula to Caffeine or Redis.

### 5.2. How Admission Differs from Eviction

Suppose a cache is full with A, B, and C—all repeatedly used keys. A new request queries D exactly once.

- **Eviction policy** decides which entry leaves if space is cleared for D.
- **Admission policy** decides whether D deserves to compete for space with existing items.

An eviction-only algorithm may admit D and immediately displace a hot key. Smart admission keeps proven useful data rather than giving space to a newcomer lacking reuse signals. Yet it must still grant new keys a chance to show hotness, or the cache gets permanently stuck with an old working set.

### 5.3. Caffeine's W-TinyLFU at a Conceptual Level

Caffeine combines recency and frequency in its size-bounded eviction mechanism, commonly described as **Window TinyLFU**:

~~~mermaid
flowchart LR
    R["Newly accessed key"] --> W["Window: favors recency"]
    W --> A{"Evaluate candidate<br/>via estimated frequency"}
    A -->|Worth keeping| M["Main space: segmented by recency"]
    A -->|Lower priority| X["Drop candidate per policy"]
    M --> E["Eviction when capacity limit requires"]
~~~

Conceptually:

1. **Window** gives new keys and sudden traffic shifts a chance, relying heavily on recency.
2. **Frequency estimator** tracks repeatedly used keys; compact counting structures and aging prevent holding ancient history forever.
3. **Main space** combines frequency-based admission with recency ordering among retained entries, keeping hot keys while staying adaptable.
4. When capacity is exceeded, the policy weighs the candidate against an incumbent to remove items less beneficial to the **recent workload**.

This is an educational model, not a diagram binding every internal detail, segment split, or operation order of every Caffeine release. With tiny caches or varied entry weights, exact outcomes cannot be deduced from the diagram alone.

**Key point:** Caffeine's size/weight-bounded cache uses a modern mechanism combining **recency + frequency**, and should not be simplistically labeled "standard LRU" or "pure LFU."

## 6. Four Access Patterns and Matching Policies

### Pattern A: Stable Hot Set

For example, 300 products drive 70% of requests alongside tens of thousands of rare products.

**Assessment:** frequency helps keep the 300 hot keys while recency helps promote emerging ones. Caffeine using W-TinyLFU for local L1 is typically a good candidate; Redis shared caches can evaluate LRU- or LFU-oriented policies against operational metrics.

### Pattern B: Paginated Catalog Scan

A nightly job reads 50,000 keys sequentially once each while the API needs to keep 1,000 popular keys.

**Assessment:** pure LRU suffers pollution. Frequency-aware admission, job isolation, or **skipping caching on the scan path** usually works better. Never assume every database read path belongs in the user-facing cache.

### Pattern C: Campaign-Driven Hot Set Shifts

Before 09:00, product A is hot; after 09:00, group B–Z surges suddenly.

**Assessment:** overly long historical frequency slows adaptation; recency and frequency aging help transition the working set. You can warm keys genuinely expected to turn hot, while controlling load, TTL, and excess key loads.

### Pattern D: Large Yet Rarely Used Values

A 5 MiB report entry sees one request per hour; thousands of small entries sharing that same byte total are used continuously.

**Assessment:** **entry-count** bounds let one large item consume excessive RAM. Apply weight policies, value size caps, separate caches, or avoid storing large reports locally. Smart eviction cannot compensate for the wrong capacity unit.

## 7. Do Not Optimize Hit Ratio While Ignoring Miss Cost

Two caches both achieving 90% hits can save vastly different amounts of resources.

| Key | Source Load Cost | Reads After Load | Benefit If Retained |
| --- | ---: | ---: | --- |
| A | 2 ms | 100 | Saves many small calls |
| B | 300 ms | 5 | Avoids very expensive queries |
| C | 10 ms | 1 | Low reuse benefit |

Keeping A and B instead of C can cut total source wait time even if C was accessed most recently. Yet most standard policies do not natively know **each miss's business cost**; that is something you measure and can use to split cache groups, precompute, or guide admission.

Additional metrics:

- **Request hit ratio:** `hits / (hits + misses)`, showing the share of requests avoiding the load path.
- **Byte hit ratio:** total bytes served from cache / total bytes requested under clearly defined conditions; helpful when sizes vary.
- **Miss penalty:** source latency and resource cost per miss (DB query, CPU, network, external API).
- **Saved source load:** actual source loads avoided over the same workload.
- **P95/p99 latency:** detects whether misses or cache thrashing cause latency tail spikes.

Never aggregate multi-tier hit ratios by simple addition. Suppose 80% of requests hit Caffeine; of the remaining 20%, 90% hit Redis. Then the **overall share of requests resolved by cache** is:

~~~text
L1 hit:             80% of all requests
L1 miss -> L2 hit:  20% × 90% = 18%
Reaches source:     20% × 10% = 2%
Two-tier hit total: 98% of requests
~~~

This calculation assumes every request strictly follows L1 → L2 → source without background refreshes, invalidations, or extra retries. Verify against real source QPS in production.

## 8. Capacity Is More Than Key Count

### 8.1. Footprint Model

A cache requires space for:

~~~text
Total memory ≈
  key data + value data
  + cache/allocator/collection metadata
  + replicas/serialization
  + slack, fragmentation, and runtime overhead
~~~

In **Caffeine**, keys/values are JVM heap objects (or structures referencing other objects); real bytes depend on object headers, alignment, nested graphs, and GC. In **Redis**, keys/values are serialized alongside metadata, allocator overhead, and internal structures; a 1 KiB JSON payload does not imply a 1 KiB footprint.

If each Java instance keeps the same 10,000 L1 keys, total local footprint scales with instance count. Shared network Redis L2 has a different footprint, yet still pays serialization, replication, and infrastructure costs.

### 8.2. Entry-Count vs. Weighted Bounds

| Bounding Style | Advantages | Risks |
| --- | --- | --- |
| **Maximum entry count** | Simple, easy to set, good for uniform values | A few huge values spike heap usage |
| **Maximum weight / size estimate** | Closer to resource cost when values vary | Weigher can be inaccurate or CPU-heavy; not an automatic heap meter |
| **Actual byte limit at store** | Useful for Redis server-level capacity | Must subtract overhead, fragmentation, persistence, replication, and headroom |
| **Separate caches by data class/tenant** | Keeps heavy workloads from starving critical groups | Increases configuration, quota balancing, and operational complexity |

**TTL and capacity solve two different problems:** TTL caps reuse time per policy; eviction frees space when needed. A value before TTL can still be evicted. An expired value may linger briefly before physical cleanup depending on provider; never use cleanup timing to assert freshness.

### 8.3. Weights Must Be Stable

If a `ProductSnapshot` contains a 100-element list when cached, and shared mutation appends 1,000 more elements, the weight recorded at `put` time **does not automatically update** for the mutated object. Even under entry-count bounds, mutable values risk serving corrupt data.

Use **immutable snapshots**, estimate weight on put/update, and replace the entire value on changes. Never treat cached values as shared mutable collections modified freely across threads.

## 9. Caffeine: Combining Recency and Frequency in JVM Caches

Caffeine supports high-performance local Java caching; when configured with capacity limits, its item selection policy leverages recency and frequency signals. It suits per-instance hot keys, though it **does not share contents across JVMs**.

### 9.1. Starting with an Entry-Count Limit

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(2))
    .recordStats()
    .build();

ProductSnapshot value = cache.get(
    "catalog:v3:tenant:42:product:123",
    key -> loadImmutableProductSnapshot(key)
);
~~~

`ProductSnapshot` and `loadImmutableProductSnapshot` are components provided by your application. The snippet illustrates caching **in-place-immutable** values; TTL and size parameters are merely starting points for testing.

- `maximumSize(20_000)` bounds cache size by approximate entry count; when evicting for size, Caffeine applies its built-in policy aimed at keeping useful entries.
- `expireAfterWrite` manages value validity duration; it does not turn Caffeine into plain LRU or LFU.
- `recordStats` captures hit, miss, load, and eviction stats; export them to your metrics system.
- `Cache.get(key, loader)` coordinates loading for the same key within one cache instance, though it does not stop multi-node stampedes.

Exact winners when two keys compete for space are **not a public "this key always wins" contract** for brittle unit tests; verify effectiveness under realistic workloads alongside invariants like resource caps, freshness, and correctness.

### 9.2. When Values Vary Widely in Size

~~~java
Cache<String, ProductSnapshot> weighted = Caffeine.newBuilder()
    .maximumWeight(64L * 1024 * 1024)
    .weigher((String key, ProductSnapshot snapshot) ->
        estimateEntryWeightBytes(key, snapshot))
    .expireAfterWrite(Duration.ofMinutes(2))
    .recordStats()
    .build();
~~~

Here `estimateEntryWeightBytes` must be an application function returning a **non-negative `int`** per the weigher contract, e.g., estimating bytes of the key plus serialized snapshot and metadata. Guard against integer overflow on very large values, choose conservative estimates, and test thoroughly. This is an **application-computed weight**, not an actual heap meter and not guaranteed to match JVM bytes.

Notes:

- `maximumSize` and `maximumWeight` are **mutually exclusive choices**; never configure both on the same cache.
- Weight is computed when an entry is created/updated; do not expect mutating a mutable value to auto-update weight.
- An entry whose weight exceeds cache capacity may not be retained; requests still need the source fallback.
- The weigher must be fast since it runs on the write path; serializing an entire object graph just to compute weight on every `put` can erase cache savings.

### 9.3. Reading Metrics Instead of "Gut-Feel Tuning"

~~~java
import com.github.benmanes.caffeine.cache.stats.CacheStats;

CacheStats stats = cache.stats();

double hitRate = stats.hitRate();
long misses = stats.missCount();
long evictions = stats.evictionCount();
long approximateEntries = cache.estimatedSize();
~~~

These are cumulative statistic snapshots. When comparing before/after or across time windows, compute **deltas** using identical sampling; a rising cumulative `evictionCount` does not by itself prove things are getting worse.

Caffeine can adapt size-management policies to the workload within configured limits; avoid forcing a mental model of a strict ordered LRU queue to predict specific victims. If you need to inspect certain policy states, check the APIs supported by your deployed library version and its documentation.

## 10. Redis: Selecting Server-Level Eviction Policies

Redis often serves as a shared cache across instances; once past `maxmemory`, behavior depends on the configured **`maxmemory-policy`**. Common policies:

| Policy | Eligible Keys for Eviction Review | Selection Principle |
| --- | --- | --- |
| `allkeys-lru` | All keys | Approximate LRU via sampling |
| `allkeys-lfu` | All keys | Frequency estimate with aging |
| `volatile-lru` | Only keys with expire | Approximate LRU among TTL keys |
| `volatile-lfu` | Only keys with expire | LFU estimate among TTL keys |
| `volatile-ttl` | Only keys with expire | Prioritizes keys with shorter remaining lifetime |
| `allkeys-random` | All keys | Random pick; ignores recency/frequency |
| `noeviction` | Evicts no keys to free space | Memory-allocating writes may return errors at limit |

Depending on Redis version, other variants may exist; verify your version and support before configuring. **Redis LRU/LFU are estimation methods**; never infer from policy names that they track exact global order or exact counts.

### 10.1. Choosing `allkeys-lru` vs. `allkeys-lfu`?

**Start evaluating `allkeys-lru`** when the working set shifts over time and recency predicts future demand well. **Evaluate `allkeys-lfu`** when traffic skews heavily toward a hot key set mixed with one-off pollution scans. Redis LFU uses approximate counters and time-based decay; parameters like `lfu-log-factor` and `lfu-decay-time` (when supported) tune responsiveness.

Never claim LFU always outperforms LRU. Rapidly shifting workloads, short-lived keys, multi-tenant data, or varied value sizes can flip outcomes. Compare strictly using **equivalent traces/workloads** alongside source QPS, tail latency, and real memory.

### 10.2. When to Pick `volatile-*`?

The `volatile-*` group only evaluates keys with expiration set. If most memory holds keys **without TTL**, this policy has few candidates to evict; lacking eligible keys, Redis can fail to free memory for new writes.

If Redis also stores critical data that must never be evicted, isolating data types by deployment/instance or using an appropriate store is safer than sharing one store and trusting TTL to guard invariants.

### 10.3. Observing Configuration and Usage

~~~redis
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
INFO memory
INFO stats
INFO keyspace
~~~

These are **read-only inspection** commands. They reveal limits, policies, memory usage, eviction counts, hit/miss stats, and key distribution per logical database. Exact field names depend on version and managed environment.

To test a new policy in production, roll out config changes via managed deployment tooling, test on canary first, and keep rollback ready; avoid reckless live tweaks on a Redis holding sessions, rate limits, or non-evictable state.

### 10.4. Redis Has Byte Limits, Yet One Giant Value Still Hurts

`maxmemory` tracks Redis memory under server accounting, distinct from JSON payload bytes. When sizing, leave headroom for the allocator, fragmentation, write spikes, replication, persistence, and architecture-specific overhead. Certain memory areas may be accounted for differently under eviction bounds; watch real telemetry instead of setting `maxmemory` equal to host RAM.

LRU/LFU policies pick by **key usage**, not load cost or bytes/value. Thus, a cache with highly uneven value sizes may still need app-level item size caps or dataset splitting.

## 11. Spring Cache: The Abstraction Does Not Replace Provider Policies

Spring Cache supplies annotations like `@Cacheable`, `@CachePut`, and `@CacheEvict`. Retention/eviction rules come from the actual **`CacheManager` and provider**.

Spring Boot example using Caffeine:

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class CachingConfiguration {
    @Bean
    CaffeineCacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productSummaries");
        manager.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(3))
                .recordStats()
        );
        return manager;
    }
}
~~~

Example service using the cache:

~~~java
@Service
class ProductQueryService {
    @Cacheable(
        cacheNames = "productSummaries",
        key = "'v3:tenant:' + #tenantId + ':product:' + #productId"
    )
    public ProductSnapshot summary(
        String tenantId, String productId
    ) {
        return repository.loadSummary(tenantId, productId);
    }
}
~~~

This is a conceptual example requiring `repository`, `ProductSnapshot`, imports, and app dependencies. With Caffeine, all Spring beans inside the **same JVM** using that cache manager share the local cache; other instances do not see those entries automatically.

Key reminders:

- `@Cacheable` skips the method body on cache hits via a Spring proxy; **it does not set TTL or LFU/LRU on the annotation itself**.
- `@CacheEvict` is explicit per-key/namespace invalidation, not capacity eviction.
- `@CachePut` writes a fresh value to cache; keep values as immutable snapshots to prevent accidental mutation.
- Calling an annotated method from **the same object** (self-invocation) normally bypasses the proxy and skips interception.
- If the provider is Redis, eviction policy lives on the Redis server; the Caffeine config above does not affect Redis.
- Placing two `CacheManager` beans side by side does not create an automatic Caffeine L1 → Redis L2 hierarchy. Multi-tier caching must be explicitly designed and tested.

## 12. Choosing Multi-Tier Policies Without Generating Extra Load

A common flow:

~~~text
Client → API → Caffeine L1 → Redis L2 → Database
~~~

Suggested role split:

| Tier | Primary Decision | Risk |
| --- | --- | --- |
| Per-instance Caffeine L1 | Retain instance-hot keys via recency/frequency policy within heap limits | Different JVMs hold different hot sets; memory duplicates |
| Shared Redis L2 | Hold cluster-wide working set; LRU/LFU and maxmemory | Mass eviction pushes misses to DB; giant keys crowd capacity |
| Database | Source of truth, builds snapshots, handles transactions | Miss bursts, slow queries, lock contention |

### Scenario: L1 Eviction Is Not Necessarily a Failure

A key evicted from L1 still hits Redis. The request pays one network round trip, **not a DB query**. If L1 hit ratio drops from 90% to 85% while Redis keeps the hot set and heap/GC improve, overall latency and resource usage can improve. Never inflate L1 endlessly chasing a 100% hit ratio.

### Scenario: L2 Eviction Can Push Full Load Onto the DB

If Redis evicts a hot key, multiple instances can miss L1 and then miss L2 simultaneously, triggering a **cache stampede**. Bound loader concurrency, use per-key single-flight within JVMs, and add cluster-level coordination where needed while monitoring source health, timeouts, and retry budgets.

### Scenario: Cross-Tier TTL

High recency keeps an entry in cache, **without making its content fresher**. If a Redis snapshot is already 115 seconds old against a 120-second hard deadline, Caffeine must not grant another 60-second TTL and serve it up to 175 seconds when the business allows only 120 seconds. Carry `freshUntil` or a revision/absolute deadline and cap L1 TTL by remaining valid lifetime.

**Three independent axes:** keep the right keys via recency/frequency policies, enforce age via TTL/invalidation, and guarantee correct content via key scoping and authoritative sources.

## 13. Multi-Tenant Challenge: One Group's Hot Keys Can Crowd Out Others

Suppose a shared Redis serves tenant A (90% of traffic) and tenant B (10%). A store-wide frequency policy may favor many of A's entries due to sheer volume, causing B to miss repeatedly. That may align with **maximizing total hits**, yet violate SLOs or contractual resource isolation for tenant B.

Options to consider:

1. Measure hits/misses, bytes, and DB QPS **per tenant group** using cardinality-controlled metrics without sensitive labels.
2. Define the optimization target: **total hit ratio**, **per-tenant p99**, **infrastructure cost**, or a minimum fairness floor.
3. Partition caches by data type, instance, or managed namespace with capacity budgets/quotas where needed.
4. Cap oversized values, non-reused long-tail keys, and scan jobs affecting shared caches.
5. Never trade cross-tenant data leakage for higher hit ratio: keys must isolate private data accurately.

Adding a tenant prefix to keys **does not create a capacity quota for that tenant**. Redis eviction evaluates the whole deployment per configured policy; true capacity isolation requires a management layer or separate storage.

## 14. Measuring Recency/Frequency Hybrids on Live Workloads

### 14.1. Metrics to Track

| Metric | Meaning | Careful Interpretation |
| --- | --- | --- |
| `hitRate`, `missCount` per cache | Level of reuse | Compare across equal traffic and intervals; never read cumulative totals as rates |
| `evictionCount`, eviction weight | How many entries leave for capacity | Rising evictions can be normal under heavy load; inspect impact on misses/DB |
| Expiration / invalidation events | Keys leaving for freshness or business changes | Do not blame every miss on "bad LRU policy" |
| Redis `used_memory`, `maxmemory`, allocator fragmentation | Capacity pressure | Key/value overhead and headroom can exceed payload |
| JVM heap, GC pauses, cache estimated size | Local cache cost | Never raise `maximumSize` solely on hit ratio |
| Lookup/API p50/p95/p99 | Actual user experience | Miss tail latency can spike when caches fill |
| DB QPS, CPU, and read latency | Downstream source load | Usually matters more than a single hit percentage |
| Byte hit ratio and value size distribution | Large-entry impact | High count hit ratio can yield low byte savings, or vice versa |
| Top keys, repeat reads, scan rate | Recency/frequency traits | Sample/aggregate carefully; never log personal data |
| Staleness / revision mismatch | Data correctness | Eviction policies never replace freshness |

### 14.2. Policy Comparison Experiment

For Redis, to compare `allkeys-lru` vs. `allkeys-lfu` in a test or canary environment:

1. Hold memory limit, TTL, key/value schemas, dataset, and loading paths identical.
2. Replay the same scrubbed **access trace** or run equivalent traffic including peak hours.
3. Record **cold/warm** phases separately, evaluating steady state after warmup rather than initial ticks alone.
4. Include hot sets, one-off scans, hourly hot-set shifts, and mixed large/small values in the trace.
5. Compare p95/p99, DB QPS, hit/byte hit, evictions, memory, errors, and correctness.
6. Verify a new policy beats **overall objectives**; roll back if latency or fairness degrades.

**Why use realistic traces?** LRU may win when hot sets shift rapidly, LFU may win under frequent one-pass scans, while mixed workloads also depend on bytes/value, TTL, and cache warming. Never pick solely from generic pro/con tables while ignoring actual traffic.

### 14.3. A Signal of Cache Thrashing

If every request A → B → C → D misses because the cache holds only three entries, repeating the loop **evicts the very items needed next**. Under pure LRU:

~~~text
Capacity = 3
Trace = A B C D A B C D A B C D ...
After the first round, subsequent accesses keep missing.
~~~

Raising capacity to four entries helps dramatically if four keys repeat steadily. Yet if the live trace contains millions of single-use keys, doubling capacity merely wastes RAM. Analyze working set size, reuse distance, value sizes, and read distribution before scaling up.

## 15. Misconceptions When Interpreting Recency and Frequency

| Misconception | Accurate Explanation |
| --- | --- |
| “LRU always evicts the least valuable key” | A key unread recently may still have been very hot and about to be reused |
| “LFU is always optimal because it knows access counts” | Past frequency may no longer reflect current demand; needs aging and workload fit |
| “W-TinyLFU means the highest-count key is always kept” | Caffeine blends recency, frequency, and admission; behavior differs from pure LFU |
| “A recently read key definitely has fresh data” | Access recency differs from copy freshness; TTL/invalidation handle freshness |
| “Caches with TTL do not need eviction” | Memory can fill long before every key expires |
| “Short TTL fixes insufficient capacity” | May shorten retention yet raises misses and source load; proper capacity & policy are needed |
| “Redis `volatile-lru` will evict any key” | Considers only TTL keys; lacking candidates, writes can fail |
| “Spring `@Cacheable` decides LRU/LFU policy” | The underlying provider enforces the policy |
| “99% hit ratio always means an optimal system” | Must measure miss penalty, p99, CPU/DB QPS, memory, and stale data |
| “Giving each tenant a key prefix creates a quota” | Prefixes isolate names and semantics; they do not partition capacity |

## 16. Practice Exercise: Designing a Catalog Cache Under Scans and Hourly Shifts

A Spring Boot system has **6 API instances**, each running Caffeine L1, plus shared Redis L2. The database is the source of truth. Hypothetical metrics:

| Dataset | Scale | Access Pattern | Miss Cost | Value Size |
| --- | ---: | --- | ---: | ---: |
| 500 popular products | 500 keys | 70% of views | 30 ms DB | Average 2 KiB |
| 100,000 less popular products | 100,000 keys | Queried occasionally | 30 ms DB | Average 2 KiB |
| Analytics reports | 800 keys | One nightly scan job | 300 ms DB | 0.5–5 MiB |
| Per-tenant pricing data | 30,000 keys | Separate peak hours | 20 ms DB | 1–4 KiB |

Suppose L1 currently uses `maximumSize=10_000` and L2 has a finite memory budget. After the report job runs, catalog hit ratio drops, DB QPS climbs, and API p99 worsens.

### Tasks

1. Explain **why a scan** pushes hot keys out under simple LRU; state how frequency/admission helps.
2. Decide which groups should share a cache, which need separate caches, and which should skip caching on the scan path; justify using sizes and reuse rates.
3. Propose **Caffeine `maximumSize` or `maximumWeight`** for L1; state how to measure footprint instead of treating 2 KiB payload as exact heap footprint.
4. Compare `allkeys-lru` and `allkeys-lfu` for Redis under the same trace, including an hourly window where the hot set shifts from product group A to B.
5. Design TTL, invalidation, and revisions for per-tenant pricing; prove recency/frequency do **not** guarantee fresh prices or shared permissions.
6. When Redis evicts a hot key and 6 instances miss together, propose single-flight, bounded loading, and fallbacks to shield the database.
7. Build a dashboard tracking L1/L2 hit/miss, evictions, byte hits, p99, DB QPS, heap/GC, Redis memory, stale reads, and per-tenant metrics.

### Verification Hints

- If the report job reads hundreds of MiB-scale values that see almost no reuse, a shared cache can be overwhelmed even if the job is legitimate. Consider **uncached read paths**, separate caches, or isolated report capacity.
- If the hot set shifts at 09:00 due to an event, relying purely on cumulative past counts adapts slowly. Measure right after the workload shift, watching frequency aging and newcomer admission opportunities.
- If growing L1 too large worsens GC, a higher hit rate may still hurt overall latency; letting a fraction of L1 misses hit Redis can be healthier.
- When values vary widely in size, entry counting misrepresents memory pressure; consider weights or partitioning.

### Self-Check Questions

1. Why can a recently accessed key still be evicted while a less recent key stays?
2. When is recency more useful than frequency? When does frequency curb scan pollution?
3. How do admission and eviction differ?
4. Why is W-TinyLFU not equivalent to pure LRU or pure LFU?
5. How do Redis `allkeys-lfu` and `volatile-lfu` differ in which keys may be evicted?
6. Why can swapping `maximumSize` for `maximumWeight` without verifying the weigher and value distribution lead to wrong conclusions?
7. Why does a strong eviction policy still fail to solve TTL/invalidation or cache stampedes?

**Completion criteria:** you can use recency and frequency to **explain policies retaining reusable entries**, distinguish admission from eviction, pick capacity limits for live workloads, implement and observe Caffeine/Redis through Spring Cache, and control freshness, invalidation, and source load. That is how caching boosts efficiency in **DATA_CACHING** without trading off correctness or system capacity.
