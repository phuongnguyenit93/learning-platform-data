# Evaluating Cache Value by Data Regeneration Cost

> **Chapter:** Data Scope  
> **Module:** DATA_CACHING

A query taking 200 ms looks like an attractive cache candidate. Yet if every request produces a distinct result that is never reused, caching only adds read, write, and memory overhead. Conversely, an aggregation taking 20 ms that gets called thousands of times per minute can yield huge gains if many requests share the result. Therefore, when deciding **which data should be cached**, evaluate **regeneration cost** alongside **how often the result is reused while still valid**.

This lesson falls under **DATA_CACHING**: designing caches to reduce latency and origin load while controlling correctness, freshness, and capacity. Examples connect to cache keys, TTL, eviction, invalidation, stampede protection, distributed caching, and choosing Caffeine, Redis, or Spring Cache; the central focus is **evaluating value before implementing**, then verifying with operational metrics.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Break down the cost of regenerating a result into latency, CPU, I/O, database queries, external service calls, and operational cost.
2. Distinguish **results expensive to produce** from **results worth caching** based on per-key reuse, validity window, and update frequency.
3. Estimate benefits from hit rate and cache read/write overhead using a simple quantitative model.
4. Identify when staleness risk, capacity cost, or cache stampede outweighs expected savings.
5. Propose before/after measurements to decide whether to keep, tune, or remove a cache in a real system.

## 2. What Is "Data Regeneration Cost"?

**Data regeneration** is re-executing the work needed to produce the result stored in cache: querying databases, calling APIs, computing reports, joining multiple sources, or serializing a large object. The authoritative data source still determines correctness; the cache merely avoids repeating that work when permitted.

For example, an API returning a store's daily total revenue must:

```text
Receive request
    |
    +--> Authorize store scope
    |
    +--> Read thousands of transactions from database
    |
    +--> Sum and group by transaction type
    |
    +--> Merge currency metadata
    |
    +--> Serialize JSON and return response
```

If many users in the same store query this report, recomputing it every time wastes resources. Still, **cost** here is not merely one request's wait time:

| Component | How to Observe | Why It Matters |
| --- | --- | --- |
| **Regeneration latency** | Time from start of load until result is ready, including p50/p95/p99 | Determines user-facing speed improvement. |
| **CPU** | Application and database CPU time | Heavy calculations can cap throughput even when latency looks modest. |
| **Database I/O** | Query count, rows scanned, logical/physical reads | Repeatedly recomputing results can saturate the database. |
| **Network and external services** | RPC/API call count, bytes transferred, timeouts | Regeneration can overload downstream services and hit rate limits. |
| **Direct monetary cost** | Billable API calls, extra provisioned resources | Reloads can cost money even when latency is low. |
| **Variance and failure exposure** | Failure rates, retries, tail wait times | Avoiding regeneration reduces reliance on stressed origins, though caches can also fail. |

Do not directly add "40 ms latency + 8 ms CPU + 2 DB calls" into a single number: they have **different units and meanings**. Pick the metric aligned with your goal—such as *average latency saved*, *database queries avoided*, or *verified operational cost*. When converting to money, use a validated cost model rather than treating 1 ms saved as a fixed dollar amount.

## 3. Two Questions That Determine Cache Value

### Question A: On a Cache Miss, How Expensive Is Regenerating the Result?

An indexed SQL lookup returning one row might take only a few milliseconds. A report scanning multiple tables, calling another API, and aggregating records can take hundreds of milliseconds. The second result typically offers **much higher savings per hit**.

### Question B: Before the Result Becomes Invalid, How Many Reads Will Hit the **Same Key**?

Suppose two tasks each take 100 ms to produce a result:

- **Task A:** 100 requests over 5 minutes all read the same report `report:tenant-7:today`. The first may miss, while many subsequent ones hit.
- **Task B:** 100 requests over 5 minutes use random filter combinations, generating 100 unique keys. Every read misses.

Per-request regeneration cost is identical, yet **cache value is completely different**. Caching pays off when expensive work **is reused often enough** while the result still meets freshness requirements.

> **Data-scoping principle:** Prioritize results that are both expensive to create and frequently re-read under the same key within a window where the business permits using a cached copy.

## 4. Understanding Factors That Govern Reusability

A system handling 10,000 requests/minute does not automatically achieve a high cache hit rate. Inspect the **access distribution across keys**, not just total volume.

