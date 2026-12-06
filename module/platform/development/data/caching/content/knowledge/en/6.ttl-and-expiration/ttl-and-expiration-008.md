# Adding Randomness to TTL to Prevent Simultaneous Expiration

## 1. Why Randomize TTL?

In **DATA_CACHING** systems, caching lowers latency and load on authoritative data sources by retaining previously read or computed results. However, if many cache keys are loaded around the same time and share a fixed **time to live (TTL)**, they can also expire around the same time. As those keys continue to be accessed, many requests simultaneously shift from the cache to the database or origin API.

Many keys expiring in a single wave can create an **expiration wave**. It spikes cache miss rates, response times, and origin queries over a short interval. **TTL jitter** is a technique that adds a controlled amount of variation to each cache entry's TTL so expiration times spread out over time.

For example, a freshly deployed application warms **6,000 keys** at 10:00:00. With a fixed **120-second** TTL, those entries will reach expiration together around 10:02:00. If users continuously read them, the system may have to reload massive amounts of data in a single burst.

If keys receive random TTLs within **90–120 seconds**, expiration timestamps spread from roughly 10:01:30 to 10:02:00. Each key still has a finite lifetime, yet the expected number of keys expiring in any single moment is lower.

~~~mermaid
flowchart LR
    subgraph F["Fixed TTL"]
      F1["Many keys loaded together"] --> F2["All TTL = 120 seconds"]
      F2 --> F3["Clustered expiration"]
      F3 --> F4["Burst of MISSes and source queries"]
    end
    subgraph J["Jittered TTL"]
      J1["Many keys loaded together"] --> J2["Each key assigned a different TTL"]
      J2 --> J3["Expirations spread across times"]
      J3 --> J4["Reload load distributed"]
    end
~~~

Key distinction: **TTL jitter solves synchronized expiration across many keys; it does not by itself resolve many concurrent requests missing a single ultra-hot key**. The latter is a form of **cache stampede** requiring load coordination such as single-flight, appropriate locking, or proactive refresh.

## 2. Nature of TTL: A Copy's Lifetime, Not a Source Update Schedule

A copy loaded at time **t** with TTL **T** is normally considered expired around **t + T** per cache rules. The cache may physically clean the entry later, but proper read operations must not treat an expired value as a hit.

Separate three concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **TTL** | Maximum lifetime of a write/load under cache policy | An entry is stored for 108 seconds |
| **Expiration** | Point when entry expires and stops being used as a valid copy | Value loaded at 10:00 expires around 10:01:48 |
| **Eviction** | Entry removed due to resource limits or capacity policy | Caffeine drops entries to maintain item limit; Redis can drop keys under memory pressure |

A key can be evicted **before** its TTL ends. Conversely, TTL expiring **does not** force the cache to proactively load a new version right away: under cache-aside, only when a subsequent read arrives and misses does the application return to the authoritative source to reload.

TTL also does not automatically guarantee the latest data. For example, a copy loaded at 10:00 with a 120-second TTL while the source changes at 10:00:10 can remain stale until the cache is invalidated or expires. If the business requires seeing new data immediately after writes, design **post-commit invalidation**, data versioning, suitable consistency mechanisms, or reading the authoritative source at decision points.

In this lesson, jitter's purpose is to spread **expiration times counted from cache write**, while keeping TTL within allowed freshness bounds.

## 3. How to Calculate TTL Jitter

### 3.1. Negative (Downward) Jitter: Keeping TTL Within the Upper Bound

Let **T_max** be the maximum configurable TTL and **J** be the jitter amplitude. Each time a key loads, pick a random number **X** in the range 0 to J:

\[
X \sim U(0,J), \qquad T_{\text{actual}} = T_{\max} - X
\]

Where **U** denotes a uniform distribution. When implementing with whole seconds, draw uniformly over integers from 0 to J inclusive. Basic condition:

\[
0 \le J < T_{\max}
\]

With **T_max = 120 seconds**, **J = 30 seconds**:

\[
T_{\text{actual}} \in [90,120]\ \text{seconds}
\]

Each key gets a TTL at **SET / put / load**; **GET** calls do not resample randomness unless the system deliberately uses an access-based expiration policy.

