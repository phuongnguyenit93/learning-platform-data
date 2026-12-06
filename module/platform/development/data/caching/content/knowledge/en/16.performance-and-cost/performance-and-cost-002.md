# Estimating Average Latency from Cache Hit and Miss Costs

## Learning Objectives

In the **Performance and Cost** chapter of the **DATA_CACHING** module, this lesson shows how to answer a core cache design question: **at the current cache hit rate, how much response time does the system actually save?** To answer accurately, you must examine **hit requests**, **miss requests**, the **Caffeine L1 – Redis L2 – data source** tiers, and the costs incurred when checking, loading, or refreshing the cache.

After this lesson, you can:

- Build an **expected average latency** model from hit/miss rates and end-to-end path costs.
- Distinguish **hit cost**, **miss cost**, **miss penalty**, **lookup overhead**, **origin latency**, and **cache write-back cost**.
- Calculate average latency for a **single-tier cache**, **multi-tier cache**, and **bypass, error, fallback, and background refresh** cases using weighted averages.
- Explain why a **high hit rate** does not guarantee good p95/p99, reduced source load, or correct data responses.
- Calculate the break-even hit rate to benefit **average latency**, and quantify the gain from improving hit rate or reducing miss penalty.
- Measure using **Caffeine**, **Redis**, **Spring Cache**, Java/Micrometer, and PromQL without mixing up observation units.
- Cross-check latency against **origin QPS, CPU, network, memory, TTL, eviction, invalidation, and freshness** before optimizing.
- Design practical experiments, test matrices, and calculation exercises to make data-driven decisions.

## 1. A Cache Hit Is Faster, but Not Free

A request reading `SKU-123` has two simple paths:

```text
                  +-- HIT  --> read cached value --> return response
API --> cache GET |
                  +-- MISS --> read database --> write cache --> return response
```

```mermaid
flowchart TD
    A[Logical lookup] --> B[Check cache]
    B -->|HIT| C[Read, decode value]
    C --> D[Return result]
    B -->|MISS| E[Call data source]
    E --> F[Read, build DTO]
    F --> G[Write or skip cache per policy]
    G --> D
```

Even on a hit, the application may still pay costs:

- Compute and normalize the cache key; resolve tenant, locale, and access permissions.
- Look up in-memory in Caffeine or call Redis over the network.
- Deserialize the payload, check version, logical TTL, permissions, or generation.
- Copy/transform data into the response, possibly including compression and JSON serialization.
- Wait on thread/connection pools or locks if the system has contention.

On a miss, the system usually **still pays the cache check cost before going to the source**; in addition, there is the cost of reading the database/search/API, computing the result, and potentially writing back to the cache.

**First point to remember:** when naming `tHit` and `tMiss` in formulas, be explicit that they are the **full end-to-end path latency of a logical lookup**, not solely the isolated Redis GET or database SELECT duration.

## 2. Defining Measurement Units and Variables

Suppose a single-tier cache layer has two mutually exclusive outcomes:

- `HIT`: an eligible value is read from the cache.
- `MISS`: no valid value exists; the system must take the source-loading path.

Let:

| Symbol | Unit | Meaning |
| --- | --- | --- |
| `N` | lookups | Number of **logical lookups** in the measurement window, with the same scope and workload type |
| `H` | lookups | Number of valid cache hit lookups |
| `M` | lookups | Number of cache miss lookups |
| `h` | ratio from 0 to 1 | Hit rate, `h = H/N` |
| `m` | ratio from 0 to 1 | Miss rate, `m = M/N = 1-h` |
| `tH` | ms/lookup | Average **end-to-end** latency of lookups on the HIT branch |
| `tM` | ms/lookup | Average **end-to-end** latency of lookups on the MISS branch |
| `Tavg` | ms/lookup | Average latency of all lookups in the same population |

When there are no errors, bypasses, or special branches:

```text
N = H + M
h = H / N
m = M / N = 1 - h
```

A **logical lookup** is one instance where the application needs to retrieve a result by cache key. A single HTTP request can contain multiple logical lookups; never default to assuming one request equals one cache operation. If the goal is to measure **API latency**, measure end-to-end requests separately, especially when cache lookups execute in parallel or other calls are involved.

### 2.1. Distinguish Time from Probability

`h` is a **dimensionless** ratio, such as `0.80`, not `80`. `tH` and `tM` must share the same unit (ms), the same measurement boundaries, and the same workload distribution. Using seconds in one branch and milliseconds in the other invalidates the calculation.

When an 80% hit rate is reported, substitute `0.80` into the formula.

### 2.2. Insufficient Data Conditions

- If `N=0`, hit rate is undefined: display **N/A**, do not default to 0%.
- If `H=0`, `tH` has no samples; however, the overall average can still be computed from the populated MISS branch.
- If `M=0`, `tM` has no samples; do not assume miss latency is 0 ms.
- When samples are too few or rates fluctuate sharply over time, report the confidence of the estimate, not just a single number.

## 3. Core Formula: Weighted Average

With two mutually exclusive HIT and MISS branches, the expected latency is:

```text
Tavg = h × tH + (1 - h) × tM
```

This is the **law of total expectation** for partitioning lookup outcomes. The formula does not require hit latency and miss latency to be constants; `tH` and `tM` can be the **observed means** of each group over the same time window.

It can also be written directly from counts:

```text
Tavg = (H × tH + M × tM) / (H + M)
```

Both forms are identical when `h = H/(H+M)`.

### 3.1. Example with 80% Hit Rate

Suppose:

```text
N = 10,000 logical lookups
H = 8,000  -> h = 0.8
M = 2,000  -> m = 0.2

tH = 2 ms  (full hit path)
tM = 80 ms (full miss path, including cache lookup and source)
```

Then:

```text
Tavg = 0.8 × 2 + 0.2 × 80
     = 1.6 + 16
     = 17.6 ms/lookup
```

**Even though 80% of lookups take only 2 ms, the system-wide average is still 17.6 ms**, because the 20% miss branch is much more expensive.

