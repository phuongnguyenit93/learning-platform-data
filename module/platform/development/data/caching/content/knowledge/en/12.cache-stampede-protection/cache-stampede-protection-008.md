# Serving Stale Data While Refreshing When Permitted by Business Rules

## Learning Objectives

After this lesson, you will be able to:

- Explain how **stale-while-revalidate (SWR)** reduces concurrent requests hitting the source when caches need refreshing, and why it fits only certain data types.
- Distinguish copies that are **fresh**, **eligible for refresh**, **hard-expired**, **invalidated**, and **never loaded**.
- Define a business contract for how long stale copies may be served; avoid confusing availability with correctness.
- Design a read path that serves stale fast, triggers **one bounded per-key refresh**, and never accidentally extends stale lifetimes when refreshes fail.
- Combine Caffeine, Redis, and Spring Cache with soft/hard TTLs, single-flight, retries/backoff, versioning, and post-commit invalidation.
- Test cache stampedes, stale refills, source errors, multiple instances, and cases that must **fail closed** instead of serving stale data.
- Measure p95/p99 latency, source load, stale ratio, data age, refresh efficiency, and cache memory usage.

## 1. Why Can Serving Stale Data Prevent Stampedes?

In the **DATA_CACHING** module, caches exist to reduce latency and source load while controlling correctness, freshness, and capacity. When an ultra-hot cache key expires, thousands of requests can see a **miss** simultaneously and flood the database. This is called a **cache stampede** or *thundering herd*.

Suppose `GET /catalog/products/42` receives 5,000 requests/second. Loading from the database takes 400 ms on average. If concurrent requests miss and **each queries the source independently**, steady-state active source tasks can reach roughly:

\[
5{,}000\ \text{requests/s} \times 0.4\ \text{s}
= 2{,}000\ \text{requests loading the source}
\]

This is an **illustrative estimate**, not a fixed prediction; connection limits, arrival bursts, and degraded response times under overload make reality worse. A cache meant to relieve the database can become the trigger that overloads it right when keys expire.

With **stale-while-revalidate**, while an older entry remains within an allowed window, the API can:

1. **Return the existing copy immediately** to callers without blocking all requests on the source.
2. **Trigger a single refresh job** for that key in the background; many requests do not spawn many independent refreshes.
3. Once the source returns a valid newer value, **replace the copy** and update the timestamp of the last successful load.
4. If refresh fails, retain the old copy **only up to the business-approved cutoff**; never extend it indefinitely.

```mermaid
sequenceDiagram
    participant U1 as Request 1
    participant U2 as Request 2
    participant A as API
    participant C as Cache
    participant R as Refresh coordinator
    participant D as Data Source
    U1->>A: GET product 42
    A->>C: GET + check thresholds
    C-->>A: Past soft, before hard
    A-->>U1: Return permitted stale copy
    A->>R: Schedule refresh for key 42
    U2->>A: GET product 42
    A->>C: GET
    C-->>A: Same valid stale copy
    A-->>U2: Return immediately
    A->>R: Request refresh for same key
    Note over R: Coalesced into one task
    R->>D: Read fresh data
    D-->>R: Newer versioned copy
    R->>C: Controlled cache write
```

**SWR is a read-path technique to cut load and tail latency**, not a guarantee that every response is the latest version. Define **exactly when old copies remain acceptable**. Without that business requirement, simplifying to “if stale, just serve it” is dangerous.

## 2. The Most Critical Condition: How Much Staleness Does the Business Allow?

Not all data may be served stale. Classify by the **harm of making a decision on outdated data**, rather than solely by source response times:

| Data / Read Path | Can Use SWR? | Condition or Alternative |
| --- | --- | --- |
| Help articles, product descriptions | Usually yes | Tolerates slightly delayed updates within a bounded window |
| View counts, aggregate stats | Usually yes | Display “recently updated”; never use for transaction decisions |
| Non-sensitive product categories | Possibly | Define stale limits; invalidate on major changes |
| Reference display prices on pages | Conditionally | Mark as indicative; **Checkout** still verifies price at authoritative Pricing |
| Final checkout prices and taxes | Do not rely on SWR | Verify and calculate from authoritative source at decision time |
| Inventory for order reservation | Do not rely on SWR | Atomic reservation at authoritative Inventory source |
| Balances for money transfers | No | Authoritative ledger/source transaction |
| Recently revoked access permissions | Usually unacceptable stale | Enforce access per security policy and authoritative source |
| Maintenance/safety states needing instant effect | Usually no | Use reliable detection/control mechanisms |

For example, a storefront page can show “5 left in stock” with slight lag, yet checkout placement **must never subtract inventory using that cached count**. Conversely, never serve a cached permission grant once access has been revoked with immediate effect.

### Writing a Verifiable Stale Contract

Instead of writing “cache it for speed,” state explicitly:

> “Product description data may serve copies past the refresh threshold for up to 5 minutes from the **last successful source load**, provided no mandatory invalidation occurred. Beyond the hard cutoff, never serve old copies even if Catalog is failing.”

