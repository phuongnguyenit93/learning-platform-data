# Measuring Cache Impact on Garbage Collection and CPU

> **Chapter:** Performance and Cost  
> **Module:** `DATA_CACHING`

Adding a cache usually cuts database queries and improves latency. Yet one team rolls out **Caffeine L1** and achieves a 97% hit rate while **heap usage climbs, GC runs far more frequently, and JVM CPU rises sharply**. Another team moves data to **Redis L2**, easing application heap pressure yet burning CPU on JSON serialization, network I/O, and deserialization on every cache hit. The issue is not whether caching is "good" or "bad"; every choice **shifts work and memory** across components.

This lesson belongs to **DATA_CACHING**: learning to design caches that cut latency and origin load while controlling correctness, freshness, and capacity. In **Performance and Cost**, we measure **CPU, object allocations, live memory, garbage collector (GC) activity, origin loading work, and latency** separately to verify whether a caching strategy delivers net value. Examples use Java/JVM, Caffeine, Redis, and Spring Cache while connecting to TTL, eviction, invalidation, and cache stampede protection.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how caching affects **allocation rate**, **live set**, **young/old generation**, **GC pauses**, and application CPU.
2. Distinguish **application CPU**, **GC CPU**, **Redis CPU**, and **origin resource CPU**.
3. Compute CPU costs along each read path: L1 hit, L2 hit, origin load, serialization, and eviction/maintenance.
4. Measure using **Micrometer/Actuator**, Caffeine stats, GC logs, Java Flight Recorder (JFR), Redis INFO, and container metrics.
5. Structure benchmarks and A/B tests so cache effects are not confused with traffic shifts, warm-up, heap, or GC config differences.
6. Recognize when raising TTL, increasing cache capacity, or storing large objects worsens GC/CPU.
7. Propose verifiable optimizations: size/weight caps, value formats, reduced allocations, TTL tuning, and stampede control.

## 2. Caching Does Not Erase Work: Where Does Cost Move?

An uncached read path:

~~~text
Request -> Controller -> Repository -> Database
         -> data mapping -> response
~~~

A two-tier cached read path:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Caffeine L1 lookup]
    B --> C{Valid L1 hit?}
    C -->|Yes| D[Return object from JVM]
    C -->|No| E[Redis L2 GET]
    E --> F{Valid L2 hit?}
    F -->|Yes| G[Deserialize + optionally populate L1]
    F -->|No| H[Database / API load]
    H --> I[Map + serialize + write Redis/L1]
    G --> J[Response serialization]
    I --> J
    D --> J
~~~

Different cost layers:

| Activity | CPU / JVM | Heap / GC | Other Systems |
| --- | --- | --- | --- |
| Caffeine L1 hit | Hash lookup/expiry check, optional stats | Returns reference to live object; sometimes avoids new DTOs | Zero Redis/network hops |
| Redis L2 hit | Read reply, parse JSON/codec, construct objects | New byte arrays/strings/DTOs, often many short-lived objects | Redis CPU, RTT, and network |
| Origin load | Repository/driver, mapping, cache serialization | Temporary result sets, collections/DTOs, buffers | DB CPU/I/O/connections, upstream APIs |
| Invalidation / eviction | Key handling, events, maintenance | Dereferenced objects eligible for GC | Redis deletes/expiries/evictions |
| Warm-up / refresh | Pre-reads before user requests | Grows live set, allocates temp buffers | Can raise batched source QPS |

**A high hit rate proves only that many lookups found an entry.** It does not prove per-hit CPU is tiny, GC improved, or data is fresh. When cached values must be deserialized repeatedly, Redis hits can still drive heavy allocations.

## 3. Three Metrics to Separate: Retained Heap, Allocations, and GC

### 3.1. Retained Heap / Live Set

The **live set** consists of objects still reachable via references and ineligible for collection. Caffeine retains keys, values, and metadata, turning part of the working set into **long-lived objects**.

~~~text
Caffeine cache
  ├── key String
  ├── ProductDto value
  │     ├── name String
  │     ├── tags Collection
  │     ├── attributes Map
  │     └── nested objects
  └── cache node / expiry / eviction metadata
~~~

The value is an object graph, not merely the returned JSON size. Strings, arrays, collections, and object wrappers carry overhead. A 1 KiB wire payload can occupy a very different heap footprint once deserialized; measure with profilers, heap histograms, or calibrated estimators.

### 3.2. Allocation Rate

**Allocation rate** is how fast new objects are created, e.g., MiB/sec. Objects allocated and discarded immediately still create **heavy young-generation GC load**, even when retained heap stays flat.

~~~text
L1 hit returns existing object:
    fewer allocations if no defensive copies or new wrappers are created.

L2 Redis hit:
    network byte[] -> String/JSON parser -> DTO/Map/List
    can allocate many objects per read.
~~~

A cache with a tiny retained footprint that **deserializes 5,000 times/sec** can churn huge short-lived object volumes. Conversely, Caffeine L1 allocates little per hit while pinning older objects on the heap.

### 3.3. Garbage Collection

GC locates, marks, relocates, or reclaims objects depending on the collector. Typical effects:

- **Young GC:** driven by short-lived object creation, buffers, and mapping.
- **Old/live-set pressure:** caches retain objects longer, enlarging the live set; marking and evacuation cost more CPU and memory.
- **Pause times:** some GC phases pause application threads (*stop-the-world*); pause distributions drive tail latency.
- **Concurrent GC CPU:** concurrent collectors consume CPU alongside app threads even when pauses are short.
- **Heap headroom:** if caches occupy most of the heap, little room remains for traffic spikes and allocation bursts.

