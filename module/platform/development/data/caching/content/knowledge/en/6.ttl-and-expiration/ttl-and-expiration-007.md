# Distinguishing Soft Refresh Threshold from Hard Expiration Deadline

## Learning Objectives

After this lesson, you can:

- Explain the difference between a **soft refresh threshold** (*soft TTL/refresh threshold*) and a **hard expiration deadline** (*hard TTL/hard expiration*).
- Decide when a cache may return an old copy during a background reload and when it must stop serving that copy.
- Design rules for updating timestamps when a refresh succeeds, fails, is canceled, or when a key has expired.
- Distinguish Caffeine's `refreshAfterWrite` and `expireAfterWrite`, Redis TTL, and Spring Cache abstractions.
- Handle source errors, multi-instance synchronization, cache stampedes, and async races that reload stale data.
- Set operational limits and measure latency, source load, stale serve rates, and refresh-threshold overruns.

## 1. Two Timestamps Answer Two Different Questions

In the **DATA_CACHING** module, caching reduces latency and data-source load, yet cached values are only copies. If you specify only "TTL = 5 minutes," systems typically consider the entry valid until the provider's expiration time. However, many workloads want to **begin refreshing earlier** to avoid slow cache misses right when a hot key expires.

We split the policy into two milestones:

1. **Soft expiration (soft refresh threshold):** upon reaching this point, the data **is considered due for refresh**. Depending on the business contract, the cache may keep returning the existing value while refresh runs in the background; it does not mean the entry was deleted.
2. **Hard expiration (hard expiration deadline):** upon reaching this point, the copy **is no longer permitted to be served** under the cache contract. If the source has not returned a new value, the application must follow explicit fallback behavior—such as synchronous source reads, returning an error, or disabling dependent features. Never silently extend hard TTL because a refresh failed.

Example for an entry loaded successfully at 10:00:00:

| Milestone | Value | Meaning |
| --- | --- | --- |
| `loadedAt` | 10:00:00 | Completion time of the valid data load |
| `softExpiresAt` | 10:01:00 | After 60 seconds, refresh may be triggered |
| `hardExpiresAt` | 10:05:00 | After 300 seconds, stop serving this version if refresh has not succeeded |

```text
10:00                         10:01                            10:05
  |-----------------------------|--------------------------------|
  | FRESH                       | SOFT-EXPIRED / STALE-ELIGIBLE  | HARD-EXPIRED
  | Fast cache read             | May return existing copy       | Do not return old copy
  |                             | and refresh in background      | under hard policy
```

**Soft TTL is the trigger threshold for refresh work; hard TTL is the boundary for serving cached copies.** These are two policies, not necessarily two physical expire commands. The names "soft TTL" and "hard TTL" are not a single uniform API across all cache providers; the application must define their concrete semantics.

## 2. Comparing Soft TTL, Hard TTL, and Standard Single-Point TTL

| Criterion | Soft TTL | Hard TTL | Standard Single-Threshold TTL |
| --- | --- | --- | --- |
| Purpose | Start refreshing before having to stop serving | Cap usage of old copies | Define when entry becomes invalid |
| When reached | May still hit and trigger refresh | Must be treated as miss/expired per contract | Depending on provider, entry expires and stops hitting |
| On source error | May return old copy **only if within hard TTL** and business permits | Must not return copy past hard TTL | Miss or application-decided fallback |
| Latency impact | Avoids user requests waiting on background refresh inside the soft–hard window | Can make requests wait on source or fail | Post-expiry requests typically wait to reload |
| Source load impact | Proactive loading; can increase refresh counts | Can cause misses if refresh misses the window | Misses cluster at expiration time |
| Implementation | Metadata and refresh logic or provider refresh API | Physical TTL and/or timestamp check | Redis TTL, Caffeine expire, or Spring Cache provider |

In this lesson, **stale** means **past soft TTL yet before hard TTL**. This is a cache-policy state; it does not prove the value actually differs from the source. A value that is "fresh under soft TTL" can already be outdated right after the authoritative source commits a change. Thus soft/hard TTL **do not replace invalidation and correctness verification**.

### Four States to Keep Distinct