Total serving duration under the model (sum of **individual lookup durations**, not wall-clock elapsed time when executed in parallel):

```text
H × tH = 8,000 × 2  = 16,000 ms
M × tM = 2,000 × 80 = 160,000 ms
Total = 176,000 ms
Average = 176,000 / 10,000 = 17.6 ms
```

### 3.2. Impact Table When Hit Rate Changes

Holding `tH=2 ms` and `tM=80 ms` constant solely to observe sensitivity:

| Hit rate `h` | Miss rate `1-h` | Average Latency |
| ---: | ---: | ---: |
| 0% | 100% | 80.0 ms |
| 20% | 80% | 64.4 ms |
| 50% | 50% | 41.0 ms |
| 80% | 20% | 17.6 ms |
| 90% | 10% | 9.8 ms |
| 95% | 5% | 5.9 ms |
| 99% | 1% | 2.78 ms |
| 100% | 0% | 2.0 ms |

**Practical note:** raising the hit rate can alter `tH` and `tM` as CPU, contention, network, garbage collection, Redis QPS, and source load shift. The table above is a **hypothetical experiment holding each branch's cost fixed**, not a production forecast when changing cache capacity/TTL.

## 4. Miss Penalty: The Cost of a Cache Miss

Let:

```text
P = tM - tH
```

If `tM > tH`, then `P` is the **miss penalty**: the average additional time spent when a lookup takes the MISS branch instead of the HIT branch.

Rewriting the formula:

```text
Tavg = tH + (1 - h) × (tM - tH)
     = tH + m × P
```

With the example `tH=2 ms` and `tM=80 ms`:

```text
P = 80 - 2 = 78 ms
Tavg = 2 + 0.2 × 78 = 17.6 ms
```

This expression helps visualize the **baseline latency** of the hit branch plus the **penalty cost incurred by misses**.

### 4.1. Sensitivity to Hit Rate

If `tH` and `tM` are fixed:

```text
Change in Tavg when h increases by Δh
= Δh × (tH - tM)
= -Δh × P
```

For example, increasing hit rate from 80% to 81%, i.e., `Δh=0.01`:

```text
ΔTavg = -0.01 × 78 = -0.78 ms
```

On the same workload and under constant-cost assumptions, improving the hit rate by **1 percentage point** reduces the average by roughly **0.78 ms**.

**Do not confuse:** increasing from 80% to 81% is **1 percentage point**, not a 1% relative increase over 80%. Use `Δh=0.01` in calculations.

### 4.2. Axes of Optimization

From:

```text
Tavg = h × tH + (1 - h) × tM
```

we can optimize along three axes:

1. **Increase `h`:** optimize keys, admission, capacity, TTL, and working set while respecting freshness.
2. **Reduce `tH`:** reduce serialization/deserialization, network, lock contention, object allocation, and unnecessary metadata checks.
3. **Reduce `tM`:** optimize origin queries, batching, reduce round trips, apply single-flight, connections, pooling, and avoid overly expensive cache refreshes/writes.

If the miss penalty is very large, improving hit rate can yield significant gains. If `tM≈tH`, trying hard to raise hit rate may have **little impact on latency**, though it can still lower origin costs.

## 5. Do Not Double-Count Miss Path Costs

A common modeling error:

```text
tM = cache lookup + origin latency + cache write + response processing
```

If you measure `tM` by wrapping the **entire cache-aside method** for lookups that miss, it **already includes** all the components above. Do not add `tCacheLookup` a second time.

If instead of measuring the full path you only have component timings, you can estimate:

```text
tH ≈ tLookup + tDeserialize + tValidate + tBuildResponse

tM ≈ tLookupMiss
   + tOrigin
   + tTransform
   + tWriteCache
   + tBuildResponse
```

The actual value of each component may depend on:

- Whether the cache hit comes from memory or over the Redis network.
- Whether authorization, generation lookup, checksum, or version validation runs.
- Which connection pool the source uses; whether it waits on a permit/semaphore.
- Whether multiple DB queries or extra search/API calls occur.
- Whether the cache write is on the critical path, asynchronous, or skipped on failure.
- Value size, compression, serialization, timeouts, and retries.

**Prefer measuring end-to-end by branch**, then using component breakdowns to explain behavior, rather than adding averages from different time windows or populations.

### 5.1. When Cache Writes Are Off the Critical Path

If the response returns immediately after reading the source while the L2 write is dispatched to a background worker, then request `tM` **does not include the L2 write completion time** (apart from task-dispatch overhead). However, the system still pays CPU/network/Redis costs in the background, which can affect subsequent requests and correctness.

To analyze **total resource cost**, account for background work separately to avoid conflating it with direct request latency.

### 5.2. Validation Cost Is Also Hit Cost

A system requiring every hit to verify a version in Redis might see:

```text
Caffeine L1 GET       ≈ 0.1 ms
Redis generation GET  ≈ 1.5 ms
Deserialize/validate  ≈ 0.4 ms
Total hit path        ≈ 2.0 ms
```

These numbers are illustrative only. Once a Redis lookup is added, a *value* hit in L1 is no longer "network-free". Measure the exact path and SLA, and balance freshness against verification cost.

## 6. Comparing Against No Cache

To decide whether a cache brings latency benefits, you need a **baseline** with the same workload—such as calling the source directly with mean `t0`.

```text
No cache:    t0
With cache:  Tavg = h × tH + (1-h) × tM
```

The cache lowers average latency if:

```text
h × tH + (1-h) × tM < t0
```

Assuming `tH < t0 < tM`, this yields the break-even hit rate threshold:

```text
h > (tM - t0) / (tM - tH)
```

### 6.1. Break-Even Threshold Example

An uncached API averages **60 ms**. After adding Redis:

- HIT branch: `tH = 5 ms`.
- MISS branch: `tM = 90 ms`, due to the extra Redis miss lookup and cache write.
- Uncached baseline: `t0 = 60 ms`.

Minimum hit rate for the **cached average to beat the baseline**:

```text
h > (90 - 60) / (90 - 5)
  > 30 / 85
  > 0.35294...

=> Needs greater than ~35.3% hit rate.
```

