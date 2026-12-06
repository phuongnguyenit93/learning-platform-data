# Spreading Expiration Times with Randomized TTLs

> **Chapter:** Stampede Protection  
> **Module:** DATA_CACHING

Suppose an application starts up and preloads 12,000 cache keys within a few seconds, all with a fixed **300-second** TTL. Roughly five minutes later, the keys expire nearly together. If incoming traffic needs them, the database or source API may have to serve thousands of reloads within a very short window. This is a form of **load surging on synchronized cache expiration**, contributing to a *cache stampede*.

A simple technique is **TTL jitter**: instead of assigning the exact same lifetime to every entry, sample a random TTL within a **controlled range**. Entries written at the same time receive staggered deadlines, reducing the concentration of cache misses and source loads.

This lesson belongs to **DATA_CACHING**, where caching aims to cut latency and data source load while preserving correctness, freshness, and capacity. In the **Stampede Protection** chapter, we learn how to compute randomized TTLs, pick bounds aligned with business rules, implement them in Redis, Caffeine, and Spring Cache, and measure effectiveness alongside single-flight, invalidation, eviction, and distributed caching.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why a **fixed TTL** across many keys loaded together easily triggers a concentrated miss wave.
2. Distinguish **subtractive**, **symmetric**, and **positive-only** jitter, including their consequences for maximum staleness bounds.
3. Calculate TTL ranges, deadlines, expected TTLs, and the increase in reload frequency caused by jitter.
4. Choose jitter bounds based on freshness SLAs, source cost, hot/cold profiles, and write-time distributions.
5. Configure per-entry randomized TTLs in Redis and Caffeine, while understanding default Spring Cache configuration limits.
6. Explain why TTL jitter **does not replace** per-key single-flight, load throttling, post-commit invalidation, or version checks.
7. Test lifetime bounds correctness, measure source load, and evaluate miss-peak reduction in production.

## 2. What Forms Do Cache Stampedes Take?

A **cache stampede** is the phenomenon where many requests must reload concurrently, overloading the data source or spiking latency. Separate two cases:

| Phenomenon | Example | How Does TTL Jitter Help? |
| --- | --- | --- |
| **Many keys expiring simultaneously** | 12,000 keys warmed at 09:00 with a 5-minute TTL all miss near 09:05. | **Helpful:** spreads key deadlines across a time window. |
| **Many requests missing one hot key** | 1,000 requests read `product:42` right after its entry expires. | **Does not solve root cause:** that single key still has one deadline; needs single-flight/source limits. |
| **A group of keys invalidated together** | Price table edit bumps the generation of an entire product group. | Little direct effect: keys are invalidated by event, not TTL. |
| **Empty cache after restart/flush** | Entire Redis lost or fresh deploy causes requests to hit the source together. | Does not prevent the initial miss wave; only spreads **subsequent expirations**. |
| **Source errors followed by mass client retries** | 500 requests time out together and retry at once. | TTL jitter is **different** from retry jitter; needs backoff/circuit breakers/retry budgets. |

Thus, TTL jitter is **one layer of defense** against *correlated expiry across keys*. Even when applied perfectly, the system still needs policies for **same-key concurrency**, source failures, and non-TTL cache misses.

## 3. The Fixed-TTL Problem: Timeline Illustration

Suppose every entry has a 300-second write TTL and 6 keys are created together at `t=0`:

~~~text
Time in seconds:

                  t=0                              t=300
                   |                                 |
product:1       WRITE ------------------------------- EXPIRE
product:2       WRITE ------------------------------- EXPIRE
product:3       WRITE ------------------------------- EXPIRE
category:1      WRITE ------------------------------- EXPIRE
category:2      WRITE ------------------------------- EXPIRE
homepage        WRITE ------------------------------- EXPIRE

If all six keys are queried right after t=300 -> simultaneous MISS.
~~~

In large systems, this commonly appears when:

- The cache is **prewarmed** by a batch job.
- Many keys are populated right after a deploy/restart.
- A job refreshes thousands of keys on the same cron schedule.
- Code invalidates and rewrites a whole key group with the same TTL.
- Cohorts of users open the page/app together at a specific hour.

If the source data is expensive to compute, miss spikes trigger higher connection pool wait times, queues, CPU usage, and timeouts. Timeouts in turn drive retries, creating a feedback loop that overloads the source further.

**Subtlety:** an expired key **does not automatically** fire a source query on its own. Queries only occur when a request or refresh asks for that key. Hence "overlapping deadlines" are a **favorable condition** for load surges, not proof that source queries will equal the exact number of expired keys.

## 4. What Is a Randomized TTL?

Given a base TTL `B`, instead of assigning `TTL = B` to every entry, pick an individual random value when each entry is created or updated:

~~~text
TTL(entry) = choose_random_ttl(base = B, jitter_range = J)

expiration_deadline(entry) = cache_write_time(entry) + TTL(entry)
~~~

For example, picking a TTL between **240 and 300 seconds**:

~~~text
product:1      -> 244 s
product:2      -> 292 s
product:3      -> 263 s
category:1     -> 278 s
category:2     -> 299 s
homepage       -> 251 s
~~~