| Factor | Impact on Potential Hit Rate | What to Check |
| --- | --- | --- |
| **Distinct key count (cardinality)** | Many single-use keys drive high miss rates. | How many new keys appear per minute/hour? |
| **Access skew (hot keys)** | A heavily read subset generates frequent hits. | What percentage of traffic hits the popular key group? |
| **TTL and validity window** | Too-short TTLs expire keys before reuse. | How far apart are consecutive reads for the same key? |
| **Update / invalidation frequency** | Every deletion forces another reload. | How often does a key change compared to how often it is read? |
| **Capacity and memory limits** | Premature eviction drops actual hit rate. | Does the working set fit within cache capacity? |
| **Cache scope** | Local caches split traffic across instances; shared caches pool demand. | How many instances exist and how is traffic routed? |
| **Key structure** | Overly specific keys fragment reads; under-specified keys return wrong data. | Does the key capture tenant, permissions, filters, locale, and version as needed? |

**Simple illustration:** Within a key's valid window, 12 sequential reads ask for the same result with no eviction or invalidation. If the first misses and the next 11 hit, that 12-read group achieves `11 / 12 ≈ 91.7%` hit rate. This illustrates one key only; service-wide hit rate must be measured across all keys over a representative duration.

Keys must isolate access permissions properly. Tenant-private data cannot be cached globally under `dashboard:today`; at minimum consider `dashboard:<tenant-id>:today` plus every input variable affecting authorized output. **Never inflate hit rate by merging requests that must return different results.**

## 5. Pre-Cache Benefit Estimation Model

Define variables over the **same measurement interval**:

| Symbol | Meaning |
| --- | --- |
| `Q` | Read requests per second needing the result. |
| `h` | Cache hit ratio, from `0` to `1`. |
| `C_source` | Cost of regenerating one result from the origin, in a consistent unit. |
| `C_lookup` | Cost of checking the cache on **every** read, hit or miss. |
| `C_fill` | Additional cost to populate the cache after a miss. |
| `C_maint` | Refresh, invalidation, memory, and ops costs amortized per second, if quantifiable. |

Under a simple cache-aside model, ignoring unmeasured factors and assuming one miss triggers one regeneration:

```text
Without cache:
  Cost/sec ≈ Q × C_source

With cache:
  Cost/sec ≈ Q × C_lookup
           + Q × (1 − h) × (C_source + C_fill)
           + C_maint

Net benefit/sec ≈ Q × h × C_source
                  − Q × C_lookup
                  − Q × (1 − h) × C_fill
                  − C_maint
```

**Approximate break-even condition:**

\[
h\,C_{source} > C_{lookup} + (1-h)\,C_{fill} + \frac{C_{maint}}{Q}
\]

Apply addition/subtraction only when **every `C` uses the exact same cost unit**. For instance, use processing milliseconds to estimate mean latency, or measured CPU time to estimate load; never use request latency directly to compute cloud billing savings. The model also omits simultaneous misses on the same key multiplying regenerations when request coalescing is absent.

If optimizing **mean latency**, substitute path times for `C` to estimate:

\[
E[T_{cache}] \approx T_{lookup} + (1-h)(T_{source}+T_{fill})
\]

This is an idealized mean model. **Do not apply the same weighted-average shortcut to p95/p99**, because tail percentiles of a hit/miss mixture depend on the actual distribution and miss tail.

### Calculation Example for a Reporting API

Suppose steady-state measurements show:

- `Q = 200` requests/second, each requesting the same tenant/date report type.
- Without cache, mean regeneration time `T_source = 40 ms`.
- Cache lookup takes `T_lookup = 2 ms` on both hits and misses.
- Filling the cache on a miss adds `T_fill = 1 ms`.
- Trials show `h = 80%` once warmed up.

Excluding separate refresh/invalidation load:

```text
Origin reads before cache   = 200 /sec
Origin reads after cache    = 200 × (1 − 0.80) = 40 /sec
Origin reads avoided        = 160 /sec (80%)

Mean latency before         ≈ 40 ms
Mean latency after          ≈ 2 + 0.20 × (40 + 1) = 10.2 ms
Mean reduction              ≈ 29.8 ms/request (74.5%)
```

If each regeneration also consumes **6 ms of database CPU**, DB CPU time for this query drops from roughly `200 × 6 = 1,200 ms CPU/sec` to `40 × 6 = 240 ms CPU/sec`—saving about `960 ms CPU/sec`. That is estimated CPU time for this workload, before subtracting cache, refresh, or other CPU costs. Do not equate it directly with a guaranteed server bill reduction.

These estimates hold only if **hit rate, cache lookup cost, and fill cost** are measured on representative traffic. If keys are invalidated constantly or `h` drops sharply when adding instances, real savings can be far lower.

## 6. When High Regeneration Cost Still Does Not Justify Caching