If the hit rate is only 20%:

```text
Tavg = 0.2 × 5 + 0.8 × 90 = 73 ms
```

The cache **increases** the average compared to the 60 ms baseline. If the hit rate is 80%:

```text
Tavg = 0.8 × 5 + 0.2 × 90 = 22 ms
```

The cache provides a clear average benefit in this model.

### 6.2. When the Break-Even Formula Does Not Apply Directly

- If `tM=tH`, the denominator is zero: hit rate does not affect latency in the two-branch model.
- If `tH≥t0` and `tM≥t0`, the cache is unlikely to beat the baseline on **average latency** across the measured branches.
- If `tM<t0`, even the miss branch may be faster than the baseline due to architectural or source changes; verify whether truly equivalent systems are being compared.
- The baseline and cached setup may place different loads on the source, shifting `t0` and `tM`; the break-even calculation is an **estimate**, not an invariant performance law.
- Caching can still pay off in **origin CPU, I/O, quotas, or dollar cost** even without major latency gains.

Run controlled A/B tests or comparisons instead of using a latency number taken from a different environment as a baseline.

## 7. Extending to Caffeine L1 and Redis L2

Consider the sequential read path:

```text
API -> Caffeine L1 -> Redis L2 -> database
            HIT          HIT        SOURCE
```

Let:

- `h1`: L1 hit rate over total lookups entering L1.
- `h2`: **conditional L2** hit rate, solely over lookups that missed L1.
- `t1`: end-to-end time **of lookups served from L1**.
- `t2`: end-to-end time **of lookups that missed L1 but hit L2**.
- `tO`: end-to-end time **of lookups that missed both tiers and were served by the origin**.

Thus, the three branches have weights:

```text
P(L1 path)     = h1
P(L2 path)     = (1-h1) × h2
P(origin path) = (1-h1) × (1-h2)
```

And:

```text
Tavg = h1 × t1
     + (1-h1) × h2 × t2
     + (1-h1) × (1-h2) × tO
```

**Important:** `t2` already includes the L1 miss check and L2 hit; `tO` already includes L1 miss, L2 miss, and the origin path. Do not add L1 lookup time into `t2` or `tO` again.

### 7.1. Two-Tier Example Using Concrete Counts

Across 100,000 logical lookups:

```text
L1 hits:         70,000 lookups
L1 misses:       30,000 lookups
L2 hits:         24,000 lookups out of the 30,000 L1 misses
L2 misses:        6,000 lookups -> origin
```

We have:

```text
h1 = 70,000 / 100,000 = 70%
h2 = 24,000 /  30,000 = 80%  (conditional)
L2 absolute share = 24%
Origin-path share = 6%
```

Assume average end-to-end durations for each branch:

| Branch | Share of Total Lookups | Mean End-to-End Path Latency |
| --- | ---: | ---: |
| Caffeine L1 HIT | 70% | 1 ms |
| L1 MISS → Redis L2 HIT | 24% | 9 ms |
| L1 MISS → L2 MISS → origin | 6% | 95 ms |

Then:

```text
Tavg = 0.70 × 1
     + 0.24 × 9
     + 0.06 × 95
     = 0.70 + 2.16 + 5.70
     = 8.56 ms
```

If the 80% Redis conditional hit rate were added directly to the 70% L1 hit rate, the total would be 150%, which is obviously nonsensical. First convert L2 into its **24% absolute served share**.

### 7.2. Separating Overall Hit Rate and Per-Tier Costs

In the example above:

```text
Overall cache hit rate = 70% + 24% = 94%
Origin-path fraction   = 6%
```

If an optimization raises L1 hits from 70% to 85% while conditional L2 hits drop from 80% to 60%:

```text
L1 absolute share     = 85%
L2 absolute share     = 15% × 60% = 9%
Origin-path fraction  = 15% × 40% = 6%
Overall hit rate      = 94%
```

Computing the average with the same `t1=1, t2=9, tO=95 ms`:

```text
Before: 0.70 × 1 + 0.24 × 9 + 0.06 × 95 = 8.56 ms
After:  0.85 × 1 + 0.09 × 9 + 0.06 × 95 = 7.36 ms
```

**Overall hit rate is unchanged**, yet the average drops by **1.20 ms** because more lookups are served from the faster tier. Therefore, looking at overall hit rate alone is insufficient to judge L1's value.

### 7.3. Incremental Cost Formulation

When measuring **per-step costs**, you can sketch:

```text
Tavg ≈ tL1
     + (1-h1) × tL2
     + (1-h1) × (1-h2) × tOrigin
     + expected cache-population/validation overhead
```

Here `tL1` is the L1 check cost for every lookup, `tL2` is the L2 check cost after an L1 miss, and `tOrigin` is the source cost **after both tiers miss**. Components must represent the same workload and not overlap.

This is an **approximate model**: lookup duration can differ between hits and misses, sources experience queueing, and steps can overlap. When real data is available, the **three-branch end-to-end** model is usually more reliable.

## 8. Error, Bypass, and Fallback Branches

In practice, not every lookup falls cleanly into HIT/MISS. You can encounter:

- L1 hit, but the value is stale past hard TTL → cannot be served as a valid hit.
- Redis L2 timeout/error → fallback to origin.
- Cache bypassed due to permissions or strong consistency requirements.
- Origin failure → return allowed stale fallback or a 503 response.
- Negative cache hit → return a confirmed NOT_FOUND.
- Request waiting on an in-flight single-flight leader → not a fresh L1/L2 hit.

In that case, use the general formula:

```text
Tavg = Σ [P(path_i) × E(T | path_i)]
```

where the `path_i` branches are **mutually exclusive and cover the entire population** being measured.

For a system with four branches:

| Branch | Share | Mean Path Latency |
| --- | ---: | ---: |
| Valid L1 hit | 60% | 1 ms |
| Valid L2 hit | 25% | 9 ms |
| Origin success | 10% | 90 ms |
| Redis error → origin fallback | 5% | 150 ms |