```mermaid
stateDiagram-v2
    [*] --> Missing: key absent
    Missing --> Fresh: source load succeeds
    Fresh --> SoftExpired: now >= softExpiresAt
    SoftExpired --> Fresh: refresh succeeds
    SoftExpired --> SoftExpired: refresh fails, still before hardExpiresAt
    Fresh --> HardExpired: now >= hardExpiresAt
    SoftExpired --> HardExpired: now >= hardExpiresAt
    HardExpired --> Fresh: source load succeeds
    HardExpired --> Missing: entry expires or deleted
    Fresh --> Missing: invalidation/eviction
    SoftExpired --> Missing: invalidation/eviction
```

The diagram is a logical model. A provider may physically clean entries later than hard expiration; **an entry still occupying RAM does not mean the application may continue returning it**.

## 3. Illustrative Timeline: Successful and Failed Refreshes

Suppose key `product:v2:42` loads from Catalog at 10:00, with soft TTL = 60 seconds and hard TTL = 300 seconds. The contract allows product detail pages to use old copies briefly when refreshes run into trouble.

| Time | Value in Cache | State | Action When Request Arrives |
| --- | --- | --- | --- |
| 10:00:30 | Copy loaded at 10:00 | Fresh | Return immediately, do not trigger refresh |
| 10:01:10 | Copy loaded at 10:00 | Soft-expired, not hard-expired | May return old copy and trigger one background refresh |
| 10:01:12 | Refresh times out | Still soft-expired | Do not change `loadedAt`; may return stale if policy permits |
| 10:01:30 | Old copy still present | Soft-expired | Retry refresh with backoff; avoid hitting source on every request |
| 10:04:59 | Copy loaded at 10:00 | Not yet at hard TTL | May return stale if contract permits |
| 10:05:00 | Copy loaded at 10:00 | Hard-expired | Do not return this copy; require fresh load or fail-safe fallback |

If refresh **succeeds at 10:01:40**, under a policy computing both timestamps from **the last successful load**, the new entry gets soft expiration at 10:02:40 and hard expiration at 10:06:40. If refresh **fails**, the old copy's two timestamps **must not be pushed forward** merely because a source call was attempted.

Note two types of deadlines:

- **Hard TTL counted from successful load:** caps a snapshot's age since that load.
- **Absolute business validity limit:** e.g., promotional pricing ends at exactly 10:03:00 or access is revoked. A refresh must never extend validity past this; effective expiration must respect the business milestone, potentially earlier than hard TTL.

If data is loaded from a **lagging database read replica**, a technically successful refresh can still receive older data than the authoritative source. Therefore, "300-second hard TTL" **does not prove actual data lags at most 300 seconds behind the source**. Pair with event invalidation, versioning, or appropriate source access if the contract demands real freshness bounds.

## 4. Stale-While-Revalidate and Stale-If-Error

Two techniques commonly appear alongside soft and hard expiration:

### 4.1. Stale-While-Revalidate: Returning Old Copy While Loading New

After soft expiration and before hard expiration, a request can receive the cached value immediately while a refresh worker runs in the background:

```mermaid
sequenceDiagram
    participant U as User
    participant A as API
    participant C as Cache
    participant L as Refresh worker
    participant D as Data source
    U->>A: GET product 42
    A->>C: Read entry + soft/hard timestamps
    C-->>A: Entry past soft TTL, before hard TTL
    A-->>U: Return stored copy (if permitted)
    A->>L: Request refresh, deduplicated
    L->>D: Read fresh data
    D-->>L: New version
    L->>C: Write new entry + appropriate TTL timestamps
```

**Benefits:** requests avoid waiting on the database at soft TTL; hot data refreshes before hard TTL arrives.

**Limitations:** users can still see stale data during the soft–hard window. When the source commits a critical change requiring immediate removal of the old copy, emit invalidation rather than waiting for soft TTL.

### 4.2. Stale-If-Error: Using Old Copy When Refresh Fails

This policy permits **serving old data when the source fails**, with strictly defined boundaries. In this lesson's model:

```text
if refresh_failed and now < hardExpiresAt and stale_allowed:
    serve_cached_value
else:
    do_not_serve_old_value
```

There is no rule that stale-if-error is **always** allowed to extend indefinitely past hard TTL. A system may design a **dedicated stale-if-error threshold**, but it must be a new hard boundary approved by the business and measured. You cannot simultaneously promise "never serve copies older than 5 minutes" while silently returning 30-minute-old copies during an outage.