Such contracts should also specify: which source versions are valid, whether read paths may hit lagging read replicas, how deletions behave, and who approves exceptions. **Entry age since cache write** does not always equal **staleness relative to source commit**.

## 3. Distinguishing Fresh, Valid Stale, and Hard-Expired

An easy-to-implement model computes two thresholds from each successful load:

- **Soft TTL:** threshold when background refresh should begin, e.g., 60 seconds.
- **Hard TTL:** final boundary for serving the existing copy, e.g., 300 seconds.

Suppose valid data loads at **10:00:00**:

| Time | State | Behavior |
| --- | --- | --- |
| 10:00:20 | Fresh | Return cache normally; no refresh needed |
| 10:01:01 | Past soft, before hard | Serve stale if contract allows and try scheduling one refresh |
| 10:01:02 | Refresh running | Other requests keep receiving stale; do not start duplicate loads |
| 10:01:04 | Refresh succeeds | Subsequent requests get new copy; recompute soft/hard from new load per policy |
| 10:04:59 if refresh still failing | Past soft, before hard | May serve stale within business bounds |
| 10:05:00 if refresh still failing | Reached hard | **Do not serve old copy**; miss/read source per contract |

```text
10:00                     10:01                           10:05
  |-------------------------|--------------------------------|
  | FRESH                   | STALE-ELIGIBLE                 | HARD-EXPIRED
  | Serve cache             | Serve old copy + 1 refresh     | Do not serve old copy
```

Two key rules:

1. **Failed refreshes must never reset `loadedAt` or extend `hardExpiresAt`** of an old copy merely because a worker attempted a query.
2. **Hard TTL is a defined boundary**; if the business wants an extended stale-if-error window during source outages, define it as a separate explicit policy/cutoff rather than silently mutating the contract.

Some systems set **physical TTL** to purge keys at hard expiry while storing `softExpiresAt` inside the value. Once Redis physically deletes the key, no stale copy remains to serve; supporting stale-if-error beyond physical TTL requires a separate storage boundary with careful risk and security review.

## 4. SWR Is Not Equivalent to Stale-if-Error or Plain Cache-Aside

| Technique | On Incoming Request | When Source Errors | Primary Goal |
| --- | --- | --- | --- |
| **Single-TTL cache-aside** | Hit returns; miss queries source | Misses can fail | Simple; reduces repeated queries |
| **Stale-while-revalidate** | Past soft, before hard: returns old copy, refreshes in background | May keep serving old copy until hard if contracted | Prevents callers from blocking at refresh thresholds |
| **Stale-if-error** | On load failure, permits old copy within defined error window | Serves old copy up to approved cutoff | Preserves availability during source failures |
| **Refresh-ahead** | Proactively refreshes before expiry, e.g., by schedule/prediction | Requires retries and backoff | Reduces hot-key misses before hard expiry |
| **Single-flight / request coalescing** | One or minimal concurrent loads per key | Waiting requests may time out together | Stops concurrent source reads on miss |

SWR and single-flight are commonly paired, yet **neither replaces the other**. SWR reduces how many requests *wait* for fresh data; if every caller seeing stale spawns a refresh, the database still suffers a stampede. Single-flight reduces parallel loads, yet if the entry has vanished from cache, callers still **wait** on the loader.

## 5. Designing State-Driven Read Flows

A per-key envelope can hold:

```text
CachedEnvelope<T>
  value
  sourceVersion              // if source exposes ordered versions
  loadedAt                   // last successful source load
  softExpiresAt
  hardExpiresAt
  businessValidUntil         // if an absolute business expiry applies
```

The read path must decide based on **business context**:

```mermaid
flowchart TD
    A[GET key] --> B{Copy exists?}
    B -->|No| L[Synchronous load with single-flight]
    B -->|Yes| V{Mandatory invalidation / business-expired?}
    V -->|Yes| L
    V -->|No| H{Reached hardExpiresAt?}
    H -->|Yes| L
    H -->|No| S{Reached softExpiresAt?}
    S -->|No| F[Return fresh copy]
    S -->|Yes| P{Business permits stale?}
    P -->|Yes| R[Serve stale; schedule 1 refresh]
    P -->|No| L
    L --> N{Source returns valid copy?}
    N -->|Yes| U[Controlled cache write; return fresh]
    N -->|No| E[Return approved error/fallback; never exceed hard]
```

This logic runs **at the read boundary**. Mandatory invalidation differs from “entry age passed soft”: a known-invalid copy **must not be served as valid stale** just to improve p99.

### Provider-Independent Pseudocode

```text
get(key, policy):
    e = cache.get(key)
    now = authoritativeClock.now()

    if e == null:
        return singleFlightLoadAndStore(key, policy)

    if policy.mustInvalidate(e) or now >= effectiveHardDeadline(e):
        return singleFlightLoadAndStore(key, policy)

    if now < e.softExpiresAt:
        return e.value

    if !policy.mayServeStale(key, e):
        return singleFlightLoadAndStore(key, policy)

    scheduleRefreshOnce(key, e.sourceVersion, withBackoff=true)
    return e.value

onRefreshSuccess(key, result):
    validate(result)   # permissions, source version, sufficiently fresh source
    candidate = envelope(
        result,
        loadedAt = now(),
        softExpiresAt = now() + softTtl,
        hardExpiresAt = min(now() + hardTtl, businessValidUntil(result))
    )
    conditionalPutIfCurrentGenerationAndVersion(key, candidate)

onRefreshFailure(key, cause):
    recordFailureAndBackoff(key, cause)
    # DO NOT alter loadedAt/hardExpiresAt of the old entry
```

