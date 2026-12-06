# Calculating Hit Rate, Miss Rate, and Source-Access Avoidance Rate

> **Chapter:** Performance and Cost  
> **Module:** `DATA_CACHING`

## 1. Three Metrics That Sound Similar but Answer Three Different Questions

A product API uses **Caffeine L1** on each JVM and shared **Redis L2**. When a cache hit occurs, the API responds quickly; when a cache miss occurs, the application reads the database or calls a source service. A dashboard reports a 90% Redis hit rate, yet the database is still overloaded. Is the cache configuration working well?

You cannot conclude that yet. A **90% Redis hit rate** only states that 90% of **lookups actually sent to Redis and within the counter's scope** hit. It does not reveal how many requests hit directly in Caffeine, how many requests bypassed the cache, how many source reads were triggered by refreshes, or how many retries came from loaders.

In the **Performance and Cost** chapter, we need to distinguish:

1. **Cache hit rate:** among **cache lookups**, how many found a usable entry?
2. **Cache miss rate:** among those lookups, how many failed to find a usable entry?
3. **Source-access avoidance rate:** how many **origin calls** or how many **requests requiring the source** did the system avoid, according to a clearly stated definition and denominator?

The three metrics are related, but **they cannot always be added or subtracted directly from one another**. A cache miss may wait on another loader via single-flight; a cache hit may return invalid stale data; and refresh-ahead may call the database **even though the request just hit the cache**.

In the **DATA_CACHING** module, the goal is to reduce latency and source load while controlling correctness, freshness, and capacity. This lesson establishes the appropriate calculations and measurements for cache keys, TTL, eviction, invalidation, cache stampede prevention, distributed caching, Caffeine, Redis, and Spring Cache.

### Learning Objectives

After this lesson, you can:

- Define a **lookup**, a **hit**, a **miss**, a **source call**, and the measurement scope.
- Calculate hit/miss rates with a consistent denominator, including multi-tier L1/L2 caches.
- Distinguish the **rate of requests served without the source** from the **origin-call reduction rate relative to a baseline**.
- Properly account for the impact of bypasses, negative caching, single-flight, refreshes, retries, and fan-out.
- Derive **estimated average** source load and latency, without incorrectly inferring p95/p99 from averages.
- Collect metrics from Caffeine, Redis, and Spring Cache without mixing counters of different scopes.
- Design verifiable tests, dashboards, alerts, and cost reports.

## 2. Which Events Should Be Counted Before Calculating Rates?

Suppose a request `GET /products/P42` arrives at the application. It can go through several steps:

```mermaid
flowchart TD
    A[Product read request] --> B{Eligible to use cache?}
    B -- No --> C[Policy bypass]
    C --> D[(Authoritative source)]
    B -- Yes --> E{Valid Caffeine L1 hit?}
    E -- Yes --> F[Return L1]
    E -- No --> G{Valid Redis L2 hit?}
    G -- Yes --> H[Return L2 and optionally populate L1]
    G -- No --> I[Loader / single-flight]
    I --> J[(Authoritative source)]
    J --> K[Populate cache and return result]
```

### 2.1. Observability Glossary

| Term | Counting Unit | Meaning |
| --- | --- | --- |
| Request | A business request to the API | Not synonymous with a single Redis GET |
| Cache-eligible request | Request allowed to use cache per contract | Useful denominator for end-to-end metrics |
| Cache lookup | One check against a tier/cache | One request can generate multiple lookups |
| Cache hit | Lookup returning an entry **valid under the measurement policy** | Can include LIVE or negative hits if clearly defined |
| Cache miss | Lookup with no usable entry | Can be caused by unpopulated key, TTL, eviction, invalidation, or old version |
| Cache bypass | Read path designed to skip the cache | Should not be silently counted as a miss |
| Cache error | Provider timeout/error, no cache result received | Needs a separate metric; do not default to counting as a miss |
| Loader invocation | A data-loading job launched | Single-flight may coalesce multiple requests into one loader |
| Origin call | One actual call to the defined source database/API | One loader may make multiple origin calls or none |
| Warm/refresh call | Source call triggered by background preload/refresh | Can occur unattached to a user request |

**Important:** a Redis `GET` used solely to check a lock or metric is not a product result lookup. You must define the **measurement scope** before reading the server-wide Redis `keyspace_hits` number.

### 2.2. What Counts as a "Valid" Hit?

A Redis `GET product:P42` returning a non-empty string is a **technical hit** in Redis. However, the application might have to discard the result if:

- The cache key lacks tenant, locale, or permission scope, and the value does not fit the request.
- The entry has exceeded its **hard stale limit** or has not reached `minVersion`.
- The data was deleted at the source, while the cache still holds an old value.
- The value fails to decode or does not satisfy a new schema.

Therefore, measure **raw/provider hits** and **valid/application hits** separately. Only count valid hits as successful serves when the business contract requires freshness and correctness.

## 3. Hit Rate and Miss Rate Formulas

Within **the same cache/tier, the same lookup type, and the same time window**, let:

- `H`: number of hit lookups.
- `M`: number of miss lookups.
- `N = H + M`: number of lookups classified as **hit or miss**.

```text
Hit rate (%)  = H / (H + M) × 100
Miss rate (%) = M / (H + M) × 100
              = 100% − Hit rate
```

For example, the product Redis cache records `H = 8,400` and `M = 1,600` across 10,000 valid lookups:

```text
Hit rate  = 8,400 / 10,000 × 100 = 84%
Miss rate = 1,600 / 10,000 × 100 = 16%
```

The two rates sum to exactly 100% **only when all lookups in the denominator are classified into strictly those two hit/miss groups, without mixing in errors/bypasses and without double counting**.

### 3.1. Avoid Division by Zero

If `H + M = 0` in a window, **the rate is undefined**. Do not report "hit rate = 100%" just because there were no misses, nor default to reporting 0% and treating it as a degradation. Display `N/A` along with the lookup count, or omit the data point according to the dashboard's agreed convention.

### 3.2. Denominators Always Accompany Time Windows and Scope

A proper report should state:

```text
cache=products
tier=L2-Redis
scope=all product lookups actually reaching L2
window=2026-12-05 09:00–09:05 (operational time zone)
hits=8,400, misses=1,600, errors=12 (errors reported separately)
hit_rate=84% over 10,000 classified hit/miss lookups
```

Do not divide hits from the last 5 minutes by total lookups for the entire day. Do not divide cache hits for the entire Redis server by requests for only the product endpoint.

### 3.3. Miss Types to Classify

| Miss Type | Cause | Investigation Action |
| --- | --- | --- |
| Cold miss | Key not yet loaded after restart/scale-out | Selective warm-up, single-flight |
| Expiration miss | Entry TTL expired | TTL, refresh-ahead, freshness |
| Eviction miss | Entry evicted due to capacity | Working set, `maximumWeight`, Redis `maxmemory` |
| Invalidation miss | Key deleted due to source update | Load coordination, burst, version guard |
| Key-design miss | Cache key has excessive cardinality/wrong normalization | Tenant, locale, query parameters, reusability |
| Negative miss | Key does not exist in source and has no negative entry yet | Negative caching, Bloom filter when appropriate |
| Provider failure | Cache timeout/unavailable | **Separate error metric** and bounded fallback path |

Do not conclude from a high miss rate that adding memory is always the answer. If most queries are one-hit keys, a larger cache may not improve things much.

## 4. Hits and Misses Across Multiple Tiers Do Not Share the Same Denominator

Suppose 10,000 requests **are all cache-eligible**, with no bypasses and no errors; every request checks Caffeine L1 first and then Redis L2 if L1 misses.

| Tier | Lookups Reaching Tier | Hits | Misses | Tier-Specific Hit Rate |
| --- | ---: | ---: | ---: | ---: |
| Caffeine L1 | 10,000 | 6,000 | 4,000 | 60% |
| Redis L2 | 4,000 | 2,800 | 1,200 | 70% |
| Source, without coalescing/refresh/retry | 1,200 L2 misses | — | — | — |

**Redis L2 hit rate = 2,800 / 4,000 = 70%**, not 2,800 / 10,000 = 28%.

### 4.1. Overall Hit Rate of a Two-Tier Read Path

Because a request only reaches L2 when L1 misses:

```text
h1 = H1 / N1
h2 = H2 / N2  (where N2 = M1)

End-to-end hits = H1 + H2 = 6,000 + 2,800 = 8,800
Misses at both tiers = M2 = 1,200

Effective hit rate = (H1 + H2) / N1
                   = 8,800 / 10,000 = 88%

End-to-end miss rate = M2 / N1
                     = 1,200 / 10,000 = 12%
```

In a sequential L1-then-L2 lookup model with no bypasses/errors:

```text
Effective hit rate = h1 + (1 − h1) × h2
                   = 0.60 + (1 − 0.60) × 0.70
                   = 0.88

End-to-end miss rate = (1 − h1) × (1 − h2)
                     = 0.40 × 0.30
                     = 0.12
```

### 4.2. Do Not Add Percentages Across Two Tiers

`60% + 70% = 130%` **is not a system-wide hit rate**. The two percentages have different denominators: the 70% at L2 is calculated only over the 4,000 requests that missed L1.

Conversely, `60% + 28% = 88%` can be added **in this specific example** because both 60% and 28% have been normalized to the **initial 10,000 requests**, and a single request cannot simultaneously hit both tiers in this sequential flow. Name the metrics clearly: `l1_hits_per_request` and `l2_hits_per_request`; do not call 28% the `L2 hit rate`.

### 4.3. Other Cache Layers Further Complicate the Denominator

CDNs, HTTP client caches, gateway caches, Caffeine L1, and Redis L2 may all participate. A request that never reaches the backend due to a CDN hit **will not appear** in application request counters. When stating a "system-wide" hit rate, you must define the **entry point**: end-user requests at the edge or backend requests after the CDN.

If there are fallbacks, multi-gets, batches, parallel reads, or not all requests follow the same path, do not mechanically apply the L1/L2 formula above; you must **count according to the actual read paths**.

## 5. How Should "Source-Access Avoidance Rate" Be Defined?

This is the most easily misunderstood part.

There are at least **two useful but different metrics**:

### 5.1. Rate of Requests Served Without Calling the Source — Request Path

If a request is served by a valid cache hit, it can be classified as a **source-free response** on its own request path.

In a model where **one request → at most one source read, no background work, no bypass, and no coalescing**, we have:

```text
Source-free response rate =
    requests returned from valid cache without reading the source
    -------------------------------------------------------------- × 100
                   total cache-eligible requests
```

In the L1/L2 example from Section 4, 8,800 requests are returned directly from cache:

```text
Source-free response rate = 8,800 / 10,000 = 88%
```

This is a **serving rate**, not a guaranteed measurement that the system saved 8,800 DB calls. A hit request can still trigger a background refresh, or without a cache, the source might handle requests differently via batching or conditional queries.

If a request **waits for an in-flight loader's result** via single-flight, it does not initiate a separate source read itself, yet the response still **depends** on the leader's source call. For a strict `source-free response` metric meaning "returned from an already available cached copy", **do not add followers waiting on a loader into hits**. Measure follower/coalesced counts separately.

### 5.2. Origin-Call Reduction Rate vs. Baseline — Infrastructure Cost

When you want to know **how many operations the cache eliminated at the source database/API**, you must have a reliable baseline:

```text
Origin-call avoidance rate (%) =
    (BaselineOriginCalls − ActualOriginCalls)
    ----------------------------------------- × 100
               BaselineOriginCalls

ActualOriginCalls =
    all origin calls within the measurement scope and window
    (demand loads + refresh + warm-up + retries + bypass, ...)
```

This is the **reduction rate in origin call count relative to a clearly defined baseline**, which does not automatically equal the cache hit rate. If `BaselineOriginCalls = 0`, the rate is undefined. If actual exceeds baseline, avoidance is **negative**—meaning caching/refreshing increased origin calls compared to the control.

A baseline can be:

- **Experimental control:** a group without cache having equivalent traffic and source-calling logic.
- **Simple counterfactual:** for 10,000 requests, assuming that without cache each request calls the source once, with no differing batching, filtering, or retries.
- **Trace replay:** replaying the workload on a non-cached path with explicitly documented error margins.

Only use the formula when **the unit of origin call is equivalent**. One batched DB query for 100 keys is not equivalent in CPU/I/O to 100 individual HTTP calls. To compute **cost**, you also need query time, CPU, bytes, connection occupancy, resource pricing, and execution timing.

### 5.3. Do Not Equate "Miss Rate = Source Access Rate" in Every Architecture

Hit/miss measures **lookups**; origin calls measure **actual work sent to the source**. They diverge in cases where:

- Multiple requests missing the **same key** are coalesced by single-flight into one loader.
- One cache miss calls **multiple downstream services** (fan-out).
- A failed load **retries**.
- Refresh-ahead or prewarming calls the source **without a request miss**.
- Requests **bypass** the cache for business logic, permission, or consistency reasons.
- A negative hit returns `NOT_FOUND` without reading the source.
- A cache miss returns an error because a circuit breaker is open, **calling no source yet failing to serve successfully**.

Therefore, name metrics clearly: `cache_hit_rate`, `cache_miss_rate`, `source_free_response_rate`, `origin_call_avoidance_vs_baseline`. Never use a generic dashboard label like "offload %" without explaining the denominator and scope.

## 6. Complete Example: 88% Hit Rate but 94.7% Origin-Call Avoidance

Reusing the 10,000 requests from Section 4. Both cache tiers missed on **1,200 requests**.

Assume:

- Thanks to single-flight and requests sharing work, the **1,200 cache-miss requests** are served via **400 actual origin calls** (including leaders; followers just wait).
- Background refreshes generate an additional **100 origin calls** in the same window.
- Retries due to source errors generate an additional **30 origin calls**.
- There are no bypasses or warm-ups in the window, and no extra fan-out.
- The baseline assumes **10,000 origin calls** if all 10,000 requests read the source once.

```text
L1 hits:                        6,000
L2 hits:                        2,800
L1 + L2 hits:                   8,800
Misses at both tiers:           1,200

Effective cache hit rate:       8,800 / 10,000 = 88.0%
Effective cache miss rate:      1,200 / 10,000 = 12.0%
Source-free response rate:      8,800 / 10,000 = 88.0%

Actual origin calls:            400 + 100 + 30 = 530
Origin-call avoidance:          (10,000 − 530) / 10,000
                               = 94.7%
```

There is no contradiction when **88% differs from 94.7%**:

- 88% of requests are served from pre-existing cache entries.
- Because **miss requests are coalesced**, 1,200 cache misses do not require 1,200 origin calls.
- Refreshes and retries **add** origin calls to the actual total.
- 94.7% depends entirely on the baseline assumption of **one request = one source call**.

**Important:** the 800 followers are not counted as cache hits. They may have to wait on the 400 in-flight origin loads, so p95/p99 can still be high. Single-flight reduces **source load**, not necessarily turning waiting requests into fast requests.

### 6.1. Converting to QPS Using the Same Window

If all 10,000 requests occur over **10 seconds** at a relatively steady rate:

```text
Request RPS                = 10,000 / 10 = 1,000 RPS
Demand-miss request RPS    = 1,200 / 10  = 120 RPS
Actual origin QPS          = 530 / 10    = 53 QPS
Baseline origin QPS        = 10,000 / 10 = 1,000 QPS
```

Do not conclude the source only needs to handle a maximum of 53 QPS, because that is a **10-second average**. In the first 200 ms after a hot key's TTL expires, origin load can spike; you must measure short-term QPS, concurrent calls, and connection pools.

### 6.2. What If There Is No Single-Flight?

Suppose the same traffic and cache hits, but all **1,200 misses** call the source independently; refreshes and retries remain as above:

```text
Actual calls = 1,200 + 100 + 30 = 1,330
Avoidance    = (10,000 − 1,330) / 10,000 = 86.7%
```

**The cache hit rate is still 88%**, yet origin-call avoidance drops from 94.7% to 86.7% because the loader coordination mechanism changed. This illustrates why hit/miss metrics alone do not fully evaluate operational effectiveness.

## 7. Bypasses, Cache Errors, and Not-Found Results

### 7.1. Bypasses Need a Separate Denominator

Suppose 12,000 requests hit an endpoint, of which:

- 10,000 requests are eligible for cache lookup.
- 2,000 requests must **bypass the cache** because they require stronger data consistency.

Out of the 10,000 cache-checked requests, 8,800 hit.

```text
Eligible cache hit rate = 8,800 / 10,000 = 88%

Percentage of total requests served directly by cache
    = 8,800 / 12,000 ≈ 73.33%
```

Both rates are accurate under **two different denominators**. If a dashboard displays only 88%, readers might assume all 12,000 requests are served with that efficiency. If the goal is reducing source load for the **entire endpoint**, bypasses must be added to actual origin calls.

### 7.2. A Cache Timeout Is Not a Normal Miss

For example, Redis does not respond within 50 ms. After timing out, the service decides to read the DB:

- From Redis's perspective, this is an **error/timeout**, not a miss caused by an absent key.
- From the user's perspective, the request may incur an extra 50 ms plus an origin call.
- Mixing all errors into misses inflates the cache miss rate while masking **cache availability incidents**.

Track separately: `lookup_hit`, `lookup_miss`, `lookup_error`, `bypass`, `origin_fallback_after_error`. For sensitive endpoints, if the source cannot be reached reliably, the system may have to reject requests rather than serve stale data.

### 7.3. Negative Caching: A Hit Can Still Be a 404

Suppose `product:P99` does not exist. The first read queries the DB, confirms 404, and stores `NOT_FOUND` with a short TTL. Subsequent reads hit the negative entry and return 404 **without querying the DB**.

A negative cache hit can be a **valid hit in terms of avoiding source load**, even though it is not an HTTP 200.

However, you must:

- Distinguish `negative_hit` from `positive_hit`.
- Never cache timeouts/5xx errors as `NOT_FOUND`.
- Invalidate the negative entry when a new object is created according to the freshness contract.
- Distinguish a versioned tombstone of a deleted object from ordinary negative caching.
- Never count an HTTP 404 produced by an **out-of-sync Bloom filter** as a correctness-compliant source-avoidance win.

### 7.4. Should Stale Data Be Counted as a Hit?

If the cache returns `v7` while the source is at `v8`:

- Redis `GET` may still record a raw hit.
- The application can record `stale_hit_served` if returning it is allowed under a stale-while-revalidate policy.
- If `v7` is **invalid** under freshness/consistency requirements, do not count it as a **valid hit**.

The goal is not maximizing hit rate at any cost. A high hit rate with wrong checkout prices, inventory counts, or access permissions is a failure.

## 8. Refreshes, Prewarming, and Write-Through Can Skew Estimates

### 8.1. Refresh-Ahead: Request Hits, Yet the Source Is Still Read

Suppose an entry is still usable in cache. A hit request immediately returns `v7` while the system triggers a background refresh to fetch `v8`. Counting works as follows:

```text
User cache lookup:   1 hit
User demand origin:  0 call
Background refresh:  1 origin call
```

Calculating avoidance solely from the miss ratio will **miss** the cost of refreshes. Conversely, when evaluating user request latency, returning the hit before the refresh completes can still be beneficial, provided the staleness meets the contract.

### 8.2. Prewarming: Shifts Timing, Does Not Automatically Eliminate Queries

Before peak hours, a warm-up job might read 50,000 products to populate the cache. During peak hours, hit rate improves and demand origin QPS drops. However, to calculate **total source cost**, you must include the 50,000 warm-up reads (or the corresponding batched query cost).

Track explicitly:

```text
OriginCallsTotal =
    DemandLoads + RefreshLoads + WarmupLoads
    + RetryCalls + BypassCalls + other causes
```

When aggregating, each origin call should carry **one primary cause label** to avoid double counting; secondary attributes can be used for parent/child tracing.

### 8.3. Write-Through / Write-Behind Must Measure Reads and Writes Separately

If a caching strategy writes to the source synchronously on updates or flushes records in the background, those source writes should not be mistakenly added to **read origin calls** when computing **read-source** avoidance. Conversely, when estimating total source service load/cost, write traffic must be clearly accounted for in its own group.

A dashboard should include:

```text
origin_read_calls_total
origin_write_calls_total
origin_read_latency
origin_write_latency
```

Do not lump every source operation into a single "miss cost".

## 9. Fan-Out, Batching, and Retries Break "One Miss = One DB Call"

### 9.1. Fan-Out

One cache miss for `GET /product-detail/P42` might:

1. Read the product from PostgreSQL.
2. Call the pricing service.
3. Call the inventory service.

One **cache miss request** generates **three downstream calls**. With 100 misses, you cannot conclude the source only receives 100 calls. Measure per dependency or agree on an appropriate **logical origin operation** unit.

```text
Origin calls from demand misses
    = Σ (actual source calls triggered by each miss)
```

With an average fan-out of `f` calls per miss and no coalescing/retries:

```text
Origin-call RPS ≈ Miss-request RPS × f
```