Never assume a rigid rule like "caching means less GC." **L1 hits** avoid repository allocations, yet **long-lived cached values** raise live-set marking costs. Net impact depends on workload, object size, collector, heap, TTL, and eviction.

## 4. Retained Bytes Do Not Equal Payload Size

Suppose a cache holds **100,000 entries**, each averaging ~**1 KiB** payload:

\[
100,000\times 1\ \mathrm{KiB}
=100,000\ \mathrm{KiB}\approx97.7\ \mathrm{MiB}
\]

That is merely the **estimated payload size**. Total memory also includes:

~~~text
key objects
value object graph / strings / collections / nested fields
hash maps + Caffeine internal nodes/metadata
references, alignment, allocator overhead
temporary buffers and deserialization intermediates
heap headroom reserved for peak traffic
~~~

In Redis, `MEMORY USAGE key` reflects Redis-managed key/value footprint (with structure-dependent sampling/overhead), not Java deserialized heap bytes. On the JVM, `maximumSize(100000)` caps **entry count**, not 100,000 KiB.

**How to verify:** measure payload size p50/p95/p99, key cardinality, estimated cache size/weight, post-GC live heap, and GC together. Never budget RAM solely as `records × JSON size`.

## 5. How Caching Can Reduce GC Pressure

Suppose an uncached GET allocates:

~~~text
JDBC result objects / driver buffers
ProductEntity
ProductDto and nested lists
temporary Strings, Maps
mapping/intermediate allocations
~~~

If the same immutable DTO sits in Caffeine and gets read repeatedly, requests **reuse the object graph** and skip repository mapping. Fewer origin loads reduce allocation rates and some GC work.

### Conditions for Realizing This Gain

1. **Sufficient hit rate on genuinely reused data**; not mostly cold keys.
2. L1 hit path **avoids deep-cloning** the entire DTO or doing costly JSON formatting per read.
3. Values are reasonably sized with **long enough lifetimes** to amortize load/storage costs.
4. `maximumSize`/`maximumWeight` avoids constant cache churn.
5. Invalidation/refresh does not needlessly rebuild identical graphs thousands of times.

### What About Response Serialization?

Even when L1 returns the exact same immutable `ProductDto`, HTTP frameworks still **serialize that DTO to bytes on every response**. Allocations never drop to zero. Fair comparisons separate **avoided repository mapping** from **mandatory response serialization** and other fixed costs.

## 6. How Caching Can Worsen GC Pressure

Suppose an unbounded cache stores search query results keyed by filters and pagination:

~~~text
search:tenant:acme:q:mechanical:sort:price:page:1
search:tenant:acme:q:wireless:sort:popular:page:1
search:tenant:acme:q:keyboard:sort:newest:page:2
... hundreds of thousands of variants rarely read again
~~~

Consequences:

- Live object graphs grow, driving up old-generation occupancy.
- Keys and wrappers proliferate; GC must scan extra metadata.
- Continuously inserting new values to replace evicted ones keeps allocation rates high.
- Near heap limits, GC runs more often, risking long pauses, allocation stalls, or OOM.
- Prewarming cold keys can evict hot keys, triggering another round of source loads and allocations.

**Raising `-Xmx` is not automatically the answer.** Bigger heaps may ease immediate pressure while raising infrastructure footprint and altering pause behavior; without cardinality and weight caps, caches keep growing.

## 7. Caffeine L1 and Redis L2 Create Different Cost Profiles

| Aspect | Caffeine L1 (JVM) | Redis L2 (remote) |
| --- | --- | --- |
| Hit latency | Usually very low, zero RTT | Network + server + codec |
| Payload memory | JVM heap (object graphs) | Redis memory; JVM holds mostly short-lived read objects |
| Per-hit allocations | Can be tiny when reusing values | Can be high from per-request deserialization |
| Main CPU | Lookups, expiry/eviction maintenance, remaining mapping | Java codec/network, Redis command execution and memory work |
| Scaling app instances | Each instance keeps its own copy | Shared working set; many clients hit one cache |
| Invalidation | Every JVM must delete/update | Shared Redis key; L1 can still lag stale |
| Capacity | `maximumSize`/`maximumWeight` and heap budget | `maxmemory`/policy, memory headroom |

A solid L1+L2 pipeline:

~~~text
Request → Caffeine L1 (hit -> skips Redis/network/deserialization)
        → Redis L2 (hit -> skips DB, still deserializes)
        → Source (miss both -> query + mapping)
~~~

Yet L1 grows retained heap while L2 costs Redis memory and Redis CPU. Measure **combined system-wide net gain**, rather than seeing lower CPU on one JVM and declaring total cost lower.

## 8. Where Does Cache CPU Actually Go?

**CPU time** and **wall-clock time** are not identical. A request waiting 50 ms on the network burns minimal JVM CPU while waiting, whereas deserializing 1 MiB of JSON in 8 ms burns substantial CPU.

### L1 Hit Costs

- Key hashing/equality checks.
- Lookup and TTL/version validation.
- Hit/miss stats and potential lock contention.
- Response serialization or copying output DTOs if required.

### L2 Hit Costs

- Key formatting, network client, and framing/codec work.
- Redis executing `GET` and checking expiration.
- Copying socket/buffer bytes and JSON/Protobuf/codec decoding.
- Allocating Java object graphs; optional L1 insertion.
- HTTP response serialization.

### Miss Costs

- DB connections/queries or upstream service calls.
- Entity → DTO mapping and computations/aggregations.
- Serializing for Redis writes and building Caffeine objects.
- TTL/eviction/invalidation, single-flight, and retries.

**A cache hit still costs CPU.** If origin computation is trivial and cached values are giant JSON blobs, adding a cache can raise CPU. Conversely, if misses involve heavy joins/aggregations, caching usually saves significant CPU.

