# Unbounded Capacity or Key Count

## 1. Design Pitfall: A Cache That Grows Without Bounds

In the **Design Pitfalls** chapter of the **DATA_CACHING** module, the goal of caching remains **reducing latency and data-source load while keeping correctness, freshness, and capacity under control**. A cache that works well initially can turn into the root cause of API slowness, out-of-memory crashes, or database overloads when the application fails to bound **entry count, total size, per-value size, key variant cardinality, and the rate at which new data enters the cache**.

Consider a search endpoint:

~~~http
GET /api/products?category=ssd&sort=price&page=1
GET /api/products?category=ssd&sort=price&page=2
GET /api/products?category=ssd&sort=price&page=3
~~~

An engineer puts `@Cacheable` on all search results, uses all query parameters as the key, and sets a 30-minute TTL. As users create thousands of combinations of filters, sorts, cursors, locales, currencies, or price ranges, **most keys are read only once**. Without capacity bounds or an admission policy, the system continuously stores results with minimal reuse value.

### 1.1. Observable Symptoms

- Caffeine L1 grows near the JVM heap limit; GC pauses and p99 rise, pods get OOMKilled, or the JVM throws `OutOfMemoryError`.
- Redis `used_memory` climbs, `evicted_keys` appears, or SET errors occur under `maxmemory-policy`.
- Cache key count/cardinality grows rapidly even while HTTP request rate stays flat.
- Hot keys get pushed out of the cache by one-off long-tail keys; hit rate drops and source QPS rises.
- Total Redis memory looks fine while one shard or tenant hogs most capacity.
- Every deploy, failover, flush, or eviction wave triggers a cold-miss surge and cache stampede onto the database.
- Metrics embed raw queries/keys or IDs, exploding time series and **overloading the observability stack too**.

This pitfall is more than "forgetting to set `maximumSize`." You must distinguish **how many entries are kept**, **how many bytes each entry consumes**, **how many variants can be generated**, and **the reuse value of each entry**.

### 1.2. Lesson Scope

Running sample system throughout:

- 8 Spring Boot pods, each with its own Caffeine L1.
- Shared Redis L2, with PostgreSQL or a search index as the data source.
- Caches for `ProductCard` (entity), `QueryPage` (filtered/sorted list), and `NotFound` (negative results).
- Keys depend on trusted tenant, locale, currency, price tier, schema version, and filters that actually change output.
- Domain-event invalidation runs after DB commit.

In practice, capacity, RPS, and TTL figures here are **illustrative examples**, not production defaults. Set bounds based on your own system's size histograms, hot working set, source capacity, freshness SLOs, memory overhead, and failure tests.

### 1.3. Learning Outcomes

After this lesson, learners will be able to:

1. Recognize caches with **unbounded key cardinality**, even when TTL is finite.
2. Estimate the footprint of Caffeine L1 × pod count and Redis L2 × replication.
3. Choose appropriate `maximumSize`, `maximumWeight`, admission policies, TTLs, and per-key size limits.
4. Configure Redis `maxmemory`/eviction policies and distinguish out-of-memory behaviors.
5. Control query/cardinality explosions, multi-tenant fairness, and negative-caching costs.
6. Design metrics/alerts, source protection, controlled load tests, and eviction/OOM runbooks.
7. Avoid boosting hit rates by keeping wrong-scoped or expired entries.

## 2. Distinguishing Key Count, Capacity, Working Set, and Churn

A cache with 100,000 keys is not necessarily larger than one with 2,000 keys: an entry might be a 500-byte DTO, whereas a `QueryPage` might carry hundreds of thousands of IDs or multi-MB blobs.

| Term | Practical Definition | Operational Question |
| --- | --- | --- |
| **Entry/key count** | Number of currently resident cache entries | How many entries are stored? |
| **Value bytes** | Serialized or in-memory payload size | How many bytes does one entry take? |
| **Total retained memory** | Payload + key + metadata + allocator/runtime overhead | How much RAM does Redis/heap truly use? |
| **Key cardinality** | Number of distinct keys producible over a window or input space | How big is the variant space? |
| **Key churn** | Rate of new keys entering and expiring/evicting | Are one-off keys pushing out the hot set? |
| **Hot working set** | Set of keys accessed repeatedly in the window of interest | How much memory delivers most hits? |
| **Admission** | Decision on whether to store a newly loaded value | Is every miss worth caching? |
| **Eviction** | Removing entries to free capacity | Which entries leave when the cache is full? |
| **Expiration** | Entry ceases to qualify by time/policy | How long is a value valid? |
| **Invalidation** | Proactive revocation because business state changed | When source updates, which keys must be removed/revalidated? |
| **Quota** | Limit by service, tenant, region, or operation | Who gets to consume how much capacity? |

### 2.1. A System Can Have "Few Keys" Yet Still Lose Control

~~~text
productCard cache:
  100,000 entries × 0.8 KiB payload ≈ 78.1 MiB payload

queryPage cache:
  2,000 entries × 300 KiB payload ≈ 585.9 MiB payload
~~~

These figures **exclude** key strings, metadata, Java object overhead, Redis allocator overhead, fragmentation, and replication. Setting `maximumSize(20_000)` on `QueryPage` can still be dangerous if single entries are unusually heavy.

### 2.2. "Current Keys" Differs From "Keys Created Over Time"

A keyspace might hold only 10,000 keys at any instant yet churn through millions of keys per hour from arbitrary filters. With short TTLs or heavy eviction, **current key count** can look normal while:

- Cache fills and serialization burn CPU, network, and memory allocators.
- The database/source suffers continuous misses.
- Redis writes, replication, and AOF churn climb.
- Hot entries get evicted repeatedly and have to be reloaded.

Track **new-key admission rate**, unique-key estimates over sliding windows, eviction/expiration rates, and source loader QPS—not merely `estimatedSize` or `DBSIZE` gauges.

### 2.3. High Cardinality Is Not Always a Bug

A 50-million-product catalog legitimately has a huge identity keyspace, yet its **hot working set** may be just a few thousand products bounded by admission/eviction. Conversely, just 5,000 variants of a 1 MB query can blow through a pod's RAM budget.

Start analysis from the **reuse distribution and size distribution**, rather than asserting every system must stay under an arbitrary key count.

## 3. Why TTL Does Not Replace Capacity Limits

TTL answers "**how long can a value be kept/treated as fresh?**", whereas capacity answers "**at one moment, how many resources may the system hold at most?**" These are two independent questions.

### 3.1. Back-of-the-Envelope Model for Key Churn

Suppose an API receives `λ = 3,000` new mostly unique keys/second, average serialized size `s = 2 KiB`, and TTL `T = 600 seconds`. Ignoring evictions, source updates, and overhead, and assuming steady traffic/sizes:

\[
N_{\mathrm{live}}\approx\lambda T
=3{,}000\times600=1{,}800{,}000\text{ keys}
\]

\[
M_{\mathrm{payload}}\approx N_{\mathrm{live}}s
=1{,}800{,}000\times2\text{ KiB}
\approx3.43\text{ GiB}
\]

**Even a 10-minute TTL produces over three GiB of payload** under these conditions. Key/allocator/metadata overhead and replication make total memory significantly larger.

If TTL drops to 60 seconds, the model drops to ~0.34 GiB of payload, yet source/cache writes can stay at 3,000/s with high key churn; shrinking TTL can **raise miss rates** and reduce hit value. Therefore, never tune TTL in isolation.

### 3.2. Long TTL and Eviction Are Different Tools

| Mechanism | Solves | Does Not Solve |
| --- | --- | --- |
| Short TTL | Caps retention time and stale window | Cannot bound peak bytes if key creation rate surges |
| L1 `maximumSize` | Caps entry count in a single cache | Cannot cap a single oversized value |
| L1 `maximumWeight` | Uses estimated weights to bound footprint | Does not directly measure exact heap size/GC |
| Redis `maxmemory` + eviction | Caps Redis memory per policy | Does not enforce fair per-tenant/region quotas |
| Per-entry size limit | Blocks one oversized payload | Does not block millions of tiny entries |
| Admission policy | Skips caching low-reuse entries | Does not guarantee freshness or tenant scope |
| Per-tenant quotas | Prevents one tenant from monopolizing | Does not replace total process/server limits |
| Rate limits/validation | Blocks arbitrary key creation floods | Does not replace capacity/eviction |

### 3.3. Expiration Does Not Mean Memory Is Reclaimed Immediately

**Caffeine:** expired entries may be purged during reads, writes, or maintenance; `estimatedSize()` does not guarantee exact usable entry counts at every instant. Monitor evictions/removals, heap, and GC alongside policy.

**Redis:** TTL expiration uses both passive and active mechanisms; an expired key does not imply every byte is freed at the exact deadline millisecond. `used_memory`, `expired_keys`, and `evicted_keys` have distinct semantics, and `maxmemory` is not TTL.

**Browser/CDN:** copies obey their own storage rules; Redis `DEL` or Caffeine eviction does not delete copies in browsers or CDNs.

### 3.4. TTL Does Not Prevent Hot-Key Stampedes

If 1,000 requests arrive right after a hot key's TTL expires, multiple pods can miss together. TTL jitter spreads synchronized expirations somewhat, yet does not replace **per-key coalescing, bounded source concurrency, or source deadlines**. Large capacity likewise cannot prevent stampedes after flushes, new-namespace deploys, or Redis failovers.

## 4. Cascading Consequences: A Cache Can Make the System Slower Than No Cache

An oversized or high-churn cache triggers multi-stage cascading effects:

~~~mermaid
flowchart TD
    A["Query/key cardinality rises"] --> B["Many single-use entries"]
    B --> C["Cache fills, memory/serialization climb"]
    C --> D{"Is capacity bounded?"}
    D -->|No| E["Heap/OOM or Redis memory pressure"]
    D -->|Yes| F["Eviction/admission churn rises"]
    E --> G["Restarts / cold cache"]
    F --> H["Hot entries get displaced"]
    G --> I["Source misses surge"]
    H --> I
    I --> J["DB QPS/p99/pool wait climb"]
    J --> K["Retries/stampedes degrade API SLO"]
~~~

### 4.1. JVM: Heap Limits Do Not Automatically Bound a Cache

When a `ConcurrentHashMap` retains object references indefinitely, GC cannot reclaim them because they stay reachable. JVM `-Xmx` only stops total heap growth via an OOM crash—it is **not an eviction policy**. A pod's container memory limit also holds metaspace, native buffers, thread stacks, direct memory, and JIT/runtime overhead; running heap close to `-Xmx` can trigger a container OOMKill before the JVM even handles it.

### 4.2. Redis: maxmemory Can Turn Cache Write Errors Into Request Errors

If Redis runs `noeviction` and exceeds its memory budget, writes needing more memory fail. If the application treats cache `SET` as mandatory for completing a GET, or swallows errors and retries unboundedly, performance and availability plummet. If the same Redis also stores sessions, queues, or irreplaceable state, picking the wrong eviction policy can cause damage **worse than a cache miss**.

### 4.3. Cache Pollution Causes Source Amplification

A long-tail query cached despite never being read again wastes RAM and displaces hot `ProductCard`s from Caffeine. Subsequent hot requests miss and hit Redis/DB. Thus "holding more data" in cache does not automatically mean a faster API.

### 4.4. Multi-Pod and Shared Resources