| Data | Consider Serving Stale? | Reason |
| --- | --- | --- |
| Articles or rarely changing catalogs | Yes, within approved limits | Availability matters; brief discrepancy causes little harm |
| Product review scores | Usually yes | Does not directly decide transactions |
| Display prices | Only if contract is explicit | Checkout prices must still be verified by Pricing |
| Stock availability for holds | Do not use stale to decide | Risks overselling if displayed state is no longer accurate |
| Recently revoked permissions | Normally disallowed per security policy | Permission decisions require authoritative state |
| Available balance | Do not use stale for money transfers | Risks wrong financial decisions |

## 5. Designing an Algorithm with Two Independent Deadlines

One implementation stores **metadata** alongside the value:

```text
CachedEnvelope<T>:
    value              // data to return
    loadedAt           // timestamp when value loaded successfully
    softExpiresAt      // timestamp when refresh should run
    hardExpiresAt      // timestamp to stop serving the copy
    sourceVersion      // optional, helps enforce update order
```

For single-instance requirements, pseudocode might look like:

```text
get(key):
    now = clock.now()
    entry = cache.get(key)

    if entry == null or now >= entry.hardExpiresAt:
        # Do not return old copy, even when source encounters an error.
        return loadSynchronouslyAndCache(key)

    if now < entry.softExpiresAt:
        return entry.value

    # Past soft but before hard.
    if policy.allowsStale(key):
        tryScheduleRefreshSingleFlight(key)
        return entry.value

    # Data not permitted to be stale: wait for synchronous reload.
    return loadSynchronouslyAndCache(key)

onSuccessfulLoad(key, value, sourceVersion):
    now = clock.now()
    envelope = {
        value: value,
        sourceVersion: sourceVersion,
        loadedAt: now,
        softExpiresAt: now + softTtl,
        hardExpiresAt: min(now + hardTtl, businessValidUntil(value))
    }
    conditionalPutPreventingOlderVersion(key, envelope)

onRefreshFailure(key, error):
    recordFailureAndScheduleBackoff(key)
    # Do not update loadedAt, softExpiresAt, hardExpiresAt of the old copy.
```

This algorithm is a **design model**, not production-ready Java code. Production requires handling several critical details:

- **One active refresh per key** (*single-flight*) so every request does not trigger a source query.
- **Time-bounded refresh:** timeouts and cancellation so a hung task does not lock the key forever.
- **Backoff on errors:** a key past soft TTL may get thousands of requests/second; never fire thousands of refreshes while the source is failing.
- **Version protection:** a slow refresh might read v1 before a writer commits v2, then write v1 back **after** invalidation. Enforce version checks via conditional operations and trusted references, or use coordination matching business guarantees.
- **Do not equate "not found" with "source error":** negative caching needs its own policy, usually shorter TTL and invalidation when the object appears.
- **Clocks and deadlines:** absolute timestamps from multiple machines suffer clock skew; distributed systems must pick a consistent time source and boundary definition.

## 6. How Soft TTL and Hard TTL Affect Source Load

A soft TTL that is too short causes hot data to refresh frequently even when content rarely changes. A hard TTL that is too short forces many synchronous loads onto the source; a hard TTL that is too long widens the window for serving stale copies when refreshes repeatedly fail.

Suppose the system has **12,000 hot keys** accessed continuously, soft TTL = 120 seconds, and refreshes complete fast enough. If each key refreshes once every 120 seconds on average, the ideal background reload rate is roughly:

\[
\frac{12\,000}{120} = 100\ \text{refreshes/second}
\]

This is a **capacity-planning estimate**, not an exact forecast: access patterns, load durations, TTL jitter, evictions, non-repeating requests, and refresh completion times shift actual traffic. At initial deployment or after a mass invalidation, keys can trigger refreshes together and create spikes above the average.

### Tuning Both Thresholds by Workload

| Scenario | Adjustment to Test | Trade-Off |
| --- | --- | --- |
| Very hot keys, heavy reads | Moderately short soft TTL with background refresh | Extra background load to prevent read-path misses |
| Expensive or bottleneck-prone source | Longer soft TTL, admission control, and bounded refreshes | Data can stay stale longer without invalidation |
| Rarely changing data | Longer hard TTL if business allows, event invalidation on edits | Cuts misses yet requires event monitoring |
| Many keys created simultaneously | **TTL jitter** to spread refresh/expiration points | Requires setting proper per-key hard limits |
| Source prone to brief outages | Separate backoff from hard TTL; bounded stale allowed | Improves availability yet requires measuring stale ratio |
| Critical decisions, zero staleness allowed | Read/verify at authoritative source, no stale policy | Higher cost or latency per operation |

