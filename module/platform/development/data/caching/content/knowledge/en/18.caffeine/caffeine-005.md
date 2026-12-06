# Bounding by maximumSize and maximumWeight

## 1. Why Is a Fast Cache Still Unable to Grow Without Bounds?

In the **DATA_CACHING** module, caches reduce latency and load on the authoritative data source. However, a cache is only beneficial when it balances **hit rate**, **memory consumption**, **freshness**, and **correctness**. If a cache retains every key ever requested, the application can run low on heap, suffer heavy garbage collection (GC), see p99 response times degrade, or eventually hit `OutOfMemoryError`.

With **Caffeine**, the two primary tools to set a **capacity budget** for an in-JVM cache are:

- `maximumSize(long)`: budget based on the approximate **number of entries** the cache is allowed to keep.
- `maximumWeight(long)` combined with `weigher(...)`: budget based on the **total application-defined weight** of entries.

Both are **eviction-based bounding mechanisms**, not TTLs, not exact heap byte limits, and not substitutes for proper cache keys, invalidation, or operational monitoring.

**Direct question of this lesson:** when should you choose `maximumSize` vs. `maximumWeight` when data sizes vary, how should weight be computed, and why must configured numbers never be treated as guaranteed Java heap bytes?

Real-world context: a product API uses Caffeine L1 on Spring Boot instances alongside shared Redis L2. The same cache might store product summaries of a few hundred bytes, rich descriptions of tens of KiB, and search listings of hundreds of KiB. If each entry counts as "1", a 10,000-entry budget **reveals nothing** about how much heap is needed. If weights are used, choosing units and handling edge cases becomes the application's responsibility.

## 2. Visualizing Entry-Count vs. Weight-Based Limits

~~~mermaid
flowchart LR
    W["Cache read/write flow"] --> A{"Choose one capacity policy"}
    A -->|"maximumSize(4)"| S["Keep at most ~4 entries"]
    A -->|"maximumWeight(12) + weigher"| G["Keep total weight at roughly <= 12"]
    S --> E["Eviction per Caffeine policy"]
    G --> E
    E --> H["Hit rate, heap, and latency must be measured"]
~~~

Suppose entries have application-assigned weights:

| Entry | Nominal weight |
| --- | ---: |
| A | 1 |
| B | 2 |
| C | 6 |
| D | 8 |

With `maximumSize(3)`, the cache keeps roughly **three entries** whether their combined weight is 9, 11, or 16. With `maximumWeight(10)` and a suitable `weigher`, the cache keeps **total weight** around a budget of ~10, regardless of whether that holds 2 or 4 entries.

**Never infer the exact evicted entry from this table alone.** Caffeine's admission/eviction policy considers access history and does not simply remove the largest or oldest entry in every situation. These numbers illustrate **capacity constraints**, not a simulation of the full victim-selection algorithm.

## 3. Core Comparison Table

| Criterion | `maximumSize` | `maximumWeight` + `weigher` |
| --- | --- | --- |
| Budget unit | Number of entries | Total **weight units** assigned by application |
| Needs a weigher? | No | **Yes**, supply `Weigher<K,V>` |
| Best fit when | Entries have similar memory cost; simplicity preferred | Entries vary widely in bytes or storage cost |
| How much budget does one large entry take? | Still counts as 1 entry | Per `weigher` output |
| Is weight actual heap bytes? | Not applicable | **Not by default**; only if estimator is defined and calibrated |
| Strictly enforced at every nanosecond? | No | No |
| Value mutated after put? | Still 1 entry | Stale weight no longer reflects new content |
| Configuration effort | Low | Must design, test, and calibrate estimator |
| Combinable with TTL? | Yes | Yes |
| Can both be set on one cache? | **No** | **No** |

**`maximumSize` and `maximumWeight` are mutually exclusive capacity configurations**, not two independent bounds to combine on one builder. When you need to bound both entry count and real bytes simultaneously, add admission controls or manage it at another layer; do not assume both can be configured on the same cache.

A good starting rule: begin with `maximumSize` if values are fairly uniform and heap stays stable. Switch to `maximumWeight` when size skew is severe enough that entry count no longer represents memory cost.

## 4. Caffeine Example with maximumSize

The Java snippet below caches frequently read products:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductView> products = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats()
        .build();

ProductView result = products.getIfPresent("product:v3:t7:42");

if (result == null) {
    // Application must decide how to read the source and populate cache.
}
~~~

What each option means:

- `maximumSize(10_000)`: caps total retained entries at **approximately** 10,000 via eviction; not 10,000 bytes.
- `expireAfterWrite(3 minutes)`: entries become eligible to expire after a duration from write/update per policy. This is a **time limit**, not a capacity budget.
- `recordStats()`: enables stats for hits, misses, loads, and evictions; carries small tracking overhead worth evaluating at very high load.
- `getIfPresent`: returns `null` when absent; without negative-result handling, misses continue hitting the source.

Caffeine uses an access-adaptive admission/eviction policy commonly described as **Window TinyLFU** in size-bounded configurations. Never write business logic assuming "oldest inserted is always dropped first" or "strict pure LRU".

### Do Not Treat maximumSize as a Hard Heap Limit

Suppose the cache keeps up to 10,000 entries, with each value ranging from **0.5 KiB to 400 KiB**. Just the idealized payload spans a massive range:

\[
10,000\times0.5\ \mathrm{KiB}\approx4.9\ \mathrm{MiB}
\]

to

\[
10,000\times400\ \mathrm{KiB}\approx3.8\ \mathrm{GiB}.
\]

