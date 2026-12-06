# Evaluating Trade-Offs Between Short TTL, Hit Rate, and Source Load

**TTL (Time to Live)** controls how long a cache entry is used before it must be reloaded or revalidated. Shortening TTL makes the system check the data source more frequently, giving it a chance to reflect changes sooner; however, it also causes **cache hit rate to drop**, **cache misses to rise**, and **data-source load to grow**. Lengthening TTL usually produces the opposite trend. You cannot choose TTL with phrases like "set 5 minutes to be safe" or "set 10 seconds so data is always fresh."

This lesson belongs to the **TTL and Expiration** chapter of the **DATA_CACHING** module. The focus is **quantitative trade-off analysis** across TTL, hit rate, latency, QPS to the source, resource costs, and stale-data risk. We will use simple models to estimate, then transition to practical measurement with **Caffeine, Redis, and Spring Cache**, combining cache keys, eviction, invalidation, stampede mitigation, and distributed caching. The ultimate goal is to **reduce latency and source load while controlling correctness, freshness, and capacity**.

## 1. Do Not Optimize TTL for a Single Metric

Consider a product-description read API:

```text
GET /products/p-42

Read path: App -> Redis -> PostgreSQL
Current TTL: 60 seconds
```

Shortening TTL from 60 to 5 seconds can produce:

- **Good:** descriptions updated in PostgreSQL have a chance to appear in cache sooner when the post-TTL read uses a sufficiently fresh source.
- **Bad:** the same product is reloaded far more often; miss rate and PostgreSQL QPS rise.
- **Bad:** reads right after expiration wait for source loads, raising tail latency (p95/p99) if frequent.
- **Operational risk:** many keys expiring together can trigger a **cache stampede**, especially at peak hours.
- **Limitation:** a 5-second TTL still **does not guarantee absolute freshness** when reading from lagging replicas, when another cache tier holds old copies, or when stale-serving mechanisms exist.

Extending TTL from 60 seconds to 10 minutes may increase hit rate, yet if a bad value suddenly needs retraction, the old copy can linger longer when invalidation fails.

Thus, TTL is a **multi-objective** decision:

| Objective | How Short TTL Usually Affects It | How Long TTL Usually Affects It |
| --- | --- | --- |
| **Hit rate** | Drops, holding other factors constant | Rises then saturates; cannot surpass caps set by eviction, errors, or access patterns |
| **Miss rate, source load** | Rises due to more frequent reloads | Drops if entries are reused |
| **Mean latency** | May rise due to more source reads | May fall due to more cache hits |
| **Latency p95/p99** | Vulnerable to miss storms / slow sources | Usually improves with fewer misses, though not guaranteed |
| **Stale copy risk** | May narrow revalidation wait window | May rise if source mutates while entry remains valid |
| **Cache memory** | Fewer entries may stay live concurrently | May retain more entries; early eviction still applies |
| **Refresh/serialization cost** | May increase | May decrease |
| **Availability on source failure** | Entries expire quickly during outages | More entries may remain unexpired; past expiration must follow error policy |

The word "usually" matters: a key that is never read again **gains zero hit rate** even with a one-hour TTL; an ultra-hot key can achieve a high hit rate even with a few-second TTL.

## 2. Understanding "Hit Rate" and "Source Load" Precisely

Common terms:

- **Cache hit:** request finds a valid value in cache and uses it without querying the source for this request.
- **Cache miss:** no suitable value is in cache. Misses can stem from never being loaded, TTL expiration, eviction, invalidation, or deserialization errors.
- **Hit rate:** cache hit requests divided by total cache lookup requests in the same measurement scope.
- **Miss rate:** cache miss requests divided by total cache lookup requests; under binary hit/miss classification, \(\text{miss rate}=1-\text{hit rate}\).
- **Source QPS:** actual queries per second reaching the source. One miss can generate **0, 1, or many** source queries depending on single-flight, batching, retries, multi-tier caches, and fallbacks.
- **Miss penalty:** cost/latency difference between a hit and a request needing a source load.