With 8 pods, `maximumSize=50,000` per pod does not mean the cluster holds only 50,000 local entries. If pods cache disjoint keys, total **entry slots** across the fleet reach up to 400,000; if they cache the same hot values, total heap copies across the fleet are still up to 8x. Redis L2 and replicas hold their own copies too. Capacity planning must calculate **total fleet footprint and each failure domain**, not just one cache object.

## 5. Diagnosing Key Cardinality Explosion From the API Contract

A valid cache key must include every parameter that changes the output. Yet that does not mean **every parameter combination deserves to be cached**. A search API with millions of valid variants needs admission policies and quotas alongside canonical keys.

### 5.1. Combinatorial Products Grow Fast Enough

Suppose an endpoint allows:

~~~text
12 categories
8 sort modes
4 locales
3 currencies
50 permitted pages
6 price tiers
~~~

Theoretical combinations:

\[
12\times8\times4\times3\times50\times6
=345{,}600\text{ keys}
\]

That excludes brand filters, arbitrary price ranges, attributes, search keywords, cursors, and tenants. With continuous price inputs, dynamic timestamps, or unique cursors, the keyspace becomes **practically infinite** even across valid requests.

### 5.2. Parameter Order: Two Different Keys Producing the Same Result

~~~text
GET /products?category=ssd&brand=A&brand=B&sort=price
GET /products?sort=price&brand=B&category=ssd&brand=A
~~~

If `brand` is defined as a **set filter**, both requests should canonicalize to the same business query identity. Conversely, if filter order carries meaning in the app, never sort arbitrarily. Key canonicalization and origin parsing must agree on case, Unicode, defaults, duplicate parameters, and encoding.

A `KeyGenerator` using the raw query string often creates **multiple keys for the same result**; conversely, dropping currency or tenant to shrink cardinality creates **cache poisoning / cross-tenant leaks**. Distinguish:

- **Valid cardinality reduction:** normalizing *equivalent* representations.
- **Invalid cardinality reduction:** merging requests for *different representations*.

### 5.3. Keys Containing Timestamps or Request IDs

~~~text
BAD:
  product:P123:requestedAt=2026-12-05T10:20:01.001
  product:P123:requestedAt=2026-12-05T10:20:01.002

GOOD:
  publicProduct:v4:<trustedScope>:P123
~~~

If `requestedAt` does not affect the source projection, exclude it from the key. If a report **truly depends on time**, use business-defined time buckets or source snapshot generations with explicit bounds and freshness—never drop a required business dimension just to boost hit ratios.

### 5.4. Optional, Default, and Null Values Create Hidden Variants

~~~text
?sort=
?sort=default
(sort omitted)
?sort=price_asc
~~~

Where the app treats omitted `sort` and `sort=default` identically, the key builder should unify them. Likewise for `page=1` vs. default page, allowlisted `currency=vnd`/`VND`, locale canonicalization, integer/decimal price bounds, and duplicate params. Still, `null` vs. empty string can denote distinct business states; verify with tests.

### 5.5. Key Size Counts Toward Capacity Too

A 1 KB Redis key per long query burns substantial memory and network bandwidth even for a 200-byte value. Keys embedding raw filter JSON also leak sensitive identifiers into Redis key listings, traces/logs, and metrics. Serialize a canonical descriptor and **hash it strongly enough** to produce a compact suffix, paired with schema version/namespace and practical collision safeguards.

Hashing does **not reduce logical key count**: one million distinct query descriptors still generate one million hashes. Hashing also does not provide tenant scope, ACLs, or privacy if other metadata is still logged.

### 5.6. Risk Table by Key Type

| Region | Cardinality Pattern | Suggested Capacity / Admission |
| --- | --- | --- |
| ProductCard by trusted ID | Many IDs, Zipf hot set | Bounded Caffeine size/weight; Redis TTL/capacity |
| Popular categories | Small cardinality, high reuse | Cache well with clear TTL/invalidation |
| Arbitrary full-text search | Near one-off for long/random queries | Selective caching / hot-query threshold |
| High-page-number query pages | Deep pages rarely reused | Cap page/pageSize, skip caching deep pages |
| Per-user dashboard | Many users, private values | Consider bypassing shared cache or per-scope quotas |
| Negative NotFound on arbitrary IDs | Prone to enumeration / high cardinality | Bounded short TTL, admission/rate limiting |
| Timestamped reports | Many time buckets | Coarse buckets if semantics permit; cap windows |
| Image/media blobs | Few keys, huge values | Size limits, dedicated CDN/object storage, skip JVM cache |

## 6. Design a Memory Budget Before Picking Any Threshold

Do not copy `maximumSize=100_000` from a blog post as a default. Work backward from **per-pod and per-Redis-instance budgets**, measuring payload size distributions, hot-set reuse, and overhead.

### 6.1. Estimating Caffeine Footprint per Pod

\[
M_{\mathrm{L1}}\approx
\sum_{i\in\mathrm{entries}}
\bigl(M_{\mathrm{key},i}
+M_{\mathrm{value},i}
+M_{\mathrm{entryOverhead},i}\bigr)
\]

With a simplified estimate:

~~~text
JVM -Xmx:                          1,536 MiB
Other app heap and GC headroom:    1,300 MiB
L1 target budget:                    236 MiB

Observed median entry retained size: 1.5 KiB
Observed p95 entry retained size:     5.0 KiB
~~~

Using an assumed 2.5 KiB/entry average, 60,000 entries cost roughly 146.5 MiB in raw entry estimates (before modeling error/overhead), making it safer than 150,000 entries. Yet Java per-object memory cannot be reliably calculated from `UTF-8 JSON length`: `String`/`Map`/`List` references, object headers, alignment, and GC live-data overhead vary; use heap profiling and realistic load tests.

### 6.2. Tie `maxSize` to the Working Set

If 30,000 hot `ProductCard`s generate 85% of entity traffic, there is little reason to hold 500,000 long-tail cards in L1. A bounded cache with `maximumSize=40,000` and sound admission can achieve a better hit rate than an unbounded cache on a small pod because it avoids degrading heap/GC.

Still, shrinking a cache too far carries a cost: evictions climb, driving up Redis L2 QPS and DB load. Optimize using a **hit-rate curve against budget** rather than minimizing memory blindly.

### 6.3. Value Sizes Have Heavy Tails

If QueryPage p99 is 500 KiB while the median is 2 KiB, averages mask rare huge entries. Collect histograms for:

- Serialized bytes (Redis).
- Estimated retained heap weight (Caffeine).
- Largest accepted and rejected entry sizes.
- Key byte lengths.
- Batch sizes, page counts, and cursor counts.

Enforce a **per-entry maximum** to block anomalous values even when total cache capacity has room. For instance, skip L1 for any QueryPage over 128 KiB and serve from source or another suitable store per policy.

### 6.4. Multiple Pods and Redis Replicas

Across 8 pods, a 200 MiB L1 budget per pod consumes up to **1.6 GiB fleet-wide** when full. A 4 GiB primary Redis dataset with one replica consumes roughly **8 GiB of data memory across nodes**, before client/output buffers, replication backlogs, persistence/OS overhead, and fragmentation. In Redis Cluster, each primary enforces its own `maxmemory`/policy; never treat total cluster capacity as available to a single hot shard.

This is a **multi-machine footprint**, not a single heap. Every failure domain needs headroom for failovers, restarts, loader bursts, and normal growth.

### 6.5. Source Budget Is Capacity Too

Keeping 80 MiB of cache instead of 200 MiB might triple DB QPS. Therefore, evaluate every capacity decision alongside:

~~~text
API RPS + p95/p99
L1/L2 conditional hit ratios by region
Source loaders/s and DB statements/s
Pool saturation and query p99
Caffeine heap/GC/eviction
Redis used_memory/eviction/write errors/replica lag
Value size distribution and admission rate
Freshness/scope violations (must stay within contract)
~~~

## 7. Caffeine L1: `maximumSize` for Small, Uniform Entries

Caffeine provides an in-process cache with effective admission/eviction policies. **Set explicit limits per region**; never use an unbounded `ConcurrentHashMap` and hope GC rescues you.

### 7.1. Native Bounded Caffeine Cache

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record ProductKey(String tenant, String productId, String locale) {}
record PublicProductCard(String productId, String displayName, long priceMinor) {}

final class ProductCardLocalCache {
    private final Cache<ProductKey, PublicProductCard> cache =
        Caffeine.newBuilder()
            .maximumSize(40_000)
            .expireAfterWrite(Duration.ofSeconds(20))
            .recordStats()
            .build();

    PublicProductCard getIfPresent(ProductKey key) {
        return cache.getIfPresent(key);
    }

    void put(ProductKey key, PublicProductCard value) {
        cache.put(key, value);
    }
}
~~~

This snippet **omits key dimensions** like price tier/currency outside the demo; production keys must include every dimension affecting projection, with `tenant` drawn from trusted context. `maximumSize(40_000)` bounds entry count by policy, **not exact resident heap bytes** at every nanosecond. Caffeine's policy (commonly described as **Window TinyLFU**) retains high-reuse entries, yet still requires testing on real workloads.

### 7.2. When Is `maximumSize` Appropriate?

- Values have relatively uniform sizes.
- Per-entry retention cost is predictable.
- The cache region has many keys yet a bounded hot working set.
- Indirect control over total bytes is acceptable.

Never reuse the same `maximumSize` for tiny `ProductCard`s and multi-MB report payloads. `maximumSize=10_000` can be a few MiB in one region and tens of GiB in another.

### 7.3. Do Not Assume `@Cacheable` Auto-Configures `maximumSize`

With Spring Cache, writing `@Cacheable(cacheNames="products")` does not automatically create capacity limits. Inspect whether the active provider is `CaffeineCacheManager`, Redis `CacheManager`, `ConcurrentMapCacheManager`, or another manager; each has different semantics.

### 7.4. Observe Evictions Accurately

Caffeine `recordStats()` reports hits/misses/loads/evictions for instrumented lookups/loaders. `evictionCount` must not be interpreted as **all TTL expirations** or domain invalidations. To separate capacity, expiry, and explicit removals, use removal listeners or application instrumentation and check version semantics.

### 7.5. Capacity Does Not Replace Freshness

`expireAfterWrite(Duration.ofSeconds(20))` bounds how long an entry sits **after being written to L1**. If L1 loads a Redis snapshot already 19 seconds old with 1 second left before its source deadline, a 20-second L1 lifetime is too long without guards:

~~~text
sourceReadAt = T0
freshUntil   = T0 + 20s
Redis L2 hit at T0 + 19s
Caffeine L1 put at T0 + 19s
~~~

The serve path must enforce **absolute `freshUntil`** via per-entry expiration, plus value/authorization/revision validation. Never extend L1 TTL past the source's truth.

## 8. Caffeine `maximumWeight`, Value Size Gates, and Mutable Objects

When entry sizes vary widely, `maximumWeight` with a `weigher` models capacity more faithfully than entry counts.

### 8.1. Weighted Cache for QueryPage

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

record QueryPageKey(String canonicalQueryHash) {}
record QueryPageValue(String json, int encodedBytes) {
    static QueryPageValue fromJson(String json) {
        int size = json.getBytes(StandardCharsets.UTF_8).length;
        return new QueryPageValue(json, size);
    }
}

final class QueryPageLocalCache {
    static final int MAX_ENTRY_BYTES = 128 * 1024;
    private final Cache<QueryPageKey, QueryPageValue> cache =
        Caffeine.newBuilder()
            .maximumWeight(64L * 1024 * 1024)
            .weigher((QueryPageKey k, QueryPageValue v) ->
                Math.max(1, v.encodedBytes()))
            .expireAfterWrite(Duration.ofSeconds(15))
            .recordStats()
            .build();

