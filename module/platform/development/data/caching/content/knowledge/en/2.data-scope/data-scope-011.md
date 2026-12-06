# Setting Latency, Origin Load, and Resource Limit Targets

> **Chapter:** Data Scope  
> **Module:** `DATA_CACHING`

## 1. Start from Operational Requirements

Cache design must begin with who the system serves, at what load, and at what quality level. Caching lowers latency and calls to the data source, yet the cache itself consumes memory, CPU, network bandwidth, and operational effort. A setup with a high hit rate can still fail if it exhausts application heap, overloads Redis, or retains too much low-value data.

In the **DATA_CACHING** module, the goal is to reduce latency and load on the data source while keeping correctness, freshness, and capacity under control. Therefore, before picking cache keys, TTL, eviction, invalidation, or technologies like Caffeine and Redis, translate product requirements into measurable budgets:

- **Latency budget:** Maximum desired response times at p50, p95, and p99 percentiles under corresponding load conditions.
- **Origin load budget:** Queries/second, concurrent connections, CPU, or I/O that the database or origin service can allocate to this read flow.
- **Cache resource budget:** Maximum memory, CPU, network bandwidth, connections, entry counts, and refresh cost.
- **Freshness budget:** Maximum allowed lag behind the origin, per usage context.
- **Error budget:** Acceptable error rate and outage tolerance; behavior when the cache or origin is unavailable.

Budgets must be defined together. Longer TTLs can boost hit rates while increasing data age and memory retention. Smaller cache caps cut memory cost while raising evictions and misses, driving higher origin load.

## 2. Profile the Workload Before Setting Numbers

Reasonable targets cannot be set from knowing only "the API gets lots of reads." Build a traffic profile for each endpoint or dataset.

| Workload Attribute | What to Collect | Why It Shapes the Cache |
| --- | --- | --- |
| Traffic | Average RPS, peak RPS, bursts, seasonality, peak duration | Defines required capacity and miss volume hitting origin |
| Key distribution | Distinct keys, top-key read share, hot-vs-cold skew | Determines whether the cache can hold the working set |
| Read/write pattern | Read/write ratio, update counts, batch updates, invalidations/sec | Governs TTL, refresh cost, and stale-data risk |
| Data size | Key size, payload, metadata, and size distribution | Determines memory footprint and bandwidth |
| Request path | Origin calls per cache miss, multi-service fan-out, sub-queries | One miss can amplify into multiple origin calls |
| Isolation scope | Tenant, user, locale, permissions, data version | Multiplies cardinality and affects key safety |
| Freshness | Rate of data change, event propagation lag, read-after-write needs | Bounds TTL and invalidation choices |

### 2.1. Measure Real Load Rather Than Averages Alone

Average RPS hides short spikes. For example, an API averaging 400 requests/second can surge to 2,000 requests/second for 30 seconds after a push notification. Sizing only for averages leaves both cache and origin exposed during bursts.

Distinguish:

- **Average load:** Mean load over a long window; useful for estimating ongoing cost.
- **Peak load:** Highest load over the chosen measurement window; useful for capacity sizing.
- **Burst:** Sudden short-lived traffic spike; useful for testing queues, connection pools, and cache stampedes.
- **Sustained peak:** High load held long enough for memory, GC, CPU, connections, and origin limits to surface.

Record both ramp rate and duration. Two systems with identical peak RPS—one spiking for 2 seconds, the other holding for 20 minutes—impose very different operational pressures.

### 2.2. Key Distribution Determines the Working Set

If 90% of requests target 5% of keys, a cache can achieve a strong hit rate with modest capacity. If requests spread nearly uniformly across millions of keys, that same capacity fails to hold the active set.

Do not merely count total rows in the database. Measure keys accessed within a window matching the planned TTL, per-key frequency, and actual group sizes. This is the **working set** the cache must retain to serve the majority of reads.

## 3. Setting a Latency Budget

### 3.1. Define SLOs at the API Boundary

User-perceived latency is end-to-end request latency. It spans gateway, application, cache, network, data source, processing, and response serialization. Never define an SLO based solely on `cache.get()` duration.

A target should specify at least:

1. Which endpoint or action is measured.
2. Which percentile is committed, such as p95 or p99.
3. Target load level and workload mix.
4. Evaluation time window.
5. How data conditions and errors are counted.

Example: "For `GET /catalog/products/{id}` at 1,500 RPS peak over 15 minutes, p95 < 120 ms and p99 < 250 ms; successful requests counted per API contract." This is verifiable, unlike "the API must be fast." These numbers are illustrative examples and must be confirmed against product needs and baseline measurements.

