# Object Heap Cost and Garbage Collection Pressure

## 1. Why Does an In-JVM Cache Hit Still Have a Cost?

In the **Caching in the JVM** chapter of the **DATA_CACHING** module, Caffeine lets an application read data from in-process memory instead of always calling Redis, a database, or an upstream service. As a result, network round trips and latency drop. However, a local cache also retains keys, values, and metadata on the **Java heap**, increasing live object volume and affecting the **garbage collector (GC)**.

Suppose a Spring Boot service stores 100,000 `ProductSummary` instances in Caffeine. Each instance serializes to JSON at about 1 KiB. You might assume the cache only needs roughly 100 MiB of RAM, yet in practice there are also:

- Object headers and padding for each Java object.
- References connecting keys, values, `String`s, `List`s, `Map`s, and child objects.
- Caffeine's internal structures, nodes, queues, and metadata.
- Temporary objects created while loading, converting, serializing, or refreshing.
- Heap headroom for serving requests, GC, and other runtime activity.

If the cache holds many long-lived objects, GC still has to trace them; if entries are replaced continuously, the **allocation rate** can surge even though the entry count stays constant. A configuration with a nicer hit rate can worsen API p99 due to pressure on heap, CPU, and GC.

This lesson aims to **measure real object cost**, design sensible Caffeine bounds, and analyze trade-offs among L1 RAM, Redis L2, network latency, source load, TTL, eviction, and invalidation.

### Learning Outcomes

After this lesson, you can:

1. Distinguish shallow size, retained size, serialized size, and live heap.
2. Estimate the memory of a key/value object graph and its impact across multiple JVMs.
3. Explain why live set size and allocation churn affect GC operations differently.
4. Choose `maximumSize` or `maximumWeight`, design weighers, and control admission.
5. Trim unnecessary object graphs while keeping cache keys and data accurate.
6. Measure using Caffeine stats, JFR, GC logs, heap dumps, Micrometer, and p95/p99 benchmarks.

## 2. Do Not Confuse JSON Size with Heap Size

Consider a Java record:

~~~java
record ProductSummary(
    long id,
    String name,
    String description,
    List<String> tags
) {}
~~~

A `ProductSummary` instance holds fields and **references**, not all bytes of `name`, `description`, and `tags` elements directly inline inside that object.

~~~text
Caffeine cache
  -> entry metadata
       -> key String "t17:42"
       -> ProductSummary
            -> name String + backing byte[]
            -> description String + backing byte[]
            -> tags List + backing array
                 -> tag String A
                 -> tag String B
~~~

| Concept | Definition | Why It Matters |
| --- | --- | --- |
| **Shallow size** | Direct memory of one object, including header, fields, and padding | Small objects still incur high overhead across millions of instances |
| **Retained size** | Memory freed if an object and the graph exclusively retained by it become unreachable | Suitable for analyzing memory held by a cache |
| **Serialized size** | Byte count of JSON, CBOR, or another wire format | Suitable for estimating Redis/network footprint |
| **Heap live set** | Volume of objects still reachable as seen by GC | Impacts collector workload |
| **Allocation rate** | Bytes allocated per unit of time | Reveals churn even when cache size stays flat |

**Retained size is not simply the sum of shallow sizes of every object reachable from a value.** If two entries reference the same immutable object, removing one entry does not necessarily free that object. Heap analyzers use dominator trees and GC root paths to analyze these cases.

### 2.1. Object Headers and References Depend on the JVM

Actual sizes depend on the JDK/HotSpot build, architecture, alignment, compact object headers, compressed references, class layout, and `String` representation. Never assume:

- Every object always has a 12-byte header.
- Every reference always takes 4 bytes.
- Every `String` always takes 2 bytes per character.
- A `HashMap` entry or Caffeine cache node has constant overhead across all versions.

Use Java Object Layout (JOL) to inspect object layout in your runtime environment, then use a heap dump or profiler to examine the entire **retained graph**. A JOL figure for the record alone does not equal the full memory cost of a cache entry.

### 2.2. Example with 100,000 Entries

Suppose profiling on a real workload shows an **average retained contribution** of about 1.5 KiB per entry:

~~~text
100,000 × 1.5 KiB = 150,000 KiB
                  ≈ 146.5 MiB
~~~

This is only the estimated data/cache share, **not what you should set `-Xmx` to**. Heap is also needed for Spring, query DTOs, JSON codecs, thread/task queues, temporary objects, framework internals, and headroom so GC is not squeezed too close to the limit.

If one JVM holds ~146.5 MiB of data/cache, **8 JVMs** holding the same dataset use nearly:

~~~text
8 × 146.5 MiB ≈ 1,172 MiB ≈ 1.14 GiB
~~~

L1 is **per-process memory**, not shared RAM. Redis L2 might also hold a serialized copy of the same data. Even so, L1 can save many Redis GETs and network RTTs; weigh both RAM cost and performance gains.

## 3. Entry Size Distribution Matters More Than a Naive Average

Suppose 95% of entries contribute 0.5 KiB while 5% contribute 80 KiB:

~~~text
Average = 0.95 × 0.5 + 0.05 × 80
        = 4.475 KiB/entry
~~~

Just 5% of large entries dominate total memory. Picking `maximumSize=100000` assuming “most responses are tiny” can make the cache consume far more heap than planned.

Measure value sizes and retained sizes across:

- Cache name and projection type.
- p50/p95/p99 of key/value sizes.
- Tenant and locale, within security policies.
- Hot keys vs. cold keys.
- Large object graphs or entries with many nested `String`/`Map`/`List` objects.
- Instance count, warmup state, and peak-load workloads.

### 3.1. Representations with High Overhead

Example:

~~~java
record HeavyProduct(
    Long id,
    Map<String, Object> attributes,
    List<Map<String, Object>> variants
) {}
~~~

Such a graph can retain numerous `Long` wrappers, `String`s, `HashMap`s, nodes/arrays, `ArrayList`s, and child objects. A leaner, purpose-built DTO:

~~~java
record ProductCard(
    long id,
    String title,
    String shortDescription,
    long priceMinorUnits,
    long revision
) {}
~~~

Primitive `long` eliminates boxed number objects in those fields, and an immutable DTO prevents mutations after `put`. Exact savings depend on the workload and compiler/JVM, so measure.

Never cache an ORM entity still bound to a persistence session or lazy proxies if it can retain huge graphs, mutate implicitly, or depend on request context. Prefer **immutable projections** containing only the required fields.

### 3.2. Cache Keys Have Memory Cost Too

A valid key might look like:

~~~text
product-card:v2:tenant=t17:id=42:lang=vi-VN
~~~

It must include tenant, locale, or permissions whenever those dimensions alter the response. However, embedding timestamps, `traceId`s, or random values in the key when the value does not vary by them explodes cardinality, hurts hit rate, and bloats metadata. **Saving heap by omitting tenant or authorization context**, on the other hand, leaks data across users. Design key correctness before optimizing memory.

## 4. Why Does a Cache Alter GC Behavior?

GC reclaims objects that are **no longer reachable**. As long as a Spring-managed Caffeine cache holds references to keys and values, those objects stay reachable even after the request that created them has finished.

~~~mermaid
flowchart TD
    R[GC roots] --> M[Spring CacheManager]
    M --> C[Caffeine cache]
    C --> E[Entry key and value]
    E --> V[ProductCard]
    V --> S[Strings and collections]
~~~

Short-lived temporary objects created during request handling die young. Objects retained in cache survive multiple collection cycles, adding to the **long-lived live set** or old generation depending on the collector.

### 4.1. GC Metrics You Must Distinguish

| Metric | What It Describes | Risk When Increasing |
| --- | --- | --- |
| **Heap after GC / live set** | Data still alive after collection | Less headroom, extra tracing/moving work |
| **Allocation rate (MiB/s)** | Rate of new object creation | More frequent collections, higher CPU/memory bandwidth |
| **Object survival/tenuring** | Share of objects surviving long enough | Larger old-gen/live footprint |
| **GC CPU/time ratio** | Share of CPU/time spent in GC | Lower application throughput |
| **GC pause p95/p99** | Distribution of JVM stop-the-world pauses for GC | Creates request tail latency |
| **RSS/container memory** | Real memory usage of process/container | Risk of hitting container limit/OOM |