With jitter, offset the **soft refresh** mark and/or pick hard expiration within the **allowed budget**, rather than adding positive jitter past the hard age ceiling promised to the business.

## 7. Caffeine: refreshAfterWrite Differs from expireAfterWrite

Caffeine is an in-RAM JVM cache. Two directly relevant APIs:

- **`refreshAfterWrite(duration)`:** entry becomes eligible for refresh after the interval since the most recent write. Refresh is typically triggered **when the entry is accessed**, not by automatically scanning and refreshing every key merely because the clock hit the threshold. While a refresh runs, the cache may return the current value.
- **`expireAfterWrite(duration)`:** entry is no longer valid under expiration policy once enough time elapses since the most recent write; subsequent requests must treat it as a miss/reload. This is a different boundary from refresh eligibility.

Example using `LoadingCache`:

```java
import com.github.benmanes.caffeine.cache.CacheLoader;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<Long, ProductView> cache = Caffeine.newBuilder()
    .refreshAfterWrite(Duration.ofSeconds(60))
    .expireAfterWrite(Duration.ofMinutes(5))
    .maximumSize(50_000)
    .recordStats()
    .build(new CacheLoader<Long, ProductView>() {
        @Override
        public ProductView load(Long id) {
            // Fetch value from the designated source.
            return productRepository.loadOne(id);
        }
    });

ProductView product = cache.get(42L);
```

**Meaning and limits of the example:**

1. With `LoadingCache`, once an entry is refresh-eligible, the next access can start an asynchronous reload; the existing value can be returned while the task executes.
2. When reload succeeds, the new value is stored and provider timestamps update; when refresh fails, the old entry may remain until expiration.
3. `expireAfterWrite` bounds time since the entry's write; however, it **creates no guarantee on data age relative to the database** if the source read lagged or raced with invalidation.
4. An entry not accessed after the soft threshold will **not auto-refresh merely because time passed**. If scheduled background refresh independent of reads is needed, build a separate mechanism with a load budget.
5. In multi-instance deployments, each local Caffeine cache can hold different versions. Invalidation in one process does not auto-propagate to others.

For **absolute hard deadlines** or tight stale constraints, re-evaluate using business timestamps inside the value, condition checks on the read path, and test clocks; never infer full guarantees from two lines of config. The TTL provider serves expiration policy, while write ordering, versioning, and read permissions remain the application design's responsibility.

### Common Mistake: expireAfterAccess Instead of Hard TTL

`expireAfterAccess(5 minutes)` extends the expiration deadline after every access. A hot key read continuously can live very long unless evicted or invalidated. Therefore, **expire-after-access is not a hard age limit from successful load**. If the contract dictates copies are at most 5 minutes old, use a mechanism aligned with entry age, not a sliding access timeout alone.

## 8. Redis: Physical TTL and Soft Refresh Metadata

Redis supports per-key expiration such as `SET ... EX ...`, `SET ... PX ...`, `EXPIRE`, or `PEXPIRE`. Standard Redis TTL fits **hard expiration**: once expired, Redis will not return that value as a normal cache hit.

Redis **is unaware** of your business soft TTL. You can store soft milestones inside the value (JSON, MessagePack, or other encoding) and use Redis TTL as the hard limit.

Example value:

```json
{
  "value": {
    "id": 42,
    "name": "Jacket",
    "price": 125000
  },
  "sourceVersion": 18,
  "loadedAtEpochMs": 1760000000000,
  "softExpiresAtEpochMs": 1760000060000,
  "hardExpiresAtEpochMs": 1760000300000
}
```

After loading successfully, the application can write the value to Redis with a **300-second** TTL:

```redis
SET product:v2:42 "<serialized-envelope>" EX 300
```

On read:

1. `GET` returns absent: treat as miss and load from source per policy.
2. `GET` returns envelope: check `hardExpiresAtEpochMs`; if past deadline, **do not return the old copy**, even if the physical key still exists due to clock skew or misconfiguration.
3. If before hard deadline, check `softExpiresAtEpochMs`: before soft, return immediately; past soft, return stale only if business allows and coordinate one refresh.
4. When refresh succeeds, update both the envelope and the Redis TTL of the **new copy**; when refresh fails, never run `EXPIRE` or `SET` to accidentally extend the old copy's lifetime.

The command snippet illustrates syntax; real applications use a Redis client and serialization. If physical TTL is computed as relative duration, account for delay between the source returning and Redis receiving the command. For precise deadlines, Redis-supported absolute expirations and consistent time conventions can be chosen; always factor in clock skew and transit latency. Never expect metadata and physical TTL to match down to the millisecond across machines without a time-synchronization design.

### Multi-Instance Redis and Competing Refreshes

Suppose three instances read a key past soft TTL simultaneously. If all three refresh and run `SET`, that creates three source queries and loses version ordering. Options:

- **Local single-flight:** cuts duplicates within one process, insufficient across instances.
- **TTL-bounded distributed refresh lock:** limits reloading instances; must handle lock timeouts, disconnects, and stale tasks continuing after lock expiry.
- **Version/fencing tokens and conditional writes:** prevent a slow worker from overwriting newer data using trusted version marks.
- **Backoff and jitter:** dampen simultaneous refreshes when the source errors or keys soft-expire together.

**Never issue a blind `SET`** for a refreshed value if invalidation/version increments could have occurred during the load. `SET` is atomic for **a single Redis write**, yet does not ensure the application-computed data is still the valid version. Coordinate with source update events.

## 9. Spring Cache: TTL Is Decided by the Cache Provider

Spring Cache abstraction enables `@Cacheable`, `@CacheEvict`, and `@CachePut`. A simple read method:

```java
@Cacheable(cacheNames = "productDetail",
           key = "#tenantId + ':' + #productId")
public ProductView getProduct(String tenantId, long productId) {
    return productRepository.load(tenantId, productId);
}
```

`@Cacheable` **does not directly declare soft/hard thresholds**. It delegates fetching/storing values to `CacheManager`. Expiration can be configured per provider; complex soft refresh and stale logic require a loader/wrapper or a dedicated orchestration layer.

| Scenario | Approach in Spring |
| --- | --- |
| Need only one TTL | Configure RedisCacheManager TTL or Caffeine expire policy |
| Using Caffeine and want threshold refresh | Consider `LoadingCache.refreshAfterWrite` via proper config/cache adapter; verify how the provider receives the loader |
| Want two thresholds with custom stale contract | Store envelope with metadata and handle read/refresh logic in service, or custom cache abstraction |
| Multiple data types with varying stale tolerances | Separate cache names/policies by data group |
| Source updates | Delete related keys post-commit or via durable events; do not rely solely on TTL |

For instance, Redis Cache Manager lets you assign per-cache-name TTLs, yet a single TTL **does not create stale-while-revalidate automatically**. With Spring Cache backed by Caffeine, if you supply standard `Caffeine` without configuring a `CacheLoader`, do not assume full reload flows work as wished. Inspect actual configs and runtime behavior.

## 10. Invalidation Always Takes Precedence Over Refresh Schedules

Distinguish two events:

- **Soft TTL reached:** cache advises refreshing because enough time has passed.
- **Authoritative source changed:** cache must **invalidate** per contract so it stops serving a value that is no longer valid.

Suppose a request begins refreshing product price at 10:00:59 and reads `version=7`. At 10:01:00 Pricing commits `version=8` and emits invalidation. The consumer successfully deletes the cache entry. At 10:01:02, the old refresh finishes and writes `version=7` back into cache. Using only two TTL thresholds without race protection leaves the cache with an entry **fresh by load time**, yet **stale relative to the authoritative source**.

```text
R: get miss / begin refresh v7 ------- put v7 (late)
W:                     commit v8 -- invalidate
Time: ------------------------------------> 
```

To reduce this risk:

1. Attach monotonically increasing versions to source records and cache entries when needed.
2. Coordinate invalidation with refresh flows via a **minimum version watermark**, generation tokens, or concurrency-safe conditional writes.
3. For critical decisions (checkout pricing, inventory holds, access permissions), read or verify at the authoritative system rather than checking cache timestamps alone.
4. When reading database replicas, account for replica lag since a "successful refresh" can return pre-commit data.