If `f = 3` and there are 120 miss requests/sec, the system can generate roughly **360 downstream calls/sec** across three sources, even though the miss rate is only 12% of 1,000 requests/sec.

### 9.2. Batching

A loader using `SELECT ... WHERE id IN (...)` to fetch **100 keys** in a single query will produce:

- 100 key misses (under the key-lookup definition).
- 1 origin query (under the **query count** definition).
- I/O cost, returned bytes, and processing time that can differ from a single-key query.

When optimizing DB cost, in addition to query count, measure **row count, transferred bytes, DB CPU, and latency**; do not claim 99% cost avoidance merely because 100 keys were combined into one query.

### 9.3. Retries

A miss triggers one loader, but the DB/API request times out and retries twice:

```text
Cache misses:         1
Loader attempts:      1
Origin HTTP attempts: 3
```

If a cache error also triggers retries across multiple JVMs, origin load can surge. You need an overall deadline, backoff, jitter, a circuit breaker, and limits on concurrent loaders. Counters `loader_invocations` and `origin_calls_total` must be measured independently.

## 10. Relating to Latency: High Hit Rate Does Not Mean Low p99

A simple model across request groups:

| Path | Request Share | Assumed Latency |
| --- | ---: | ---: |
| Caffeine L1 hit | 60% | 2 ms |
| Redis L2 hit | 28% | 8 ms |
| Miss both, read source | 12% | 120 ms |

Assuming the values above represent the **conditional mean latency** of each path and ignoring other variance:

```text
E[Latency] ≈ 0.60 × 2 + 0.28 × 8 + 0.12 × 120
           = 1.20 + 2.24 + 14.40
           = 17.84 ms
```

This is a **weighted mean**, **not p95 or p99**. Because 12% of requests hit the source, p99 will likely sit within the miss group; if the DB suffers a stampede, tail latency worsens further.

In the single-flight example, multiple followers wait on one source read; origin calls drop, yet follower latency can still approach or exceed load duration. **You must measure end-to-end p95/p99 across all requests**, rather than substituting a mean calculation or looking only at hit rate.

### 10.1. Three Questions When Changing TTL

Reducing TTL usually increases the likelihood of fresher data, but can increase misses:

- **Hit/miss:** do more requests require reloading?
- **Origin avoidance:** does it create extra DB calls, synchronized TTL-expiration bursts, and off-hours refreshes?
- **Correctness/freshness:** does the rate of serving stale copies drop; is the data SLO upheld?

Never increase TTL just to meet a hit-rate KPI if the business requires fresher data.

### 10.2. Hit Rate Does Not Fully Reflect Capacity

A cache with a 95% hit rate whose memory is 80% occupied by rarely used entries can create memory pressure. Monitor:

- `maximumSize`/`maximumWeight` and evictions in Caffeine.
- `used_memory`/RSS, `maxmemory`, and eviction policy in Redis.
- Entry size, working set, and number of one-hit-wonder keys.
- Hit/miss by data group/tenant with bounded label cardinality.

Distributed caches must be inspected **per shard**, not only cluster-wide; a hot shard can run out of memory while other shards still have plenty of headroom.

## 11. Caffeine: Measuring Actual Hits/Misses Inside One JVM

Caffeine supports recording statistics via `recordStats()`. Java example:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;

public final class ProductCache {
    private final LoadingCache<String, ProductView> cache;

    public ProductCache(ProductRepository repository) {
        this.cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(2))
            .recordStats()
            .build(repository::loadProduct);
    }

    public ProductView read(String id) {
        return cache.get(id);
    }

    public CacheStats stats() {
        return cache.stats();
    }
}
```

`ProductView` and `ProductRepository` are application-defined types. The code only illustrates the lookup flow; the repository requires timeouts, error handling, versioning, and negative results per contract.

A stats snapshot can provide `hitCount()`, `missCount()`, `loadSuccessCount()`, `loadFailureCount()`, `totalLoadTime()`, and `evictionCount()` depending on the implementation/version in use.

```java
CacheStats s = productCache.stats();
long hits = s.hitCount();
long misses = s.missCount();
double hitRate = (hits + misses) == 0
    ? Double.NaN
    : (double) hits / (hits + misses);
```

### 11.1. Limitations of Local Stats

- Numbers belong to the **cache instance in the current JVM**, not automatically a cluster total.
- Hit/miss metrics provided by Caffeine reflect only operations going through that cache/provider API; bypassed operations do not appear.
- `loadSuccessCount` is the number of completed loader runs according to provider stats, **not necessarily the actual count of origin SQL/API calls**, especially when the repository fans out, batches, or retries.
- Caffeine `LoadingCache.get` can coalesce concurrent misses for the same key within one cache instance, whereas another JVM still runs its own loader.
- Computing rates from **two snapshots taken at different times** can yield anomalous numbers; export monotonic counters and compute rate/increase over the same window.

### 11.2. CacheStats Does Not Measure Freshness

A Caffeine hit can hold a copy that is no longer accurate after a database commit; `expireAfterWrite` does not automatically fetch updates. To obtain a **valid hit rate**, the application must instrument version/freshness on the read path and use proper invalidation/refresh mechanisms.

## 12. Redis: Understanding `keyspace_hits` and `keyspace_misses`

In an authorized Redis environment, inspect:

```redis
INFO stats
INFO keyspace
INFO memory
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Redis provides statistics such as `keyspace_hits` and `keyspace_misses`. They are useful for observing key lookup behavior on the **queried Redis server/instance**, subject to limitations:

1. They are counters of **Redis key lookup operations under server semantics**, not endpoint-specific `GET /products` request counters.
2. They may span multiple command types, caches, and namespaces served by the same instance.
3. They do not see requests that hit directly in Caffeine L1 because those requests **never send a lookup to Redis**.
4. They do not separately count database reads triggered by demand loads, refreshes, prewarms, or retries.
5. On Redis Cluster, you must collect across **multiple nodes/shards** and aggregate with the right scope; one node does not represent the entire cluster.
6. Counters can change on restarts/resets; your metrics system must detect and handle counter resets.

### 12.1. Computing Rates from Counter Deltas

Suppose two measurements are taken 5 minutes apart:

```text
At t0:
  keyspace_hits   = 1,000,000
  keyspace_misses =   200,000

At t1:
  keyspace_hits   = 1,084,000
  keyspace_misses =   216,000

Δhits   = 84,000
Δmisses = 16,000
Hit rate in window = 84,000 / (84,000 + 16,000)
                   = 84%
```

**Do not use** `1,084,000 / (1,084,000 + 216,000)` in place of the 5-minute hit rate: that is a cumulative ratio from prior counts and does not accurately reflect the window under analysis.

### 12.2. One Redis Instance Serving Multiple Data Groups

If Redis simultaneously stores product caches, sessions, coordination locks, and other keys, server-wide stats can differ vastly from the hit rate of `catalog:product:*` alone. Measure at the **application adapter by cacheName/group**, or isolate infrastructure when strong separation is required. Never run `KEYS *` in production to count metrics just to group keys; inappropriate scanning can disrupt operations.

### 12.3. Redis Cluster and Replica Reads

If clients read some shards via replicas and others via primaries, per-node metrics must be tagged with **role/route** and computed consistently. A lagging replica can yield a raw hit with stale data: add application-side stale/version metrics. Note that replication/failover events can alter or reset counters and cause disruptions; never infer from server hit rates that origin QPS is always low.

## 13. Spring Cache: Do Not Measure Simply by Repository Method Invocation Count

Example:

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#id")
    public ProductView getProduct(String id) {
        return repository.loadProduct(id);
    }
}
```

When `@Cacheable` operates through a Spring proxy, the method body is normally **skipped on a cache hit**. Therefore:

- Counting how often the repository method runs can help estimate **cache misses leading to a loader**, but not lookups or hits.
- One repository call may run retries, fan-out, or multiple SQL statements; it does not automatically equal one origin call.
- If the method is invoked directly **from the same bean** under standard proxy mode, self-invocation can bypass caching, causing actual rates to diverge from predictions.
- `@Cacheable(sync = true)` can instruct the provider to coalesce same-key computation if supported, which is not inherently distributed single-flight.
- The `CacheManager` governs the backend (Caffeine/Redis), TTL, serialization, and stats; the annotation does not automatically produce source-avoidance metrics.

### 13.1. Where Should Instrumentation Live?

Maintain independent measurement layers:

```text
API boundary:
    request_total, cache_eligible, bypass, response_success/error

Cache adapter/provider:
    lookup_total{tier,cacheName,result=hit|miss|error}

Loader:
    load_started, load_coalesced, load_failed, load_duration

Source client/repository:
    origin_read_calls_total{dependency,reason}
    origin_read_latency, retries, timeouts

Correctness:
    valid_cache_served, stale_served, sourceVersion/servedVersion checks
