# Identifying the Threshold Where Caching Makes a System Slower

> **Chapter:** Performance and Cost  
> **Module:** `DATA_CACHING`

## 1. Caching Is an Extra Hop, Not a "Free Speedup"

A product lookup API reads the database directly with an average response time of 20 ms. The team adds Redis to reduce database load. After rollout, some requests return in 5 ms on a Redis hit, yet misses now take 26 ms because they query Redis first before hitting the database and populating the cache.

When most requests hit, caching cuts latency. When few requests hit, however, **every cache miss still pays the cost of checking the cache**. Average latency can end up **higher than reading without a cache**, even though individual cache hits are fast.

This is the central question of this lesson: **What hit rates, miss penalties, and load conditions make caching actually slow a system down?** That threshold is never a fixed constant like 80% or 95%. It depends on:

- Direct source read latency vs. cache lookup latency.
- Costs of key construction, serialization/deserialization, network hops, locks, version checks, and miss write-backs.
- **Valid** hit rate, request distribution, and concurrency mechanics.
- CPU, memory, GC, connection pools, Redis network, evictions, TTL, refreshes, and retries.
- Evaluation target: **average latency, p95/p99, throughput, DB load, dollar cost, or correctness**.

In the **DATA_CACHING** module, we design cache keys, TTLs, eviction, invalidation, stampede prevention, and distributed caches using Caffeine, Redis, and Spring Cache to cut latency and origin load **while controlling correctness, freshness, and capacity**. Caching pays off only when measured gains outweigh costs and satisfy business contracts.

### Learning Objectives

After this lesson, you can:

1. Decompose latencies of **uncached**, **cache hit**, and **cache miss** paths.
2. Derive the **break-even hit rate** formula for average latency under explicit assumptions.
3. Compute thresholds numerically and spot cases where caching cannot improve latency.
4. Explain why p99, queueing, contention, and cache outages can slow down a cached system despite high hit rates.
5. Evaluate **cost break-even** independently from latency break-even.
6. Instrument and measure Caffeine, Redis, Spring Cache, and origin read paths.
7. Design controlled experiments, workload segmentation, fault injections, and decide whether to keep, remove, move tiers, or scope a cache.

## 2. "Slower" According to Which Metric?

Before applying formulas, define the **unit and comparison objective**.

| Objective | Question to Answer | Pitfall |
| --- | --- | --- |
| Average latency | Is mean request time with cache lower than direct reads? | Good mean can still hide bad p99 |
| p95/p99 | Are the slowest requests stretched by misses, locks, or GC? | Never infer percentiles from mean latency |
| Throughput | At the same SLO, how many RPS does the system sustain? | Fast hits yet saturated Redis/connection pools |
| Origin load | How much DB/API source QPS, CPU, I/O, bytes did cache cut? | Hit rate does not equal total origin-call avoidance |
| Dollar cost | Do Redis/RAM/network/ops cost less than avoided origin spend? | Not every DB query has linear marginal cost |
| Freshness / correctness | Do responses satisfy consistency, freshness, and auth rules? | Raising TTL to "look pretty" can serve wrong data |
| Reliability | When caches fail, do requests time out or flood the DB? | Adding a cache tier introduces a new dependency |

For instance, Redis raising **mean latency by 1 ms** while cutting DB load by 60% and shielding the origin at peak can still be a sound trade-off. Conversely, a 99% hit rate whose 1% misses breach p99 SLO or serve stale versions cannot be called a success.

**Never use one universal threshold for every KPI.** This lesson derives the **average latency** threshold first, then adds tail latency, load, and cost evaluation.

## 3. Modeling a Request's Execution Path

Assume requests belong to the same product group, tenant/locale scope, and are cache-eligible.

```mermaid
flowchart TD
    A[API Request] --> B{Strategy?}
    B -- No cache --> C[Read origin directly]
    C --> D[Return result]
    B -- Cached --> E[Normalize key, cache lookup]
    E --> F{Valid hit?}
    F -- Yes --> G[Decode, version check, return]
    F -- Miss --> H[Loader / coordination]
    H --> I[Read origin]
    I --> J[Encode + put cache, or skip per policy]
    J --> K[Return result]
```

Define latencies for the **same request class under identical load**:

- `T0`: mean latency when **reading the origin directly without caching**.
- `Th`: **end-to-end** mean latency on a **valid cache hit**, including key building, lookup, network, decode, and validation.
- `Tm`: **end-to-end** mean latency on a **cache miss**, including failed lookup, origin load, coordination, and synchronous critical-path cache writes.
- `h`: valid cache hit probability/rate across cache-eligible requests in the measurement window.

**Important:** `Th` and `Tm` are **full branch durations**, not isolated Redis `GET` or SQL durations. If `Tm` already includes the DB read, never add `T0` on top.

### 3.1. Decomposing Further to Pinpoint Cache Slowdowns

A helpful breakdown:

```text
T0 ≈ API overhead + direct origin access + response processing

Th ≈ API overhead + cache-key work + cache lookup
   + decode + freshness/permission checks + response processing

Tm ≈ API overhead + cache-key work + cache lookup miss
   + lock/queue wait + origin access
   + cache serialization/write-on-miss (if synchronous)
   + response processing
```

Never assume these components always **sum linearly in real life**: prefetching, async writes, batching, or overlap can shift the critical path. Measure real request branches with tracing and timers.

### 3.2. Examples Across Cache Tiers