For example, a request missing Caffeine L1 yet hitting Redis L2 puts **zero** load on PostgreSQL. Therefore, track hits/misses **per tier** alongside actual load at the primary store.

```mermaid
flowchart LR
    U[Request] --> L1{Caffeine L1}
    L1 -->|Hit| R[Return result]
    L1 -->|Miss| L2{Redis L2}
    L2 -->|Hit| F[Load L1 then return]
    L2 -->|Miss| DB[(PostgreSQL)]
    DB --> P[Populate Redis and Caffeine]
    P --> R
    F --> R
```

A 95% hit rate at Redis tells nothing about requests bypassing Redis directly to the database; likewise, high hit rate does not prove data accuracy. Always document the **measurement denominator and scope boundary**.

## 3. Simple Quantitative Model for One Key

To build intuition, assume:

1. Consider **one cache and one key**, with no other cache tiers.
2. Reads to the key follow a Poisson process at mean rate \(\lambda\) requests/second.
3. Cache uses **expire-after-write** with fixed TTL \(T\) seconds.
4. A miss reads the source immediately and populates cache successfully, starting a new TTL cycle.
5. No invalidation, eviction, errors, concurrent requests at the expiration boundary, or serving stale past TTL.

In each cycle, one miss populates cache, then reads over \(T\) seconds hit. Upon expiration, the cache waits for the **next arriving read** to reload. Under Poisson arrivals:

\[
\text{Expected hits per cycle}=\lambda T
\]

\[
\boxed{H(T)=\frac{\lambda T}{1+\lambda T}}
\]

\[
\boxed{M(T)=1-H(T)=\frac{1}{1+\lambda T}}
\]

\[
\boxed{Q_{\text{source}}(T)=\lambda M(T)=\frac{\lambda}{1+\lambda T}}
\]

Where \(H\) is **request hit rate**, \(M\) is miss rate, and \(Q_{\text{source}}\) is average source loads/second for this key. Formulas are **model estimates**, not literal laws for production.

### Example: A Key Read 0.2 Times/Second

Assume an average of one read every 5 seconds, i.e., \(\lambda=0{,}2\) requests/second, with no invalidation or eviction.

| TTL \(T\) | \(\lambda T\) | Modeled Hit Rate | Miss Rate | Source Queries/Hour (approx.) |
| --- | ---: | ---: | ---: | ---: |
| **5 seconds** | 1 | 50.0% | 50.0% | **360** |
| **10 seconds** | 2 | 66.7% | 33.3% | **240** |
| **30 seconds** | 6 | 85.7% | 14.3% | **103** |
| **60 seconds** | 12 | 92.3% | 7.7% | **55** |
| **120 seconds** | 24 | 96.0% | 4.0% | **29** |

For example, \(T=30\) seconds:

\[
H=\frac{0{,}2\times30}{1+0{,}2\times30}
=\frac{6}{7}\approx85{,}7\%
\]

\[
Q_{\text{source}}=\frac{0{,}2}{7}\approx0{,}0286
\text{ loads/second}\approx103\text{ loads/hour}
\]

**Interpretation:** raising TTL from 5 to 30 seconds drops modeled source load from ~360 to 103 loads/hour for this key; raising from 60 to 120 seconds cuts it only from ~55 to 29 loads/hour. Marginal gains diminish as TTL grows.

### Why Are Returns Nonlinear?

Derivative of hit rate with respect to TTL in the model:

\[
\frac{dH}{dT}=\frac{\lambda}{(1+\lambda T)^2}
\]

The derivative is positive yet **decreases** as \(T\) grows. This explains why adding 10 seconds to a 1-second TTL makes a big difference, while going from 1 hour to 1 hour 10 minutes at the same traffic yields negligible benefit.

## 4. A Parameter More Important Than TTL: Key Hotness

At the same TTL, two keys with different read frequencies experience very different hit rates.

With \(T=30\) seconds:

| Read Rate \(\lambda\) | Equivalent | Modeled Hit Rate |
| --- | --- | ---: |
| 0.001 req/s | ~1 request every 1,000 seconds | ~2.9% |
| 0.01 req/s | ~1 request every 100 seconds | ~23.1% |
| 0.1 req/s | ~1 request every 10 seconds | 75.0% |
| 1 req/s | ~1 request every second | ~96.8% |
| 10 req/s | ~10 requests every second | ~99.7% |

A rarely re-read key may not even be worth caching, regardless of long TTL. Meanwhile, a hot key achieves a very high hit rate even with a relatively short TTL.

### Skewed Access Distributions and the "Long Tail"

In real systems, access is rarely uniform: a handful of products, accounts, or configs receive heavy traffic while most keys see very few reads. Analyze:

- **Top N hot keys:** what share of total reads and source load do they contribute?
- **Rarely accessed keys:** how many times are they re-read inside a TTL window?
- **Distinct keys per minute:** do bots, imports, or new users cause huge spikes?
- **Miss rate by resource type:** do user profiles, products, config tables, and aggregated lists behave differently?

**TTLs by data type or key group** usually make more sense than one global TTL. Still, avoid complex per-ID rules without measurements proving the payoff.

### Distinguishing Two TTL Types in Modeling

The formulas above apply to **expire-after-write** with Poisson requests and miss-triggered reloads. With **expire-after-access** where TTL renews on every read, the probability an inter-arrival gap exceeds \(T\) in a Poisson process is \(e^{-\lambda T}\). Under matching assumptions:

\[
H_{\text{expire-after-access}}\approx1-e^{-\lambda T}
\]

The two formulas differ because **TTL semantics differ**. Expire-after-access can keep hot keys alive indefinitely, yet **imposes no age limit since source validation**. Never pick expire-after-access merely to boost hit rate when data must be revalidated periodically.

## 5. How Long TTLs Increase Stale Risk

To analyze freshness, additionally assume source data mutates independently as a Poisson process at mean rate \(\mu\) changes/second. Without invalidation, while an entry remains unexpired, source updates can happen unknown to the cache.

Further assume each cache load fetches the **latest source version** with no errors or races. Under **expire-after-write** and independent Poisson reads, entry age at a **cache hit** is uniformly distributed over \([0, T]\) in steady state. The probability at least one source change occurred by entry age \(a\) is:

\[
P(\text{source changed}\mid\text{age}=a)=1-e^{-\mu a}
\]

Averaged across hits:

\[
\boxed{
P(\text{stale}\mid\text{cache hit})
\approx1-\frac{1-e^{-\mu T}}{\mu T}
}
\]

When \(\mu=0\), probability is 0; for small \(\mu T>0\), it approximates \(\mu T/2\).

### Example: Reference Price Changing Every 120 Seconds on Average

Assume \(\mu=1/120\) changes/second, independent of reads, loading from the primary source:

| TTL | Modeled Hit Rate at \(\lambda=0{,}2\) req/s | Prob. Source Changed at Hit (approx.) |
| --- | ---: | ---: |
| 5 seconds | 50.0% | **2.1%** |
| 30 seconds | 85.7% | **11.5%** |
| 60 seconds | 92.3% | **21.3%** |

This is the **probability a hit holds a pre-change version**, not total requests or transaction error rate. Actual figures differ with invalidation, non-Poisson traffic, lagging read sources, hourly batch updates, or refresh-driven TTL resets.

The table highlights a concrete trade-off: **raising TTL from 30 to 60 seconds** boosts modeled hit rate by ~6.6 percentage points while raising the chance a hit serves a pre-change value. Whether it is worthwhile depends on the business cost of old copies.

### TTL Cannot Be Decided by Probability When Hard Limits Exist

If business rules mandate "payment status updates must reflect immediately before final decisions," even a low stale probability is **insufficient**. The transaction path requires verification at the authoritative system, version synchronization, or equivalent enforcement; hit rate never substitutes for correctness.

## 6. Total Latency Depends on Hits, Misses, and Source Delay

At a simple mean level, suppose:

- \(L_h\): latency of one cache hit.
- \(L_m\): latency of one miss, including source read and cache fill.
- \(H\): hit rate.

With no other branches:

\[
E[L]\approx H\,L_h+(1-H)\,L_m
\]

Example, \(L_h=2\text{ ms}\), \(L_m=80\text{ ms}\):

| TTL from Section 3 Table | Hit Rate | Modeled Mean Latency |
| --- | ---: | ---: |
| 5 seconds | 50.0% | **41.0 ms** |
| 30 seconds | 85.7% | **13.1 ms** |
| 60 seconds | 92.3% | **8.0 ms** |

**Warning:** expectation formulas apply only to **mean values** assuming constant \(L_h,L_m\). They do **not** let you average hit p95/p99 and miss p95/p99 to derive system-wide p95/p99. Percentiles depend on latency distributions, miss clustering, and resource contention.

Moreover, if an overly short TTL pushes source QPS beyond capacity, \(L_m\) can **surge dramatically** due to queues, locks, CPU, or I/O; at that point, models assuming constant \(L_m=80\text{ ms}\) **break down**.

### Source Load and Capacity Problem

Suppose total read traffic is 10,000 req/s. At a 95% hit rate in the final tier before the database with no retries/coalescing, expected source load is roughly:

\[
10{,}000\times(1-0{,}95)=500\text{ QPS}
\]

If hit rate falls to 80%, source load becomes:

\[
10{,}000\times(1-0{,}80)=2{,}000\text{ QPS}
\]

A mere **15 percentage point** hit-rate drop caused **misses to quadruple**. If the database safely handles only 1,000 QPS, a hit-rate drop can trigger severe overload.

**Note:** not every cache miss equals one SQL query. To apply this math, know which cache tier is measured, whether origin queries batch/coalesce, whether retries exist, and how many SQL queries run per miss.

## 7. When Short TTL Triggers Cache Stampedes

Short TTLs do more than raise average misses. They also increase the odds of keys expiring together or concurrent requests racing to reload a hot key.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Redis
    participant D as Database
    A->>C: GET key -> expired
    B->>C: GET key -> miss
    A->>D: SELECT key
    B->>D: SELECT key
    D-->>A: Value
    D-->>B: Value
    A->>C: SET value EX 15
    B->>C: SET value EX 15
    Note over D: Two origin queries for the exact same key
```

At 1,000 reads/second for one key, upon expiration, concurrent requests seeing a miss before the first load completes immediately create an origin load spike.

### Surge-Prevention Measures

1. **Per-key single-flight:** coalesce concurrent requests into one load within the same process.
2. **Distributed coordination if needed:** when instances share Redis, TTL locks or load leases must account for crashes, fencing tokens, and stale overwrites.
3. **Pre-expiration refresh for hot keys:** controlled early reloads while serving old values is still allowed.
4. **Source load caps:** semaphores, pools, bounded queues, timeouts, retry/backoff; prevent unbounded misses from choking the DB.
5. **TTL jitter:** spread expiration timestamps when many keys load together, without exceeding business hard age bounds.
6. **Selective prewarming:** preload only high-read-probability keys rather than the whole dataset.

For example, if nominal max TTL is 30 seconds and the business **forbids exceeding 30 seconds**, pick jitter in **24–30 seconds**, not **30–36 seconds**. When adding jitter, verify the new distribution, miss ratio, and freshness rather than merely admiring a smoother load chart.

### Stale-While-Revalidate Is Not Free

Serving old copies during reloads avoids making requests wait on the source. Yet if requirements enforce a **hard freshness deadline**, past that boundary old copies must not be served even if refresh hasn't finished. Refresh failures must never silently extend deadlines forever.

## 8. Short TTL Can Backfire in Multi-Tier Caches

Consider:

```text
Caffeine L1: TTL 10 seconds
Redis L2:    TTL 30 seconds
PostgreSQL:  primary source
```

Cutting L1 TTL from 30 to 10 seconds **does not mean** PostgreSQL load triples: when Redis L2 still hits, L1 misses increase Redis load, not PostgreSQL load. Yet it also does not prove freshness improved, because L1 can **reload old copies from Redis**.

Example:

```text
T=0s    L1 and L2 hold version v1
T=1s    DB commits version v2
T=10s   L1 expires, fetches v1 from L2 again; L1 age resets
T=20s   L1 expires, fetches v1 from L2 again; L1 age resets
T=30s   L2 expires; some v1 copies in L1 may stay alive near T=40s
```

In this model, **delay before reflecting new data exceeds Redis's TTL** because L1 reloaded from L2 right before L2 expired. Never take `min(TTL_L1, TTL_L2)` as a staleness bound.

Good design must specify:

- **When** each TTL starts: at source load or when copying from a lower tier?
- Is there metadata recording the last **authoritative source validation**?
- Does post-commit invalidation reach both L1 and L2?
- If Redis L2 reads a lagging replica, is TTL resetting bounded?
- When L2 fails, does the API serve stale from L1? Is there a hard deadline?

With multiple tiers, **measure hits/misses per layer** and **actual database QPS**, instead of reasoning solely from configured TTLs.

## 9. Combining TTL with Invalidation Instead of Picking One

A common question: if a `ProductChanged` event exists, is TTL still needed?

**Usually yes.** Proactive invalidation reduces time to reflect changes, while TTL acts as a safety net when events are delayed, lost, or fail processing. Conversely, TTL cannot replace invalidation when updates must appear faster than the cache lifetime.

```mermaid
flowchart LR
    A[Change commits at source] --> B[Change notification]
    B --> C[Invalidate dependent cache keys]
    C --> D[Subsequent request loads fresh copy]
    A --> E[TTL fallback when notification is lost]
    E --> D