### 3.2. Allocate Latency Budget Across Segments

Suppose the end-to-end goal is 120 ms. The team can sketch an internal breakdown:

| Component | Illustrative Budget |
| --- | ---: |
| Gateway and ingress network | 10 ms |
| App processing before/after cache | 20 ms |
| Cache lookup (including network if Redis) | 5 ms |
| Origin read on miss | 70 ms |
| Serialization and response write | 10 ms |
| Variance headroom | 5 ms |
| **Total** | **120 ms** |

This is a planning budget—not adding independent p95s to derive end-to-end p95. Component latencies have different distributions and correlations; verifying the SLO still requires end-to-end request measurement. With local Caffeine, cache lookup is very fast but never zero. With Redis, include network hops, connection pooling, and Redis load.

Track cache hit and cache miss paths separately. Even when misses are only 5% of requests, end-to-end p95 can still land inside the miss cohort depending on the distribution; a great hit p95 does not guarantee the API's p95 meets target.

### 3.3. Never Substitute Averages for Percentiles

Suppose 92% of requests are 4 ms hits and 8% are 75 ms misses. Weighted mean latency is:

```text
Mean latency ≈ 0.92 × 4 ms + 0.08 × 75 ms
             ≈ 9.68 ms
```

A 9.68 ms average does not mean p95 is 9.68 ms. Because misses make up 8%, p95 falls inside the miss group near miss latency. Collect request-level histograms or percentiles rather than extrapolating percentiles from means.

Evaluate the cache under both warm conditions (working set populated) and cold conditions (empty or freshly restarted). Rolling restarts, simultaneous deploys, or Redis loss can push many requests onto the miss path simultaneously.

## 4. Setting an Origin Load Budget

A primary goal of caching is capping load on the database or origin service. For sizing, know how many queries/second the origin can handle after subtracting capacity needed by other flows.

### 4.1. Estimating Miss Rate and Origin QPS

Assuming one cache key per request and one origin call per miss:

```text
Miss RPS   = Request RPS × (1 − Hit ratio)
Origin QPS = Miss RPS × Origin calls per miss
```

If one miss triggers multiple queries or downstream calls, multiply by actual call count. Also add load from background refreshes, prewarming, retries, and uncached paths.

**Example:** An API receives 2,000 requests/second. Target hit ratio is 92%. Each miss triggers an average of 1.5 origin queries because the endpoint loads related data.

```text
Miss RPS              = 2,000 × (1 − 0.92) = 160
Origin QPS from miss  = 160 × 1.5 = 240
```

The origin must handle roughly 240 queries/second for this flow, before background refreshes, retries, writes, and other consumers. A 92% hit ratio is meaningful only when measured on the specified workload and window.

### 4.2. Deriving Minimum Hit Ratio from Origin Budget

Invert the formula to estimate the required hit ratio. If the origin allocates only 300 QPS to this read flow, request rate is 2,000 RPS, and each miss generates 1.5 queries:

```text
Origin QPS = Request RPS × (1 − h) × Calls per miss
300       ≥ 2,000 × (1 − h) × 1.5
1 − h     ≤ 300 / 3,000
h         ≥ 0.90  (90%)
```

Minimum hit ratio under this simple model is 90%. Targeting 92% projects 240 QPS, leaving 60 QPS inside the 300 QPS budget for fluctuations. This buffer does not replace dedicated budgets for other flows.

Never make hit ratio the sole target. A cache can boost hit ratio by retaining stale data too long—violating freshness budgets—or caching too many keys—breaching memory limits. The real goal is **keeping origin load inside budget while meeting freshness and resource constraints**.

### 4.3. Budgeting for Stampedes, Retries, and Refreshes

Origin QPS derived from steady hit ratio ignores simultaneous misses on a hot key. If 500 concurrent requests read an expired key without request coalescing, hundreds of identical queries can hit the origin.

When budgeting, account for:

- **Concurrent misses:** How many concurrent requests can miss the same key or key group.
- **Retry amplification:** Retries across apps, gateways, and client libraries can multiply origin calls.
- **Refresh traffic:** Early-refresh or prewarming jobs also consume QPS.
- **Cold starts:** Many new instances starting together load local caches concurrently.
- **Fallback:** When the cache fails or times out, read traffic can fall straight onto the database.

Concurrency caps, single-flight, TTL jitter, timeouts, and circuit breakers help contain these effects. When the cache fails, do not allow unbounded fallback to the origin; apply bulkheads, rate limits, or fail-fast policies per contract.

## 5. Setting Cache Memory Limits

### 5.1. Estimating Per-Entry Footprint