```text
Tavg = 0.60 × 1 + 0.25 × 9 + 0.10 × 90 + 0.05 × 150
     = 0.60 + 2.25 + 9 + 7.50
     = 19.35 ms
```

The overall valid cache hit rate across the whole population is `60%+25%=85%`, but the Redis error path is costly. Lumping the 5% Redis errors into "normal L2 misses" both **misleads about Redis reliability** and applies the wrong `tO`, underpredicting actual latency.

### 8.1. Bypasses Must Have a Separate Denominator

A permission-updating request may intentionally bypass the cache to hit the source. If the goal is the **hit rate of the cache-eligible read path**, exclude bypasses from the denominator and report the bypass rate separately.

If the goal is **total latency of all logical read APIs**, include bypass as its own branch in `Σ p_i t_i`. Never combine `h` from population A with `t` from population B.

### 8.2. How to Account for Error Latency?

There are two metrics with distinct meanings:

1. **Latency of all lookups, including failures**, to understand how long clients wait.
2. **Latency of successful lookups**, to measure the quality of the result-serving path.

A fast 503 failure can pull the "all requests" mean down, yet it **is not a service performance improvement**. Always report success/failure rates alongside mean and p95/p99.

## 9. Why Average Latency Cannot Describe p95/p99

Suppose 95% of lookups complete in 1 ms and 5% must call the database taking 300 ms:

```text
Tavg ≈ 0.95 × 1 + 0.05 × 300
     = 0.95 + 15
     = 15.95 ms
```

An average around 16 ms sounds good; yet **the remaining 5% of requests** still wait 300 ms. Depending on the percentile definition and distribution, overall p99 can sit within that very slow miss group.

### 9.1. Do Not Compute Weighted Sums of Percentiles

Never use:

```text
p99_overall
    = h × p99_hit + (1-h) × p99_miss   # WRONG
```

This is invalid because the percentile of a **mixture distribution** does not equal the weighted average of each branch's percentiles. The weighted expectation formula applies directly only to the **mean**.

You must collect end-to-end histograms/observations across **all logical lookups or API requests** and compute p95/p99 over that combined population.

### 9.2. Why Can p99 Worsen Even as Hit Rate Rises?

- Fewer misses occur, yet the remaining misses are complex/heavy queries with higher cost.
- Redis L2 experiences network tail latency.
- Caffeine L1 reloads after a GC pause or lock contention.
- A hot key's TTL expires, making many requests wait on a single loader.
- TTL/invalidation creates bursts; the origin develops a deep queue.
- L2 timeouts cause fallbacks to wait on both Redis and the database.

Track **hit rate + branch-specific mean + end-to-end p95/p99 + error rate + origin QPS**, rather than inferring p99 from a mean formula.

## 10. Single-Flight and Cache Stampedes Change the Model

If 1,000 lookups simultaneously miss a hot key within 100 ms, a single-flight leader may execute **one** origin call while 999 waiters wait on the result.

You might observe:

```text
Logical lookups:          1,000
Cache misses by lookup:   1,000
Actual origin RPCs:           1
```

The cache hit rate during that interval may be **0%** under the direct-cache-serve definition, yet single-flight still saves **999 origin RPCs**. Conversely, many waiters may simultaneously suffer the leader's high latency.

Therefore, track separately:

- `cache_lookup_total`: logical cache checks.
- `singleflight_joined_total`: lookups waiting on an in-flight loader.
- `origin_rpc_attempts_total`: actual source calls.
- `loader_duration` and `waiter_duration`: latencies of leaders and waiters.
- `source_concurrent_calls`: concurrency against the source.

**Do not use** `misses × average origin latency` to estimate total RPC cost when single-flight is active. Logical misses can far exceed actual origin calls.

### 10.1. Do Rate and Concurrency Limiting Reduce the Average?

A limiter can **increase wait time** for some lookups because requests wait for permits; however, it can **reduce overload**, lowering origin latency and timeouts when load stays within bounds.

Accordingly, when modeling:

```text
tM = tCacheMissLookup
   + tAdmissionWait
   + tOriginResponse
   + tWriteAndBuildResponse
```

and you must re-measure `tM` whenever changing permit/token limits, rather than reusing a pre-limiter number.

### 10.2. Indirect Benefit of Background Refresh

Background refresh can raise the user-path cache hit rate and reduce request miss latency. However, it also consumes source and cache capacity; if refreshes are too aggressive, origin QPS climbs even while request hit rates are high.

Report **user-visible lookup latency** and **background work cost** separately; total source cost must include both.

## 11. How TTL, Eviction, and Invalidation Affect the Calculation

Each cache policy change can simultaneously shift `h`, `tH`, and `tM`:

| Change | Possible Impact on Hit Rate | Other Impacts to Measure |
| --- | --- | --- |
| Increase Caffeine L1 capacity | L1 hits may rise if working set fits better | Heap/RSS/GC rise, evictions drop, Redis QPS shifts |
| Increase L2 Redis capacity | Conditional L2 hits may rise | RAM and network cost, Redis evictions |
| Extend TTL | Hit rate may rise | Data stays stale longer; must honor freshness SLA |
| TTL jitter | Reduces synchronized expiration across keys | Shifts miss timing, does not eliminate misses |
| Proactive invalidation | Hit rate temporarily drops | Lowers stale-data risk, can trigger origin bursts |
| Generation/versioned keys | Old keys stop being used | Generation-cold cache, old-key bytes rise until cleaned |
| Valid null/NOT_FOUND caching | Reduces repeated misses for nonexistent keys | Needs short TTL and invalidation after CREATE |
| Prefetch/refresh-ahead | Reduces user-visible misses | Adds background origin calls, memory, and write cost |
| Payload compression | Reduces network bytes | Adds compress/decompress CPU, may raise `tH` |

### 11.1. Freshness Is a Constraint, Not an Arbitrary Variable

Increasing TTL from 30 seconds to 30 minutes might boost hit rate from 75% to 99%, but if pricing, permissions, or inventory require 30-second freshness, that configuration **is invalid**. A sound latency model optimizes **within the configuration space that meets correctness/freshness**, never optimizing hit rate by ignoring business contracts.