**Why subtract?** If the 120-second max TTL was chosen from the data's staleness bound, adding random time up to 150 seconds extends copy age past the planned budget. Downward jitter keeps configured TTL at or below 120 seconds, trading off slightly earlier expiration for some keys.

Note: even a 120-second TTL does not prove real staleness is capped at 120 seconds from source updates. Read/write races can reload old values after invalidation; multi-tier systems can hold unremoved copies. Business freshness limits must be verified across **the entire data path**.

### 3.2. Positive (Upward) Jitter: Use Only When Extending TTL Is Permitted

Another option is:

\[
T_{\text{actual}} = T_{\min} + U(0,J)
\]

TTL then falls between **T_min** and **T_min + J**. This fits when **T_min** is genuinely a minimum TTL and every value in the higher range is acceptable to the business.

If **T_min** is meant as the "maximum allowed TTL," adding will violate freshness requirements. Before applying, name the threshold clearly: **maximum cache age boundary**, **target TTL**, or **minimum boundary**.

### 3.3. Symmetric Jitter Around a Target TTL

If **T_target** is the desired mean TTL and the business allows both shorter and longer lifetimes:

\[
T_{\text{actual}} = T_{\text{target}} + U(-J,+J)
\]

For instance, around 120 seconds with J = 15 seconds produces 105–135 seconds. This keeps the average near target, yet is **unsuitable** if 120 seconds is a hard upper bound.

### 3.4. Choosing Distribution and Time Units

A **uniform** distribution is usually sufficient to start because it is easy to explain, observe, and test. Other distributions may be used if traffic patterns or business deadlines call for them, though actual TTL distributions must be evaluated rather than just algorithm names.

If **N** keys are created nearly together and jitter spreads uniformly over **W** seconds, the expected number of keys *reaching expiration* each second is roughly:

\[
E[\text{expiring keys/second}] \approx \frac{N}{W}
\]

With 6,000 keys and a 30-second spread window, expectation is close to **200 keys reaching expiration per second** instead of 6,000 concentrated at one timestamp. This is **not** a guaranteed DB queries/second number: a key causes source load only if requested after expiration, and a single hot key can cause many duplicate loads without request coalescing.

Uniform distribution is a statistical result, not a guarantee that every single second is identical. With few keys, random jitter can still cluster; with many keys, distribution is usually smoother.

## 4. Choosing Jitter Amplitude Without Breaking Freshness Requirements

**Jitter is an intentional trade-off:** the wider the range, the lower the risk of keys expiring simultaneously, yet average TTL also shifts and hit rate can dip.

With downward jitter and a continuous uniform distribution, average TTL is:

\[
E[T_{\text{actual}}] = T_{\max} - \frac{J}{2}
\]

If **T_max = 120 seconds**, **J = 30 seconds**, average TTL is roughly **105 seconds**, a **12.5%** reduction compared to fixed 120-second TTL. This **does not equal** a 12.5% hit rate drop because hit rate also depends on per-key access distribution, eviction, reloads, and invalidations.

| Illustrative Config | Possible TTL Range | Approximate Mean TTL | Trade-Off |
| --- | --- | --- | --- |
| 120 seconds, J = 0 | 120 seconds | 120 seconds | No dispersion of expiration timestamps |
| 120 seconds, J = 12 seconds | 108–120 seconds | 114 seconds | Small variance, minimal mean TTL drop |
| 120 seconds, J = 30 seconds | 90–120 seconds | 105 seconds | Wider spread, some earlier reloads |
| 120 seconds, J = 60 seconds | 60–120 seconds | 90 seconds | Can significantly raise misses for infrequently accessed data |

These figures are calculation examples, **not** a recommendation to fix J across every system.

Sensible decision sequence:

1. Identify data type, authoritative source, source-change rules, and **acceptable staleness**.
2. Pick **T_max** within the business TTL limit; if strong consistency is required, never rely on TTL for correctness.
3. Estimate the scale of keys loaded together: post-deployment, warm-ups, data imports, multi-node startups, or batch refresh endings.
4. Pick a trial J just wide enough to spread expiration timestamps, always keeping **T_min = T_max - J > 0**.
5. Measure TTL distribution, hits/misses, source load rate, and user latency; tune from observations rather than a single formula.

