# Evaluating Warm-Up Effectiveness via Preloaded Data Utilization Rate

> **Chapter:** Data Refresh  
> **Module:** `DATA_CACHING`

## 1. Warming More Does Not Mean Warming Effectively

An e-commerce system just deployed a new release. To avoid a cold cache, operations runs **cache warm-up**: fetching many products from the database and writing them into Redis or Caffeine before traffic ramps. Dashboards show 80,000 entries preloaded successfully, and post-deploy cache hit rate looks solid.

Yet during the first 30 minutes, customers actually access only 23,000 of those 80,000 entries. Tens of thousands of remaining entries sit in memory, potentially evicting hot keys. Preloading also imposed load on the database and network. **Counting successfully preloaded entries is not enough to know whether warm-up paid off.**

A key metric is the **warm-up utilization rate**: among entries preloaded successfully, how many entries—or how much capacity—were actually served to requests within a defined measurement window?

Still, this metric should not stand alone. One hot key read thousands of times can deliver more value than thousands of keys read once; conversely, preloading 100,000 keys for 10,000 hits can be uneconomical if the source absorbed 100,000 warm-up queries. This lesson shows how to define, measure, and **interpret** utilization alongside latency, source load, freshness, and capacity.

In the **DATA_CACHING** module, the goal is designing cache keys, TTL, eviction, invalidation, stampede protection, and distributed caching—practicing with **Caffeine, Redis, and Spring Cache**—to cut latency and source load while controlling **correctness, freshness, and capacity**. Warm-up is part of data-refresh operations, never a way to ignore those limits.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **candidate keys**, **successfully preloaded entries**, **used entries**, and **actual hit counts**.
2. Compute **key utilization**, **byte-weighted utilization**, and read metrics from a warm-up cohort.
3. Choose evaluation windows, tag cohorts/campaigns, and separate preload hits from organic traffic-filled cache hits.
4. Evaluate warm-up payoff via p95/p99, avoided source reads, CPU/memory, and initialization cost.
5. Design instrumentation across Redis L2, Caffeine L1, Spring Cache, and multiple JVMs without exploding metric cardinality.
6. Prioritize preload key sets, bound concurrency/freshness, and validate with canary/holdout tests.
7. Spot reporting tricks that inflate utilization on dashboards while harming real performance or correctness.

## 2. What Is Warm-Up, and What Does "Used" Mean?

**Cache warm-up / preloading / prewarming** proactively places values into cache **before the first user request needs them**, typically on new deploys, restarts, failovers, scale-outs, campaign launches, or after broad invalidations.

Example:

```text
Before traffic ramps:
  Select ID list predicted to be read heavily
  -> Load from source within load budget
  -> Write cache with suitable TTL and version
  -> Start serving traffic

During evaluation window:
  User reads key
  -> If it hits the exact valid preloaded entry:
       record "preloaded entry was used"
  -> If it misses or was overwritten by another entry:
       do not falsely credit the old preload
```

### 2.1. Terms to Align On

| Term | Meaning | Not Synonymous With |
| --- | --- | --- |
| `Candidate` | Key planned to be warmed | Key actually loaded |
| `Attempted` | An attempt to preload a key | Entry written and usable |
| `Successfully warmed` | Entry written to the right cache/tier with valid version and policy | Entry guaranteed to survive until window end |
| `Used warmed key` | Key in preload cohort with >= 1 real request **hitting the preloaded entry** in the window | Total hits or any key ever read |
| `Warm-served hit` | A request served by an entry from the preload cohort | All cache hits, including hits loaded by prior traffic |
| `Evicted/expired before use` | Preloaded entry dropped or expired before any request used it | Proof the value would never be useful later |
| `Cohort / warm run` | Entry set from a specific warm-up run with ID and time bounds | A namespace spanning multiple updates |

**Actual usage** must reflect **business request behavior**, not the warm-up worker running `GET` right after writing to verify, health checks, metric crawlers, or workers reading to self-refresh. If internal reads matter, track them in a **separate group** so user utilization is not inflated.

### 2.2. Does Serving Stale Preloaded Data Count as "Used"?

A preloaded entry may be read yet hold a payload stale relative to the database. Define two variants:

- **Raw utilization:** requests hit the preloaded entry regardless of deep correctness checks.
- **Valid utilization:** requests hit a preloaded entry **satisfying version, freshness, tenant, and permission contracts**.

Only the second proves warm-up delivered legitimate benefit. High utilization built on serving stale product prices is not a `DATA_CACHING` success.

## 3. Three Ratios to Compute Separately

Suppose a warm-up run has identifier `runId` and observation window `W = [t_start, t_end)`. Set `S` holds **entries/keys successfully preloaded** within the defined cache scope; `U` holds keys in `S` receiving at least one real request hitting **the preloaded entry** during `W`.

### 3.1. Key Utilization: Fraction of Preloaded Keys Actually Used

```text
Key utilization (%) =
    successfully preloaded keys used >= 1 time in W
    ----------------------------------------------- × 100
      successfully preloaded keys in cohort S
```

Example with `|S| = 80,000`, `|U| = 23,000`:

```text
Key utilization = 23,000 / 80,000 × 100 = 28.75%
```

**Keep the denominator clean:** 80,000 is the number of **distinct keys warmed successfully**, not 80,000 preload attempts if a worker retried keys. Including failed candidates in the denominator mixes **selection effectiveness** with **execution effectiveness**.

Therefore, also track:

```text
Warm-up completion rate =
    successfully preloaded keys
    --------------------------- × 100
      planned candidate keys
```

Completion rate reflects whether the worker finished loading. **Key utilization** reflects whether key selection matched actual demand. They answer different questions.

### 3.2. Byte-Weighted Utilization: Share of Preloaded Capacity Used

