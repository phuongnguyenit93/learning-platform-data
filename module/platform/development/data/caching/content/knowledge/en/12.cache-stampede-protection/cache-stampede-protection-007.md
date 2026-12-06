# Probabilistic or Popularity-Based Early Refresh

## 1. Why Does Early Refresh Help Prevent Cache Stampedes?

In the **Stampede Protection** chapter of the **DATA_CACHING** module, the goal goes beyond reducing latency and data source reads. The system must also preserve **correctness, freshness, and cache capacity** under concurrent requests, especially when a popular key hits its TTL.

Suppose the endpoint `GET /products/42/summary` receives **300 requests/second**. The value in Redis has a 120-second TTL. When the key expires right during high traffic, many requests can simultaneously hit a **cache miss** and query the database to rebuild the exact same value:

~~~text
11:59:59.900  Redis still holds product:42 (TTL near 0)
12:00:00.000  Entry expires
12:00:00.001  Request A -> MISS -> DB.load(42)
12:00:00.002  Request B -> MISS -> DB.load(42)
12:00:00.003  Request C -> MISS -> DB.load(42)
...
12:00:00.080  Many requests concurrently load the same product
~~~

This is a **cache stampede** (*thundering herd*). If the source query takes about 80 ms, at 300 requests/second without load coalescing, steady-state arrivals can produce roughly `300 × 0.08 = 24` concurrent source calls for a single key, before even counting bursts, retries, and multiple instances. All of them may end up producing the exact same value.

**Early refresh** proactively starts recomputing the value **before hard expiration**, while readers can still use the current cached copy if the freshness policy permits. Two main strategies:

- **Probabilistic early refresh:** each read of a still-valid key has a small probability of triggering a refresh; this probability typically rises as the deadline approaches.
- **Popularity-based early refresh:** frequently accessed keys receive earlier refresh priority or a larger refresh budget; rarely used keys can wait until a future access.

This **spreads reload load over time and prioritizes keys with high reuse payoff**. However, probability alone does not cap loader concurrency: when multiple requests trigger at once, the system still needs single-flight, locks/leases, or an equivalent coordinator.

### Learning Objectives

After this lesson, you should be able to:

1. Distinguish **freshness deadline**, **soft refresh threshold**, **hard expiration**, **TTL jitter**, and **eviction**.
2. Explain the probabilistic early refresh formula and the effects of `remaining TTL`, source load duration, and tuning factors.
3. Design refresh prioritization based on recent access frequency without unbounded cardinality or RAM growth.
4. Combine refresh with **single-flight**, source load limits, and multi-JVM handling over Redis.
5. Compare capabilities across **Caffeine**, **Spring Cache**, and **Redis**, and measure effectiveness via hits/misses, p95/p99, DB QPS, and failed refreshes.

## 2. Foundational Concept: An Entry Can Be Ready for Refresh Before It Expires

Separate three states:

| State | Meaning | Typical Behavior |
| --- | --- | --- |
| **Fresh** | Value is still fresh enough per contract and has not reached scheduled refresh time | Return cache hit |
| **Refresh-eligible** | Value is not yet expired, but proactive reloading is permitted | Return current copy if safe; trigger controlled async refresh |
| **Hard expired** | Old value must not be used per policy, or entry was deleted | Miss or follow defined fallback path, with single-flight |

An illustrative entry might store:

~~~json
{
  "key": "product-summary:v2:tenant=t17:id=42",
  "dataRevision": 81,
  "generatedAt": "2026-12-05T02:00:00Z",
  "refreshEligibleAt": "2026-12-05T02:01:20Z",
  "hardExpiresAt": "2026-12-05T02:02:00Z",
  "value": {
    "name": "Mechanical Keyboard",
    "availabilityLabel": "In stock"
  }
}
~~~

In this example:

- From second 0 to second 80, the entry is fresh and normally needs no refresh.
- From second 80 to second 120, the system **may** refresh early, while still respecting rules on whether old data may be served.
- Past second 120, the value **must no longer be served** if strict hard expiration applies.

The timestamps `refreshEligibleAt` and `hardExpiresAt` are application-level constructs; they are not necessarily two automatic provider TTLs. **Never extend the TTL of an old value merely because a refresh started.** Grant a new TTL only after a newer copy loads successfully and passes correctness checks.