This is **design pseudocode**, not a complete concurrent implementation. Real implementations must explicitly handle **not-found** entries, deletions, cache write failures, non-monotonic versions, deadline control, memory caps, and refresh cancellation on shutdown.

## 6. One Refresh per Key: Single-Flight Is Mandatory for Hot Keys

If 2,000 concurrent requests read a key past its soft TTL, the desired effect is:

```text
Request 1 ─┐
Request 2 ─┼──> stale cache ──> return immediately
Request N ─┘
                |
                +-- only one refresh(key) running
                        |
                        +--> data source
                        +--> safe cache update
```

Maintain a **per-key in-flight refresh state**:

- When no refresh is active, the first caller triggers one.
- While a refresh is running, subsequent callers do not start duplicate work; they still receive stale copies while valid.
- On refresh success or failure, clear the in-flight state and update retry/backoff state accordingly.
- If a refresh stalls, enforce timeouts or recovery so the *refresh-in-progress* flag never stays stuck forever.
- Across many keys, **cap total concurrency and queue depth** so a wave of soft expirations never floods the source.

**Local single-flight only applies within one JVM.** When instances A, B, and C share Redis, each instance can start its own refresh for the same key. That is still better than thousands of refreshes, yet does not guarantee a single **cluster-wide** refresh.

### What When the Cache Is Already Hard-Expired?

SWR only helps while an eligible copy remains. If a key was never loaded, was evicted due to memory pressure, passed its hard TTL, or suffered mandatory invalidation, **no valid stale copy exists** to return. Callers must wait on a controlled load path, use a business-approved fallback, or receive an error.

Single-flight, timeouts, admission control, selective prefetching, and backpressure remain vital here. Never "save latency" by serving stale copies in violation of policy.

## 7. Caffeine: `refreshAfterWrite` Reduces Read-Path Blocking

Caffeine is an in-JVM cache. With a `LoadingCache` backed by a loader, `refreshAfterWrite` marks entries eligible for refresh after a write-based interval; on access, refreshes can run asynchronously while the current read receives the existing value.

Minimal example:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(30_000)
    .refreshAfterWrite(Duration.ofSeconds(60))
    .expireAfterWrite(Duration.ofMinutes(5))
    .recordStats()
    .build(key -> productRepository.load(key.tenantId(), key.productId()));