When 40 KiB recommendation entries compete with 2 KiB product entries, counting "1 key" each hides RAM waste. Measure **memory weight**:

```text
Byte-weighted utilization (%) =
     sum of residentBytes/estimatedWeight of used preloaded entries
     -------------------------------------------------------------------- × 100
     sum of residentBytes/estimatedWeight of successfully preloaded entries
```

Use **consistent units estimated at preload time**, and count each entry's weight at most once in the numerator. In Caffeine, `weigher` uses app-estimated weights rather than exact JVM heap bytes. In Redis, `MEMORY USAGE` measures/estimates per-key bytes excluding allocator fragmentation, replication, and process overhead. State explicitly that **this is an estimated/weighted ratio**, not physical RAM savings.

If an entry gets replaced mid-window, track cohorts by **entry generation** rather than key alone. Count only the preloaded version in "used" weight; never credit a read of a demand-loaded replacement back to the old preload.

### 3.3. Warm-Hit Contribution: Share of Reads Served by Warmed Entries

Beyond unique keys, measure:

```text
Warm-hit contribution (%) =
    valid requests hitting warm-up cohort entries in W
    -------------------------------------------------- × 100
            total cache-eligible requests in W
```

This shows how much **actual traffic** benefited from preloaded entries. Some teams also track warm hits **as a share of all cache hits**, which is a different metric:

```text
Share of cache hits from warm cohort (%) =
    warm-served cache hits / total valid cache hits × 100
```

**Never call either of the two ratios above "key utilization."** One hot key read 10,000 times adds **one key** to `U` yet **10,000 hits** to the warm-hit contribution numerator.

### 3.4. Denominator and Purpose Comparison Table

| Metric | Numerator | Denominator | Question Answered |
| --- | --- | --- | --- |
| Completion | Successfully preloaded keys | Planned candidate keys | Did the worker finish the campaign? |
| Key utilization | Preloaded keys used `>= 1` time by requests | Successfully preloaded keys | Did key selection match real demand? |
| Byte-weighted utilization | Total weight of used preloaded entries | Total weight of successfully preloaded entries | Is preloaded capacity being utilized? |
| Warm-hit contribution | Valid hits from preloaded entries | Total cache-eligible requests | How much traffic did warm-up serve? |
| Warm-share of hits | Valid hits from preloaded entries | Total valid cache hits | Where did total hits originate? |
| Unused-before-expiry | Preloaded entries expired/evicted before use | Successfully preloaded entries | Are we preloading too much wasted data? |

**No single ratio proves warm-up effectiveness.** To evaluate cost/benefit, add load rate, source impact, and latency.

## 4. Full Worked Example: 80,000 Preloaded Entries

Suppose a recent deploy warmed two groups:

| Group | Keys Preloaded Successfully | Estimated Capacity at Preload | Keys Used in First 30 Min | Capacity of Used Keys |
| --- | ---: | ---: | ---: | ---: |
| Product catalog | 50,000 | 100 MiB (≈ 2.048 KiB/key) | 20,000 | 40 MiB |
| Product recommendations | 30,000 | 240 MiB (≈ 8.192 KiB/key) | 3,000 | 24 MiB |
| **Total** | **80,000** | **340 MiB** | **23,000** | **64 MiB** |

Sizes are hypothetical examples for learning the formulas, not measurements from a real system.

```text
Catalog key utilization         = 20,000 / 50,000 = 40.00%
Recommendations key utilization =  3,000 / 30,000 = 10.00%

Campaign-wide key utilization   = 23,000 / 80,000 = 28.75%

Byte-weighted utilization = 64 MiB / 340 MiB × 100 ≈ 18.82%
```

**Interpretation:** most preloaded memory went to recommendations, yet very few recommendation keys were accessed. Byte utilization lags key utilization because recommendation entries are larger. This signals we should consider **cutting preload quota/admission for recommendations** or tightening hot-set selection, rather than blindly adding cache memory to hold everything.

Further suppose that during these 30 minutes the API received **1,200,000 cache-eligible requests**, with **500,000 valid cache hits** and **320,000 hits matching preload-cohort entries**:

```text
Warm-hit contribution = 320,000 / 1,200,000 = 26.67%

Warm-share of cache hits = 320,000 / 500,000 = 64.00%
```

All three conclusions hold **simultaneously**:

1. Only **28.75% of preloaded keys** were used.
2. Only **18.82% of preloaded estimated capacity** was used.
3. Those used entries still served **320,000 hits**, or **26.67% of traffic** in the window.

Hence you cannot dismiss warm-up just because key utilization looks low—a small hot subset can carry most of the value. Equally, you cannot look at 320,000 hits and claim warm-up **saved 320,000 database reads** without a control group.

## 5. Preload Hits Do Not Mean Preload Created All of Them

This is a major evaluation mistake.

**Without warm-up:** the first request to `P42` misses, queries DB, and populates cache. The next 999 requests to `P42` all hit.  
**With warm-up:** all 1,000 requests to `P42` hit.

```text
Without preload, under simple assumptions:
  First request: 1 cache miss, 1 source load
  Next 999 requests: 999 cache hits

With preload:
  Warm-up: 1 source load ahead of traffic
  All 1,000 requests: 1,000 cache hits
```

Warm-up reduces **first-request latency** and can avert a concurrent burst, yet total source reads in this simple example remain **1** (merely shifting the load from request time to warm-up time). Taking all 1,000 warm hits and claiming "1,000 DB queries saved" is **over-attribution**.

### 5.1. Measure Preload Cost Alongside Benefit

Variables to track:

- `WarmOriginCalls`: source calls made by warm-up workers, including fan-out/batches and cost.
- `DemandOriginCalls`: source calls from live user requests post-warm-up.
- `OriginCallsControl`: source calls in a non-warmed control group under equivalent traffic.
- `ColdMissLatencySaved`: first-request latency reduced or moved off the request path.
- `WarmResourceCost`: CPU, DB connections, Redis network, RAM, retries, job duration.