### 6.1. Results Are Rarely Reused

A search API with dozens of filters and sort options may take 150 ms per call. If nearly every query forms a new key that does not repeat within TTL, the cache stores tons of entries while avoiding almost no loads. Consider **optimizing queries, indexes, batching, pagination, or query limits** first.

### 6.2. Data Changes Faster Than the Reuse Interval

Suppose an aggregate must update every second, while the same key is queried only once every 20 seconds. A freshness-compliant TTL is ~1 second, so entries expire before the next read. Stretching TTL to 30 seconds raises hit rate at the expense of violating freshness requirements. Always honor freshness limits before tuning hit rate.

### 6.3. Wrong Values Carry Severe Consequences

Inventory caching can serve **reference display** if the product tolerates a few seconds of lag. However, **order confirmation and stock deduction** must use concurrency-controlled checks and writes at the authoritative source. Be equally strict with credit limits, access permissions, payment states, and anything needing strong correctness. Caching never replaces transactions or concurrency control.

### 6.4. Values Are Too Large Relative to Savings

A single 5 MB entry read twice an hour can evict thousands of small, heavily accessed entries. Evaluate **benefit per byte of memory**, not merely milliseconds saved per hit.

### 6.5. Cache Access Costs as Much as Origin Access

A small in-process computation can be cheaper than a network round trip to Redis plus serialization and deserialization. Local Caffeine may beat Redis here, depending on memory and cross-instance sync needs. Sometimes the best choice is **no cache at all**.

## 7. Real Value Is Bounded by TTL, Invalidation, and Eviction

Suppose a report takes 80 ms to regenerate and is read frequently. A longer TTL raises potential hits, yet widens the staleness window if the origin updates without invalidation. A shorter TTL cuts staleness risk while creating more misses. To decide, set **business freshness limits** first, then optimize hit rate.

| Mechanism | When Does It Force Regeneration? | Impact on Cache Value |
| --- | --- | --- |
| `expireAfterWrite` / write TTL | After a fixed duration since write/load | Bounds reuse to a finite window; reads do not extend it |
| `expireAfterAccess` / idle expiry | After a period with no reads | Hot keys can live indefinitely; watch out if hard staleness caps exist |
| **Invalidation** | When the app knows origin data changed | Reduces hits slightly while preventing stale usage |
| **Eviction** | When cache hits memory/entry limits | Keys drop before TTL, lowering real hit rate below projections |
| **Refresh** | Proactive reload to keep entries fresh | Eliminates user-facing misses while still spending origin work |

When comparing options, count **proactive regenerations** triggered by refreshes and updates—not solely user-visible misses. A cache boasting a 99% hit rate that refreshes a large dataset every 10 ms can still hammer the origin.

### Per-Key Cost Model

Within one validity window, suppose a key sees `n` sequential reads, loads once, and suffers no invalidation, eviction, or refresh. Avoided origin calls are roughly `n − 1`; corresponding hit rate is `(n − 1) / n`. Yet if the key updates three times in that window, extra reloads occur; **measure hits over the real lifecycle**, not purely from total call volume.

When hot keys expire, an expensive key can be hit by hundreds of simultaneous origin calls (**cache stampede**). Real miss cost then far exceeds "one miss = one regeneration." Mitigate via per-key request coalescing, controlled refresh, TTL jitter, and concurrency caps. Across multiple instances, local coalescing **does not coordinate** other instances.

## 8. Retention Cost: Capacity, Key Count, and Headroom

A cache consumes space for keys, values, management metadata, data structures, and often fragmentation/serialization overhead. For instance, 100,000 results averaging 1.5 KiB payload already require roughly:

```text
100,000 × 1.5 KiB = 150,000 KiB ≈ 146.5 MiB raw payload
```

This figure **excludes** keys, management structures, allocator overhead, replication, and safety headroom. With four Caffeine instances each holding the same working set, total memory across the fleet multiplies accordingly—in exchange for ultra-low-latency in-process reads.

Once the working set exceeds capacity, the cache evicts entries early. Large, expensive-to-regenerate keys read occasionally can compete for memory against small keys read constantly. Estimate:

1. Distinct keys likely alive within the actual TTL.
2. Key/value size distributions (especially p95 and outliers).
3. Memory reserved for metadata, overhead, replication, and headroom.
4. Eviction rate, capacity-driven miss rate, and resulting origin impact.

Redis provides memory limits and eviction policies; Caffeine offers `maximumSize` and `maximumWeight`. **`maximumSize` caps entry count, not byte count**: if value sizes vary widely, weighted sizing or splitting cache groups may fit better.

