# Cache Avalanche and Staggering Data Expiration

## Learning Objectives

After this lesson, you will be able to:

- Explain why mass cache expiration can overload a database even while Redis operates normally.
- Distinguish cache avalanche from single-key cache stampede and missing-data cache penetration.
- Design randomized expiration lifetimes (*TTL jitter*) while bounding staleness and memory cost.
- Apply TTL jitter when writing to Redis from Java, alongside load limits, reload coordination, and graceful degradation.
- Verify effectiveness through cache miss metrics, database traffic, latency, and load tests.

## 1. What Is a Cache Avalanche?

A **cache avalanche** occurs when a massive wave of requests normally served by Redis hits the backing system simultaneously. If the database or origin service lacks capacity to absorb the surge, query queues, latency, and error rates spike sharply, cascading to dependent APIs.

Two common triggers:

1. **Many keys expire around the same time.** For instance, a job loads 100,000 products into Redis at 12:00 with an identical `TTL = 1,800 seconds`. Around 12:30, those keys expire together. Initial requests across many products must query the database inside the same narrow window.
2. **Redis becomes temporarily unavailable.** Connection drops, cluster failures, network partitions, or memory pressure push traffic onto the origin at once—even if key TTLs were staggered.

```mermaid
flowchart TD
    A[Users send many requests] --> B{Can Redis serve them?}
    B -->|Cache hit| C[Return fast response]
    B -->|Mass miss or Redis error| D[Many requests hit origin]
    D --> E{Origin has capacity?}
    E -->|Yes| F[Controlled cache repopulation]
    E -->|No| G[Latency spikes, timeouts, cascading errors]
```

Suppose an API handles 8,000 requests/second with a 95% cache hit rate, leaving the database with a small share. If nearly all needed keys expire together, the database can suddenly face most of those 8,000 requests/second. Actual load depends on key popularity skew, duplicate-request coalescing, and current traffic.

### Distinguishing Three Commonly Confused Phenomena

| Phenomenon | Primary Symptom | Core Mitigation |
|---|---|---|
| **Cache avalanche** | Many keys miss together or the Redis tier fails | Stagger TTLs, batch warm-up, rate limiting, origin protection |
| **Cache stampede / hot-key breakdown** | Many requests concurrently miss **one hot key** upon expiry | Per-key rebuild coalescing (*singleflight*), distributed locks, conditional stale serving |
| **Cache penetration** | Repeated lookups for keys absent in both cache and origin | Negative caching, input validation, membership filters where appropriate |

An avalanche often triggers many concurrent stampedes: thousands of keys expire together while several hot keys spark intense rebuild contention.

## 2. Redis TTL and How Synchronized Expirations Happen

TTL governs how long a key lives. In Redis, set value and expiration atomically in `SET`:

```redis
SET product:v1:42 sample-json EX 1800
TTL product:v1:42
PTTL product:v1:42
```

- `EX 1800`: 1,800-second lifetime (30 minutes).
- `TTL`: remaining seconds; `PTTL`: remaining milliseconds.
- `TTL` returns `-2` if absent, `-1` if present without an expiration.

Redis expires keys lazily on access and actively via periodic background sweeps. Hence **do not assume keys are physically freed at the exact same millisecond**. From the application's standpoint, however, expired keys stop yielding hits, so mass misses still hit together.

Operations that accidentally synchronize TTLs include:

- Bulk-loading tens of thousands of keys at startup with identical `EX 1800`.
- Running an hourly batch job refreshing the entire catalog at the top of the hour.
- Deploying multiple instances together that rebuild identical key groups with the same TTL.
- Flushing a cache region and repopulating at once, aligning future expiration timestamps.

**Write note:** overwriting with `SET` without an expiration strips the existing TTL (unless using a TTL-preserving option). Splitting `SET` and `EXPIRE` leaves a crash window creating immortal keys. Always write values **with TTL in a single command**.

## 3. Staggering Expiration with TTL Jitter

Idea: instead of giving every key the same lifetime `T_base`, add an individualized offset per write or key.

With **additive jitter**:

\[
T_i = T_{base} + U(0, \Delta)
\]