    void putIfEligible(QueryPageKey key, QueryPageValue value) {
        if (value.encodedBytes() <= MAX_ENTRY_BYTES) {
            cache.put(key, value);
        }
    }
}
~~~

`maximumWeight(64 MiB)` here **estimates total serialized JSON bytes** of values rather than exact retained JVM heap. `String`, object headers, keys, metadata, and allocator overhead consume extra RAM. `MAX_ENTRY_BYTES` also rejects oversized results prior to admission.

**Never configure both `maximumSize` and `maximumWeight` on the same builder**: they represent distinct maximum-capacity models. Choose one and test its limits.

### 8.2. Weighers Do Not Auto-Update After In-Place Mutation

Caffeine evaluates weight when entries are created or updated via cache operations—**it does not continuously re-measure objects if callers mutate them internally**. Storing a mutable `List` and appending 100,000 IDs leaves the recorded weight completely stale.

~~~java
// BAD if the cache holds the same mutable List:
List<String> ids = cache.getIfPresent(key);
ids.addAll(moreIds); // memory grows without Caffeine reweighing
~~~

Use immutable DTOs, `List.copyOf`, defensive copies, or immutable serialized values. In `QueryPageValue` above, `String` is immutable; if using `byte[]`, clone or prevent caller mutation.

### 8.3. Never Return Weight 0 for RAM-Consuming Entries

A weigher returning 0 for thousands of entries renders a "64 MiB" cap meaningless. Return positive weights accounting for estimated overhead or size buckets; guard against `int` overflow on huge values via early per-entry gates rather than casting into negative or tiny weights.

### 8.4. Size Gates Have Business Meaning

A 20,000-product search response should not be cached as one giant blob for a single hit. Bound `pageSize`, max IDs, and response bytes, and split **query result ID lists** from **entity caches** if needed—keeping limits and source protection on both regions.

### 8.5. Eviction Tests Should Not Assert Specific Victims

Caffeine's admission/eviction uses heuristics; assert **bounded capacity and stable hot-set retention** rather than exact victim identity unless explicitly guaranteed. Use fake tickers for expiration, synthetic sizes for admission gates, and heap profilers for footprint.

## 9. Spring Cache: Avoid Assuming "Annotated Means Bounded"

A common production bug is verifying `@Cacheable` hits in a test without checking which provider and capacity policy actually run in production. Some map-backed default managers have no size eviction at all.

### 9.1. CaffeineCacheManager Bounding a Single Region

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
@EnableCaching
class BoundedProductCacheConfiguration {
    @Bean("productCardCacheManager")
    CaffeineCacheManager productCardCacheManager() {
        CaffeineCacheManager m =
            new CaffeineCacheManager("productCard");
        m.setCaffeine(
            Caffeine.newBuilder()
                .maximumSize(40_000)
                .expireAfterWrite(Duration.ofSeconds(15))
                .recordStats()
        );
        return m;
    }
}
~~~

This creates a **Spring-managed Caffeine L1-only cache**. With Redis L2, you need explicit two-tier orchestration or a composite `Cache` with well-defined policies; adding a second Redis `CacheManager` bean **does not automatically wire** `L1 → L2 → source`. When multiple beans share a type, specify `cacheManager` explicitly and test runtime wiring.

### 9.2. @Cacheable With Canonicalized Keys

~~~java
@Cacheable(
    cacheManager = "productCardCacheManager",
    cacheNames = "productCard",
    key = "@cacheKeys.productCard(#scope, #productId)"
)
public PublicProductCard getCard(
    TrustedScope scope, String productId
) {
    return source.readPublicCard(scope, productId);
}
~~~

`TrustedScope`, `cacheKeys`, and `source` are application abstractions. Resolve tenant/scope from verified authentication/authorization paths—never raw headers. `@Cacheable` can **skip the method body on hit**, so authorization placed solely inside the method will not run on every request. For private or permission-sensitive outputs, enforce guards prior to cache lookup or bypass shared caches per policy.

### 9.3. Two Regions Need Two Distinct Policies

~~~text
productCard:
    maximumSize 40,000
    expireAfterWrite 15s

queryPage:
    maximumWeight 64 MiB (approx)
    per-entry max 128 KiB
    no-cache for deep pages / one-off queries
    expireAfterWrite 10s
~~~

Do not apply a single `maximumSize=40_000` builder across both and consider capacity solved: `QueryPage` has a different size distribution. Use separate `CaffeineCacheManager` beans or register per-region native caches within one manager if supported, verifying with integration tests.

### 9.4. @Cacheable(sync=true) Does Not Fix Every Burst

`@Cacheable(sync=true)` coordinates loading depending on the provider and method constraints; it **does not create distributed single-flight across eight JVMs**, does not shrink unique key count, and sets no total memory cap. Multi-tier caches still require source-loader and Redis error budgets.

### 9.5. Self-Invocation Can Mislead Observations

In Spring proxy mode, calling `this.getCard(...)` within the same bean bypasses the caching interceptor. When hit rates look low, verify actual method invocation, `CacheManager`, cache names, and SpEL keys. **Do not enlarge capacity** when the annotation is simply not firing.

## 10. Redis L2: `maxmemory` and Eviction Policy Selection

Redis enforces bounds at the **server/instance level** (per node/shard in Cluster), unaware of Spring cache regions or tenant budgets. Policies suitable for a pure-cache Redis instance differ from those for instances also holding sessions, queues, or durable state.

### 10.1. Example Redis Config for Cache-Only Deployments

~~~conf
# Policy example only; size to real memory and failover headroom.
maxmemory 4gb
maxmemory-policy allkeys-lfu
~~~

`allkeys-lfu` lets Redis select victims across all eligible keys using **frequency estimates** (approximated, not exact global LFU). For pure caches, `allkeys-lru`, `allkeys-lfu`, or alternatives depend on workload; sampling, overhead, and details vary by Redis version, so load-test.

**Never change `maxmemory-policy` on a shared Redis instance** that also holds sessions, locks, streams, queues, or non-evictable state. Losing a pure cache entry triggers a source reload; evicting critical state breaks business correctness.

### 10.2. Common Policy Semantics

| Policy | High-Level Behavior | Risks to Understand |
| --- | --- | --- |
| `noeviction` | Refuses to evict when `maxmemory` is reached; memory-growing writes fail | Requires handling SET errors and source pressure |
| `allkeys-lru` | Evicts approximately least-recently-used keys across entire keyspace | One-off keys can still cause churn |
| `allkeys-lfu` | Evicts approximately least-frequently-used keys | Hot-set protection depends on workload/tuning |
| `allkeys-random` | Picks victims nearly randomly | May evict hot keys |
| `volatile-lru` | Considers only keys with expirations, by recency | Keys without TTL are never evicted |
| `volatile-lfu` | Considers only keys with expirations, by frequency | Must confirm TTLs exist on cache keys |
| `volatile-ttl` | Evicts keys with shortest remaining TTL | Ignores reuse and source cost |
| `volatile-random` | Random among expiring keys | Poor hot-set protection |

"Volatile" means keys carrying expiration metadata, **not** recently modified keys. Without enough expiring keys, `volatile-*` policies fail to find victims and writes still error out.

### 10.3. `maxmemory` Does Not Guarantee RSS Stays Under Limit

Redis `used_memory`, allocator resident memory, fragmentation ratios, client/output buffers, replication backlogs, and persistence buffers are accounted for differently. Certain replication/persistence memory sits outside eviction targets; forks, snapshots, and AOF rewrites add extra pressure. Monitor **RSS and OS/container limits with headroom**, not only `used_memory/maxmemory`.

### 10.4. Inspecting via Redis INFO

In an authorized environment:

~~~redis
INFO memory
INFO stats
INFO keyspace
INFO replication
INFO clients
~~~

Minimum signals to watch:

- `used_memory`, `used_memory_rss`, `maxmemory`, and fragmentation.
- `evicted_keys` separate from `expired_keys`.
- `keyspace_hits` and `keyspace_misses` are server-wide Redis stats, **not per-application cache hit ratios**.
- `total_error_replies` or client write errors, Redis GET/SET p95/p99.
- `connected_clients`/blocked clients, network bytes, role/replica lag.
- Per-region key counts if safe telemetry exists—avoid unbounded scans.

Inspect a single key in a lab:

~~~redis
MEMORY USAGE catalog:productCard:v4:TEST_KEY
TTL catalog:productCard:v4:TEST_KEY
~~~

`MEMORY USAGE` estimates Redis memory for a key; it does not replace full-instance profiling or JVM heap measurement. `TTL` returns sentinel values for missing or non-expiring keys; never mistake `-1` for "safely bounded."

### 10.5. Redis Cluster and Replication

Each primary/shard experiences independent memory pressure; one hot shard can evict or fail writes before other shards fill up. Replication duplicates the dataset across replicas; failovers under async replication can roll back cached state relative to source revisions. Dashboards must track **per-shard** memory, evictions, ops, client errors, and replica lag; fleet averages hide hot shards.

### 10.6. When Cache SET Fails

~~~text
GET cache:
  HIT valid -> serve.
  MISS -> bounded source load.
  ERROR -> follow cache-unavailable policy.

Source succeeds:
  return value according to business contract.
  try best-effort cache SET with size/TTL limits.
  SET error -> emit metric, no infinite retry.
~~~

When a cache write fails, a valid source result should generally **not fail the business request** merely because caching failed (unless explicit semantics mandate cache persistence). Still, sustained write failures leave the cache cold and keep source load elevated; alert and throttle source pressure.

## 11. Shared Redis Capacity Is Not Per-Tenant or Per-Region Quota

`maxmemory=4gb` bounds Redis at the instance level yet does not stop Tenant B from issuing millions of one-off queries and crowding out Tenant A. A single tenant can consume RAM and evict other tenants' hot keys: **noisy neighbor**.

### 11.1. Three Levels of Limits

| Level | Example | Protects Against |
| --- | --- | --- |
| **Global physical bound** | Redis `maxmemory`, pod memory cap | Unbounded total memory growth |
| **Per-region capacity** | ProductCard 200 MiB, QueryPage 300 MiB target | One region monopolizing capacity |
| **Per-tenant budget** | Small tenant tier capped at a few thousand hot variants | Cross-tenant fairness and abuse |

Redis does not natively enforce "max keys for prefix `queryPage` = 20,000." True quotas need **explicit architecture**: dedicated instances/pools, scoped admission, or metadata accounting.

### 11.2. Do Not Rely on a Standalone Counter as a Strict Quota

Naive approach:

~~~text
INCR tenant:A:cache_count
SET tenant:A:queryKey ...
~~~

Counters **drift** whenever TTLs expire, Redis evicts, SETs fail, retries run, keys duplicate, or processes crash. Wrapping two commands in a transaction does not auto-decrement counters upon async expirations or evictions.

A true **hard quota** requires atomic accounting alongside admission/eviction **within a single authority**, or physically isolating resources per tenant/pool. Redis Cluster cross-slot keys and async failovers complicate this further; never pretend a cross-slot Lua script solves it universally.

### 11.3. Pragmatic Multi-Tenant Management

