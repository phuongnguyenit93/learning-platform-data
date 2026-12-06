# Measuring Per-Tier Hit Rate and Overall Hit Rate

## Learning Objectives

Within the **Multilevel Caching** chapter of **DATA_CACHING**, this lesson focuses on **defining, collecting, and interpreting cache hit rates per tier** and **overall hit rates**. The goal is evaluating whether a system combining **Caffeine L1**, **Redis L2**, and a data source genuinely cuts latency, origin load, and operating costs while preserving correctness and freshness.

After this lesson, you will be able to:

- Draw the read path accurately and identify which requests actually reach each cache tier.
- Distinguish **L1 hit rate**, **L2 conditional hit rate**, **L2 absolute hit share**, and **overall hit rate**; never add ratios with mismatched denominators.
- Calculate overall hit rates across two or more tiers from hit/miss counts and the conditional probability formula.
- Separate **logical cache lookups**, physical cache operations, origin calls, API requests, background refreshes, single-flight coalescing, and retries to avoid misleading reports.
- Design counters, histograms, traces, dashboards, and alerts suitable for Caffeine, Redis, and Spring Cache.
- Aggregate metrics properly across pods, tenants, regions, time windows, and cache types.
- Analyze how hit rates affect **origin QPS**, p95/p99 latency, memory, eviction, TTLs, invalidation, and freshness requirements.
- Design real measurement experiments and spot cases where a high hit rate hides stale data or business errors.

## 1. The Multilevel Cache Read Path and Unit of Observation

A common architecture:

```text
API / Service
    |
    v
L1: In-JVM Caffeine
    | HIT  -> return result
    | MISS
    v
L2: Shared Redis across instances
    | HIT  -> return result, optionally populate L1
    | MISS
    v
Origin: Database / Search index / Remote API
    |
    +-> return result, optionally populate L2 then L1
```

```mermaid
flowchart TD
    A[Logical lookup starts] --> B{L1 Caffeine hit?}
    B -->|Yes| C[Return from L1]
    B -->|No| D{L2 Redis hit?}
    D -->|Yes| E[Populate L1 per policy, return from L2]
    D -->|No| F[Call data source]
    F --> G{Source returns result?}
    G -->|Yes| H[Write tiers per TTL/version, then return]
    G -->|Error| I[Fallback or report error]
```

This lesson takes **one logical cache lookup** as the fundamental unit: a single attempt by the application to fetch **one logical result** for a key and decide which tier serves it. This differs from an HTTP request:

- One HTTP request can look up **five cache keys**, producing five logical lookups.
- One logical lookup can issue multiple Redis commands when fetching metadata, versions, or generations.
- One missed logical lookup can cause **zero, one, or multiple origin calls** depending on single-flight, retries, and fallbacks.
- Background refreshes can query L2/origin **without coming from a user request**.

**First measurement step:** decide whether a dashboard measures **lookups**, **API requests**, or **origin RPCs**. Never switch denominators mid-interpretation.

### 1.1. Which Tier Is Queried on Each Lookup?

On a sequential read path without bypasses:

1. Every eligible logical lookup queries **L1**.
2. Only **L1 misses** query **L2**.
3. Only **L1 misses that also miss L2** reach **origin**.

That is why **the denominator for conditional L2 hit rate is normally smaller than the denominator for L1**.

### 1.2. Assumptions Behind the Baseline Formula

The formulas below apply when:

- Every eligible lookup checks L1, then L2 on miss.
- Each tier yields either **HIT or MISS** (excluding errors, timeouts, and bypasses).
- Every logical lookup is counted **exactly once**, not multiplied by retries.
- A hit at an earlier tier terminates the search without querying lower tiers in the same read.
- Missing all caches proceeds to the origin per policy.

When read paths include **parallel lookups**, stale fallbacks, cache bypasses, circuit breakers, or L2 errors, expand your state counters and redefine ratios explicitly rather than forcing real data into the simple formula.

## 2. Standard Definitions for Two Tiers

Define counts over the **same time window** and **same logical lookup population**:

- `N`: total eligible lookups entering L1.
- `H1`: count of **L1 hits**.
- `M1`: count of **L1 misses**.
- `H2`: count of **L2 hits**, strictly among the `M1` lookups reaching L2.
- `M2`: count of **L2 misses**.

Without bypasses or errors:

```text
N = H1 + M1
M1 = H2 + M2
```

### 2.1. L1 Hit Rate

```text
L1 hit rate = H1 / N
L1 miss rate = M1 / N = 1 - L1 hit rate
```

This answers: **across all lookups entering L1, what percentage were satisfied directly in the JVM?**

### 2.2. L2 Conditional Hit Rate

```text
L2 conditional hit rate = H2 / M1
L2 conditional miss rate = M2 / M1
```

This is a **conditional rate given an L1 miss**. It answers: **among lookups that actually reached Redis, what percentage did Redis satisfy?**

If `M1 = 0`, the denominator is zero: **no lookups reached L2** in the window. L2 conditional hit rate is **undefined (`N/A`)**, not 0% or 100%.

### 2.3. L2 Absolute Hit Share

```text
L2 absolute hit share = H2 / N
                      = (M1 / N) × (H2 / M1)
```

This answers: **across all initial lookups, what percentage were actually served from Redis?**

**L2 conditional hit rate and L2 absolute hit share are distinct metrics.** Both are useful, provided their names and denominators stay explicit.

### 2.4. Overall Hit Rate

Counting a lookup as an **overall cache hit** when served by either L1 **or** L2:

```text
Overall cache hit rate = (H1 + H2) / N
                       = L1 hit rate + L2 absolute hit share
```

Share of lookups descending to the origin path:

```text
Origin-path fraction = M2 / N
                     = 1 - overall hit rate
```

**Note:** `M2/N` equals the origin-bound lookup fraction only in the simple model. It **does not always equal actual origin RPCs per logical lookup** when single-flight, retries, L2 timeouts, bypasses, or background refreshes exist.

## 3. Worked Numerical Example

Over 5 minutes, a service executes **100,000 logical lookups** along L1 → L2 → origin:

```text
Total L1 lookups:                 N  = 100,000
L1 hits:                          H1 =  70,000
L1 misses:                        M1 =  30,000

Among the 30,000 lookups reaching L2:
L2 hits:                          H2 =  24,000
L2 misses:                        M2 =   6,000
```

| Metric | Calculation | Result |
| --- | --- | ---: |
| **L1 hit rate** | `70,000 / 100,000` | **70%** |
| **L1 miss share** | `30,000 / 100,000` | 30% |
| **L2 conditional hit rate** | `24,000 / 30,000` | **80%** |
| **L2 absolute hit share** | `24,000 / 100,000` | **24%** |
| **Overall cache hit rate** | `(70,000 + 24,000) / 100,000` | **94%** |
| **Origin-path share** | `6,000 / 100,000` | **6%** |

Resolution breakdown:

```text
100,000 logical lookups (100%)
|
+-- L1 Caffeine HIT : 70,000 (70% of total)
|
+-- L1 MISS         : 30,000 (30% of total)
      |
      +-- L2 Redis HIT: 24,000 (80% of L1 misses; 24% of total)
      |
      +-- L2 MISS     :  6,000 (20% of L1 misses;  6% of total)
            |
            +-- Origin path
```

**Classic mistake:** adding `70% + 80% = 150%` and calling it overall hit rate. Those two ratios have **different denominators**; you may only add `70% + 24% = 94%` once both share denominator `N`.

### 3.1. Why a High L2 Hit Rate Might Barely Contribute

If L1 hits 99%, only 1% of lookups reach L2. Even if Redis hits 90% of those:

```text
L2 absolute hit share = 1% × 90% = 0.9%
Overall hit rate      = 99% + 0.9% = 99.9%
```

Redis achieves a **90% conditional hit rate** yet serves just **0.9%** of total lookups. Evaluate Redis operational cost based on actual served volume, latency, data class, and origin protection—not the raw 90% figure alone.

### 3.2. Why a Low L1 Hit Rate Does Not Mean System Failure

A freshly restarted instance may see 20% L1 hits while Redis L2 hits 95% of misses:

```text
Overall hit rate = 20% + (80% × 95%) = 96%
```

L1 is cold, yet L2 still shields the origin. Latency rises compared to L1 hits due to Redis network calls; inspect both **latency** and origin QPS.

## 4. Conditional Probability Formula

Denote:

- `h1 = P(L1 HIT)`.
- `h2 = P(L2 HIT | L1 MISS)`.

Then:

```text
P(overall HIT)
 = P(L1 HIT) + P(L1 MISS and L2 HIT)
 = h1 + (1 - h1) × h2
```

Equivalently:

```text
Overall hit rate = 1 - (1 - h1) × (1 - h2)
```

**There is no assumption that L1 and L2 are independent events.** Here `h2` is already the **conditional probability** over L1 misses. Thus `(1 - h1)(1 - h2)` applies the chain rule of conditional probability, not an independence assumption.

If you plug in an `h2` measured from an isolated Redis benchmark rather than **production L1 misses**, predictions will be wrong. Traffic reaching Redis has already had hot keys filtered out by L1, shifting its distribution away from raw API traffic.

### 4.1. Extending to Three or More Tiers

For L1 → L2 → L3 → origin, define:

```text
h1 = P(HIT L1)
h2 = P(HIT L2 | MISS L1)
h3 = P(HIT L3 | MISS L1 and MISS L2)
```

Then:

```text
Overall hit rate
  = h1
  + (1 - h1) × h2
  + (1 - h1) × (1 - h2) × h3

  = 1 - (1 - h1) × (1 - h2) × (1 - h3)
```

For `k` tiers:

```text
Overall miss share = product of (1 - hi)
                     where hi is the conditional hit rate at tier i
Overall hit rate  = 1 - overall miss share
```

This holds **for sequential read paths without bypasses or errors**. If requests race L1 and L2 in parallel or restrict a tier to specific keys, derive the exact path equation instead of applying this blindly.

## 5. Three Distinct Measurement Questions

When evaluating cache efficiency, separate three questions:

1. **Resolution source:** which tier returned the answer for a logical lookup?
2. **Resource savings:** how many origin RPCs and how much bytes/CPU were avoided?
3. **Correctness:** did returned results honor freshness and business invariants?

Hit rate mostly answers **question 1**—not automatically questions 2 and 3.

### 5.1. A Cache Miss Does Not Always Mean One Origin RPC

Suppose a key misses L1 and L2 while single-flight is already loading it. Concurrent requests await the leader's Future:

```text
100 logical lookups for the same key
100 L1 misses
100 L2 misses (if each queried Redis)
  1 actual origin RPC, thanks to single-flight behind L2
```

You can report:

- `overall cache hit = 0%` under the definition of **direct cache hits** during that burst.
- `origin RPC = 1` instead of 100 via request coalescing.
- A dedicated metric `singleflight_joined_total = 99` proving how many requests shared the loader.

Dashboards watching only hit rates miss **single-flight's massive protection**, whereas labeling waiters as "L2 hits" misrepresents Redis behavior.

### 5.2. One Lookup Can Trigger Multiple Origin Attempts

A single request might time out and retry twice. `M2` stays **one logical cache miss**, yet origin receives **two or three calls**.

Hence:

```text
cache_origin_path_total
origin_rpc_attempts_total
origin_rpc_success_total
origin_rpc_retry_total
```

measure distinct quantities. Never infer source QPS directly from cache miss counts when retries or background refreshes exist.

### 5.3. Positive Hits vs. Negative Hits

Caches may store verified **`NOT_FOUND`** markers with short TTLs. That counts as a **cache hit in terms of avoiding origin queries**, yet you may want to split:

```text
cache_served_total{served_by="l1",result_type="found"}
cache_served_total{served_by="l1",result_type="not_found"}
```

Never count Redis timeouts or database 503s as negative hits. If metrics lump failures into "HIT," hit rates look rosy while users get broken answers.

## 6. Designing Unambiguous State Counters

Reads do not always follow clean `HIT/MISS` paths. Model two **independent** dimensions:

- **Per-tier lookup outcome:** `hit`, `miss`, `error`, `timeout`, or `skipped` per convention.
- **Final resolution source:** `l1`, `l2`, `origin`, `stale_fallback`, `not_found`, `failure`, or `bypass` per contract.

Examples:

| Path | L1 Outcome | L2 Outcome | Final Resolution | Notes |
| --- | --- | --- | --- | --- |
| L1 hit | hit | Not queried | L1 | Do not record L2 miss |
| L1 miss, L2 hit | miss | hit | L2 | May populate L1 |
| L1 miss, L2 miss, DB success | miss | miss | Origin | Origin RPCs may differ from logical misses |
| L1 miss, Redis timeout, DB success | miss | error | Origin | **Never** classify Redis error as Redis miss |
| Policy-driven cache bypass | Not queried | Not queried | Origin/bypass | Decide upfront whether included in denominator `N` |
| Stale L1 served during origin overload | Stale read | Optionally skipped | Stale fallback | Needs distinct label and hard freshness tracking |
| L1 miss, L2 miss, DB 503 | miss | miss | Failure | Never count failures as cache hits |
| Valid L1 negative hit | hit | Not queried | L1 / NOT_FOUND | Separate positive and negative labels |

### 6.1. Pick a Consistent Population Denominator

Two valid reporting conventions:

**Option A — Eligible lookup hit rate:** count only logical lookups **eligible for and entering the L1 → L2 pipeline**. This matches the lesson's formulas.

**Option B — All logical reads hit share:** include intentional cache bypasses. Report `bypass_total` and total denominator separately; do not plug numbers into `1-(1-h1)(1-h2)` unless `h1,h2` are normalized to the same bypass-inclusive population.

Document clearly on dashboards: *time window, population, denominators, error/bypass rules, hit unit, and metric source*.

### 6.2. Mutually Exclusive Resolution Classification

At lookup completion, assign one **mutually exclusive** label:

```text
served_by = l1 | l2 | origin | stale_fallback | bypass | failure
```

Across `N_all` classifiable logical reads, counts across `served_by` values sum to `N_all`. Meanwhile, `tier_lookups_total` counts queries sent to each tier and **will exceed `N_all`**, since one lookup can hit both L1 and L2.

With single-flight, waiters receive a shared result rather than a direct cache hit. Track `resolution="joined_load"` in its own metric instead of distorting L1/L2 hit rates.

## 7. Essential Counters and Histograms

A concise, low-cardinality telemetry set:

| Illustrative Metric | Safe Labels | Meaning |
| --- | --- | --- |
| `cache_logical_lookups_total` | domain, environment | Logical lookups entering the read path |
| `cache_tier_lookups_total` | cache, tier, result | Queries per tier, separating hit/miss/error |
| `cache_served_total` | cache, served_by, result_type | Final source serving the result |
| `cache_origin_rpc_total` | source, operation, outcome | Real origin RPCs, including retries per contract |
| `cache_singleflight_joined_total` | cache, source_group | Lookups coalesced onto an in-flight loader |
| `cache_refresh_total` | cache, reason, outcome | Background refreshes, isolated from user traffic |
| `cache_lookup_duration_seconds` | cache, served_by | End-to-end logical lookup latency histogram |
| `cache_tier_duration_seconds` | cache, tier, outcome | Per-tier lookup duration histogram (L1/L2) |
| `cache_origin_duration_seconds` | source, operation | Origin call latency histogram |
| `cache_evictions_total` | cache, tier, cause (if available) | Capacity-driven evictions |
| `cache_invalidations_total` | cache, tier, scope | Explicit invalidations |
| `cache_stale_served_total` | cache, domain | Stale data actually served |
| `cache_memory_bytes` | cache, tier/instance | Memory or weight per provider |

These names are **illustrative application conventions**, not claims that Caffeine, Redis, or Spring Cache emit them out of the box.

### 7.1. Never Put Keys in Labels

Avoid:

```text
cache_tier_lookups_total{key="tenant-42:sku-SKU-123", ...}
```

Millions of keys cause cardinality explosions. Aggregate by `cacheName`, `tier`, `region`, `operation`, and bounded tenant tiers. Inspect individual keys via **sampled, redacted logs/traces**.

### 7.2. Increment Counters at Exact Boundaries

- Increment `cache_logical_lookups_total` **once** when an eligible logical lookup starts.
- For each queried tier, record **one final outcome** matching defined operation semantics.
- Record `cache_served_total` once per served response or terminal failure.
- Record `cache_origin_rpc_total` **when an RPC actually starts** (or another consistent point documented clearly); retries count as new attempts.
- Tag refreshes/prewarms separately or with `workload="background"` so they do not pollute user-visible hit ratios.

For async caches returning `Future`s, decide whether you are measuring **hits on already-completed values** or **reusing an in-flight Future**, and stay consistent.

## 8. Java Example: Instrumenting Both L1 and L2 on the Read Path

This **Micrometer** example instruments a service combining **Caffeine L1** and a simplified Redis L2 interface, counting **actual paths taken**. `RedisProductStore` and `ProductRepository` are illustrative abstractions, not built-in Caffeine APIs.