Avoid arbitrarily large jitter on very short TTLs: 25-second jitter on a 30-second TTL can render many entries barely reusable. Items with different freshness or safety requirements should have **separate TTL policies**, such as product details, aggregated lists, and "not found" results.

## 5. Where to Add Jitter in the Cache-Aside Flow

The most natural place to assign TTL jitter is **when writing the value into cache after a cache miss**, not on every read:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Caller
    participant S as Service
    participant C as Cache
    participant D as Authoritative source
    U->>S: Read product:tenant7:42
    S->>C: GET key
    alt Cache HIT
      C-->>S: Unexpired copy
      S-->>U: Return result
    else Cache MISS
      C-->>S: No valid value
      S->>D: Read authoritative data
      D-->>S: Fresh value
      S->>S: TTL = 120 - random(0..30) seconds
      S->>C: SET key, value, TTL
      S-->>U: Return result
    end
~~~

Technology-agnostic pseudocode:

~~~text
function ttlWithJitter(maxTtlSeconds, jitterSeconds):
    require maxTtlSeconds > 0
    require 0 <= jitterSeconds < maxTtlSeconds
    offset = randomIntegerInclusive(0, jitterSeconds)
    return maxTtlSeconds - offset

function readProduct(key):
    value = cache.get(key)
    if value exists and is valid:
        return value

    fresh = sourceOfTruth.load(key)
    if fresh exists:
        ttl = ttlWithJitter(120, 30)
        cache.set(key, fresh, ttl)
    return fresh
~~~

In this model, if two requests miss and load the same key concurrently, they can still query the DB together; TTL jitter does not solve that race. To reduce duplicate misses on the same key, add single-flight, locks with timeouts, synchronous provider loading, or authoritative source protection as needed.

### Per-Key Jitter or Per-Write Jitter?

**Random per write** is easy to understand: each value creation/refresh draws a TTL. The same key across two loads may receive different TTLs. For systems with many keys, this works well enough to break up batch-load synchronization.

**Deterministic per-key jitter** computes an offset from a hash of the key and reuses it across loads. This makes expected TTLs reproducible when debugging and avoids generating random numbers per write. However:

- If keys have poor hash distribution or few keys exist, expirations can still cluster.
- If there is one very hot key, a fixed per-key offset does not solve multiple requests missing simultaneously.
- If data is regularly batch-reloaded at the same timestamp, a good hash disperses by key; if loads happen independently, per-write randomness also works well.

Pick one testable strategy and apply it consistently. Never accidentally draw one random value **once at application startup** and apply it to every key: that is merely a new instance-wide fixed TTL, which can still make all entries on that instance expire together.

## 6. Redis: Setting Randomized TTL Per Key

Redis supports **key-level** TTLs. When cache-aside loads data, the service computes the TTL first and passes it into the write command:

~~~redis
SET product:v1:tenant7:42 '{"id":42,"name":"Sample Product"}' EX 108
TTL product:v1:tenant7:42
~~~

Here **108** is a TTL sampled from 90–120 seconds. The **TTL** command returns remaining time in seconds; the output counts down over time. In the application, set **both value and TTL in one expiration-supporting operation** to prevent writing a key and forgetting to attach expiration.

With Java and **Spring Data Redis**, you can build a TTL selector and use **StringRedisTemplate**:

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class CacheTtlPolicy {
    private CacheTtlPolicy() {}

    // Example: max TTL 120 seconds, downward jitter up to 30 seconds.
    public static Duration ttlWithNegativeJitter(
            long maxTtlSeconds, long jitterSeconds) {
        if (maxTtlSeconds <= 0
                || jitterSeconds < 0
                || jitterSeconds >= maxTtlSeconds) {
            throw new IllegalArgumentException("Invalid TTL/jitter bounds");
        }
        long offset = ThreadLocalRandom.current()
                .nextLong(jitterSeconds + 1);
        return Duration.ofSeconds(maxTtlSeconds - offset);
    }
}
~~~