### Expiration, Eviction, and Invalidation vs. Early Refresh

- **Expiration/TTL** caps record age; it does not know whether source data changed.
- **Eviction** frees capacity per policies like LRU, LFU, or Window TinyLFU; keys can disappear before TTL ends.
- **Invalidation** is triggered when the source updates and old copies must be blocked, usually after DB commit.
- **Early refresh** reloads a new value **before projected expiration**, driven by requests, popularity, or cost.

Early refresh does not replace invalidation. When prices, inventory, or permissions change and require immediate updates, you cannot rely on probabilistic refresh and treat old data as valid.

## 3. Probabilistic Early Refresh: Concept and Formula

### 3.1. Probability Rises Near Expiration

Let:

- `t`: current timestamp.
- `T`: hard expiration timestamp of the current entry.
- `r = T - t`: remaining time until expiration, in the same units.
- `δ` (*delta*): recent duration to **load/recompute** the value from the source, e.g., 200 ms.
- `β > 0` (*beta*): aggressiveness tuning factor for early refresh.

A common form of **Probabilistic Early Recalculation** is written as:

~~~text
U ~ Uniform(0, 1),  0 < U < 1

refresh if:
    t - β × δ × ln(U) >= T

Equivalently:
    -β × δ × ln(U) >= r

For r > 0:
    P(refresh on this request)
        = exp( -r / (β × δ) )
~~~

Because `ln(U)` is negative for `0 < U < 1`, `-ln(U)` is positive. When remaining time `r` is large, probability is near 0; as `r` approaches 0, probability approaches 1. Larger `β` or more expensive recomputation (`δ` large) increases early-refresh likelihood.

**Note:** this is the **probability per check/request**, not a guarantee that only one request across the cluster reloads. If a key receives 1,000 requests/second, even a tiny probability can trigger multiple requests concurrently. Hence **single-flight or distributed coordination** is still required.

### 3.2. Numerical Examples to Build Intuition

Assume `δ = 200 ms` and `β = 1`:

| Remaining TTL (`r`) | Per-Check Probability `exp(-r / 200 ms)` |
| --- | ---: |
| 2,000 ms | ~0.0045% |
| 1,000 ms | ~0.67% |
| 500 ms | ~8.21% |
| 200 ms | ~36.79% |
| 50 ms | ~77.88% |

With `β = 5` and the same `δ = 200 ms`, the characteristic time `β × δ` becomes 1,000 ms: refreshes trigger sooner. If a system wants to begin refreshing **tens of seconds** before expiration while a DB query takes only a few milliseconds, a formula driven solely by load duration yields too narrow a window. In that case, tune the factor, add an **expected refresh window**, or switch to a popularity-driven policy.

Do not derive the ideal `β` from a single table. Request distribution, source read duration, staleness bounds, Redis latency, and instance count dictate the right setting.

### 3.3. Java Example Computing Probability

Pure Java snippet illustrating the refresh decision; the method **does not execute the refresh itself**:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ThreadLocalRandom;

public final class ProbabilisticRefreshPolicy {

    public boolean shouldRefresh(
            Instant now,
            Instant hardExpiresAt,
            long lastLoadMillis,
            double beta) {

        if (beta <= 0.0 || !Double.isFinite(beta)) {
            throw new IllegalArgumentException("beta must be finite and positive");
        }

        long remainingMillis =
            Duration.between(now, hardExpiresAt).toMillis();

        if (remainingMillis <= 0) {
            return true; // Expired: route to safe miss/fallback path.
        }

        double delta = Math.max(1L, lastLoadMillis);
        double probability =
            Math.exp(-remainingMillis / (beta * delta));

        return ThreadLocalRandom.current().nextDouble() < probability;
    }
}
~~~

In production, never use a `true` return past hard expiration as permission to **serve stale**. At that point, route through the miss/fallback path with load coalescing. `lastLoadMillis` should reflect recent recomputations with min/max clamps; taking a single outlier sample makes probabilities swing wildly. Use an EWMA or an appropriate p95 while watching DB cost.

In tests, **inject the random source and Clock** rather than calling `ThreadLocalRandom` directly, so low/high-probability branches can be forced deterministically.