| Tier | Expected Advantage | Overhead That Can Slow Requests |
| --- | --- | --- |
| Local Caffeine L1 | No network, very fast reads | Heap/GC, lock/contention, object weights, key construction |
| Remote Redis L2 | Shared across JVMs, cuts DB reads | Network RTT, TLS, connection pools, serialization, cluster redirects |
| CDN / API gateway cache | Serves near clients, spares backend | Wrong Cache-Control, invalidation, multi-tier misses |
| Multi-tier L1 + L2 | Cuts both Redis and DB calls | Extra lookup per miss, L1/L2 desync, duplicated memory |

Compare **end-to-end read paths**, never marketing claims like "Redis replies under 1 ms," since real requests pay proxy, network, and decode costs.

## 4. Break-Even Hit Rate Formula for Average Latency

Under a simple model where **every request hits or misses, with no bypass/errors and steady load**:

```text
E[T_cache] = h × Th + (1 − h) × Tm
           = Tm − h × (Tm − Th)

Direct path: E[T_no_cache] = T0

Cache is faster on average when:
E[T_cache] < T0
```

When `Tm > Th` (misses are slower than hits), rearranging gives:

```text
Tm − h × (Tm − Th) < T0

h × (Tm − Th) > Tm − T0

Break-even hit rate:
h* = (Tm − T0) / (Tm − Th)

If h > h*, cache is faster on average.
If h = h*, both paths break even on average.
If h < h*, cache is slower on average.
```

This is a **conditional threshold**, not an SLO or proof that caching is safe under all loads.

### 4.1. Special Cases When Applying the Formula

| Condition | Proper Interpretation |
| --- | --- |
| `Th < T0 < Tm` | Break-even `h*` lies between 0 and 1; hit rate must exceed `h*` |
| `Tm ≤ T0` and `Th < Tm` | Both hits and misses are no slower than direct in the model; no positive hit rate needed to beat mean |
| `Th ≥ T0` and `Tm > Th` | Even hits are no faster than direct; **no `h` in `[0,1]`** makes cache faster |
| `Th = Tm` | Hit rate does not change branch latency; compare `Th` against `T0` directly |
| `Th > Tm` | "Hits faster than misses" does not hold; re-check paths and reverse inequality signs |
| `T0`, `Th`, `Tm` vary with load | Threshold shifts too; never apply off-peak numbers to peak hours |

**Never round a break-even threshold and treat borderline measurements as safe.** Near the boundary, network/GC variance and workload shifts can flip the winner; require a safety margin and controlled testing.

## 5. Worked Example: Caching Starts Winning Above ~28.6% Hits

Suppose matched-condition benchmarks yield:

```text
T0 = 20 ms   # direct DB read, no Redis lookup
Th =  5 ms   # end-to-end Redis hit
Tm = 26 ms   # Redis miss, DB read, plus cache put
```

Applying the formula:

```text
h* = (26 − 20) / (26 − 5)
   = 6 / 21
   ≈ 0.2857 = 28.57%
```

Under these assumptions, **valid hit rate must exceed ~28.6%** for caching to improve **average latency**.

| Hit Rate `h` | `E[T_cache]` Calculation | Cached Mean Latency | vs. 20 ms Direct |
| --- | --- | ---: | --- |
| 0% | `0 × 5 + 1 × 26` | 26.00 ms | 6.00 ms slower |
| 15% | `0.15 × 5 + 0.85 × 26` | 22.85 ms | 2.85 ms slower |
| 28.57% | `0.2857 × 5 + 0.7143 × 26` | ≈ 20.00 ms | Near break-even |
| 30% | `0.30 × 5 + 0.70 × 26` | 19.70 ms | 0.30 ms faster |
| 50% | `0.50 × 5 + 0.50 × 26` | 15.50 ms | 4.50 ms faster |
| 75% | `0.75 × 5 + 0.25 × 26` | 10.25 ms | 9.75 ms faster |
| 95% | `0.95 × 5 + 0.05 × 26` | 6.05 ms | 13.95 ms faster |

### 5.1. Why Are Misses Slower Than Direct Reads?

Here `Tm − T0 = 6 ms` is the combined overhead of visiting the cache and coming up empty: key construction, Redis lookup, network, lock/load coordination, and critical-path write-back. Raising hit rate offsets that tax; yet if the origin is already super fast, cache overhead looms larger and break-even climbs.

### 5.2. Threshold Diagram

```mermaid
flowchart LR
    A["Hit rate below 28.57%"] --> B["Cache slower than direct on average"]
    C["Hit rate around 28.57%"] --> D["Both paths break even"]
    E["Hit rate above 28.57%"] --> F["Cache faster than direct on average"]
```

This reflects **one hypothetical set of numbers**, not a universal Redis/Caffeine target.

## 6. When Caching Slows the System Even at 100% Hit Rate

Suppose data resides in a local or very close origin tier taking only:

```text
T0 = 4 ms
Th = 6 ms
Tm = 11 ms
```

Even if every single request hits:

```text
E[T_cache] at h = 1 = Th = 6 ms > T0 = 4 ms
```

Here **no hit rate exists** between 0% and 100% that cuts average latency. Redis may sit across a slow network link, serialization/TLS may dominate small payloads, or key/permission checks may cost more than the direct query.

**Still**, caching might reduce origin calls, shield a rate-limited dependency, or boost availability per contract. Evaluate **latency and origin-load benefits separately** before ripping out a cache based on one microbenchmark.

### 6.1. Choosing the Right Tier

If remote Redis hits lag direct queries for a data group, you can:

- **Skip caching** for rarely re-read groups with cheap origins.
- Try **Caffeine L1** if working sets are small, locally reused in-JVM, and heap/GC budgets allow.
- Co-locate Redis closer to the app or tune connection pooling, TLS, serialization, and round trips.
- Fix cache keys to curb cardinality and raise reuse **without breaking scoping**.
- Split fast-changing data from stable data rather than lengthening TTLs across everything.

Never apply one policy from a fast endpoint across all endpoints: huge payloads, multi-service fan-outs, and saturated origins have very different break-even points.

## 7. Break-Even Shifts Across Heterogeneous Request Types

Real APIs serve mixed traffic:

- Popular products vs. rare long-tail products.
- Tiny payloads vs. giant payloads.
- Same-region local calls vs. cross-region calls.
- Stale-tolerant reads vs. fresh-version-required reads.

Suppose two groups share traffic with weights `wA` and `wB = 1 − wA`, each with its own `T0,i`, `Th,i`, `Tm,i`, and `hi`:

```text
E[T_cache] =
    wA × [hA × Th,A + (1−hA) × Tm,A]
  + wB × [hB × Th,B + (1−hB) × Tm,B]

E[T_direct] = wA × T0,A + wB × T0,B
```

Because costs differ across groups, **one aggregate hit rate can hide that caching slows down an important subset**.

### 7.1. Example with a Low-Reuse Request Group

Suppose:

| Group | Request Share | Direct `T0` | Hit `Th` | Miss `Tm` | Hit Rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hot catalog | 80% | 20 ms | 5 ms | 26 ms | 90% |
| One-hit search queries | 20% | 8 ms | 5 ms | 14 ms | 5% |

```text
Hot catalog:     0.90×5 + 0.10×26 = 7.10 ms
One-hit search:  0.05×5 + 0.95×14 = 13.55 ms

Overall cached average:
  0.80×7.10 + 0.20×13.55 = 8.39 ms

Overall direct average:
  0.80×20 + 0.20×8 = 17.60 ms
```

Caching **improves the system-wide mean**, yet makes one-hit searches **5.55 ms slower**. If search requests carry a 10 ms SLO, pointing to the 8.39 ms global mean does not excuse failing search SLOs.

**A better design** caches the hot catalog while bypassing cache on one-off queries, or optimizes query keys and admission.

### 7.2. Origin Latency Also Shifts with Load

`T0` measured without caching can **climb sharply when the origin carries 100% of traffic**. Conversely, caching lowers origin QPS, draining DB queues so cache-miss DB reads run **faster**. Grabbing `T0` and `Tm` from different load regimes and plugging them into break-even formulas creates an **unfair comparison**.

Run matched-load control tests monitoring DB CPU/IO, connection pools, read replicas, query concurrency, and cross-group interference.

## 8. Multi-Tier Caches: A Different Break-Even Formula

Suppose requests traverse **Caffeine L1 → Redis L2 → origin**.

Let:

- `h1`: probability of a valid L1 hit on eligible requests.
- `h2`: probability of a valid L2 hit **conditioned on missing L1**.
- `T1`: end-to-end latency on L1 hit.
- `T2`: end-to-end latency on L1 miss + L2 hit.
- `T12m`: end-to-end latency on missing both L1 and L2, including origin load and critical-path cache writes.

```text
E[T_L1_L2] =
      h1 × T1
    + (1 − h1) × h2 × T2
    + (1 − h1) × (1 − h2) × T12m
```

Illustrative example:

```text
h1 = 60%; h2 = 70% (of L1 misses)
T1 = 1 ms; T2 = 6 ms; T12m = 30 ms

E[T_L1_L2] =
  0.60×1 + 0.40×0.70×6 + 0.40×0.30×30
= 0.60 + 1.68 + 3.60
= 5.88 ms
```

If direct reads average `T0 = 18 ms` under equivalent conditions, two tiers beat direct latency on average. Yet if Caffeine GC or Redis timeouts spike, `T1/T2/T12m` shift and the math changes.

### 8.1. Never Add L1 Hit Rate to Conditional L2 Hit Rate

`60% + 70% = 130%` is wrong because **the denominators differ**. In sequential lookups:

```text
Effective hit rate = h1 + (1−h1)×h2
                   = 0.60 + 0.40×0.70 = 88%

Effective miss rate = (1−h1)×(1−h2)
                    = 0.40×0.30 = 12%
```

These measure hit/miss **across requests passing both tiers**, without replacing latency formulas. Two caches with identical effective hit rates can still differ drastically in latency when `T1` and `T2` differ.

### 8.2. When L1 Makes the System Slower

Caffeine L1 lookups are usually cheap, yet not free. With heavy payloads, local caches raise heap pressure, GC frequency, and copy/decode overhead. If L1 hits trigger stop-the-world GC pauses, p99 degrades even though most hits finish in microseconds.

Decide on L1 using **end-to-end request measurements, heap/GC, allocation rates, and Redis QPS**, not `cache.get` microbenchmarks.

## 9. p95/p99: Why Mean Formulas Are Not Enough

Suppose a cache has:

```text
Hit rate = 95%
Hit latency = 2 ms (hypothetical constant)
Miss latency = 150 ms (hypothetical constant)
```

Average latency:

```text
E[T] = 0.95×2 + 0.05×150
     = 1.9 + 7.5 = 9.4 ms
```

Even with a 9.4 ms mean, **5% of requests take 150 ms**. The 99th percentile of this entire distribution is **150 ms**. If the p99 SLO is under 100 ms, the system **breaches SLO despite a 95% hit rate**.