JSON or object payload is not all the memory a cache uses. Each entry also carries keys, metadata, internal data structures, object references, alignment padding, and runtime/provider overhead. Redis adds data-structure and allocator overhead; Caffeine incurs JVM object overhead.

Initial estimate:

```text
Cache memory ≈ Entry count × Measured resident size per entry
```

Obtain `Measured resident size per entry` by testing on the exact runtime version, data shape, and provider. Never treat serialized payload size as exact resident memory.

**Example:** Testing shows one entry averages 4 KB resident in local cache. To retain 100,000 entries:

```text
100,000 × 4 KB ≈ 400,000 KB ≈ 400 MB (approx.)
```

If running 4 Caffeine instances each retaining the same working set, total fleet memory for the cache is ~1.6 GB. Each JVM must still have enough heap individually; you cannot sum RAM across four machines to conclude one JVM has enough heap.

Adding 30% headroom for size variance and operations gives a planning target of ~520 MB per instance here. Thirty percent is an illustrative assumption that must be tuned for GC, remaining heap, and actual load.

### 5.2. Use Hard Caps and Headroom

Caches should have explicit size or weight limits. With Caffeine, use `maximumSize` or `maximumWeight` paired with a `weigher`. With Redis, configure `maxmemory` and an appropriate `maxmemory-policy`. TTL does not replace capacity caps: if keys are created faster than they expire, memory can still grow sharply before old entries time out.

Headroom is the buffer needed to absorb variance and operational tasks. For instance, never set Redis `maxmemory` to 100% of host RAM, because Redis needs memory for its process, replication, client buffers, persistence, and the OS. Likewise, never dedicate the entire JVM heap to Caffeine, because the application needs memory for business objects, requests, threads, and GC.

Set alerts before exhaustion thresholds, monitor growth trends, and define actions when hitting limits: eviction, tighter admission, shorter TTLs, dropping low-value key groups, or adding capacity. Actions must align with freshness and origin-load goals.

### 5.3. Cardinality, Size, and TTL Jointly Determine Capacity

Entry count can explode when keys include dimensions like tenant, locale, user, search filters, and versions. An API with a few thousand products caching arbitrary filter combinations can spawn millions of keys.

Capacity estimation must inspect:

- Distinct keys created within one TTL window.
- Average and upper-percentile entry sizes.
- Fraction of keys actually re-read before expiration.
- Replicas across instances or cache replicas.
- Provider metadata, internal structures, and buffers.
- Key creation rate versus eviction and expiration rates.

Longer TTLs keep entries resident longer and usually expand the working set. Shorter TTLs retire entries sooner, potentially lowering memory while increasing misses. Eviction enforces hard bounds, yet overly frequent eviction pushes load back onto the origin.

## 6. CPU, Network, and Connection Limits

### 6.1. CPU and Processing Overhead

Cache lookups are not uniformly cheap. Serializing/deserializing large objects, compression, complex key hashing, object copying, and handling misses can consume significant CPU. Background refreshes also burn CPU while serving live traffic.

Monitor per-process and per-cache-node CPU, serialization time, miss-handling duration, GC pauses, refresh task counts, and queue depths. If CPU rises after enabling caching, inspect payload sizes, serialization frequency, contention, and client usage before assuming the cache lowered total load.

### 6.2. Network Bandwidth and Latency

Distributed caches like Redis add a network hop. For tiny values, network time can dominate lookup latency; for large payloads or high RPS, bandwidth and buffer copies become limiting factors.

Rough traffic estimate:

```text
Network throughput ≈ Requests to cache per second × Average bytes transferred
```

Count both reads and writes, protocol overhead, replication, and refreshes. For example, 5,000 reads/second transferring an average of 8 KB produces ~40 MB/s of read payload traffic before overhead. This is a bandwidth estimate, not a live network measurement.

Local Caffeine avoids cache network hops while multiplying memory per JVM and requiring cross-instance invalidation. Redis shares memory over the network, avoiding full duplication per JVM while introducing Redis and network dependencies. Base the choice on latency budgets, resources, and sync requirements.

### 6.3. Connection Pools and Concurrency

Increasing connections to Redis or a database does not automatically boost throughput. Too many connections raise context switching, memory usage, and server contention. Too few create queueing and inflate p99.

Define connection timeouts, command timeouts, pool bounds, max concurrency, and wait limits. On cache-to-DB fallback paths, cap concurrent requests to protect the origin's connection pool. When an origin is already overloaded, aggressive retries usually make matters worse.

## 7. Integrated Budget Design Example

Suppose a team serves a catalog read API. The numbers below are hypothetical to illustrate turning requirements into measurable targets.