```java
import com.github.benmanes.caffeine.cache.Cache;
import io.micrometer.core.instrument.MeterRegistry;

public final class TieredProductReader {
    private final Cache<String, Product> l1;
    private final RedisProductStore l2;
    private final ProductRepository origin;
    private final MeterRegistry metrics;

    public TieredProductReader(
            Cache<String, Product> l1,
            RedisProductStore l2,
            ProductRepository origin,
            MeterRegistry metrics) {
        this.l1 = l1;
        this.l2 = l2;
        this.origin = origin;
        this.metrics = metrics;
    }

    public Product find(String canonicalKey) {
        count("cache.logical.lookups", "cache", "product");

        Product fromL1 = l1.getIfPresent(canonicalKey);
        if (fromL1 != null) {
            tier("l1", "hit");
            served("l1");
            return fromL1;
        }
        tier("l1", "miss");

        Product fromL2;
        try {
            fromL2 = l2.read(canonicalKey);
        } catch (RuntimeException failure) {
            tier("l2", "error");
            // Fall back to source; never equate Redis ERROR with MISS.
            return fetchOrigin(canonicalKey);
        }

        if (fromL2 != null) {
            tier("l2", "hit");
            l1.put(canonicalKey, fromL2);
            served("l2");
            return fromL2;
        }

        tier("l2", "miss");
        return fetchOrigin(canonicalKey);
    }

    private Product fetchOrigin(String key) {
        count("cache.origin.rpc", "source", "product_db");
        Product fresh = origin.load(key); // On exception, caller handles; served not counted yet.
        if (fresh != null) {
            // Production code needs L2 write-failure policies, TTL, versioning, invalidation.
            l2.write(key, fresh);
            l1.put(key, fresh);
        }
        served("origin");
        return fresh;
    }

    private void tier(String tier, String result) {
        metrics.counter("cache.tier.lookups",
                "cache", "product", "tier", tier, "result", result)
                .increment();
    }

    private void served(String tier) {
        metrics.counter("cache.served",
                "cache", "product", "served_by", tier)
                .increment();
    }

    private void count(String metric, String tagKey, String tagValue) {
        metrics.counter(metric, tagKey, tagValue).increment();
    }
}
```

In Micrometer, counters named `cache.logical.lookups` typically export to Prometheus normalized as `cache_logical_lookups_total`. **Exact exported names depend on registry and config**, so verify the metrics endpoint before running the PromQL examples below.

**Important caveats on this snippet:**

- `Product`, `RedisProductStore`, and `ProductRepository` are illustrative placeholders requiring full implementation and testing.
- The code focuses on **counting paths**; it omits timeouts, negative caching, session scope, version fencing, double-checking, single-flight, and histograms.
- An `l2.write` exception after origin load fails the request here; production should handle best-effort cache writes or failures explicitly while **recording `served` accurately**.
- If `origin.load` returns `null` for valid `NOT_FOUND`, `served("origin")` still marks an origin response; add `result_type="not_found"` to distinguish positive/negative results.
- If `origin` throws, record a dedicated failure metric at the error boundary—never count failures as cache hits.
- When concurrent misses share a single-flight Future, increment `cache_origin_rpc_total` only in the **leader actually calling the source**, not every follower.
- Record latency with `Timer`/histograms at clear boundaries; counters alone are not enough.

### 8.1. Caffeine Stats Differ from Read-Path Metrics

Caffeine `recordStats()` tracks hits, misses, load successes/failures, and evictions within the **cache object itself**:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, Product> l1 = Caffeine.newBuilder()
        .maximumSize(20_000)
        .recordStats()
        .build();

var stats = l1.stats();
long hits = stats.hitCount();
long misses = stats.missCount();
double hitRate = stats.hitRate();
```

These measure **lookup calls seen by that Caffeine object**, which will diverge from API request L1 hit rates if code performs:

- Multiple lookups per HTTP request.
- Background refresh/prewarm lookups.
- Reads bypassing that cache instance.
- Lookups across distinct cache names or instances.
- Metadata/cache probes with different semantics.
- Calls using different APIs not aligned 1:1 with your logical lookup unit.

Cross-check `stats.requestCount()` (or `hit + miss`) against service-level logical lookup counters. Large discrepancies usually signal **differing units of observation**, not a library bug.

## 9. Redis: Why `INFO keyspace_hits`/`keyspace_misses` Is Insufficient

Redis `INFO stats` exposes server-wide cache counters such as:

```text
INFO stats
  keyspace_hits
  keyspace_misses
```

These reflect keyspace activity across the **entire Redis server/instance**, and **do not equal the conditional L2 hit rate of your specific service or cache region**.

Reasons:

- Multiple apps or tenants may share the same Redis server.
- Refreshes, health checks, ad-hoc tools, background jobs, or other consumers issue commands.
- One logical lookup may issue multiple commands (`GET`, `HGET`, `EXISTS`, generation metadata reads).
- Multi-key commands count differently from "one business lookup."
- Redis errors, timeouts, or evictions do not align cleanly with application outcomes.
- Redis Cluster shards stats across nodes; one node's `INFO` omits the rest unless aggregated properly.

**Recommendation:** instrument L2 hits/misses directly inside your **L2 adapter** per logical Redis lookup, while watching `INFO stats` and `INFO memory` for infrastructure health.

### 9.1. Redis Denominator Must Equal Real Lookups Sent to Redis

Example over a 1-minute window:

```text
API logical lookups      = 50,000
L1 Caffeine hits         = 40,000
L1 misses / L2 attempts  = 10,000
L2 hits                  =  9,000
L2 misses                =  1,000
```

`L2 conditional hit rate = 9,000 / 10,000 = 90%`.

Even if Redis `INFO` reports `keyspace_hits=100,000` and `keyspace_misses=20,000` in that window, never substitute `100,000/(100,000+20,000)` for your L2 rate, because server counters mix **many apps and command types**.

### 9.2. Redis Failures Are Not Redis Misses

If Redis times out and code falls back to the DB:

- `L2 result="error"`, not `miss`.
- Origin QPS still climbs.
- Overall L1/L2 hit rate drops and API p99 degrades.
- If you compute `H2/(H2+M2)` ignoring errors, **L2 hit rate over successful attempts** looks great even while Redis is failing.

Also report **L2 availability/error rate** and clarify denominators:

```text
L2 hit among successful attempts = H2 / (H2 + M2)
L2 hit among all L2 attempts     = H2 / (H2 + M2 + E2)
L2 error rate                    = E2 / (H2 + M2 + E2)
```

These two hit ratios have different denominators and need explicit labels. When `E2 > 0`, the simple overall-hit formula only stays valid if `h2` is defined across **all L2 attempts**, not excluding errors.

## 10. Spring Cache: Annotations Do Not Reveal the Full L1 → L2 Pipeline

Spring Cache abstracts `Cache`, `CacheManager`, and annotations like `@Cacheable`. Before measuring a multilevel setup, verify **which code actually controls lookup ordering**.

Example:

```java
@Cacheable(cacheNames = "product-detail", key = "#tenantId + ':' + #sku")
public ProductDetail getProduct(String tenantId, String sku) {
    return repository.loadProduct(tenantId, sku);
}
```

This states only the **cache name/key and backing method**. It **does not guarantee** Caffeine L1 runs in front of Redis L2 as drawn.

Under the hood, implementations vary:

- `CaffeineCacheManager` alone: local L1 only.
- `RedisCacheManager` alone: shared Redis L2 only.
- A custom `CacheManager` or wrapper service executing L1 → L2 → origin.
- Multiple Spring cache names/configs—verify exact read/write semantics; **never assume multiple cache configs form a chained multilevel cache**.

To measure each tier cleanly:

1. Wrap Caffeine and Redis adapters with unified low-cardinality metrics.
2. Instrument directly inside the read coordinator if provider instrumentation is missing.
3. Integration-test calls through Spring proxies to confirm `@Cacheable` actually intercepts.
4. Distinguish cache-served responses from source calls avoided by `sync = true` or coalescing.

### 10.1. Common Metric Skew Pitfalls

- **Self-invocation:** in standard proxy mode, calling `this.getProduct(...)` inside the same bean bypasses the cache interceptor.
- **Wrong `CacheManager`:** Caffeine metrics on one bean say nothing about Redis caching on another.
- **Shared cache names with mixed scopes:** `product-detail` may serve multiple tenants/locales; align labels and key schemas.
- **Multiple lookups per request:** one method called N times per HTTP request is N lookups, not 1 per HTTP request.
- **`@CacheEvict`:** active invalidation, not a read-path cache miss.
- **`@Cacheable(sync=true)`:** synchronizes per provider; does not prove a single cluster-wide origin RPC.

Never measure from annotation assumptions—measure **real code paths and active providers**.

## 11. Report Both Hit Rate and Latency Together

A cache with a 94% overall hit rate can still suffer high p99 latency, driven by the **6% slow origin lookups**.

Recall the earlier example:

```text
L1 served share     = 70%
L2 served share     = 24%
Origin path share   =  6%
```

Suppose **mean** end-to-end latencies per path are:

```text
L1 path:       1 ms
L2 path:       8 ms   (includes L1 miss + Redis GET)
Origin path:  80 ms   (includes cache misses + DB load)
```

Weighted mean estimate:

```text
Mean latency
  = 0.70 × 1
  + 0.24 × 8
  + 0.06 × 80
  = 0.70 + 1.92 + 4.80
  = 7.42 ms