## 9. Two-Tier CPU Model by Hit/Miss Rates

Let:

- `Q` = reads/second at one service.
- `h_1` = L1 hit ratio over all reads.
- `h_2` = L2 hit ratio **among L1 misses**.
- `c_1` = CPU milliseconds spent checking L1 per read.
- `c_2` = app CPU milliseconds for the Redis L2 path per L1 miss (codec/client).
- `c_o` = extra app CPU milliseconds per origin load (mapping, processing).

Assuming each L2 miss triggers one load, omitting retries and special branches:

\[
Q_{\mathrm{L2}}=Q(1-h_1)
\]

\[
Q_{\mathrm{origin}}=Q(1-h_1)(1-h_2)
\]

\[
C_{\mathrm{app}}\ (\mathrm{CPU\!-\!ms/s})
\approx Qc_1+Q(1-h_1)c_2+
Q(1-h_1)(1-h_2)c_o
\]

Because one CPU core provides **1,000 CPU-ms per second**, equivalent core demand from those steps is:

\[
\mathrm{CPU\ cores}\approx \frac{C_{\mathrm{app}}}{1000}
\]

### Hypothetical Example

~~~text
Read QPS:                         4,000
L1 hit rate:                        80%
Conditional L2 hit on L1 misses:    75%
L1 lookup CPU:                   0.02 ms/request
Redis/client/codec path CPU:     0.25 ms/L1 miss
Extra origin mapping CPU:        0.60 ms/origin load
~~~

Then:

~~~text
Redis lookups:   4,000 × 0.20          = 800/s.
Origin loads:      800 × 0.25          = 200/s.
L1 CPU:          4,000 × 0.02          =  80 CPU-ms/s.
L2 CPU:            800 × 0.25          = 200 CPU-ms/s.
Origin mapping:    200 × 0.60          = 120 CPU-ms/s.
Total modeled steps:                     400 CPU-ms/s
                                       ≈ 0.40 CPU cores.
~~~

Without caching, if every read required `0.60 ms` of mapping, mapping alone would burn `4,000 × 0.60 = 2,400 CPU-ms/s ≈ 2.4 cores`. **Yet this comparison isolates only a subset of CPU steps**, excluding request routing, HTTP serialization, GC, Redis CPU, DB CPU, and network waits. Never treat 0.40 cores as total guaranteed service CPU.

### Common Addition Mistakes

**Conditional L2 hit rate** must be measured on requests that already missed L1. Never plug an L2 hit rate measured on another population into this formula. Also never treat 50 ms of DB wall-clock latency as 50 ms of **JVM CPU**: most of it is waiting.

## 10. Object Allocation Model and GC Risk

Let:

- `a_1`: bytes allocated per L1 lookup.
- `a_2`: extra bytes allocated when entering Redis L2.
- `a_o`: extra bytes allocated on origin loading and mapping.

In a simple model:

\[
A_{\mathrm{bytes/s}}
\approx Qa_1+Q(1-h_1)a_2+
Q(1-h_1)(1-h_2)a_o
\]

For instance, if each Redis hit allocates ~**10 KiB of objects/byte buffers** across 4,000 Redis hits/sec:

\[
4,000\times10\ \mathrm{KiB}
=40,000\ \mathrm{KiB/s}\approx39.1\ \mathrm{MiB/s}
\]

This is **estimated allocation rate**, not retained heap and not a **39.1 MiB/s RSS climb**. Most objects die young and are reclaimed by GC; yet that churn still drives young-gen GC work and CPU.

### Measure Both Sides of Caching

| Metric to Measure | Question |
| --- | --- |
| Allocation rate (bytes/s or bytes/op) | How many objects does each request spawn? |
| Post-GC live heap | How many objects stay alive, including cache keys and values? |
| GC frequency and p95/p99 pauses | Is the collector hurting tail latency? |
| GC CPU time / overhead | How much CPU goes to memory reclamation? |
| Application CPU time | How much CPU actually goes to lookups/codecs/business logic? |
| RSS / direct buffers | Is off-heap memory growing unmonitored? |

Looking only at pre-GC heap used misleads: heap naturally climbs between collections before garbage is reclaimed. Inspect **post-GC live set**, allocation rate, and GC history over the same window.

## 11. Java GC: Know Your Collector Before Drawing Conclusions

The JVM offers multiple collectors and tunings whose behavior depends on Java version, heap size, GC flags, CPU quotas, and workload.

### With G1 GC

- Larger live sets make marking and evacuation costlier.
- Oversized objects take special paths (*humongous allocations*) depending on region size.
- Observe young/mixed collections, pause times, and heap occupancy.
- Caches holding long-lived objects raise old-generation pressure even while cutting young allocations.

### With ZGC or Other Concurrent Collectors

- Pauses can be far shorter on many workloads, yet that never means **GC CPU = 0**.
- Measure concurrent GC work and app impact under **actual CPU quotas**.
- Conclusions like "caching raised GC pauses" or "caching had zero GC impact" must name the active collector.

**Never switch GC algorithms at the same time as cache policies and attribute CPU/latency shifts to the cache.** Keep Java version, collector, heap, container limits, and traffic identical; test collector changes in separate experiments.

## 12. Commonly Overlooked GC Costs

### 12.1. Cache Churn

Overly short TTLs or tiny capacities cause entries to enter and exit constantly:

~~~text
PUT value -> seconds later EXPIRE/EVICT -> MISS -> load -> PUT -> ...
~~~

Cache churn creates new objects, keys/metadata, and codec buffers without earning enough hits to justify the work. Rising eviction rates paired with climbing origin QPS and allocation rates warrant investigation.

### 12.2. Huge Objects and Deep Collection Graphs