## 4. Popularity-Based Early Refresh

### 4.1. Hot, Warm, and Cold Keys Have Different Refresh Payoffs

Consider the same 2-minute TTL under different workloads:

| Key Tier | Illustrative Traffic | Handling Strategy |
| --- | --- | --- |
| **Hot** | 50–300 requests/second/key | Prioritize early refresh, single-flight, bounded load schedule |
| **Warm** | 1–50 requests/second/key | Probabilistic refresh or near soft deadline |
| **Cold** | Under 1 request/second/key | Usually skip proactive refresh; wait for next access |
| **No longer accessed** | 0 requests/second | Let entry hit TTL/eviction; waste no resources refreshing |

These thresholds are **practice examples only**, not universal standards. Base tiers on recent request rates and actual load cost, not cumulative lifetime hits since deployment.

### 4.2. Measuring Popularity Over a Recent Window

Estimate per-key request rate using:

- **Sliding windows** over 30–120 seconds, if tracking only a bounded key set.
- **EWMA (Exponentially Weighted Moving Average)** to smooth transient bursts.
- **Approximate counters or heavy-hitter tracking** when key cardinality is huge.
- **Measuring at the tier making refresh decisions:** if each JVM keeps local counters, one instance's numbers do not reflect cluster-wide request volume.

A key that was popular a month ago but has zero readers today **must not be refreshed forever**. Popularity-based refresh needs decay/eviction from the hot-key list.

Rough rate calculation example:

~~~text
Key product:42:
  9,000 requests in the last 60 seconds
  -> 150 requests/second

Key product:51:
  12 requests in the last 60 seconds
  -> 0.2 requests/second
~~~

The value of an early refresh generally scales with **future requests that will reuse the result** and the cost of a cache miss. However, high popularity does not prove data is safe to serve stale: prices and inventory may still require authoritative source checks at critical steps.

### 4.3. Prioritizing by Benefit vs. Cost

An operational reasoning model:

~~~text
expectedMissCost(key)
    ≈ estimatedRequestsNearExpiry
      × costPerMiss
      × missProbabilityWithoutRefresh

refreshBenefit(key)
    ≈ expectedMissCost(key) - costOfEarlyRefresh
~~~

This is a **qualitative/approximate decision model**, not an exact predictor for all systems. With ideal single-flight, a miss wave does not trigger one DB query per request, so `costPerMiss` must include waiting latency, connection pool pressure, and fallback risk. Measure via request traces and benchmarks rather than forcing a rigid formula.

Under a finite refresh budget, prioritize hot keys whose misses are costly, where failed refreshes have high impact, and whose valid values still have remaining service life. Never let a handful of hot keys consume all CPU/DB connections and starve remaining requests.

## 5. Combining Probability, Refresh Windows, and Popularity

A practical design can work as follows:

1. Entries carry `softRefreshAt` and `hardExpiresAt` per freshness policy.
2. Requests arriving before `softRefreshAt` receive a normal cache hit.
3. After `softRefreshAt` and before hard expiry, compute refresh probability from remaining TTL and `δ`, optionally weighted by popularity.
4. When triggered, only **one loader per key** runs within the defined coordination scope.
5. During refresh, readers continue receiving the current copy **only if it has not passed hard expiration or mandatory invalidation**.
6. Only a successful refresh writes the new entry, updating timestamps/revisions and TTL per policy.
7. If refresh fails, keep the valid entry until hard deadline, record the error, and apply backoff. Past hard expiry, use a load-bounded safe fallback.

~~~mermaid
flowchart TD
    A[Request arrives] --> B{Cache entry exists?}
    B -- No --> M[Miss: single-flight and read source]
    B -- Yes --> C{Hard expired or invalidated?}
    C -- Yes --> M
    C -- No --> D{Inside refresh window?}
    D -- No --> H[Return cache hit]
    D -- Yes --> E[Probability by TTL / popularity]
    E --> F{Should refresh?}
    F -- No --> H
    F -- Yes --> G{Acquired single-flight right?}
    G -- No --> H
    G -- Yes --> R[Start controlled refresh]
    R --> H
    R --> Q[Check revision/generation, then put if valid]
    M --> N[Load and populate with guard]
~~~