- **Service/namespace level:** measure memory/traffic and isolate critical workloads.
- **Tenant level:** bound query complexity, page sizes, request rates, and cached variant counts per window, favoring bounded admission.
- **Region level:** assign independent budgets to ProductCard, QueryPage, and NegativeResult.
- **Value level:** cap payload bytes and absolute freshness.
- **Source level:** enforce bulkheads, deadlines, and retry budgets so DB stays safe when quotas reject caching.

Where large customers require hard isolation guarantees, dedicated Redis instances/pools are often far more reliable than counting every key manually.

### 11.4. Schema/Key Versions Multiply Footprint

During rolling deployments, `productCard:v3` and `productCard:v4` coexist to support rollbacks. Ignoring **coexistence footprint** triggers Redis evictions as v4 warm-up pushes out v3 keys, turning a rollback into a cold stampede. Track bytes/keys per schema, cleanup timelines, and legacy readers; never run `FLUSHALL` to "free RAM" while rollback compatibility is still needed.

### 11.5. Quotas Must Account for Size and Value

Do not grant "every tenant exactly 100 keys" ignoring payload size and reuse: 100 small `ProductCard`s differ hugely from 100 huge `QueryPage`s. Resource budgets should reflect **bytes × lifetime, access rate, source cost, and business tier**, not raw key counts alone.

## 12. Cache Admission: Not Every Miss Deserves Caching

**Admission** decides whether a source-loaded result should enter the cache. Relying solely on post-write eviction still pays serialization and Redis `SET` costs while risking eviction of hot keys.

### 12.1. A Clear Admission Policy

~~~text
Cache if:
    representation safe for its scope
    AND source result has a valid freshness deadline
    AND serialized bytes <= per-entry limit
    AND query passes bounded complexity policy
    AND page/cursor depth within configured hot range
    AND region/tenant within allowed admission budget
Else:
    return correct source result WITHOUT cache put
~~~

Not every condition requires a real-time Redis key count. A rule like "cache only pages 1–3, filter count ≤ 5, payload ≤ 128 KiB" is far easier to verify than distributed exact counters/locks per variant.

### 12.2. Do Not Let Admission Break Correctness

**Not caching** means **still serving the correct result from source**, not returning an error or empty page. Never refuse to return page 50 because it isn't admitted to cache; if deep pages are disallowed, enforce that in API validation, not cache admission.

### 12.3. Frequency-Based Admission (Two-Hit / Sketch)

For high one-off query churn, caching only on the second appearance within a window (e.g., Bloom/Count-Min Sketch or TinyLFU-style admission) keeps single-use queries out of L2. Still, sketches add CPU/RAM/reset complexity and cannot replace **key canonicalization, per-entry byte caps, or source protection**.

## 13. Preventing Oversized Values Before Materializing Them in Heap

If an endpoint reads 50,000 rows, converts them into a 30 MB DTO, serializes JSON, and only *then* skips `cache.put` because `bytes > 128 KiB`, the JVM has already suffered allocation churn and GC pressure.

Protect upstream:

- Validate `pageSize` and query complexity at the API controller.
- Enforce `LIMIT` and selective column projections in SQL.
- Bound nested collection sizes in DTOs.
- Enforce max payload limits before building huge strings/byte arrays.
- Separate export/reporting endpoints from interactive cached APIs.

## 14. Query Pages, Deep Pagination, and Negative Caching

### 14.1. Search Result Pages Have High Cardinality and Complex Invalidation

A search page depends on filters, sort, pagination, tenant, visibility, currency, and index generation. One price drop can add a product to page 1 of a `price <= X` query. Keep search page TTLs short, enforce admission rules, and separate identity caching from query caching.

### 14.2. Admission Example for QueryPage

~~~text
cacheable:
    page in 1..3
    pageSize <= 50
    filterCount <= 5
    allowed sort modes
    valueBytes <= 128 KiB

not cacheable:
    deep page/cursor or ad-hoc query with low predicted reuse
~~~

"Not cacheable" can still be a **valid request** served from the source within its deadline. Never return page 3 instead of page 200 for cache budget reasons; if the API restricts pagination depth, enforce that via an explicit validation contract.

### 14.3. Illustrative Java Admission Policy

~~~java
record QuerySpec(
    int page, int pageSize, int filterCount,
    boolean privateProjection
) {}

final class QueryCacheAdmission {
    static final int MAX_PAGE = 3;
    static final int MAX_PAGE_SIZE = 50;
    static final int MAX_FILTERS = 5;
    static final int MAX_VALUE_BYTES = 128 * 1024;

    static boolean allow(QuerySpec q, int bytes, boolean fresh) {
        return !q.privateProjection()
            && fresh
            && q.page() >= 1 && q.page() <= MAX_PAGE
            && q.pageSize() >= 1 && q.pageSize() <= MAX_PAGE_SIZE
            && q.filterCount() >= 0 && q.filterCount() <= MAX_FILTERS
            && bytes > 0 && bytes <= MAX_VALUE_BYTES;
    }
}
~~~

This is a **cache admission decision**, not full API validation or complete source protection. Since materializing the result to measure `bytes` can still cost RAM, **cap page size and query complexity before loading the source**.

### 14.4. Negative Caches Are Vulnerable to Key Enumeration

~~~text
GET /products/guess-000001 -> authoritative NOT_FOUND
GET /products/guess-000002 -> authoritative NOT_FOUND
...
GET /products/guess-999999 -> authoritative NOT_FOUND
~~~

Caching every missing ID with a 24-hour TTL lets a client generate millions of negative keys. Even tiny entries consume key/metadata/TTL overhead and can displace hot values. Use **short negative TTLs**, rate limits, input validation, capacity bounds, and selective admission. Never cache `UNAVAILABLE`/timeouts as `NOT_FOUND`.

### 14.5. Query and Negative-Cache Invalidation

When a new product is created or becomes visible, cached `NOT_FOUND` and empty query pages become wrong. When a price drops, a product previously **absent from top-20** can enter top-20; invalidating only IDs already in that page misses it. Use domain dependency mapping, revision checks, and freshness-compliant TTLs rather than expecting eviction to fix business correctness.

### 14.6. Missing Cache Entry Does Not Mean Missing Source Data

If `QueryPage` is evicted for capacity, never assume "the query has no results." Redis MISS, Redis ERROR, source `NOT_FOUND`, empty query results, and source `UNAVAILABLE` are separate states. Conflating them is a common mistake when negative caching is added to cut DB QPS.

## 15. When Eviction Rises: Preventing Source Load Surges

Even properly configured capacity eviction can trigger **miss storms** under hot workloads or full-namespace version bumps. Bounding memory without protecting the source solves only half the problem.

### 15.1. Two Failure Loops

~~~text
Loop A — no capacity:
  unique keys -> heap/RSS grows -> GC/OOM -> pod restarts
  -> L1 cold -> DB spike

Loop B — too little capacity:
  evictions -> hot-key misses -> repeated source loads
  -> DB slows -> retries -> source overload
~~~

Balance **cache memory, source cost, and error budgets**. Never stretch TTL past hard freshness deadlines just to polish hit ratios.

### 15.2. Per-Key Single-Flight Is Only One Layer

Caffeine `LoadingCache.get(key)` or `@Cacheable(sync=true)` can coalesce same-key loads within one JVM depending on API/provider, **not across eight pods**. A cold Redis L2 can still overload the DB; you need a **global source concurrency/rate budget** even when local single-flight works.

### 15.3. Bounded Fallbacks

~~~text
On Redis HIT:
    validate schema/scope/source freshness, serve.

On Redis MISS:
    source loader only with concurrency permit/deadline.

On Redis UNAVAILABLE:
    mark error, do not count as clean miss.
    fallback only under endpoint policy/source budget.

On source overload:
    shed load / safe error or approved stale grace.
    never retry without budget.
~~~

If an endpoint requires current source authorization or pricing, stale grace may be forbidden; never use performance fallbacks to turn security or correctness issues into fast stale results.

### 15.4. TTL Jitter Remains Bounded by Source Deadlines

50,000 keys expiring together at minute 60 easily trigger spikes. Jitter helps break synchronized expirations, yet random TTLs must never surpass absolute `freshUntil`; prevent stale snapshots from being reused past deadline after late L1 promotion.

### 15.5. Selective Warm-Up, Not Filling With Cold Keys

After deploys, purges, or version bumps, warm the **hot working set** at a bounded rate rather than pre-warming 100% of the catalog. If 5,000 hot keys carry 80% of traffic, pre-warming 500,000 products will evict hot keys due to capacity limits. Measure warm-up time by API p99, per-region hit recovery, and source QPS—not by entry count nearing `maximumSize`.

### 15.6. Load Shedding Protects Availability Without Breaking Correctness

When source concurrency exceeds budget, returning 503/safe errors on some reads protects the whole service from collapsing under thousands of SQL queries. Pair SLO/feature policies with sensible retry-after/backoff; never silently return `200 OK` with wrong-scoped or expired cached data.

## 16. Observing Capacity: Do Not Plot Only One "Hit Ratio" Number

A cache with a 98% hit rate might hold 20 GiB of useless values; a cache with a 40% hit rate can be hugely valuable if every hit avoids a heavy query. Capacity dashboards must connect **cache state, size, key churn, source health, and API impact**.

### 16.1. Metric Contract per Region/Tier

The names below are **illustrative application-instrumented metrics**; not all appear automatically by enabling Spring Boot Actuator:

~~~text
cache_access_total{region,tier,result}
cache_admission_total{region,tier,outcome,reason}
cache_eviction_total{region,tier,cause}
cache_expiration_total{region,tier}
cache_entry_count{region,tier}
cache_estimated_weight_bytes{region,tier}
cache_key_size_bytes_bucket{region,le}
cache_value_size_bytes_bucket{region,le}
cache_unique_key_estimate{region,window}
cache_loader_total{region,source,result}
cache_loader_duration_seconds_bucket{region,source,le}
cache_source_inflight{region,source}
cache_fallback_total{region,cause,result}
cache_freshness_violation_total{region}
cache_scope_mismatch_total{region}
~~~

`*_bucket` metrics only exist when exported as **histograms** with configured buckets. `cache_unique_key_estimate` must be calculated via bounded methods like sampled keys or HyperLogLog—never inferred from `cache_entry_count`. Keep `window` as a static enum like `5m`/`1h`, never a dynamic timestamp.

### 16.2. Bounded Labels

Permitted:

~~~text
region = product_card | query_page | negative_lookup
tier = l1 | l2
outcome = admitted | rejected
reason = too_large | deep_page | private | no_reuse | quota
result = hit | miss | error | rejected_stale
~~~

**Never** place raw product IDs, user IDs, tenant IDs, full URL queries, cache keys, stack traces, or JSON values into Prometheus labels. A label carrying raw keys causes a cardinality explosion **inside the observability system itself**. Use redacted, sampled secure traces/logs to investigate individual keys.

### 16.3. Caffeine Tier

Caffeine `recordStats()` tracks hit/miss/eviction/load counts. Micrometer can bind native cache stats (e.g., via `CaffeineCacheMetrics`), though exact series names depend on binder/version/naming conventions; **verify actual `/actuator/prometheus` output** before writing PromQL.

Additional app metrics to capture:

- `estimatedSize()`/local cache size per region/pod.
- Weigher estimated weight (if custom accounting exists); Caffeine does not automatically report "retained heap bytes" from JSON size.
- Admission rejections prior to `cache.put`, including oversized payloads and deep pages.
- Query sizes and source load concurrency.
- JVM heap used/max, GC pauses, and process/container resident memory.

### 16.4. Redis Tier