### 9.1. Real Latencies Are Distributions, Not Two Fixed Constants

In production, `Th` and `Tm` are **distributions**:

- A Redis hit can still wait on connection pools, networks, or cluster redirects.
- A miss can hit lock contention, DB queues, or retries.
- GC pauses delay both hits and misses inside the JVM.
- Cache outages add timeout/fallback delays slower than ordinary misses.

To know p99, maintain histograms/traces over **end-to-end requests** in real windows rather than deriving p99 from `p99_hit`, `p99_miss`, or mean formulas.

### 9.2. Never Add Per-Stage Percentiles

You cannot infer:

```text
p99(API) = p99(Redis GET) + p99(DB query) + p99(serialization)
```

Separate percentiles come from different requests at different times. Use end-to-end tracing or full-request histograms segmented by cache hit/miss/timeout outcome to locate root causes.

### 9.3. Measure Cold Starts and Failures Separately

A warm cache under light traffic can look great on p99, yet during coordinated deployments:

1. Fresh Caffeine L1 instances start empty.
2. Redis L2 lacks hot keys from TTLs or invalidation.
3. Hundreds of requests miss together.
4. DB queues fill, pushing `Tm` higher.
5. Slow cache refills keep the miss window open longer.

Steady-state break-even thresholds **do not guarantee** safety during cold starts or failovers. Always test stampedes and fallback loads.

## 10. Miss Storms and Queueing: When Caching Worsens Origin Congestion

At 2,000 requests/sec and 95% steady hit rate:

```text
Miss-request rate ≈ 2,000 × (1 − 0.95)
                  = 100 requests/s
```

If a Redis outage or mass hot-key deletion forces every request to miss, the origin suddenly faces up to **2,000 loads/sec** before caches refill—**20x** the steady-state 100 requests/s (assuming one origin call per miss).

If the DB sustains only 500 QPS for that query class, queues pile up, timeouts fire, and `Tm` soars far beyond initial models.

### 10.1. Single-Flight and Global Bulkheads Solve Two Different Problems

- **Per-key single-flight:** merges concurrent misses on `P42` into one loader within scope.
- **Global loader concurrency limit:** caps simultaneous distinct keys loading to shield DBs/pools.
- **Rate limits / circuit breakers:** shed or delay loads when the origin saturates.
- **TTL jitter / controlled refresh:** avoids expiring many keys at one instant.

Caffeine `LoadingCache.get` merges same-key loads **within one JVM**, not across JVMs. Shared Redis `GET` does not provide cluster-wide single-flight automatically. Distributed lease locks are only part of a coordination protocol; you still need stale-writer and version guards.

### 10.2. Error-Induced Misses Differ from Absent-Key Misses

If Redis times out after 80 ms before falling back to the DB, the error path sees:

```text
T_errorFallback ≈ 80 ms cache timeout + 20 ms DB + other work
                > normal Tm
```

Never lump `cache_error` into `cache_miss` using `Tm = 26 ms`. Separate a **provider error/fallback** branch with its own share and latency.

## 11. Extended Model: Bypasses, Errors, and Request Branches

Across all requests:

- `b`: share **bypassing cache** per policy.
- Among cache-eligible requests, `e`: **cache error** rate.
- Among error-free lookups, `h`: valid hit rate.
- `Tb`: bypass branch latency.
- `Te`: cache error/fallback branch latency.

With mutually exclusive branches, expected latency is:

```text
E[T] =
    b × Tb
  + (1 − b) × [
        e × Te
      + (1 − e) × (h × Th + (1 − h) × Tm)
    ]
```

This prevents mistaking **eligible healthy lookup hit rate** for system-wide hit rate. Rising `b` and `e` degrade overall latency even when `h` stays flat.

If circuit breakers reject requests quickly without calling the origin, record them as **failed or degraded responses** per contract—never reward fast errors as cache hits.

### 11.1. When Caching Uses Background Refreshes

A hit may trigger an asynchronous refresh. When refreshing sits **off the request critical path**, do not add full refresh duration to `Th`; instead measure:

- User-path hit latency.
- Origin QPS from refreshes.
- Extra CPU/network/memory contention from background work.
- Staleness and refresh deadlines.

Background refreshes can still raise `Th` indirectly via pool/CPU contention. Under matched-load measurements, new `Th` already includes that contention—**never double-count overhead**.

## 12. Operational Cost Break-Even Differs from Latency Break-Even

Latency is measured in **ms/request**; costs span **dollars, CPU-seconds, DB I/O, network bytes, or RAM-months**. Never add 1 GiB of RAM to 1 ms of latency.

Over a window of `N` requests:

- `Co`: unit cost of one direct origin request in the baseline (idealized model).
- `Cl`: cache lookup cost per request in the model.
- `Cf`: cache fill/write cost per miss.
- `F`: fixed cache cost: Redis nodes, memory, ops, replication, monitoring.
- `Bg`: total background warm-up/refresh/retry cost **not yet captured** in the other terms.
- `h`: valid hit rate over `N` requests.

### 12.1. Simple Cost Model

```text
No cache:
    Cost_direct ≈ N × Co

With cache:
    Cost_cache ≈ N × Cl
               + N × (1 − h) × (Co + Cf)
               + F + Bg
```

Cache is cheaper when:

```text
N × Co > N × Cl + N × (1 − h) × (Co + Cf) + F + Bg

h × (Co + Cf) > Cl + Cf + (F + Bg)/N

Cost break-even hit rate:
h_cost* = [Cl + Cf + (F + Bg)/N] / (Co + Cf)
```