One entry holding tens of thousands of DTOs, huge byte arrays, or deeply nested maps can:

- Pin large heap chunks, raising marking work.
- Require massive copies/deserialization on Redis fetches.
- Trigger allocation bursts and latency variance.

Instead of caching one 50 MiB report, split data appropriately, cache only IDs/summaries, or use a cheaper representation—**if query contracts and consistency allow**.

### 12.3. Mutable Values and Defensive Copying

Returning **the exact cached object** across requests saves allocations yet is dangerous if callers mutate it:

~~~java
ProductDto dto = cache.getIfPresent(key);
dto.getTags().add("special"); // If DTO is mutable, mutates the shared entry!
~~~

Prefer **immutable DTOs/value objects**, or make defensive copies when strictly necessary. Defensive copies raise allocations/CPU; measure and favor immutable data designs rather than mutating cached values.

### 12.4. Cache Key Cardinality

Keys embedding timestamps, request IDs, or unnormalized random filters turn nearly every request into a brand-new key. Hit rates collapse while useless keys/values linger, inflating GC and memory pressure. Canonicalize keys and include only parameters that affect the result.

## 13. Caffeine: Enforcing Capacity Caps and Collecting Stats

Local cache example:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;

final class ProductCache {
    final Cache<String, ProductDto> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();

    CacheStats snapshot() {
        return cache.stats();
    }

    long approximateCount() {
        return cache.estimatedSize();
    }
}
~~~

`recordStats()` exposes hits/misses, load successes/failures, load time, and evictions per Caffeine's API; `estimatedSize()` is an approximate mapping count, **not heap bytes**.

### Cap by Entry Count or Weight?

- `maximumSize(n)` fits when value sizes are fairly uniform.
- `maximumWeight(total)` + `weigher` helps when entry sizes vary widely. **Weight is an application-defined estimate**, not exact heap bytes without proper calibration.
- Standard Caffeine builders do not combine `maximumSize` and `maximumWeight` as **two independent additive limits**; pick one sizing model.
- `weigher` evaluates on insertion/update per cache semantics; if a value is **mutated internally** after `put`, recorded weight will not auto-adjust.

A cache of a few hundred giant payloads can consume massive heap despite tiny entry counts. Conversely, millions of tiny entries incur heavy key/metadata overhead. Measure footprint before picking size/weight limits.

### Does `recordStats()` Add Overhead?

Recording statistics adds modest CPU/concurrency overhead. Generally enable it in controlled benchmarks and production monitoring where needed, yet **never assume zero overhead**; at millions of lookups/sec, compare with/without stats if suspected as a bottleneck.

## 14. Redis: Eases App Heap While Still Consuming CPU

A Redis hit typically traverses:

~~~text
Java String key -> Redis command -> network
                 -> Redis key/TTL lookup, fetch bytes
                 -> network reply -> Java decode
                 -> new ProductDto/Map/String -> response
~~~

Storing DTOs in Redis lets JVMs share a working set and trims retained heap in many apps. Still:

- **Redis servers** burn CPU handling commands, lookups, expiry/eviction, and memory management.
- **Java clients** burn CPU on codecs, buffer copies, and JSON/object mapping.
- Network, TLS, connection pools, and retries consume latency and CPU.
- Large reads/writes increase bandwidth and temporary allocations.
- Redis fragmentation and `maxmemory` influence capacity/churn.

### Why Redis Cache Hits Can Generate Heavy Garbage

~~~java
String json = redis.opsForValue().get(key);  // May allocate String/buffers.
if (json == null) return null;

ProductDto product = objectMapper.readValue(
    json, ProductDto.class);                // Builds DTO/nested collections.
return product;
~~~

Every hit can allocate a fresh Java object graph. Redis caching still spares the database, yet **does not necessarily lower JVM allocation rates** relative to an L1 hit returning a cached object.

To optimize, evaluate faster codecs, smaller payloads, avoiding redundant serialization, or adding Caffeine L1 for hot keys. Still, never share mutable objects unsafely or swap codecs without schema/serialization compatibility tests.

## 15. Redis INFO to See Server-Side Costs

Common diagnostic commands:

~~~redis
INFO cpu
INFO stats
INFO memory
INFO commandstats
LATENCY LATEST
SLOWLOG GET 10
MEMORY USAGE tenant:acme:product:42
~~~

Useful fields:

| Signal | What to Inspect |
| --- | --- |
| `used_cpu_user`, `used_cpu_sys` and related CPU metrics | Redis process CPU; inspect deltas over windows rather than raw cumulative totals |
| `instantaneous_ops_per_sec` | Recent Redis operations rate |
| `keyspace_hits` / `keyspace_misses` | Server-perspective hit/miss ratio, not L1+L2 end-to-end |
| `expired_keys` / `evicted_keys` | TTL expirations vs. memory-pressure evictions |
| `used_memory` / `used_memory_rss` | Logical Redis memory vs. OS resident memory |
| `mem_fragmentation_ratio` | Fragmentation indicator; interpret alongside allocator/RSS |
| `cmdstat_get` and command stats | Call frequency and CPU per command per Redis version |
| Slowlog / latency events | Slow server commands/events; does not replace client network RTT |

Exact `INFO` keys and formats depend on Redis version/config; verify on your running instance. Redis stats **do not see** Caffeine L1 hits that never hit Redis, so Redis hit rates cannot replace end-to-end metrics. Never confuse `used_memory_rss` with Java heap: they are separate processes.

### Active/Lazy Redis Expiration Uses CPU

Redis detects expired keys on access and runs background expiration sweeps. If millions of keys share one TTL and expire together, Redis CPU can spike right as application misses surge. **TTL jitter** spreads key expirations, though it does not replace single-flight for concurrent misses on one hot key.