Redis `INFO stats`/`memory` and exporters provide:

~~~text
used_memory / maxmemory
used_memory_rss / container memory limit
evicted_keys rate
expired_keys rate
keyspace_hits / keyspace_misses (server-wide)
SET errors, cache client timeouts
network in/out and replica lag
~~~

When Redis is shared across applications, `keyspace_hits` cannot isolate `ProductCard` vs. `QueryPage`; **the application needs its own per-region hit/miss metrics**. In Cluster mode, track per-primary/shard metrics rather than cluster averages.

### 16.5. API and Source

Correlate on the same timeline:

- API request throughput, p95/p99/error rates, and SLO burn.
- Loader invocations/s, source SQL QPS/p99, active connections/pool pending.
- Cache entry counts, evictions/expirations, admission rates, new-key churn.
- Heap/GC/OOM/restarts, Redis capacity, and write errors.
- Freshness/tenant-scope violations and invalidation lag.

If Redis evictions climb while source load/p99 stay healthy and hot hits hold steady, you may not need to page yet—check baselines and capacity forecasts. If evictions rise **simultaneously** with DB pool saturation and API errors, treat it as an active incident.

### 16.6. Measure Size Distributions Instead of Full-Value Logging

Histograms of serialized value bytes with sensible buckets (512 B, 2 KiB, 8 KiB, 32 KiB, 128 KiB, ...) catch payload heavy tails. Never log response JSON or key strings just to inspect sizes. For JVM retained heap, run a Java heap profiler in a safe environment with aggregate diagnostics instead of equating serialized bytes with object graph memory.

### 16.7. Missing Metrics Are a Telemetry Failure

If the Redis exporter or `/actuator/prometheus` fails to scrape, a chart showing `evicted_keys=0` can mean **no data**, not healthy Redis. Monitor `up` targets, sample freshness, dashboard no-data handling, and route alerts to the right owners.

## 17. Sample PromQL to Spot Limits, Churn, and Source Load

The queries below assume **you have instrumented custom metrics with these exact names/labels** and Prometheus scrapes them. For Redis exporters or Caffeine binders, inspect actual metric names before copying. Never assume series magically appear from `@Cacheable`.

### 17.1. L1 Valid Hit Rate per Region

~~~promql
sum by (region) (
  rate(cache_access_total{tier="l1",result="hit"}[5m])
)
/
sum by (region) (
  rate(cache_access_total{tier="l1"}[5m])
)
~~~

The denominator is **all L1 lookups**; if traffic is zero/absent, display N/A rather than assuming 100% hit.

### 17.2. L2 Conditional Hit Rate per Region

~~~promql
sum by (region) (
  rate(cache_access_total{tier="l2",result="hit"}[5m])
)
/
sum by (region) (
  rate(cache_access_total{tier="l2"}[5m])
)
~~~

L2 sees only lookups reaching Redis, typically L1 misses; display **L2 requests/s** alongside it so low-sample noise is obvious.

### 17.3. Admissions Rejected for Oversized Payloads

~~~promql
sum by (region) (
  rate(cache_admission_total{
    tier="l1",outcome="rejected",reason="too_large"
  }[5m])
)
~~~

If this spikes after an API adds a large media field, it signals a **value shape change**, not just keyspace cardinality. Check response/serialization and per-entry gates.

### 17.4. Entry Count and Unique-Key Churn

~~~promql
sum by (region) (
  cache_entry_count{tier="l1"}
)
~~~

Display `cache_unique_key_estimate` for the same region/window alongside it, yet **never sum HLL estimates blindly across pods** because keys overlap; fleet-wide unions require proper sketch merging or central telemetry. `cache_entry_count` is a point-in-time gauge whereas `cache_unique_key_estimate` counts distinct keys over a window—two distinct quantities.

### 17.5. Eviction Rate and Source Load

~~~promql
sum by (region,tier) (
  rate(cache_eviction_total[5m])
)
~~~

~~~promql
sum by (region) (
  rate(cache_loader_total[5m])
)
~~~

If both lines climb together while `RPS` stays flat, inspect capacity pressure and key churn. One source load can fire multiple SQL statements or batches, so watch actual DB QPS too. Never add Redis server evictions to application evictions as if they share units and coverage.

### 17.6. Redis Memory/Eviction

With a Redis exporter, series names **depend on exporter version**, e.g. `redis_memory_used_bytes` and `redis_memory_max_bytes`:

~~~promql
redis_memory_used_bytes
/
redis_memory_max_bytes
~~~

This ratio covers only Redis-reported memory; capacity alerts must also include RSS, container limits, replica buffers, and headroom. If `maxmemory=0` (unbounded in some setups), **avoid dividing by zero** and flag "unbounded configuration" for operators.

### 17.7. Source Loader Histogram p99

~~~promql
histogram_quantile(
  0.99,
  sum by (le,region) (
    rate(cache_loader_duration_seconds_bucket[5m])
  )
)
~~~

Works only when histogram buckets exist; never average per-pod p99s for fleet p99. Place API p99, source QPS, Redis memory, and Caffeine heap/GC on the same dashboard instead of treating one graph as the sole root cause.

### 17.8. Contextual Alerts

A rule like "`cache_entry_count > 10000`" is a false alarm if the designed `maximumSize` is 40,000. A meaningful alert combines:

~~~text
Redis/pod memory approaching approved budget
AND eviction or cache write failures / source pressure increasing
AND sustained impact or forecast source risk

OR hard correctness/scope violation even with good hit ratio
~~~

Base thresholds on **per-region/workload baselines**, minimum traffic floors, and SLOs, while keeping separate **zero-tolerance security/freshness alerts**.

## 18. Quantitative Case Study: Unbounded Cache Overloads Memory and Source

A team runs Spring Boot + Caffeine L1 + Redis L2. Initially, traffic is 1,000 eligible reads/s, with ~80% `ProductCard` hits in L1 and 90% L2 conditional hits on L1 misses, sending only ~20 logical loads/s to the database for this region. After adding free-form price filters, the query endpoint starts generating many **one-off `QueryPage` keys**.

### 18.1. State Before the Change

| Component | Illustrative State |
| --- | --- |
| ProductCard L1 | 30,000 hot entries, 80% hit |
| ProductCard L2 | 90% conditional hit |
| QueryPage | Popular filters only, ~5,000 keys |
| API p99 | 95 ms |
| Source loads | ~20/s for ProductCard (one lookup/request model) |
| Redis memory | Adequate headroom |
| Freshness/scope violations | 0 |

These are **simulated numbers**, not universal baselines.

### 18.2. The Change Causing QueryPage Explosion

Suppose 250 new unique query keys/s arrive, average 4 KiB serialized each, 1-hour TTL, with no size or admission caps. After 1 hour without eviction:

\[
N=250\times3{,}600=900{,}000\text{ keys}
\]

\[
M_{\mathrm{payload}}
=900{,}000\times4\text{ KiB}
\approx3.43\text{ GiB}
\]

Even on a 4 GiB `maxmemory` Redis, key and allocator overhead push it against the limit well before 900,000 entries. Under `allkeys-lfu`, Redis evicts to stay bounded, yet `QueryPage` admission, write/network churn, and source loads persist—the bug has not disappeared.

### 18.3. Contagion onto ProductCard

When `QueryPage` and `ProductCard` share a Redis eviction pool, large one-off keys raise hot `ProductCard` misses. In an illustrative post-pressure scenario:

~~~text
R  = 1,000 ProductCard lookups/s
H1 = 60% (L1 also under pressure/churn)
H2 = 50% (Redis L2 evictions)
~~~

\[
Q_{\mathrm{source}}\approx
1{,}000(1-0.6)(1-0.5)
=200\text{ loads/s}
\]

Compared to 20/s initially, that is **10x higher**. Numbers illustrate the relationship under clean misses and one key/request; real databases may also see batching, retries, or N+1 amplify load further.

### 18.4. Three "Fixes" and Their Side Effects

| Intervention | Expected Effect | Risk If Done Alone |
| --- | --- | --- |
| Lower query TTL from 1h to 1m | Cuts theoretical live key count | Misses, DB queries, and write churn can remain high |
| Raise Redis `maxmemory` from 4 to 8 GiB | Delays eviction and expands hot capacity | Raises cost; fails to fix low-reuse keys / unbounded growth |
| Add admission + max bytes + bounded regions | Drops one-off/deep/huge entries before caching | Too strict a policy raises source load; tune to hot set |

The third approach—combining **capacity limits**, source budgets, query validation, size gates, and eviction policies—addresses the **root cause** far better than endlessly buying RAM. Final tuning still relies on real workloads and freshness SLOs.

### 18.5. Ordered Improvement Rollout

1. **Contain:** cap per-entry/query-page sizes, restrict deep-page caching, and rate-limit abusive query variants without altering response semantics.
2. **Instrument:** track new-key admissions, rejection reasons, value sizes, memory, evictions, per-region hits/misses, source QPS, and p99.
3. **Bound:** set `ProductCard` Caffeine `maximumSize`, `QueryPage` `maximumWeight`, and Redis `maxmemory` for cache-only or partitioned workloads.
4. **Protect source:** add per-key coalescing, bulkheads, deadlines, retry budgets, and bounded warm-up.
5. **Compare:** run realistic hot/cold/query-tail workloads, verify correctness, and ramp canary traffic slowly.
6. **Tune:** pick limits using hit-rate-vs.-bytes curves and SQL cost while keeping rollback windows and memory headroom.

Never run `FLUSHALL` under pressure when the source is near capacity; doing so turns **partial eviction** into a **100% cold cache**.

## 19. Abuse Prevention: Key-Space Explosion Is a Security and Cost Issue

A client needs no injection exploit to exhaust capacity—just sending valid requests each producing a unique key suffices. This is **cache pollution / resource exhaustion**, distinct from cache poisoning (serving wrong-scoped content). Both bugs can appear together if a team "fixes cardinality" by stripping required identity dimensions.

### 19.1. Vectors to Audit

- Unbounded search string lengths or filter combinations.
- Arbitrary query parameters hashed straight into keys even when ignored by the response.
- Nearly infinite pagination, cursor, or timestamp cardinality.
- Negative caching for sequences of randomly guessed IDs.
- User-specific variants in shared Redis without quotas.
- Single tenants generating massive reports or blobs.
- Requests varying locale, currency, or price tier to bloat keyspace without rate caps.

### 19.2. Boundary Validation, Not Just Inside the Cache Builder

~~~text
validate:
  max query string length
  allowed filter fields and count
  allowed sort values and pageSize
  max page/cursor traversal cost
  date/time range and precision
  tenant/role from trusted context
  request rate/complexity budget

canonicalize:
  only truly equivalent representations

admit:
  only values within cache size/TTL/region policy
~~~

If massive inputs cause the app to build a 20 MB JSON blob before `putIfEligible` rejects it, memory safety still suffers. **Enforce request, source-result, and serialization size limits early in the pipeline**, not only at the final cache `SET`.

### 19.3. Never Merge Scopes to "Save Keys"

Never drop tenant, authorization class, currency, locale, or price tier from a cache key if it changes the output. One cross-scoped shared entry leaks tenant data or prices—far worse than memory pressure. If private responses blow up cardinality, **skip shared caching** for them.

### 19.4. Quotas Do Not Replace Authentication and ACLs

A Redis prefix `tenant42:...` does not stop a service holding general Redis WRITE credentials from writing into another tenant's namespace. Enforce Redis ACLs, network isolation, and trusted scope validation; quotas govern **consumption**, not integrity or confidentiality.