### 7.1. Requirements and Workload

| Attribute | Assumption |
| --- | ---: |
| Peak request rate | 2,000 RPS |
| Peak duration to sustain | 15 minutes |
| Target cache hit ratio | ≥ 92% |
| Average origin queries per miss | 1.5 |
| Origin budget for this flow | 300 QPS |
| Measured resident entry size | 4 KB |
| Working set to retain | 100,000 entries |
| Application instance count | 4 |

### 7.2. Operational Targets

| Goal | Illustrative Target | How to Verify |
| --- | --- | --- |
| Latency | p95 ≤ 120 ms, p99 ≤ 250 ms at 2,000 RPS | End-to-end load test, separate hit/miss and inspect histograms |
| Origin load | ≤ 300 QPS for catalog read path | Count origin queries including misses, refreshes, and retries |
| Freshness | 99% of catalog updates visible within ≤ 30 seconds | Record version at origin and compare served version |
| Caffeine memory | ~400 MB/instance for working set, plus approved headroom | Measure resident heap, GC, and entry counts per JVM |
| Bursts | Do not breach allocated origin concurrency on hot-key expiry | Concurrency tests while monitoring DB connections/QPS |

At a 92% hit ratio, estimated origin QPS is 240, under the 300 QPS budget. The 60 QPS buffer covers refreshes, variance, and secondary load within allocation; if other flows share that origin, subtract their load first.

If local caches replicate across four instances, each instance needs roughly 400 MB for the same working set per the assumed measurements. With 30% headroom, planning target is ~520 MB per instance. Confirm available heap and GC impact before approving.

### 7.3. When a Target Is Missed

| Symptom | Causes to Investigate | Controlled Adjustments |
| --- | --- | --- |
| p95 meets target, p99 spikes | Concurrent misses, hot keys, Redis timeouts, pool queues | Single-flight, TTL jitter, proper timeouts, concurrency caps |
| Origin QPS exceeds budget | Low hit ratio, huge key cardinality, eviction, excessive retries or refreshes | Inspect working set, admission, refresh rate, keys, retry policy |
| Memory grows steadily | Unbounded keys, excessive TTL, large payloads, non-expiring entries | Cap size/weight, audit cardinality, measure resident size and TTL |
| Freshness fails | Long TTL, lost invalidations, lagging replicas, unsynced local caches | Track versions, check event flow, tighten stale window or alter read path |
| Cache spikes CPU/GC | Many large objects, serialization, copying, heap pressure | Shrink payloads, adjust data structures, cap cache, profile GC |
| Redis network bottlenecks | Large payloads, high RPS, excessive round trips, mis-sized pool | Bounded batching, trim payloads, colocate cache closer to app, measure bandwidth |

Never adjust TTL or capacity in isolation. Re-verify every change across all four dimensions: latency, origin load, freshness, and resource usage.

## 8. Translating Budgets into Cache Configuration

Once workload and budgets are established, pick configurations per cache tier.

### 8.1. In-App Caffeine

Caffeine fits when low-latency local caching is needed. Choose `maximumSize` or `maximumWeight`, expiration policies, loading behavior, and cross-instance invalidation. Illustrative configuration:

```java
Cache<String, ProductView> productCache = Caffeine.newBuilder()
    .maximumWeight(400_000_000L)
    .weigher((String key, ProductView value) -> estimateWeight(key, value))
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
```

This shows Caffeine API usage; `maximumWeight` limits weight returned by `weigher`, not automatically exact heap bytes. `estimateWeight` must be defined and calibrated via measurement. If strict memory bounds are critical, monitor real heap usage and preserve JVM headroom.

### 8.2. Shared Redis

For Redis, define `maxmemory`, eviction policy, per-dataset TTLs, timeouts, connection pools, and replication needs. Monitor used memory, fragmentation, evicted keys, expired keys, command latency, connected clients, and network throughput.

Giving keys a TTL does not guarantee Redis stays within expected memory: key creation rate, value size, replication, and buffers all contribute. Verify behavior at `maxmemory`, especially if the same Redis instance holds non-evictable data.

### 8.3. Spring Cache as the Integration Layer

Spring Cache offers abstractions like `@Cacheable`, `@CachePut`, and `@CacheEvict`. Annotations organize cache interactions in code, while resource budgets depend on the underlying cache provider and actual configuration. The exact same annotation can run on local Caffeine or distributed Redis with completely different latency, memory, and failure profiles.

Accordingly, when setting targets, explicitly document provider, cache manager, TTL, capacity limits, and provider-failure behavior. Never treat adding `@Cacheable` as proof that origin load, memory, or latency stays within budget.