A simple comparison:

```text
Treatment total source calls = WarmOriginCalls + DemandOriginCalls

Source load delta ≈ OriginCallsControl
                  − (WarmOriginCalls + DemandOriginCalls)
```

The delta can be **negative**: preloading many never-read entries raises total source queries, even if deploy-time request p99 improves. That is not necessarily failure if the primary goal is **reducing cold-start errors/latency** and the source handles off-peak preload easily; document the trade-off explicitly.

### 5.2. Cost per Used Key

A helpful secondary metric:

```text
Warm-load cost per used key =
    total warm-up cost (or origin calls)
    ------------------------------------
           used preloaded keys
```

In the example of 80,000 preloaded keys and 23,000 used keys, assuming one DB call per key:

```text
80,000 / 23,000 ≈ 3.48 preload DB calls / used key
```

This is not queries "saved," but shows **the cost incurred per actually useful key** under these assumptions. Batch or snapshot preloading has a different cost profile from online queries; compare real CPU/I/O/network/latency rather than call counts alone.

## 6. Measurement Windows Shape Interpretation

One entry may be useful in the first 5 minutes then expire; another only gets read at minute 40. Reports choosing a 10-minute vs. 60-minute window show different utilization rates for the exact same preload set.

### 6.1. Defining Cohort, Epoch, and Start Time

Every warm-up run should record:

```text
runId: warm-catalog-2026-12-05-a
cacheTier: Redis-L2
selectionPolicy: top-viewed-products
startAt: t0
endLoadingAt: t1
observationWindow: [t1, t1 + 30 minutes)
loadStatus: SUCCESS | FAILED | SKIPPED
valueVersion: loaded source version
entryGeneration: preload generation
estimatedWeight: bytes/weight under consistent definition
```

These are **illustrative fields**, not built-in structures created automatically by Caffeine or Redis. If warm-up takes 20 minutes and observation starts at job launch, early keys have much longer to be hit than late keys. Two reporting options:

1. **Campaign-aligned window:** observe after all critical preloads finish; good for deployment evaluation.
2. **Entry-aligned window:** give each entry an equal observation span after its own load completes; good for fairly comparing key groups.

State your choice explicitly. Never compare rates directly between campaigns with very different traffic, TTLs, or observation windows.

### 6.2. Do Not Treat "Not Used Yet" as "Never Used"

```mermaid
flowchart LR
    A[Select warm-up cohort] --> B[Load entry with runId/version]
    B --> C[Entry ready for requests]
    C --> D{Real request hits entry?}
    D -- Yes --> E[Used: count 1 unique key]
    D -- Not yet --> F{Entry still alive in window?}
    F -- Yes --> G[Unused so far; keep observing]
    F -- No --> H[Expired/evicted before use]
    E --> I[Record hit count, weight, latency]
```

A key unread for 10 minutes can still be read at minute 20 if TTL permits. Plot a **cumulative utilization curve by entry age**:

| Time After Preload | Cumulative Key Utilization (Example) |
| --- | ---: |
| 5 minutes | 11% |
| 15 minutes | 22% |
| 30 minutes | 28.75% |
| 60 minutes | 31% |

If the curve flattens past minute 30, you can shorten the window or prune keys unused beyond that point. Always account for TTL, hourly traffic curves, campaigns, and business cycles; these numbers are **examples**, not standards.

### 6.3. Handling TTL, Eviction, and Invalidation

A preloaded entry can go unused because:

- TTL was too short relative to the gap between preload and traffic.
- Eviction triggered via `maximumSize`, `maximumWeight`, or Redis `maxmemory`.
- Valid invalidation occurred because source data changed.
- A refresh or demand write replaced the preloaded entry before users read it.
- Customers genuinely did not ask for that key.

These five causes point to **different fixes**. Early eviction signals a **capacity or ordering** problem rather than bad key selection. Frequent invalidation calls for warming closer to traffic or excluding fast-changing data.

## 7. Attribution of Real Usage: Do Not Credit by Key Name Alone

Suppose warm-up preloaded `product:P42` at version `v7`, then a request loaded `v8` and replaced the key before any read hit `v7`. Counting "P42 was in the preload list and got a cache hit" **wrongly credits the v7 preload**.

Distinguish:

- **Key cohort membership:** P42 was selected.
- **Entry lineage:** did the served value actually come from preload `runId` at that version/generation?
- **Valid hit outcome:** did the entry meet freshness and permission contracts when served?

### 7.1. Embedding Metadata in Cached Values

Reference envelope structure:

```text
CachedValue {
    payload,
    sourceVersion,
    loadedAt,
    loadedBy: WARMUP | DEMAND | REFRESH,
    warmRunId: optional,
    entryGeneration,
    estimatedWeight
}
```

On a cache hit, if `loadedBy = WARMUP` and `warmRunId` matches the campaign, record **one warm hit**. The first time a real request uses an **entry generation**, mark it **unique used**.

Once overwritten, the new value no longer carries the old `warmRunId` (unless written by another warm run). This stops reports from attributing hits on newer demand-loaded entries to an old cohort.

**Trade-off:** metadata adds payload size/memory and serialization overhead. At large scale, instrument a sampled traffic slice or emit controlled sidecar measurement events instead of embedding many fields in every entry. Balance measurement precision against observability cost.

### 7.2. Do Not Manufacture Usage with Warm-Up Verification Reads

Worker checks like `GET`/`getIfPresent` after loading verify persistence, yet **must never count** toward key utilization. Likewise:

- Tag health checks and admin previews with a separate traffic type.
- Refresh-ahead workers reading entries are not user requests.
- Preloaders checking cache existence before loading are not user hits.
- SLO synthetic probes should be separated from customer traffic when evaluating real demand.