~~~java
// Inside the cache-miss branch after reading ProductDto from authoritative source.
// redisTemplate is StringRedisTemplate; json is a valid serialized string.
String key = "product:v1:" + tenantId + ":" + productId;
Duration ttl = CacheTtlPolicy.ttlWithNegativeJitter(120, 30);
redisTemplate.opsForValue().set(key, json, ttl);
~~~

This method produces integer TTLs in **[90, 120] seconds**. The Redis write line sets expiration right inside the SET operation. Illustrative code focuses on TTL; reads, serialization, auth, invalidation, error handling, and duplicate-load protection must follow the application's data contract.

### Redis Provides TTLs, Not Automatic Jitter

Redis commands like **EXPIRE** or **SET with EX/PX** accept whatever expiration the caller passes. If every caller always sends the same TTL, Redis can still suffer expiration waves. Jitter is typically computed in the application, cache middleware, or appropriate cache-write layer.

When using Redis across multiple instances, a shared key receives the TTL from whichever write succeeds last. If multiple instances miss and write concurrently, independent jitter neither removes value-overwrite races nor guarantees the latest copy. The system needs concurrency control and authoritative ownership.

For **negative caching** results, use shorter TTLs and dedicated jitter to avoid expiring many invalid keys together. Never cache timeouts/500 errors as authoritative confirmation that a record does not exist.

## 7. Caffeine: Randomized TTL in Process Memory

**Caffeine** fits local caches inside each JVM. Its **expireAfterWrite(Duration)** policy sets one shared TTL from write time, so if *different TTLs per entry* are required, use **variable expiration** via **Expiry**.

Example:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

Expiry<Object, Object> jitteredExpiry = new Expiry<>() {
    private long nextTtlNanos() {
        long seconds = ThreadLocalRandom.current().nextLong(90, 121);
        return TimeUnit.SECONDS.toNanos(seconds);
    }

    @Override
    public long expireAfterCreate(Object key, Object value, long currentTime) {
        return nextTtlNanos();
    }

    @Override
    public long expireAfterUpdate(
            Object key, Object value, long currentTime, long currentDuration) {
        return nextTtlNanos();
    }

    @Override
    public long expireAfterRead(
            Object key, Object value, long currentTime, long currentDuration) {
        return currentDuration;
    }
};

Cache<String, ProductDto> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfter(jitteredExpiry)
        .recordStats()
        .build();
~~~

**expireAfterCreate** samples on initial entry load; **expireAfterUpdate** resamples when the value is updated; **expireAfterRead** keeps remaining time rather than extending TTL on every hit. Use this variable expiration policy instead of a fixed expire-after-write on the same cache.

Caffeine does not keep every JVM holding the same content or same TTL. Across multiple instances, the corresponding key on instances A and B can load at different times and receive different TTLs. Jitter spreads local expirations, yet **does not broadcast invalidation across nodes**.

Entries evicted by **maximumSize** can also vanish before TTL expires; memory caps and TTL are independent mechanisms. Monitor evictions, hit rates, and per-instance memory to check whether lowering average TTL causes unnecessary reloads.

## 8. Spring Cache: Configured TTL vs. Per-Entry TTL

**Spring Cache** provides annotations like **@Cacheable**, **@CachePut**, and **@CacheEvict** to express cache access flows, yet exact TTL semantics are decided by **CacheManager/cache provider**. Adding **@Cacheable** does not automatically add jitter.

For example, a Redis cache config with fixed TTL:

~~~java
RedisCacheConfiguration defaults =
        RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(120));
~~~

This applies a **120-second** TTL to entries using that config; if many entries are created together, simultaneous expiration can still occur.

To achieve **per-entry** TTL jitter, implementation options include:

| Approach | Can Assign Distinct TTL Per Write? | Notes |
| --- | --- | --- |
| Write directly via **RedisTemplate** with sampled Duration | **Yes** | Easy to control SET and TTL; must manage cache-aside flow manually |
| Use **Caffeine Expiry** in the cache backend | **Yes** | Per-entry TTL, though scoped to one JVM |
| Customize **Cache/CacheManager** or cache write backend | **Yes, if supported** | Keeps Spring Cache usage, yet requires checking API/version and actual put path |
| Fixed **RedisCacheConfiguration.entryTtl(Duration)** | **No**, if using only this static Duration | Suitable when all entries share one TTL |