ProductView view = cache.get(new ProductKey("tenant-9", 42L));
```

Here `ProductKey` and `ProductView` are application types. Differences between the two settings:

- `refreshAfterWrite(60 seconds)`: once an entry ages past 60s and receives an **access**, it becomes eligible for refresh; there is no guarantee every key refreshes automatically at exact second 60.
- `expireAfterWrite(5 minutes)`: bounds entry lifetime under Caffeine's write-based expiration policy; past expiry, reads no longer treat that copy as a hit.
- `maximumSize`: bounds entry count, **not** RAM bytes; eviction can remove keys before hard expiry.
- `recordStats`: tracks hits/misses/loads/evictions; it cannot tell whether a cached value lags behind the source version.

**Verify versions and real stale contracts:** Caffeine retains old values while refreshing or on refresh failures within configured bounds, yet **cannot know** that Pricing revoked a price, permissions changed, or a replica returned a lower `sourceVersion`. For critical data, add business/version checks **outside** or **inside the loader** and invalidate upon source commits.

### Never Use `expireAfterAccess` for a Hard Age Cap

`expireAfterAccess` resets the timer on every access. A continuously read hot key can survive far longer than permitted data age if only sliding expiration exists. When the business mandates “at most 5 minutes from load,” use write/load-time expiration or explicit deadline metadata rather than swapping `expireAfterWrite` for `expireAfterAccess`.

### Notes for Spring Cache + Caffeine

Spring `@Cacheable` integrates with Caffeine via `CacheManager`, yet does not infer soft/hard TTLs from annotations. To rely fully on Caffeine's refresh semantics, ensure an appropriate **`CacheLoader`** is configured and verify how Spring's adapter invokes the loading cache. If you configure a plain Caffeine cache without a loader and rely solely on `@Cacheable` to populate methods, do not assume `refreshAfterWrite` executes asynchronously as desired.

## 8. Redis: Storing Envelopes and Coordinating Refreshes Across Instances

Redis supports **physical** key TTLs via `SET ... EX` or `PEXPIRE`. For custom SWR, a common pattern stores soft/hard timestamps inside the value while setting the hard deadline on Redis.

```json
{
  "value": {
    "productId": 42,
    "name": "Travel Backpack",
    "price": 320000
  },
  "sourceVersion": 29,
  "loadedAtEpochMs": 1790000000000,
  "softExpiresAtEpochMs": 1790000060000,
  "hardExpiresAtEpochMs": 1790000300000
}
```

On successful source load, write:

```redis
SET catalog:v3:t9:42 "<serialized-envelope>" EX 300
```

**This is a syntax and payload illustration**, not a built-in Redis auto-refresh command. The application must:

1. `GET` the key; if missing or past the hard deadline, do not serve stale.
2. If before soft expiry, return immediately.
3. If past soft yet before hard and business permits, return stale and trigger a coordinated refresh.
4. When refresh succeeds, verify version/generation and write the new value + TTL safely.
5. If refresh fails, **never call `EXPIRE` to extend TTL** on the old copy.

Account for clock skew between instances, serialization/network latency, and Redis expiry semantics. When an **absolute hard deadline** is required, check envelope timestamps in addition to provider TTLs. Without reliable source versions, never treat a recent `loadedAtEpochMs` as proof the value reflects latest commits.

### Redis Leases Only Reduce Duplicate Refreshes, Not Guarantee Correctness

One coordination approach elects a single refreshing instance via a lock key:

```redis
SET refresh-lock:catalog:t9:42 "<random-owner-token>" NX PX 5000
```

Instances failing to acquire the lock can **continue serving valid stale copies** without starting extra refreshes. Upon completion, the owner must release the lock via **atomic compare-and-delete** so it never deletes a new worker's lock if the old lease expired.

However:

- A 5-second TTL only bounds the lease; a worker paused for 10 seconds can still resume and `SET` an old value after another instance refreshed.
- Lease renewal lowers expiry probability without eliminating stale workers caused by pauses/network partitions.
- New source commits and invalidations can occur mid-refresh; a refresh lock **is not** a database transaction lock.
- Redis failover/replication can affect lock state; define the failure model rather than claiming unconditional “exactly one worker cluster-wide.”

Therefore, refresh writes must be gated by **sourceVersion, generation, or sink fencing** matching consistency needs, rather than trusting lock ownership alone.

## 9. Spring Cache: When Is a Dedicated Orchestration Layer Needed?

Spring's Cache abstraction simplifies `@Cacheable`, `@CacheEvict`, `@CachePut`, and `CacheManager`. Yet standard `@Cacheable` annotations do not inherently express:

> “If past soft TTL yet before hard TTL, return the old copy immediately, then schedule one bounded background refresh with retry/backoff and version-regression protection.”

When you need those semantics across multi-instance Redis or endpoints with varying stale contracts, an **explicit orchestration service** is far easier to control:

```java
@Service
public class CatalogFacade {
    private final StaleAwareCatalogCache cache;
    private final CatalogRepository repository;
    private final RefreshScheduler refreshScheduler;

    public CatalogFacade(
            StaleAwareCatalogCache cache,
            CatalogRepository repository,
            RefreshScheduler refreshScheduler) {
        this.cache = cache;
        this.repository = repository;
        this.refreshScheduler = refreshScheduler;
    }

    public ProductView getDetail(ProductKey key) {
        CachedProduct entry = cache.get(key);
        Instant now = Instant.now();

        if (entry == null || entry.isHardExpired(now)
                || entry.isInvalidated()) {
            return refreshScheduler.loadRequired(key, repository);
        }

        if (entry.isSoftExpired(now)) {
            refreshScheduler.scheduleOnce(key, entry.sourceVersion(),
                                         repository);
            return entry.value(); // only for endpoints permitting stale
        }
        return entry.value();
    }
}
```

Interfaces `StaleAwareCatalogCache`, `CatalogRepository`, `RefreshScheduler`, `ProductKey`, and `CachedProduct` are hypothetical abstractions; the snippet illustrates **where decisions belong**, not a standalone runnable app. Production code must:

- Separate endpoints **permitting stale** from those requiring fresh/authoritative data; the snippet applies only to the stale-permitted branch.
- Ensure `loadRequired` uses single-flight and timeouts, never returning hard-expired entries on source errors against contract.
- Ensure `scheduleOnce` runs at most one bounded task per key without unbounded queues.
- Guard refresh writes by version/generation to prevent stale worker overwrites.
- Apply TTL/eviction/admission per provider rather than caching arbitrary queries or oversized payloads.
- Handle process restarts: in-RAM refresh tasks vanish on restart, so incoming requests must be able to re-trigger them.

If using `@Async` to schedule refreshes, understand transaction contexts and proxy boundaries; intra-class calls do not automatically pass through Spring proxies. Never spawn unbounded per-request threads.

## 10. Invalidation Events Take Precedence Over Stale Copies

SWR rests on the assumption that **old copies remain safe to serve within an age window**. A source mutation can invalidate that assumption.

Suppose:

1. Cache holds `product42.version=18`, before hard expiry.
2. Reader R receives the old entry and starts a refresh.
3. Writer updates name/price in the DB and commits `version=19`.
4. Invalidator deletes the key or bumps the namespace generation.
5. R finishes reading **version=18** and tries to `SET` it back into the cache.

Without version/generation checks, the cache can be **re-populated with stale data post-invalidation**.

```mermaid
sequenceDiagram
    participant R as Refresh R
    participant D as Authoritative Source
    participant W as Writer
    participant C as Cache
    R->>D: SELECT product42
    D-->>R: v18
    Note over R: Delayed before put
    W->>D: UPDATE + COMMIT v19
    W->>C: EVICT key / bump generation
    R->>C: SET key=v18 (if unguarded)
    Note over C: Stale refill race