```

**These are illustrative assumptions**, excluding load spikes, contention, serialization, network jitter, and errors.

### 11.1. Never Compute p95/p99 as a Weighted Average of Percentiles

The formula above holds for **means** across disjoint branches. However:

```text
overall p99 != 0.70 × p99(L1)
             + 0.24 × p99(L2)
             + 0.06 × p99(origin)
```

Percentiles of a mixture distribution never equal the weighted average of component percentiles. Collect end-to-end histograms or traces and compute p95/p99 over **all logical lookups / API requests**.

With 6% hitting the slow origin path, overall p95 **can** shift significantly; exact impact depends on each branch's full latency distribution, not hit ratio alone.

### 11.2. Track Latency at Both Levels

- **End-to-end logical lookup latency:** from lookup start until result or error.
- **Per-tier lookup latency:** individual query time for Caffeine, Redis, or origin.

An L2 hit might show 4 ms Redis latency yet 7 ms end-to-end due to serialization, L1 lookup, generation checks, and L1 population. Never substitute raw Redis latency for end-to-end lookup latency.

### 11.3. Cross-Check Against Origin QPS

If L1 hits climb from 70% to 85% while conditional L2 hits drop from 80% to 60%, overall hit rate is:

```text
Before: 0.70 + 0.30 × 0.80 = 0.94 = 94%
After:  0.85 + 0.15 × 0.60 = 0.94 = 94%
```

Overall hit rate is **unchanged**, yet:

- Redis lookups fell by half, from 30% to 15%.
- Redis's share of total lookups dropped from 24% to 9%.
- Origin-path share stays 6% in the simple model.
- Mean latency and Redis load **drop** because far more reads terminate at L1.

**Looking only at overall hit rate hides L1's gains.** Monitor both tier resolution shares and latency.

## 12. Multiple Instances: Sum Counts, Never Average Percentages

Suppose two pods run simultaneously:

| Pod | Logical Lookups | L1 Hits | L1 Hit Rate |
| --- | ---: | ---: | ---: |
| A | 9,000 | 8,100 | 90% |
| B | 1,000 | 100 | 10% |
| **Total** | **10,000** | **8,200** | **82%** |

Taking a naive unweighted mean:

```text
(90% + 10%) / 2 = 50%   -- WRONG for fleet traffic
```

Correct fleet ratio:

```text
Fleet L1 hit rate
  = SUM(L1 hits across all pods) / SUM(L1 lookups across all pods)
  = 8,200 / 10,000
  = 82%
```

For L2 conditional hit rate, weight by the exact L2 denominator too:

```text
Fleet L2 conditional hit rate
  = SUM(L2 hits across all pods) / SUM(L2 attempts across all pods)