## 9. Choosing Cache Placement Based on Regeneration Cost

Where the cache lives changes `C_lookup`, `C_fill`, `h`, and `C_maint`.

| Option | Cost Strength | Costs to Factor Into Comparison | Good Candidate to Trial When |
| --- | --- | --- | --- |
| **Local Caffeine** | Direct in-process reads, no network round trip | Memory multiplied per instance; separate warm-ups; harder cross-instance invalidation | Data is fairly stable, small/medium results, high repeat reads per instance |
| **Shared Redis** | Instances share keys; easier unified reads/deletes | Network hop, serialization, Redis ops, memory, failure modes, eviction | Multiple instances reuse expensive results and must share the working set |
| **Spring Cache** | Standardizes caching around methods via `@Cacheable`, `@CacheEvict`, `@CachePut` | Real cost depends on the underlying provider, not the annotation | Spring apps needing clean separation or ability to swap providers |

Example Spring Cache usage for a report already validated as a strong candidate:

```java
@Service
public class RevenueService {
    private final RevenueRepository repository;

    public RevenueService(RevenueRepository repository) {
        this.repository = repository;
    }

    // Only requests for the same tenant and same date share the result.
    @Cacheable(cacheNames = "dailyRevenue", key = "#p0 + ':' + #p1")
    public RevenueSummary getDailyRevenue(String tenantId, LocalDate day) {
        return repository.aggregateRevenue(tenantId, day);
    }
}
```

`@Cacheable` expresses key-based reuse; **TTL, capacity, and eviction must be configured on the provider/`CacheManager`**. In-progress daily revenue needs a refresh/invalidation plan as origin data evolves; finalized historical days can use different validity windows. This snippet shows only the read path, excluding post-transaction sync logic.

When sharing across multiple instances, compare **post-warm-up hit rates** across options rather than assuming Redis always yields higher hits or Caffeine is always cheaper for every workload. If the origin query is cheap and a Redis round trip costs more, distributed caching can increase latency.

## 10. Cache Candidate Prioritization Matrix

This is a **hypothetical** screening matrix to guide trials; it does not replace benchmarks:

| Data/Result | Origin Regeneration | Reuse Within Valid TTL | Freshness Requirement | Trial Priority |
| --- | --- | --- | --- | --- |
| Yesterday's finalized total revenue | High: scans and aggregates many records | High: many users open dashboard | Low: data is finalized | **High** — big savings, minimal invalidation |
| Shared catalog configuration | Moderate | Very high | Refreshable on config events | **High** — high hits, usually low retention cost |
| Product details | Low/moderate | High for popular products | Price/stock change per business rules | **Conditional** — cache stable parts, invalidate accurately |
| Search results with unique filters | High | Very low | Varies by business | **Low** — few hits, memory bloat; optimize query first |
| Account balance for money transfer | Any | Possibly high | Must be exact at transaction step | **Never use copy for final decision** — validate and update at origin |

Score candidates preliminarily by **avoided origin reads × cost per regeneration**, then subtract cache overhead and attach **freshness/correctness constraints**. Never turn a priority table into a naive point score where huge speedups justify serving wrong data.

```mermaid
flowchart TD
    A[Select specific result and cache key] --> B{Can result be reused safely?}
    B -- No --> X[Optimize origin or query]
    B -- Yes --> C{Enough repeat reads within valid window?}
    C -- No --> X
    C -- Yes --> D[Measure regeneration cost and cache lookup cost]
    D --> E{Expected savings exceed cache cost?}
    E -- No --> X
    E -- Yes --> F[Run scoped cache trial]
    F --> G[Measure hit rate, origin load, latency, freshness, memory]
    G --> H{Are SLOs and correctness both met?}
    H -- Yes --> I[Keep and monitor policy]
    H -- No --> J[Tune TTL, key, capacity, or drop cache]
```

## 11. Measuring Operational Impact Before and After Rollout

**A valid cache trial must answer two questions:** how much regeneration work did the system save, and what resources/risks did it trade in return?

### 11.1. Establish a Baseline

For each target API/key group, record under representative load:

- **Traffic:** Requests/second, distinct keys, hot-key ratio, tenant skew, and payload sizes.
- **Data source:** Query counts, query times, CPU, I/O, external API calls, timeouts, and rate limits.
- **Users:** Response time p50/p95/p99, error rate, and current SLOs.
- **Business:** Update frequency, acceptable staleness, invalidation requirements, and tolerance for stale reads.

### 11.2. Enable Caching in a Controlled Scope