Keys written close together now expire at staggered times:

~~~text
t=0           t=240             t=270             t=300
 |              |                 |                 |
 |  product:1 expires
 |                       homepage expires
 |                           product:3 expires
 |                                category:1 expires
 |                                         product:2 expires
 |                                           category:2 expires
~~~

The numbers above illustrate a single sampling run. TTL **must not be resampled on every read** if the goal is bounding age since write; resampling on every read creates *expire-after-access* or TTL-renewal semantics, allowing hot keys to live indefinitely.

## 5. Three Jitter Modes and Freshness Boundaries

Let `B > 0` be the base TTL and `J >= 0` be the jitter spread in seconds.

### 5.1. Subtractive Jitter

~~~text
TTL = B − U(0, J)
TTL range: [B − J, B]
~~~

With `B = 300`, `J = 60`:

~~~text
TTL ∈ [240, 300] seconds
Expected TTL under continuous uniform distribution ≈ 270 seconds
~~~

This is usually the **easiest option to protect maximum age limits**: no entry is ever extended past `B` by jitter. The trade-off is that entries expire **sooner on average**, raising reload counts for frequently read keys.

### 5.2. Symmetric Jitter

~~~text
TTL = B + U(−J, +J)
TTL range: [B − J, B + J]
~~~

With `B = 300`, `J = 30`, lifetimes span 270 to 330 seconds. The average stays ~300 seconds under uniform sampling, yet some entries live **longer than the base TTL**.

If freshness rules state “do not keep copies longer than 300 seconds after write,” this approach **violates that limit** whenever sampled TTLs exceed 300. Under a hard limit, lower `B` or use subtractive jitter only.

### 5.3. Positive Jitter

~~~text
TTL = B + U(0, J)
TTL range: [B, B + J]
~~~

With `B = 300`, `J = 60`, every entry lives at least 300 seconds and some up to 360 seconds. Suitable when **300 seconds is the desired minimum load-saving lifetime** and the business tolerates longer caching. Avoid when 300 seconds is the **maximum acceptable age**.

| Jitter Type | With B=300, J=60 | Mean TTL (Uniform) | Can Exceed 300 Seconds? |
| --- | --- | --- | --- |
| Subtractive | 240–300 s | 270 s | **No** |
| Symmetric | 240–360 s | 300 s | **Yes** |
| Positive-only | 300–360 s | 330 s | **Yes** |

**No sampling formula replaces the business contract.** Before choosing, clarify whether `B` represents a **target baseline TTL**, a **strict maximum staleness bound**, or a **load-reduction goal**.

## 6. Percentage-Based Jitter

Instead of specifying `J` in seconds, systems can configure a fraction `α`, such as `α = 0.20` (20%).

With subtractive jitter:

~~~text
u = uniform random sample in [0, 1]
TTL = B × (1 − α × u)

B = 300 s
α = 0.20
TTL ∈ [240 s, 300 s]
~~~

Pseudocode example:

~~~java
long sampleSubtractiveSeconds(long baseSeconds, double jitterFraction) {
    if (baseSeconds <= 0) throw new IllegalArgumentException("baseSeconds");
    if (jitterFraction < 0.0 || jitterFraction >= 1.0) {
        throw new IllegalArgumentException("jitterFraction");
    }
    double u = ThreadLocalRandom.current().nextDouble();
    long seconds = (long) Math.floor(
        baseSeconds * (1.0 - jitterFraction * u));
    return Math.max(1L, seconds);
}
~~~

This snippet expresses **integer-second TTLs**; rounding can make the actual minimum slightly different from the continuous model. Verify min/max after rounding rather than relying solely on floating-point math. For very large TTLs, check arithmetic conversions/overflow against data types and backend limits.

**Never reuse** one sample `u` across **all entries in a batch**, as every entry still gets the exact same TTL. Each entry needs an independent sample or deliberate key-based dispersion.

## 7. Quantifying Load Dispersion: 12,000 Keys

Assume:

1. **12,000 keys** are written at the same time.
2. All will be requested shortly after expiring.
3. Each key needs only **one source load** thanks to per-key single-flight.
4. TTLs are sampled independently and near-uniformly over 240–300 seconds.

**Fixed 300-second TTL:** a huge share of keys can miss clustered near second 300.

**Uniform jitter over 60 seconds:** the expected number of deadlines falling into any 1-second bucket is:

\[
E[N_{1s}] = 12{,}000 \times \frac{1}{60} = 200
\]

Deadlines are thus spread across one minute instead of forming a vertical cliff at exact second 300. Actual per-second buckets fluctuate due to random sampling; if requests arrive late or traffic is hot/cold skewed, actual source loads will also differ from the deadline histogram.

**Do not conclude the source is guaranteed to see only 200 QPS.** This calculation gives only **expected expirations per second** under independence and uniform assumptions. Reality also depends on request rates, load durations, retries, instance counts, capacity, refreshes, and single-flight.

### Extra Cost from Shorter Average TTLs