### 11.2. Invalidation Can Worsen Short-Term Averages While Keeping Data Correct

After an update event across a product group, L1/L2 entries are invalidated and many lookups shift from hits to misses. A temporary spike in `Tavg` may be the necessary cost to avoid serving stale data. Evaluate over a sufficiently long window, comparing cache recovery time and stale violations, rather than concluding "invalidation slows down the system so remove it."

## 12. Measuring Hit/Miss Costs Properly with Java and Micrometer

The example below illustrates measuring **end-to-end latency per logical lookup** categorized by serving branch. Assume `Cache<String, Product>` is Caffeine L1, `RedisProductStore` is L2, and `ProductRepository` is the origin. These types (except `Cache` and `MeterRegistry`) are business abstractions not built into libraries.

```java
import com.github.benmanes.caffeine.cache.Cache;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

public final class MeasuredProductReader {
    private final Cache<String, Product> l1;
    private final RedisProductStore l2;
    private final ProductRepository origin;
    private final MeterRegistry registry;

    public MeasuredProductReader(Cache<String, Product> l1,
                                 RedisProductStore l2,
                                 ProductRepository origin,
                                 MeterRegistry registry) {
        this.l1 = l1;
        this.l2 = l2;
        this.origin = origin;
        this.registry = registry;
    }

    public Product load(String key) {
        long startNanos = System.nanoTime();
        String servedBy = "failure";

        try {
            Product p = l1.getIfPresent(key);
            if (p != null) {
                servedBy = "l1";
                return p;
            }

            p = l2.read(key);  // on error: tag failure or explicit fallback
            if (p != null) {
                l1.put(key, p);
                servedBy = "l2";
                return p;
            }

            registry.counter("cache.origin.rpc",
                    "source", "product_db").increment();

            p = origin.find(key); // may return null = valid NOT_FOUND
            if (p != null) {
                l2.write(key, p);
                l1.put(key, p);
            }

            servedBy = "origin";
            return p;
        } finally {
            long elapsedNanos = System.nanoTime() - startNanos;
            Timer.builder("cache.logical.lookup.duration")
                    .tag("cache", "product")
                    .tag("served_by", servedBy)
                    .register(registry)
                    .record(elapsedNanos, TimeUnit.NANOSECONDS);
        }
    }
}
```

### 12.1. Assumptions in This Example

- Each call to `load(key)` represents **one logical lookup**; if an API invokes it multiple times, each invocation is counted independently.
- `servedBy` is only assigned after the corresponding branch succeeds in code; if `l2.write` throws, the method may record `served_by="failure"` even though the origin returned data. This is simplified behavior; production code might treat cache writes as best-effort so the response still succeeds.
- When `origin.find` returns a genuine null for NOT_FOUND, it still records `served_by="origin"`; add a `result_type` tag to separate outcomes.
- Redis errors do not have fallback handling here; if fallback is added, give it a distinct tag such as `redis_error_origin_fallback`.
- Never use raw keys as metric tags: cardinality explodes and keys may leak sensitive information.
- `sourceVersion`, invalidation, timeouts, single-flight, and freshness policies are omitted; this is an **instrumentation** example, not a full production template.
- `Timer` is recorded once in `finally` for both successes and failures, so the "all lookups" mean includes errors. Separate an `outcome` tag if you want the mean of successful requests only.
- `cache.origin.rpc` is an example Micrometer metric name; when exported through a Prometheus registry, names/suffixes are normalized by convention (e.g., `cache_origin_rpc_total`). Always verify the **actual metrics endpoint** before copying PromQL.

### 12.2. Collecting Hit Rates Separately

You can use Caffeine's `recordStats()`:

```java
import com.github.benmanes.caffeine.cache.Caffeine;

var l1 = Caffeine.newBuilder()
        .maximumSize(10_000)
        .recordStats()
        .build();

var stats = l1.stats();
long hits = stats.hitCount();
long misses = stats.missCount();
double hitRate = stats.hitRate();
```

These numbers reflect **lookups observed by that Caffeine cache object**, which does not automatically equal HTTP request rates. Check:

- Do any requests skip L1?
- Do refreshes/prewarms generate background lookups?
- Does one API request look up multiple keys or one key?
- Are multiple cache objects/pods recording separate stats?
- Do the chosen operations record stats according to expected semantics?

To measure the three L1/L2/origin branches across the full pipeline, instrument the orchestration layer or cache adapters under **one logical lookup ID**; standalone Caffeine stats or Redis INFO alone cannot describe the entire pipeline.

## 13. Redis and Spring Cache: Measuring Latency at the Right Scope

### 13.1. Redis INFO Is Not the L2 Branch Latency

Redis exposes `keyspace_hits`, `keyspace_misses`, `evicted_keys`, `used_memory`, and other operational counters. They help assess server behavior, but:

- They may aggregate multiple services/tenants or diverse Redis command types.
- One logical lookup may issue multiple Redis commands (reading payload, generation, metadata).
- `keyspace_hits` does not represent the **end-to-end L1 miss → L2 hit path**.
- They do not automatically include application deserialization, client network time, or pool wait under the same boundary.

To measure `t2` (the L2 hit path), wrap a Timer around the **entire logical lookup** classified as `served_by="l2"`, rather than substituting internal Redis server command time.

### 13.2. Spring Cache Annotations Do Not Prove a Multi-Tier Pipeline

```java
@Cacheable(cacheNames = "product-detail",
           key = "#tenantId + ':' + #sku")
public ProductDetail find(String tenantId, String sku) {
    return repository.find(tenantId, sku);
}
```

`@Cacheable` merely declares cache lookup/population against the configured `CacheManager`. It **does not guarantee** sequential Caffeine L1 followed by Redis L2. Inspect the actual runtime architecture:

- A `CaffeineCacheManager` may be purely local.
- A `RedisCacheManager` may be purely Redis.
- A multi-tier coordinator requires explicit code or an appropriate adapter with instrumentation at each point.
- Under standard Spring proxies, self-invocation `this.find(...)` can bypass the cache interceptor.
- `@Cacheable(sync = true)` can help coalesce loaders within provider scope, but is **not** distributed single-flight by default.