## 16. Spring Cache: Instrument Both Cache Providers and HTTP Paths

In Spring Boot:

~~~java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1")
    public ProductDto find(String tenantId, Long productId) {
        return repository.loadDetail(tenantId, productId);
    }
}
~~~

`@Cacheable` orchestrates lookups/loads via the `CacheManager`. It does not measure per-key CPU/GC, nor enforce TTLs/weights unless the provider is configured.

### Typical Micrometer / Actuator Signals

- **HTTP server request duration:** p50/p95/p99, throughput, error rate by endpoint/region.
- **JVM memory:** `jvm.memory.used`, `jvm.memory.max` (heap/nonheap and pools).
- **GC:** `jvm.gc.pause`, collection/allocation/promotion metrics where binders/runtimes expose them.
- **Process/system CPU:** `process.cpu.usage`, `system.cpu.usage`, or CPU time per environment.
- **Cache metrics:** hits/misses/evictions/size when providers are instrumented and bound.
- **Application metrics:** origin loads, load durations, serialization times, or allocation sampling per hit/miss path.

**Exact metric names and availability depend on Spring Boot/Micrometer versions, registries, binders, and cache registration.** Never assume every metric exists out of the box. Caffeine usually needs `recordStats()` for provider hit/miss metrics; caches created dynamically post-startup may need explicit binder registration.

### Measurement Rules

1. Use histograms/percentiles for **GC pauses and request latencies**, never means alone.
2. Check metric labels and denominators for L1/L2 hits to avoid wrongly multiplying rates.
3. Never use individual cache keys, raw user IDs, or tokens as labels (high cardinality).
4. Correlate request traces with CPU/GC profiles on the same build and load rather than guessing bottlenecks from one chart.
5. Monitor **process/container CPU** alongside CPU throttling; hitting quota limits spikes p99 even when overall CPU percentages look modest.

## 17. JVM GC Logs: Seeing What the Collector Is Doing

On Java 17+, Unified GC Logging can be enabled, e.g.:

~~~bash
java -Xms2g -Xmx2g \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
  -jar application.jar
~~~

This is an **example configuration**, not a command to execute here. Log paths, retention, and disk overhead must follow operational policies; GC logging carries its own I/O and storage footprint.

When reading logs, inspect:

- Collection frequency over time and GC phase types.
- Pre/post-GC heap sizes; live set indicating long-lived object retention.
- **Pause durations** and outliers.
- `User/Sys/Real` lines where recorded by the collector/version to compare **CPU time** vs. **elapsed time**.
- Full GCs, allocation failures, humongous allocations, or abnormal phases.
- Non-GC safepoint pauses, since not every application pause is GC.

**Never treat "total GC pause ms" as total GC CPU.** Concurrent collectors spend CPU in parallel with minimal app pauses. Conversely, a long pause can reflect OS scheduling or CPU throttling. Evaluate GC logs alongside CPU profiles and container metrics.

## 18. Java Flight Recorder: Pinpointing Allocation and CPU Hotspots

**JFR** reveals allocation stack traces, in/out-of-TLAB allocations, execution samples, thread states, and GC events over a targeted load window.

An example capture command:

~~~bash
# PID is an authorized JVM process; select appropriate settings.
jcmd <PID> JFR.start name=cache-test settings=profile duration=120s filename=cache-test.jfr
~~~

This is an **illustrative command for authorized environments**, not executed in this lesson. In real use, select safe durations, sampling rates, output paths, and overhead limits; avoid capturing sensitive data/traces outside policy.

### Questions Profiles Answer

| Hotspot Found | Hypothesis |
| --- | --- |
| `ObjectMapper.readValue` heavy allocations | Redis hits deserializing DTOs/nested lists too frequently |
| `ObjectMapper.writeValueAsBytes` or codecs | Cache population / HTTP serialization driving CPU and buffers |
| JDBC row mapping | High cache misses or low hit rate |
| Hash/equality/key building | Complex keys, constant String creation, hot lookups |
| Cache maintenance/eviction | TTL/size causing churn or lock contention |
| GC threads prominent in CPU profile | Live set / allocation rate / CPU quota needs review |
| Many blocked/waiting threads | Lock or pool contention, not pure CPU |

**Profiles provide evidence for hypotheses, not automatic final proof.** If `ObjectMapper` dominates CPU, verify whether it is cache JSON, HTTP responses, or logging rather than blaming Redis without isolating call paths.

## 19. Measure CPU Time and Wall-Clock Time Separately

A request spending 2 ms of CPU and waiting 80 ms on the database takes 82 ms wall time. Caching can eliminate the 80 ms wait and slash p99 while JVM CPU barely drops.

Conversely, a Redis cache hit taking 5 ms wall time might spend 2 ms in deserialization CPU. At 10,000 requests/sec, codec CPU becomes substantial despite low per-request latency.

### Complementary Measurements

- **CPU sampling profiles:** which methods actually burn CPU.
- **JFR allocation profiling:** which methods allocate the most bytes/operation.
- **Thread CPU time** where supported with acceptable overhead.
- **Latency spans:** `cache.lookup`, `redis.get`, `source.load`, `deserialize`, `serialize`, `cache.put`.
- **CPU throttling/GC profiles:** why wall time rises even when code hasn't changed.

Never measure CPU of a Redis operation by timing `redis.get()` and calling that Java CPU: it includes network and waiting. Use CPU profilers or thread CPU time for app execution, and Redis process metrics for server CPU.

## 20. Align Cache Metrics and GC Metrics on One Timeline

Example dashboard:

~~~text
Time (minute) | L1 hit | L2 hit | Origin QPS | Alloc MiB/s | GC pause p99 | JVM CPU
08:50         | 92%    | 75%    | 120        | 180         |  8 ms        | 45%
09:00 deploy  | 20%    | 75%    | 900        | 420         | 35 ms        | 85%
09:05 warm    | 87%    | 78%    | 160        | 205         | 12 ms        | 53%
~~~

**All figures are illustrative**, not real measurements. They support the hypothesis that **cold L1 post-deploy** spiked origin QPS, raised allocations, and worsened GC p99; once warmed, metrics recovered.

Yet alternative explanations exist:

- The deploy changed the JSON serializer, raising allocations despite identical hit rates.
- The JVM heap limit shrank, triggering more frequent GC.
- Higher Redis RTT kept more objects in-flight simultaneously.
- Tighter CPU quotas forced GC and app threads to contend for CPU.
- A batch invalidation wiped the hot set, spiking origin loads.

Never declare caching the sole cause from temporal correlation alone. Run controlled experiments or gather profiles/counters ruling out competing explanations.

## 21. Designing Reliable A/B Tests

To verify whether caching improves or worsens GC and CPU, compare configurations under matching traffic:

| Group | Test Setup | What to Isolate |
| --- | --- | --- |
| A | No service cache; direct source | Baseline app/DB CPU, allocations, and latency |
| B | Caffeine L1 only, bounded size/TTL | Retained heap impact and origin avoidance |
| C | Redis L2 only, bounded TTL | Codec/RTT impact, Redis CPU, JVM allocations |
| D | Caffeine L1 + Redis L2 | Combined multi-tier effect and memory footprint |
| E | L1+L2 with tuned weight/TTL | Impact of capacity/eviction/churn |

**Comparison requirements:**

1. Identical Java/GC collector, heap size, container CPU/memory limits, and JVM flags.
2. Identical request mix, key cardinality, hot/cold distribution, payload sizes, and write rates.
3. Identical origin state; in isolated benchmarks, prevent uneven DB buffer warmness between groups.
4. Separate **warm-up phase**, measuring both cold-start and steady-state behavior.
5. Equivalent error, retry, timeout, and stale-response contracts; never optimize by sacrificing correctness.
6. Run long enough to capture full GC cycles and TTL/eviction dynamics, not just a few seconds.
7. Repeat runs and inspect confidence intervals/distributions rather than picking one noisy run.

When A/B testing in production, ensure groups do not contend on a shared DB to the point of skewing each other's baselines. Use approved canary or traffic-replay setups with bounded load and monitor shared dependencies.

## 22. Measure Cold Cache and Warm Cache Separately

### Cold-Start

~~~text
Deploy 20 new instances:
  Caffeine L1 is empty.
  Redis L2 may be warm or switching namespaces.
  Many keys miss together; loaders allocate many objects.
~~~

Here, CPU/GC can surge because of:

- Higher origin loads spawning temporary result sets and DTOs.
- Deserializing many Redis results to populate L1.
- Rapidly inserting cache keys/values, swelling retained heap.
- Warm-up batches running concurrently alongside user traffic.

### Steady-State

Once the working set stabilizes, high L1 hits can cut allocations. Yet a larger live set still increases marking/GC work. Synchronized TTL expirations still cause periodic miss/GC spikes.

**Never report one "cached CPU" figure without stating cold vs. warm**, as both phases behave very differently. With frequent rolling deployments, cold-start behavior strongly affects SLOs.

## 23. Optimize by Root Cause, Not Slogans

| Symptom | Hypothesis to Test | Experiment |
| --- | --- | --- |
| Live heap climbs sharply | Cache retains too many large objects/graphs | Bound size/weight, cap cardinality, exclude cold keys |
| High allocation MiB/s on Redis hits | JSON/byte-buffer deserialization churn | Profile codecs, trim payloads, consider Caffeine L1 |
| GC p99 pauses rise with cache | Live set / heap headroom / allocation bursts | Inspect GC logs/JFR, lower weight or change cache policy |
| High Caffeine eviction rate | Under-sized capacity or entry churn | Measure working set, TTL/weight, and origin QPS |
| High Redis CPU on TTL batches | Synchronized expiries, GET/SET storms, load | Add TTL jitter, tune shards/capacity, check command stats |
| JVM CPU rises while DB QPS drops | Cache codec/key/serialization CPU | CPU-profile each path; don't judge by hit rate alone |
| Origin QPS climbs with tiny L1 | Excess L1 misses; possible L2 misses/evictions | Analyze L1/L2 conditional hits; tune per tier |
| p99 climbs despite normal CPU | Network RTT, queues, locks, pool waits | Trace wall time, Redis/origin latency, CPU throttling |
| Traffic spikes post-invalidation | Cache stampede | Single-flight, backpressure, selective refresh/warm-up |

### Avoid Optimizing the Wrong Metric

Increasing cache capacity cuts origin QPS while growing live heap. Offloading to Redis shrinks JVM heap while raising Redis CPU and network cost. Raising TTL boosts hit rates while **aging data** if invalidation/versioning is lacking. Every change must pass latency, resource cost, freshness, correctness, and availability criteria.

## 24. TTL, Eviction, and Maintenance CPU

**Short TTL:** entries expire quickly → more misses/loads/serialization, raising allocations and origin CPU. **Long TTL:** hit rate may rise, yet retained heap/Redis memory and staleness risks grow.

In Caffeine, expiration and eviction occur during cache maintenance; memory reclamation does not necessarily match the exact expiration timestamp. In Redis, expirations, evictions, and memory management consume server CPU. **Never confuse a logically expired key with memory immediately reclaimed by GC.**

### Coordinating Multi-Tier TTLs

~~~text
Source value verified at 10:00, hardDeadline 10:05.
Redis L2 receives value at 10:00, max TTL 5 minutes.
Caffeine L1 fills from L2 at 10:04:59.