If internal job usage needs tracking, create a second clearly named and scoped metric.

### 7.3. Counting Distinct Keys Without Cardinality Explosion

Never put `cacheKey` or `userId` in Prometheus labels to count uniques: series counts can hit millions, exhausting monitoring resources and leaking data.

Counting options:

| Method | Characteristics | Limitations |
| --- | --- | --- |
| Exact set per cohort | Exact count of used keys when data is complete | Memory/storage grows linearly with keys |
| Bitmap over stable mapped IDs | Compact when IDs are dense and set size is known | Requires mapping and generation/cohort handling |
| HyperLogLog (`PFADD`/`PFCOUNT` in Redis) | Memory-efficient cardinality estimate | Approximate; requires run/tier scope and clean ID dedup |
| Sampled tracing | Low overhead at high QPS | Needs statistical extrapolation; noisy for rare keys |
| Client counters per cohort | Easy hit counting | Cannot yield **distinct keys** without a distinct structure |

To report `U_key`, count **unique entry identities** (e.g., `runId + key + entryGeneration`). If a key is preloaded twice across two campaigns, credit only the campaign whose **entry actually served**—never double-count one read to both.

## 8. Implementing Measurement with Local Caffeine

Caffeine runs inside **each JVM**. Embed cohort metadata in values and measure on **the API's actual read path**, rather than relying solely on `cache.stats()`.

### 8.1. Java Sketch Separating Warm Loads and Demand Reads

```java
record CacheEnvelope<V>(
    V value,
    long sourceVersion,
    String loadedBy,
    String warmRunId,
    long entryGeneration,
    int estimatedWeight
) {}

// Local cache example; ProductView, repository, and metrics are app-defined.
Cache<String, CacheEnvelope<ProductView>> products = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build();

void prewarm(String id, String runId) {
    ProductSnapshot snapshot = repository.loadSnapshot(id);
    if (snapshot == null) return;
    CacheEnvelope<ProductView> envelope = new CacheEnvelope<>(
        snapshot.view(), snapshot.version(), "WARMUP", runId,
        nextEntryGeneration(id), estimateWeight(snapshot.view())
    );
    products.put(id, envelope);
    warmMetrics.recordLoaded(runId, id, envelope.estimatedWeight());
}

ProductView readFromApi(String id) {
    CacheEnvelope<ProductView> cached = products.getIfPresent(id);
    if (cached != null && satisfiesReadContract(cached, id)) {
        if ("WARMUP".equals(cached.loadedBy())) {
            warmMetrics.recordUserHit(
                cached.warmRunId(), id, cached.entryGeneration()
            );
        }
        return cached.value();
    }
    // Must enforce proper loading/invalidation/version guards for misses or stale entries.
    return loadWithCoalescingAndDeadline(id);
}
```

This is a **sketch**, not a complete Java class; add imports, repository, policies, metrics, and real concurrency handling. `recordUserHit` must increment hit count and record **distinct used once per entry** via a deduplicating counter. Never treat stale entries as valid merely because `warmRunId` is present.

Concurrency note: if an entry is evicted between `getIfPresent` and measurement, the `getIfPresent` that returned a value was still a **valid hit at read time**. Pick consistent attribution rules, especially under concurrent invalidations.

### 8.2. Reading `cache.stats()` in Proper Scope

With `recordStats()`, Caffeine reports hits/misses/loads/evictions scoped to that cache instance. It **does not know which keys were preloaded** or which caller was a user. Computing warm-up utilization requires instrumentation knowing **`runId` and entry lineage**.

Never take one JVM's `cache.stats().hitRate()` as cluster-wide `U_key`. Local caches across JVMs hold different entry sets, TTLs, and cold-start states.

## 9. Measuring with Redis and Spring Cache

### 9.1. Redis L2: Successful Warm Does Not Mean User Hits Occurred

A preload worker may write:

```redis
SET catalog:product:P42 "{\"version\":8,\"loadedBy\":\"WARMUP\",\"runId\":\"run-01\",\"data\":{...}}" EX 300
TTL catalog:product:P42
```

A `SET` with TTL proves only that Redis accepted the write if acknowledged cleanly. Afterward the entry may be deleted, replaced, expired, or evicted. `TTL` shows remaining lifetime at inspection time—**not that any user ever read the entry**.

The read path must decode the value and emit metrics when **returning a valid `WARMUP` entry**. If using different serializers or Redis Hashes, adapt metadata storage accordingly. Never log sensitive payloads just to evaluate utilization.

### 9.2. Counting Distinct Used Keys with Redis HyperLogLog

Metric pseudocode (executed only after a user request hits a valid preloaded entry):

```redis
PFADD metrics:warm:run-01:redis:used-keys "catalog:product:P42"
PFCOUNT metrics:warm:run-01:redis:used-keys
```

`PFCOUNT` is an **estimate** of distinct items, not an exact count. Namespace metric keys with suitable retention; **never** embed sensitive raw user identifiers in metric keys. Across multiple campaigns or tiers, isolate by `runId` so runs do not bleed into each other.

Instrumented read hits can emit metrics asynchronously or in batches to cut overhead, noting that pipeline failures can drop events. Document sampling/reliability bounds and remember measurement is not free. In particular, adding a synchronous Redis `PFADD` round trip to **every cache hit** can hurt latency; use sampling/buffering or lower-overhead tracking.

### 9.3. Spring Cache Is an Abstraction and Does Not Report Utilization Automatically

`@Cacheable` intercepts misses per `CacheManager`. It **does not attach `warmRunId`** or define "warm hit" by default.

```java
@Cacheable(cacheNames = "catalogProducts", key = "#productId")
public ProductView getProduct(String productId) {
    return repository.loadView(productId);
}
```

To measure:

1. Identify the concrete `CacheManager`: Caffeine, Redis, or custom multi-tier.
2. Attach cohort metadata or wrap/adapt the cache to separate `WARMUP` from `DEMAND`.
3. Record metrics on **the actual hit path**, not merely counting miss-triggered method invocations.
4. Check interceptor/proxy ordering, self-invocation, and serialization across providers.

Under standard proxy mode, self-invocation inside the same bean skips `@Cacheable`, skewing instrumentation. Never use a `@Cacheable` method body to "count warm hits" since it executes only on misses.

## 10. Multi-Tier Caffeine L1 and Redis L2: Which Denominator?

Suppose 4 JVMs each have Caffeine L1 and share Redis L2:

```text
Client -> Caffeine L1 (per JVM) -> Redis L2 -> Database
```

At least three scenarios arise:

1. **Warm Redis L2:** populate shared Redis once. The first client missing L1 and hitting a preloaded L2 entry counts as a **Redis warm hit**.
2. **Warm Caffeine L1:** each JVM loads its own L1; entries and RAM scale with instance count. Warming only JVM A still leaves JVM B cold-missing.
3. **Warm both L1 and L2:** a request hitting L1 never touches L2; do not count that request as a Redis hit. L1 may hold entries copied from preloaded Redis under explicit lineage rules, provided you state **which tier is measured**.

### 10.1. Two-Tier Denominator Example

Given 1,000 requests:

```text
L1 hits 70% of total requests        -> 700 L1 hits
L1 misses                           -> 300 requests reach L2
L2 hits 80% of L1 misses            -> 240 L2 hits
Source receives                     -> 60 requests (6%)
```

An **80% L2 hit rate** uses a denominator of 300 L2 lookups, not 1,000 end-to-end requests. When reporting Redis L2 warm-hit contribution, explicitly choose and state whether the denominator is **requests reaching L2** or **total end-to-end requests**.

If a Redis warm-up shows high `U_key` while a newly scaled JVM suffers heavy L1 misses, Redis utilization came from that new JVM's traffic—proving nothing about L1 warm-up utilization on the older JVMs.

### 10.2. Do Not Naively Sum Unique Keys Across JVMs

If `P42` was preloaded into 4 Caffeine caches and read on all 4 instances:

- By **instance entries**: 4 preloaded copies existed and 4 were used.
- By **cluster-wide unique business keys**: there is only 1 ID `P42`.

Both counts are informative yet have **different denominators**. Never add 4 local unique counters and claim that sum as cluster-wide unique business keys. To estimate cluster-wide uniques, merge by valid `identifier + run` using mergeable cardinality structures.

## 11. Selecting the Preload Set to Boost Effectiveness

The preload set should reflect **read probability within the useful window, miss cost, and memory budget**, not simply "every record."

### 11.1. Prioritization Signals

| Signal | Why Helpful | Pitfall |
| --- | --- | --- |
| Recently heavily read keys | Hot keys tend to repeat | Past flash sales may no longer be hot |
| Hourly/event traffic forecasts | Preload right ahead of load peaks | Bad forecasts or job lag preload too early/late |
| Miss cost and source p99 | Expensive cold misses deserve priority | Fast-changing data loses freshness quickly |
| Resident bytes per entry | Fit more useful keys inside memory budget | Wrong byte estimates; unexpectedly huge objects |
| TTL and expected time-to-use | Preload only helps if reads arrive before expiry | TTL shorter than wait until traffic arrives |
| Update/invalidation frequency | Low-churn data keeps preloads useful longer | Prices/permissions/inventory need authoritative guarantees |
| Hot keys per tenant/region | Cuts cold misses in the exact partition served | Keys missing tenant risk cross-tenant leaks |

A sound strategy ranks by **estimated net benefit over cost** within a window:

```text
Estimated warm benefit per key ≈
    P(first request before expiry) × cold-miss penalty avoided
    − cost of preload, memory, invalidation and extra load
```

This is a directional model, not an exact formula for all caches. Estimate `P(first request before expiry)` from access logs/samples and time distributions; cold-miss penalties vary across DB, network, and request timeouts.

### 11.2. Top-N or Byte-Capped Selection

If `catalog` entries are 2 KiB and `recommendation` entries are 40 KiB, preloading top 10,000 keys of each consumes vastly different budgets. Select by **total resident weight** and priority, not key count alone.

A structured workflow:

```text
1. Reserve headroom for normal cache operations.
2. Select predicted high-read keys with adequate freshness and valid tenant scope.
3. Exclude oversized/one-hit items or rapidly mutating groups.
4. Rank by expected benefit / byte or / preload cost.
5. Stop when key/byte/time/QPS budget is reached.
6. Measure actual key utilization and warm-hit contribution.
7. Refine selection list for the next warm-up run.
```

Never let a low-reuse recommendation group **evict** high-frequency catalog keys from Redis; protect priority groups via budgets/admission or separate caches. Different Redis key prefixes **do not create separate memory quotas** inside one Redis instance.

## 12. When Should Warm-Up Stop?

Warm-up reduces first-request latency yet consumes source capacity, network, and cache eviction headroom. Define **stop conditions**:

- Key or byte budget reached.
- Remaining time before traffic peak exhausted.
- Database/Redis CPU, connection pool, or query latency crosses thresholds.
- Preload error/timeout rate exceeds threshold.
- Loaded keys are continuously invalidated/evicted, wiping out warm value.
- Marginal benefit of the next key tier drops below loading cost.

### 12.1. Rate-Limiting Warm-Up

```text
Warm-up plan -> rate limiter / batcher -> source -> cache
                      |
                      +- cap QPS
                      +- cap concurrent loaders
                      +- timeout/deadline
                      +- pause when source load rises
```

For example, allow workers at most **50 source QPS** during peak hours, ramping only when source headroom exists. Numbers are illustrative and must be tuned on real infrastructure. Preloading one million keys via individual requests requires evaluating runtime, fan-out, and I/O cost; batch/snapshot approaches may fit better when data and consistency permit.