This diagram shows **non-blocking refreshes on the hit path** where permitted. It never implies a concurrent refresh may overwrite newer data after a writer invalidated the key.

### 5.1. An Easily Tunable Windowed Probability Policy

Beyond Section 3's formula, a simple function works well for wider windows:

~~~text
r = max(0, hardExpiresAt - now)
W = early refresh window length, W > 0

If r >= W:
    p = 0
Else:
    proximity = 1 - r/W     # rises from 0 to 1 near hard expiry
    p = min(pMax, baseRate × popularityFactor × proximity^gamma)
~~~

Here `pMax` caps per-hit probability, `gamma > 0` tunes steepness, and `popularityFactor` reflects normalized popularity. For instance, a hot key might use `W = 30 seconds`, a warm key 10 seconds, and cold keys skip early refresh. This is a **custom practice model**, not a built-in Redis/Caffeine standard.

**Pitfall:** if a key gets 1,000 hits/second and `p = 1%`, on average ~10 requests/second attempt to claim the refresh right. Probability only decides **when to try**, while single-flight/leases and cooldowns decide **whether another refresh actually executes**.

### 5.2. Avoid Creating Separate Refresh Timers for Every Key

Do not spawn an individual timer for each of millions of keys. Lighter approaches:

- **Refresh on access:** decide during requests; unread keys create zero background load.
- **Scheduled refresh solely for a tiny hot set:** workers maintain a bounded hot-key list that decays over time.
- **Admission control:** rarely read or oversized values may skip caching/refreshing.
- **System-wide budgets:** cap concurrent refreshes, refreshes/second, and refresh DB QPS.

## 6. Single-Flight: Probability Does Not Replace Load Coordination

### 6.1. Within a Single JVM

**Single-flight** ensures only one load/refresh task runs per key at a time, while other requests use the existing value or await the shared task per policy.

Pseudocode separating **refresh decision** and **refresh execution**:

~~~text
onCacheHit(entry, key):
    if entry.hardExpired:
        return loadOnMissWithSingleFlight(key)

    if refreshPolicy.shouldRefresh(entry, popularity(key)):
        if inFlight.tryAcquire(key) and refreshBudget.tryAcquire():
            submitBackgroundTask(() -> {
                try:
                    fresh = loadFromTrustedSource(key)
                    guardedPublish(key, entry.generation, fresh)
                finally:
                    refreshBudget.release()
                    inFlight.release(key)
            })

    return entry.value  # only if entry is still valid to serve
~~~

Key details:

- `tryAcquire(key)` must be atomic so multiple threads never believe they are leaders simultaneously.
- If submitting the task to the executor fails, **release acquired permits**; wrap submission in try/finally as well.
- Bound queues/executors and set loader timeouts; never spawn unbounded threads on hot-key spikes.
- On refresh failure, apply **cooldown/backoff** so the very next request does not immediately trigger another failing refresh storm.
- `guardedPublish` must check data revisions or cache generations: a refresh started before invalidation must never overwrite a newer value.
- Past hard expiration, do not return an old entry merely because a refresh is running, unless an explicit **stale-if-error/stale-while-revalidate** policy is contracted and allowed.

### 6.2. Contention Across Multiple JVMs

Each JVM can elect its own leader for the same key. With 10 instances, local single-flight can still trigger **10 concurrent DB loads**. If the source cannot sustain that, add distributed coordination, such as:

~~~text
Redis:
SET lock:product:t17:42 <unique-owner-token> NX PX <lease-ms>
~~~

The instance winning the lock refreshes; other instances can serve still-valid entries or wait with a timeout. Upon completion, release the lock **only if the token still matches**, typically via a Lua compare-and-delete script. Never issue an unconditional `DEL lockKey`, because leases can expire while another node acquires a fresh lock.

**Distributed locks do not guarantee freshness.** If loader A holds a lock, pauses past lease expiry, and loader B acquires a new lock and writes a newer version, A waking up can still write the old version. Enforce **fencing tokens, revisions, or generation guards** right at value publish.

When combining locks with Redis Cluster, align keys to the same hash slot if Lua scripts span multiple keys. Never embed JWTs, passwords, emails, or sensitive data into lock/cache key names.