```

Never weight pod `L2 conditional hit rates` by **total API requests** when L1 miss rates vary wildly across pods. Weight by **L2 attempts**, or compute directly from summed raw counters.

### 12.1. Fleet Aggregates Can Hide Unbalanced Traffic

A newly deployed pod with a cold L1 may receive traffic and suffer terrible p99 while the fleet average sits comfortably at 90%.

Monitor at two levels:

- **Fleet view:** traffic-weighted ratios summed from raw counters.
- **Per-instance/zone view:** exposes cold starts, Redis disconnects, skewed quotas, evictions, or misconfigured cache sizes.

Avoid millions of per-key series; instance and zone have bounded cardinality and high operational value.

## 13. Time Windows and Rates: Avoid Stale Cumulative Ratios

Counters like `cache_tier_lookups_total` are **monotonic cumulative totals**. If since pod startup:

```text
hitCount  = 10,000,000
missCount =  1,000,000
```

then `10M / 11M` is the **lifetime average since boot**, hiding what happened in the last 5 minutes.

Compute ratios from **windowed deltas/rates** (e.g., 5m). With Prometheus-style metrics:

```promql
sum(rate(cache_tier_lookups_total{tier="l1",result="hit"}[5m]))
/
sum(rate(cache_tier_lookups_total{tier="l1",result=~"hit|miss"}[5m]))
```

Conditional L2 hit rate:

```promql
sum(rate(cache_tier_lookups_total{tier="l2",result="hit"}[5m]))
/
sum(rate(cache_tier_lookups_total{tier="l2",result=~"hit|miss"}[5m]))
```

These queries **only apply if** your app exports matching metric names, labels, and counting semantics. When L2 errors occur, also track error rates or include errors in the denominator `hit|miss|error` so hit rates are not artificially inflated.

Overall hit rate from served counters and eligible logical lookups:

```promql
sum(rate(cache_served_total{served_by=~"l1|l2"}[5m]))
/
sum(rate(cache_logical_lookups_total[5m]))
```

**Caution:** if `cache_served_total` and `cache_logical_lookups_total` carry different label filters, match domain, environment, request type, and population across both numerator and denominator. Exclude or classify bypass/background traffic consistently; treat these PromQL queries as illustrative templates to verify against your real metrics.

### 13.1. Zero Denominators and Low Traffic

If zero lookups hit L2 in 5 minutes, display `N/A` for conditional L2 hit rate. With just 2 lookups (1 hit, 1 miss), a 50% rate is **pure noise**—never page on-call from two samples.

Combine **minimum traffic thresholds**, adequate windows, error rates, latencies, and sustained breach durations for reliable alerts.

### 13.2. Counter Resets and Rolling Deploys

Pod restarts reset counters. Use `rate`/`increase` functions that handle counter resets properly, while remembering:

- Fresh pods have cold L1 caches and initially high miss rates.
- Active pod counts shift between windows.
- Traffic campaigns alter hot-key distributions.
- Scrapes across sources may have slight timing skew.

Compare hit rates only across matching populations and traffic contexts; otherwise a routine deploy can look like an eviction-algorithm regression.

## 14. How Warm-Up, Eviction, TTL, and Invalidation Affect Hit Rates

### 14.1. L1 Cold Start

When a new JVM starts:

1. Empty Caffeine → L1 misses jump.
2. Shared Redis L2 stays warm → conditional L2 hits remain high.
3. Overall hit rate stays healthy, while Redis QPS temporarily spikes.
4. L1 warms up → L1 hits rise, Redis traffic subsides.

Do not mix cold warm-up phases into steady-state L1 policy benchmarks—or report warm-up and steady state separately.

### 14.2. Differing TTLs Across Tiers

Suppose L1 TTL is 30s and L2 TTL is 5m. After 30 seconds:

- L1 misses, L2 hits.
- L1 repopulates.
- Origin is untouched.

Yet a long L2 TTL **does not mean the value is still right**. Database updates require invalidation, version revalidation, or freshness bounds. When promoting L2 → L1, verify validity and **never stretch data age past hard freshness limits** just because of the copy.

### 14.3. Capacity Eviction

If Caffeine `maximumSize` is too small for the hot set, L1 misses climb → Redis QPS climbs. If Redis suffers heavy eviction, L2 hits fall → source QPS climbs.

Watch together:

```text
L1 hit rate, L1 eviction count, L1 size/weight
L2 conditional hit rate, Redis evicted_keys, used_memory
Origin RPC QPS, cache lookup latency, p95/p99
```

A low L1 hit rate caused by an oversized working set cannot be fixed by lengthening TTLs when capacity limits keep evicting entries early.

### 14.4. Group Invalidation

Clearing many keys upon data changes cools both L1 and L2 together. Post-invalidation hit rate dips are often the **right trade-off to preserve freshness**.

Separate misses caused by:

- **TTL expiration**.
- **Capacity eviction**.
- **Business invalidation**.
- **Cold starts**.
- **Key version/generation bumps**.

Providers do not always expose miss causes directly; instrument orchestrators or event pipelines where needed. Never blindly attribute every miss to TTL expiry.

## 15. Byte Hit Ratio and Origin Cost

Two caches with identical request hit ratios can deliver vastly different savings.

Example:

- 90 hits on 1 KiB values.
- 10 misses on 1 MiB values.

Request hit rate:

```text
90 / (90 + 10) = 90%
```

Yet **byte hit ratio** in raw payload terms:

```text
Bytes served from cache = 90 × 1 KiB  = 90 KiB
Bytes served total      = 90 KiB + 10 × 1,024 KiB = 10,330 KiB