If a key is read continuously and reloaded after every expiration, a fixed 300-second TTL yields an ideal reload cadence of roughly once per 300 seconds. With uniform subtractive jitter of 240–300 seconds, the average lifetime is 270 seconds.

~~~text
Ideal reload rate with fixed TTL:  1 / 300 s
Approx reload rate with jitter:    1 / 270 s
Ratio: 300 / 270 ≈ 1.111
~~~

Reload frequency increases by about **11.1%** in this idealized model. That is the trade-off: **shaving peak load by accepting slightly earlier reloads**. For cold keys, no requests after expiration means no reload occurs at all.

## 8. Choosing Jitter Bounds from Freshness Limits

Suppose product data may be cached up to 5 minutes from write time without invalidation. Set:

~~~text
max_ttl = 300 s
min_ttl = 240 s
Random TTL in [min_ttl, max_ttl]
~~~

This keeps jitter from **extending past 300 seconds**. Still, that only bounds age **since cache write**, not necessarily the true age of source data. If a loader read a lagging replica or stale snapshot, the value written at `t` was already old at write time. To bound **source data age**, store source timestamps/versions and validate them explicitly.

### Parameter Tuning Process

1. **Define freshness SLO:** how stale may users see data, measured from which source event?
2. **Set max TTL:** must not exceed acceptable bounds if TTL is the main guard, before accounting for source lag.
3. **Pick jitter width:** wide enough to smooth batch expirations without excessively increasing average reloads.
4. **Set reasonable min TTL:** avoid entries expiring before having enough time to be reused.
5. **Group caches by data type:** product details, search pages, summaries, and negative results have distinct lifetimes and costs.
6. **Measure on real traffic:** watch origin peak QPS, p95/p99, hit rates, memory, stale counts, and incidents.

When changes must appear nearly immediately, implement **post-commit invalidation/updates**, events/outbox, or version barriers. TTL jitter **cannot guarantee** that a read right after a user write sees the latest version.

## 9. Independence Between Keys and Avoiding Re-Synchronization

To reduce correlation among expiration times, care not only about the jitter formula, but also **where and when sampling happens**.

### 9.1. Sample Separately Per Entry Write

~~~text
Right:
  put(keyA) -> random TTL A
  put(keyB) -> random TTL B
  put(keyC) -> random TTL C

Wrong:
  random TTL = 271 s (sampled once at batch start)
  put(keyA, 271)
  put(keyB, 271)
  put(keyC, 271)
~~~

In the wrong case, all 3 keys still share nearly identical deadlines. Sampling one random number **achieves no dispersion** if shared across the entire batch.

### 9.2. Do Not Resample on Read for Expire-After-Write Semantics

If every GET assigns a new random TTL:

~~~text
GET key -> SET/EXPIRE new random TTL
~~~

a hot key can live forever via repeated accesses. That behaves like **sliding TTL / time-to-idle**, not write-based TTL. To keep hot keys warm while enforcing maximum age, combine a **hard deadline from write time** with idle TTLs or source versions.

### 9.3. Per-Write Randomness vs. Deterministic Hash-Based Jitter

You can use **fresh random sampling on every write**, or compute a **deterministic offset from hash(key, generation)**:

- Fresh random per write: simple, and refresh cycles naturally redistribute deadlines.
- Deterministic hash per key: reproducible distribution, convenient for testing and avoiding cross-instance seed divergence; however, when keys refresh at different times, deadlines still depend on write time.
- Hashing here is not for security; pick a hash/distribution with adequate uniformity rather than a tiny bucket set that clusters keys.

Whichever option you pick, verify the real distribution; **having many entries does not guarantee independent deadlines** if the application shares a global variable, a per-second seed, or a batch offset.

## 10. Redis: Setting Randomized TTLs Atomically in SET

Redis supports attaching expiration directly on writes:

~~~redis
# Example of three writes with individually computed TTLs.
SET tenant:acme:product:42 '{"id":42,"version":9}' EX 247
SET tenant:acme:product:43 '{"id":43,"version":5}' EX 292
SET tenant:acme:product:44 '{"id":44,"version":6}' EX 265

TTL tenant:acme:product:42
PTTL tenant:acme:product:43
~~~

`SET ... EX n` writes value and TTL in **one Redis command**, avoiding a window where a newly published value lacks an expiration between separate `SET` and `EXPIRE` calls. `TTL` returns remaining time in seconds and `PTTL` in milliseconds; both count down over time rather than returning the original sampled value.

### Java with StringRedisTemplate

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class JitteredRedisWriter {
    private final StringRedisTemplate redis;

    public JitteredRedisWriter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    // Separate sample per write, bounded to [240, 300] seconds.
    private Duration ttlForProduct() {
        long seconds =
            ThreadLocalRandom.current().nextLong(240, 301);
        return Duration.ofSeconds(seconds);
    }

    public void cacheProduct(String cacheKey, String json) {
        redis.opsForValue().set(cacheKey, json, ttlForProduct());
    }
}
~~~

`nextLong(240, 301)` produces integers from **240 to 300** (301 is the exclusive upper bound). These numbers are illustrative; real values depend on data groups. In multi-tenant services, `cacheKey` must include the right tenant/permissions/attributes determining content.