### 19.5. Observability Can OOM Too

A counter `cache_hit_total{key="full_query_user_input"}` creates millions of Prometheus/collector time series, spiking RAM, disk, and query costs. Use only low-cardinality labels (`region`/`tier`/`result`) and **sampled/redacted diagnostic traces** for single-key debugging. Never log raw authorization tokens or private query strings.

### 19.6. Responding to Suspected Abuse

Distinguish among:

- **Natural high cardinality** from feature growth or traffic-mix shifts.
- **Single-client/tenant abuse** from enumeration or replay.
- **Broken canonicalization** turning identical logical queries into multiple keys.
- **Untrusted key dimensions** like request IDs or timestamps making every key unique.

Verify with rates, sizes, traffic classes, and safe aggregated fingerprints rather than assuming an attacker without evidence. Complexity caps, quotas, admission rules, and service isolation help even when traffic is benign.

## 20. Capacity Benchmarking: Test Realistic Traffic Distributions and Failure Modes

A benchmark hammering 10 keys repeatedly against a 100,000-entry cache reports ~100% hit rate and completely misses unbounded cardinality bugs. Measure **hot/cold distributions, value sizes, miss costs, and peak memory** under varied conditions.

### 20.1. Four Minimum Workloads

| Workload | How to Generate | Behavior to Observe |
| --- | --- | --- |
| **Hot skewed / Zipf-like** | 80% of requests to 5% of keys | Admission/eviction protecting the hot set |
| **Uniform distinct** | Requests spread across huge keyspace | Capacity stays bounded; miss load may legitimately rise |
| **One-off query churn** | Every request brings new filter combinations | Admission rejection / cache pollution resistance |
| **Mixed heavy-tail payload** | Mostly 1–4 KiB, some 100–500 KiB | `maximumWeight`/per-entry gates and heap/RSS |

Use reproducible seeds/datasets with separate warm-up and steady-state windows; never average per-pod p95 histograms into a "fleet p95."

### 20.2. Failure Cases to Include

- Caffeine L1 restarts/scale-outs while Redis L2 stays warm.
- Cold/new Redis namespaces or targeted purges in test.
- Redis `maxmemory` eviction pressure and `noeviction` write errors.
- Redis timeouts/failovers with L1 hot and then cold.
- Slow PostgreSQL responses, near-full pools, and loader retries.
- Query parameter cardinality spikes after a feature-flag rollout.
- Outbox invalidations causing broad cold-cache waves.
- Value size growth after adding fields or bumping schema versions.

**Run fault injection only in authorized, isolated namespaces/instances**; never run production `FLUSHALL` or shrink `maxmemory` on a shared server.

### 20.3. Before/After Metrics to Compare

~~~text
API:
  RPS, p95/p99, availability, latency SLO violations

Cache L1:
  eligible lookups/s, valid hit/miss, entry count,
  evictions, estimated weight, heap/GC

Cache L2:
  conditional hit/miss/error, Redis GET/SET p99,
  used_memory/RSS, evicted_keys, expired_keys, write errors

Cardinality/admission:
  new unique keys/window (bounded estimate),
  admitted vs rejected count, rejection reason,
  value-size distribution

Source:
  loader attempts/s, SQL QPS, pool pending,
  source latency, retries, single-flight waiters

Correctness:
  source age/freshUntil, invalidation lag,
  scope mismatch, negative cache accuracy
~~~

### 20.4. Experiment to Discover Budgets Instead of Guessing

Hold one representative workload/skew steady and sweep parameters systematically:

~~~text
L1 productCard max entries: 10k, 20k, 40k
L1 queryPage max weight:   16, 32, 64 MiB
Redis cache-only maxmemory: budget A, B, C
Admission: all, bounded pages, hot-query threshold
~~~

For each setting, measure **hit-rate gain per extra MiB**, DB source reduction, API p99, Redis/heap headroom, and correctness violations. Never change every knob at once or you will not know what caused the shift.

### 20.5. PASS Criteria Must Include the Source

A cache passes only when:

1. Footprint stays within budget with headroom across steady, cold, and failover states.
2. No oversized value bypasses per-entry gates into L1/L2 outside policy.
3. The hot working set stays acceptably protected against query churn.
4. Source in-flight, DB QPS, and p99 stay inside safe budgets when misses/evictions rise.
5. API SLOs do not regress below owner-approved targets.
6. Zero stale reads past freshness budgets and zero cross-tenant/scope mismatches occur.
7. Dashboards and alerts diagnose pressure cleanly and enable safe rollback if a config regresses.

Checking only `cache.estimatedSize() <= maximumSize` verifies **one** invariant—not system efficiency or safety.

## 21. Regression Suite: Catching Unbounded Keys and Capacity Bugs

### 21.1. Test A — Caffeine `maximumSize` Does Not Grow Unboundedly

~~~text
Given: a test Caffeine cache with maximumSize=100.
When: 10,000 distinct keys are put under controlled conditions.
Then: after maintenance/cleanUp, estimatedSize is bounded.
Also assert: cache remains usable, no unbounded retained growth.
~~~

Do not assert which exact entry gets evicted since admission/eviction uses heuristics; test hot-set hit rates on representative workloads separately.

### 21.2. Test B — Caffeine `maximumWeight` and Oversized Values

~~~text
Given: a weighted cache with 1 MiB estimated weight budget,
       per-entry gate rejects values above 128 KiB.
When: several 200 KiB values arrive.
Then: application does not put those values into cache.
When: many allowed values arrive.
Then: total policy weight stays bounded after maintenance.
~~~

Profile actual heap if claiming retained memory bounds; `weigher` does not automatically capture JVM overhead.

### 21.3. Test C — Mutable Objects Skewing Weight

~~~text
Cache a mutable List of 10 IDs with weight based on its size.
Append 100,000 IDs outside cache.put.
Observe: retained memory grows without corresponding reweigh.
After fix: use immutable DTO/copy and rebuild on changes.
~~~

In regression suites, **never run hazardous mutations against production**; use isolated test fixtures asserting immutable exposure to demonstrate the shared-mutable-value failure mode.

### 21.4. Test D — TTL Alone Fails Under High Key Arrival Rates

~~~text
Generate a fixed rate of new distinct keys during TTL window.
Record unique keys/window and cache memory.
Assert: capacity/admission bounds remain effective
        even when new-key rate grows.
~~~

Compare against `N≈λT`, noting deviations from eviction, load failures, and maintenance.

### 21.5. Test E — Equivalent Queries Canonicalize to One Key

~~~text
category=ssd&brand=A&brand=B
brand=B&category=ssd&brand=A
~~~

If brand filter semantics form a set, assert identical canonical keys; if order matters, **never** collapse them.

### 21.6. Test F — Different Currency or Tenant Never Shares a Key

~~~text
tenant42 / VND / retail / P123
tenant99 / VND / retail / P123
tenant42 / USD / retail / P123
tenant42 / VND / partner / P123
~~~

Assert distinct cache identities whenever business representations differ, and test warm caches cross-tenant to rule out leaks. Never trade correctness for fewer keys.

### 21.7. Test G — Deep Pagination Bypasses Cache Yet Returns Correct Responses

~~~text
GET page=1, pageSize=20 -> admitted if other guards pass.
GET page=400, pageSize=20 -> valid request but not admitted.
GET pageSize beyond API limit -> request validation error.
~~~

Separate **API validation** from **cache admission**.

### 21.8. Test H — Negative Key Enumeration Enforces Quotas/Admission

~~~text
Send many distinct fake product IDs.
Source returns authoritative NotFound for test IDs.
Assert: bounded negative cache footprint, short TTL,
        no impact on hot productCard keys/source SLO.
~~~

Never treat timeouts as `NotFound`, and never store user-specific private absence under a public key.

### 21.9. Test I — Redis `allkeys-lfu` Under Memory Pressure

~~~text
Use isolated test Redis with maxmemory set and LFU policy.
Warm hot ProductCard keys.
Insert many one-off QueryPage keys.
Assert: memory bounded according to Redis policy;
        observe evictions, hot-hit behavior, source QPS.
~~~

Do not assert exact victim keys because eviction sampling and frequency counters depend on implementation.

### 21.10. Test J — Redis `noeviction` SET Failures

~~~text
Use isolated test Redis with maxmemory/noeviction.
Fill memory with test keys until write fails.
Assert: cache adapter counts write error, does not retry forever,
        valid source response remains correct when allowed,
        source concurrency/availability is protected.
~~~

### 21.11. Test K — Redis TTL Expiration Differs From Eviction

~~~text
Store test keys with short expiry and others with long TTL.
Exercise expiration and maxmemory pressure separately.
Assert: expired_keys vs evicted_keys trends are distinguishable,
        alert/runbook does not merge both causes.
~~~

### 21.12. Test L — Small L1 While L2 Is Warm

~~~text
Reduce L1 capacity in one test cohort.
Redis L2 stays warm.
Expect: L1 misses increase, Redis GETs increase,
        source loads may stay relatively low if L2 hit high.
~~~

Never conclude Redis is cold solely from Caffeine misses.

### 21.13. Test M — L1 and L2 Both Cold

~~~text
Start a new test cache namespace with no entries.
Load hot keys under bounded concurrency.
Assert: source loader attempts/DB pool within budget,
        coalescing and load shedding work,
        p99 recovers as hot set warms.
~~~

### 21.14. Test N — Redis Outage Must Not Count as MISS

~~~text
Inject Redis timeout to a test client.
Assert: cache result=error or unavailable, NOT miss;
        fallback policy respects source budget,
        no unapproved stale data is served.
~~~

### 21.15. Test O — TTL Reset From L2 to L1

~~~text
Source snapshot freshUntil=T0+20s.
At T0+19s populate L1 from L2, L1 TTL=15s.
At T0+21s request same key.
Assert: L1 cannot return snapshot as fresh after T0+20s.
~~~

### 21.16. Test P — Source Update Invalidation With Bounded Cache

~~~text
Product P999 enters a cached top-20 filtered/sorted page.
Assert: query membership/order updated under policy,
        even if old page did not contain P999.
~~~

### 21.17. Test Q — Multi-Tenant Noisy Neighbor

~~~text
Tenant A sends steady hot traffic.
Tenant B generates high-cardinality one-off query variants.
Assert: admission/quotas/isolation protect A within budget,
        Redis/heap remain bounded,
        source & API SLO do not collapse.
~~~

### 21.18. Test R — Observability High-Cardinality Leak

~~~text
Generate 10,000 distinct product IDs and long query strings.
Assert: metric label series remain bounded by region/tier/result;
        no raw key, token, email, product ID in metrics.
        scrape gaps are not interpreted as zero errors.
~~~

### 21.19. JUnit 5 Example: Entry Count Caps and Admission

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import org.junit.jupiter.api.Test;

class BoundedCacheContractTest {
    @Test
    void cappedEntryCountAfterMaintenance() {
        Cache<Integer, String> cache =
            Caffeine.newBuilder()
                .maximumSize(100)
                .recordStats()
                .build();

        for (int i = 0; i < 10_000; i++) {
            cache.put(i, "P" + i);
        }
        cache.cleanUp(); // force maintenance in test

        assertTrue(cache.estimatedSize() <= 100);
        assertTrue(cache.stats().evictionCount() > 0);
    }