Modern collectors like G1, ZGC, or Shenandoah have different mechanics and trade-offs. Do not assume long-lived entries always cause massive pauses. Even with concurrent collectors, GC CPU can contend with application threads despite short pauses. Measure on your actual JDK/collector and workload.

### 4.2. Expired Entries Are Not Necessarily Freed Immediately

An entry past its TTL may no longer be returned on cache lookup, yet cache cleanup/maintenance and GC reclamation do not necessarily happen at the exact moment the clock crosses TTL.

~~~text
Logical TTL expires
    -> expired entry must not be returned
    -> cache cleanup drops references during maintenance
    -> object loses all strong references
    -> GC reclaims it in an appropriate cycle
~~~

Do not equate **logically invalid entry**, **purged metadata**, and **reduced heap**. Moreover, objects still referenced by an active request or future remain alive even after cache eviction.

## 5. Allocation Churn: A Flat-Size Cache Can Still Pressure GC

A cache holding a steady 20,000 entries can still generate massive allocations if thousands of values are replaced every second due to TTL, updates, or eviction.

| Scenario | Extra Objects Created | Measured Signal |
| --- | --- | --- |
| Very short TTL | New DTOs, Strings, Lists from source | Rising load rate/sec and allocation rate |
| Cache capacity smaller than working set | Repeated miss/evict/load cycle | High evictions, low hit rate |
| Prewarming all keys | DTOs for keys rarely read again | Allocation spike post-deploy |
| Broad invalidation | Many entries reloaded together | DB QPS and GC pause spikes |
| Caffeine L1 miss, Redis L2 hit | Deserializing `byte[]`/String into object graphs | Allocations in codec and adapter |
| Cache stampede | Multiple loaders constructing the same DTO | Load contention, duplicate allocations |
| Excessive key variants | Nearly identical values under many keys | Growing heap live set and cardinality |

For example, if each load/deserialize allocates 8 KiB transiently at 8,000 loads/sec:

~~~text
8 KiB × 8,000/s = 64,000 KiB/s
                ≈ 62.5 MiB/s allocation
~~~

If most of these objects die young, the collector may reclaim them efficiently yet still burn CPU and memory bandwidth. If many enter the cache and stay, the live set grows and later collections become heavier.

Do not pool every DTO solely to “reduce GC”: pooling can artificially extend object lifetimes and hold hard-to-reclaim references. Profile allocation hotspots, remove redundant conversions, and simplify DTOs first.

## 6. Caffeine `maximumSize`: Entry-Count Cap, Not Byte Cap

Spring Boot configuration for one JVM:

~~~java
@Configuration
@EnableCaching
public class CacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("productCard");

        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(3))
            .recordStats());

        return manager;
    }
}
~~~

Spring/Caffeine/Duration imports are omitted. This is local Caffeine; this declaration **does not configure Redis L2 or cross-JVM invalidation**.

- `maximumSize(20_000)` limits **entry count**, not heap bytes.
- Caffeine uses admission/eviction policies; it does not naively retain the N most recent keys.
- `expireAfterWrite` bounds entry age since write, distinct from `expireAfterAccess`.
- `recordStats()` turns on hit/miss/load/eviction counters, not retained heap measurements.
- Total entry count can fluctuate transiently during concurrent updates/maintenance; benchmarks and metrics matter more than reading config alone.

If cached value sizes are heavily skewed, raising `maximumSize` alone can hurt live heap and GC for minimal hit-rate gain. Consider weight-based bounds.

## 7. Caffeine `maximumWeight` and `weigher`

Example typed cache using **estimated weights**:

~~~java
Cache<ProductKey, ProductCard> cache =
    Caffeine.<ProductKey, ProductCard>newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((key, card) -> estimateWeight(key, card))
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats()
        .build();
~~~

A lightweight weigher:

~~~java
static int estimateWeight(ProductKey key, ProductCard card) {
    long estimate = 128L;
    estimate += 2L * key.asString().length();
    estimate += 2L * card.title().length();
    estimate += 2L * card.shortDescription().length();

    return (int) Math.min(Integer.MAX_VALUE,
                          Math.max(1L, estimate));
}
~~~