Those are illustrative extremes rather than a real distribution, and exclude Java object headers, strings, keys, internal tables, and temporary copies. **Bounding entry count does not protect the heap from oversized values.**

## 5. maximumWeight: Weight Is an Application-Defined Policy

For variable-sized values, Caffeine allows:

~~~java
Cache<String, ProductSnapshot> products = Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((String key, ProductSnapshot value) ->
                value.estimatedWeightBytes())
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats()
        .build();
~~~

Here `64L * 1024 * 1024` represents a **64 MiB weight budget** *if and only if* `estimatedWeightBytes()` returns an integer estimating bytes. If the weigher returns "complexity points", then `maximumWeight(64 * 1024 * 1024)` is simply **64 million points**, not MiB.

### What It Guarantees and What It Does Not

- The cache tracks total weight and uses that budget to drive eviction.
- **Weight is computed when an entry is created or updated via the cache API**, then stored statically until the next update.
- **Weight is not recomputed automatically** if an object is retrieved and mutated in place.
- **Weight is not eviction priority.** Caffeine does not automatically evict the heaviest value first; victim selection follows cache policy while total weight acts as a capacity bound.
- The limit is a target maintained via maintenance work; concurrent updates and deferred eviction can cause **temporary overshoots**.
- The cache also does not inspect object graphs or native/off-heap bytes automatically just from the name `maximumWeight`.

A single key heavier than the entire budget is generally **not a good candidate to retain**; exact retention/rejection and eviction timing depend on your Caffeine version. Either way, never assume a `put` of an overly heavy item will produce a `HIT` on the very next read.

## 6. Designing a Weigher with Clear Units, Stability, and Non-Negative Output

`Weigher<K,V>` returns a primitive `int` for a key/value pair. Weights must be **non-negative**; negative weights are invalid configuration. A weight of **0** contributes nothing to the budget, easily allowing vast numbers of nearly "free" entries if left unchecked.

For a DTO cache, you can define a **retention cost estimate**:

~~~java
public record ProductSnapshot(
        long id,
        String name,
        int serializedPayloadBytes) {
    public ProductSnapshot {
        if (serializedPayloadBytes < 0) {
            throw new IllegalArgumentException("payload bytes must be non-negative");
        }
    }

    public int estimatedWeightBytes() {
        // Illustrative model: 96 bytes metadata + measured payload size.
        long estimate = 96L + serializedPayloadBytes;
        // Weigher returns int; prevent overflow during addition or casting.
        return (int) Math.min(Integer.MAX_VALUE, Math.max(1L, estimate));
    }
}
~~~

In this structure, `serializedPayloadBytes` can be precomputed when constructing the **immutable snapshot**, such as after controlled serialization. The 96-byte constant is purely **illustrative**, not a universal Java object size across JVMs.

**Weigher design guidelines:**

1. Name after the real unit: `estimatedBytes`, `weightPoints`, `rowCount`, etc.; never silently switch units during refactoring.
2. Perform arithmetic in `long` before narrowing to `int` to avoid overflowing into negative or tiny numbers.
3. Return a minimum positive weight (e.g., **1**) for valid entries so keys/metadata also consume budget.
4. Compute fast and deterministically from key/value; avoid network/DB calls or expensive object-graph walks inside `weigher`.
5. If an entry is too huge to represent cleanly, **skip caching that entry** instead of cramming it into the budget.
6. Treat cached values as **immutable**; when payloads change, construct a new value and `put` so weight is recomputed.
7. Validate correlation between weights and actual heap cost via profiling/benchmarks; never pick constants merely because they look reasonable.

For example, estimated **serialized JSON bytes** can differ substantially from retained heap if the DTO holds many `String`s, object lists, `Map`s, and references. Conversely, if values are standalone `byte[]` arrays, array length tracks payload memory more closely, though object headers and alignment still apply.

## 7. Major Pitfall: Mutating an Object Without Updating Its Weight

Suppose Caffeine stores a `UserFeed` holding a mutable `List<Item>`:

~~~java
UserFeed feed = new UserFeed(new ArrayList<>());
cache.put("feed:t7:u42", feed);  // weight computed on put.
feed.items().addAll(loadAnotherTenThousandItems());
// Cache still holds the same reference and stale weight.
~~~

If `weigher` initially saw an empty list, the recorded weight was tiny. After `addAll`, heap spikes yet Caffeine gets **no automatic signal** that the object graph grew. Caffeine does not re-invoke `weigher`, and mutating shared structures also introduces thread-safety and consistency bugs for readers.

A cleaner approach uses an **immutable snapshot**:

~~~java
List<Item> nextItems = List.copyOf(loadedItems);
UserFeed next = new UserFeed(nextItems, estimatePayloadBytes(nextItems));
cache.put("feed:t7:u42", next);  // New value is weighed afresh.
~~~

If `UserFeed` and child items hold mutable references, copying only the outer list does not make the whole graph immutable; design a complete immutable domain snapshot. Never mutate `byte[]` or `List` shared across threads without proper synchronization.

### API Updates Must Have Clear Semantics

When calling `cache.asMap().compute(...)` or `put` to replace an entry, Caffeine updates the weight for the new value per policy. **Never create side effects inside the weigher lambda** that mutate objects read by other threads; `weigher` should be pure and fast.

## 8. Do Not Treat Weight as a "Value Worth Keeping" Policy

A common misconception is "lighter entries get kept preferentially, heaviest entries get deleted first." Weight and victim selection are **two separate layers of logic**:

- **Admission/eviction policy** uses access signals (frequency/recency and internal structures) to judge reuse potential.
- **Weight budget** tracks application-modeled holding cost and triggers eviction when total weight exceeds budget.
- The outcome balances hit value against capacity budget; **there is no guaranteed byte-optimal knapsack solution** or strict eviction by lowest hit-per-byte ratio.

For instance, a very large value can be extremely hot yet consume most of the weight budget, causing churn or evicting many smaller entries. A tiny value read only once may still not deserve retention despite its low weight.

If you need caching decisions based on **economic value or load cost**, design explicit admission controls or separate caches by result class and benchmark. Never turn `weigher` into a "retention priority score" unless that literally defines your capacity unit.

## 9. Which Configurations Combine and Which Replace Each Other?

| Configuration pair | Can combine? | Explanation |
| --- | --- | --- |
| `maximumSize` + `expireAfterWrite` | **Yes** | Bounds entry count and lifetime |
| `maximumWeight` + `weigher` | **Yes, required together** | Total weight budget and weight calculation |
| `maximumWeight` + `expireAfterWrite` | **Yes** | Weight does not replace TTL |
| `maximumWeight` + `recordStats` | **Yes** | Measures hits, evictions, and weight cost |
| `maximumSize` + `maximumWeight` | **No** | Mutually exclusive capacity strategies |
| `weigher` with `maximumSize` | **Does not enforce weighted capacity** | Use `maximumWeight` for weighted capacity |
| `maximumSize` + `refreshAfterWrite` | **Yes**, on supported caches | Refresh is not a capacity limit |
| TTL + source invalidation | **Yes, usually needed** | TTL acts as age fallback; invalidation cuts staleness |

An explicit weighted-capacity builder:

~~~java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumWeight(128L * 1024 * 1024)
        .weigher((String key, ProductSnapshot value) ->
                value.estimatedWeightBytes())
        .expireAfterWrite(Duration.ofSeconds(45))
        .recordStats()
        .build();
~~~

An explicit size-budget builder:

~~~java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumSize(30_000)
        .expireAfterWrite(Duration.ofSeconds(45))
        .recordStats()
        .build();
~~~

**Never merge both builders into one calling both `maximumSize` and `maximumWeight`.** Conflicting settings do not mean "whichever limit is lower".

## 10. Bounded Caffeine Is Approximate, Not a Hard Memory Circuit Breaker

In multithreaded execution, the cache relies on maintenance to process evictions and expirations. Thus you cannot assert:

- `estimatedSize() <= maximumSize` strictly at every instant.
- Current total weight `<= maximumWeight` strictly at every instant.
- Java heap never exceeds 128 MiB under `maximumWeight(128 MiB)`.
- `cache.put` synchronously rejects oversized values like a hard memory quota.

**Caffeine is a high-performance cache with approximate capacity bounds**, not a strict byte-level memory allocator. To prevent heap exhaustion and OOMs, leave **headroom**, validate incoming value sizes, bypass oversized payloads, cap loader concurrency, and monitor GC/heap.

### What Should You Do with Oversized Values?

Suppose an 80 MiB response hits a cache with a 64 MiB weight budget. Instead of hoping Caffeine handles every edge case gracefully, check upfront:

~~~java
ProductSnapshot snapshot = repository.loadSnapshot(id);

if (snapshot.estimatedWeightBytes() <= MAX_SINGLE_ENTRY_WEIGHT) {
    cache.put(key, snapshot);
}
return snapshot;
~~~

`MAX_SINGLE_ENTRY_WEIGHT` is an **application-defined admission threshold** chosen from your budget and workload, not a Caffeine API constant. Oversized values can be returned directly to callers or cached only as summaries. If source loading is expensive, consider storing large items in Redis or object storage rather than consuming L1 heap.

## 11. TTL Policies Do Not Solve the Same Problem as Capacity Limits

Suppose a cache allows 10,000 entries with a 30-minute TTL. A traffic burst creates 100,000 new keys in 30 seconds: **capacity eviction** can fire long before any entry reaches expiration. Conversely, a cache with only 50 entries holding huge payloads can still cause heap pressure.

Mechanisms and goals:

| Mechanism | Why entries leave | Primary goal |
| --- | --- | --- |
| `maximumSize` | Entry count exceeds budget | Bound entry count |
| `maximumWeight` | Total weight exceeds budget | Bound weighted footprint |
| `expireAfterWrite` | Elapsed time since write/update | Bound age after write |
| `expireAfterAccess` | Idle for an interval | Drop unused entries |
| `refreshAfterWrite` | Entry eligible for refresh on access (supported caches) | Update version while potentially serving prior value |
| `invalidate(key)` | Application requested removal | Sync when source changes |
| `invalidateAll()` | Bulk removal requested | Cleanup or broad invalidation |

`refreshAfterWrite` **does not mean entries are deleted at the refresh threshold**; refresh and expiration are separate mechanisms. In `LoadingCache`/`AsyncLoadingCache`, refresh can trigger on access after the threshold while returning the existing value per provider semantics. Failed refreshes do not disable capacity limits either.

**TTL governs freshness and lifecycle; capacity governs space.** Use both appropriately per SLA and memory cost.

## 12. Weighted Caches Must Respect Key and Data Semantics

In multi-tenant systems, cached values vary in size by tenant, locale, projection, and schema. Before setting budgets, keys must uniquely identify results:

~~~text
product:v3:tenant:t7:locale:vi-VN:id:42
product:v3:tenant:t8:locale:en-US:id:42
list:v2:tenant:t7:category:books:page:1:size:20
~~~