Some Spring Data Redis versions support configuring expiration via a **TTL function** to decide TTL at write time. When choosing this path, check your active version, the key/value types passed to the function, and `CacheManager` behavior. Never configure a randomized `RedisTemplate` elsewhere and assume writes performed by **@Cacheable** receive jitter: they may use a different write path.

Across multiple cache names, apply distinct policies. For example, **productDetail** uses 120s max TTL with 30s jitter; **notFound** uses 15s max TTL with 5s jitter; **permissionDecision** may forbid long TTLs or require direct authoritative source checks.

## 9. Cases Where Jitter Alone Is Not Enough

### 9.1. Many Requests Missing a Single Hot Key

Suppose just **one key** holds a popular product list receiving thousands of requests/second. Even if that key's TTL was randomly chosen, when it expires, hundreds of requests can miss simultaneously. This still causes a **cache stampede**:

~~~mermaid
flowchart TD
    A["Hot key expires"] --> B["Many requests MISS together"]
    B --> C["Concurrently call authoritative source"]
    C --> D["QPS, latency, and timeouts spike"]
    B --> E["Single-flight / time-bounded lock"]
    E --> F["One primary load; others wait or use result"]
~~~

Complementary techniques:

- **Single-flight / request coalescing:** within one process, coalesce load requests for the same key. Caffeine loading caches can provide in-process load coordination.
- **Time-bounded distributed lock:** when multiple instances share Redis, consider per-key locking to cap concurrent loads. Design must handle process crashes, timeouts, and slow lock holders, while rechecking cache after acquiring the lock.
- **Pre-expiration refresh / refresh-ahead:** reload hot keys before all requests wait, with duplicate-refresh protection.
- **Stale-while-revalidate:** temporarily serve old values within an allowed window while one thread refreshes; suitable only when the business tolerates stale data and has a clear **hard expiry** or data-age bound.
- **Source load limits:** timeouts, rate limiting, circuit breakers, load queues, or appropriate load shedding to stop cascades during miss spikes.

Jitter should be **one layer of defense**, not the sole mechanism keeping the system resilient during heavy misses.

### 9.2. Cold Start, Mass Restarts, or Initial Data Loading

TTL jitter only spreads **when existing entries expire**. It does not stop dozens of instances starting together from issuing warm-up requests or querying the DB simultaneously when the cache is empty. For cold starts, rate-limit warm-ups, batch loads, coordinate loaders, and consider preloading select critical keys.

### 9.3. Multi-Tier Caches

With a read path of **Caffeine L1 → Redis L2 → database**, both L1 and L2 have separate TTLs and evictions. Jittering L2 while all L1s use a fixed TTL can still make many JVMs miss L1 together; conversely, too short an L1 TTL can drive heavy Redis traffic even when the database is idle.

Decide which tiers carry significant simultaneous-expiration risk, then apply jitter per tier accordingly. Invalidation from the authoritative source must cover necessary copies; jitter never replaces cache deletion when data changes.

## 10. Choosing Policies for Specific Data

Never apply the same TTL range to every key. Each data group needs an independent policy based on change rate, sharing level, and staleness impact:

| Data Type | When Is TTL Jitter Useful? | Additional Protection Needed |
| --- | --- | --- |
| Product catalog, display configs | Many keys loaded/warmed together, heavily read | Invalidation when admins edit content |
| Top-N lists or aggregated results | Shared refresh schedule, many keys per filter | Single-flight or coordinated refresh for ultra-hot keys |
| External service API responses | Source is QPS-limited, many same-age keys | Timeouts, rate limits, bounded retries, stale fallback policy |
| "Not found" results | Many invalid keys or sparse data | Short negative cache TTL; never cache transient errors like 404 |
| Access permissions, login sessions | Usually **not** a primary candidate for jitter | Validity checks, permission revocation, session caps, security controls |
| Checkout pricing, reservation stock | Reference cache usable, **not** sole decision source | Confirm via authoritative source/transaction at commit |