### 12.2. Single-Flight When Warm-Up Collides with Live Requests

While a worker preloads `P42`, a real request may miss `P42` and try loading too. Coordinate warm-up and demand loads:

- Use instance-level loader coalescing where appropriate.
- Recheck cache after acquiring distributed load ownership.
- Set deadlines; never make live requests wait indefinitely on warm-up just to look tidy.
- Enforce version/invalidation checks on every publish so preload workers **never overwrite newer copies**.

**Warm-up must never outprioritize live user queries** when competing for DB connections or cache memory unless explicitly approved.

## 13. Data Correctness: Preloading Stale Data Can Be Worse Than a Cold Cache

A preloaded copy can already be stale the moment it is written:

```text
T1  Warm worker reads price P42 v7 from replica
T2  Writer commits price P42 v8 on primary
T3  API invalidates P42 in cache
T4  Warm worker finishes late, SETs P42 v7
T5  Users hit v7 from preloaded entry
```

Here key utilization goes up because users hit cache—yet **it is a wrong-version hit**. Warm-up evaluation must check freshness/consistency and never reward serving stale data.

Safeguards:

1. Read from an authoritative source or a read replica meeting minimum required version.
2. Include `sourceVersion` in envelopes; block stale snapshot writes via conditional updates or generation/fencing.
3. When invalidation occurs mid-preload, cancel stale work or recheck before publishing.
4. Count **used valid** only when the entry satisfies contract; never credit wrong responses as benefit.
5. For checkout, permissions, or fund transfers, check the authoritative source at **the decision point**—never treat warm-up as a strong-consistency guarantee.

### 13.1. TTL, Stale-While-Revalidate, and Lagging Read Sources

A finite TTL bounds policy age, yet **does not guarantee preloaded data is the latest**. A 60-second TTL does not make changes visible within 60 seconds if loaders repeatedly pull from a lagging replica or another tier keeps old copies.

When using stale-while-revalidate or refresh-ahead, separate:

- Entries loaded initially by warm-up.
- Entries subsequently refreshed from source.
- Requests served stale copies under stale policy.

Never carry an old `warmRunId` onto refreshed values and count later hits as if the initial warm-up were still serving. Track **refresh strategy** contributions with a separate cohort/metric.

## 14. Evaluating via A/B or Canary Tests

Before-and-after dashboards are easily confounded by peak hours, traffic shifts, deploys, new hot keys, TTLs, and instance counts. A stronger approach compares **with vs. without warm-up under equivalent conditions**.

### 14.1. Experiment Design

- **Treatment group:** prewarmed per the evaluated policy.
- **Control group:** not prewarmed, with identical cache config, code, capacity/TTL, and metric instrumentation.
- If splitting by **instance**, prevent a shared Redis L2 warmed by treatment from silently serving control.
- If splitting by **key/tenant**, keep key partitioning, permissions, and traffic comparable; never separate tenants by stripping tenant prefixes from keys.
- Compare **the same request types and matching intervals** across cold start, warm steady state, and peak.
- Never expose real users to freshness/correctness risks just to measure; start in safe test/canary environments.

```mermaid
flowchart TD
    A[Equivalent traffic, caches start cold] --> B[Treatment: prewarm per policy]
    A --> C[Control: no prewarm]
    B --> D[Measure first-hit, p95/p99, warm utilization]
    C --> E[Measure cold miss, p95/p99, origin calls]
    D --> F[Compare against source and memory budgets]
    E --> F
    F --> G{Freshness, latency, and cost all met?}
    G -- Yes --> H[Gradually expand warm-up]
    G -- No --> I[Shrink preload set / shift timing / rollback]
```

### 14.2. Metrics to Compare

| Metric | Treatment (Prewarm) | Control (No Prewarm) | Meaning |
| --- | --- | --- | --- |
| Cold request latency p95/p99 | Measured during cold phase | Measured in same phase | Did warm-up reduce initial tail latency? |
| Demand origin QPS | Source loads from live traffic | Source loads from live traffic | Were cold-miss bursts reduced? |
| **Total** origin QPS/calls | Demand + preload + refresh | Demand + refresh | Did total source resource usage rise? |
| Redis/Caffeine memory | By tier/instance | By tier/instance | Did unused data pressure memory? |
| Evictions & hit rate by group | Watch for cache pollution | Compare vs. control | Which groups benefited vs. suffered? |
| Freshness/stale | `servedVersion` vs `sourceVersion` | Same | Do not trade correctness for latency |
| Errors/timeouts | During peak and load tests | Same | Did warm-up overload the source? |

Where real A/B is infeasible, use trace replay or load tests with sensitive data masked, stating all assumptions explicitly. Never treat replay with already-warm caches and mocked instant source latency as full production proof.

## 15. Diagnosing Counterintuitive Results

### 15.1. Low `U_key` Yet Much Better p99

Only 10% of preloaded keys were used, yet those 10% are **hot keys** carrying most peak traffic. Warm-up can still pay off, especially when cold-missing a hot key triggers a stampede. Inspect **warm-hit contribution, peak origin QPS, and p99**, not key counts alone.

### 15.2. High `U_key` Yet Excessive Preload Cost

90% of preloaded keys were read once over an hour, yet loading ran expensive queries while uncached first reads would have been fast and harmless. High completion/key utilization alone does not prove positive ROI. Compare **total source cost, memory, and latency** against control.

### 15.3. High `U_key` Caused by Internal Verification Traffic

Workers wrote and immediately read back every key to verify—dashboards show "100% used" with zero real user reads. Filter out internal traffic and measure real production/targeted user requests.

### 15.4. Low `U_key` Because Preloading Ran Too Early