If a key omits tenant or filter criteria, two users share wrong data even if weighted eviction works flawlessly. **A capacity-bounded cache can still leak unauthorized or stale data** if keys or invalidations are broken.

If one "heavy" tenant consumes most of the weight budget, other tenants suffer lower hit rates. Caffeine does not enforce **per-tenant heap quotas** just because keys contain tenant IDs. Options when fairness matters:

- Split caches by tenant/service tier with controlled budgets, avoiding unbounded cache instance creation.
- Enforce admission/bypass rules for oversized values or low-reuse queries.
- Set separate budgets for distinct DTO classes (tiny product cards vs. large search results).
- Track `hit rate`, weight/entry count, evictions, and p99 by workload class; never put individual user IDs into metric labels.
- Enforce authorization on business paths regardless of cache hits.

When Caffeine serves as **L1** in front of **Redis L2**, shrinking L1's budget increases Redis GETs without necessarily increasing database QPS if Redis keeps hitting. Measure trade-offs per tier.

## 13. Choosing Weights When Value Sizes Vary Widely

With `maximumSize`, a 1 KiB JSON entry and a 512 KiB JSON entry **both count as one**. If the cache holds many large responses, entry count stops reflecting total payload.

Suppose a working-set snapshot has this distribution:

| Entry group | Count | Average payload | Approx. total payload |
| --- | ---: | ---: | ---: |
| Small products | 7,000 | 1 KiB | 6.84 MiB |
| Products with long descriptions | 800 | 32 KiB | 25 MiB |
| Large results/documents | 100 | 512 KiB | 50 MiB |
| **Total** | **7,900** | Varies | **81.84 MiB** |

A cache configured with `maximumSize(10_000)` stays below **7,900 entries** yet already holds over **81 MiB** of payload, excluding heap overhead. If the planned L1 budget is around **64 MiB**, `maximumWeight` weighed by estimated bytes reflects reality much better, even though it still is not a hard heap cap.

### Cost vs. Value of a Large Entry

One 512 KiB item read once may not justify displacing hundreds of continuously read 1 KiB items. Three options exist:

1. Keep large items in **Redis L2** or object storage and bypass L1.
2. Cache a **compact projection** or small derived summary accessed frequently.
3. Configure `maximumWeight` and an admission threshold so no single item hogs a large share of the budget.

Note that Caffeine does not strictly optimize *hits per MiB*; measure hit rate, response sizes, source load costs, and latency to evaluate policies. A large yet scorching-hot entry may still earn its keep if it saves massive round-trips, provided measurements prove it.

## 14. How Cache Weight, Heap Used, Retained Size, and Serialized Bytes Differ

Memory terms are frequently confused:

| Concept | What does it measure? | Automatically tracked by `maximumWeight`? |
| --- | --- | --- |
| **Serialized payload bytes** | JSON/Protobuf/`byte[]` size during transport/storage | No; only if your weigher computes and returns it |
| **Shallow object size** | Memory of one Java object excluding referenced objects | No |
| **Retained heap size** | Heap kept alive by an object graph under specific GC analysis | No |
| **Cache internal overhead** | Entry nodes, keys, stats, and management structures | Not added automatically via a universal formula |
| **Temporary allocations** | Bytes allocated during loading/serialization/requests before GC | Not cache weight; still impacts heap pressure |
| **Direct/off-heap/native memory** | Direct ByteBuffers or native allocations outside heap | Not automatically measured by weight |
| **Weigher result** | The `int` returned by your application when weighed | **This is what Caffeine actually uses** |

A DTO with a 20 KiB JSON payload can retain `String`s, `List`s, `Map`s, and nested objects totaling well over 20 KiB on heap; conversely, shared sub-objects can cause summing per-entry estimates to **double-count**. No universal formula derives exact Java object graph sizes from JSON bytes without knowing the JVM and data layout.

**Pragmatic approach:**

- Use `maximumSize` when entries are uniform and heap remains stable.
- Use weight by **serialized or estimated bytes** when sizes vary widely and estimates correlate well with heap.
- Run **heap profiles/benchmarks under real traffic**, tracking retained heap, allocation rate, and GC; calibrate overhead constants.
- Reserve headroom for transient request payloads, thread stacks, class metadata, DB drivers, connection buffers, JIT, and other app components.
- Never rely on weight as the sole defense against `OutOfMemoryError`.

## 15. Eviction Stats: Capacity Limit or TTL Expiry?

After enabling `recordStats()`:

~~~java
CacheStats stats = cache.stats();

double hitRate = stats.hitRate();
long misses = stats.missCount();
long evictedEntries = stats.evictionCount();
long evictedWeight = stats.evictionWeight();

long approximateEntries = cache.estimatedSize();
~~~

Add `import com.github.benmanes.caffeine.cache.stats.CacheStats;` per your project. `evictionWeight()` reflects cumulative weight of recorded evictions per Caffeine version semantics; it **is not the current live weight** in the cache.

For caches with an eviction policy, inspect further:

~~~java
cache.policy().eviction().ifPresent(policy -> {
    long configuredMaximum = policy.getMaximum();
    OptionalLong currentWeight = policy.weightedSize();

    // currentWeight may be empty when weighted eviction is not used;
    // do not assume this is an exact live heap byte counter.
});
~~~

`weightedSize()` reports policy metadata **when supported**, and should not be treated as exact Java heap bytes or strictly atomic under concurrency. `estimatedSize()` is an approximate entry count, not bytes, and may lag pending maintenance.

### Separating Removal Causes