### Redis Caveats to Keep in Mind

- Standard `GET` **does not extend TTL**. If the application uses `GETEX ... EX ...` or calls `EXPIRE` on every read, behavior shifts to **sliding TTL**; write-time jitter stops being the sole deadline.
- `SET key newValue` without `EX`/`PX` or `KEEPTTL` strips the existing expiration. To apply jitter on **every rewrite**, assign a new TTL intentionally.
- Redis uses **active/lazy expiration**; physical deletion timing may not match the exact deadline millisecond. However, requests past the TTL must not treat expired values as valid hits.
- `maxmemory` and `maxmemory-policy` can evict keys **before TTL ends**. Under `volatile-ttl`, keys with shorter sampled TTLs may even be prioritized for eviction, shifting the miss distribution away from time-only models.
- With Redis clusters/replicas or Caffeine L1, evaluate jitter effectiveness and staleness at **every cache tier**.

## 11. Caffeine: Per-Entry TTLs with Expiry

Caffeine's `expireAfterWrite(Duration.ofMinutes(5))` applies **one fixed lifetime** to the entire cache. When per-entry TTLs are needed, Caffeine provides **`Expiry<K,V>`** to govern remaining validity on creation, update, and read.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class ProductLocalCache {
    static long randomTtlNanos() {
        long seconds =
            ThreadLocalRandom.current().nextLong(240, 301);
        return Duration.ofSeconds(seconds).toNanos();
    }

    final Cache<String, ProductDto> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfter(new Expiry<String, ProductDto>() {
            @Override
            public long expireAfterCreate(
                    String key, ProductDto value, long currentTime) {
                return randomTtlNanos();
            }

            @Override
            public long expireAfterUpdate(
                    String key, ProductDto value,
                    long currentTime, long currentDuration) {
                return randomTtlNanos();
            }

            @Override
            public long expireAfterRead(
                    String key, ProductDto value,
                    long currentTime, long currentDuration) {
                return currentDuration;
            }
        })
        .recordStats()
        .build();
}
~~~

### Why Three Distinct Callbacks?

1. `expireAfterCreate` samples a random TTL when the entry first appears.
2. `expireAfterUpdate` samples a new TTL if the entry is **replaced/updated**, emulating jittered expire-after-write.
3. `expireAfterRead` returns `currentDuration` so **cache hits do not extend the deadline**.

`Expiry` expresses **remaining duration** in nanoseconds per Caffeine's API; `currentDuration` is the existing remaining duration at callback time. Returning a fresh random TTL in `expireAfterRead` would allow entries to renew on every read—a very different policy.

**Notes:** constructors and `ProductDto` here are application assumptions. This example applies to a **single JVM**, without automatic invalidation broadcasts to other instances. `maximumSize` can evict early, so TTL jitter **is never a promise that entries survive the full window**.

## 12. Spring Cache: Understanding Static Configurations and Per-Entry TTLs

Spring Cache separates annotations (when to cache) from providers (actual TTL/eviction). With Caffeine:

~~~java
@Cacheable(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
public ProductDto getProduct(String tenantId, Long id) {
    return repository.loadDetail(tenantId, id);
}
~~~

If `CaffeineCacheManager` is configured with `expireAfterWrite(5 minutes)`, **every entry** in that cache name shares the exact same post-write expiration. For per-entry jitter, configure the manager with a **custom `Expiry`** as shown earlier; adding `@Cacheable` alone creates no randomness.

With `RedisCacheManager`, a common setup is:

~~~java
RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(5));

RedisCacheManager manager =
    RedisCacheManager.builder(redisConnectionFactory)
        .cacheDefaults(config)
        .build();
~~~

`entryTtl(Duration.ofMinutes(5))` sets a **fixed TTL** for that configuration, with no automatic per-write jitter. Depending on your **Spring Data Redis version**, dynamic per-entry TTL APIs (such as `TtlFunction`) or custom writers/adapters may exist. When unsure about version support, an explicit cache-aside path using `StringRedisTemplate.opsForValue().set(key, value, sampledTtl)` is often clearer to reason about and test.

**Boundary to watch:** if the system mixes `@Cacheable` via `RedisCacheManager` and a manual SET path with randomized TTLs, make sure both write the same key types under the **same policy**. If one write path still uses a fixed 300 seconds, entries written through it can still expire together.

## 13. Inserting TTL Jitter at the Right Point in Cache-Aside

Typical cache-aside flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Cache service
    participant K as Redis / Caffeine
    participant DB as Source
    C->>S: GET product 42
    S->>K: GET key
    K-->>S: MISS
    Note over S: Per-key single-flight if needed
    S->>DB: SELECT product 42
    DB-->>S: Value version 9
    Note over S: Sample random TTL per policy
    S->>K: SET key=value with sampled TTL
    K-->>S: OK
    S-->>C: Value version 9
~~~

**Apply jitter at the cache write step**, not in the database query. Non-leader requests after a miss should **wait on the shared load result** rather than re-running queries just because they also have an RNG.