```

Key precautions:

- **Post-commit:** never delete cache before the source transaction commits and let a reader reload the old version.
- **Stale-fill race:** a reader that already fetched an old copy can write to cache after deletion ran. Short TTL limits the damage, while stronger guarantees need version/generation checks or proper synchronization.
- **Derived keys:** price changes can affect detail keys, search results, paginated lists, and aggregations; each region's TTL must be designed alongside an invalidation map.
- **Reliable events:** when missed events are unacceptable, consider transactional outbox, idempotent retries, and out-of-order handling.
- **Read replicas:** deleting the right key yet reloading from a replica lagging behind primary still caches stale values.

With reliable invalidation, a **longer** TTL can cut misses while meeting everyday freshness requirements. Still, measure **lost-event cases** to see how long a fallback TTL remains acceptable.

## 10. Redis: Measuring TTL and Verifying Deadline Overwrites

Example setting TTL on write:

```redis
SET catalog:product:p-42 "{\"id\":\"p-42\",\"price\":250000}" EX 30
TTL catalog:product:p-42
PTTL catalog:product:p-42
```

Meaning:

- `EX 30` sets a 30-second expiration from `SET`.
- `TTL` returns remaining time in **seconds**, `PTTL` in **milliseconds**.
- `TTL = -2` means key does not exist; `-1` means key exists with **no expiration**.
- Standard `GET` does not extend TTL.
- `EXPIRE` sets/updates TTL; `PERSIST` strips expiration.
- A `SET key value` without TTL options typically **clears old expiration**, unless an option like `KEEPTTL` is used.

While testing TTLs, inspect live keys for real expirations rather than trusting initial config alone. One write branch missing `EX` can leave keys non-expiring forever, skewing hit-rate analysis and stale risk.

### Reading Redis Metrics Properly

- **Hit/miss:** examine `keyspace_hits` and `keyspace_misses` at the Redis instance level alongside app metrics; other Redis commands also affect aggregate counters.
- **Expired vs. evicted:** `expired_keys` reflects time expiration; `evicted_keys` reflects memory-policy eviction. Do not mix the two causes.
- **Memory/CPU:** short TTLs may lower live entry counts yet raise `SET` operations, serialization, and app traffic.
- **Latency/QPS:** measure GET/SET latency and Redis QPS, while **database QPS** shows ultimate source load.

Redis cleans expired keys lazily on access and actively in the background; memory not dropping right at TTL **does not mean** requests will read expired values.

## 11. Caffeine: Measuring TTL Choices in a Single Process

Example using `expireAfterWrite`, size bounds, and stats recording:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(100_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build();
```