## 7. Caffeine: `refreshAfterWrite` Is Useful, Though Not Probabilistic

In Java/Spring, **Caffeine** supports refreshing values after a duration since write, typically triggered when a request accesses an eligible entry. This is **time-based refresh on access**, not probabilistic early recomputation.

Java example using `LoadingCache`:

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductView> cache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .refreshAfterWrite(Duration.ofSeconds(60))
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build(key -> repository.loadProductView(key));
~~~

Explanation:

- `refreshAfterWrite(60 s)` marks an entry **eligible** for refresh after 60 seconds. It does not mean Caffeine runs a background timer sweeping and reloading every key at exact second 60.
- When an access triggers refresh, Caffeine can serve the **current value while reloading asynchronously** per API/provider behavior; on reload success, the new entry replaces the old one.
- `expireAfterWrite(2 minutes)` sets a write-based lifetime cap; entries can expire before a refresh completes, routing callers to the miss/load path.
- `maximumSize` bounds entry count, and `recordStats` tracks hits/misses/loads/evictions.
- Verify **interactions between refresh and invalidation** in your library version, especially under strict freshness rules: never rely on refresh alone to eliminate all writer races.

**Do not confuse Caffeine refresh-after-write with Redis TTLs.** Redis key expiration does not automatically call your database to refresh values. With Redis L2, build explicit application/worker refresh paths and multi-instance coordination policies.

### 7.1. What Limits Does the Spring Cache Abstraction Have?

Spring Cache simplifies `@Cacheable`, `@CacheEvict`, and `@CachePut`. Example:

~~~java
@Cacheable(cacheNames = "productSummary",
           key = "#p0 + ':' + #p1")
public ProductSummary getSummary(String tenantId, long productId) {
    return repository.findSummary(tenantId, productId);
}
~~~

However, `@Cacheable` **does not natively provide** probabilistic refresh, popularity tracking, cooldowns, worker budgets, or distributed leases. You can configure a Caffeine `LoadingCache` with an appropriate loader, or build a dedicated cache service containing explicit early-refresh logic.

`@Cacheable(sync = true)` can reduce duplicate miss loaders on supporting providers, yet **does not coordinate cluster-wide** and cannot be combined with `unless` on the same annotation. Declaring both Caffeine L1 and Redis L2 `CacheManager` beans does not automatically create synchronized read-through/refresh tiers.

## 8. Redis: TTLs, Refresh Locks, and Distributed Pitfalls

A Redis entry can store metadata:

~~~text
product-summary:v2:t17:42
    value
    dataRevision
    generatedAt
    hardExpiresAt
    refreshEligibleAt
    lastLoadDurationMs
~~~

Note that Redis enforces a **physical key TTL** while the application may enforce a **logical `hardExpiresAt` in the payload**. Align them consistently:

- If Redis deletes the key right at hard expiry, no entry remains for refresh-on-hit at that moment. Early refresh must start **before physical TTL hits 0**.
- To retain stale copies for a `stale-while-revalidate` window, intentionally keep the Redis TTL longer than the soft deadline and enforce the hard deadline before serving.
- Setting a Redis TTL longer than the hard deadline to allow permitted stale serving does **not** permit infinite stale serving. Readers must honor data deadlines.
- If a refresh is running when a DB commit emits invalidation, the refresh result may publish only if still valid by **revision/generation**. Distributed locks prevent duplicate loads, not stale-fill races.

### 8.1. Using Expiration Jitter to Reduce Synchronization

If one million keys are created together with an exact 120-second TTL, many can expire in lockstep. Add a small offset to TTLs:

~~~text
effectiveTTL = baseTTL + randomJitter
Example: base=120s, random jitter from -10s to +10s.
~~~

Jitter spreads **expiration times**, yet:

- Does not remove the need for single-flight on **a single hot key**.
- Must never extend TTL beyond the business's maximum allowed staleness. When freshness SLOs are tight, use subtractive-only jitter or adjust hard deadlines so limits stay intact.
- TTLs do not replace post-DB-commit invalidation.

A sound combination is **TTL jitter across keys + probabilistic or popularity-based early refresh + per-key single-flight + source load limits**.

### 8.2. Redis Errors, Lock Timeouts, and Refresh Failures

Define clear policies per failure state:

| Situation | Appropriate Behavior | What to Avoid |
| --- | --- | --- |
| Redis timeout on cache read | Bounded fallback to source, or controlled error | Sending every request to DB unboundedly |
| Failed to acquire refresh lock | Serve still-valid hit or wait on leader with timeout | Marking refresh successful while doing nothing |
| Loader error | Keep unexpired copy, record failure and backoff | Extending old value's hard TTL outside policy |
| Leader crashes holding lease | Wait out lease, jittered retry, check token | Hanging forever or deleting new leader's lock |
| Refresh returns stale revision | Reject put via revision/generation guard | Overwriting newer copy in Redis/L1 |
| Redis evicts due to full RAM | Per-key miss coordination, source load controls | Believing early refresh stops all evictions |

## 9. Freshness, Invalidation, and Stale-Fill Races

Probabilistic refresh decides **when to start recomputation**, not **which value is still valid to write or return**.

### 9.1. Post-Commit Invalidation Can Occur Mid-Refresh

~~~text
R1: starts early refresh for product 42, reads DB revision 10
W1: updates product 42 and COMMITs revision 11
W1: evicts / bumps generation for product 42
R1: finishes, tries to put revision 10 into cache
~~~

Without guards, early refresh can **corrupt the cache** despite aiming to avoid stampedes. Solutions per requirements:

1. Values carry a monotonically increasing `dataRevision` from the DB.
2. Each key/group has a `cacheGeneration`; writers bump generation after commit.
3. Loaders capture generation at start and use atomic checks before putting.
4. Where required, verify `loadedRevision >= requiredRevision` to prevent reading lagging replicas.
5. On rejection, discard the result and retry within limits; never extend the old entry's TTL.

**Single-flight does not replace version guards.** It reduces concurrent loaders, yet a single loader can still return an old snapshot after a writer commits.

### 9.2. Do Not Misinterpret Stale-While-Revalidate

*Stale-while-revalidate* typically allows serving an old copy within a **bounded stale window** during asynchronous refresh. This is a business choice, not universally safe.

For public product descriptions, a brief stale window may be fine. For revoked access permissions, checkout prices, or authoritative inventory, serving old copies may be forbidden. Enforce authorization at a trusted source; never rely on cache keys, TTLs, or probabilistic refresh to enforce access control.

### 9.3. Handling Delayed or Dropped Invalidation Events

If a DB writer commits and crashes before evicting Redis, early refresh will not detect the change immediately: cached copies can serve stale until refresh/TTL. For crash durability, consider a **transactional outbox** written in the same DB transaction, reliable retry relays, idempotent consumers, and reconciliation.

When events arrive late or out of order, block low-revision refreshes from overwriting newer values. For list groups, events must carry enough context to invalidate dependencies **both before and after** updates rather than checking one product's revision and dropping older events indiscriminately.

## 10. Designing a Refresh Budget Without Creating a New Stampede

Both probabilistic early refresh and popularity-aware refresh can turn a “TTL-time miss spike” into an “early-refresh spike” if loader concurrency is uncapped.

### 10.1. Essential Execution Limits

| Limit | Effect |
| --- | --- |
| **One in-flight refresh/key** | Stops multiple requests from refreshing one entry within supported scope |
| **Global refresh concurrency** | Caps simultaneous refresh queries |
| **Refresh requests/second** | Prevents refresh storms when many keys approach expiry |
| **Post-success/post-failure cooldown** | Stops immediate repeat refreshes right after finishing or failing |
| **Bounded executor queue** | Prevents unbounded heap and thread growth under heavy load |
| **Per-tenant quotas if needed** | Prevents a hot tenant from exhausting the shared budget |
| **Benefit-based admission** | Avoids wasting refreshes on keys unlikely to be read again |
| **Timeouts and fallbacks** | Prevents holding in-flight markers or leases indefinitely |

A hot key may receive 300 requests/second, yet **actual refresh count** should track value update needs and freshness contracts rather than scaling linearly with hit rate. After a successful refresh, update deadlines and cooldown state so subsequent requests do not re-trigger immediately.

### 10.2. Backpressure When the Source Slows Down