Clear pseudocode:

~~~java
Result getCached(String key) {
    Result cached = cache.get(key);
    if (cached != null) return cached;

    return flights.call(key, () -> {
        Result secondRead = cache.get(key);
        if (secondRead != null) return secondRead;

        Result loaded = source.load(key);
        if (loaded.isCacheable()) {
            Duration ttl = policy.jitteredTtl(loaded.kind());
            cache.put(key, loaded, ttl);
        }
        return loaded;
    });
}
~~~

`flights`, `Result`, `cache.put`, and `policy` are illustrative abstractions, not standard Redis/Caffeine APIs. Real code paths must handle timeouts, source errors, cache write failures, authorization, and source-change races. Sampling a random TTL **does not** fix an old loader writing a stale version after invalidation.

## 14. A Single Hot Key Still Needs Single-Flight

Suppose `product:42` gets 1,000 requests/second. Even if its TTL is randomly picked between 240 and 300 seconds, when that key expires, **all requests during the reload window** can miss simultaneously.

If source loading takes 80 ms without coalescing, requests entering that window are approximately:

\[
1{,}000\ \text{requests/s} \times 0.08\ \text{s} = 80\ \text{requests}
\]

This is an intuitive steady-traffic estimate, not a hard cap. **TTL jitter cannot give those 80 requests different deadlines**, because they all hit **the exact same entry**.

Combine defenses:

| Measure | Primary Protection |
| --- | --- |
| **TTL jitter** | Spreads expirations across many keys loaded together. |
| **Per-key single-flight** | Coalesces concurrent misses on **one key** within a process/provider. |
| **Concurrent load limits** | Prevents too many distinct keys loading at once from saturating the source. |
| **Timeouts/backpressure** | Protects source and caller resources when loads are slow or fail. |
| **Early refresh** | Proactively shifts load cost off miss-path callers. |
| **Stale-while-revalidate** | Serves stale copies temporarily during refresh **if business rules permit**. |
| **Circuit breakers / retry jitter** | Prevents synchronized retry loops when the source is failing. |

Local single-flight does not automatically elect a single **cluster-wide** leader. If cross-instance coordination is needed, use an appropriate distributed mechanism handling lock leases, crashes, timeouts, and fencing; never assume shared Redis coalesces source loads automatically.

## 15. TTL Jitter vs. Refresh Jitter vs. Retry Jitter

All three techniques carry the word "jitter" yet apply to **different events**:

| Type | When Sampled | Goal |
| --- | --- | --- |
| **TTL jitter** | When a cache entry is written/refreshed per policy. | Disperse entry expiration times. |
| **Refresh schedule jitter** | When scheduling background refreshes. | Disperse proactive source calls, even before expiration. |
| **Retry backoff jitter** | After a source/Redis call fails. | Prevent many clients from retrying at the exact same instant. |

Do not cite "we randomized TTLs" as an excuse to skip retry policies. If 1,000 clients receive errors together and all retry after exactly 100 ms, TTL jitter does nothing to dampen that retry wave.

### A Typical Combination

~~~text
Entry age limit: 300 seconds.
Expiration jitter: TTL ∈ [240, 300] seconds.
Proactive refresh: optionally scheduled before TTL within load budget.
Source retries: exponential backoff + jitter + retry budget.
Same-key loads: single-flight.
Multi-key loads: global concurrency limit.
~~~

Refreshes do not necessarily run automatically when TTL elapses; many caches only refresh when an eligible access occurs. Define **when refresh starts, whether old values are kept, and what happens on error**. Never assume refresh enabled means data is always fresh.

## 16. Freshness, Versions, and Transactions Matter More Than Dispersing Deadlines

A source record changes at 10:02, while a cache entry written at 10:00 received a 289-second TTL. Near 10:04, the cache can still return stale data unless invalidated. TTL jitter **does not detect committed database updates**.

For data with freshness requirements:

1. **Post-commit** on source changes, invalidate or update dependent cache keys.
2. When using async events/outbox, accept and measure **commit-to-invalidation lag** or use barriered reads where required.
3. If a loader is fetching an old version when invalidation hits, use generation/version/fencing to prevent **stale repopulation**.
4. For read-your-writes, a request carrying minVersion must never be served an older cached copy, even if TTL has not expired.
5. For list/search caches, track predicate and membership dependencies, not just detail keys.

Subtractive jitter can also **shorten** average copy lifetimes, trimming some stale-read exposure; yet that is a statistical side effect, **not a proven consistency mechanism**.

## 17. Randomized TTLs in Multi-Tier and Multi-Instance Systems

An application may use:

~~~text
Request -> Caffeine L1 (per JVM) -> Redis L2 (shared) -> Database
~~~

TTLs are managed separately at each tier:

- **L1 Caffeine:** local expiration, optionally jittered to keep many entries in one JVM from expiring together.
- **L2 Redis:** shared expiration, jittered to spread database misses when Redis keys expire.
- **Database:** actual queries occur only when all upper tiers lack an eligible value.

### When L1 and L2 Expire Differently