**Limitations:** assumes one origin call per miss, zero origin calls per hit, and linear marginal costs. In reality:

- Databases bill in tiered/instance steps; saving 10% QPS rarely cuts bills 10%.
- Batching, retries, fan-out, and single-flight alter origin call counts.
- Replicas add RAM/network and failover costs.
- Cross-region egress, TLS, backups/persistence, and ops carry separate spend.
- Business gains from p99/availability do not map straight to a per-query price.

Treat this as a **reasoning tool**, not a substitute for real budget tracking via metrics and bills.

### 12.2. Illustrative Cost Example

Over one day:

```text
N = 1,000,000 requests
Co = 0.020 cost units / origin request
Cl = 0.002 cost units / cache lookup
Cf = 0.001 cost units / cache fill
F + Bg = 5,000 cost units / day
```

Cost threshold:

```text
h_cost* = [0.002 + 0.001 + 5,000 / 1,000,000]
          / (0.020 + 0.001)
        = (0.003 + 0.005) / 0.021
        ≈ 0.38095 = 38.10%
```

Here the **cost break-even (~38.1%) differs from the latency break-even (28.6%)** in Section 5. "Cost units" are illustrative only, not real cloud/Redis rates. On real data, align **identical windows, origin types, units, and transparently allocated fixed costs**.

### 12.3. Why Costs Can Climb as Caches Scale

Distributed caches add Redis shards for capacity and replicas for availability. Physical RAM, replication network, and overhead climb. If real working sets have poor reuse and hit rate barely budges, caching can cost **more** than direct origin reads despite trimming DB QPS.

Measure per-shard memory/evictions, hot-key skew, and byte-weighted utilization; never raise `maxmemory` or replica count solely because miss rates look high.

## 13. Caffeine, Redis, and Spring Cache: Where to Measure Latency

### 13.1. Caffeine: Fast Local Hits, Watch GC

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build(id -> repository.loadView(id));

ProductView value = products.get("P42");
```

`ProductView` and `repository` are application types/variables. `LoadingCache.get` merges concurrent same-key loads within **that cache instance**. `recordStats()` reports hits/misses/loads/evictions, **without directly capturing end-to-end p99 or full GC overhead**.

Measure:

- API p50/p95/p99 segmented by L1 hit/miss.
- Caffeine hits/misses, load successes/failures, load duration.
- Heap allocations, live set, GC pauses, evictions.
- Cache key construction, version checks, and object copying.

### 13.2. Redis: RTT, Decoding, Connection Pools, and Shards

```redis
INFO stats
INFO memory
INFO keyspace
```

Redis tracks server-wide `keyspace_hits` and `keyspace_misses`. **They do not directly equal your endpoint's hit rate**, and Caffeine L1 hits never query Redis. In Redis Cluster, shards/replicas experience differing traffic and latency.

In the app, instrument full `cacheClient.get(key)`, decode/validation, and miss `put`s. In Redis, watch network throughput, latency, connections, used memory, evictions, timeouts, and `MOVED/ASK`/topology refreshes. Never run `KEYS *` in production just to count accessed keys.

### 13.3. Spring Cache: Annotations Do Not Prove Speed

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#id")
    public ProductView getProduct(String id) {
        return repository.loadView(id);
    }
}
```

`@Cacheable` skips the method body on cache hits per implementation; timing only the repository **omits cache hits**. Instrument at the API/service boundary and cache provider rather than averaging `repository.loadView`.

Watch out for:

- `CacheManager` may be local Caffeine, remote Redis, or a multi-tier adapter with vastly different latencies.
- Standard Spring proxies can skip interception on **self-invocation** inside the same bean.
- `@Cacheable(sync = true)` requests provider loader coordination where supported; it is not distributed single-flight by default.
- `@CacheEvict` does not guarantee atomic Redis/Caffeine invalidation with DB commits.
- Missing tenant/locale/query parameters in keys produces "pretty" hit rates alongside wrong data or exploding cardinality.

### 13.4. Boundary Instrumentation Sketch (Java Pseudocode)

```java
// ObservedRead<T> and CacheOutcome are application-defined.
record ObservedRead<T>(T value, CacheOutcome cacheOutcome) {}

ProductView getProductObserved(String id) {
    long start = System.nanoTime();
    CacheOutcome outcome = CacheOutcome.UNKNOWN;
    try {
        ObservedRead<ProductView> result = productReader.readWithOutcome(id);
        outcome = result.cacheOutcome(); // hit_l1, hit_l2, miss, bypass...
        return result.value();
    } finally {
        long elapsed = System.nanoTime() - start;
        metrics.recordApiLatency("products", outcome,
            elapsed, TimeUnit.NANOSECONDS);
    }
}
```

This is an **illustrative sketch for an application class**, omitting imports and definitions of `CacheOutcome`, `productReader`, and `metrics`; `readWithOutcome` returns `ObservedRead<ProductView>` pairing `value` with `cacheOutcome`. Production code uses the app's timer/tracing system (e.g., Micrometer), records outcomes where reads are classified, and tags exceptions/timeouts cleanly.

Never use `System.currentTimeMillis()` for tiny intervals when monotonic timers exist; never put `productId`, `userId`, or cache keys into metric labels.

## 14. Sufficient Instrumentation to Recompute Thresholds in Production

### 14.1. Separate Hit, Miss, Bypass, and Error Branches