where `T_i` is the `i`-th key's TTL, `T_base` is the base TTL, `Δ` is max spread, and `U(0, Δ)` is uniformly distributed between `0` and `Δ`.

For example, caching products for **at least 30 minutes and at most 40 minutes**:

```text
Base TTL        = 1,800 seconds
Max jitter      =   600 seconds
Effective TTL   = 1,800 + random(0..600) seconds
                = 30 to 40 minutes
```

If 120,000 keys load at once with roughly uniform jitter across 600 seconds, theoretical expirations average `120,000 / 600 = 200 keys/second` over the spread window instead of spiking at one point. **This does not mean 200 database queries/second**: some keys are never read again, others take thousands of hits, reloads may coalesce, and hot keys skew traffic.

Two common variants:

| Policy | TTL Range | Strengths and Trade-offs |
|---|---|---|
| `T_base + random(0, Δ)` | `T_base` to `T_base + Δ` | Never shortens minimum cache duration; data can be staler than `T_base` |
| `T_base + random(-Δ, +Δ)` | `T_base - Δ` to `T_base + Δ` | Centered around target TTL; some keys expire earlier, requiring `T_base > Δ` |

Choose based on freshness limits and hit-rate targets. If business rules forbid data older than 30 minutes, `30 + random(0..10) minutes` **violates that constraint**; lower the base TTL, tighten jitter, or trigger proactive invalidation on origin changes.

### Choosing a Reasonable Jitter Range

No single percentage fits all systems. Start with a few percent up to tens of percent of the base TTL, then tune using telemetry:

1. **Allowed staleness:** maximum TTL must respect business limits. If price changes require quick visibility, trigger event-based invalidation rather than relying purely on TTL.
2. **Origin capacity:** spread must be wide enough that overlapping hot-key reloads stay within database budgets.
3. **Traffic skew:** spreading key counts evenly does not spread request volume evenly; analyze top hot keys separately.
4. **Memory cost:** extending TTLs keeps objects in Redis longer, raising RAM usage and eviction risk near memory ceilings.

Jitter effectively solves **synchronized TTLs**. It neither protects against total Redis outages nor stops concurrent requests from piling onto a single missed key.

## 4. Java Implementation Example with Redis

Suppose a Java service uses Spring Data Redis to store product JSON. Each write picks a 30–40 minute TTL and passes it directly into `set`:

```java
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.ThreadLocalRandom;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductCacheWriter {
    private static final long BASE_TTL_SECONDS = Duration.ofMinutes(30).getSeconds();
    private static final long JITTER_SECONDS = Duration.ofMinutes(10).getSeconds();

    private final StringRedisTemplate redis;

    public ProductCacheWriter(StringRedisTemplate redis) {
        this.redis = Objects.requireNonNull(redis);
    }

    public void putProduct(String productId, String productJson) {
        Objects.requireNonNull(productId, "productId");
        Objects.requireNonNull(productJson, "productJson");

        // nextLong(bound) returns an integer in [0, bound).
        long jitter = ThreadLocalRandom.current().nextLong(JITTER_SECONDS + 1);
        long ttlSeconds = BASE_TTL_SECONDS + jitter;

        String key = "product:v1:" + productId;
        redis.opsForValue().set(key, productJson, Duration.ofSeconds(ttlSeconds));
    }
}
```

This `StringRedisTemplate` snippet focuses solely on TTL policy; `productJson` should be cleanly formatted and serialized by the app layer. Setting value and TTL together avoids leaving non-expiring keys if the process stops between `SET` and `EXPIRE`.

Inspect actual TTLs after writing keys:

```redis
TTL product:v1:42
TTL product:v1:43
TTL product:v1:44
```

Results differ by write time and jitter; do not expect exact configured numbers because Redis counts down continuously. In production, centralize TTL bounds in configuration and test unit conversions to avoid mixing seconds and milliseconds.

**Separate TTLs by dataset:** hot keys, strict-freshness items, *negative cache* markers, and static metadata often need distinct policies. Never force everything onto one TTL merely because it shares Redis.

## 5. Protecting the System When Wide Misses Still Happen

Staggering TTLs is one layer of defense. Resilient designs also handle concurrent misses, cold starts, Redis outages, and slow databases.