If L1 still holds version 8 with a long TTL while Redis L2 expired and loaded version 9, L1 hits still return version 8. Conversely, if L1 expires early while Redis holds version 9, requests miss L1 yet **hit L2**, causing zero database queries.

Do not assume "60-second Redis jitter" spreads every miss in the system over exactly 60 seconds: L1 caches, load balancers, warm-ups, and traffic skew reshape the distribution. Measure **L1 hits, L2 hits, and origin misses** separately.

If scaling instances causes multiple L1 caches to warm up together, they may pick different random deadlines, yet on a shared L2 miss, multiple instances can still hit the source simultaneously. Per-JVM single-flight is not enough when source capacity is tight and dozens of replicas run.

## 18. Each Data Group Should Have Its Own Jitter Range

Do not apply a single 240–300 second TTL to every dataset. For example:

| Cache Group | Example TTL | Jitter Suggestion | Notes |
| --- | --- | --- | --- |
| **Product detail** | 5 minutes max | Subtract within 60 seconds | Invalidate when display price/stock changes; never use TTL for transactional stock decisions. |
| **Category/search page** | 2 minutes max | Subtract within 20 seconds | One membership/sort change can affect many keys; requires generation/invalidation. |
| **Homepage recommendations** | 10 minutes max | Subtract within 2 minutes | Consider proactive refresh to avoid slow page loads. |
| **Negative cache ABSENT** | 30 seconds max | Subtract within 6 seconds | Must clear on object creation; never cache timeouts as absent. |
| **Versioned immutable lookup** | Can be longer | Small spread or unnecessary | Versioned keys and capacity often matter more than jitter. |
| **Permissions, quotas, critical stock** | Depends on consistency contract | Do not rely on jitter as main guard | Must verify authoritative source/version where required. |

These are **illustrative examples**, not universal production TTL recommendations. Evaluate source traits, load costs, tolerable staleness, write frequency, and invalidation paths before locking numbers.

### Empty Results and Load Errors

A **negative cache** entry is valid when the source confirms `ABSENT`. It still has a TTL and may use jitter to spread re-checks, though kept short because new objects can be created.

**Load errors** like database timeouts or 503s are **not** `ABSENT`. Never store source errors in cache with long TTLs as business data just to "avoid stampedes." For failure dampening, use circuit breakers or bounded temporary errors with explicit messaging and recovery rules.

## 19. Capacity, Eviction, and Cache Churn

Subtractive TTLs expire entries earlier, which can:

- Reduce live entry counts if keys are rarely accessed.
- Increase reloads for steadily accessed keys.
- Alter memory pressure and eviction patterns.
- Increase serialization CPU, Redis SETs, and cache write overhead.

In Caffeine, `maximumSize`/`maximumWeight` can evict entries **before their randomized TTL**. In Redis, `maxmemory-policy` can cause early eviction; under `volatile-ttl`, keys with shorter remaining TTLs may be evicted first when memory runs low. Under heavy eviction, a smooth expiration chart **does not mean origin QPS dropped**.

Setting jitter too wide—such as entries living only 2 seconds when source loads take 1 second—causes **cache churn**: entries expire right after being written, looping queries. Setting jitter too narrow yields little deadline dispersion. Tune against real reuse intervals and active key counts.

### Hot Keys and Cold Keys Carry Different Costs

If a key is rarely read, expiring earlier does not necessarily trigger a source load. If a key is ultra-hot, every expiration is likely followed immediately by a read and source load. Therefore, expiration counts **by key** do not fully reflect **source load** distribution. In hot/cold-skewed workloads, weight evaluations by read rate and cost per key group.

## 20. Testing with Fake Clocks and Controllable RNGs

Randomized TTL code is hard to test if it calls a global RNG directly. Isolate sampling in a small component swappable in unit tests.

~~~java
import java.time.Duration;
import java.util.random.RandomGenerator;

public final class JitterPolicy {
    private final RandomGenerator random;
    private final long minSeconds;
    private final long maxSeconds;

    public JitterPolicy(
            RandomGenerator random, long minSeconds, long maxSeconds) {
        if (minSeconds <= 0 || maxSeconds < minSeconds) {
            throw new IllegalArgumentException("Invalid TTL range");
        }
        this.random = random;
        this.minSeconds = minSeconds;
        this.maxSeconds = maxSeconds;
    }

    public Duration nextTtl() {
        if (minSeconds == maxSeconds) {
            return Duration.ofSeconds(minSeconds);
        }
        // Assumes maxSeconds is small enough that maxSeconds + 1 will not overflow.
        long seconds = random.nextLong(
            minSeconds, maxSeconds + 1);
        return Duration.ofSeconds(seconds);
    }
}
~~~

`RandomGenerator` is a Java 17 interface. Tests can pass a fixed-seed RNG or a fake returning deterministic sequences. If TTLs can approach `Long.MAX_VALUE`, avoid overflow in `maxSeconds + 1`; typical TTLs of seconds to days do not hit that limit.

### Key Test Suite Cases