Do not label a branch `l2` just because a CacheManager has Redis in its name; base labels on the actual execution path.

### 13.3. Distinguishing Application Metrics from Provider Metrics

| Metric Source | Useful For | Insufficient For |
| --- | --- | --- |
| Caffeine stats | Hits/misses/loads/evictions of one cache object | Pipeline-wide API mean latency or fleet totals without aggregation |
| Redis INFO | Memory/evictions/keyspace, Redis health | L2 hit rate of a specific logical workload on shared Redis |
| Spring cache instrumentation | Cache ops by name/provider | Guaranteeing L1→L2 paths and `served_by` classification without an adapter |
| Micrometer at logical lookup boundary | Mean/p95/p99 across serving branches | Root-cause analysis without per-step traces |
| DB/search telemetry | Origin RPC latency, QPS, CPU/IO | Overall hit rate unless correlated with app metrics |

**An accurate chart requires accurate data sources and denominators**, not merely plausible-sounding metric names.

## 14. Computing Mean Latency from Histograms/Counters in Prometheus

If the application exports the Micrometer Timer `cache.logical.lookup.duration` to Prometheus, it typically produces series like:

```text
cache_logical_lookup_duration_seconds_count
cache_logical_lookup_duration_seconds_sum
```

Actual names can vary by registry/configuration; inspect the scrape endpoint. To compute **overall mean latency** over 5 minutes:

```promql
1000 *
sum(rate(cache_logical_lookup_duration_seconds_sum[5m]))
/
sum(rate(cache_logical_lookup_duration_seconds_count[5m]))
```

The ratio `seconds_sum/seconds_count` returns the mean in **seconds**; multiply by 1000 for **ms**. Ensure the sum aggregates the same scope (service, environment, route, or domain) in both numerator and denominator.

### 14.1. Mean Latency per Individual Branch

For the `served_by="l1"` branch:

```promql
1000 *
sum(rate(cache_logical_lookup_duration_seconds_sum{served_by="l1"}[5m]))
/
sum(rate(cache_logical_lookup_duration_seconds_count{served_by="l1"}[5m]))
```

Similarly for `served_by="l2"` or `served_by="origin"`. Note that error or fallback branches may have distinct labels; do not automatically exclude them from totals if the goal is measuring all lookups.

### 14.2. Computing Weights from Counts

To validate the model:

```text
p_l1     = count_l1 / count_all
p_l2     = count_l2 / count_all
p_origin = count_origin / count_all
...
Tavg = Σ (p_i × mean_i)
```

Branch definitions must be **mutually exclusive**, and `Σ count_i = count_all` over the exact same population. Because data arrives from multiple pods and counters reset on restarts, use `rate`/`increase` functions properly rather than dividing raw counters at unsynchronized points.

### 14.3. Zero Denominators and Bucket Percentiles

When a branch has zero samples, do not display its branch mean as `0 ms`. Display N/A or check `count > 0`.

For p95/p99, configure appropriate histograms and run `histogram_quantile` over bucket data; **do not compute percentiles by multiplying hit rates by per-branch percentiles**. Histogram aggregation must preserve `le`, pod scope, and identical population filters.

## 15. Averaging Across Multiple Pods and Workload Groups

A common aggregation mistake is **averaging averages** when each pod serves vastly different lookup counts.

Example:

| Pod | Logical Lookups | Mean Latency |
| --- | ---: | ---: |
| A | 9,000 | 5 ms |
| B | 1,000 | 50 ms |

Simple mean of the two means:

```text
(5 + 50) / 2 = 27.5 ms
```

**Wrong for the fleet** when the goal is the mean across all 10,000 lookups. Correct value:

```text
Tavg_fleet = (9,000 × 5 + 1,000 × 50) / 10,000
           = (45,000 + 50,000) / 10,000
           = 9.5 ms
```

**Rule:** divide total `latency sum` across pods by total `request count`; never unweighted-average per-pod means when traffic differs.

### 15.1. Segment by Query Type to Avoid Masking Shifts

Suppose a system serves:

- Simple product detail lookup: 95% of traffic, 2 ms mean.
- Complex search result: 5% of traffic, 200 ms mean.

Average:

```text
Tavg = 0.95 × 2 + 0.05 × 200
     = 1.9 + 10
     = 11.9 ms
```

If traffic shifts to 80% detail and 20% search, even if each type's mean **is unchanged**:

```text
Tavg = 0.80 × 2 + 0.20 × 200
     = 1.6 + 40
     = 41.6 ms
```

The average jumps from 11.9 to 41.6 ms solely due to a **workload mix change**. Do not misattribute this to cache hit policy. Report mean/hit rate by domain or query class first, then compute the fleet weighted average.

### 15.2. Rolling Deploys and Cold Caches

A new pod with a cold L1 can have temporarily high miss rates and mean latency. If traffic shifts across pods during measurement, fleet metrics can fluctuate due to cache warm-up rather than code regressions. Analyze separately:

- Cold vs. warm pods.
- Time since deploy.
- Caffeine capacity/eviction.
- Redis L2 availability.
- Share of hot keys vs. rare keys.

## 16. Average Latency Models Do Not Replace Operational Cost Analysis

Latency in ms is only **one cost axis**. Caching can make users faster while substantially increasing:

- Redis RAM, network, TLS, and Redis CPU costs.
- Heap/RSS/GC across JVMs running Caffeine.
- Cost of storing multiple key generations for invalidation/versioning.
- Serialization, compression, and memory allocation.
- Background prewarm/refresh overhead and invalidation event volume.
- Operational/configuration effort, consistency incidents, and monitoring cost.

### 16.1. A Simple Cost Model

Suppose a system processes `N` logical lookups/month. In a single-tier model:

```text
Expected origin-path lookups = N × (1-h)
```

If **each origin-path lookup triggers exactly one origin RPC**, total RPCs avoided compared to no cache:

```text
Origin RPC avoided ≈ N × h
```

However, with retries, single-flight, bypasses, background refreshes, or multi-query loaders, those two expressions **no longer accurately represent** real RPC counts. Measure directly:

```text
origin_rpc_attempts_total
background_refresh_origin_rpc_total
origin_bytes / origin_cpu / origin_query_cost
```

### 16.2. Each Hit Saves a Different Amount of Money

A cache hit for a complex aggregation query avoids significant CPU and I/O; a hit for a simple `SELECT by primary key` saves only a few ms. Analyze further:

| Factor | Question |
| --- | --- |
| Hit rate by query type | Which keys/queries drive the bulk of traffic? |
| Origin CPU/IO cost | Which misses are most expensive at the source? |
| Value size/byte hit ratio | Which values consume the most RAM and network? |
| Cache operation cost | Is Redis lookup or deserialization becoming the bottleneck? |
| Hit freshness | Is the hit valid per SLA, or stale? |
| Invalidation frequency | Does the cache stay warm long enough before deletion? |

When deciding to expand Redis or Caffeine capacity, compute **marginal benefit**: how many additional valid hits, how much origin cost reduction, and how much latency improvement does each additional GiB buy? Never optimize cost based on request hit rate alone.

## 17. Common Pitfalls

| Pitfall | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Computing `Tavg = h × Redis.GET + (1-h) × DB.SELECT` | Miss path still includes Redis miss lookup, pool wait, transform, cache write | Use end-to-end branch latency or a full breakdown |
| Using `h=80` for an 80% rate | Wrong multiplication because percentage was not converted to 0–1 | Use `h=0.80` |
| Adding L1 70% hit + L2 80% conditional hit | Different denominators | Convert L2 to absolute share `0.3×0.8=24%` |
| Counting every HTTP request as one lookup | One request may look up multiple keys | Choose and explicitly document the unit of observation |
| Treating Redis ERROR as a valid MISS | Hides infrastructure faults, distorts path latency models | Record errors/fallbacks separately |
| Treating single-flight waiters as Redis HITs | Waiters share a loader, not served directly from cache | Track coalescing with a separate metric |
| Estimating p99 as weighted average of branch p99s | Percentiles are not linear | Measure end-to-end histograms |
| Unweighted averaging of pod means across uneven traffic | Different sample counts | Sum latency sums / sum counts |
| Using Redis INFO as app-specific L2 hit rate | Server counts mixed workloads and commands | Instrument L2 adapter by logical lookup |
| Increasing TTL purely to maximize hit rate | May violate freshness/correctness | Optimize within the valid staleness budget |
| Comparing warm-cache benchmarks against an overloaded origin baseline | Workloads/conditions are not comparable | Run controlled A/B tests, inspect source saturation |
| Forgetting cache population cost | Misses can be slower than direct source calls | Measure the full miss path |
| Ignoring error/timeout latency | Success-only mean hides failed requests | Report outcome/error rates too |
| Ignoring background refresh/prewarm | Real origin QPS rises even with high user-visible hits | Track background work with separate metrics |
| Summing durations of parallel steps | Sum of steps does not equal wall-clock latency | Measure response elapsed time directly |

## 18. Pre-Benchmark Instrumentation Checklist

1. **Define the question:** are you trying to reduce API mean latency, origin QPS, or RAM/CPU cost?
2. **Choose the measurement unit:** logical lookup, HTTP request, or origin RPC; do not mix them.
3. **Map exact paths:** Caffeine L1, Redis L2, source, background refresh, and fallbacks.
4. **Define mutually exclusive outcomes:** `l1`, `l2`, `origin`, `error`, `bypass`, `stale_fallback`.
5. **Compute hit/miss with proper denominators:** conditional L2 hits differ from L2 absolute served share.
6. **Measure end-to-end time per branch:** do not substitute raw Redis or DB latency for the full path.
7. **Collect histograms:** end-to-end mean and p95/p99, never deriving tail latency from means.
8. **Measure source components:** RPC attempts, retries, pool wait, CPU/IO, memory.
9. **Control confounders:** traffic mix, hot set, cache warm-up, deployment state, pod count.
10. **Enforce correctness bounds:** TTL, invalidation, negative cache, version, and hard freshness.
11. **Aggregate via sums/counts:** never arbitrarily average pod percentages or means.
12. **Test under failure:** Redis timeouts, evictions, slow origin, and cache miss storms.
13. **Measure marginal benefit:** change one variable and re-measure `h, tH, tM`, without assuming costs stay fixed.
14. **Report both outcomes and costs:** latency saved, origin RPCs avoided, RAM added, and stale violations.

## 19. System Testing and Observability Matrix

| Scenario | Condition to Verify |
| --- | --- |
| 100% L1 hit | `Tavg≈t1` on the same workload; L2 has zero samples when unqueried |
| 0% hit, every lookup hits source | `Tavg≈tM` including cache lookup overhead |
| 80% hit, `tH=2 ms`, `tM=80 ms` | `Tavg=17.6 ms` per formula |
| L1 70%, L2 conditional 80% | L2 absolute share=24%, overall=94% |
| L1 85%, L2 conditional 60% | Overall stays 94%; latency can drop due to higher L1 |
| Zero lookups reach L2 | L2 conditional hit rate=N/A, no divide-by-zero |
| L2 timeout on 5% of lookups | Separate error/fallback branch recorded, not labeled normal miss |
| Miss with 3 retries | One logical miss generates multiple origin attempts |
| 100 concurrent misses on same key | Single-flight cuts origin calls while waiter latency is still measured |
| Heavy background refresh | Separated from user-visible mean; origin QPS still fully counted |
| Mass Caffeine L1 eviction | L1 hits drop, Redis QPS rises; measure L2 and source |
| Redis L2 RAM shortage/eviction | L2 hits drop, origin load rises, p99 can degrade |
| TTL raised past SLA | Higher hits, yet correctness FAILS |
| A/B differing in search vs. detail mix | Segment by query class to avoid mix-driven conclusions |
| Pod A 9,000 requests vs. B 1,000 | Fleet mean weighted by sample count |
| Origin returns fast errors | Overall mean may drop, yet error rate climbs—do not treat as good |
| L1 hit returns old price | Count stale served and invalidation lag, not just hits |
| Metric counters reset on restart | Use proper rate/increase functions, do not diff raw counters |
| Multiple parallel cache lookups in one API | Measure API latency separately, do not blindly sum lookup elapsed times |