```

### Ways to Mitigate the Risk

| Mechanism | Benefit | Limitation |
| --- | --- | --- |
| **Source version** in cache | Distinguishes v18 from v19 | Cannot know v19 if key was just evicted and no watermark remains |
| **Compare-and-set in cache** | Prevents overwriting newer existing values | Insufficient if key is empty after invalidation |
| **Minimum-version marker/tombstone** | Preserves floor that refills must satisfy | Marker needs proper TTL, durability, and atomicity |
| **Namespace generation** | Old loaders write only to old generation keys | New readers must fetch current generation pointer; never regress pointer |
| **Read authoritative source** | Avoids lagging replicas when fresh version is required | Increases load/latency; needs timeout rules |
| **Skip cache on critical decisions** | Never commits business actions on potentially stale data | Loses cache benefits on that specific decision |

With `@CacheEvict`, ensure invalidation runs **after commit** or via outbox/CDC per contract. Eviction commands only remove entries on the targeted provider and do not sync every Caffeine instance automatically. **SWR does not replace invalidation strategy.**

## 11. When the Source Fails Repeatedly, Define Clear Behavior at Every Stage

Suppose Catalog starts timing out at 10:01, while the entry loaded at 10:00 with a 10:05 hard deadline.

| State | Source Behavior | Contract-Compliant SWR Handling |
| --- | --- | --- |
| Cache fresh | Failing | Serve cache without even hitting source |
| Past soft, before hard | Transient failure | Serve stale and retry refresh **with backoff** |
| Past hard | Prolonged failure | Do not serve past hard; use approved fallback or error |
| Key mandatorily invalidated | Failing | Never reuse a copy declared invalid |
| Key never loaded | Failing | No stale copy exists; return error/other fallback |
| Cache store disconnected | Source reachable | Load source within limits or fail per contract |

### Retry Rules

If a key is past soft TTL and every request triggers a refresh, source errors alone can cause a retry storm. Maintain `nextRefreshAttemptAt` **separately from** `loadedAt` and `hardExpiresAt`:

```text
onRefreshFailure(key):
    attempts += 1
    nextAttemptAt = now + boundedExponentialBackoffWithJitter(attempts)
    # Keep loadedAt / hardExpiresAt of old value untouched.

onRequestForSoftExpiredEntry(key):
    if refreshNotInFlight and now >= nextAttemptAt:
        scheduleOneRefresh(key)
    if now < hardExpiresAt and policyAllowsStale:
        serveStale()
    else:
        loadOrFailAccordingToContract()