## 9. Verification and Tuning Workflow

A verification cycle should include these steps:

1. **Measure baseline:** Run a representative workload with caching off or against a control config; capture p50/p95/p99 latency, origin QPS, CPU, memory, and errors.
2. **Warm cache:** Populate the working set, run steady load, and measure hit ratio, origin QPS, latency, resident memory, and network.
3. **Peak and burst:** Ramp to planned peak, then inject bursts; inspect hot keys, queues, connection pools, and stampedes.
4. **Test mutating data:** Update the origin, measure time until new versions appear on each instance, and verify the freshness budget.
5. **Test resource limits:** Push cache near size/memory limits and observe eviction, GC, Redis `maxmemory`, and origin impact.
6. **Test dependency failures:** Slow down or disconnect the cache, then simulate slow/failing origins; verify timeouts, fallbacks, circuit breakers, and per-endpoint staleness limits.
7. **Finalize SLOs and alerts:** Approve configuration only when all budgets hold simultaneously under agreed workloads; add alerts with thresholds and clear owners.

Before-and-after runs must use identical datasets, read/write ratios, key distributions, and load levels. Comparing a warm-cache test against a cold-database test reveals nothing reliable about real impact.

### Minimum Dashboard

| Group | Metrics to Track |
| --- | --- |
| Latency | API p50/p95/p99, cache hit latency, miss latency, Redis command latency, timeouts |
| Origin load | Origin QPS, query latency, connection pool usage, retries, fallbacks, refresh QPS |
| Cache | Hit/miss ratio, entry count, evictions, expirations, refresh failures, stampede waiters |
| Resources | JVM heap and GC pauses, Caffeine estimated size/weight, Redis memory and fragmentation, CPU, network throughput |
| Freshness | Entry age, source version vs. served version, invalidation delay, stale response counts |
| Availability | Success rate per contract, dependency errors, circuit-breaker open duration, fallback success rate |

Do not rely solely on single-threshold alerts. Rising memory alongside climbing evictions and origin QPS signals something different from flat memory with rising Redis latency from network issues. Correlating multiple metrics isolates root causes and prevents wrong fixes.

## 10. Pre-Production Checklist

- [ ] Profiled peak RPS, bursts, peak duration, and key distribution.
- [ ] Measured baseline and defined API-boundary latency SLOs.
- [ ] Calculated origin QPS from miss rate, fan-out, refreshes, and retries.
- [ ] Reserved headroom for the database and co-located flows sharing the origin.
- [ ] Measured resident entry size and target working set.
- [ ] Configured size/weight or `maxmemory` caps and alert thresholds.
- [ ] Accounted for replicated memory across JVMs or replicas.
- [ ] Defined timeouts, concurrency caps, connection pools, and fallbacks.
- [ ] Established business freshness budgets and invalidation rules.
- [ ] Tested cold starts, hot keys, bursts, evictions, and cache/origin failures.
- [ ] Built dashboards for latency, origin load, freshness, and resources.

## 11. Self-Check Questions

**Case A.** An API receives 1,000 RPS with an 85% hit ratio, and each miss runs two origin queries. What is the estimated origin QPS?

**Hint:** Miss RPS is `1,000 × 0.15 = 150`; origin QPS is `150 × 2 = 300`, excluding refreshes and retries.

**Case B.** Hit ratio rises from 90% to 98%, yet Redis memory doubles and freshness targets fail. Should you keep increasing TTL?

**Hint:** Not yet. Inspect cardinality, working set, entry sizes, and causes of stale data. Hit ratio is only one metric; memory and freshness budgets must hold.

**Case C.** p50 drops sharply after enabling Caffeine, while p99 stays unchanged. What should you inspect next?

**Hint:** Split hit/miss latencies, inspect hot keys, cold starts, evictions, GC pauses, and requests hitting the origin. A good p50 does not prove tail latency meets SLO.

**Case D.** Four application instances each run a 500 MB local cache. Can you claim the system uses only 500 MB for caching?

**Hint:** No. Each instance allocates its own memory; total fleet footprint is roughly 2 GB before overhead and headroom, and each JVM needs enough heap individually.

## Key Takeaway

Set cache targets from workload realities and service contracts: **required end-to-end latency, permitted origin load, acceptable data staleness, and allowed cache resources**. Use peaks and bursts for sizing, key distributions for working sets, miss rates for origin QPS, and resident measurements for memory bounds. Then verify latency, origin load, freshness, and resource usage simultaneously across Caffeine, Redis, or Spring Cache. A configuration is sound only when all critical budgets hold together under expected operating conditions.