```

Constrain `tier`, `cacheName`, `dependency`, and `reason` labels to controlled value sets. **Do not** attach arbitrary cache keys, user IDs, product IDs, or tenant IDs as metric labels, as high cardinality can overload Prometheus/monitoring and leak sensitive information.

### 13.2. Source Call Reasons to Separate

| `reason` | Invoked By | Why Separate |
| --- | --- | --- |
| `demand_load` | Cache miss loading for a request | Evaluates cache serving effectiveness |
| `refresh` | Refresh-ahead/background refresh | Cost of maintaining freshness |
| `warmup` | Preloading job | Cost of cold-start prevention |
| `bypass` | Requests not using cache | Evaluates cache applicability scope |
| `retry` | Retry after failure | Failure impact and retry storms |
| `other` | Other source tasks within scope | Avoids missing load outside the groups above |

Each **actual call** should be assigned **one primary reason** or counted under a consistent event model; do not add `retry` to the total and also count retries inside `demand_load` again.

## 14. Which Dashboards Support Sound Decisions?

| Metric | Formula/Scope | Interpretation Caveat |
| --- | --- | --- |
| L1 hit rate | `L1_hits / (L1_hits + L1_misses)` | Excludes requests not reaching that JVM |
| L2 hit rate | `L2_hits / (L2_hits + L2_misses)` | Denominator is only lookups actually reaching L2 |
| Effective hit rate | `valid cache-served requests / eligible requests` | Valid only when serving paths are clearly instrumented |
| Effective miss rate | `requests missing all tiers / eligible requests` | Bypasses/errors must be reported separately |
| Source-free response rate | `valid requests served without source dependency / eligible requests` | Coalesced waits are not automatically cache hits |
| Origin-call avoidance | `1 − actual origin calls / baseline calls` | Baseline must be equivalent; can be negative |
| Demand origin QPS | `demand origin calls / time` | Does not automatically include refresh/prewarm |
| Total origin QPS | `all origin read calls / time` | Compare against each dependency's limits |
| Loader amplification | `origin loads / distinct miss episodes` as defined | Requires measuring/estimating miss episodes |
| Cache error/bypass rate | `errors or bypasses / request or lookup scope` | Do not hide inside misses |
| Stale/invalid response rate | `responses failing freshness/consistency / relevant responses` | A pretty hit rate does not excuse wrong data |
| p95/p99 API latency | Observed request quantiles | Never infer from mean latency |

Put hit/miss, origin QPS, p95/p99, freshness, and capacity **on the same dashboard**. Looking at only a single percentage makes it easy to make wrong decisions to increase TTL or cache size.

### 14.1. Alerting by Group and Shard

Examples of signals to investigate:

- L1 hit rate drops on new JVMs after scale-out while Redis QPS rises.
- L2 miss rate increases on one shard while the cluster aggregate looks fine.
- Origin QPS rises while hit rate stays flat: refresh/retry/bypass or fan-out changed.
- Hit rate rises while p99 worsens: lock wait, GC, serialization, or a Redis network bottleneck.
- Raw cache hits are high while valid hits drop due to stale/schema/permission mismatches.
- Evictions rise in one data group due to payload bloat or rising cardinality.
- A Redis outage pushes fallback load onto the source and connection pools start timing out.

**Alert thresholds must tie to specific baselines and SLOs**; there is no universal "95% standard hit rate" for every data group. A cache storing one-read keys can have a low hit rate and still be properly designed.

## 15. Hands-On Exercise: Measuring Hits, Misses, and Avoidance on One Workload

### 15.1. Context

Build a test API with two tiers:

- Caffeine L1 across **two JVMs**.
- Shared Redis L2.
- Source backed by PostgreSQL or a simulated service with configurable latency.
- Cache keys properly scoped to product/tenant, short TTL for testing, and valid versioning.
- Traffic containing hot keys, one-hit keys, nonexistent keys, bursts, and a controlled bypass path.

Do not use sensitive data or run commands that alter production Redis settings for practice.

### 15.2. Prepare Counters

Record:

```text
requests_total
requests_cache_eligible_total
requests_bypass_total
l1_hits_total, l1_misses_total, l1_errors_total
l2_hits_total, l2_misses_total, l2_errors_total
positive_hits_total, negative_hits_total
loader_started_total, loader_coalesced_total
origin_read_calls_total (reason/dependency)
origin_read_duration, api_response_duration
cache_evicted_total, invalidated_total
stale_or_invalid_served_total
```

Measure directly at the source or via an instrumented client to verify `origin_read_calls_total`. Ensure you do not double-count the same event from both the repository layer and the HTTP client as two calls if they represent one origin request.

### 15.3. Five Test Runs

| Run | Change | What to Observe |
| --- | --- | --- |
| A — No cache | Bypass all caches for eligible read requests | Baseline origin calls, latency, source CPU |
| B — Simple cache-aside | Enable L1/L2, no concurrent load coalescing | Hit/miss, source calls, and hot-key stampede |
| C — Single-flight | Coalesce same-key loads at L1 or supported adapter | Hit rate may stay similar while origin calls drop |
| D — Refresh-ahead | Add background refresh for hot keys | Latency may improve; total origin calls include refreshes |
| E — Errors/partial outage | Redis timeouts, slow source, retries | Separate errors from misses; bound origin QPS and wait time |

For each run, hold the traffic profile, window, source configuration, and consistency assumptions constant. If prewarming, decide whether to include it in total cost; never compare a prewarmed cache against a cold control while ignoring that difference.

### 15.4. Required Calculation

Given Run C results:

```text
Eligible requests:                10,000
L1 hits:                          6,000
L1 misses:                        4,000
L2 hits:                          2,800
L2 misses:                        1,200
Demand origin calls:                400
Refresh origin calls:               100
Retry origin calls:                  30
Baseline origin calls:           10,000
```

Calculate and explain:

1. L1 hit rate and miss rate.
2. L2 hit rate and miss rate **over lookups reaching L2**.
3. Effective cache hit/miss rate over incoming requests.
4. Source-free response rate.
5. Origin-call avoidance vs. baseline, including refreshes and retries.
6. Impact on origin-call avoidance without single-flight when demand calls rise from 400 to 1,200.
7. Why 94.7% origin-call avoidance **does not guarantee** low request p99?

**Answers:** L1 60%/40%; L2 70%/30%; end-to-end 88%/12%; source-free 88%; origin-call avoidance 94.7%; without single-flight drops to 86.7%. p99 can still be high because followers and misses must wait on the source, locks, or retries.

### 15.5. Acceptance Criteria

- Counters have clear scopes/denominators and do not double-count a request across tiers.
- Zero-lookup intervals display `N/A` instead of reporting 100% hit.
- Origin-call counters match source traces/logs within measurement error tolerances.
- Single-flight reduces duplicate loads without being miscounted as cache hits.
- Refreshes, retries, prewarms, bypasses, and negative caches are separated.
- On cache failures, error metrics reflect accurately and fallbacks do not trigger retry storms.
- Hit rate is never inflated by serving wrong-version or wrong-tenant data.
- p95/p99, source QPS, heap/GC, and Redis memory all stay within established budgets.

## 16. Common Pitfalls

**Pitfall 1: "95% hit rate means 95% of DB queries are avoided."** Not necessarily: misses can fan out, hits can trigger background refreshes, and requests can bypass or coalesce.

**Pitfall 2: "L1 hit 60%, L2 hit 70%, so system hit rate is 130%."** The two rates have different denominators; in a sequential model, the effective hit rate is 88%.

**Pitfall 3: "Every cache miss calls the source exactly once."** Single-flight, negative results, retries, batching, circuit breakers, and fan-out break that equivalence.

**Pitfall 4: "Redis `keyspace_hits` equals API hit requests."** It is a counter per Redis server/instance and counted key lookup operations, excluding Caffeine L1 hits.

**Pitfall 5: "Add cache errors into misses to keep the dashboard clean."** Timeouts/provider failures have different operational causes than missing keys; measure them separately.

**Pitfall 6: "HTTP 404 is always a cache miss."** A valid negative cache hit can still return 404 without calling the database.

**Pitfall 7: "Just look at `cache.stats().loadSuccessCount` to know DB QPS."** A single loader can call multiple sources or retry; provider metrics do not replace source instrumentation.

**Pitfall 8: "High hit rate means low p99."** Miss/follower requests can create large tail latency; Redis network/GC can also make hits slow.

**Pitfall 9: "Changing TTL for higher hits is always good."** Long TTLs can make data stale; correctness/freshness must be measured.

**Pitfall 10: "Prewarming makes the source save all subsequent hits."** Warm-up carries a preload cost; many requests after an initial demand load would have hit anyway without warming.

**Pitfall 11: "Spare total memory means every shard has enough capacity."** A single full Redis shard still evicts even when other shards have ample RAM.

**Pitfall 12: "Reading a cumulative counter once gives the last 5 minutes' hit rate."** You must compute the delta/rate over the same window and handle resets.

## 17. Self-Check Questions

**Question 1.** A cache has 9,000 hits and 1,000 misses in the same window, with no errors. What are the hit and miss rates?

*Hint:* 90% and 10%.

**Question 2.** Out of 10,000 requests, L1 hits 6,000, L2 receives 4,000 lookups and hits 2,800. What are the L2 hit rate and effective hit rate, respectively?

*Hint:* 70% of lookups reaching L2; 88% of incoming requests.

**Question 3.** 1,200 requests miss both tiers, yet only 400 origin calls occur due to single-flight. Should the 800 followers be added to cache hits?

*Hint:* No; they had to wait on loaders. Measure coalesced/followers separately.

**Question 4.** Baseline is 10,000 origin calls, actual is 530 calls including demand, refresh, and retries. What is the source-call avoidance rate?

*Hint:* `(10,000 − 530) / 10,000 = 94.7%` under the exact baseline assumption.

**Question 5.** 2,000 requests bypass the cache out of 12,000 total, and 8,800 requests are valid hits. Why is 88% not the hit rate over the entire endpoint?

*Hint:* 88% uses a denominator of 10,000 eligible lookups; across 12,000 requests, the served-from-cache rate is about 73.33%.

**Question 6.** If `H + M = 0` in a minute, what hit rate should be reported?

*Hint:* Undefined / `N/A`; there are no samples to calculate it.

**Question 7.** A cache hit returns an outdated price that violates order-placement requirements. Should it be counted as a valid hit?

*Hint:* No; a raw provider hit differs from a valid application hit.

**Question 8.** A Redis `GET` times out and the API falls back to the DB. Why should this not be treated as a missing-key event?

*Hint:* It is a provider error; its root cause and remediation differ from a normal cache miss.

**Question 9.** One miss loads product, pricing, and inventory. How can origin QPS differ from miss QPS?

*Hint:* One miss can generate multiple downstream calls; count per dependency.

**Question 10.** Why can prewarming raise hit rate while total origin-call avoidance still ends up low or negative?

*Hint:* Warm-up reads many unused keys, adding extra cost before peak hours.

**Question 11.** Is a Caffeine L1 cache hit reflected in Redis `keyspace_hits`?

*Hint:* No, that request never queries Redis.

**Question 12.** Lowering TTL increases misses but reduces stale responses. Which metric groups should be used to evaluate this?

*Hint:* Hit/miss, origin calls, p95/p99 latency, freshness/correctness, and resource usage.

## Key Takeaways

**Hit rate and miss rate** must be calculated over **the same lookup set**: `H/(H+M)` and `M/(H+M)`, while handling errors and bypasses separately. For a sequential two-tier cache, Redis L2's hit denominator is **L1 miss requests**, whereas the end-to-end hit rate is `h1 + (1−h1)×h2`. Never add rates with different denominators, and never equate HTTP success or 404 with a hit or miss.

**Source-access avoidance rate** must be clearly defined: either the proportion of requests served from valid cache **without needing the source**, or the **reduction in origin calls relative to a baseline** `(baseline−actual)/baseline`. A cache miss does not always map one-to-one to an origin call because of single-flight, fan-out, batching, and retries; refreshes, prewarms, and bypasses also generate source calls outside cache misses. In **DATA_CACHING**, conclusions are only trustworthy when metrics are measured at the right **Caffeine, Redis, Spring Cache, and source** layers over identical windows and units, accompanied by **p95/p99, origin QPS, freshness, consistency, and memory cost**. Cache optimization means reducing load **without producing wrong results**, not merely chasing a percentage point in hit rate.