| Metric | Unit / Scope | Used To |
| --- | --- | --- |
| `cache_lookup_total{tier,result}` | lookup/tier | Per-tier hits/misses/errors and rates |
| `api_request_duration_seconds` | histogram/request | End-to-end p95/p99 |
| `cache_hit_request_duration_seconds` | histogram/valid hit | Estimate `Th`, not raw RTT |
| `cache_miss_request_duration_seconds` | histogram/miss | Estimate `Tm` including load/fill |
| `api_direct_request_duration_seconds` | histogram/control | Estimate `T0` |
| `cache_bypass_total` | request | Keep bypasses separate from misses |
| `cache_provider_errors_total` | error/tier | Timeouts/outages |
| `origin_read_calls_total{reason,dependency}` | source call | Real load reduction vs. inflation |
| `cache_loader_inflight`, `coalesced_waiters` | request/loader | Queueing and single-flight |
| `cache_evictions_total`, `used_memory`, GC | entries/bytes/time | Capacity costs |
| `stale_response_total` or version checks | request | Correctness/freshness |

Histogram p99 must span the **same window and traffic slice**; separate hit/miss quantiles help diagnose issues yet cannot reconstruct API p99 mathematically.

### 14.2. Checking Thresholds Across a Measurement Window

For a relatively homogeneous request group:

```text
1. Measure h = valid_hits / (valid_hits + valid_misses)
2. Measure T0 = mean latency of direct control group
3. Measure Th = mean latency of valid cache-hit branch
4. Measure Tm = mean latency of cache-miss branch
5. Compute h* = (Tm − T0)/(Tm − Th) when Tm > Th
6. Compare actual h vs. h* and compute predicted E[T_cache]
7. Cross-check E[T_cache] against directly measured mean latency
8. Inspect p95/p99, errors, origin QPS, and freshness separately
```

If predictions diverge markedly from reality, check whether:

- Bypass/error branches were overlooked.
- Refreshes/prewarms contend for resources and shift `Th`/`Tm`.
- Hit/miss classification missed paths or counted stale copies as valid hits.
- Workloads/hot keys differed between cached and control groups.
- Instance counts, network routes, GC, or origin load differed.

### 14.3. Do Not Rely Only on Prometheus Counters for p99

Hits/misses are counters suitable for `rate()/increase()` over matched windows. p99 needs **histograms** or native quantile metrics. With classic histogram buckets, illustrative queries look like:

```promql
sum(rate(cache_lookup_total{result="hit",cache="products"}[5m]))
/
sum(rate(cache_lookup_total{result=~"hit|miss",cache="products"}[5m]))
```

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(api_request_duration_seconds_bucket{endpoint="products"}[5m])
  )
)
```

These are **illustrative application-specific names**, not pre-built dashboards. Handle `hits+misses = 0` cleanly, and filter `cache_lookup_total` by `tier` to avoid mixing denominators across tiers. Native histograms or other backends use different quantile syntax.

## 15. A/B Testing to Establish Real-World Thresholds

Microbenchmarking `cache.get` rarely represents the full API. Measure **real execution paths under equivalent traffic**.

### 15.1. Experiment Design

1. Pick a fairly homogeneous key/endpoint group holding permissions, TTLs, and freshness fixed.
2. Run an **uncached control** and a **cached treatment** with identical business logic, origin hardware, and traffic profiles.
3. Isolate shared Redis instances so the treatment never warms or disrupts the control, keeping tenants cleanly separated.
4. Run across **cold start → warm-up → steady state → peak → degraded** phases.
5. Record `T0`, `Th`, `Tm`, valid hit rate, origin QPS, p95/p99, errors, CPU, GC, and Redis memory/evictions.
6. Vary hot-key reuse or admission/TTL systematically to observe where the two curves cross.
7. Check versioning/freshness; **never** trade correctness for lower latency.

If caching lightens the DB, a control sharing that DB benefits too, skewing estimates. Document shared dependencies and use isolated canaries, traffic replays, or independent load models when needed.

### 15.2. Test Real Traffic Shapes, Not Synthetic Hot Keys Alone

Reading `P42` in a loop yields near-100% hits and makes every cache look great. Production mixes in one-time reads:

- Segment into hot keys, long-tail keys, query-result caches, and negative-cache requests.
- Preserve real key cardinality and payload size distributions.
- Inject invalidations matching real update rates.
- Pressure Redis/Caffeine capacity near production limits to expose evictions.
- Test network and origin latencies both idle and near saturation.

Break-even measured on 100 hot keys does not apply to millions of nearly unique search queries.

### 15.3. Never Tune TTL Arbitrarily Just to Beat the Threshold

Longer TTLs raise hit probabilities, yet risk:

- Serving stale data past SLO.
- Retaining outdated sensitive data or revoked permissions.
- Filling memory and evicting genuinely hot keys.
- Amplifying the blast radius of dropped invalidation events.

To raise hit rates legitimately, first verify key reusability and data grouping, then evaluate refresh/invalidation/versioning. **Freshness and correctness are constraints**, never optional knobs.

## 16. Set Decision Thresholds with a Safety Margin

Engineering teams can apply a **multi-dimensional policy**:

| Observed State | Candidate Decision | What to Verify |
| --- | --- | --- |
| `h < h*` clearly; cheap origin with spare capacity | Bypass/remove cache for that group | Shifting traffic does not overload origin |
| `h ≈ h*` within measurement noise | Canary further; keep config stable | p99, cost, freshness outweigh tiny mean deltas |
| `h > h*` yet miss p99 too high | Add single-flight, bulkheads, proper refresh/hard TTL | Never mask faults with disallowed stale data |
| Remote cache hits slower than direct | Optimize Redis placement/codec or try bounded local L1 | JVM GC/memory, L1 coherence |
| Cache cuts DB QPS while slightly raising latency | Weigh system goals: origin shielding, availability, cost | Is the trade-off explicitly approved? |
| Cache faults trigger fallback storms | Circuit breakers, deadlines, concurrency caps, shrink deps | Origin error rates and availability |
| High hit rate yet stale/auth failures | Fix correctness or bypass cache on sensitive routes | Never accept "fast but wrong" |
| High RAM use on cold keys | Admission filters, size/weight caps, split groups | Per-shard memory and working-set hit rate |

Formula thresholds mark **expected break-even**. Real deployments should demand a **safety margin** covering measurement noise and deployment risks, e.g.:

```text
Retain caching for a group only when all hold:
  mean/p95/p99 latencies meet group SLO
  origin QPS and concurrency stay within budget
  errors/fallbacks avoid severe availability loss
  freshness/consistency obey contract
  cost and memory match delivered benefit