**Note:** 128 bytes overhead and 2 bytes/char are **estimates for weighting**, not guaranteed exact heap bytes on every JDK. Assumes non-null Strings, immutable objects, and canonical keys. Since `weigher` returns an `int`, values exceeding an acceptable threshold in production should usually **not be cached** rather than truncating capacity accounting.

| Property | What to Remember |
| --- | --- |
| `maximumWeight` | Not an exact hard cap on RSS or heap |
| Weigher | Does not automatically inspect object graphs or Caffeine metadata |
| Mutable values | Weigher does not automatically re-run when a value is mutated |
| Very large entries | Need an admission cap alongside weighted eviction |
| Concurrent writes | Memory and weighted count can fluctuate transiently |
| `maximumSize` vs. `maximumWeight` | **Alternative** capacity modes, not configured together |

### 7.1. Weighers Should Not Serialize Full Graphs on Every Put

If a weigher runs JSON serialization on every write, it adds heavy allocations, slows the hot path, and increases GC pressure. Estimate from field lengths, reuse source metadata, or calibrate via sampling. For huge values, reject them at admission by byte threshold and cache only compact projections.

## 8. TTL, Admission, and Refresh: Dual Impact on Heap and Freshness

| Mechanism | Benefit | Trade-off |
| --- | --- | --- |
| Long TTL | Fewer misses and reloads | Larger live set, higher staleness risk |
| Short TTL | Caps entry age | More reloads/deserialization, higher GC and DB QPS |
| `expireAfterAccess` | Drops unused keys | Hot keys can live very long; not a freshness bound |
| `refreshAfterWrite` | Refreshes eligible entries in loading cache | Extra source reads; does not replace invalidation |
| Hot-key admission | Avoids retaining rarely used entries | Needs hot-set detection; can miss newly warming keys |
| Post-commit invalidation | Returns accurate data after updates | Miss bursts and GC/load spikes if overly broad |

Choose TTL based on the **freshness contract**, not hit rate alone. For checkout pricing, revoked permissions, or transactional inventory, you cannot raise TTL to cut GC while skipping source checks.

### 8.1. Harm of Over-Preloading

An unbounded preload batch can create many DTOs at once, write them into Caffeine, evict hot entries, spike allocations, and consume DB/Redis QPS. Limit **rate**, **in-flight loaders**, **queue size**, **memory budget**, and the candidate set. Throttle or pause background preloads when API p99 or GC pressure degrades.

### 8.2. Do Not Treat Weak/Soft References as a Memory Budget

Weak/soft values tie reclamation timing tightly to GC and reachability state. Hit rates become erratic and GC can trigger sudden mass misses. Weak keys in some providers also change equality semantics. With explicit latency/consistency SLOs, caches bounded by size/weight, TTL, and invalidation are far easier to control.

## 9. Spring Cache: Small Projections and Scoped Keys

Spring Cache handles declarative caching, yet does not decide how much heap your object graph consumes.

Query service example:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productCard",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductCard getCard(String tenantId, long productId) {
        return repository.findProductCard(tenantId, productId);
    }
}
~~~

In this example:

- `tenantId` comes from a trusted security context; cache keys do not replace authorization.
- `ProductCard` is an immutable projection holding no ORM/session graph.
- Eviction paths must align cache name and key format with read paths.
- `unless = "#result == null"` avoids caching null; negative caching needs its own TTL.
- Spring proxy caching can be bypassed by self-invocation within the same bean.

### 9.1. Store Objects or Bytes?

| Value Form | Advantage | Potential Costs |
| --- | --- | --- |
| Immutable DTO | Hit path avoids deserialization | Retained graph of Strings/collections |
| JSON String | Format compatibility with Redis in some systems | Parsed on every hit, new allocations |
| `byte[]` | Serialized footprint easier to estimate | Decoding, CPU/codec overhead, schema versioning |
| Dynamic Map | Flexible | High Map node/wrapper overhead |
| ORM entity | Minimal initial mapping | Lazy graphs, mutable state, complex lifecycle |