When the DB overloads, `lastLoadDurationMs` rises, causing probabilistic early refresh rates in Section 3's formula **to rise as well**. Without a budget, that creates a vicious feedback loop: slow DB → more early refreshes → even slower DB.

Apply backpressure: reduce concurrent refreshes, prioritize critical hot keys, defer non-urgent refreshes, retain valid entries, cap retries, and avoid extending staleness past contract. Data requiring strict freshness may need fail-closed behavior or dedicated consistent reads.

## 11. Measurement: How to Prove Early Refresh Actually Helps

### 11.1. Metrics to Collect

| Group | Metrics | Question |
| --- | --- | --- |
| Hit/miss | Cache hit rate across L1/L2, cold miss rate | Are fewer requests blocking on source loads? |
| Refresh | `refresh_started_total`, `refresh_success_total`, `refresh_failed_total` | Are refreshes completing reliably? |
| Coalescing | `singleflight_leader_total`, `singleflight_suppressed_total` | How much redundant refresh work was coalesced? |
| Source load | DB reads/second, concurrent loads, pool saturation | Have TTL-time query storms disappeared? |
| Latency | API p50/p95/p99, miss latency, refresh duration | Did tail latency improve or worsen? |
| Freshness | Stale reads beyond SLO, data age when served | Are old values being served past contract? |
| Capacity | Redis used memory, evictions, Caffeine heap, entry count | Is refresh inflating RAM/old-gen pressure? |
| Operations | Lock contention, lease expirations, retries, executor rejections | Is coordination introducing new bottlenecks? |
| Popularity | Hot-key count, hot-set churn rate | Are counters keeping pace with the workload? |

In Redis, `keyspace_hits` and `keyspace_misses` are instance-level counters, not per-app metrics on shared Redis. Compute rates over interval deltas and add service-level instrumentation. With Caffeine, enable `recordStats()` for per-cache hits/misses/loads/evictions.

Never use `productId` or `eventId` as metric labels across all keys: cardinality will explode. Keep key-level detail inside controlled diagnostic traces/logs without logging sensitive data.

### 11.2. Example Comparison Across Three Configurations

Hold the same workload: 300 requests/second focused on product 42, 120-second TTL, ~80 ms DB load, three serving JVMs; figures are **hypothetical data for practice only**.

| Configuration | Near TTL Expiry | What to Measure |
| --- | --- | --- |
| A: Plain TTL, no coalescing | After hard expiry, many concurrent misses | Concurrent DB loads, API p99, DB QPS |
| B: TTL + single-flight | Each lock scope cuts post-miss loaders | DB load count, request wait times |
| C: TTL + early refresh + single-flight + budget | Reloads before hard expiry during traffic | Continuous hits, refresh overhead, stale reads |

Configuration C **does not win automatically**: refreshing too early raises source read counts and burns resources despite a high hit rate. Use p95/p99, DB QPS, refreshes/s, and memory charts to find the right balance instead of watching total hit rate alone.

### 11.3. Warning Signals

- Refreshes keep failing while requests still receive data past hard deadlines.
- One key runs dozens of concurrent refreshes across JVMs despite local single-flight.
- DB QPS rises **before TTL expiry** after enabling probabilistic refresh.
- Tracked hot keys or dedicated timers grow unboundedly.
- Redis lock leases expire and old loaders overwrite newer revisions.
- Caffeine L1 keeps returning stale data after Redis L2 was invalidated per policy.

## 12. Testing Probabilistic Refresh and Concurrency

Do not write "luck-based" tests hoping random rolls hit probabilities. **Control the Clock, RNG, loaders, and barriers** to test every branch deterministically.