Pay special attention to tenant/user-scoped keys: jitter does not solve **data partitioning**. Keys must still include semantic dimensions like tenant, locale, filters, data version, or parameters altering output. Never put raw tokens or sensitive info in keys or logs.

## 11. Measuring Effectiveness Beyond Looking at TTL Distribution

Jitter's desired effect is **reducing miss and source-load spikes in short intervals** without degrading overall performance or letting data age exceed rules. Measure **before and after** under near-production load.

| Measurement Group | Metrics | Meaning |
| --- | --- | --- |
| Effective TTL | TTL distribution on write, bucket ratios | Confirms every entry lands in the expected range |
| Cache | Hit rate, misses/second, evictions, load count | Checks whether TTL changes create excessive misses |
| Data source | Queries/second, query p95/p99, connection pool, throttling | Observes load peaks when many keys expire |
| Service | p50/p95/p99 latency, error/timeout rate, CPU | Ensures user experience actually improves |
| Freshness | Returned data age, invalidation lag, stale reads | Prevents smoothing spikes while serving wrong data |
| Distributed cache | Redis latency, command rate, network traffic | Detects load spikes shifting onto the Redis tier |

Example test-environment measurement: load 6,000 periodically accessed keys together, then compare:

1. **Baseline:** fixed 120-second TTL, keeping eviction, request volume, and data sizes identical.
2. **Jitter:** TTL in 90–120 seconds, keeping remaining load conditions as close to baseline as possible.
3. **Observe:** histogram of expiration/miss timestamps, source QPS in 1–5s buckets, request p95/p99, and total source reads.
4. **Control:** test one ultra-hot key to confirm jitter alone does not stop stampedes; add single-flight or refresh-ahead.
5. **Boundaries:** mutate the authoritative source mid-TTL and verify invalidation behavior; avoid concluding correctness merely from high cache hits.

If after adding jitter, peak source queries drop yet **total queries over 10 minutes surge sharply**, re-evaluate J amplitude, mean TTL, or eviction policy. If misses rise because entries are evicted from memory before TTL, tuning jitter alone will not fix the root cause.

### A Calculation to Interpret Metrics Correctly

Suppose each miss costs **35 ms** to load from source and a cache hit costs **2 ms** (assumed figures). At 90% hits and 10% misses:

\[
\text{Ideal mean latency} \approx 0{,}9 \times 2 + 0{,}1 \times 35 = 5{,}3\ \mathrm{ms}
\]

Yet if those 10% misses cluster into a brief window, p99 during that window can skyrocket because the source bottlenecks. Jitter targets the **temporal distribution** of misses and source load, not just the whole-window average.

Never attach individual keys, user IDs, or high-cardinality tenant IDs as metric labels. Use labels like **cache name**, outcome **HIT/MISS**, tier, and TTL group. When logging for debug, avoid printing sensitive values or access tokens.

## 12. Common TTL Jitter Implementation Mistakes

| Mistake | What Happens? | How to Fix |
| --- | --- | --- |
| Compute **one random number at startup** and reuse for all keys | Keys loaded in that instance still expire simultaneously | Sample per entry or pick a deterministic per-key offset |
| Add jitter onto a TTL that is already the max limit | Can retain copies longer than allowed freshness | Use downward jitter or clearly separate target vs. upper bound |
| Recompute random TTL on **every GET** | Turns into access-based renewal, keeping hot keys alive indefinitely | Sample only on write/load if policy is write-based TTL |
| Overly wide jitter on a small TTL | Low hit rate, more source queries | Reduce J or split data groups into separate TTLs |
| Write value then set TTL in two independent operations | Failure between operations can leave non-expiring keys | Use SET with expiration or equivalent atomic write |
| Assume jitter prevents every stampede | A hot key expiring still makes concurrent requests miss | Add single-flight, refresh-ahead, or distributed coordination |
| Spread TTL only in L2, ignoring synchronized L1 misses | Redis still gets load spikes, or nodes call source together | Measure per tier and tune where bottlenecks actually sit |
| Use jitter instead of invalidation | Stale copies remain served until expiration | Invalidate post-commit and handle read/write races |
| Share one TTL for normal data and 500 errors | Caches transient errors, prolonging outages | Separate policies for valid results, not-found, and system errors |