Merely adding a `version` field to the value **is not enough** if the cache is empty: a worker holding v7 can still populate an empty key after the v8 event deleted it. Preventing backward writes requires a trustworthy version watermark or stronger coordination, not just comparing versions against whatever value is currently in the key.

## 11. Cache Stampedes, Prefetching, and Refresh Timing

Soft refresh usually mitigates cache stampedes right at hard expiration, yet can **shift load spikes from the hard mark to the soft mark** if handled carelessly.

Suppose a job initializes 100,000 keys at once:

- After 60 seconds, all keys pass soft TTL simultaneously.
- If every request seeing "past soft" starts a refresh, the database receives a query storm.
- If background refreshes fail, the system retries on every request; when hard TTL hits, requests turn into mass misses, overloading the source further.

Protections:

- **Single-flight:** requests for the same key share one refresh task.
- **Limit concurrent refreshes:** semaphores/queues, timeouts, and backpressure.
- **Soft jitter:** spread refresh eligibility times across keys or data groups.
- **Retries with exponential backoff:** do not reset the old copy's deadline on refresh failure; track `nextRetryAt` separately.
- **Selective refresh-ahead:** proactively refresh truly hot keys only; avoid loading cold keys pointlessly.
- **Serve stale only when contract allows:** if serving must halt at hard expiration, enforce the hard limit regardless of source errors.

In multi-tier `Caffeine L1 → Redis L2 → database`, specify soft/hard TTL at **each tier**. If L1 holds old copies too long, a refreshed Redis L2 still does not guarantee the API reads new data. Cross-tier invalidation and versioning rules matter more than picking convenient TTL numbers.

## 12. Behavior When the Source Is Unavailable

Two thresholds let us state the fallback contract clearly:

| Cache State | Source Healthy | Source Failing | Recommended Behavior If Business Allows Stale Before Hard |
| --- | --- | --- | --- |
| Fresh, before soft | Yes | Failing | Return cache normally; no need to hit source |
| Past soft, before hard | Yes | Failing | Return current copy; background refresh or retry with backoff |
| Past hard | Yes | Failing | Synchronous load if possible; otherwise return error/approved fallback, **do not serve past hard** |
| Key invalidated by source change | Yes | Failing | Do not use invalidated copy for critical decisions |
| Key never loaded | Yes | Failing | Read source or return error; no valid stale exists |

When the business **does not accept stale data**, even entries past soft yet before hard must not be served unconditionally. Here, soft serves as an early-reload warning while reads follow a stricter policy—such as waiting for refresh or checking the source.

Some systems add an **application-level fallback** showing static placeholder content when every data path fails. That is a distinct business state, not a reason to silently label entries past hard TTL as "valid cache hits."

## 13. Measuring Both Thresholds Accurately

A high hit ratio alone does not demonstrate accurate data or acceptable staleness. Measure **served values**, **refresh tasks**, and **source load**:

| Metric | Meaning | What to Inspect When Anomalous |
| --- | --- | --- |
| `fresh_hit_ratio` | Share of requests served entries before soft TTL | Is soft TTL too short or are keys too scattered? |
| `stale_serve_ratio` | Share of requests served entries past soft yet before hard | Are refreshes slow or repeatedly failing? |
| `refresh_attempts/successes/failures` | Counts of attempts, successes, failures | Are there retry storms or source outages? |
| `refresh_latency_p95/p99` | Background refresh duration | Is there enough margin between soft and hard to finish? |
| `refresh_inflight`, `refresh_queue_age` | Running task count and queue wait time | Are refresh workers bottlenecked? |
| `hard_expiry_miss_rate` | Requests arriving after entry passed hard TTL | Did soft refreshes finish before hard? |
| `source_load_qps`, `db_latency_p95/p99` | Source load and latency | Are refreshes driving excessive cost? |
| `cache_evictions`, `memory_used` | Impact on capacity | Are entries evicted before soft TTL, nullifying refresh benefit? |
| `commit_to_invalidation_lag` | Lag from source update to copy removal | Are events jammed or lost? |
| `version_mismatch_rate` | Sampled cache rate with older version than source | Is TTL missing updates or refresh reading lagging replicas? |

To measure **entry age**, record `loadedAt` from successful loads. To measure **staleness relative to the authoritative source**, you need trustworthy commit versions/timestamps or sampled reconciliation, since a 5-second-old entry can still contain an old version. When collecting metrics, avoid putting full cache keys or productIds into labels so monitoring cardinality does not explode.