Do not assume `byte[]` always lowers **total system cost**: retained heap may shrink while per-hit allocations and p99 climb due to deserialization. Benchmark both on the same workload, measuring allocations, codec CPU, heap after GC, and response latency.

### 9.2. Objects Still Alive After Eviction

Even after an entry is evicted from Caffeine, GC cannot reclaim it if still held by:

- An unfinished loader `CompletableFuture` or queue.
- A second unbounded static map.
- Long-lived callbacks/lambdas, metrics, or logging buffers.
- Session/request-scoped references.
- Another cache pointing to the same object.

In a heap dump, trace paths from GC roots through strong references and examine the dominator tree; calling `System.gc()` does not fix reference leaks.

## 10. Caffeine L1 with Redis L2: Trading Heap for RTT

A read path can look like:

~~~mermaid
flowchart LR
    API[Spring Boot API] --> L1{Caffeine L1}
    L1 -- Hit --> OUT[Response]
    L1 -- Miss --> L2{Redis L2}
    L2 -- Hit --> P[Populate L1 if valid]
    P --> OUT
    L2 -- Miss --> DB[Database/source]
    DB --> G[Check revision/generation]
    G --> L2
    G --> L1
~~~

Caffeine L1 eliminates Redis round trips for hot keys. Yet local caches **do not share heap**: if one JVM holds 100 MiB of data, 20 JVMs can hold nearly 2 GiB of L1 copies, excluding metadata and off-heap memory. Redis L2 also holds a shared serialized copy.

Suppose an endpoint serves 5,000 requests/sec and 90% hit L1:

~~~text
Estimated Redis GETs avoided
    = 5,000 × 90%
    = 4,500 GETs/sec
~~~

This is a simple model excluding `MGET`, pipelining, or multi-key requests. Measure actual benefit via client-side Redis QPS/RTT and API latency.

### 10.1. Retain Only High-Value Hot Keys

A small L1 cache with smart hot-key admission often captures nearly all the RTT savings while retaining far fewer object graphs. Cold keys and large values can stay in Redis when needed instead of multiplying heap across every JVM.

Weigh **total RAM across all replicas** against avoided Redis/DB calls. Capacity should not be chosen solely on hit rate without factoring in memory cost, GC CPU, response p99, and freshness.

### 10.2. Spring CompositeCacheManager Does Not Auto-Build Multi-Tier Caching

Declaring both `CaffeineCacheManager` and `RedisCacheManager` under a `CompositeCacheManager` **does not automatically create** an L1→L2→DB read-through flow or coordinate population/invalidation. True two-tier caching requires a cache gateway/adapter or a dedicated multi-tier library with clear semantics.

A writer deleting Redis L2 **does not automatically delete** Caffeine L1 in other JVMs. You need invalidation events, bounded L1 TTLs, revision/generation checks, or skipping L1 for strictly fresh data. Never trade tenant isolation for lower RTT.

## 11. Invalidation, Concurrency, and GC Pressure Are Interconnected

### 11.1. Broad Invalidation Causes Cold-Miss and Allocation Storms

~~~text
DB.commit(Product rev12)
  -> invalidate Product 42 and dependent group
  -> affected requests miss
  -> many new DTO/JSON objects allocated
  -> cache populated after version verification
~~~

That is the normal cost of freshness. However, wiping hundreds of thousands of keys for a single product update spikes DB QPS, allocations, and GC pauses. Design cache keys/dependency maps to evict with tight scope.

When crash-safe event delivery is required, a **transactional outbox** persists events inside the DB transaction before relaying through a durable broker; consumers must be idempotent, retry safely, and track lag. In-JVM `@TransactionalEventListener(AFTER_COMMIT)` listeners do not guarantee durability.

### 11.2. Cache Stampedes Are Allocation Storms

If 100 requests miss a hot key together at TTL expiry, they can construct 100 identical object graphs even though the cache ultimately keeps only one. Mitigate via:

- Per-key single-flight per JVM, or `@Cacheable(sync = true)` depending on provider.
- Distributed rate/concurrency limits if multiple JVMs load the same Redis key concurrently.
- TTL jitter to avoid simultaneous multi-key expiry (does not solve a single hot key).
- Early refresh bounded by source/load budgets and finite queues.
- Retries/backoff, timeouts, and circuit breakers when Redis/DB is unhealthy.