```

No mandatory 5% or 10% gain fits all systems; derive margins per group from SLOs, load, and costs.

## 17. Fault Injection: Finding Where Caching Breaks Down

| Scenario | Safe Test Action | What to Observe |
| --- | --- | --- |
| Slow Redis network | Inject bounded delay | Do `Th`, `Tm`, API p99 exceed direct? |
| Redis timeouts | Sever test cache safely | Timeout budgets, error branch, fallback QPS |
| Cold Caffeine | Boot fresh instances | Hit drop, DB load, JVM GC |
| Synchronized TTLs | Expire hot keys together | Stampedes, in-flight loaders, origin p99 |
| Near-full cache memory | Shrink budget or grow working set in test | Evictions, miss rate, latency |
| Faster origin | Speed up local/origin cache in test | Does remote Redis break-even climb? |
| Slower origin | Throttle DB capacity safely | Does cache shield DB, or do fallback bursts overload it? |
| Hot keys become long-tail | Shift workload distribution | When does actual `h` drop below `h*`? |
| Over-aggressive refresh | Raise refresh rate in test | CPU, origin QPS, hit-path contention |
| Version invalidation race | Delay old loader, write new origin version | Never publish stale data just to keep hits up |

**Never inject faults recklessly in production.** Use isolated test environments or controlled canaries with ready rollbacks. For distributed caches, specifically test hot shards, replica lag, failovers, Redis reconnects, and topology changes.

## 18. Practice Exercise: Computing Thresholds and Picking a Strategy

### 18.1. Input Data

A service handles two groups:

**Group A — hot product views**

```text
T0 = 20 ms, Th = 5 ms, Tm = 26 ms
Observed hit rate = 15% cold, 75% warm
```

**Group B — one-hit queries**

```text
T0 = 4 ms, Th = 6 ms, Tm = 11 ms
Observed hit rate = 95%
```

### 18.2. Tasks

1. Calculate `h*` for Group A.
2. Calculate Group A's mean latency cold vs. warm against direct.
3. Explain why Group B is slower despite a 95% hit rate.
4. Trial adding Caffeine L1 to Group A with illustrative values `h1=60%`, `h2=70%`, `T1=1ms`, `T2=6ms`, `T12m=30ms`. Compute effective hit rate and mean latency.
5. Suppose API A needs p99 under 100 ms yet 5% of miss requests take 150 ms. Prove why a 9.4 ms mean cannot confirm SLO compliance.
6. Simulate a Redis outage; verify origin QPS and fallback caps hold below origin limits.
7. Compare cost break-even vs. latency break-even; avoid inferring spend from hit rate alone.
8. Propose per-group policies enforcing freshness, memory, and resilience bounds.

### 18.3. Reference Answers

```text
Group A:
  h* = (26−20)/(26−5) = 28.57%
  Cold h=15%  → E[T] = 22.85 ms > 20 ms
  Warm h=75%  → E[T] = 10.25 ms < 20 ms

Group B:
  Th=6ms > T0=4ms so even 100% hits are slower.
  At h=95%: E[T] = 0.95×6 + 0.05×11 = 6.25ms.

Group A two-tier:
  effective hit = 0.60 + 0.40×0.70 = 88%
  mean latency = 0.60×1 + 0.40×0.70×6
               + 0.40×0.30×30 = 5.88ms