```

Backoff protects a failing source, yet **must never extend past the hard deadline**. If an API uses a separate stale-if-error policy past hard expiry, its duration and eligibility must be explicitly documented by the data owner rather than letting retries silently alter data policies.

## 12. System-Wide Load Reduction, Not Just Single-Key

SWR turns synchronous cache misses into background refreshes, yet can also **shift a storm from hard expiry to soft expiry** if many keys cross their soft threshold simultaneously.

Combine measures:

1. **Per-key single-flight:** coalesce same-key requests within JVMs and across instances when needed.
2. **Global concurrency limits:** cap total refresh tasks per instance and/or system-wide.
3. **Bounded queues:** when full, refreshes for still-valid stale entries may be skipped; never drop critical business operations.
4. **TTL jitter:** spread soft refresh/expiration times within business bounds.
5. **Admission:** retain only keys likely to be reused, limiting one-off search results or huge responses.
6. **Selective warm-up:** before deploys or generation switches, preload only hot keys with real demand.
7. **Circuit breakers/backoff:** when the source overloads, throttle background refreshes instead of retrying on every request.
8. **Monitor the source:** prioritize protecting API p95/p99 and database health, not just raising cache hit ratios.

### Refresh Budget Sizing Example

Consider 12,000 hot keys, each with ~120s soft threshold. If all keys are read steadily and refreshes succeed:

\[
\frac{12{,}000}{120} \approx 100\ \text{refreshes/second}
\]

If each refresh takes 200 ms, average concurrent tasks are roughly:

\[
100\ \text{refreshes/second} \times 0.2\ \text{s}
=20\ \text{concurrent tasks}
\]

These numbers are for **rough sizing only**. After a synchronized restart, all keys can hit soft TTL together and spike far higher. Use jitter, bounded queues, QPS caps, and real load tests. If multiple cluster instances refresh the same keys redundantly, 100 refreshes/s based on unique keys **no longer reflects** total source queries.

## 13. Comparing Three Multi-Instance Deployment Patterns

| Approach | Mechanism | When Useful | Remaining Issues |
| --- | --- | --- | --- |
| **Local Caffeine + LoadingCache refresh** | Each JVM refreshes aged entries on access | Each instance has distinct working set or duplicate refreshes are tolerable | No auto L1 sync across JVMs; GC pauses/stale loaders |
| **Redis envelope + refresh coordinator** | Shared value and metadata; leases/single-flight coalesce refreshes | Multiple instances share hot keys and source load must drop | Lease expiry, failovers, version/generation, cleanup |
| **Caffeine L1 + Redis L2** | Fast L1 hits, shared L2 data, coordinator governs refreshes | Low internal latency needed and Redis load is high | Two tiers with distinct TTLs/invalidations; stale L1 can mask fresh L2 |

With two-tier caching, refreshing Redis alone **is insufficient**. If Caffeine L1 still holds an old entry and gets read before Redis, users still see stale data. To honor the contract:

- Size L1 TTL/refresh to fit allowed staleness.
- Broadcast invalidation or generation updates to L1 when the source mutates.
- Check `sourceVersion` of served entries when the business enforces watermarks.
- When an instance misses pub/sub or restarts, reconcile version/generation against a trusted source.
- Never renew an L1 entry's lifetime by reloading a **stale copy from L2** without knowing its source age.

For Redis Cluster, evaluate hash slots for locks/values and hot-key concentration; never force all keys into one slot merely for simpler locking. Redis replicas also exhibit replication lag; reading from replicas means a “successful” refresh can still fetch older data than committed on the primary.

## 14. Distinguishing Deletions, Non-Existence, and Source Errors

A `404` response from a source may indicate a **deleted object**, a **never-created object**, or a **lagging replica**. Never treat all of them as transient errors eligible for stale serving:

| Refresh Outcome | Possible Meaning | Action to Consider |
| --- | --- | --- |
| Valid newer version read | Source updated | Controlled cache write with fresh deadlines |
| Timeout/5xx | New data unknown | May serve stale before hard; retry with backoff |
| 404 from authoritative source | Object absent or deleted | Invalidate old value; use tombstones/negative cache per contract |
| 404 from lagging replica | Insufficient proof of deletion | Check trusted source before replacing existing copy |
| Version below required floor | Read source lagging or stale snapshot | Do not regress cache; bounded wait/switch source |
| Permission error or revocation | Old copy is no longer permitted | Never use stale to bypass authorization |

**Negative caching** needs separate TTLs, keys, and invalidation: `NOT_FOUND` may be cached to avoid repeated lookups, yet never cache source errors as `NOT_FOUND`, and always clear negative entries on creation. SWR for deleted values requires caution because “serving old copies until hard expiry” can violate business expectations.

## 15. Trade-Offs Among Latency, Freshness, and Capacity

SWR sharply improves p99 on stale-served requests, at the cost of callers potentially seeing non-latest versions. Meanwhile, retaining stale entries long enough for refreshes to finish also **consumes memory**.

| Choice | Benefit | Trade-Off |
| --- | --- | --- |
| Short soft TTL | Proactive frequent refreshing | Higher source QPS/CPU and refresh volume |
| Long soft TTL | Fewer background refreshes | Cache stays behind updates longer without invalidation |
| Long hard TTL | Sustains availability during brief source outages | Expands maximum permitted stale age; holds RAM longer |
| Short hard TTL | Shrinks entry-age staleness window | Misses, timeouts, and stampedes appear sooner |
| Retaining stale in both L1 and L2 | Fast hits even when Redis/network slows | Two stale copies of differing ages; harder invalidation |
| Aggressive refreshing | Cache updates early | Risks overloading source when many keys soft-expire together |

**There is no universal “optimal TTL.”** Policies depend on source latency, write frequency, hit distribution, stale tolerance, and memory budgets per tenant/cache name. A 20 MiB value rarely read again may not be worth keeping for stale serving even if loading it is expensive.

Also note: hard TTL measured from last successful load **does not prove source lag is bounded by hard TTL**. Loading from a lagging replica or missing an invalidation event leaves a freshly refreshed entry older than valid `sourceVersion`. For genuine freshness SLAs, measure version mismatches and commit-to-invalidation lag.

## 16. Failure Matrix and Behaviors to Verify

| Scenario | Desired Read-Path Behavior | Risk If Unhandled |
| --- | --- | --- |
| Hot key passes soft TTL | Serve valid stale, schedule one refresh | Every request queries source |
| Refresh already running | Other callers get valid stale or shared future | Duplicate refreshes / queue explosion |
| Refresh fails | Backoff, preserve old deadline | TTL accidentally extended forever |
| Reaches hard TTL while source fails | Fail per policy or approved fallback | Unbounded serving past hard limit |
| Cache lacks key initially | Load with single-flight | Fake “stale” served when nothing exists |
| Mandatory key invalidation | Never serve invalidated old copy | Bad data served just to optimize latency |
| Old refresh worker paused | Old worker must not regress newer version | Stale refill poisons cache again |
| Redis lease expires | New worker acquires lease; sink protects version | Old worker overwrites newer worker |
| Caffeine on instance B stale | L1 invalidation/generation or TTL upholds contract | Stale L1 hit hides fresh Redis |
| Post-commit event replay | Safe idempotent ordering | Old payload overwrites newer payload |
| Lagging replica | Write cache only if version meets floor | “Successful refresh” regresses data |
| Multi-key burst | Global concurrency cap, jitter, bounded queue | Background refreshes crash source |

**Serving stale is a conditional business choice, not a default escape hatch when other stampede protections fail.** Tests must cover both **stale-allowed** and **stale-forbidden** paths instead of optimizing p99 blindly.

## 17. Observability and Appropriate SLOs

Recommended metrics:

| Metric | What It Measures | When Spiking Abnormally |
| --- | --- | --- |
| `cache_fresh_hit_ratio` | Share of hits before soft TTL | Low values may mean overly short soft TTL or churn |
| `cache_stale_serve_ratio` | Share of requests served inside SWR window | Slow source/refresh, short soft TTL, or prolonged outage |
| `refresh_attempts/success/failure` | Refresh counts and outcomes | Retry storms, loader errors, or unmet source versions |
| `refresh_inflight` / `refresh_queue_depth` | Refresh concurrency and backlog | Insufficient capacity or too many soft expirations |
| `refresh_coalesced_requests` | Requests absorbed without extra refreshes | Per-key single-flight efficiency |
| `refresh_latency_p95/p99` | Background load tail latency | Is the soft–hard window wide enough? |
| `hard_expiry_miss_total` | Requests arriving after stale cutoff | Need warm-up, faster loads, or tuned policy |
| `source_qps` / `source_latency_p95/p99` | Refresh/miss pressure on source | Is SWR actually shielding the source? |
| `stale_age_at_serve_ms` | Age since successful load when served | Approaching/breaching hard deadline? |
| `source_version_mismatch_rate` | Sampled cache copies lagging behind authoritative version | Invalidation/race/replica lag issues |
| `commit_to_invalidation_lag_ms` | Delay from commit until old copy is invalidated | Outbox/consumer/multi-instance delays |
| `cache_memory_used` / `eviction_rate` | Memory spent holding stale entries and churn | Tight memory, poor admission, or mismatched TTLs |

**Separate two kinds of staleness:**

- **Copy age:** measured from `loadedAt` of the last successful load.
- **Drift from authoritative source:** requires reliable `sourceVersion`/commit timestamps or sampled audits.

An entry loaded 2 seconds ago can still carry an old version from a lagging read replica. Never claim “data is at most 5 minutes behind the database” from `EX 300` alone.

When instrumenting metrics, never use full keys/productIds/userIds as labels due to high cardinality and data leak risks. Use cache name, bounded tenant groups, refresh reason, and sampled traces.

### Illustrative SLOs

A catalog page might choose:

- Read-path `p99` latency stays under measured peak-load target.
- Refresh success rate and `p99 refresh latency` suffice to refresh most hot keys before hard expiry.
- **Zero entries served past `hardExpiresAt`** on the SWR path.
- Invalidation lag from source updates stays within business bounds.
- Version mismatch and cache-write regression rates stay below defined ceilings.

Thresholds must reflect product data and accountability, not blind copies of the 60/300-second numbers from examples.

## 18. Testing with Fault Injection and Realistic Workloads

To prove SWR protects against stampedes, test both **speed** and **correctness**:

1. **Hot key past soft TTL:** send 2,000 concurrent requests; confirm most get valid stale fast and only one refresh runs per coordination scope.
2. **Cold miss:** delete the key completely and send 2,000 requests; verify single-flight/load caps and zero fabricated stale values.
3. **Hard expiry:** let an entry hit its hard deadline while the source times out; verify zero expired copies are served.
4. **Refresh failures:** inject continuous 5xx errors; verify retry backoff, unchanged `loadedAt`, and zero retry storms.
5. **Very slow refresh:** inject latency longer than the soft–hard window; verify which requests get stale vs. wait/error.
6. **Reader refill race:** reader gets v7, writer commits v8 and invalidates, reader puts late; verify version/generation guard blocks it.
7. **Lease expiry:** worker A acquires refresh lease, pauses past TTL, B finishes refresh, A resumes; verify newer version is untouched.
8. **Out-of-order events:** receive v9 before v8; consumer must not use v8 to regress the cache.
9. **Read replica lag:** replica holds v7 while primary holds v8; refresh must not treat v7 as newer when v8 is required.
10. **Multi-instance Caffeine:** A holds v8, B holds v7; verify B's read path meets committed freshness.
11. **TTL jitter across keys:** warm many keys together and let them cross soft TTL; measure concurrency and source QPS.
12. **Queue saturation:** block source and fill refresh queue; system must not spawn unbounded threads or exhaust RAM.
13. **Mandatory invalidation:** emit delete/revocation event; endpoint must not abuse SWR to keep serving removed data.
14. **Different permission contexts:** distinct tenants/users cannot read wrong cached copies due to missing key dimensions.
15. **Pre-hard eviction:** flood cold keys to evict hot keys; verify cold-miss handling works cleanly.

### Illustrative Test Case

```text
Given:
    key product42 = version 7
    loadedAt = 10:00:00
    softExpiresAt = 10:01:00
    hardExpiresAt = 10:05:00
    staleAllowed = true