These reduce source load and duplicate allocations, though **single-flight alone does not prevent stale-fill**.

### 11.3. Stale Loader Overwrites After Invalidation

~~~text
Reader: loads DB rev11, hasn't put yet.
Writer: DB commits rev12; evicts cache and bumps generation.
Reader: puts rev11 after evict.
~~~

To preserve freshness, use **versioned keys or atomic guarded puts** by generation/revision. A loader reading a lagging DB replica can still receive rev11 even after a new generation exists; compare `loadedRevision` against `requiredRevision` or read from a sufficiently fresh source.

If a stale cache hit breaks checkout pricing, inventory, or access control, never lengthen TTL to ease GC at the expense of business validation.

## 12. GC and Tail Latency p95/p99

Consider a hypothetical distribution of 10,000 requests:

~~~text
9,950 requests × 5 ms
   50 requests × 300 ms

Mean = (9,950 × 5 + 50 × 300) / 10,000
     = 6.475 ms
~~~

Using nearest-rank percentiles:

~~~text
p95   = 5 ms
p99   = 5 ms
p99.9 = 300 ms
~~~

Here, 0.5% slow requests do not push p99 to 300 ms yet strongly skew p99.9. Thus rare GC pauses or CPU stalls can be masked by averages. Choose percentiles aligned with SLOs and check sample sizes before drawing conclusions.

### 12.1. Do Not Assume GC Is the Only Culprit

Slow requests can stem from:

- JVM safepoints or GC pauses.
- Concurrent GC competing with worker threads for CPU.
- Connection pool exhaustion or long queue waits.
- Redis network RTT, timeouts, or retries.
- DB fallback on cache misses.
- JIT compilation, class loading, lock contention, or thread scheduling.

When API p99 rises alongside heap live set, correlate **GC event timestamps, JFR allocations, and distributed traces**; correlation alone does not prove every tail spike is GC-induced.

### 12.2. Increasing Heap May Not Cure Allocation Churn

Raising `-Xmx` can reduce the frequency of certain GC cycles while increasing memory cost and RSS. If the root cause is overly short TTLs and duplicate loaders, more heap will not reduce **DB QPS** or **bytes allocated per second**.

Monitor:

~~~text
API p50/p95/p99/p99.9, errors, and timeouts
GC pause p95/p99 and total GC CPU/time ratio
Allocation rate and heap used after GC
Caffeine hits/misses/evictions/load duration
Redis client RTT/QPS and DB QPS
Container RSS, memory limit, and headroom
Stale reads exceeding freshness SLO
~~~

Never optimize a single metric by dropping invalidation or revision checks just to make latency look good.

## 13. Measuring Object Overhead and GC with JVM Tools

### 13.1. Caffeine Statistics and Micrometer

With Caffeine:

~~~java
Cache<ProductKey, ProductCard> cache =
    Caffeine.<ProductKey, ProductCard>newBuilder()
        .maximumSize(20_000)
        .recordStats()
        .build();
~~~

Stats report hits, misses, loads, and evictions per provider capabilities. `estimatedSize()` is an **entry count estimate**, not retained heap. In Spring Boot, Micrometer can export JVM/cache/GC metrics when properly bound/configured; verify actual metric names in your running app.

A `@Cacheable` method skips executing its body on cache hits, so a timer placed **only inside the method body** misses hit latency completely. Measure at the cache gateway/adapter or outside the Spring proxy.

### 13.2. Java Flight Recorder (JFR)

JFR can profile allocation hotspots, safepoints, GC pauses, CPU, and thread events according to recording settings.

Example on HotSpot JDK with JFR:

~~~bash
jcmd <pid> JFR.start name=cache-gc settings=profile duration=60s filename=cache-gc.jfr
~~~

Replace `<pid>` with the target PID and run only in authorized environments; consider overhead and output file sensitivity. JFR may sample allocations rather than counting every allocation deterministically.

Questions to investigate:

1. Which classes/methods allocate the most `String`, `byte[]`, or `ProductCard` instances?
2. Do allocation spikes align with TTL expiry, cache misses, or preloads?
3. Do GC pauses align with API p99 spikes?
4. Which objects are retained long-term by Caffeine vs. other futures/queues?
5. Are there abnormal full GCs or allocation stalls?