Another subtle bug is **assigning one new fixed TTL to all keys during a batch refresh**. If a batch refresh uses the same timestamp, same TTL, and same key group, expiration waves return. Sample TTL right at the write step for **each key**, even inside batches.

## 13. Practice Scenario: Cutting Post-Warmup DB Read Spikes

Suppose a catalog service runs across **8 Spring Boot instances**, using **Caffeine** for per-JVM low latency and **Redis** as a shared cache. After a major update, a warm-up job loads 20,000 product keys almost simultaneously. Redis TTL is currently fixed at 180 seconds, and hot keys are also loaded into Caffeine.

**Symptom:** roughly three minutes after warm-up, Redis shows heavy misses on newly expired keys; DB QPS spikes and API p99 rises. Average request volume did not change.

**Experiment Design:**

1. Confirm from logs/metrics that miss spikes coincide with expiration marks, ruling out Redis errors, memory-pressure eviction, or unusual traffic surges.
2. Classify product data by allowed staleness; keep max Redis TTL at 180 seconds and test **J = 30 seconds** so each key's TTL falls in **[150,180]**.
3. Apply jitter on every Redis write in both cache-aside and warm-up paths; do not randomize on GETs.
4. For ultra-hot keys, coalesce loads on misses so one key does not trigger multiple DB queries.
5. If Caffeine L1 also exhibits expiration waves, consider L1 variable expiration with its own TTL budget; never assume L1 must match L2's TTL.
6. Verify product-update invalidation, tenant/locale key dimensions, and post-commit write paths. New TTLs must not be treated as the sole freshness guarantee.
7. Compare peak misses/second, API p99, DB QPS, and total misses before/after. If operational metrics fail to improve or hit rate drops too far, narrow J or choose another refresh strategy.

**Reasonable expectation:** key expiration points spread out, lowering the probability of simultaneous miss spikes. Never promise a fixed QPS drop before measuring; actual misses depend on per-key hotness and reload mechanics.

### Self-Check Questions

1. 5,000 keys load together with a 60-second TTL. Why can spreading each key to a TTL between 45 and 60 seconds reduce peak load? Does it guarantee no keys expire together?
2. If business rules require TTL never exceed 90 seconds, is **90 + random(0..20)** appropriate? How should it change?
3. Why does a key read thousands of times per second still need single-flight even when its TTL is randomized?
4. Redis gets jittered TTLs while Caffeine across all instances still uses one shared TTL: what load spikes might remain?
5. A DB update occurs when the cache still has 40 seconds of TTL left. Does jitter guarantee users see the updated value?
6. After adding jitter, hit rate dips slightly while peak DB QPS drops significantly. What additional metrics should be checked before keeping the config?

## 14. Operational Takeaways

To deploy TTL jitter deliberately, a team can agree on a simple cache contract:

~~~yaml
# Illustrative design spec, not a direct Spring config file
cache: product-summary
sourceOfTruth: product-service
scope: system-wide
keyDimensions: [schemaVersion, tenantId, productId, locale]
ttlPolicy:
  strategy: uniform-negative-jitter
  maxTtlSeconds: 120
  jitterSeconds: 30
  resultRangeSeconds: [90, 120]
applyJitterOn: cache-write
invalidation: after-source-commit
stampedeProtection: single-flight-for-hot-keys
observe:
  - ttl-distribution
  - misses-per-second
  - source-query-rate
  - request-p99
  - invalidation-lag
~~~

**TTL jitter spreads expiration times; TTL and invalidation govern copy lifecycles; eviction controls capacity; single-flight and coordination mechanisms protect the authoritative source when many requests miss.** These mechanisms complement one another; none replaces all the rest.

With **Caffeine**, consider an **Expiry** policy when per-entry TTL variation is needed. With **Redis**, pass the sampled TTL during the key write operation. With **Spring Cache**, verify the exact cache provider and actual write path before assuming TTL jitter is active. When deploying, always measure source load, user latency, and data freshness so the cache stays fast, accurate, and resource-efficient.