    @Test
    void queryAdmissionRejectsHugeAndDeepPages() {
        QuerySpec valid = new QuerySpec(1, 20, 2, false);
        QuerySpec deep = new QuerySpec(400, 20, 2, false);
        QuerySpec privateQuery = new QuerySpec(1, 20, 2, true);

        assertTrue(QueryCacheAdmission.allow(valid, 2048, true));
        assertFalse(QueryCacheAdmission.allow(valid, 256_000, true));
        assertFalse(QueryCacheAdmission.allow(deep, 2048, true));
        assertFalse(QueryCacheAdmission.allow(privateQuery, 2048, true));
        assertFalse(QueryCacheAdmission.allow(valid, 2048, false));
    }
}
~~~

This is an **illustrative unit test**; `estimatedSize()` does not prove retained heap or Redis footprint. `cleanUp()` inspects post-maintenance state in tests rather than something the app calls after every `put`. Verify Redis `maxmemory`/evictions, JDK heap, Spring `CacheManager` wiring, and multi-pod source loads via **isolated integration/load tests**.

### 21.20. Fake Ticker Example for Expiration Separate From Capacity

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class LocalExpirationTest {
    @Test
    void entryExpiresWithoutWaitingInRealTime() {
        AtomicLong tickNanos = new AtomicLong();
        Cache<String, String> cache = Caffeine.newBuilder()
            .maximumSize(10)
            .expireAfterWrite(Duration.ofSeconds(10))
            .ticker(tickNanos::get)
            .build();

        cache.put("P123", "value");
        assertEquals("value", cache.getIfPresent("P123"));

        tickNanos.set(TimeUnit.SECONDS.toNanos(11));
        assertNull(cache.getIfPresent("P123"));
    }
}
~~~

Provider TTL tests check local expiration only; test business `freshUntil` separately, especially when loading already-aged entries from Redis. Never use long `Thread.sleep` calls to test TTL boundaries.

## 22. Comprehensive Lab: Rescuing a Catalog From an Unbounded Query Cache

### 22.1. Context

A catalog service runs:

- 8 Spring Boot pods, each with a 2 GiB container memory limit and `-Xmx1536m` JVM heap.
- `ProductCard`: median 1 KiB serialized, hot working set ~30,000 keys.
- `QueryPage`: median 4 KiB serialized, p99 350 KiB, many ad-hoc filters.
- Cache-only Redis L2 with planned 4 GiB `maxmemory` and one replica; PostgreSQL source budget ~120 logical reads/s for the target endpoint group.
- 1,000 eligible entity reads/s, with Caffeine/Redis baselines of 80% and 90% conditional hits.
- Negative lookups and query pages currently cache with a 1-hour TTL and **zero admission controls or max payload size**.
- After a feature rollout, unique query keys jump by 250/s, Redis evictions climb, API p99 spikes from 95 ms to over 400 ms, and pods suffer GC pressure.

This is a **hypothetical practice scenario**, not instructions to modify production configs directly. Test with synthetic tenant/product IDs and isolated Redis namespaces/instances.

### 22.2. Task A — Identify the Capacity Root Causes

Classify at least:

~~~text
1. Unbounded query permutations.
2. Huge page values.
3. Missing per-region and per-tenant budgets.
4. Negative-result key enumeration.
5. Cache value migration increases footprint.
6. Inadequate source protection during evictions.
7. Raw dynamic keys in observability labels.
~~~

Back every item with evidence rather than guesswork: query parsers/key builders, cache admission logic, Redis `INFO`, heap/GC, source QPS, per-region hits, and value-size histograms.

### 22.3. Task B — Compute Footprint and Working Set

At `250 new keys/s`, a 1-hour TTL, and 4 KiB average payload, compute `N≈λT` and the ~3.43 GiB footprint **before overhead**. Then estimate:

1. If TTL drops to 10 minutes, by how much does nominal payload footprint drop?
2. With p99 value size at 350 KiB, why is average payload insufficient to cap JVM memory?
3. With 8 pods each targeting 200 MiB L1, what is the max fleet-wide target footprint?
4. With one Redis replica, how does total physical data across Redis nodes scale?
5. What happens to `SET` under Redis memory pressure + `noeviction`?

Never size capacity from payload bytes alone; include memory overhead, fragmentation, replication, and source budgets.

### 22.4. Task C — Design Keys and Request Validation

For the query:

~~~text
GET /products?
  category=ssd&
  brand=A&brand=B&
  sort=price&
  currency=VND&
  page=1&
  pageSize=20
~~~

Design a canonical descriptor capturing **trusted tenant, locale, currency, allowed filters, sort, page/pageSize, and schema version**. Test:

- Brand filter order has no effect when defined as a set.
- Duplicate/conflicting query params behave consistently.
- Default/null/empty carry clear semantics.
- Different currencies and tenants never share a key.
- Timestamps/request IDs not affecting output stay out of keys.
- Full query hashes stay byte-bounded and never log raw secrets.

### 22.5. Task D — Set Caffeine Budgets

Configure two regions:

~~~text
productCard:
    maximumSize 40,000
    expireAfterWrite <= business freshness
    recordStats

queryPage:
    maximumWeight 64 MiB (estimated serialized bytes)
    per-entry max 128 KiB
    expireAfterWrite <= business freshness
    recordStats
~~~

Explain why `QueryPage` should be weight-bounded while `ProductCard` can rely on entry count, and why **both still enforce source freshness deadlines**. Never put mutable `List`s in the cache where callers can mutate them directly.

### 22.6. Task E — Set Redis Budgets

On a cache-only **test Redis instance**:

1. Pick `maxmemory` leaving headroom for replicas, failover, and allocators.
2. Compare `allkeys-lru` vs. `allkeys-lfu` under hot and one-off workloads.
3. Test `noeviction` separately to verify SET error handling.
4. Record `used_memory`, RSS, evicted/expired keys, and Redis client GET/SET p99.
5. Propose per-region/tenant isolation and quota management without assuming Redis natively supports namespace hard quotas.

Never run `FLUSHALL` on production/shared Redis for experiments.

### 22.7. Task F — Admission and Negative Caching

Apply `QueryCacheAdmission`:

~~~text
cache page 1-3 only,
pageSize <= 50,
filterCount <= 5,
value <= 128 KiB,
source fresh and scope validated,
no private result.
~~~

For negative results:

- Cache only authoritative `NotFound` within scope with a short TTL.
- Never cache source `Unavailable`, Redis timeouts, or codec errors.
- Bound per-tenant admission / rate limits against random ID guessing.
- Have product creation and visibility updates invalidate negative caches and empty query results.

### 22.8. Task G — Fault Testing and SLO Measurement

Run **hot skewed** then **one-off cardinality churn** workloads. In staging:

~~~text
Capture baseline:
    API p99
    Caffeine/Redis hit by region
    memory/GC/evictions
    source QPS and pool pending

Inject:
    Redis pressure, L1 cold, Redis timeout, deep pages,
    oversized results, negative enumeration, schema vNext.

Verify:
    bounded footprints, expected admission rejects,
    source load within budget, correct business results.
~~~

When cold, verify zero uncontrolled stampedes. Passing `estimatedSize <= maxSize` alone is insufficient.

### 22.9. Task H — Compare Three Options and Decide

Build an experiment table:

| Option | Redis/Caffeine Memory | Hot Hit Rate | Source QPS/p99 | Freshness/Correctness |
| --- | --- | --- | --- | --- |
| Shrink TTL only | Measure | Measure | Measure | Must pass |
| Increase Redis memory only | Measure | Measure | Measure | Must pass |
| Bounded size/weight + admission + source guard | Measure | Measure | Measure | Must pass |

Pick an option based on **SLOs, memory cost, and source load**, never claiming a winner before collecting data. When query reuse is near zero, bypassing the cache may be the best choice.

### 22.10. Task I — Deliverable Checklist

A complete submission includes:

~~~text
1. Cardinality/root-cause and query identity audit.
2. Current and projected footprint model (L1/L2/replicas).
3. Canonical key and API query validation contract.
4. Caffeine bounded size/weight and immutable value code.
5. Redis maxmemory/policy choices and shared-workload isolation.
6. Admission & negative cache rules with business scope.
7. 18 failure/capacity tests A-R and JUnit capacity examples.
8. Metrics/PromQL with key churn and source-protection panels.
9. Rollout/rollback, incident runbook and capacity owner.
10. Before/after evidence: hit, p99, DB QPS, memory, correctness.
~~~

**Expected result:** RAM and keys stop growing unchecked, the hot working set stays protected within budget, DB does not overload during misses/evictions, and zero responses violate scope or freshness deadlines.

## 23. Runbook: When Key Count, Memory, or Evictions Spike Unexpectedly

Cache capacity incidents usually raise **three urgent questions**: are users impacted, is the data source about to overload, and what action relieves pressure without wiping the cache cold all at once?

### 23.1. In the First Minutes

**Step 1 — Determine the blast radius**

- Are API p95/p99, error rates, and availability degrading?
- Which cluster, Redis shard, cache region, and pods suffer memory pressure?
- Are there signs of scope, freshness, or authorization mismatches? If so, prioritize correctness containment first.
- Did a recent change happen: deploy, query feature, key schema bump, bulk invalidation, new tenant/import, or Redis failover?

**Step 2 — Distinguish Memory Growth vs. Key Churn**

~~~text
used_memory rises + key count rises:
    probably more entries / key cardinality / insufficient expiry.

used_memory rises + key count stable:
    inspect value size/overhead/fragmentation/client buffers.

evicted_keys rises + source QPS rises:
    investigate cache capacity and admission pressure.

expired_keys rises periodically:
    investigate synchronized TTL/expiration waves.

SET errors with noeviction:
    cache writes failing; source misses may persist.
~~~

These guide **hypotheses**, not proof. Redis `used_memory` differs from RSS; Caffeine `estimatedSize` does not measure actual retained heap.

**Step 3 — Identify Which Tier Is Missing**

- High L1 misses while L2 hits hold → focus on local memory, GC, and admission.
- High L1/L2 misses alongside Redis evictions → shared memory and eviction pressure.
- High L2 ERRORs → Redis unavailable, not legitimate "cold keys."
- High source p99 while cache hits look steady → check queries, serialization, GC, or DB independently.

**Step 4 — Protect the Source**

If source in-flight or pool pending nears thresholds, enforce bounded fallbacks, source concurrency limits, retry budgets, and load shedding per policy. Never send all concurrent misses straight to SQL. For data requiring strict correctness, fail safely rather than serving unapproved stale grace.

### 23.2. When Caffeine Heap/GC Rises

1. Inspect `-Xmx`, container limits, process RSS, GC pauses, and live heap.
2. Break down cache regions by size, weight, and admission metrics.
3. Audit mutable values, oversized `QueryPage`s, pending loaders, and key strings.
4. Shrink/tune capacities, reject oversized values, or bypass low-reuse caches.
5. Watch Redis L2 and DB source load **after shrinking L1 capacity**.
6. If pods are in OOM crash loops, protect the source before rolling restarts across many pods.

Never call `System.gc()` as a cache eviction fix: while values stay reachable from the cache, GC cannot free them, and forced GC stalls latency further.

### 23.3. When Redis Nears `maxmemory` and Evictions Climb

1. Verify policy: cache-only `allkeys-*` vs. `noeviction`/`volatile-*`—are workloads safe to evict?
2. Compare per-node/shard `used_memory`, RSS, `evicted_keys`, `expired_keys`, and write errors.
3. Find the region driving high-cardinality or huge-value admissions from app metrics rather than running unbounded Redis scans.
4. For low-reuse query pages: curb admission, lower page limits, and rate-limit abusive variants.
5. Before raising capacity, check RAM headroom for replicas, failover, OS, and persistence.
6. Watch source QPS, p99, Redis GET/SET latency, and per-region hit rates post-change.