### 13.3. GC Logs and jcmd

An experimental HotSpot unified-logging configuration:

~~~bash
java -Xms512m -Xmx512m -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

`512m` is an **example value**, not a recommended heap size. Log data reveals heap occupancy, pauses, GC cycles, and collector-specific events.

~~~bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
~~~

`GC.class_histogram` can significantly impact a live JVM; run only under controlled conditions. Class histograms report **object counts and shallow bytes**, not retained size of a cache entry. JOL helps inspect single-object layout on the current JDK, yet does not replace retained-graph analysis.

### 13.4. Heap Dumps and Dominator Trees

When locating retained heap regions:

- Use a heap analyzer to inspect `GC roots → Caffeine node → value graph`.
- Identify abnormally large keys, DTOs, or collections.
- Inspect the dominator tree and retained sizes, accounting for shared references.
- Compare before/after preload and after-GC under the same workload.
- Look for static maps or in-flight futures holding data post-eviction.

**Heap dumps can contain tokens, PII, sessions, and cached payloads.** Control access, retention, and storage carefully; capturing a dump also impacts app responsiveness and disk space.

## 14. Designing a Repeatable Capacity Experiment

Build an API:

~~~text
Product(id, tenantId, name, description, tags, revision)
GET   /products/{id}/summary
PATCH /products/{id}/name
~~~

Use a workload with hot, warm, and cold keys, skewed value sizes, and realistic TTL/write rates. Compare:

| Configuration | Policy | Purpose |
| --- | --- | --- |
| A | No Caffeine L1, Redis/DB only | Baseline RTT and heap |
| B | Caffeine `maximumSize` 5,000 | Is a small hot set sufficient? |
| C | Caffeine `maximumSize` 20,000 | How much do hit rate and heap rise? |
| D | Caffeine `maximumWeight` 64 MiB | Does bounding large values help? |
| E | Hot-key-only admission | Does it cut cold-key churn? |
| F | Immutable DTO vs. JSON/`byte[]` | How do retained heap and per-hit allocations compare? |

### 14.1. Collect Metrics Under Equal Scope

| Metric | Baseline | Candidate |
| --- | --- | --- |
| Cache estimated entry count/weight | Measure | Measure |
| Heap used **after GC**, old/live set | Measure | Measure |
| Allocation rate MiB/s | Measure | Measure |
| GC pause p95/p99, GC CPU | Measure | Measure |
| API p50/p95/p99, timeout rate | Measure | Measure |
| Caffeine hit/miss/eviction | Measure | Measure |
| Redis GET QPS and client RTT | Measure | Measure |
| DB query QPS and p99 | Measure | Measure |
| Container RSS, memory limit | Measure | Measure |
| Stale reads exceeding SLO | Measure | Measure |

The “Measure” cells are exercise placeholders, not real benchmark results. Keep JDK/collector, container limits, hot-key distribution, dataset, instance count, and network environment constant when comparing.

Measure **warmup, steady-state, bursts, TTL boundaries, Redis timeouts, and concurrent updates** separately. A setup that only looks good in steady state yet spikes p99 after deploy or Redis failover may fail production requirements.

### 14.2. Finding the Balance Point

Plot the curves:

~~~text
Cache capacity -> hit rate
Cache capacity -> heap after-GC / RSS
Cache capacity -> allocation + GC CPU/p99
Cache capacity -> API p99
Cache capacity -> Redis/DB QPS
~~~

If expanding from 20,000 to 100,000 entries yields only a tiny hit-rate bump while sharply inflating live set and GC, keep the cache smaller and let Redis serve colder keys. Never choose capacity merely because the heap hasn't hit OOM yet.