Preload finished at 8:00 with a 15-minute TTL while customers arrived at 9:00. Entries expired before being read; adjusting warm-up timing helps more than changing key-selection algorithms. Never stretch TTLs indefinitely if data has freshness limits.

### 15.5. Low `U_key` Due to Eviction, Not Low Demand

A worker loaded one million keys into Redis near `maxmemory`. Early hot keys got evicted by later writes before users arrived. Dashboards report "unused," yet the real bug is **capacity/admission/ordering**, not hot-key forecasting.

### 15.6. High `U_key` Accompanied by Rising Stale Rate

Warm-up pulled from a lagging replica, serving cache hits below the required version. High hit rates and high `U_key` never excuse correctness violations. Prioritize **valid warm utilization**.

## 16. Dashboards and Alerts to Build

| Metric | Suggested Type/Tags | Purpose |
| --- | --- | --- |
| `cache_warm_candidates_total` | `run`, `cache`, `group` | Plan scale |
| `cache_warm_loaded_unique` | `run`, `cache`, `group` | Keys preloaded successfully |
| `cache_warm_failed_total` | `run`, `outcome` | Load errors, never mixed into utilization |
| `cache_warm_used_unique` | `run`, `tier`, `group` | Preloaded keys/entries hit `>= 1` time by requests |
| `cache_warm_loaded_weight` | `run`, `tier`, `group` | Total weight of preloaded entries |
| `cache_warm_used_weight` | `run`, `tier`, `group` | Total weight of used preloaded entries |
| `cache_warm_served_hits_total` | `run`, `tier`, `group` | Valid hits from preloaded entries |
| `cache_warm_invalidated_before_use_total` | `run`, `reason` | Explain why entries went unused |
| `cache_warm_duration_seconds` | `run`/`group` | Did job finish before peak? |
| `cache_warm_origin_calls_total` | `run`, `source` | Preload source cost |
| `origin_requests_total` and `source_latency` | `endpoint`/`source` | Verify actual source load |
| `cache_hit/miss`, `evictions` | `tier`/`cache`/`group` | Side effects outside the cohort |
| `api_latency_p95/p99` and `stale_response_rate` | `endpoint`/`group` | End outcome and correctness |

Here `run` is a bounded campaign ID, **never an arbitrary per-request ID**. Avoid raw cache keys, user IDs, or unbounded tenants in Prometheus labels. If unique counts use HLL/sampling, label/document them as **estimates**, not exact counts.

### 16.1. When to Alert?

Learn thresholds from baselines rather than assuming universal constants:

- Abnormally low completion before deploy traffic shifts.
- Sharp drop in key utilization after key-selection policy changes.
- Rising `ExpiredBeforeUse` or `EvictedBeforeUse`, especially in critical groups.
- Origin QPS and p99 spiking while warm-up runs.
- Memory/GC or Redis evictions rising and slowing unrelated requests.
- Stale rate or version regressions rising despite high warm hits.

Plot **utilization over time since preload** alongside **hit/miss, source load, memory, and freshness**. Isolated metrics rarely reveal root causes.

## 17. Practice Lab: Evaluating Warm-Up Across Three Strategies

### 17.1. Context

A catalog API covers 200,000 products under skewed traffic: a few hot keys and a long tail of rare keys. Redis allocates a fixed budget for catalog; if using Caffeine L1, run at least two instances to test per-JVM behavior. Evaluate three strategies in a test environment with identical data/traffic:

1. **Full warm-up:** try preloading all 200,000 keys.
2. **Top-N warm-up:** preload the 20,000 keys predicted hottest.
3. **Adaptive warm-up:** preload by estimated benefit per byte, with stop conditions when memory/DB latency cross budget.

Hold TTL, cache keys, version guards, and evaluation windows consistent. Never declare a winner from unmeasured assumptions.

### 17.2. Steps

1. Define `runId`, candidate set, unique key count, estimated sizes, and `W = 30 minutes` after preload ends.
2. Reset only the **test namespace**—never flush production caches. Replay identical traffic covering cold, warm, and peak phases.
3. Run warm-up with QPS/concurrency caps and record `loadedUnique`, `loadedWeight`, `originCalls`, `duration`, and `loadFailures`.
4. While serving requests, record `warmServedHits` and unique used entries. **Exclude** validation GETs and health checks.
5. Run a **no-preload** control with identical cache settings, measuring first-request latency and origin calls.
6. Count entries expired, evicted, or invalidated before first use.
7. Compare `U_key`, `U_byte`, warm-hit contribution, total origin calls, p95/p99, and stale rate.
8. Trigger a concurrent burst on a hot key right after TTL expiry; verify single-flight/bulkheads work independently of warm-up strategy.
9. Scale out a JVM or clear L1; compare per-instance vs. Redis L2 counters without double-counting unique keys.
10. Update a DB version mid-preload; verify workers do not regress cache and requests never serve wrong data.

### 17.3. Result Table Template

| Strategy | Keys Loaded | Keys Used (30 min) | `U_key` | Total Origin Calls | Cold-Phase p99 | Freshness Met? |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Full warm-up | 200,000 | 25,000 | 12.5% | Measure | Measure | Verify |
| Top-N | 20,000 | 15,000 | 75% | Measure | Measure | Verify |
| Adaptive | 30,000 | 19,500 | 65% | Measure | Measure | Verify |

Key counts are **illustrative hypotheses** excluding byte utilization, so no strategy is declared optimal upfront. Top-N may show high `U_key` yet miss very expensive keys; adaptive may use more RAM while cutting p99 further. Choose against **all acceptance criteria**.

### 17.4. Suggested Acceptance Criteria