Never raise `maxmemory` past physical RAM limits just to reduce evictions; exhausting host RAM causes worse outages. Never switch from `noeviction` to `allkeys-lru` on a Redis instance holding **non-evictable state** without partitioning workloads first.

### 23.4. When Key Count Climbs After a New Feature

Ask:

- Did raw timestamps, request IDs, or raw query strings slip into keys?
- Do controllers or pods canonicalize keys differently?
- Are default, duplicate, or ordering semantics inconsistent on query filters?
- Are old and new key schemas coexisting because of a rollback?
- Is the cache storing deep pages or low-value negative results?
- Is a single tenant acting as a noisy neighbor or sending abnormal traffic?

Deploy **bounded admission** and key-builder fixes to a canary cohort rather than deleting random keys blindly without understanding source/authorization contracts. If a key bug maps different representations to the same key, treat it as a **correctness incident**, not just memory pressure.

### 23.5. Why Not `FLUSHALL` to "Restart" the Cache?

`FLUSHALL` wipes every key across the Redis instance; on shared Redis, it destroys other workloads' data and working sets, triggering **mass cold misses** and DB stampedes. Instead:

- Fix admission and key policies so the bad keys **do not regenerate**.
- Throttle traffic and source concurrency.
- Use targeted invalidation or versioned namespaces where necessary.
- If a group must be deleted, use an approved bounded/rate-limited job while watching DB/source.
- Let entries expire naturally via policy when safe.

Even targeted purges can spike source load; check capacity before running them.

### 23.6. When Redis Recovers Yet the API Stays Slow

Check:

- Caffeine L1 recently restarted so hot sets are still cold.
- Redis keys were evicted/expired so L2 misses continue.
- Circuit breakers remain open, keeping the adapter bypassing Redis.
- Database buffer caches and connection pools remain overloaded.
- Schema version bumps rendered legacy keys unusable.
- Query cardinality is still climbing after a partial fix.
- Cache write errors prevent hot sets from re-warming.

Never close an incident just because Redis `PING` returns `PONG`. Confirm API p99, source load, cache health, and correctness have recovered.

### 23.7. Recording Incident Evidence

~~~text
Incident ID / start time / owner:
Affected service and region:
API SLO and user impact:
Memory: heap/RSS, Redis used_memory/RSS/headroom:
Keys: entry count, unique-key estimate, churn:
Size: key/value size histogram, largest accepted/rejected:
Traffic: L1/L2 valid hit/miss/error, source loads/s:
Cause: expiration, eviction, deploy, schema, admission:
Actions: bounded source, admission change, capacity tune:
Verification: p99, DB pool, evictions, freshness, scope:
Rollback: how to restore previous policy safely:
~~~

Record only safe aggregates and fixture IDs; never paste raw sensitive keys or values into public incident boards.

### 23.8. Recovery Criteria

A capacity incident can close when:

- API availability and latency SLOs stay stable over a proper observation window.
- Memory/RSS and eviction/admission remain within budgeted headroom.
- Source loader concurrency, QPS, and p99 are back inside capacity.
- No recurring hot-key miss waves or pod crash loops persist.
- Correctness, freshness, and scope checks remain green.
- Dashboards receive full metrics rather than "no data."
- A root cause, action owner, and regression test exist to prevent recurrence.

A cache showing low memory only because it evicted everything while the DB remains overloaded **has not recovered**.

## 24. Design Checklist, Common Misconceptions, and Self-Check Questions

### 24.1. Checklist Before Enabling a New Cache Region

| Question | Minimum Evidence |
| --- | --- |
| **Does caching provide real reuse value?** | Hot/long-tail working set, hit value vs. source cost |
| **Is key identity correct?** | Canonicalization, tenant/scope/locale/currency/tier tests |
| **How large can key cardinality grow?** | Table of query dimensions, pagination, cursors, tenants |
| **Is entry count bounded?** | `maximumSize` or region-specific equivalent |
| **Are estimated bytes bounded?** | `maximumWeight`/memory budget and per-entry size gate |
| **Is the weigher sound?** | Immutable values, no zero/negative/overflow weights |
| **Does TTL derive from freshness needs?** | Source freshness contract, never stretched arbitrarily |
| **Is invalidation complete?** | Domain events, query membership, negative cache updates |
| **Is source load bounded on miss?** | Single-flight, concurrency bulkhead, deadline/retry budget |
| **Do Redis maxmemory & policy fit?** | Cache-only vs. mixed-state, `INFO`/failover plan |
| **Is per-tenant/region fairness enforced?** | Admission/quotas/isolation and noisy-neighbor tests |
| **Are key/value sizes bounded early?** | Request validation, page/filter caps, response caps |
| **Are errors kept out of NotFound?** | Typed source outcomes and fault tests |
| **Are hit-rate denominators accurate?** | L1 all lookups; L2 conditional L1 misses; volume shown |
| **Is metric cardinality controlled?** | Low-cardinality labels, safe tracing |
| **Are Redis/Caffeine/DB viewed together?** | Memory, eviction, hits, source QPS, API p99 |
| **Is there enough memory headroom?** | JVM heap/container, Redis RSS/replication/persistence |
| **Have failure drills run?** | 18 regression tests and canary/load tests |
| **Are rollback & runbook ready?** | Owner, capacity targets, safe containment/purge |

### 24.2. Misconceptions to Avoid

1. **"With a TTL, you can never run out of memory."** False: arrival rate × TTL × value bytes can still grow huge.
2. **"Capping at 10,000 keys is always safe."** Not if single keys hold multi-MB payloads.
3. **"`maximumWeight` caps exact 64 MiB of JVM heap."** False; weighers only compute a chosen estimate.
4. **"Caffeine reweighs automatically when mutable objects change."** False; keep values immutable or update via cache operations.
5. **"Setting `-Xmx` acts as an eviction policy."** False; it leads to OOM crashes.
6. **"Redis `maxmemory` strictly caps all RSS/OS memory."** False; leave headroom for replicas, fragmentation, and persistence.
7. **"`noeviction` deletes old entries automatically."** False; memory-growing writes fail.
8. **"`volatile-lru` evicts any key."** False; only keys carrying expiration metadata.
9. **"Redis `allkeys-lfu` guarantees keeping the exact top-K hot keys."** False; it is approximate and requires benchmarking.
10. **"A single Redis `maxmemory` enforces fair per-tenant quotas."** False; shared eviction pools suffer noisy neighbors.
11. **"Dropping dimensions from keys always improves caching."** It can cause cross-tenant, locale, or currency leaks.
12. **"Hashing long keys solves cardinality explosion."** False; hashing shrinks key bytes, not distinct logical keys.
13. **"Every slow query deserves caching."** Not when reuse is near zero or payloads are huge.
14. **"Negative entries are tiny so they don't need caps."** Millions of negative keys burn memory/metadata and invite enumeration.
15. **"Capping L1 automatically caps Redis L2."** False; each tier needs its own bounds.
16. **"Redis DEL clears Caffeine across all pods."** False; local caches need their own invalidation/TTLs.
17. **"High hit ratio means data is right."** False; scope, freshness, or permissions may still be wrong.
18. **"Evictions climbing means buy more memory right away."** Not necessarily; admission or key canonicalization may be broken.
19. **"Evicted and expired keys share the same root cause."** False; capacity pressure differs from TTL expiry.
20. **"Empty cache after FLUSHALL means fixed."** You may have just caused a cold DB stampede.
21. **"Redis server hit ratio equals ProductCard app hit ratio."** False; measure per-region app metrics.
22. **"Putting raw keys in metric labels helps debug safely."** High cardinality plus PII/security risks.
23. **"One request always looks up just one cache key."** A search page can resolve dozens of entity keys.
24. **"`@Cacheable(sync=true)` creates a distributed lock across JVMs."** Not by default.
25. **"Cache tuning means optimizing RAM alone."** Optimize API SLOs, source QPS, freshness, security, and resilience together.

### 24.3. Self-Check Questions

1. Distinguish entry count, value bytes, key cardinality, churn, and working set using an example.
2. Why can a 10-minute TTL still accumulate millions of live keys?
3. At 3,000 keys/s, 600s TTL, and 2 KiB/key, estimate live key count and payload GiB.
4. How do `maximumSize` and `maximumWeight` differ?
5. Why does a `weigher` not measure exact JVM retained heap size?
6. How can a mutable `List` push a weighted cache past its memory budget?
7. Why do you need both total capacity bounds and per-entry size limits?
8. If `ProductCard` L1 holds 40,000 entries across 8 pods, how many total local copies can exist?
9. How does Redis `maxmemory-policy noeviction` behave when out of memory?
10. How do `allkeys-lru` and `volatile-lru` differ in victim selection?
11. Why is Redis `used_memory` insufficient for gauging OS RSS and failover headroom?
12. At what granularity should Redis Cluster capacity metrics be inspected?
13. Why does shared Redis not provide per-tenant hard quotas automatically?
14. Which events cause a manual `INCR tenant:count` quota counter to drift?
15. How can you cut query-key cardinality without dropping tenant or currency?
16. Does hashing a canonical query descriptor reduce distinct key count?
17. Should you cache page 500 of a query that is almost never revisited?
18. Why is a long-TTL negative cache a source of cache pollution?
19. Why must source timeouts never be stored as negative `NotFound`?
20. With 80% L1 hit and 90% L2 conditional hit, how many source loads/s result from 1,000 lookups/s under simplified assumptions?
21. If L1 drops to 40% and L2 to 50%, how does estimated source load change?
22. Why must source QPS/p99 be checked alongside memory/evictions when shrinking cache capacity?
23. How does admission differ from eviction?
24. When is bypassing the cache a better choice than increasing capacity?
25. How do you test key churn under Zipf, uniform, and one-off traffic patterns?
26. Why can a cache with a 98% hit rate still be dangerous?
27. Why does `cache_entry_count` differ from distinct keys over a window?
28. Does Redis Pub/Sub guarantee Caffeine invalidation on an offline pod?
29. When evictions spike and the DB pool is full, why should you avoid `FLUSHALL`?
30. What evidence is required to declare an unbounded capacity or key-count pitfall fixed?

### 24.4. Conclusion

**Unbounded capacity or key count** turns a performance optimization into an **unstoppable accumulator of RAM, write overhead, and source load**. TTL bounds lifetime rather than memory capacity; `maximumSize` caps entry counts without stopping huge values; `maximumWeight` estimates footprint without capturing every heap byte; and Redis `maxmemory` bounds instances without providing fair per-tenant quotas.

The fix combines **sound key canonicalization, request/query validation, bounded per-region/per-entry admission, Caffeine size/weight policies, Redis memory/eviction and tenant isolation, TTL/freshness/invalidation, stampede protection, and source load budgets**. Track memory/GC, value sizes, unique-key churn, evictions, per-tier hits/misses, DB QPS, and API p99, while keeping zero tolerance for scope/permission leaks or stale reads past deadlines.

In **DATA_CACHING**, a cache is well designed only when it **reduces latency and source load while controlling correctness, freshness, and capacity** across steady state, cold starts, and outages. **Not everything read should be retained**: cache only safe, reusable representations that fit proven resource budgets.