## 15. Common Mistakes Table

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Multiplying JSON bytes × key count as heap size | Ignores headers, graphs, metadata | Measure retained size and heap after GC |
| Raising `maximumSize` by gut feel | Retains many objects for minimal hit gain | Benchmark capacity curves |
| Treating `maximumWeight` as a hard heap cap | Weight is an estimate omitting full graphs/RSS | Calibrate weigher and keep headroom |
| Caching mutable ORM entities | Huge graphs, silent mutations | Immutable projection DTOs |
| Unbounded key cardinality | Churn, misses, metadata bloat | Canonical keys, quotas/admission |
| Overly short TTL | Constant recompute/deserialization | Measure hits, DB QPS, allocations |
| Using `expireAfterAccess` as freshness bound | Hot entries live indefinitely | Expire-after-write, invalidation, revisions |
| Prewarming every key | Allocation/GC/DB spikes | Bounded hot-key prewarm |
| Soft/weak values instead of capacity policy | GC-dependent, unpredictable misses | Bound size/weight explicitly |
| Looking only at mean GC pause | Hides p99/p99.9 or stalls | GC histograms, JFR, traces |
| Looking only at Caffeine `estimatedSize()` | Hides actual retained bytes | Heap profiler and weights |
| Deleting Redis L2 while forgetting Caffeine L1 | Other JVMs keep serving stale data | Fanout/coherence/revisions |
| Loaders without guarded puts | Stale-fill after eviction | Atomic generation/revision guards |
| Only raising `-Xmx` to cure stampedes | Churn and DB load remain high | Single-flight, load limiters |

## 16. Capstone Exercise and Self-Assessment

**Goal:** choose Caffeine L1 bounds for a Spring Boot service backed by Redis L2 to lower latency while honoring heap, GC, and freshness budgets.

### Deliverables

1. Create an immutable `ProductCard` with keys containing tenant and product ID; fields suitable for an API.
2. Generate a workload with hot/warm/cold keys and 5% large values, running the exact same dataset across all configs.
3. Run a no-L1 baseline: measure Redis RTT, API p95/p99, DB QPS, and heap after GC.
4. Test Caffeine `maximumSize` at 5,000 / 20,000 / 100,000; compare hit rates and live heap.
5. Test `maximumWeight` with a lightweight weigher; compare estimated weight against heap dumps.
6. Compare storing DTOs vs. `byte[]`/JSON; measure retained heap, per-hit allocations, and codec CPU.
7. Increase TTL churn and run a bounded preload; observe DB reads, GC pauses, and p99.
8. Scale out to 1, 4, then 8 JVMs; estimate total L1 RAM and avoided Redis GETs.
9. Inject Redis timeouts or drop an invalidation on one JVM; verify staleness stays within SLO.
10. Force stale-fill: loader reads rev11, writer commits rev12 + evicts, stale loader attempts `put`; verify version guard.
11. Document the chosen capacity, memory headroom, hit/GC/API latency impact, and budget-breach runbook.

### Self-Check Questions

- How do shallow size, retained size, and serialized size differ?
- How can a small record retain a massive object graph?
- Why does 1 KiB of JSON not equal a 1 KiB heap footprint?
- When eight JVMs hold the same hot set, how does total Caffeine L1 RAM scale?
- Does `maximumSize` limit entry count or memory bytes?
- When does `maximumWeight` make more sense than `maximumSize`?
- Why doesn't a weigher automatically re-evaluate when a value is mutated after `put`?
- Does an entry expiring by TTL guarantee immediate GC reclamation?
- How do a large live set and high allocation churn affect GC differently?
- Why can storing `byte[]` save retained size yet increase hit-path allocations?
- Is rising API p99 enough to prove GC is the cause?
- Does single-flight stampede protection replace a generation guard against stale-fill?
- Why can an L1 cache with a high hit rate still violate freshness SLOs?
- When is adding 100 MiB of Caffeine L1 not worth the cost?

**Conclusion:** **Caching in the JVM** cuts network RTT and Redis/DB load, yet retains keys, values, object graphs, and metadata on each process's heap. Never infer capacity from JSON or `maximumSize` alone: measure **retained heap, allocation rate, GC, API p95/p99, hits/misses, Redis/DB QPS, and freshness**. Use `maximumSize` or `maximumWeight`, TTLs, admission control, and bounded preloads; prevent churn/stampedes and enforce invalidation/revision guards. Done properly, DATA_CACHING reduces latency and source load without sacrificing correctness, freshness, or RAM budgets.