Wrong: L1 sets a fresh 2-minute TTL, keeping snapshot until 10:06:59.
Right: clamp L1 to remaining hardDeadline ~1 second
       (minus safety margin) or skip caching if already past deadline.
~~~

Mixed TTLs across tiers **do not automatically enforce freshness**. When L2 serves an aging value, inserting it into L1 with a fresh TTL extends origin age unintentionally. On DB mutations, after-commit invalidation and version barriers must still operate.

## 25. Cache Stampedes Spike CPU and GC Despite High Overall Hit Rates

A hot key expires under 1,000 requests/sec when origin loading takes 100 ms. Without load coalescing, dozens of requests launch concurrent loads, spawning storms of temporary objects/buffers, spiking CPU/GC, and potentially timing out the DB.

**Per-key single-flight** lets one leader perform the origin load while followers await the shared result or error. It cuts duplicate work without creating cache hits; followers still incur wait latency. When a leader fails, followers can fail together, requiring retry budgets, backoff, and circuit breakers against secondary retry storms.

Additional mechanisms:

- **TTL jitter** staggers expirations across **many keys** loaded in a batch; it does not stop stampedes on **one hot key**.
- **Proactive refresh / stale-while-revalidate** when stale data is contractually allowed.
- **Bounded concurrent origin loads** service-wide or per tenant/key group.
- **Selective warm-up** post-deploy instead of preloading everything and overloading GC/source.
- **Versioning/generations** blocking stale loaders from publishing after invalidation.

When CPU/GC spikes line up with TTL boundaries, inspect `source_load_total`, `singleflight_leaders/joins`, cache misses, allocation rate, and GC events on one timeline to distinguish stampedes from capacity evictions.

## 26. Preserving Correctness While Optimizing GC

Reusing objects saves allocations, yet never at the cost of correctness:

- **Immutable values:** prevent one request from mutating a cached DTO seen by other requests.
- **Keys isolating tenant/permissions/locale/currency:** never share non-equivalent objects to boost hit rates.
- **After-commit invalidation:** never cache uncommitted DTOs or invalidate prematurely so loaders reload old state.
- **Version-aware updates:** prevent concurrent writers/loaders from overwriting newer versions with older ones.
- **Read-your-writes:** users who just wrote version N must never read a version < N just because it's a fast hit.
- **Negative caching:** valid `ABSENT` differs from DB timeouts; never turn a timeout into a "CPU-cheap" empty placeholder.

A benchmark showing lower CPU while serving wrong cached data **is an invalid optimization**. Always present stale hits, version mismatches, and errors alongside CPU/GC results.

## 27. Case Study: Caching 50,000 Products Inflates Heap

**Hypothetical scenario:**

~~~text
Spring Boot service, Java 17, Caffeine L1 in front of Redis L2.
Read QPS:                        3,000/s.
Cached product detail entries:  50,000.
Estimated average payload:       4 KiB/entry.
L1 hit rate:                    92%.
Incident: post-deploy, GC p99 pauses climb and pod CPU increases.
~~~

50,000 × 4 KiB ≈ **195 MiB estimated payload**, excluding keys, object graphs, and metadata. If every JVM caches all 50,000 entries across 20 JVMs, total footprint far exceeds one shared Redis even though each JVM has its own heap cap.

### Hypotheses

1. Java objects are heavier than JSON payloads due to nested collections/Strings.
2. Simultaneously warming 50,000 entries creates allocation bursts and bloats the live set.
3. Previously L1 capped at 10,000 hot keys; the deploy widened `maximumSize`, retaining cold keys.
4. A new serializer allocates extra DTOs and map copies.
5. Container heap limits or CPU quotas changed in the deploy, unrelated to cache policy.

### Investigation Procedure

1. Capture pre-deploy baselines: post-GC live heap, allocation rate, GC p95/p99 pauses, CPU, cache size, L1/L2 hits, origin load.
2. Inspect GC logs/JFR to see which objects stay alive and which methods allocate heavily.
3. Compare heap/CPU quotas, Java versions, collectors, and traffic profiles before vs. after.
4. Canary `maximumSize(10_000)` or a calibrated `maximumWeight` while holding everything else constant.
5. If shrinking L1 raises Redis QPS slightly without raising origin QPS while cutting GC/p99, it may be a worthwhile trade-off.
6. Re-measure past warm-up across full TTL/invalidation cycles to avoid transient conclusions.

### Evaluation Criteria

Never pick a setup solely because GC pauses shrank. If shrinking caches spikes Redis/DB load, overall latency or cost may worsen. Pick the configuration minimizing **resource cost per valid request** within SLO and consistency bounds.

## 28. Test Plan and Measurement Checklist

### Test Matrix

| Scenario | What to Observe |
| --- | --- |
| High-frequency L1 hits with immutable DTOs | Allocations/op and lookup CPU; HTTP serialization still occurs |
| Redis hits with large JSON | JVM allocations/decode CPU, Redis server CPU, and RTT |
| Doubling L1 capacity | Live heap, old-gen occupancy, GC pauses/CPU, origin QPS |
| Cutting TTL from 5 min to 30s | Whether misses/loads/allocs rise or freshness improves |
| Long TTL on frequently mutating data | Stale hits and invalidation lag, not just GC |
| Warming tens of thousands of keys | CPU/GC spikes, memory headroom, and origin load |
| Mass invalidation | Whether single-flight/circuit breakers prevent stampedes |
| Redis unavailable | Whether app fallback overloads DB or GC |
| Cached object holding mutable collections | Concurrent requests do not corrupt shared values |
| 100x cache key cardinality jump | Whether cache size/evictions/live heap and hit rates degrade |
| Reduced container CPU limit | Whether CPU throttling/GC latency shifts |
| G1 vs. another collector | Isolate in separate experiment; never mix with cache changes |