```

For Group A, if warm-up can run at safe times without overloading the origin and preserves valid versions, caching pays off at steady state. For Group B, consider bypassing Redis or using a cheaper read path. If Group B still needs caching to shield the origin under other constraints, measure throughput/cost and SLOs before removing it.

### 18.4. Experimental Checklist

- [ ] Counted **valid cache hits** by freshness/tenant/schema, not raw Redis GET hits.
- [ ] Measured `T0`, `Th`, `Tm` on matched workloads, separating cold/warm/peak.
- [ ] Computed `h*` under applicable conditions, handling cases with no break-even.
- [ ] Measured end-to-end request mean and p95/p99 rather than inferring percentiles from means.
- [ ] Separated bypasses, cache errors, negative hits, single-flight followers, and refreshes/prewarms.
- [ ] Measured origin QPS, retries, fan-out, and DB connection occupancy.
- [ ] Monitored memory/GC/evictions and per-shard/JVM hotspots.
- [ ] Measured infrastructure spend over identical windows, including fixed and background overhead.
- [ ] Ran controlled failover/cold-start tests.
- [ ] Never optimized hit rate by violating TTL/freshness/consistency contracts.

## 19. Common Misconceptions

**Misconception 1: "Caching is always faster because hits are fast."** Misses add network/lookup/write overhead; low hit rates raise mean latency.

**Misconception 2: "Break-even hit rate is always 80%."** Thresholds depend on `T0`, `Th`, `Tm`, and workload; our example broke even at 28.57%.

**Misconception 3: "If Redis GET takes 1 ms, an API hit takes 1 ms."** Account for key work, network, decode, proxies, validation, and full response paths.

**Misconception 4: "95% hit rate guarantees good p99."** The slow 5% misses can dominate p99; inspect the distribution.

**Misconception 5: "Single-flight turns misses into hits."** Followers still wait on the loader/origin, even though origin calls drop.

**Misconception 6: "A cache miss always calls the origin once."** Retries, fan-out, batching, circuit breakers, and coalescing change the ratio.

**Misconception 7: "If caching wins on mean latency, it saves money."** Memory, Redis replicas, network, refreshes, and ops can put cost break-even much higher.

**Misconception 8: "One warm-cache benchmark is enough."** Cold starts, evictions, failovers, and peaks behave very differently from steady state.

**Misconception 9: "Raising TTL until `h` beats `h*` is optimal."** Stale data breaks business logic; honor freshness bounds.

**Misconception 10: "Every request is either a hit or a miss."** Bypasses, errors, and policy rejections need dedicated branches.

**Misconception 11: "If caching is slower when the DB is idle, it's always useless."** Under heavy DB load, caching prevents queueing and boosts throughput; benchmark at realistic load.

**Misconception 12: "High overall hit rate justifies caching every group."** Hot catalogs may win while one-hit queries slow down and waste RAM.

## 20. Self-Check Questions

**Question 1.** Given `T0=20ms`, `Th=5ms`, `Tm=26ms`, what is the average-latency break-even hit rate?

*Hint:* `(26−20)/(26−5)=28.57%`.

**Question 2.** With those same timings, if hit rate is 15%, what is cached mean latency?

*Hint:* `0.15×5+0.85×26=22.85ms`, slower than 20ms direct.

**Question 3.** If `Th > T0` and `Tm > Th`, does reaching a 100% hit rate make caching faster than direct reads?

*Hint:* No; at 100% hits, cached mean is `Th`, still higher than `T0`.

**Question 4.** Why does Section 4's break-even formula fail to account properly for Redis timeouts?

*Hint:* Timeouts create a separate error branch with distinct latency/fallback; measure `e` and `Te` or segment requests.

**Question 5.** A cache hit takes 2ms, a miss takes 150ms, and hit rate is 95%. What are the mean latency and p99 in this two-point model?

*Hint:* Mean 9.4ms; p99 is 150ms under fixed-value assumptions.

**Question 6.** Why can `p99(L1) + p99(Redis) + p99(DB)` not be used as final API p99?

*Hint:* Percentiles are quantiles over separate sample sets and do not add linearly.

**Question 7.** At 2,000 RPS and 95% cache hits, how many miss requests/sec occur in the simple model? If an outage turns all requests into misses, what is the load amplification factor?

*Hint:* 100 misses/s; up to ~2,000 loads/s prior to coalescing, i.e., 20x.

**Question 8.** Adding Caffeine L1 cuts Redis QPS yet raises JVM GC pauses. What must you measure to know if it actually helps?

*Hint:* API p95/p99, allocations/GC, L1 hits/misses, Redis QPS, origin QPS, and correctness.

**Question 9.** Why should one-hit search queries be evaluated separately even when the app's overall hit rate looks great?

*Hint:* They can have tiny hit rates and cheap direct queries; cache miss overhead slows them down.

**Question 10.** Background refreshes hit the DB even on request cache hits. How does that affect latency and cost thresholds?

*Hint:* Do not add full async refresh duration to the hit critical path; account for origin/CPU contention and refresh costs.

**Question 11.** Given `N=1,000,000`, `Co=0.020`, `Cl=0.002`, `Cf=0.001`, and `F+Bg=5,000` cost units, compute the cost break-even hit rate.

*Hint:* `(0.002+0.001+0.005)/(0.020+0.001)≈38.10%`.

**Question 12.** You measured `T0` at 20% DB load and `Tm` at 95% DB load. Can those two numbers compute a trustworthy break-even threshold?

*Hint:* No. Differing origin states make the comparison unfair; match workloads/loads or use proper controlled baselines.

## Key Takeaways

**Caching can slow a system down when hit rates are too low to offset lookup and write-back overhead, or when even cache hits cost more than reading the origin directly.** Under a hit/miss-only model where `Tm > Th`, the average-latency break-even hit rate is `h*=(Tm−T0)/(Tm−Th)`, with end-to-end `T0` direct, `Th` hit, and `Tm` miss latencies. Break-even is never a fixed constant, and you must recognize cases where no break-even exists in `[0, 100%]`.

In **DATA_CACHING**, never stop at one formula or one hit rate. Measure **p95/p99, cache errors/bypasses, cold misses, stampedes, origin QPS, refreshes/prewarms, Redis network, Caffeine heap/GC, Spring Cache interception, memory/evictions, freshness, and correctness**. **Cost break-even** often differs from **latency break-even**. Decide whether to keep, bound, optimize, or remove caches **per data group and SLO**, backed by matched baselines, safety margins, and overload-safe fallbacks. The ultimate goal is not racking up cache hits, but **serving accurate data faster or cheaper within committed guarantees**.