**Size/weight eviction** differs from TTL expiration and explicit invalidation. For diagnostics, attach a removal listener inspecting `RemovalCause` per library semantics:

~~~java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((String key, ProductSnapshot value) ->
                value.estimatedWeightBytes())
        .removalListener((String key, ProductSnapshot value,
                          RemovalCause cause) -> {
            // Increment aggregate metric by cause; never log sensitive raw keys.
            metrics.increment("cache.removal", cause.name());
        })
        .recordStats()
        .build();
~~~

This listener snippet assumes an existing `metrics` component. **Removal listeners may execute asynchronously via an executor/maintenance mechanism**; never use listeners for business logic that must complete before `put` returns. `SIZE`, `EXPIRED`, `EXPLICIT`, and `REPLACED` have distinct meanings; `evictionCount` and total removals are not necessarily identical.

## 16. Sizing Budgets to Fit Your JVM and Replica Count

Suppose each Spring Boot instance has a **1 GiB** max heap. Never automatically grant `maximumWeight(1 GiB)` to Caffeine: the rest of the application needs heap, and `maximumWeight` tracks only weigher units.

A structured budgeting workflow:

1. **Measure baseline:** post-startup heap, live objects after GC, allocation rate under load, p95/p99 GC pauses, and request-burst demand.
2. **Measure the hot set:** which keys repeat, size distribution, byte footprint, and reload cost.
3. **Reserve headroom:** leave room for peak requests, serializers, thread pools, ORMs, other internal caches, plus safety margins for autoscaling/rollbacks.
4. **Pick a trial budget:** e.g., 32–128 MiB **in weight units** if the estimator is calibrated, and test under realistic load.
5. **Cap per-entry size:** stop anomalous responses from monopolizing L1.
6. **Re-measure:** compare GC, heap, hits/misses, evictions, p99, Redis GETs, and DB QPS before/after; never tune solely for maximum hit rate.
7. **Plan cluster-wide budget:** each JVM owns a separate cache; multiply by replica count when estimating infrastructure cost.

### Capacity Multiplication During Autoscaling

If L1 holds roughly **64 MiB of weighted payload** per JVM across **8 instances**, cluster payload nears **512 MiB** per the estimator. Scaling to **20 instances** pushes that near **1,280 MiB**. That excludes actual heap overhead, plus Redis L2 holds another copy.

If adding L1 increases GC pauses per node or forces larger RAM/containers, weigh **JVM cost**, saved Redis network cost, and the effect of spreading traffic across more replicas.

## 17. Why a High Hit Rate Alone Does Not Prove a Policy Is Right

Consider two configurations:

- **A:** `maximumSize(20_000)` keeps many entries, achieving a 94% request hit rate.
- **B:** `maximumWeight(64 MiB)` keeps fewer large entries, achieving a 90% request hit rate.

This alone is not enough to declare A superior. A might consume over 600 MiB of heap, worsening GC pauses and p99; B saves heap, or might evict one scorching-hot large entry and hammer the DB.

Metrics to evaluate side by side:

| Category | Metrics to watch | Why |
| --- | --- | --- |
| Hit ratio | Request hits/misses per endpoint | Is L1 reducing Redis/DB reads? |
| Bytes/cache work | Hit bytes, miss bytes, bytes fetched from source | One large hit can save far more network than small hits |
| Eviction | `evictionCount`, `evictionWeight`, removal causes | Is capacity causing churn? |
| Capacity | Weighted size, estimated entry count, live heap | Do weights reflect actual memory? |
| JVM | Heap occupancy, allocation rate, GC duration | Is the cache slowing the app or risking OOM? |
| L2 | Redis GET/SET/DEL QPS, p95/p99, network | How many round-trips did L1 save? |
| Source of truth | DB lookup QPS, latency, connection pool | Are evictions pushing load to DB? |
| Freshness | Stale-read rate, invalidation lag | Are long TTLs/high hits serving wrong data? |
| Availability | Timeouts, fallback QPS, error rate | Do cache misses trigger overload during incidents? |

**Request hit rate** answers how many requests L1 served; **byte hit rate** or **saved load cost** answers how much work was avoided. Optimizing one metric at the expense of p99 or correctness optimizes the wrong goal.

Avoid tagging metrics with per-key or per-user IDs, as high cardinality overwhelms observability systems. Group by cache name, value-size bucket, endpoint, and tenant tier; keep granular details in sampled traces.

## 18. maximumSize / maximumWeight in Spring Cache

Spring Boot can back `@Cacheable` with Caffeine. Simplified example:

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean
    public CaffeineCacheManager caffeineCacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("productById");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofMinutes(2))
                .recordStats());
        return manager;
    }
}
~~~

Imports include `org.springframework.cache.caffeine.CaffeineCacheManager`, `com.github.benmanes.caffeine.cache.Caffeine`, `org.springframework.context.annotation.Bean`, `org.springframework.context.annotation.Configuration`, `org.springframework.cache.annotation.EnableCaching`, and `java.time.Duration`.

A service:

~~~java
@Cacheable(
    cacheNames = "productById",
    key = "#tenantId + ':' + #productId",
    sync = true
)
public ProductView findProduct(String tenantId, long productId) {
    return repository.load(tenantId, productId);
}
~~~

When every replica runs a local `CaffeineCacheManager`, **each JVM gets its own `maximumSize(10_000)` budget**. Across 10 replicas, there is no cluster-wide 10,000-entry budget; hot keys are duplicated across all JVMs.

### Want to Use maximumWeight in Spring?