### Pre-Report Checklist

- [ ] Documented Java version, GC collector, `-Xms`/`-Xmx`, and container CPU/memory quotas.
- [ ] Measured **allocation rate**, post-GC live heap, and **GC pause p95/p99**—not merely instantaneous heap used.
- [ ] Measured app CPU, GC overhead, and Redis/origin CPU in **separate processes**.
- [ ] Separated L1 hits, conditional L2 hits, origin loads, and request failures.
- [ ] Collected JFR/GC logs or profiler data identifying exact allocation/CPU call stacks.
- [ ] Captured Redis `INFO cpu/stats/memory`, egress, and latency when using Redis L2.
- [ ] Measured post-rollout cold cache and steady-state in separate windows.
- [ ] Held request mix, key cardinality, payloads, update rates, JVM flags, and heap/quotas identical across comparisons.
- [ ] Monitored TTL/eviction, cache churn, invalidation, and origin load spikes.
- [ ] Included **single-flight, backpressure, and retry budgets** when misses can flood the origin.
- [ ] Verified value immutability, authorization, versioning, and freshness—never optimizing via wrong caches.
- [ ] Reported CPU/cores and memory/bytes per request alongside p95/p99 latency and end-to-end cost.
- [ ] Kept cache keys/user IDs/tokens out of high-cardinality metric labels.
- [ ] Flagged illustrative assumptions and uncertainty rather than treating one benchmark as final truth.

## 29. Case Exercises

### A. Hit Rate Is High Yet GC Still Climbs

A service adds Caffeine, hits 98% L1 hit rate, yet live heap climbs from 400 to 900 MiB and GC CPU rises. Can you conclude caching reduced resource costs?

**Hint:** No. High hit rates can lower origin load while raising retained heap and GC marking. Measure app CPU, GC, Redis/origin, p99, and memory before/after; trial weight/hot-set limits.

### B. Redis Hits Yet App CPU Climbs

Without caching, a simple query returned only a few fields. With Redis, every hit deserializes 200 KiB of JSON into thousands of objects, driving up app CPU. What should you inspect?

**Hint:** Codec allocations, oversized payloads, nested collections, HTTP serialization, and object lifetimes; trim payloads or use selective L1 caching where suitable.

### C. Compute Origin QPS and Application CPU

Given `Q=4,000/s`, `h1=80%`, `h2=75%` on L1 misses, `c1=0.02 ms`, `c2=0.25 ms`, and `co=0.60 ms`, calculate origin QPS and CPU cores for the modeled steps.

**Hint:** 800 Redis lookups/s, 200 origin loads/s, and ~**0.4 cores** for the listed steps; excludes total application and database CPU.

### D. `maximumSize` vs. `maximumWeight`

A cache holds 1,000 small 2 KiB keys and 100 large 20 MiB keys. Does `maximumSize(1100)` guarantee RAM stays below 200 MiB?

**Hint:** No. Entry counts do not bound bytes; the 100 large values alone exceed ~2,000 MiB of payload. Use weights/size caps, separate key groups, or avoid caching huge objects.

### E. Lower GC Pauses Yet Higher Total CPU

After switching from G1 to a concurrent GC, pauses dropped while total CPU rose. Does that prove caching caused the issue?

**Hint:** No. Different collectors schedule work and CPU differently; separate collector experiments from cache policy changes and check concurrent GC CPU and throttling.

### F. Short TTL Causes Cache Churn

Product details have a 5-second TTL; each origin load takes 100 ms and allocates 200 KiB of temporary objects. Under sparse traffic, hit rate is low and evictions/misses climb. What would you measure and change?

**Hint:** Source QPS, allocation MiB/s, GC frequency, TTL, and key reuse. Lengthen TTL if freshness permits, add event invalidation/versioning, or cache only hot keys and skip cold ones.

### G. GC Spike After Invalidation

100 hot keys are deleted simultaneously. Concurrent requests immediately reload them, spiking GC p99. Does TTL jitter completely fix this?

**Hint:** No—this is an invalidation-driven miss storm. Use single-flight, concurrency limits, staggered warm/refresh, and backpressure; TTL jitter only staggers natural expirations across keys.

### H. Reporting Total Cost

After adding Redis, JVM CPU drops 20% and origin DB QPS drops 80%, yet Redis requires a 3-node cluster and cross-zone egress rises. How should this be reported?

**Hint:** Report JVM CPU/RAM **alongside** Redis/DB/network costs, conditional hit rates, p99, availability, and freshness. "JVM CPU down 20%" does not prove total system cost dropped.

## Summary

**Measuring cache impact on garbage collection and CPU** requires watching **retained objects, new allocations, GC pauses/CPU, application CPU, Redis, data sources, and end-to-end latency** together. Caffeine L1 avoids allocations and network hops while pinning long-lived object graphs that increase heap and marking; Redis L2 frees application heap while adding codec/network CPU per hit and server-side Redis work. TTLs, evictions, capacities, refreshes, and cache stampedes shift CPU/GC profiles over time.

Measure **L1/L2 hits separately, origin loads, allocation MiB/s, post-GC live heap, GC pause p95/p99, process/container CPU, and Redis metrics** across both cold-start and steady-state phases. Use **GC logs, JFR/CPU profilers, and controlled A/B tests** to pinpoint causes, then tune value formats, key cardinality, size/weight caps, TTLs, warm-ups, and origin concurrency limits. A strong cache solution achieves not just high hit rates, but **balanced resource costs, SLO-compliant p99, version-accurate data, and guaranteed freshness**.