Select an appropriate key subset or traffic percentage, align TTL with freshness rules, cap capacity, and define fallback behavior when the cache is down. Observe **warm-up** (when keys are cold) separately from **steady state** (once TTL/eviction stabilizes). Avoid comparing off-peak "after cache" numbers against peak "before cache" numbers.

### 11.3. Track Before/After Metrics

| Metric Group | Purpose |
| --- | --- |
| Hit rate, miss rate by cache and key group | Confirm real reuse; catch fragmented keys. |
| Load count, load latency, load failures | See actual regenerations and per-miss cost. |
| Origin QPS, CPU, DB reads, external API calls | Verify origin work actually eliminated. |
| p50/p95/p99 response time, error rate | Confirm real-world speedup and catch tail latency regressions. |
| Memory bytes, entries, eviction rate | Check if cache has headroom and memory cost is justified. |
| Refresh/invalidation rate, stale-result incidents | Track maintenance overhead and correctness/freshness compliance. |
| Redis RTT, timeouts, network and ops overhead | Quantify new costs introduced by distributed caching. |

Caffeine exposes cache statistics when `recordStats()` is enabled. With Spring Cache, relevant metrics can be exported depending on `CacheManager`, Micrometer/Actuator, and provider. With Redis, combine app-level metrics (business hits/misses, load counts, latency) with Redis-side metrics. **Never use raw cache keys, user IDs, or tenant IDs as high-cardinality metric labels**; aggregate by cache name and business group while protecting sensitive data in logs.

Sample trial report showing before and after:

```text
Candidate: dailyRevenue by tenant + day
Window: same time slot, equivalent workload

                         No Cache        With Cache
Requests/second             200             200
Origin loads/second         200              40
Cache hit rate                -              80%
Mean latency                40 ms          10.2 ms (estimated)
DB CPU time/second         1200 ms          240 ms (estimated)

Add in live measurements: p95/p99, errors, refresh/invalidation,
memory, evictions, Redis/Caffeine overhead, and freshness verification.
```

Sample numbers are the hypothetical values from Section 5. Post-trial, declare success only when **latency and origin load improve**, **cache cost is reasonable**, and **SLOs, correctness, and freshness bounds remain intact**. Otherwise adjust keys/TTL, narrow cached keys, switch providers, or remove caching for that dataset.

## 12. Applied Exercises

### Case 1: Same Regeneration Cost, Different Reuse

Two results each take 60 ms to fetch from origin. Under an appropriate TTL, A sees 1,000 reads and 900 hits, while B sees 1,000 reads and 20 hits. Ignoring cache write overhead, which saves more origin load, and why isn't 60 ms alone enough to choose?

**Hint:** A avoids roughly 900 regenerations; B avoids roughly 20. Per-load cost does not tell you how many loads will be avoided.

### Case 2: Calculating Savings and Spotting Missing Data

An API receives `Q = 500` requests/second, expected hit rate 75%, average origin read 30 ms, cache lookup 1 ms, cache fill 2 ms. Ignoring refreshes and contention, estimate post-cache origin calls and mean latency.

```text
Origin loads/sec ≈ 500 × 0.25 = 125
Mean latency     ≈ 1 + 0.25 × (30 + 2) = 9 ms
```

This alone is insufficient to deploy: you still need p95/p99 latency, capacity, maintenance cost, mutation rate, and acceptable staleness.

### Case 3: Profitable Key That Requires Fresh Data

Today's order-count dashboard allows 30-second lag and is read every second. Meanwhile, payment confirmation requires live status. Can you cache both, and where can cached results be used?

**Hint:** You can trial caching the dashboard with proper TTL/invalidation and measure; cached transaction status might assist display if permitted, but final decisions must rely on the authoritative source and state-validation flow.

### Case 4: High Hit Rate, Fast-Growing Memory

A Redis cache has a 92% hit rate, yet evictions climb steadily, new-key creation is huge, and memory cost is high. Name three measurements or changes to consider before adding RAM.

**Hint:** Measure value size distribution and key cardinality, identify low-hit/long-TTL key groups, and track capacity-eviction misses; consider skipping rarely reused results, tuning TTLs, trimming payloads, refining keys, and optimizing eviction policy for the workload.

## Summary

A cache's value comes from **avoided regeneration work**, not automatically from adding Redis, Caffeine, or `@Cacheable`. A cache-worthy result generally carries substantial regeneration cost, sees frequent reuse under the same key, stays valid long enough within freshness bounds, and costs less to store and maintain than it saves. Measure **real hit rate, origin load, latency, memory cost, evictions, and correctness** before scaling out. A well-designed cache stores only copies that deliver net positive value to the application.