When:
    At 10:01:30, 1000 requests GET product42 concurrently
Then:
    All served responses must pass policy and be version >= requiredFloor
    Requests may receive version 7 inside the allowed stale window
    Refresh attempts for the same key are coalesced within scope
    loadedAt/hardExpiresAt are not advanced by a failed refresh
    At or after 10:05:00, no response may serve that old envelope
```

A dedicated test must pause refresh R between **source read** and **cache put**, let a writer commit version 8 and invalidate, and then release R. Testing only sequential happy paths misses the most dangerous race.

## 19. Practice Exercise: A Catalog Under Stampede Pressure

A Product API runs four Java instances, each with Caffeine L1, sharing Redis L2. The Catalog database is the source of truth; a read replica can lag up to 10 seconds. One hot product receives **3,000 requests/second**. Catalog p95 load time is **300 ms**. For **product descriptions**, the business allows stale serving before a 5-minute hard TTL, with a 60-second soft TTL. **Checkout prices** and **access permissions** must never be served stale.

**Tasks:**

1. Describe the cache stampede if all requests miss a hot key simultaneously. Estimate concurrent loads without coalescing using `RPS × latency` and explain the estimate's limitations.
2. Sketch the stale-while-revalidate flow: which requests get old copies, which schedule refreshes, and when new copies take effect.
3. Design `CachedEnvelope` with `sourceVersion`, `softExpiresAt`, `hardExpiresAt`, and business-invalidation criteria.
4. Across 4 instances, does **local Caffeine single-flight** guarantee only one cluster-wide refresh? If not, choose suitable Redis coordination and state lease limits.
5. If refreshes fail continuously for 6 minutes, describe responses at minute 2, minute 4, and past minute 5 with no new successful loads.
6. If a writer commits version 8 and evicts Redis, yet reader R holds v7 and puts after eviction, propose two guards to block regression.
7. If a refresh fetches v7 from a replica after primary committed v8, why does resetting TTL from the finished refresh fail to prove data is fresh?
8. Explain why the Checkout endpoint and authorization API must not share the catalog page's stale policy.
9. Define a minimal metric suite covering stale serve ratio, refresh coalescing, hard expiry misses, origin QPS/p99, version mismatches, and L1/L2 memory.
10. Design a test scenario simulating 10,000 keys crossing soft TTL together; recommend global concurrency caps, retry backoff, and TTL jitter.

**Calculation hint:** `3,000 requests/second × 0.3 seconds ≈ 900` concurrent loads if every request queries the source independently in a simple steady-state model. SWR + single-flight drastically cuts loads for **keys still holding valid stale copies**, yet does not by itself solve cold misses, lagging replicas, or post-commit invalidation.

## 20. Pre-Deployment Design Checklist

- [ ] Identified which endpoints/data classes permit stale serving and which require sufficiently fresh source reads.
- [ ] Separated soft TTL, hard TTL, and business validity cutoffs; failed refreshes never extend hard TTLs.
- [ ] Distinguished cache miss, soft-expired, hard-expired, mandatory invalidation, and negative entries.
- [ ] SWR serves stale only when the **existing copy remains permitted** by policy and version watermarks.
- [ ] Single-flight bounds per-key refreshes, with timeouts, backoff, bounded queues, and total concurrency limits.
- [ ] For multi-instance deployments, verified coalescing scope and real Redis lease limitations.
- [ ] Old refreshes cannot regress versions after writer commit/invalidation; reliable guards/generations exist.
- [ ] Caffeine `refreshAfterWrite` and `expireAfterWrite` are configured/tested with an appropriate loader.
- [ ] Redis physical TTL pairs with soft/hard metadata in custom SWR, never extending TTL on refresh errors.
- [ ] Spring Cache abstraction is not mistaken for built-in complex stale-while-revalidate.
- [ ] Accounted for L1/L2, Redis Cluster, replica lag, and tenant/permission-scoped cache keys.
- [ ] Applied TTL jitter, admission, selective warm-up, and memory limits to prevent wide load surges.
- [ ] Tested timeouts, prolonged source outages, hard expirations, failovers, cold misses, and mandatory invalidation.
- [ ] Monitored fresh hits, stale serves, refresh latency/failures, source QPS, API p95/p99, version mismatches, invalidation lag, and memory.

## Conclusion

**Serving stale while refreshing** effectively mitigates cache stampedes when **the business permits bounded update lag**: read requests return quickly from still-valid copies inside the stale window while one per-key background task refreshes data. Yet SWR neither guarantees correctness when the source changes nor replaces hard expiration, invalidation, version control, and authoritative transactions. Combining soft/hard TTLs, single-flight, backoff, properly configured Caffeine/Redis/Spring Cache, and race testing cuts latency and source load while controlling freshness, durability, and cache capacity.