Reading stats on this cache:

```java
var stats = cache.stats();
double hitRate = stats.hitRate();
double missRate = stats.missRate();
long evictionCount = stats.evictionCount();
```

`cache.stats()` measures what Caffeine observes **on that instance**; it does not report cluster-wide PostgreSQL load, and counters depend on how the app accesses the cache. Pair metrics with origin QPS and API latency.

Do not switch to `expireAfterAccess` just to raise hit rate when the business mandates maximum age from load. Under continuous reads, expire-after-access keeps entries alive indefinitely. `refreshAfterWrite` can help reload popular data, yet inspect the loader and stale-serving bounds: refresh is not a timely-update guarantee.

### Single-Flight in Caffeine

`cache.get(key, mappingFunction)` can coalesce value computation for the same key within **one cache instance**, reducing concurrent source queries on that instance. It does **not** coordinate across instances in a cluster and does not replace version/invalidation checks with concurrent writers.

When the source errors, never convert timeouts into `null`/`NOT_FOUND` and cache them as true absence; error policy must stay independent of valid-value TTLs.

## 12. Spring Cache: TTL Is Determined by CacheManager

Spring `@Cacheable` describes miss-load flows, yet this annotation **has no standard per-call TTL attribute**.

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    // Actor authorization must occur before calling this cached method.
    @Cacheable(
        cacheNames = "productViewV2",
        key = "#p0.toString() + ':' + #p1.toString()",
        unless = "#result == null"
    )
    public ProductView read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductView::from)
            .orElse(null);
    }
}
```

This is an illustrative skeleton; real imports, constructor, and DTO/repository are needed. The key includes `tenantId` to prevent cross-tenant leakage. On cache hits, the method body may **not run**, so permission checks must sit at a boundary that runs on every request.

With Spring Data Redis, configure TTL per cache region:

```java
RedisCacheConfiguration productConfig =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofSeconds(30))
        .disableCachingNullValues();