Pass a Caffeine builder configured with `maximumWeight` and a `weigher` matching the **exact value type** for that cache. The alternative example below assumes the cache stores only non-null `ProductSnapshot` values, rather than sharing with the `ProductView` service above:

~~~java
@Bean
public CaffeineCacheManager weightedProductCacheManager() {
    CaffeineCacheManager manager =
            new CaffeineCacheManager("productById");
    manager.setAllowNullValues(false);
    manager.setCaffeine(Caffeine.newBuilder()
            .maximumWeight(64L * 1024 * 1024)
            .weigher((Object key, Object value) -> {
                if (!(value instanceof ProductSnapshot snapshot)) {
                    throw new IllegalArgumentException("Unexpected cache value type");
                }
                return snapshot.estimatedWeightBytes();
            })
            .expireAfterWrite(Duration.ofSeconds(40))
            .recordStats());
    return manager;
}
~~~

**Verify actual value types and null-caching policy** when using Spring Cache. `CaffeineCacheManager.setCaffeine` accepts an `Object`-typed builder, so the example validates runtime type before weighing. With `setAllowNullValues(false)`, the loader must not return null for caching; to represent absence, design a distinct negative result type and weigh it appropriately rather than throwing unexpected errors. If one cache manager hosts multiple cache names with different value types, a single `ProductSnapshot`-only `weigher` will not work. Use separate cache managers, per-cache configuration, or verified adapters instead of assuming one `weigher` fits every DTO.

Having both `RedisCacheManager` and `CaffeineCacheManager` does not automatically create a **Caffeine L1 → Redis L2 → DB** pipeline. `CompositeCacheManager` picks managers sequentially by cache name; it does not read L1, fall back to L2 on miss, and promote. Multi-tier flows require explicit read paths, TTLs, invalidations, and error handling.

### Beware Proxies and Self-Invocation

Under standard Spring AOP, calling a `@Cacheable` method on `this` inside the same bean bypasses the proxy, running the method without hitting the cache; no capacity configuration fixes that. Measure actual call paths before concluding `maximumSize` or `maximumWeight` is ineffective.

## 19. Cache Stampedes: Capacity Eviction Can Increase Duplicate Loads

When a hot key is evicted due to tight capacity, concurrent requests can all MISS at a sensitive moment. Using:

~~~java
ProductView product = cache.getIfPresent(key);
if (product == null) {
    product = repository.load(key);
    cache.put(key, product);
}
~~~

threads can load the same key many times. Caffeine offers a coalescing API:

~~~java
ProductView product = cache.get(key, repository::load);
~~~

`Cache.get(key, loader)` coordinates concurrent same-key loads **within the same Caffeine cache instance** without creating a global JVM lock. It does not guarantee a single load cluster-wide across multiple Spring Boot replicas; add Redis L2 or distributed load coordination separately if needed.

**Too small a weight budget** pushes hot keys out, triggering a MISS → loader → eviction → MISS loop. Single-flight reduces concurrent miss duplicates, yet cannot replace **sizing capacity to hold the working set**. Track `evictionCount`, loader latency, DB QPS, hit rate, and p99 instead of "fixing stampedes with locks" when the root cause is constant cache starvation.

## 20. Negative Caching and "Nonexistent" Entries

An application may frequently receive invalid keys, such as nonexistent product IDs. If the repository returns `null` and Caffeine does not retain that result, repeated requests cause **cache penetration**.

A distinguishing value type:

~~~java
public record LookupResult(boolean found, ProductSnapshot snapshot) {
    public static LookupResult missing() {
        return new LookupResult(false, null);
    }
    public static LookupResult present(ProductSnapshot p) {
        return new LookupResult(true, p);
    }
}
~~~

When caching `LookupResult.missing()` as a **non-null value**, assign weight to negative entries:

~~~java
int weighLookup(String key, LookupResult value) {
    if (!value.found()) return 1;  // Metadata costs memory; avoid 0.
    return value.snapshot().estimatedWeightBytes();
}
~~~

Avoid returning 0 for negative entries: if a client generates millions of distinct invalid keys, they can accumulate **zero-weight entries** and spike real heap. Under byte-based `maximumWeight`, even a weight of 1 underestimates key/metadata overhead; weigh relative to budget and overhead, and consider **rate limiting**, admission controls, or a separate negative cache bounded by `maximumSize`.

When an entry is created after caching `NOT_FOUND`, invalidate the negative entry across tiers. `maximumWeight` does not auto-update negative caches when source data appears. Never turn timeouts or permission-based 403/404s into shared negative entries.

## 21. Multi-Tier Caching: Sizing L1 Weight Differs from Configuring Redis maxmemory

~~~mermaid
flowchart LR
    Q["Request"] --> L1["Caffeine L1: maximumWeight"]
    L1 -->|"MISS"| L2["Redis L2: memory budget/eviction"]
    L2 -->|"MISS"| D[("Database / source")]
    D --> L2
    L2 --> L1
~~~

Caffeine L1 **in JVM heap** and Redis L2 **on separate servers** have separate budgets:

- Caffeine's `maximumWeight` uses total weigher-computed weights per JVM.
- Redis's `maxmemory` bounds Redis server memory per configuration with its own eviction policies; it does not use Caffeine weights.
- L1 and L2 TTLs start at different times; L1 can reload stale copies from L2 if invalidation or logical expiry is misconfigured.
- Deleting a Redis entry does not clear L1 across JVMs. A capacity-bounded local cache can still serve **stale values**.
- If L1 lacks capacity, traffic shifts to Redis; if Redis lacks capacity or suffers an outage, traffic can surge to the DB.