### 19.1. Running the Experiment

In a controlled load environment:

1. Measure the **no-cache** baseline: request count, mean/p95/p99, origin QPS, CPU.
2. Enable L1/L2 caching and let it stabilize after warm-up; record `N, H1, H2, M2`.
3. Measure end-to-end `t1, t2, tO` across the three branches and compute predicted `Tavg`.
4. Compare against the **directly measured mean** across all logical lookups.
5. Vary cache capacity, TTL, and workload hot set; re-measure all variables.
6. Inject evictions, invalidations, and Redis timeouts to observe miss penalty shifts.
7. Enable single-flight and limiters; measure waiter/leader latency and actual origin RPCs.
8. Verify error rates and stale-served budgets before considering an improvement valid.
9. Aggregate by pod, query class, and fleet using counts and latency sums.
10. Conclude caching is optimal only when mean/tail latency gains justify costs without breaking freshness SLAs.

## 20. Case Exercise

An e-commerce platform uses **Caffeine L1**, **Redis L2**, and a database. The team collects 10-minute metrics covering **200,000 logical lookups**; assume each lookup sequentially checks L1→L2→origin on misses, with no bypasses or errors in Part A.

| Branch | Count | Mean End-to-End Latency |
| --- | ---: | ---: |
| L1 HIT | 150,000 | 1 ms |
| L1 MISS → L2 HIT | 40,000 | 11 ms |
| L1 MISS → L2 MISS → origin | 10,000 | 120 ms |
| **Total** | **200,000** | **To compute** |

An equivalent **uncached** baseline API has a 75 ms mean, assuming directly comparable workload and origin load. Later, the team observes:

- During Redis overload, 5% of total lookups fall into **L2 timeout → origin**, averaging 170 ms.
- In another interval, **single-flight** reduces 10,000 logical misses to just 2,000 origin RPCs.
- Some product-price lookups return cache hits carrying a version older than the data contract allows.
- The team is considering increasing L1 RAM, raising TTL, or reducing Redis round trips.

**Questions:**

1. What is the L1 hit rate over total lookups?
2. What is the L2 conditional hit rate over L1 misses?
3. What are the L2 absolute hit share and overall cache hit rate?
4. Compute `Tavg` as the weighted average of the three branches.
5. How many ms on average are saved compared to the 75 ms baseline in this model?
6. If the origin branch mean rises from 120 to 180 ms while other shares and costs stay fixed, by how much does `Tavg` increase?
7. Why can you not take the p99 of L1, Redis, and origin and apply the same weights to derive the API p99?
8. When 5% of requests enter the Redis timeout branch, how must the model change? Should those 5% be treated as normal L2 misses?
9. When single-flight reduces 10,000 misses to 2,000 origin RPCs, what is `origin RPCs per logical lookup` if total lookups remain 200,000? Does it equal the pre-coalescing origin-path share?
10. To raise hit rate via a longer TTL, what data and invalidation conditions must the team verify?
11. When increasing L1 capacity, which metrics evaluate RAM/GC cost against Redis QPS reduction?
12. Propose a minimal dashboard covering L1/L2/overall hit rates, end-to-end mean/p95/p99, origin QPS, and freshness.
13. A new cache configuration yields a higher hit rate, but p99 and stale violations rise. Should it be judged better? Why?

**Reference Answers:**

- L1 hit rate: `150,000/200,000 = 75%`.
- L1 misses are 50,000; L2 conditional hit rate: `40,000/50,000 = 80%`.
- L2 absolute share: `40,000/200,000 = 20%`; overall hit: `75%+20% = 95%`.
- `Tavg = 0.75×1 + 0.20×11 + 0.05×120 = 0.75 + 2.20 + 6 = 8.95 ms`.
- Average savings: `75 − 8.95 = 66.05 ms`/lookup, assuming the baseline is truly comparable.
- Origin branch alone rising 60 ms over 5% of lookups → `ΔTavg = 0.05×60 = 3 ms`, so `Tavg ≈ 11.95 ms`.
- Percentiles are non-linear; collect end-to-end histograms/observations over all lookups.
- Add a `redis_error_origin_fallback` branch at 5% share, 170 ms mean; adjust the **remaining branch shares so the sum equals 100%**. This is a Redis error, not a valid L2 miss.
- `2,000/200,000 = 1%` origin RPCs per logical lookup under the assumption; differs from the basic model's 5% origin-path share due to coalescing.
- TTL must not exceed hard freshness limits; verify permissions, pricing, inventory, event invalidation, versioning, and negative caching.
- Measure Redis QPS reduction, Caffeine size/weight, heap/GC, evictions, end-to-end latency, and RAM cost.
- Track counts by `served_by`, conditional/absolute hits, overall mean/p95/p99, DB RPC attempts, errors/timeouts, memory, and stale serves.
- No. Compare p95/p99, errors, origin load, correctness/freshness, and cost; hit rate alone is insufficient.

## Key Takeaways

**Average cache latency is the weighted average of actual serving paths**, not an arbitrary sum of Redis latency and database latency. For a single tier, `Tavg = h×tH + (1−h)×tM`; for Caffeine L1 and Redis L2, use **conditional hit rates with proper denominators** and end-to-end branch costs. **Miss penalty** reveals how much each percentage point of hit rate helps when branch costs stay fixed; the **break-even point** shows when caching beats direct origin reads. Yet mean formulas **cannot predict p95/p99**, and high hit rates can still hide origin retries, single-flight waiters, Redis errors, or stale data. Measure histograms, origin QPS, memory/eviction, TTL/invalidation, and versioning/freshness directly, evaluating **latency, correctness, and cost together**.