// Conceptual example:
// RedisCacheManager.builder(redisConnectionFactory)
//     .withInitialCacheConfigurations(Map.of("productViewV2", productConfig))
//     .build();
```

With Spring Cache + Caffeine, TTL config lives in the Caffeine builder or `CaffeineCacheManager`. When multiple data types exist, **separate cache names** with individual TTLs are usually clearer than one shared TTL.

Changing TTL from 60 to 15 seconds on `CacheManager` does not automatically update **all existing entries** as desired, especially in Redis or when multiple app versions run side by side. Verify how the provider applies expirations and whether other writers set different TTLs on the same keys.

**Never treat `@CacheEvict` or `@CachePut` as casual substitutes for TTL:** eviction depends on events, put can reset timestamps, and commit/invalidation ordering still needs control.

## 13. Designing a Trustworthy TTL Experiment

To pick practical TTLs, run controlled experiments instead of comparing before/after hit rates from days with different traffic.

### Preparation

1. **Select data group:** e.g., popular product pages or tenant configs; avoid mixing endpoints with differing consistency needs.
2. **Define business SLOs:** how long data may be stale; target p95/p99 API latency; safe origin QPS.
3. **Record baseline:** 1–2 representative traffic cycles covering peaks, data update windows, and background loads.
4. **Tier metrics:** cache hits/misses, expired, evicted, load times, and source QPS per cache region; never collect only one global ratio.
5. **Prepare rollback:** if DB QPS, p99 latency, or stale rate crosses thresholds, revert to a safe config.

### Testing Three TTL Levels

Hypothetical example: 10, 30, and 60 seconds. Run canary by instance percentage, test tenants, or scrubbed traffic replay. **Hold other factors equal**: invalidation policy, cache size, key schema, read source, and load level.

| Measure | 10-Second TTL | 30-Second TTL | 60-Second TTL |
| --- | --- | --- | --- |
| Hit rate | Measured | Measured | Measured |
| Cache miss QPS and DB QPS | Measured | Measured | Measured |
| p50/p95/p99 API latency | Measured | Measured | Measured |
| Stale read rate | Cross-check version/sample | Cross-check version/sample | Cross-check version/sample |
| Event-to-visible lag | From commit to seeing new version | Same as left | Same as left |
| Memory and evictions | Measured | Measured | Measured |
| Refresh errors and stampedes | Measured | Measured | Measured |
| Origin and Redis cost | Estimated from QPS/CPU/IO | Same as left | Same as left |

Preferably measure **staleness relative to the authoritative source** via versions/revisions or controlled reconciliation, rather than measuring `age` from cache fill alone. An entry freshly loaded from a lagging replica has low age yet stale content.

### Avoiding Experimental Noise

- **Cold cache:** right after changing cache names/schemas, initial hit rate is lower than steady state; do not judge from the first few minutes.
- **Canary contention on shared Redis:** if TTL test groups share the **exact same keys**, the 10-second and 60-second groups overwrite each other's expirations. Isolate namespaces/regions or adjust experiment design.
- **Traffic-mix shifts:** bots or campaigns can alter hit rates even with constant TTL.
- **Eviction:** low hit rates may stem from `maxmemory` rather than TTL.
- **Refresh / background loads:** pre-expiration refreshes boost hit rate while adding origin QPS invisible in miss counts.
- **Report by percentile:** compare p95/p99 on matching request sets; never infer p99 from mean latency.

## 14. Decision Rule: Which TTL Makes Sense?

A pragmatic method identifies the **feasible TTL region**, then finds the best net efficiency inside it.

### Mandatory Constraints

1. **Freshness:** delay before seeing source changes does not breach business promises; for hard limits, read paths enforce them.
2. **Source capacity:** database or origin service handles normal QPS **and** spikes during Redis errors, evictions, or miss storms.
3. **Latency:** API p95/p99 and timeouts stay within SLO.
4. **Availability:** when reloads fail, error handling/fallbacks fit the data class.
5. **Capacity:** memory, key count, evictions, and processing overhead stay within limits.

### Optimizing Once Constraints Are Met

| Observed Outcome | Adjustment Direction |
| --- | --- |
| Hit rate already high; raising TTL adds minimal gain | Do not extend TTL needlessly; prioritize freshness bounds and operational simplicity |
| High DB QPS from expiring keys | Raise TTL **if** freshness allows; or add proactive refresh / single-flight and optimize queries |
| Stale copies persist too long | Lower TTL, and also inspect invalidation, read replicas, and multi-tier setups |
| Ultra-hot keys cause load spikes at expiry | Pre-expiration refresh, single-flight, controlled synchronization; not necessarily shorter TTL |
| Redis memory evicts frequently | Cut cache pollution, shorten TTL on rare keys, cap cardinality, or scale capacity |
| High cache hit rate yet high latency | Inspect serialization, network, large payloads, locks, retries, and app layers |
| DB overloads only when Redis fails | Design degraded mode, rate limits, headroom, and recovery plan |

**No single TTL is optimal for all data.** You may end up with 15 seconds for reference prices, 10 minutes for descriptions, and zero caching for inventory hold decisions. TTL is a parameter of the **data contract**, not merely a performance knob.

## 15. Common Misconceptions

1. **"Shorter TTL always makes data accurate."** No: replica lag, races, multiple tiers, and stale fallbacks still produce stale data.
2. **"Long TTL always saves the database."** No: unread keys generate zero hits; frequent evictions or invalidations still force reloads.
3. **"High hit rate means good."** No: 99% hits on wrong prices can be worse than 90% hits meeting contract.
4. **"Miss rate times traffic always equals database QPS."** No: multi-tier caches, single-flight, batching, retries, and refreshes change the relationship.
5. **"Halving TTL doubles misses."** No: the curve depends on \(\lambda\), access patterns, cache policies, and operational state.
6. **"Expired values are immediately freed from RAM."** No: physical expiration cleanup may run in the background; eviction is a separate cause.
7. **"Just measure p99 before and after."** No: also check source load, cold cache, stale rate, and traffic representativeness.
8. **"Jitter always makes TTL slightly longer."** No: with hard deadlines, jitter must never cross that ceiling.
9. **"Shorter per-tier TTLs guarantee fresher system-wide data."** No: L1 can reload stale copies from L2 and reset local age.
10. **"With invalidation, TTL is unnecessary."** Not necessarily: TTL often serves as fallback when events lag or get lost.

## 16. Practice Exercise: Picking TTL for an API

A catalog service has:

```text
GET /products/{id}