1. **Bounds:** 10,000 samples all fall within configured bounds, with no zero or negative TTLs.
2. **Min/max boundaries:** fake RNG produces both lowest and highest values; verify inclusive/exclusive bounds match contract.
3. **Sampled per entry:** during batch loads, verify TTLs vary rather than sharing one value.
4. **Reads do not extend deadlines:** with expire-after-write, GETs never re-invoke the RNG or `EXPIRE`.
5. **Active cache updates:** rewritten entries receive a fresh TTL per policy instead of accidentally becoming persistent.
6. **Rollback/invalidation:** cache never publishes uncommitted data; randomized TTLs never drop invalidation events.
7. **Single-flight:** concurrent hot-key misses still yield only one leader within the protected scope.
8. **Distribution:** verify sample histograms with statistical tolerance rather than asserting identical bucket counts.

### Redis Tests

~~~text
Given: min TTL 240s, max TTL 300s.
When: write 1,000 new keys, each with its own sampled TTL.
Then:
  Observed TTLs/deltas fall within bounds allowing reasonable timing error.
  TTLs chosen at SET time exhibit sufficiently wide dispersion.
  Regular GETs do not refresh deadlines.
  Requests after expiry receive MISS per Redis semantics.
~~~

Do not read `TTL key` after varying elapsed times and interpret those directly as the **initial TTL distribution**; subtract elapsed time since `SET` or, better yet, **log/record the chosen TTL metric on the write path**.

## 21. Measuring Effectiveness Properly in Production

Track both **deadline dispersion** and the **real cost of cache misses**:

| Metric | Purpose |
| --- | --- |
| `cache_ttl_selected_seconds` (histogram) | Verifies actual TTL range; detects code still writing fixed TTLs. |
| `cache_expiration_events_total` / estimate | Shows expiration clusters; depends on provider support. |
| `cache_hit_total`, `cache_miss_total` | Compares hit/miss ratios per data group. |
| `origin_load_total`, origin QPS | Measures **real** source load, not just expired key counts. |
| **Origin QPS p95/peak** over short windows | Verifies whether post-warm-up/cron load spikes dropped. |
| `origin_load_duration` and error/timeout rate | Checks if load pressure eased or slowed the source. |
| `singleflight_leader_total`, `join_total` | How many concurrent same-key requests coalesced. |
| `refresh_total` and refresh failures | Separates proactive load from miss-driven load. |
| Cache entry count, memory, eviction count | Detects whether jitter causes churn or capacity pressure. |
| API p50/p95/p99 latency | Confirms users actually see latency improvements. |
| Stale hits/version mismatches/invalidation lag | Confirms freshness was not sacrificed to cut load. |

**Key point:** measure **real incurred origin load** and **per-second peaks**, rather than declaring victory just because the TTL histogram looks flat. Invalidation waves, Redis evictions, or frontend traffic bursts can still drive heavy source load unrelated to expiration.

Never add full cache keys, user IDs, unbounded tenant IDs, or payloads as metric labels; high cardinality can overwhelm observability pipelines and leak information. Aggregate by cache group, service, region, and operation type.

### Empirical A/B Test

Test across comparable traffic/source segments:

~~~text
Group A: Fixed 300s TTL.
Group B: Uniform 240..300s TTL.

Compare:
- Hourly source loads.
- Peak source load in 1s / 10s windows.
- Cache hit/miss rates, p95/p99 latency.
- Error/timeout rates under source pressure.
- Live entry counts, evictions, and data age.
~~~

Warm-up timing, write frequency, key counts, request rates, and capacity must match closely so traffic shifts are not mistaken for jitter effects. Measure both startup and steady state; jitter can shine after batch warm-ups while showing minor difference if keys were naturally created over time.

## 22. Common Implementation Mistakes

1. **Sampling one random TTL for an entire batch:** accidentally keeps deadlines synchronized, merely shifted.
2. **Picking a new TTL on every GET:** turns expire-after-write into sliding TTL, letting hot keys stay alive indefinitely.
3. **Using positive/symmetric jitter when base TTL is max freshness:** some entries exceed freshness limits.
4. **Too wide a range causing ultra-short TTLs:** drops hit rate, increases cache churn and source load.
5. **Using the same time-based seed across processes:** pseudo-random streams can correlate; use proper RNGs or verified key/generation hashing.
6. **Producing zero/negative TTLs after rounding:** backend may reject them or apply unexpected semantics.
7. **Forgetting expiration on Redis SET:** keys become immortal; jitter stops working.
8. **One `@Cacheable` branch still writing static TTLs:** entries from that path continue expiring together.
9. **Assuming TTL jitter prevents hot-key stampedes:** single-flight is still required.
10. **Assuming TTL jitter cures retry storms:** backoff, retry jitter, circuit breakers, and retry budgets are still required.
11. **Measuring expirations instead of origin loads:** expired keys never read again generate zero queries.
12. **Forgetting read replicas and transactions:** cache misses can load stale copies if the source lags behind commits.
13. **Ignoring evictions under full memory:** entries vanish sooner than their sampled TTLs.
14. **Confusing negative caching with errors:** timeouts do not mean absent data.
15. **Ignoring multi-tier interactions:** Redis jitter does not automatically synchronize with per-instance Caffeine deadlines.