A simple QPS model: \(\lambda\) requests/s, \(h_1\) L1 hit rate, and \(h_2\) Redis hit rate **among requests that missed L1**. Ignoring retries and coalescing:

\[
Q_{\mathrm{Redis}} \approx \lambda(1-h_1),
\qquad
Q_{\mathrm{DB}} \approx \lambda(1-h_1)(1-h_2).
\]

Suppose \(\lambda=8,000\), \(h_1=0.75\), \(h_2=0.90\): roughly **2,000 GET/s** hit Redis and **200 lookups/s** hit the source. Shrinking the L1 budget so \(h_1=0.50\) pushes Redis GETs to **4,000/s**; DB load depends on L2's conditional hit rate. Never blindly apply a Redis hit rate measured on old traffic to a newly expanded miss stream.

### Freshness Is Independent of Capacity

In checkout pricing, inventory reservation, or access-control APIs, **never substitute cache results for atomic checks at the authoritative source**. TTL, eviction, and weights only decide which entries remain fast to serve; they never prove a copy remains valid after source mutations.

## 22. Testing: Verify Thresholds, Weights, and Runtime Behavior

### A. maximumSize: Bounds Entry Count, Not Bytes

1. Create a `maximumSize(100)` cache and insert values with widely varying payload sizes.
2. Read 1,000 keys under a controlled hot/cold distribution.
3. Run stats/appropriate maintenance to observe entry count staying near the budget.
4. Measure heap and confirm low entry counts do not imply low byte usage.
5. Never write brittle tests asserting exact `<= 100` count at every instant right after concurrent `put`s.

### B. maximumWeight: Many Small Entries and a Few Large Entries

1. Create a cache with a 10,000-unit weight budget and a payload-based `weigher`.
2. Insert many small items plus a few items weighing nearly the entire budget.
3. Inspect policy weighted size/evictions and remaining entries after maintenance completes.
4. Never assert "the single largest entry is always evicted first" unless guaranteed by policy.
5. Compare the same workload against `maximumSize`, measuring hit rate, heap, and source loads.

### C. Mutation After put

1. Use a mutable value containing a small list, with `weigher` based on list size.
2. `put` the value, then mutate the list without calling `put` again.
3. Confirm the recorded weight did not automatically track the new size.
4. Switch to an immutable snapshot and `put` the new value; observe weight recomputation.
5. Document implications for thread safety and cache correctness.

### D. Zero Weight and Oversized Values

1. Build a weigher returning 0 for negative entries.
2. Insert millions/many distinct negative keys; observe entry count and heap growth.
3. Replace with positive weight including overhead, plus admission/rate-limit policies.
4. Test a value larger than the entire budget and observe provider retention/eviction behavior.
5. Ensure weight bounds are never mistaken for hard byte caps.

### E. TTL and Capacity Interacting

1. Insert more entries than budget with a long TTL; observe `SIZE` evictions.
2. Keep fewer entries than budget and let TTL elapse; observe expirations.
3. Separate removal causes instead of lumping everything under "TTL expired".
4. Verify refresh does not make entries immortal or bypass budgets.

### F. Concurrency and Loaders

1. Send 100 threads to MISS one hot key concurrently behind a controlled barrier.
2. Compare `getIfPresent → load → put` against `cache.get(key, loader)`.
3. Count repository calls, not just final returned values.
4. Repeat across two JVMs if production runs multiple replicas; never mistake local single-flight for distributed.
5. Reduce capacity and observe hot-key evictions alongside source QPS.

### G. Spring Cache and Multiple Instances

1. Run two Spring Boot processes sharing a cache name with local Caffeine.
2. Warm a key only on A; verify B still MISSes.
3. Confirm `@Cacheable` interception works and capacity policy applies.
4. Add Redis L2 if used; verify serializers, key prefixes, and invalidations.
5. Measure per-JVM weighted heap and autoscaling impact.

**Tests must separate three things:** returning accurate data, capacity policies bounding entries roughly within limits, and meeting latency/heap/source-QPS targets. Checking `cache.estimatedSize()` alone proves none of all three.

## 23. Design Scenario: Catalog with Values from 1 KiB to 1 MiB

A catalog API runs **8 Spring Boot replicas** with Caffeine L1, Redis L2, and a product database. Small DTOs are 1–4 KiB, rich descriptions reach 200 KiB, and multi-product search responses hit 1 MiB.

**Current state:** `maximumSize(20_000)` shows high hit rates normally, but during heavy search traffic, heap/GC spikes, several pods suffer p99 slowdowns, and hot products get evicted after scan bursts.

**Analysis:** A 20,000-entry limit hides the cost of 1 MiB responses. Using `maximumSize` is fine in some apps, yet correlates poorly with bytes here. Still, switching solely to `maximumWeight` will not fix cache pollution or stale data.

**Proposed options to benchmark:**

1. Classify keys: **product summary**, **rich detail**, **search result**. Measure true sizes and reuse rates.
2. Dedicate a separate L1 cache for summaries, likely keeping `maximumSize` given uniform sizes.
3. For rich details, use `maximumWeight` with a byte/heap-calibrated estimator and a per-entry cap.
4. Have large search results or single-use queries **bypass L1** or stay in L2 conditionally.
5. Eliminate mutable values; ensure `weigher` returns fast, positive, overflow-safe weights.
6. Keep TTLs, post-commit invalidations, source versioning, and negative-result policies independent of capacity.
7. Budget per JVM; model scaling from 8 to 20 replicas.
8. Canary on partial traffic; compare hit rate, `evictedWeight`, source QPS, Redis GETs, heap, GC, and p99, including scan bursts.
9. Test cold starts and Redis outages so a small L1 does not trigger a DB load spike.
10. Roll out fully only if latency/cost gains exceed code/monitoring overhead while upholding freshness contracts.