- Completion meets target before critical traffic starts.
- Key and byte utilization measured cleanly by cohort, tier, and window without conflating with hit rate.
- Measurable improvement in cold-phase p95/p99 or lower origin bursts vs. control.
- Total source load and memory/evictions remain within approved budgets.
- Zero wrong-version, wrong-tenant, or freshness-violating responses.
- No stampedes or connection pool exhaustion when warm-up overlaps live users.
- Runtime caps, rate limits, stop conditions, and rollback paths verified.

## 18. Common Mistakes

**Mistake 1: "Loaded 100,000 keys means 100,000 useful keys."** Count keys actually hit by requests within the window, not just completion.

**Mistake 2: "Warm-up utilization is the same as cache hit rate."** `U_key` uses **successfully preloaded keys** as its denominator; hit rate uses lookup count. They are not interchangeable.

**Mistake 3: "320,000 warm hits means 320,000 DB queries avoided."** Without prewarming, requests after the first miss would still hit once demand-populated. Compare against a control group and include warm-load cost.

**Mistake 4: "Every hit after the campaign came from preload."** An entry may have been invalidated or replaced by a demand load. Track entry lineage/epoch, not key name alone.

**Mistake 5: "Reading keys to verify preload counts as used."** Internal probes are not user demand; separate traffic types.

**Mistake 6: "High `U_key` means efficient RAM usage."** Entry sizes vary; measure byte-weighted utilization and provider memory.

**Mistake 7: "Low `U_key` always means bad key selection."** Pre-traffic TTL expiry, eviction, or early invalidation also leave preloaded entries unused.

**Mistake 8: "Warming Redis warms every Caffeine L1 automatically."** JVMs own separate local caches with independent misses/hits; an L1 user hit is not a Redis hit.

**Mistake 9: "Faster warm-up is always better."** Excessive load rates overwhelm sources, trigger evictions, and spike tail latency; enforce rate limits, headroom, and stop conditions.

**Mistake 10: "Loading from a lagging replica is still a success."** Stale versions can overwrite after invalidation and serve wrong values; measure valid utilization and enforce version guards.

**Mistake 11: "Adding unique keys across four JVMs gives cluster-wide uniques."** One business key can exist on multiple instances; define scope before aggregating.

**Mistake 12: "Just put each key in a metric label to count distincts."** High cardinality overloads monitoring; use aggregation, HLL, bitmaps, or bounded sampling.

## 19. Self-Check Questions

**Q1.** A campaign plans to preload 100,000 keys, loads 80,000 successfully, and 20,000 of those are read by real requests. What are completion rate and key utilization?

*Hint:* Completion = 80,000/100,000 = 80%; `U_key` = 20,000/80,000 = 25%.

**Q2.** How can 28.75% key utilization coexist with 26.67% warm-hit contribution and 18.82% byte utilization?

*Hint:* Three different denominators and units: unique keys, requests, and byte weight. Large entries can go lightly used while small hot keys receive many hits.

**Q3.** A key was preloaded at v7, yet subsequent requests hit v8 written by a demand loader. Should those hits count toward v7's `warmServedHits`?

*Hint:* No; track entry lineage/generation separately.

**Q4.** Why can warm hits not be equated directly to DB queries avoided?

*Hint:* Without prewarming, after the first miss the cache fills itself and later requests hit; a control/counterfactual is required.

**Q5.** Cache warm-up finishes an hour early while TTL is 10 minutes and users have not arrived yet. What does low `U_key` indicate about timing?

*Hint:* Preloaded too early; entries expired before use. Adjust schedule rather than blindly extending TTL.

**Q6.** Redis L2 was preloaded while Caffeine L1 across 4 JVMs remained cold. Does a user hitting L1 on JVM A count as a Redis warm hit?

*Hint:* No; an L1 hit never hits Redis. Scope every metric by tier.

**Q7.** A warm-up loads many large recommendation keys: `U_key` is 50%, yet `U_byte` is 10%. What can you infer?

*Hint:* Many bytes sit in unused entries; inspect size distributions and select keys by byte/cost rather than count alone.

**Q8.** Why track `expired/evicted before use` separately instead of just looking at low `U_key`?

*Hint:* To separate keys with zero real demand from keys in demand that TTL or capacity dropped before traffic arrived.

**Q9.** A preload worker pushes 500 QPS into a DB nearing saturation. Which metrics and controls should take priority?

*Hint:* Rate/concurrency limits, DB latency/connection pool and API p99 monitoring, and stop conditions—never maximize preload count at all costs.

**Q10.** How do you count **distinct used keys** without creating a Prometheus label per key?

*Hint:* Use a bounded distinct set, mapped bitmap, or HyperLogLog scoped by run/tier, documenting error/overhead bounds.

**Q11.** After warm-up, p99 drops while total origin calls increase. Is this necessarily a failure?

*Hint:* Not necessarily. If the goal is reducing cold-start latency and the source has headroom, this can be an acceptable trade-off judged against defined SLOs and costs.

**Q12.** A user hits a preloaded entry whose `sourceVersion` is stale and violates contract. Should it count toward valid utilization?

*Hint:* No. Only hits satisfying freshness, tenant scope, and correctness represent genuine benefit.

## Key Takeaways

**Preloaded data utilization rate** shows how much of your cache warm-up actually gets used. Measure at least **key utilization** (unique used preloaded entries / successfully preloaded entries), **byte-weighted utilization** (used preloaded weight / total preloaded weight), and **warm-hit contribution** (requests served by preloaded entries / eligible requests), with **clear cohort, tier, window, and attribution rules**.

In **DATA_CACHING**, warm-up succeeds only when **end-to-end latency, origin QPS, p95/p99, freshness, correctness, and capacity** all stay within budget. Never confuse hits with avoided source queries; include preload cost, compare against a control group, exclude internal probes, and avoid crediting hits on overwritten entries. With Caffeine, Redis, and Spring Cache, instrument the actual read path per instance and tier; select preload sets by real demand, size, TTL, and miss cost, and tune from measurements rather than preloading blindly.