## 23. Practice Scenarios

### Scenario A — Picking a TTL Range Within a 5-Minute Cap

Requirement: detail cache may retain entries at most 300 seconds from write time. Pick a jitter formula with a 60-second spread and calculate expected TTL.

**Hint:** `TTL = 300 − U(0,60)`; range 240–300 seconds, mean 270 seconds under a continuous uniform distribution. The symmetric formula `300 + U(−60,60)` is **not** suitable for a 300-second hard maximum.

### Scenario B — Does TTL Jitter Really Reduce 500 Concurrent Misses?

A `homepage` key receives 500 concurrent requests right after expiring. Jitter picked a 273-second TTL for that entry. Why can the source still receive hundreds of queries?

**Hint:** jitter picks **one deadline for one entry**. Requests still miss that single key together; you need per-key load coalescing, controlled refresh, or permitted stale fallback.

### Scenario C — Improper Batch Randomization

Running code:

~~~java
long ttl = ThreadLocalRandom.current().nextLong(240, 301);
for (String key : keys) {
    redis.opsForValue().set(key, payload(key), Duration.ofSeconds(ttl));
}
~~~

Is jitter applied? What problem remains?

**Hint:** it picks one random TTL for the batch, **without dispersing keys within the batch**. Move sampling inside the loop or derive per-key samples.

### Scenario D — Caffeine and Spring Cache

An app uses `@Cacheable` with `CaffeineCacheManager.expireAfterWrite(5m)`. A developer adds a `randomTtl()` helper in the repository without wiring it to cache writes. What happens?

**Hint:** TTL remains a fixed 5 minutes. Wire per-entry TTL into the provider, such as `Expiry`, or replace the cache-population path explicitly.

### Scenario E — Source Data Changes After 30 Seconds

A key is cached at 10:00 with a random 285-second TTL. The database commits a new price at 10:00:30. Can the cached copy be considered guaranteed accurate until TTL ends?

**Hint:** no; TTL does not detect source changes. You need post-commit invalidation/updates, versioning, or freshness checks per requirements.

### Scenario F — Total Load Trade-Off

A hot-key group moves from a fixed 300-second TTL to uniform jitter of 240–300 seconds. Estimate the average reload-rate increase assuming every expiration is immediately accessed again.

**Hint:** `300 / 270 ≈ 1.111`, roughly an **11.1%** increase in reloads in the simple model; this trade-off is often acceptable if peak QPS drops significantly.

### Scenario G — When Is TTL Jitter Unnecessary?

Keys are created randomly throughout the day, values are immutable per version, expirations rarely overlap, and the source is very cheap. Is jitter strictly necessary?

**Hint:** no. If expirations are already dispersed, adding jitter can add churn with little peak reduction. Measure first.

## 24. Design and Operations Checklist

- [ ] Identified whether the issue is **many keys expiring together** or **many requests missing one hot key**.
- [ ] Measured cache write timestamps, expiration histograms, and **origin load peaks**.
- [ ] Set **max TTL** within freshness limits; chose subtractive jitter if maximums must never be exceeded.
- [ ] Set **min TTL** long enough to prevent cache churn and premature reloads.
- [ ] Sampled independently per **entry/write**, never sharing one number across a batch.
- [ ] Verified RNG or hashing gives wide dispersion without unintended correlation.
- [ ] For expire-after-write, ensured GETs never renew TTLs.
- [ ] For Redis, wrote value + TTL **in the same command** where possible; never drop expirations.
- [ ] For Caffeine, used `Expiry`/appropriate config when per-entry TTLs are needed.
- [ ] For Spring Cache, verified provider/version support for dynamic TTL or controlled the write path directly.
- [ ] Classified TTLs by cache group, with separate policies for negative results.
- [ ] Combined per-key single-flight and concurrent load limits; never relied on jitter alone.
- [ ] Added retry backoff, timeouts, and circuit breakers for prolonged source failures.
- [ ] Handled post-commit invalidation, stale repopulation, and read-your-writes as required.
- [ ] Monitored L1/L2, memory/evictions, source load, p95/p99, stale hits, and errors.
- [ ] Tested TTL bounds, distributions, all write branches, and concurrency.

## Summary

**Randomized TTL (TTL jitter)** chooses **different lifetimes per cache entry** to reduce synchronized expiration among keys created together. For data with maximum age bounds, **subtractive jitter** like `TTL = 300 − U(0,60)` spreads deadlines across 240–300 seconds without extending past 5 minutes from cache write. The trade-off is a shorter average TTL and slightly higher reload counts. Redis sets randomized TTLs atomically with `SET ... EX` or `Duration`-based write APIs; Caffeine supports per-entry TTLs via `Expiry`; Spring Cache requires explicit provider configuration or write-path control. Jitter **does not replace** single-flight for hot keys, refreshes, load caps, retry backoff, post-commit invalidation, or version checks. Validate real value via **peak source load, hit/miss rates, p95/p99, memory, and data freshness**, rather than looking solely at randomized TTL histograms.