### Illustrative SLOs

A content service might define:

- 99% of cache reads complete below a measured latency threshold.
- 99% of background refreshes finish with sufficient margin before hard expiration.
- Zero entries returned past `hardExpiresAt` on controlled read paths.
- Following a source update event, invalidation latency stays within agreed p95/p99 thresholds.

Numeric thresholds must come from real requirements and **fault testing**. Specifically, "never return entries past `hardExpiresAt`" is a copy-age guarantee; it does not yet prove the system never returns data diverging from the source before hard expiration.

## 14. Practice Exercise

A Product API uses Redis to cache product details; the authoritative source is the Catalog database. The system configures **soft TTL 90 seconds**, **hard TTL 600 seconds**, allowing stale before hard when Catalog fails. Each product has a `sourceVersion`. Some APIs read from a database replica lagging up to 20 seconds.

**Requirements:**

1. An entry loads successfully at **08:00:00**. State the status and valid behavior if requests arrive at 08:01:00, 08:02:00, 08:09:59, and 08:10:00 with no other successful refresh.
2. A refresh starts at 08:02:00 and times out; may the hard mark be pushed to 08:12:00? Explain.
3. If a refresh succeeds at 08:03:00 under a policy calculating deadlines from the last successful load, compute the new `softExpiresAt` and `hardExpiresAt`.
4. If Catalog renames a product at 08:03:15 right after the cache refreshed at 08:03:00, when should invalidation happen? Is waiting for soft TTL safe enough?
5. When the database replica lags and returns a lower version than the cache already saw, how do you prevent refreshing backward in version?
6. Design concurrent refresh limits, backoff, and TTL jitter to avoid many hot keys reloading together.
7. Choose metrics to measure **stale serve ratio**, **hard expiry misses**, **refresh failures**, and **actual lag from commit to invalidation**.

**Quantitative hints:** for the 08:00:00 load, soft expiry = **08:01:30** and hard expiry = **08:10:00**. At 08:01:00 it is fresh; at 08:02:00 and 08:09:59 it is past soft yet before hard; at 08:10:00 the old copy must not be served. A failed refresh **does not reset deadlines**. If refresh succeeds at 08:03:00, soft expiry = **08:04:30** and hard expiry = **08:13:00**, unless business deadlines require shorter limits.

## 15. Design and Testing Checklist

- [ ] Clearly defined soft TTL as **refresh threshold** and hard TTL as **copy-serving limit**.
- [ ] Agreed on which data types are allowed to serve stale inside the soft–hard window.
- [ ] Soft and hard marks derive from **successful loads**, never failed attempts or every access.
- [ ] Hard expiration also respects absolute business validity deadlines if applicable.
- [ ] Source failure past hard TTL has explicit behavior; no silent extensions of old copies.
- [ ] Distinguished Caffeine `refreshAfterWrite`, `expireAfterWrite`, and `expireAfterAccess`.
- [ ] With Redis, stored soft expiry metadata and hard expiry physical TTL; read path still checks deadlines when needed.
- [ ] With Spring Cache, identified the provider and where stale/refresh logic runs.
- [ ] Added single-flight, timeouts, backoff, concurrency caps, and jitter to prevent stampedes.
- [ ] Refreshes never overwrite newer values after commit/invalidation; versioning or proper coordination exists.
- [ ] Accounted for multi-instance local caches, multi-node Redis, and reads from lagging replicas.
- [ ] Measured fresh hits, stale serves, hard expiry misses, refresh latency/errors, source QPS, memory, and actual freshness.
- [ ] Tested clock skew, concurrent read/write races, continuous refresh failures, restarts, and cache provider disconnects.

## Conclusion

**Soft refresh threshold** tells *when to proactively seek fresh data* to cut misses and keep latency low; **hard expiration deadline** tells *when an old copy must no longer be used*. Combining both enables bounded stale-while-revalidate and stale-if-error, yet does not inherently bring consistency with the data source. Proper design adds post-source-change invalidation, race protection, stampede mitigation, capacity caps, and observation of true freshness. Across Caffeine, Redis, and Spring Cache, what matters is verifying behavior at both thresholds and during failures, rather than merely declaring a TTL number.