Byte hit ratio = 90 / 10,330 ≈ 0.87%
```

Measured by **payload bytes served**, a 90% request hit rate saved barely 0.87% of origin payload bytes in this scenario. Real conclusions also weigh query CPU cost, compression, cache RAM, and computation overhead—not bytes alone.

### 15.1. Not All Misses Cost the Same

A catalog miss running complex joins may burn 500 ms of DB time, while a simple status lookup takes 3 ms. Complement hit rates with:

- Estimated **origin cost saved** per query class.
- Actual **origin CPU/I/O/QPS**.
- **Value sizes / byte hit ratio**.
- **Cache memory/serialization cost**.
- **Network bytes** to Redis and origin.
- User-visible **tail latency**.

Smart cache tuning can raise hit rates modestly while slashing expensive queries—or conversely boost hit rates without cutting origin load.

## 16. Freshness and Correctness: High Hit Rate Does Not Mean Good

A system can boast a **99.99% overall cache hit rate** using huge TTLs while serving obsolete prices and stock. With a 30-second freshness SLA, that system is **failing its contract** despite stellar hit charts.

### 16.1. Three Quality Axes to Measure Together

| Quality Axis | Metrics | Question |
| --- | --- | --- |
| **Performance** | Cache hit rate, lookup latency, p95/p99 | Is caching making the API faster? |
| **Load shedding** | Origin calls/s, retries, CPU/I/O, bytes | Is caching truly shielding the source? |
| **Correctness / freshness** | Stale served, invalidation lag, version regressions | Is served data accurate and fresh enough? |

**Never inflate hit numbers by pushing TTLs past business SLAs.**

### 16.2. Two Tiers Holding Different Versions

Suppose:

```text
L1 Caffeine pod A: Product v41
L2 Redis:          Product v42
Database:          Product v42
```

An L1 hit skips L2 and returns v41. L1 hit counters tick up, yet it was a **stale hit**.

Coordinate invalidations across L1 and L2, or validate generations/versions on reads. When relying on broadcast events, remember offline pods miss notifications. Short L1 TTLs bound age without creating strong consistency by themselves.

### 16.3. L2 Hits Can Be Negative Results

If Redis cached `NOT_FOUND` before an entity was created, L2 hits return wrong 404s until CREATE invalidation clears it. Separate positive vs. negative hits and track:

- Negative cache hit rate.
- False `NOT_FOUND` rate via source audits.
- Invalidation lag after CREATE/RESTORE.
- Dedicated negative TTLs.

**Hit rates must pair with freshness.** Cache providers never infer business dependencies automatically.

## 17. Dashboards and Conditional Alerting

A multilevel dashboard should answer at least:

1. **Total logical lookups/s** and real request counts reaching each tier.
2. **L1 hit rate** over L1 lookups.
3. **L2 conditional hit rate** over L2 queries, alongside **L2 error rate**.
4. **L2 absolute hit share** over total logical lookups.
5. **Overall hit rate** over eligible logical lookups.
6. **Origin RPC QPS**, origin latency/timeouts, and retries.
7. **End-to-end p50/p95/p99 latency** broken down by `served_by`.
8. **L1/L2 evictions, memory, TTLs, and invalidations**.
9. **Stale served / invalidation lag** and version checks.
10. **Per-instance/region/tenant tiers** to expose hotspots and skew.

### 17.1. Conditional Alert Examples

Avoid one-size-fits-all static thresholds. Define correlated conditions:

- Sharp L1 hit drop **paired with rising Redis QPS**: investigate eviction, cold pods, TTLs, or key cardinality.
- Conditional L2 hit drop **paired with rising origin QPS**: investigate Redis memory/eviction, invalidation, Redis errors, or access-pattern shifts.
- Flat overall hit rate **paired with rising p99**: check Redis latency, slow origins, lock contention, network jitter, or `served_by` mix shifts.
- Rising L2 error rate: dedicated Redis alert; never hide errors inside a `hit|miss`-only denominator.
- High hit rate paired with **stale served exceeding budget**: treat as a **correctness incident**, not a cache win.
- Noisy rates during low traffic: require minimum request volume before alerting.

Combine `rate`, `increase`, error rates, latency, and duration thresholds so transient 1-second blips do not page on-call.

## 18. Metric-Driven Troubleshooting Guide

| Observation | Causes to Investigate | Data to Cross-Check |
| --- | --- | --- |
| L1 hits drop, conditional L2 hits stay high | L1 cold start, short TTL, undersized L1 | Pod restarts, evictions, working set, Caffeine stats |
| L1 hits high, L2 barely queried | L1 absorbs nearly all traffic | L2 absolute share, Redis memory/cost justification |
| L1 healthy, conditional L2 hits drop | Redis eviction, key mismatch, invalidation | Redis `used_memory`, `evicted_keys`, TTLs |
| L1 low, L2 low, origin QPS high | Both tiers cold, scan workloads, high churn | Key cardinality, invalidations, traffic mix |
| High overall hit, poor p99 | Slow origin tail, Redis latency, lock waits | Histograms by `served_by`, source latency |
| High Redis `keyspace_hits`, low L2 hit | Redis serving other apps/metadata | App adapter counters, `INFO`, keyspace mix |
| High hits yet stale data served | Flawed invalidation/TTL/versioning | Stale served, `sourceVersion`, event lag |
| Origin QPS far below L2 misses | Single-flight merging duplicate loads | `singleflight_joined`, loader attempts |
| Origin QPS far above L2 misses | Retries, background refreshes, bypasses, L2 errors | Origin RPC attempts, background job metrics |
| Healthy fleet hit rate, one slow pod | Skewed traffic, cold L1, local errors | Per-pod counters, per-instance p99 |

One signal alone rarely pinpoints root cause. For example, a **drop in conditional L2 hit rate** can happen because L1 got *better* at retaining hot keys, leaving harder tail lookups for L2—inspect **L2 attempts** and **L2 absolute hit share** before blaming Redis.

## 19. Testing Metrics and Controlled Experiments

### 19.1. Verifying Counters with Deterministic Lookups

Build a test harness running:

```text
100 logical lookups:
  60 L1 HIT
  40 L1 MISS -> L2
      30 L2 HIT
      10 L2 MISS -> origin