### 5.1. Coalescing Rebuilds per Key

When concurrent requests miss `product:v1:42`, only one should query the origin and repopulate the cache at a time; others wait within a budget, re-read cache, or fall back to allowed stale values.

```text
GET cache:key
  ├─ HIT  -> return result
  └─ MISS -> try acquiring rebuild ownership for cache:key
              ├─ Acquired: re-check cache -> query DB -> SET with jittered TTL
              └─ Not acquired: bounded short wait -> re-read cache
                               -> on timeout, return controlled error/degradation
```

Inside one JVM, use per-key *singleflight*. Across instances, use a distributed Redis lock via `SET lock:key token NX PX 5000` when Redis is healthy. Choose an appropriate lease, re-check cache after locking, and **release only if the token still matches** atomically (e.g., Lua). If loads can outlast the lease, add renewal or version checks so stale loaders cannot overwrite newer results. When Redis itself is unreachable, Redis locks cannot shield the DB; enforce load limits inside the application or gateway.

### 5.2. Controlled Cache Warming

Before major traffic events or right after service startup, proactively warm top-accessed keys. Split work into rate-limited batches and apply per-key TTL jitter. Preloading 100,000 keys in one second with fixed TTL merely postpones the avalanche to the next expiry cycle.

Prioritize real demand (e.g., top 1,000 products), monitor memory consumption, and throttle or pause if the database nears capacity. Re-warming after a Redis recovery must likewise be rate-limited.

### 5.3. Conditional Stale Serving

For data tolerating minor lag, use **stale-while-revalidate**: separate *fresh* and *stale* deadlines, returning stale values during a short grace window while one background worker refreshes. Product descriptions may tolerate several minutes of lag; authorization, checkout inventory, and transaction pricing require stricter consistency rules.

Physical Redis TTL must exceed the *fresh* deadline so stale entries remain retrievable. Once Redis deletes an expired key, stale data can no longer be read from it. Embed fresh-until metadata in the payload or use two-tier caching with explicit maximum staleness.

### 5.4. Load Limiting and Graceful Degradation

During sharp miss spikes or Redis outages, the system can:

- Use *rate limiting*, bounded queues, and concurrent DB query caps to stop cascading overload.
- Enforce timeouts and *circuit breakers* to avoid piling up waiting connections, paired with business-appropriate fallback responses when circuits open.
- For suitable data, use a bounded local L1 cache with clear TTL and invalidation rules; note instances may observe slightly different versions.
- Return degraded responses (e.g., hiding non-essential product recommendations) or controlled errors when correctness cannot be guaranteed, rather than dumping all traffic onto the database.

**Never** let every request bypass failing Redis straight to an unthrottled database: that directly turns a cache outage into a database outage.

## 6. Designing a Policy for a Realistic Scenario

Consider a catalog read API with these parameters:

| Component | Illustrative Decision | Rationale |
|---|---|---|
| Redis key | `product:v1:{id}` | Clean grouping and controlled schema evolution |
| Base TTL | 30 minutes | Cuts DB reads for slowly changing info |
| Jitter | Add random 0–10 minutes | Spreads expiration if products were batch-loaded |
| Data requiring prompt updates | Invalidate or update key on product-edit events | Avoids waiting for TTL on critical changes |
| Ultra-hot keys | Per-key rebuild coalescing | Stops concurrent requests from rebuilding one record |
| Post-restart / empty cache | Warm top products at bounded rate | Prevents launch-time load spikes |
| Redis unavailable | Cap origin queries; degrade non-essential features | Shields DB when jitter no longer helps |

If real-time checkout pricing exists, separate it from the 30–40 minute catalog cache. Never assume a cached display price up to 40 minutes old is valid for charging customers.

## 7. Measuring and Verifying Effectiveness

Evaluate related metrics together per service over short windows:

| Category | Metrics | How to Read Signals |
|---|---|---|
| Cache | Hit/miss by API and key group, hot-key misses | Broad multi-group miss spikes suggest avalanche; single-key spikes suggest stampede |
| Redis | `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys` | Cumulative counters; compute deltas over time. Rising `evicted_keys` indicates memory pressure, not TTL expiry |
| Database | QPS, active connections, wait times, CPU, query p95/p99 | Checks whether miss spikes saturate the origin |
| Application | p95/p99 latency, timeouts, error rate, rebuild waiter count | Measures real user impact and throttling behavior |
| Memory | Redis `used_memory`, eviction rate | Detects excessive jitter keeping unneeded keys or evicting hot ones |

Quick Redis CLI checks:

```redis
INFO stats
INFO memory
TTL product:v1:42
```

Overall hit ratio over an interval equals `Δkeyspace_hits / (Δkeyspace_hits + Δkeyspace_misses)` when non-zero. Because these counters span all apps sharing Redis, **also track service-level hit/miss** to pinpoint struggling endpoints. `expired_keys` does not equal missed requests; never infer DB QPS directly from expired key counts.

### Suggested Load Test Plan

1. **Control baseline:** load test keys with a fixed TTL, replay realistic hot/cold traffic, and capture hit/miss, DB QPS, and latency across expiration.
2. **With jitter:** repeat with identical keys, traffic, resources, and base TTL + jitter. Compare **peak** misses/s, DB QPS, and p99 rather than hourly averages.
3. **With full protection:** enable hot-key singleflight, rebuild concurrency caps, and batched warm-up; confirm DB load stays within budget.
4. **Simulated Redis outage in staging:** confirm controlled degradation/errors, bounded timeouts, and intact DB connection pools.
5. **Freshness check:** mutate origin data before max TTL; measure propagation lag and confirm event invalidation on freshness-sensitive items.

Define pass criteria upfront from capacity benchmarks: e.g., DB QPS below tested ceiling, API p99 within SLO, no prolonged timeout spikes, and no unexpected eviction surges. Never claim jitter alone guarantees those targets.

## 8. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assigning one fixed TTL to batch-loaded data | Keys expire together | Add per-key jitter and stagger warm-up schedules |
| Choosing jitter too narrow for load and traffic rate | Miss peaks remain clustered | Measure miss distribution and widen spread within freshness limits |
| Setting max TTL too high | Stale data and higher RAM cost | Bound max TTL by freshness rules; invalidate on updates |
| Overwriting with `SET` without TTL after creation | Keys can live indefinitely | Always set value and TTL atomically; alert on unexpected `-1` TTLs |
| Extending TTL on every read unintentionally | Hot keys never expire, masking updates | Separate fixed TTL from *sliding expiration*; enforce deliberately |
| Adding jitter only while leaving miss DB reads unthrottled | Stampedes and Redis outages still crush DB | Add coalescing, rate limits, timeouts, and circuit breakers |
| Enabling stale serving on every endpoint | Invalid or sensitive data served stale | Classify by risk and enforce per-dataset stale limits |
| Re-warming entire cache instantaneously post-outage | Triggers origin query and memory spikes | Warm prioritized batches at bounded rates |

## 9. Self-Check Questions

**1. We added 0–10 minutes of jitter to a 30-minute TTL—why can the database still overload?**

Redis might go down, too many hot keys can miss concurrently, or per-key request volume exceeds rebuild capacity. Jitter only spreads expiration timestamps; you still need rebuild coalescing and origin rate limits.

**2. A key exists in Redis, yet `TTL` returns `-1`. What does that mean?**

The key has no expiration. Check whether writes omitted TTL or overwrote it via `SET` without an expiry option; non-expiring keys risk permanent staleness and RAM bloat.

**3. Should we set `TTL = 60 minutes + random(0..30 minutes)` for data that must stay fresh within 60 minutes?**

No. Actual TTL can reach 90 minutes. Cap max TTL inside the freshness bound or add proactive invalidation on source updates while verifying business consistency rules.

## Key Takeaways to Apply

Redis cache design must answer three questions together: **when keys expire**, **who rebuilds a missed key under concurrency**, and **how the service behaves when Redis or the origin fails**. TTL jitter solves the first by breaking synchronized expirations; coalescing, controlled warming, load shedding, and explicit staleness handling cover the rest. Validate with real load graphs and freshness bounds—not just seeing varied TTL numbers.