Redis cache-aside -> PostgreSQL
Total traffic: 3,000 req/s
Current TTL: 10 seconds
Measured hit rate: 80%
Mean hit latency: 3 ms
Mean miss latency: 90 ms
Max safe DB reads: 1,000 QPS
Freshness SLO: 99% of product changes must be visible within 30 seconds
```

In a canary test, the 30-second TTL group hit 92%, yet some price updates still took 45 seconds to appear because the app read from a lagging read replica.

**Analyze:**

1. At 10-second TTL, roughly how many miss QPS are **estimated** if every miss hits DB with no retries/coalescing?
2. At 92% hit rate, what is the estimated miss QPS? Is it within the 1,000 QPS limit?
3. What is the ideal mean latency in each case assuming fixed hit/miss latency?
4. Does the 30-second TTL satisfy the stated freshness SLO? Why is inspecting hit rate alone insufficient?
5. What should you inspect before lowering TTL further: replica lag, invalidation, stampedes, or loading strategy?
6. If 1,000 hot keys expire together after a prewarm, what measures would protect the DB?
7. If Redis fails and all 3,000 req/s can hit DB, what degraded mode or load shedding does the system need?

**Calculation hints:**

- 10-second TTL: \(3{,}000\times(1-0{,}80)=600\) miss QPS, ideal mean latency \(0{,}8\times3+0{,}2\times90=20{,}4\text{ ms}\).
- 30-second TTL: \(3{,}000\times(1-0{,}92)=240\) miss QPS, ideal mean latency \(0{,}92\times3+0{,}08\times90=9{,}96\text{ ms}\).
- Although 240 QPS and latency look better, **45 seconds until updates appear** can violate the freshness SLO; inspect the actual share exceeding 30 seconds and fix replica/invalidation lag.
- During a Redis outage, **3,000 QPS > 1,000 QPS** DB capacity under assumptions, so load limiting, queues/fallbacks are mandatory rather than letting all misses slam the DB.

### Checklist to Apply to Your System

- [ ] Defined freshness/SLOs for each data class and action.
- [ ] Know when TTL starts and resets; distinguished expire-after-write from expire-after-access.
- [ ] Have hit/miss metrics **per tier**, source QPS, and latency.
- [ ] Measured both entry age **and** stale-read / event-to-visible lag without conflating them.
- [ ] Tested multiple TTLs under representative traffic, including cold caches and evictions.
- [ ] Verified post-commit invalidation, stale-write races, and read replica lag.
- [ ] Have stampede mitigation, source QPS limits, and fallbacks for cache/source failures.
- [ ] Evaluated memory, serialization, operational cost, and capacity caps.
- [ ] Have clear rollback criteria when freshness, latency, or source load breaches thresholds.

## Conclusion

**Short TTLs usually reduce how long unverified data is reused, yet increase misses and source load; long TTLs usually improve hit rate, yet increase stale-data risk and cache occupancy.** This trade-off is nonlinear, depending on key hotness, source mutation frequency, TTL type, invalidation, cache tiers, and system capacity. Use models to understand trends, then **measure on real systems** using hit/miss, DB QPS, p95/p99 latency, memory/evictions, and change-visibility lag. Choose TTL only from candidates that **satisfy correctness and freshness requirements**, and only then optimize cost and speed.