```

Expect:

```text
L1 hit rate             = 60/100 = 60%
L2 conditional hit rate = 30/40  = 75%
L2 absolute hit share   = 30/100 = 30%
Overall hit rate        = 90/100 = 90%
Origin-path share       = 10/100 = 10%
```

Verify additive identities:

```text
N  = H1 + M1
M1 = H2 + M2
N  = H1 + H2 + M2
```

These identities apply strictly to clean hit/miss cases without bypasses or errors. Production harnesses must cover exception, timeout, and fallback branches too.

### 19.2. Test Matrix

| Scenario | Passing Criteria |
| --- | --- |
| L1 hit | Increments 1 L1 hit; zero L2 lookups or origin calls |
| L1 miss, L2 hit | Increments L1 miss, L2 hit, `served_by=L2` |
| Both miss | Increments L1 miss, L2 miss, origin path |
| L2 timeout, DB fallback | `L2 result=error`, origin calls rise, no fake L2 miss |
| Three origin retries | 1 logical miss yet 3 origin RPC attempts |
| Single-flight with 100 waiters | Origin RPC does not multiply 100×; waiters counted separately |
| Explicit cache bypass | Population and bypass labels isolated; clean denominator |
| Background refresh/prewarm | Isolated from user-visible hit rate or tagged by workload |
| Negative cache hit | Separates `not_found` from `FOUND`; errors never cached as `NOT_FOUND` |
| Freshly restarted L1 | Cold start visible per pod; fleet aggregates raw counters |
| Shared Redis across apps | Global `INFO` never reported as app-specific L2 hit rate |
| Multi-node Redis Cluster | Aggregated across shards consistently |
| L1 TTL shorter than L2 | L1 miss / L2 hit works without extending freshness improperly |
| L2 RAM eviction | L2 misses and origin QPS rise coherently |
| Multi-tier invalidation | Hit rate may dip while freshness stays within SLA |
| Zero L2 traffic | Conditional L2 hit rate renders `N/A`, no divide-by-zero |
| Low-traffic pod | Fleet rate properly weighted; never unweighted pod average |
| End-to-end p95/p99 | Computed from full-path histogram, not averaged per-tier quantiles |
| Freshness violation | Stale hits explicitly tracked, never masked by high hit rates |

### 19.3. Load Testing in a Controlled Environment

1. Start with cold caches, fixed pod count, RAM caps, and TTLs.
2. Generate known hot-set and cold-key workloads.
3. Measure `N, H1, M1, H2, M2` and verify formula identities.
4. Warm L1; observe L1 hits climb and L2 attempts drop.
5. Shrink L1 capacity to induce eviction; measure L2 absolute share and Redis QPS shifts.
6. Inject Redis L2 timeouts; inspect L2 error rates and origin fallbacks.
7. Enable single-flight; measure loader attempts and origin RPCs independent of miss counts.
8. Inject DB mutations and invalidations; measure stale served and propagation lag.
9. Scale pods unevenly and skew traffic; verify counter-summed fleet aggregation.
10. Compare p95/p99, CPU, network bytes, and origin costs across configurations.

Never declare 99% hits optimal unless source QPS, p99 latency, and stale violations were measured simultaneously.

## 20. Case Study Exercise

A catalog service runs Caffeine L1 across **4 pods**, shared Redis L2, and a database. Over 10 minutes, each pod receives different lookup volumes:

| Pod | L1 Lookups | L1 Hits | L1 Misses / L2 Attempts | L2 Hits | L2 Misses |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 50,000 | 45,000 | 5,000 | 4,000 | 1,000 |
| B | 30,000 | 21,000 | 9,000 | 7,200 | 1,800 |
| C | 15,000 | 9,000 | 6,000 | 5,100 | 900 |
| D | 5,000 | 1,000 | 4,000 | 3,200 | 800 |
| **Total** | **100,000** | **76,000** | **24,000** | **19,500** | **4,500** |

Assume all lookups flow L1 then L2 on miss, zero errors/bypasses, and measurements share **the exact same population**.

**Questions:**

1. What is the fleet-wide L1 hit rate?
2. What is the fleet-wide conditional L2 hit rate?
3. What is the fleet-wide L2 absolute hit share?
4. What are the overall hit rate and origin-path share?
5. Why shouldn't you take the simple average of the four pods' L1 hit percentages?
6. Which pod has the lowest L1 hit rate? Give hypotheses and list what else to measure.
7. If Redis times out on 1,000 L1 misses that fall back cleanly to the DB, should those 1,000 count as L2 misses?
8. If 4,500 double misses produce only 1,000 origin RPCs thanks to single-flight, what is `origin RPC / logical lookup`? Does it equal `origin-path share`?
9. If a background prewarm job issues 10,000 Redis GETs outside user traffic, how should it enter user-visible hit rates?
10. If overly long L1 TTLs cause 5,000 requests to serve stale prices, does a 95% overall hit rate prove the system is healthy?
11. If origin p99 is 600 ms and L1 p99 is 1 ms, can system p99 be calculated as a weighted average?
12. Propose 6–8 metrics for a dashboard covering hit rates, speed, and correctness.

**Reference Answers:**

- `L1 hit = 76,000 / 100,000 = 76%`.
- `L2 conditional hit = 19,500 / 24,000 = 81.25%`.
- `L2 absolute hit share = 19,500 / 100,000 = 19.5%`.
- `Overall hit = (76,000 + 19,500) / 100,000 = 95.5%`; `origin-path share = 4,500 / 100,000 = 4.5%`.
- Pods handle unequal traffic; use **summed hits / summed lookups**, never unweighted percentage averages.
- Pod D has the lowest L1 hit (`1,000 / 5,000 = 20%`). Check cold starts, cache size, TTLs, evictions, key skew, recent deploys, and traffic volume.
- No: those are **L2 errors**, not valid misses; count separately and track origin fallbacks.
- `1,000 / 100,000 = 1%` origin RPCs per logical lookup—distinct from the `4.5%` origin-path share due to request coalescing.
- Separate background refreshes/prewarms from user lookups or tag workload source; never mix them into user-visible denominators.
- No: measure stale served counts, invalidation lag, source versions, and hard freshness SLAs.
- No: percentiles of mixed distributions must come from end-to-end histograms/observations.
- Good choices: logical lookup QPS, L1 hit rate, conditional/absolute L2 hit rates, overall hit rate, origin RPC QPS, p95/p99 latency, L2 errors, evictions/memory, and stale violations.

## Key Takeaways

**The hardest part of measuring multilevel caches is picking the right denominator.** L1 hit rate normally divides by all lookups entering L1, whereas conditional L2 hit rate divides **strictly by L1 misses that queried L2**. To combine tiers, convert L2 into its absolute share of total lookups: `overall = h1 + (1 - h1) × h2`, where `h2` is conditional. Track **L2 absolute share** to see how much traffic Redis actually serves, and aggregate across pods using **total hits / total attempts** rather than averaging pod percentages. Separate cache hits, negative hits, L2 errors, bypasses, single-flight coalescing, background refreshes, and origin retries to avoid misleading dashboards; reconcile Caffeine stats and Redis `INFO` against application instrumentation. Finally, hit rate captures only one facet of performance: always inspect **origin QPS, p95/p99 latency, memory/evictions, TTL/invalidation, and freshness/correctness** before concluding a cache tier pays off.