| Scenario | Test Setup | Expected Behavior |
| --- | --- | --- |
| Far from hard expiry | Inject `now` and suitable RNG | Mostly skips triggering per calculated probability |
| Near hard expiry | Fix `U` so probability triggers | Request initiates eligible refresh |
| Two requests trigger together | Block loader with `CountDownLatch` | Only one refresh leader within single-flight scope |
| Hard expiry during in-flight refresh | Advance Clock past deadline | Never serves expired entry if contract forbids |
| Refresh fails | Loader throws exception | Does not replace old entry with error; backoff and metrics |
| Sudden DB slowdown | Increase simulated `δ` | Refresh budget holds despite higher trigger probability |
| Cold key | No requests over long period | Generates zero unnecessary background refreshes |
| Hot key across three JVMs | JVMs attempt refresh together | Distributed coordination limits source loads |
| Lease expires | Pause leader A, let B take lock | A cannot overwrite newer data upon resuming |
| DB commit between load/put | Barrier after DB read, invalidate, then release loader | Guard rejects stale-fill |
| Redis epoch reset | Simulate metadata loss | Never reuses old generation unsafely |
| Invalidation event dropped | Stop consumer after commit | TTL/retry/replay or safe read path preserves SLO |
| Tenant/locale-scoped cache | Same ID across tenants or locales | No cross-scope refresh/put |
| TTL jitter | Create many keys together | Hard deadlines never extend past policy |

Using `CountDownLatch` to force a stale-fill race:

~~~java
CountDownLatch loadedOld = new CountDownLatch(1);
CountDownLatch allowPublish = new CountDownLatch(1);

// Runs in refresh thread:
ProductView fresh = repository.loadFromPrimary("t17", 42L);
loadedOld.countDown();

if (!allowPublish.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Timed out waiting to publish");
}

// Coordinator thread committed newer DB revision + invalidation.
// Must use guardedPut; stale read must not overwrite.
cacheCoordinator.guardedPut("t17", 42L, fresh);
~~~

This is a **test skeleton**; integration tests must orchestrate threads and real transactions explicitly, passing `expectedGeneration` captured at load start. Spring Test methods using `@Transactional` roll back by default and can prevent `AFTER_COMMIT` listeners from firing; use real committed transactions to verify ordering.

## 13. Final Practice Exercise: Choosing Between Probabilistic and Popularity-Based

Build a small service:

~~~text
Product(id, tenantId, name, revision)
GET   /products/{id}
PATCH /products/{id}/name
~~~

Start with Caffeine in one JVM, then test multiple instances with Redis. Build three variants under identical workload:

1. **Plain TTL:** cache-aside `expireAfterWrite`/Redis TTL, bounded capacity, baseline latency/DB QPS.
2. **Probabilistic early refresh:** `exp(-r / (βδ))` or windowed policy with injected RNG; async refresh, per-key single-flight, bounded executor.
3. **Popularity-aware:** track recent request rates and prioritize hot-key refreshes; cold keys wait for next access, bounded tracked keys and quotas.
4. **Correctness guarantees:** post-commit invalidation only, revision/generation guards, never serve stale past hard deadline, test stale loader putting after update.
5. **Distributed testing:** multiple JVMs, Redis locks with owner tokens and leases, failovers/timeouts, L1 staleness, backoff and retries.
6. **Report:** compare p50/p95/p99, hits/misses, refreshes/second, concurrent DB reads, cache memory, freshness, and rejected stale publishes.

### Self-Check Questions

- Why can a single hot key cause a stampede right when TTL expires?
- How does `P = exp(-r / (βδ))` change as `r`, `β`, or `δ` increases?
- If per-hit refresh probability is 1% at 1,000 hits/second, will only one loader run?
- Why should popularity use a **recent window** rather than all-time hit totals?
- Do cold keys need dedicated refresh timers? Why or why not?
- Does Caffeine's `refreshAfterWrite` refresh strictly on clock ticks without incoming requests?
- Why doesn't Spring `@Cacheable` provide probabilistic refresh out of the box?
- Does TTL jitter solve multi-key stampedes or guarantee preventing single hot-key stampedes?
- When a distributed lock lease expires, what stops the old leader from overwriting newer values?
- Why does a refresh loaded before invalidation require generation/revision guards?
- How do you verify early refresh lowers p99/DB QPS rather than merely inflating load counts?
- If the data is a recently revoked access permission, can you wait for a random refresh to update it?

**Conclusion:** Probabilistic or popularity-based early refresh **disperses reload timing and prioritizes caches with high reuse value**, reducing stampede risk at TTL expiry. However, it is a policy deciding **when to attempt refresh**, not a guarantee of single-loader execution or data freshness. Combine single-flight/distributed coordination, sensible TTLs and invalidation, revision guards, source load limits, and operational telemetry to fulfill DATA_CACHING goals: reducing latency and source load while protecting correctness, freshness, and capacity.