Never promise "switching to `maximumWeight` cuts RAM by exactly 50%": gains depend on weight accuracy, admission, size distribution, replica count, and GC. Let real measurements guide the config.

## 24. Pre-Release Policy Checklist

~~~yaml
# Design documentation only, not a runnable Spring Boot configuration.
service: DATA_CACHING
cache: product-view-local
backend: caffeine-per-jvm
sourceOfTruth: product-service
keys:
  dimensions: [schemaVersion, tenantId, locale, productId]
values:
  immutableSnapshot: true
  weights:
    unit: estimated-payload-plus-overhead-bytes
    nonNegative: true
    zeroWeightAllowedByApplication: false
capacity:
  strategy: maximumWeight
  maxWeight: measured-from-memory-budget
  oversizedEntry: bypass-local-cache
  perReplica: true
lifecycle:
  ttl: bounded-by-freshness-contract
  invalidation: after-source-commit
  negativeResult: explicit-type-and-short-ttl
concurrency:
  localLoad: caffeine-get-with-loader
  distributedLoad: only-when-measured-necessary
observe:
  - estimated-entry-count
  - weighted-size
  - eviction-count-and-weight
  - removal-cause
  - heap-and-gc
  - request-p95-p99
  - redis-qps
  - source-qps
  - stale-read-rate
~~~

Review questions:

1. **Are values uniform in size?** If so, is `maximumSize` simple and effective enough?
2. **What unit is weight?** Serialized bytes, estimated heap bytes, or nominal points?
3. **Are keys/metadata included and overflow prevented?** Any risk of mass zero-weight entries?
4. **Are values immutable?** If mutable, who updates weight and protects concurrent reads?
5. **Is eviction policy understood?** Avoid assuming "heaviest always goes first"?
6. **Are thresholds treated properly as approximate?** Are heap headroom and large-object admission caps in place?
7. **Are TTL, invalidation, and authorization sound?** Size/weight never makes data fresher.
8. **How much memory per JVM?** Multiplied by instance count and planned autoscaling?
9. **Protected against cache pollution and batch scans?** Do hits justify their memory cost?
10. **Measured before and after?** Benchmarked hits, evictions, heap, GC, Redis QPS, DB QPS, and p99?
11. **Is Caffeine wired cleanly in Spring Cache?** Cache manager, proxies, serializers, cache names, value types?
12. **Failure-tested?** JVM restarts, miss storms, source failures, Redis outages, and stale loads?

## 25. Self-Check Questions

1. What does `maximumSize(10_000)` actually bound? Does it guarantee heap stays under a byte ceiling?
2. Why shouldn't 1,000 tiny DTOs and 1,000 large DTOs be treated as having identical memory cost?
3. What companion component does `maximumWeight` require, and what does its output mean?
4. Should you configure both `maximumSize` and `maximumWeight` on the same Caffeine cache?
5. Why shouldn't weight be viewed as "eviction priority" or an automatic heap-byte meter?
6. A cached value is mutated so its internal list grows from 10 to 10,000 items. Does weight update automatically?
7. Why shouldn't `weigher` return 0 for millions of new `NOT_FOUND` keys?
8. When estimating bytes as `int`, how should overflow be prevented?
9. What is the difference between `evictionCount`, `evictionWeight`, `estimatedSize()`, and `weightedSize()`?
10. How do TTL expiration and `SIZE` eviction differ? Can both happen in the same cache?
11. Why doesn't `maximumWeight(64 MiB)` guarantee cache heap never exceeds 64 MiB?
12. Should a per-JVM Caffeine L1 budget be counted only once across the whole cluster?
13. When lowering `maximumWeight`, how can Redis GETs and DB QPS shift?
14. Why does per-key single-flight reduce duplicate loads yet fail to cure an undersized cache?
15. In Spring Cache, does sharing a cache name across two JVMs share Caffeine data?
16. What admission policy fits a 1 MiB search result read only once?
17. Compare `maximumSize` vs. `maximumWeight` on a mixed small/large payload workload and explain which metrics pick the winner.

## 26. Conclusion: Bound the Right Unit, Measure the Real Impact

**Both `maximumSize` and `maximumWeight` are Caffeine capacity-bounding tools, yet they guard different quantities.** `maximumSize` fits when entry counts reasonably mirror consumption; `maximumWeight` helps when entry sizes vary sharply and the app computes fast, positive, stable weights correlated with real cost.

Crucially, **weight is not an automatically measured heap-byte count**, does not auto-recompute on in-place mutation, and is not an eviction priority queue. Under concurrency, limits are approximate—requiring headroom, per-entry admission checks, TTLs, invalidations, and real GC/heap measurement. Across multiple replicas, each Caffeine instance holds an independent budget; Redis and Spring Cache add sharing or abstraction layers without automatically syncing local copies.

In **DATA_CACHING**, pick limits from working-set characteristics, then verify outcomes using **hits/misses, evictions, p95/p99, memory, Redis QPS, and DB QPS**. A well-tuned cache does more than deliver fast hits—it prevents memory bloat, preserves freshness, withstands stampedes, and upholds business invariants.

**Choosing the right bounding unit and validating it under realistic load beats setting a large arbitrary number and hoping Caffeine solves capacity by itself.**
