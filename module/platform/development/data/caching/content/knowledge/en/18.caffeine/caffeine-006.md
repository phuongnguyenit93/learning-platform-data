# Configuring expireAfterWrite, expireAfterAccess, and Custom Expirations

## Learning Objectives

In the **Caffeine** chapter of the **DATA_CACHING** module, this lesson guides you in designing **expiration** policies for JVM-local caches. Caffeine reduces latency and database/Redis load for frequently read data, yet poorly chosen expirations can leave data overly stale, cause periodic source load spikes, or waste memory.

After this lesson, you can:

- Explain how `expireAfterWrite`, `expireAfterAccess`, and `expireAfter(Expiry)` work, and how **reads**, **writes**, and **value replacements** affect expiration.
- Distinguish **logical expiration** from **physical cleanup**, refreshes, capacity eviction, and business invalidation.
- Write concrete Java configurations for each expiration mode; design an `Expiry` handling `FOUND`/`NOT_FOUND` or per-entry deadlines.
- Avoid improperly extending source freshness age when populating Caffeine L1 from Redis L2.
- Use a fake `Ticker` to deterministically test TTL boundaries, access resets, update resets, and custom expirations.
- Spot risks around concurrency, clock skew, `null`-returning loaders, cache stampedes, and stale values written back after invalidation.
- Configure Caffeine in Spring Cache and measure hits/misses, expirations/evictions, heap/GC, source QPS, and p95/p99 to pick TTLs per SLO.
- Know when TTL is only a **maximum staleness cap** and when the system still requires event invalidation or checks against the authoritative source.

## 1. What Is TTL in a JVM Cache?

**Time to live (TTL)** is how long an entry is considered valid under the configured policy. In Caffeine, expiration can be based on age since write, age since last access, or a custom duration computed by the application per value.

A basic read path:

```text
find(cacheKey)
    |
    +-- entry present and not expired --> HIT, return value
    |
    +-- entry absent / expired ---------> MISS
                                          |
                                          +-- load from Redis L2 or source
                                          +-- write to Caffeine per policy
                                          +-- return fresh value
```

TTL by itself **does not verify the source data is still accurate**. For example, a product cached for 5 minutes may have its price updated at minute 1; the cache can continue serving the old price for the remaining window without invalidation or revalidation.

Two questions must be separated:

1. **When must Caffeine stop returning an entry?**
2. **When should the application refresh a value early to hide miss latency?**

Question 1 belongs to **expiration**; Question 2 belongs to **refresh**, prefetching, event invalidation, or cache-aside strategy. Never treat them as synonyms.

### 1.1. Three Expiration Modes to Remember

| Policy | Reference timestamp | Do reads extend it? | Common use cases |
| --- | --- | --- | --- |
| `expireAfterWrite` | Creation or value update | **No** | Bounding age since cached write |
| `expireAfterAccess` | Most recent access per cache semantics | **Yes** | Evicting rarely used entries |
| `expireAfter(Expiry)` | Callbacks computing custom duration on create/update/read | **Per callback code** | Separate positive/negative TTLs, business deadlines, per-value TTLs |

**Capacity limits** such as `maximumSize` or `maximumWeight` form a separate axis. Unexpired entries can still be evicted under capacity pressure.

## 2. Reference Timestamp: Pick the Right Definition of "Fresh"

Suppose product v41 is read from the database at `10:00:00`, stored in Redis L2 at `10:00:01`, and populated into Caffeine L1 at `10:04:00`.

```text
10:00:00  Source returns v41; data validated
10:00:01  Redis L2 stores v41
10:04:00  A pod reads L2 and writes v41 into Caffeine L1
10:05:00  5 minutes elapsed since source validation
```

If L1 uses `expireAfterWrite(5 minutes)`, its clock starts at **10:04:00**, so v41 could stay in L1 until around **10:09:00** without invalidation.

If the business contract states "data validated at the source must not be older than 5 minutes", doing this **improperly resets data age**.

Distinguish clearly:

- **Entry age:** elapsed time since an entry was written into **a specific cache tier**.
- **Source age / freshness age:** elapsed time since a trusted source-version validation timestamp.
- **Business deadline:** absolute wall-clock point when a value is no longer usable, e.g., when a promotion price ends.
- **Retention budget:** how long to retain values to save memory, not necessarily equal to the freshness deadline.

Caffeine uses internal elapsed time for expiration, and **cannot know** `sourceUpdatedAt`, `sourceVersion`, or business deadlines unless your application embeds that metadata into values/policies.

## 3. `expireAfterWrite`: Expire After a Duration Since Write

Configuration:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> products = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();
```

This is **write-based expiration**: an entry expires after an interval from when it was created or replaced in the cache. Normal reads **do not extend write TTL**.

```text
T0    cache.put(K, v41)
T+3m  cache.getIfPresent(K) --> HIT
T+4m  cache.getIfPresent(K) --> HIT
T+5m+ cache.getIfPresent(K) --> MISS (expired since write)
```

Even under continuous user reads, a hot key will not live forever under `expireAfterWrite` without a new write or refresh.

### 3.1. Overwriting the Same Key Can Restart the Age

```text
T0    PUT(K, v41)
T+4m  PUT(K, v42)
T+8m  GET(K) --> still within 5 minutes of the second PUT
T+9m+ GET(K) --> expired barring another update
```

**Watch out:** if a periodic job keeps calling `put(K, v41)` from an old snapshot or stale Redis copy, the write TTL resets even though **`sourceVersion` did not advance**. Caffeine cannot tell whether a `put` represents newer source data.

Therefore, never claim "source data was refreshed" just because L1 was written again. Stronger freshness strategies inspect source metadata/generations or enforce an independent hard deadline.

### 3.2. When to Use It?

- Cache-aside for product details, metadata, and configs with a clear reuse window.
- Hot keys requiring a **ceiling on age since write** despite constant traffic.
- L1 caches that must periodically yield back to L2/source to revalidate per policy.
- Cases not needing per-value TTLs.

### 3.3. What It Does Not Solve

`expireAfterWrite` does not automatically:

- Emit immediate invalidations on database commit.
- Stop duplicate source loads when concurrent requests miss after TTL expiry.
- Guarantee Redis L2 holds the latest version when L1 expires.
- Guarantee expired objects are **physically reclaimed from heap at the exact TTL instant**.
- Stop slow loaders from overwriting newer values across uncoordinated publish paths.

## 4. `expireAfterAccess`: Expire After Inactivity

Configuration:

```java
Cache<String, SearchMetadata> metadata = Caffeine.newBuilder()
        .maximumSize(15_000)
        .expireAfterAccess(Duration.ofMinutes(3))
        .recordStats()
        .build();
```

Access-based expiration suits evicting **idle** entries. A valid access resets the entry's "last accessed" clock; thus:

```text
T0    PUT(K, V)
T+2m  GET(K) -> HIT, resets idle timer
T+4m  GET(K) -> HIT, resets idle timer again
T+7m+ no access >3 minutes -> MISS
```

### 4.1. Differences from Write TTL

| Scenario | `expireAfterWrite(5m)` | `expireAfterAccess(5m)` |
| --- | --- | --- |
| Key read every minute, never overwritten | Still expires ~5 minutes after write | Stays alive indefinitely due to steady accesses |
| Key never read after put | Expires ~5 minutes later | Expires ~5 minutes later |
| Key updated with new value at minute 4 | Write-based age resets | Write also updates access timestamp |
| Bounding staleness of hot keys | Better fit if write time reflects freshness | **Insufficient on its own** |
| Reclaiming abandoned entries | Works, but based on write age | Well-suited for idle eviction |

**Business risk:** if prices, permissions, or inventory use only `expireAfterAccess(15m)`, a continuously read hot key can sit in cache for hours after the source changed. Access time reflects usage frequency, **not proof that source data is still fresh**.

### 4.2. When Does It Fit?

- High-locality data not needing a hard freshness cap driven solely by access.
- Immutable versioned metadata or keys embedding the source version in their name.
- Rarely read entries that should clear quickly when idle.
- Combined with write-based expiration or explicit invalidation to protect freshness.

When an entry is read heavily within tiny intervals, internal access-timestamp tracking may be optimized. Never build business logic requiring every `get` to update a physical timestamp to nanosecond precision.

## 5. Combining `expireAfterWrite` and `expireAfterAccess`

Both fixed expiration policies can be set on the same cache:

```java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .expireAfterAccess(Duration.ofMinutes(2))
        .build();
```

An entry expires once **any configured expiration condition is met**. Think of it as the earlier of:

```text
writeDeadline     = lastWrite + 5 minutes
accessDeadline    = lastAccess + 2 minutes
effectiveDeadline = min(writeDeadline, accessDeadline)
```

### 5.1. Concrete Timeline

```text
T0      PUT(K, V)
T+1m    GET(K) -> HIT; access deadline shifts to T+3m
T+2m    GET(K) -> HIT; access deadline shifts to T+4m
T+3m    GET(K) -> HIT; access deadline shifts to T+5m
T+4m    GET(K) -> HIT; access deadline shifts to T+6m
T+5m+   GET(K) -> MISS because write-based TTL elapsed
```

Continuous reads stop the entry from expiring due to idleness, yet cannot bypass the 5-minute write-based ceiling.

### 5.2. When to Combine Them?

Useful when you want to:

- **Bound maximum age since cache write**.
- **Reclaim idle keys sooner**.
- Avoid writing custom per-value callbacks.

For example, cached settings: write TTL 30 minutes, idle TTL 5 minutes. Unused keys disappear quickly; hot keys still reload/refresh once the write TTL expires.

If you need `FOUND` TTL of 5 minutes and `NOT_FOUND` TTL of 20 seconds, combining two shared fixed policies **does not satisfy per-value requirements**; use variable expiration or separate named caches.

## 6. `expireAfter(Expiry)`: Custom Per-Value Expiration

**Variable expiration** lets the application specify entry lifetimes via three callbacks:

```text
Expiry<K, V> (core callbacks):
  expireAfterCreate(K key, V value, long currentTime) -> long
  expireAfterUpdate(K key, V value, long currentTime,
                    long currentDuration) -> long
  expireAfterRead(K key, V value, long currentTime,
                  long currentDuration) -> long
```

This is a **condensed signature outline**, not Java code redeclaring the interface. When implementing, import `com.github.benmanes.caffeine.cache.Expiry` and override Caffeine's actual methods.

Callbacks return **expiration durations in nanoseconds** per API contract. The unit is not milliseconds, and `currentTime` is Caffeine's internal nanosecond clock from an arbitrary origin—**never Unix epoch milliseconds**.

| Callback | When invoked? | Relevant inputs | Common choice |
| --- | --- | --- | --- |
| `expireAfterCreate` | New entry enters cache | Key, value, internal time | Pick initial TTL |
| `expireAfterUpdate` | Existing entry is updated | New value, time, current duration | Recompute TTL for new state |
| `expireAfterRead` | Entry is read | Current value and remaining duration | Keep current duration or extend intentionally |

### 6.1. Using `currentDuration` Properly

`currentDuration` is the **remaining duration** under the variable-expiration policy, in nanoseconds at the instant Caffeine invokes the callback. It is not an absolute `expireAt` timestamp.

If reads must not extend the deadline:

```java
@Override
public long expireAfterRead(
        String key,
        LookupResult value,
        long currentTime,
        long currentDuration) {
    return currentDuration;
}
```

To emulate per-value idle expiration, `expireAfterRead` can deliberately return a new duration. For data with hard deadlines, avoid accidentally resetting the full TTL on every read.

### 6.2. Zero TTL and Excessively Long Durations

- A duration of **0** means the entry should expire immediately per policy.
- Durations must be non-negative and valid within `long` and API limits.
- Extremely long durations keep entries around too long, masking source updates.
- When converting units via `TimeUnit`/`Duration`, watch for overflow and rounding.
- Never compare system wall-clock timestamps directly against Caffeine's `currentTime`.

When the source provides an absolute deadline, compute the **remaining interval** from a trusted `Clock` and return the corresponding nanoseconds.

## 7. Complete Example: Different TTLs for FOUND and NOT_FOUND

Defending against **cache penetration** often caches verified `NOT_FOUND` markers to reduce queries for nonexistent keys. However, `NOT_FOUND` must expire quickly because the entity could be created afterward.

Assume the application defines:

```java
public record LookupResult(
        boolean found,
        ProductSnapshot product,
        long sourceVersion
) {
    public static LookupResult notFound(long version) {
        return new LookupResult(false, null, version);
    }
}
```

In this record, `product` is null only when `found=false`. Callers must check `found`; **never treat a database timeout as NOT_FOUND**.

### 7.1. Caffeine Variable TTL by Status

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.util.concurrent.TimeUnit;

Cache<String, LookupResult> productCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfter(new Expiry<String, LookupResult>() {
            private long ttl(LookupResult value) {
                return value.found()
                        ? TimeUnit.MINUTES.toNanos(5)
                        : TimeUnit.SECONDS.toNanos(20);
            }

            @Override
            public long expireAfterCreate(
                    String key, LookupResult value, long currentTime) {
                return ttl(value);
            }

            @Override
            public long expireAfterUpdate(
                    String key, LookupResult value,
                    long currentTime, long currentDuration) {
                return ttl(value);
            }

            @Override
            public long expireAfterRead(
                    String key, LookupResult value,
                    long currentTime, long currentDuration) {
                return currentDuration;
            }
        })
        .recordStats()
        .build();
```

Semantics:

- Creating a `FOUND` entry: **5-minute** TTL.
- Creating a `NOT_FOUND` entry: **20-second** TTL.
- Replacing state or version via `put`: recomputes TTL from the new value.
- Reading only: **does not renew remaining TTL**, returning `currentDuration`.
- The cache still needs `maximumSize` so it does not hold unbounded keys generated during the TTL window.

### 7.2. The Issue with NOT_FOUND

```text
T0    Database confirms SKU-999 does not exist.
T0    Cache stores NOT_FOUND with 20-second TTL.
T+5s  A CREATE operation inserts SKU-999 successfully.
T+6s  Client reads SKU-999.
```

Without invalidation, the client keeps receiving `NOT_FOUND` for the remaining window. **Short TTLs only shrink the wrong-answer window**; they do not eliminate it. If the SLA requires seeing `CREATE` immediately after commit, emit invalidations or query the authoritative source on critical paths.

Never fold `SOURCE_TIMEOUT`, `PERMISSION_DENIED`, or `RATE_LIMITED` into a `NOT_FOUND` marker merely because a loader yielded no value.

### 7.3. Why Returning `null` from a Loader Is Not Negative Caching

With `Cache.get(key, mappingFunction)`, returning `null` stores no entry. Subsequent requests keep missing; if a nonexistent key is polled continuously, the source gets hit repeatedly.

Caching negative results requires a non-null wrapper like `LookupResult` above, paired with an explicit TTL and invalidation policy.

## 8. Variable TTL from Source Deadlines Without Resetting "Data Age"

A critical scenario in **Caffeine L1 + Redis L2** systems: L2 returns a payload validated at the source earlier, and L1 must not grant a full fresh lifetime just because it just received the value.

Suppose:

```json
{
  "sku": "SKU-123",
  "sourceVersion": 42,
  "priceVnd": 1090000,
  "validUntilEpochMillis": 1796443500000
}
```

`validUntilEpochMillis` is an **illustrative contract deadline** for this data snapshot, not necessarily a promotion end date. The app carries this metadata from source/L2 into L1 values.

### 8.1. Immutable Value with Deadline

```java
public record CachedPrice(
        String sku,
        long sourceVersion,
        long priceVnd,
        long validUntilEpochMillis
) {}
```

An `Expiry` using `Clock` computes remaining TTL capped by a local max TTL:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Clock;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

Clock clock = Clock.systemUTC();
long localMaxTtlMillis = Duration.ofMinutes(2).toMillis();

Cache<String, CachedPrice> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfter(new Expiry<String, CachedPrice>() {
            private long remainingTtlNanos(CachedPrice value) {
                long remainingMillis = Math.max(
                        0L, value.validUntilEpochMillis() - clock.millis());
                long ttlMillis = Math.min(
                        localMaxTtlMillis, remainingMillis);
                return TimeUnit.MILLISECONDS.toNanos(ttlMillis);
            }

            @Override
            public long expireAfterCreate(
                    String key, CachedPrice value, long currentTime) {
                return remainingTtlNanos(value);
            }

            @Override
            public long expireAfterUpdate(
                    String key, CachedPrice value,
                    long currentTime, long currentDuration) {
                return remainingTtlNanos(value);
            }

            @Override
            public long expireAfterRead(
                    String key, CachedPrice value,
                    long currentTime, long currentDuration) {
                return currentDuration;
            }
        })
        .build();
```

**Core point:** when L1 receives a `CachedPrice` that is already 4 minutes old with 1 minute left before its hard deadline, L1 grants **at most 1 minute**, not a fresh 2 or 5 minutes from now.

### 8.2. Never Confuse `currentTime` in `Expiry` with Unix Epoch

`currentTime` passed by Caffeine comes from an internal monotonic ticker/clock. **Never subtract `validUntilEpochMillis - currentTime`.** One is epoch milliseconds; the other is nanoseconds from an arbitrary origin.

This example uses `Clock.systemUTC()` to compute distance to the Unix deadline. In production:

- Pod clocks can drift; choose deadline origins and safety margins accordingly.
- If the wall clock jumps forward or backward after duration assignment, Caffeine does not re-check the absolute deadline on reads when `expireAfterRead` just returns `currentDuration`.
- For strict security/transactional rules, check the deadline at **decision time** or use versioning/fencing rather than relying on TTL alone.
- For unusually far deadlines, guard against `long` overflow when converting or cap TTL conservatively.
- If the deadline already passed, `TTL=0`; read logic must never serve that value as a hit.

### 8.3. Why Pair sourceVersion with TTL?

Two entries can both be unexpired yet represent **different versions**. For example, the DB commits v43 while L1 still holds v42 with 30 seconds of TTL left.

TTL bounds age per policy; `sourceVersion` distinguishes old vs. new for invalidation, conditional updates, and out-of-order refresh results. **Never use the L1 write timestamp as a business version.**

## 9. Data-Driven Lifetimes: Design Strategy Before Writing `Expiry`

Not all values share the same TTL needs. A decision table:

| Data domain | Characteristics | Suggested Caffeine policy | Watch out for |
| --- | --- | --- | --- |
| Product detail | Read-heavy, moderately updated | Write TTL + event invalidation | Never serve wrong price past hard SLA |
| Search metadata | Many keys, skewed access | Access TTL + capacity | Hot keys still need separate freshness |
| Negative lookup | Key might soon be created | Short variable TTL for NOT_FOUND | Invalidate on CREATE/RESTORE |
| Configuration snapshot | Rarely changes, high impact | Moderate write TTL + version events | May need bypass for urgent changes |
| Promo price with deadline | Validity ends at fixed clock time | Variable TTL from remaining deadline | Clock skew; validate transactions |
| Search result lists | Large payloads, churn and shifting ranks | Short/variable TTL + versioned keys | Lists, pages, facets all need invalidation |
| Permissions / entitlements | Strict correctness required | Very conservative TTL or avoid caching decisions | Never prolong revoked access via access TTL |
| Content-hash immutable data | Key embeds version/hash | Favor access eviction/capacity | Source still enforces auth and separate deadlines |

### 9.1. Choosing TTL Using a Freshness Budget

Let:

- `Fmax`: maximum staleness tolerated by the business.
- `Linvalidation`: worst-case invalidation delivery delay.
- `Lreplica`: read replica or secondary index lag.
- `Cskew`: clock-skew allowance when wall-clock deadlines apply.

Local TTL should never be picked in isolation from these terms. For pricing with `Fmax=30 seconds`, setting `expireAfterAccess(10 minutes)` and hoping invalidation never drops messages is unsafe.

**Never turn a rule of thumb into a hard guarantee:** if immediate read-after-write is required, enforce read/write/version protocols at the source rather than assuming a small TTL covers it.

### 9.2. Risk-Profile-Based TTLs

Some values tolerate 5-minute staleness, whereas transaction decisions require real-time checks. Split into two cache names/read paths even when hitting the same underlying data:

- Display/suggestion path: optimizes latency within a stale budget.
- Checkout/authorization path: verifies authoritative source or live version/state.

A single convenient cached method should not blur distinct business contracts.

## 10. Comparing Expiration, Refresh, and Invalidation

Three mechanisms with distinct roles:

| Mechanism | When triggered? | Can stale values still be served? | Guarantees you must NOT infer |
| --- | --- | --- | --- |
| **Expiration** | Entry passes policy limit | New lookups must not treat expired entries as valid HITs | Does not know when DB changed |
| **Refresh** | Reload triggered per config/reads | Possibly during refresh, per loading-cache semantics | Does not guarantee source already has newer version |
| **Invalidation** | Business event or explicit API removal | Other readers/L1 pods can retain copies until event arrives | Does not form a distributed transaction across DB, broker, and cache |

### 10.1. `refreshAfterWrite` Example

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofMinutes(4))
        .expireAfterWrite(Duration.ofMinutes(5))
        .build(key -> repository.loadSnapshot(key));
```

- `refreshAfterWrite(4m)` marks entries **eligible** for refresh after 4 minutes; in a loading cache, a subsequent access triggers refresh—not a cron running every 4 minutes.
- Caffeine may keep serving the existing value while refresh runs, per loading-cache semantics.
- `expireAfterWrite(5m)` is the entry's expiration bound since write, not a guarantee that "refresh always succeeds before minute 5".
- On source timeouts/exceptions, fallbacks, stale retention, and alerting must obey the freshness SLA.
- If the source returns v41 from a lagging replica, a completed refresh still holds stale data; add `sourceVersion`/fencing when needed.

**Never mentally equate `expireAfterWrite` with `refreshAfterWrite`:** one decides when an entry becomes invalid, the other orchestrates reloading.

### 10.2. Stale Refresh Results Arriving After an Update

```text
T1 Refresh A reads Product v41 and stalls.
T2 DB commits Product v42.
T3 Event consumer invalidates key.
T4 Refresh A finishes and tries to publish v41.
```

Even a properly configured TTL cache can suffer **stale refills** if writers and callbacks do not share a protocol.

Depending on provider and update flows, design:

- Candidates carrying version metadata from the same source snapshot.
- Version/generation conditional publishing at write points.
- Replayable invalidations that do not silently drop events.
- Critical read paths checking the source or minimum required version.

**An `Expiry` callback is not the place to implement regression-blocking transactions.** It only determines how long an already accepted entry remains valid.

## 11. Logical Expiration and Physical Cleanup Happen at Different Times

An entry expiring at T+60s **stops being returned as a hit**, yet the node holding it can stay inside Caffeine's internal structures temporarily until maintenance reclaims it.

```text
T0     PUT(K, V), TTL=60s
T+60s  Entry logically invalid
T+70s  Low traffic: internal metadata may not be physically evicted yet
T+80s  GET(K) -> MISS; maintenance cleans up depending on activity
```

Caffeine performs expiration maintenance piggybacked on cache operations and does not promise nanosecond-exact global scans. For very low-traffic caches, configure a scheduler to prompt cleanup.

### 11.1. `Scheduler.systemScheduler()`

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Scheduler;

var cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(java.time.Duration.ofSeconds(60))
        .scheduler(Scheduler.systemScheduler())
        .build();
```

`Scheduler.systemScheduler()` relies on Java runtime/Caffeine scheduling capabilities. The scheduler helps drive **prompt expiration**, yet does not promise:

- Exact cleanup at second 60 down to the nanosecond.
- Instant JVM GC reclaiming all bytes of the value.
- Invalidation callbacks broadcast across all pods.
- Previously returned values disappearing from caller references.
- Automatic source reloads for future lookups.

### 11.2. `Cache.cleanUp()`

`cache.cleanUp()` triggers pending maintenance work. Useful for verifying cleanup in tests and deliberate operational tasks.

**Never call `cleanUp()` on every request** just to see size shrink immediately, as it adds CPU/contention without changing lookup correctness. Measure maintenance/heap and use a scheduler or background worker when needed.

### 11.3. Size Does Not Necessarily Drop Synchronously

`estimatedSize()` is an **approximate** entry count affected by pending maintenance. In TTL tests, use:

1. `getIfPresent(key) == null` to verify logical expiration.
2. `cleanUp()` followed by `estimatedSize()` when verifying physical cleanup.

Never rely solely on `estimatedSize()==0` immediately after advancing a fake clock as the sole test for expiration.

## 12. `maximumSize` and TTL Are Independent Limits

TTL does not cap peak memory usage. A cache receiving 100,000 requests for **100,000 distinct keys** in one second can still hold 100,000 entries before a 5-minute TTL expires.

Combining both:

```java
Cache<String, ProductSnapshot> bounded = Caffeine.newBuilder()
        .maximumSize(30_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();
```

- `maximumSize` caps **target entry count**; Caffeine evicts by capacity when needed.
- `expireAfterWrite` caps age since write.
- Unexpired entries can still be evicted due to capacity.
- Expired entries can remain briefly in internal structures before cleanup.

If value sizes vary dramatically, consider `maximumWeight` and a `weigher` instead of counting entries alone. **Weight is an application-chosen unit**, not automatically true heap bytes.

### 12.1. Do Not Ignore Heap and GC

Living entries keep value and key object graphs alive, raising live heap. Monitor:

- Used heap, GC pauses/throughput, RSS/container memory.
- Entry count/weighted size (when tracked).
- Hit rate, eviction causes, and hot-key counts.
- Redis QPS or origin QPS spikes driven by evictions.
- Application p95/p99; high cache hit rates do not guarantee good p99 if GC degrades.

### 12.2. Longer TTLs Are Not Always Cheaper

Longer TTLs can boost hit rate yet:

- Retain rarely used values longer, raising memory usage.
- Widen staleness windows without invalidation.
- Hold negative `NOT_FOUND` entries longer, hiding new records.
- Accumulate old version/key groups.
- Lower source QPS while raising GC/network/serialization overhead.

TTL decisions must **jointly weigh latency, source QPS, RAM, and freshness**.

## 13. Caffeine L1 and Redis L2: Expirations Must Coordinate

In a multi-tier setup:

```mermaid
flowchart TD
    A[API reads key K] --> B{Is Caffeine L1 still valid?}
    B -->|HIT| C[Return value from JVM]
    B -->|MISS| D{Redis L2 hit and valid version?}
    D -->|HIT| E[Compute remaining hard TTL]
    E --> F[Populate Caffeine L1 not exceeding deadline]
    F --> C
    D -->|MISS| G[Bounded single-flight/source load]
    G --> H[Receive snapshot with version/deadline]
    H --> I[Write L2 then L1 per consistency policy]
    I --> C
```

### 13.1. L1 TTL Must Not Exceed the Committed Source TTL

Example:

```text
T0   Origin returns Product v42, source freshness deadline = T0+5m
T+4m Redis L2 returns v42 to a new pod
Pod L1 configures fixed expireAfterWrite(5m)
T+8m Pod can still HIT v42 without invalidation
```

If the SLA caps age at 5 minutes from T0, a fixed TTL **violates the contract**. Two design options:

1. Carry `validUntil` in the L1 value and use `Expiry` to grant **remaining TTL**, as in Section 8.
2. When per-entry TTL is unnecessary, **check the deadline on the read path** and reject stale data; account for network/CPU cost of revalidation.

Never simply set `TTL_L1 <= TTL_L2` and assume source freshness holds. L2's TTL has already partly elapsed before L1 loads the entry.

### 13.2. Redis and Caffeine Do Not Share an Expiration Clock

- Redis `EXPIRE/PEXPIRE` tracks TTL per key inside Redis.
- Caffeine expiration runs against **each JVM's** ticker/time policy.
- Both tiers can share a source deadline yet still see clock drift, network latency, and independent evictions.
- Redis keys can be evicted under memory pressure before TTL; Caffeine entries can similarly be evicted by capacity.
- Never assume "Redis expired" automatically removes matching entries from every Caffeine L1.

When computing remaining TTL from Redis, anchor on a **trusted absolute deadline**, rather than granting a full fresh L1 TTL on every Redis hit.

### 13.3. Distributed Invalidation Is Still Required

When the DB commits v43, L1 caches across pods do not know automatically. Apply:

- Replayable, duplicate-tolerant invalidation events.
- Conservative L1 TTLs within allowed staleness.
- Source-version/generation checks when business rules require them.
- Source bypass/revalidation at critical decision points.

Caffeine L1 is local; Spring `@CacheEvict` on one pod does not clear Caffeine across the cluster without a distribution mechanism.

## 14. Spring Cache: TTL Configuration Lives in the Provider

`@Cacheable` declares cache name and key:

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#tenantId + ':' + #sku"
)
public ProductSnapshot loadProduct(String tenantId, String sku) {
    return repository.loadSnapshot(tenantId, sku);
}
```

**This annotation does not define expiration.** With `CaffeineCacheManager`, TTL is configured on the Caffeine builder or cache instance registered with the manager.

### 14.1. Spring Java Config Example

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
@EnableCaching
public class CacheConfiguration {

    @Bean
    CacheManager caffeineCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
                "product-detail");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(5))
                .recordStats());
        return manager;
    }
}
```

If `product-detail` needs variable `Expiry` while another cache needs access TTL, configure **distinct cache configurations/profiles** via CacheManager or explicit registration. Do not expect `@Cacheable` to infer per-payload TTLs unless the provider is explicitly wired to do so.

### 14.2. Common Spring Misunderstandings

- The Spring Cache abstraction does not automatically stack Caffeine L1 in front of Redis L2; build an explicit orchestrator or cache adapter.
- `@Cacheable(sync = true)` requests same-key load synchronization within provider capabilities, not cluster-wide distributed single-flight.
- In proxy-based interception, calling `this.loadProduct(...)` within the same bean **skips the cache interceptor**.
- `@CacheEvict` only invalidates; it does not make DB + cache atomic or cross-pod.
- Variable `Expiry` requires values carrying deadline metadata; test nulls, `Optional`, and serialization formats.
- Caffeine/Redis/Spring behavior varies across versions; verify real provider behavior before building dashboards/metrics.

## 15. Concurrency at TTL Expiration: Avoiding Cache Stampedes

Suppose a hot key sees 1,000 requests/second with a 60-second TTL. Upon expiration, many threads can observe a miss before a loader writes the new value.

```text
T0   K expires
T1   200 concurrent requests ask for K
T2   If GET -> DB -> PUT is uncoordinated:
     many requests can query DB simultaneously
```

### 15.1. Use Atomic Per-Key Loading

With Caffeine:

```java
ProductSnapshot value = productCache.get(
        canonicalKey,
        key -> repository.loadSnapshot(key));
```

`Cache.get(key, mappingFunction)` atomically computes the value per key within **one cache object**, preventing duplicate concurrent computations for the same key inside that scope.

**Do not infer:**

- Only one loader runs across the whole multi-pod cluster.
- There is a global concurrency cap across **different keys**.
- The loader definitely reads the latest version from the source.
- A `null` result is negative-cached.
- Waiters never time out if the loader hangs.

### 15.2. TTL Jitter and Hard Deadlines

If 10,000 entries prewarm together, a fixed 300-second TTL causes them to expire in lockstep, creating an origin burst. Use controlled variable-TTL jitter:

```text
Business max TTL = 300 seconds
Choose per-entry TTL in range 270–300 seconds
```

Keys expire spread out over time **without exceeding 300 seconds of age**. Jitter should be chosen deterministically/per-write, never randomly on every read.

If `Expiry` picks random TTLs inside `expireAfterRead`, hot keys get extended or shortened erratically per request. Normally apply jitter **at create/update** and return `currentDuration` on read.

TTL jitter **does not replace** single-flight, rate limits, or concurrency limits; event invalidations can still chill large batches of keys together.

### 15.3. Stale-While-Revalidate Only When Permitted

A soft TTL can trigger background refresh before hard TTL while serving the existing value within contract limits. However, for permissions, payments, or inventory at decision points, serving stale data is typically disallowed.

If you have separate soft and hard TTLs, never blindly map them onto `expireAfterAccess` and `expireAfterWrite`: they measure **two different kinds of time**. Use explicit value metadata/states and clear refresh strategies.

## 16. Engineering Notes: Mutable Values, Expiry Callbacks, and Clocks

### 16.1. Values Should Be Immutable

If a value contains a mutable `List` modified elsewhere after `put`, Caffeine does not re-invoke `expireAfterUpdate`. If TTL policy inspects a mutated field, expiration stops matching the actual state.

Best practices:

- Use immutable records/value objects for snapshots.
- On data change, create a new instance and `put`/conditionally update.
- Never silently mutate versions or deadlines inside cached objects.
- If caching large collections, ensure no accidental lingering references bloat heap or cause data races.

### 16.2. `Expiry` Callbacks Must Be Fast, Deterministic, and Non-Blocking

Caffeine invokes `Expiry` while performing cache operations. If a callback:

- Calls a database or HTTP API.
- Waits on a Redis lock.
- Serializes large objects.
- Writes synchronous logs with full payloads.

then cheap cache operations stall and suffer contention. **TTL policies should compute purely from existing metadata**, never run distributed workflows inside callbacks.

### 16.3. Monotonic Tickers and Wall Clocks Have Different Roles

- Caffeine `Ticker` provides nanoseconds from an arbitrary origin, suited for elapsed durations.
- `Clock` or Instant/epoch timestamps handle absolute deadlines from sources.
- Never subtract `System.nanoTime()` from `Instant.now().toEpochMilli()`.
- If a test uses a fake ticker while callbacks call real `System.currentTimeMillis()`, variable deadline tests **become non-deterministic**.
- For time-based business logic, inject a testable `Clock` and check deadlines at decision points when strict accuracy is needed.

### 16.4. Practical Precision of Expiration Timing

Do not expect all threads to observe expiration at the exact same nanosecond; operation start timing, ticker resolution, maintenance, and concurrency all affect observation. Write tests clearly **before deadline**, **after deadline**, and under concurrency rather than asserting a race right on the nanosecond boundary.

## 17. Testing with a Fake `Ticker`: Never Use `Thread.sleep`

Caffeine accepts a `Ticker` so tests can control expiration time. Waiting via `Thread.sleep(300_000)` is both slow and flaky due to OS scheduling, GC, and machine load.

The Java + JUnit 5 example below assumes Caffeine/JUnit dependencies are configured:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeineExpiryTest {
    private final AtomicLong nowNanos = new AtomicLong();

    private Ticker testTicker() {
        return nowNanos::get;
    }

    private void advanceSeconds(long seconds) {
        nowNanos.addAndGet(TimeUnit.SECONDS.toNanos(seconds));
    }

    @Test
    void writeTtlIsNotExtendedByReads() {
        Cache<String, String> cache = Caffeine.newBuilder()
                .expireAfterWrite(Duration.ofSeconds(10))
                .ticker(testTicker())
                .build();

        cache.put("K", "v1");
        advanceSeconds(6);
        assertEquals("v1", cache.getIfPresent("K"));

        advanceSeconds(5); // 11 seconds total since write.
        assertNull(cache.getIfPresent("K"));
    }

    @Test
    void accessTtlIsExtendedByHits() {
        Cache<String, String> cache = Caffeine.newBuilder()
                .expireAfterAccess(Duration.ofSeconds(10))
                .ticker(testTicker())
                .build();

        cache.put("K", "v1");
        advanceSeconds(6);
        assertEquals("v1", cache.getIfPresent("K"));

        advanceSeconds(6);
        assertEquals("v1", cache.getIfPresent("K"));

        advanceSeconds(11);
        assertNull(cache.getIfPresent("K"));
    }

    @Test
    void combinedPoliciesUseEarlierDeadline() {
        Cache<String, String> cache = Caffeine.newBuilder()
                .expireAfterWrite(Duration.ofSeconds(20))
                .expireAfterAccess(Duration.ofSeconds(8))
                .ticker(testTicker())
                .build();

        cache.put("K", "v1");
        advanceSeconds(6);
        assertEquals("v1", cache.getIfPresent("K"));

        advanceSeconds(6);
        assertEquals("v1", cache.getIfPresent("K"));

        advanceSeconds(9); // 21 seconds since write, despite read at second 12.
        assertNull(cache.getIfPresent("K"));
    }
}
```

### 17.1. Why Are These Tests More Stable Than Sleep?

- `Ticker` does not depend on wall-clock time.
- In the write-TTL test, a mid-window read leaves the expiry deadline unchanged.
- In the access-TTL test, each hit resets the idle window.
- The combined test proves the **write deadline** stops the entry despite recent reads.

### 17.2. Testing Physical Cleanup Separately

```java
nowNanos.addAndGet(TimeUnit.SECONDS.toNanos(30));
cache.cleanUp();
long afterMaintenance = cache.estimatedSize();
```

This snippet assumes `cache` and `nowNanos` already in scope inside a test; it is not a standalone method. Verify logical expiration with `getIfPresent` first, then call `cleanUp()` when verifying maintenance eviction.

**Never use `estimatedSize()` before maintenance as proof an entry is still valid.**

## 18. Testing Variable TTL and Update Conditions

A test should prove 5-minute `FOUND` and 20-second `NOT_FOUND` entries are not extended by reads.

### 18.1. Test Suite with a Fake Ticker

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.*;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class VariableExpirationTest {

    @Test
    void foundAndNotFoundHaveDifferentTtl() {
        AtomicLong clock = new AtomicLong();
        Ticker ticker = clock::get;

        Cache<String, Boolean> cache = Caffeine.newBuilder()
                .ticker(ticker)
                .expireAfter(new Expiry<String, Boolean>() {
                    long ttl(Boolean found) {
                        return found
                                ? TimeUnit.MINUTES.toNanos(5)
                                : TimeUnit.SECONDS.toNanos(20);
                    }

                    @Override
                    public long expireAfterCreate(
                            String key, Boolean value, long now) {
                        return ttl(value);
                    }

                    @Override
                    public long expireAfterUpdate(
                            String key, Boolean value,
                            long now, long currentDuration) {
                        return ttl(value);
                    }

                    @Override
                    public long expireAfterRead(
                            String key, Boolean value,
                            long now, long currentDuration) {
                        return currentDuration;
                    }
                })
                .build();

        cache.put("FOUND", true);
        cache.put("NOT_FOUND", false);

        clock.addAndGet(TimeUnit.SECONDS.toNanos(21));
        assertEquals(Boolean.TRUE, cache.getIfPresent("FOUND"));
        assertNull(cache.getIfPresent("NOT_FOUND"));

        clock.addAndGet(TimeUnit.MINUTES.toNanos(5));
        assertNull(cache.getIfPresent("FOUND"));
    }
}
```

`Boolean` here merely simulates `FOUND`/`NOT_FOUND` for TTL testing. In real systems, values carry payloads/source metadata, and status should be modeled explicitly rather than using a boolean when outcomes include permission denied or timeouts.

### 18.2. Testing Intentional Update TTL Resets

Example:

```text
T0      PUT(K, FOUND)      -> TTL 5 minutes
T+4m    PUT(K, NOT_FOUND)  -> TTL per new value is 20 seconds
T+4m15s GET(K)             -> still sees NOT_FOUND
T+4m25s GET(K)             -> MISS
```

Also test `NOT_FOUND → FOUND` and confirm the 5-minute TTL applies to the new value. **Never infer source state from cache operations alone**: if real `DELETE`/`CREATE` events happen, coordinate invalidation/versioning to avoid version regression.

### 18.3. Testing Hard Deadlines

For `CachedPrice.validUntilEpochMillis`:

1. Inject a fixed `Clock` and a fake `Ticker` starting from a controllable point.
2. Set the source deadline 30 seconds ahead.
3. Populate L1; the app must grant at most 30 seconds.
4. Advance both clocks together and confirm `MISS` after the deadline.
5. Repopulating from L2 when the source deadline **already passed** must be rejected or assigned TTL 0.
6. Test inter-pod clock skew, very distant deadlines, and old-version values.

A fake ticker alone **does not control `Clock.systemUTC()`** inside callbacks; inject a testable `Clock` for deterministic tests.

## 19. Concurrency, Error, and Operational Test Matrix

| Scenario | Verification target |
| --- | --- |
| `expireAfterWrite(10s)`, read at 6s | Hits at 6s; misses after 10s from write |
| `expireAfterAccess(10s)`, hit every 6s | Entry keeps hitting as idle resets |
| Combined write 20s, access 8s | Entry expires after 20s despite frequent reads |
| FOUND 5m, NOT_FOUND 20s | Separate TTLs work; reads do not extend when returning `currentDuration` |
| Replace FOUND with NOT_FOUND | Update callback applies new TTL |
| `null` from loader | Does not auto-cache a NOT_FOUND entry |
| Entry just expired under low traffic | Logical miss works; physical cleanup may trail |
| Scheduler enabled | Prompt cleanup observed per metrics, no hard real-time promise |
| Capacity pressure before TTL | Entry may evict before expiration; not a bug |
| L1 gets L2 value aged 4/5 minutes | Remaining TTL at most 1 minute per hard deadline |
| CREATE after negative cache | Invalidation or short TTL avoids serving stale NOT_FOUND |
| Source update event while entry still has TTL | Invalidation/version path preserves freshness SLA |
| Old refresh finishes after v42 event | Version/generation barrier blocks stale refill |
| 100 concurrent requests at hot-key expiry | Verify duplicate origin loads, single-flight, and waiters |
| Multiple pods with local Caffeine | Each pod has independent TTL/size; events do not auto-propagate |
| Key evicted due to RAM | Redis/source load spike stays bounded |
| Slow `Expiry` callback | Measure cache hit/miss latency, optimize callback |
| Large clock skew | Never serve past hard deadline on critical decisions |
| Micrometer/Stats after restart | Compute rates from counter deltas; do not mix lifetimes |
| Refresh failure / DB timeout | Never cache errors as FOUND or NOT_FOUND |
| Fake ticker combined with real scheduler | Understand two clocks have different scopes |

### 19.1. Non-Functional Tests

- **Load test:** run with realistic hot/cold working set and measure hit ratios as TTL varies.
- **Capacity test:** populate hundreds of thousands of keys within the TTL window and verify heap/RSS stay within SLO.
- **Failure injection:** Redis L2 timeouts, slow DB, delayed invalidations, pod restarts.
- **Version race:** slow refresh A reads v41, DB commits v42, refresh B publishes v42, A finishes late; readers must never get stale data violating contract.
- **Hot-key expiration:** bombard the same key at the TTL boundary and measure origin QPS and queuing.
- **Data freshness check:** compare sampled keys against the source to detect served staleness, not just hit rate.

A TTL is "good" when it satisfies the **freshness SLO and latency/resource budgets**, not when every test reports a cache hit.

## 20. Measuring Expiration Effectiveness in Production

### 20.1. Caffeine Stats and Removal Causes

Example:

```java
var stats = productCache.stats();

long hits = stats.hitCount();
long misses = stats.missCount();
long evictions = stats.evictionCount();
double hitRate = stats.hitRate();
long estimatedEntryCount = productCache.estimatedSize();
```

Enable `recordStats()` for accurate stats. These are **per-JVM cache-object statistics**, not automatically the overall API hit ratio.

When entries leave, a `removalListener` can track `RemovalCause.EXPIRED`, `SIZE`, `EXPLICIT`, `REPLACED`, and `COLLECTED` per Caffeine semantics. Callbacks provide extra telemetry, **not a reliable transactional event bus**. Never do network calls or long workflows inside listeners.

### 20.2. Metrics to Pair with TTL

| Metric | Question answered |
| --- | --- |
| **L1 hit/miss ratio** | Is expiration keeping the hot set? |
| **L1 EXPIRED removals** | How many entries time out? |
| **L1 SIZE evictions** | Is capacity dropping entries before TTL? |
| **Cache entry count/weight** | How much data is currently retained? |
| **Remaining TTL / sampled value age** | Are served values close to the hard deadline? |
| **Redis L2 conditional hit rate** | Is L2 absorbing L1 misses? |
| **Origin QPS/load latency** | Is TTL driving excessive source load? |
| **Single-flight joined / duplicate loads** | Are synchronized expirations causing stampedes? |
| **API latency p50/p95/p99** | Do more hits actually improve UX? |
| **JVM heap used / GC pauses** | Are long TTLs creating memory pressure? |
| **Invalidation lag / stale served** | Is data meeting freshness limits? |
| **Refresh success/failure** | Are refresh tasks piling up or failing? |

A cache with a 99% hit rate serving stale prices past SLA **fails its goal**. Conversely, a conservative TTL with a lower hit rate that serves accurate data and protects the source within limits may be the right choice.

### 20.3. Simulated TTL Analysis Table

The figures below are an **illustrative hypothetical model**, not a Caffeine benchmark:

| L1 TTL | L1 hit rate | Redis reads/s | Origin calls/s | Stale past SLA? | GC pause p99 |
| --- | ---: | ---: | ---: | --- | ---: |
| 10 s | 68% | 3,200 | 120 | No | 18 ms |
| 30 s | 82% | 1,800 | 90 | No | 20 ms |
| 120 s | 91% | 900 | 70 | Yes if SLA is 30 s | 23 ms |
| 600 s | 96% | 400 | 50 | Yes | 35 ms |

If the hard freshness SLA is **30 seconds**, the 120 s and 600 s rows cannot be picked just for high hit rates. Between 10 s and 30 s, inspect p99/heap, invalidation, and costs to decide.

### 20.4. Choosing TTL from Data

1. Measure baseline with a short TTL and fixed capacity.
2. Segment workloads by key/domain/value size.
3. Step TTL upward within **allowed freshness bounds**.
4. Hold pod count, traffic, and source capacity constant.
5. Track hits/misses, origin QPS, heap/GC, p95/p99, and served staleness.
6. Confirm expired vs. capacity evictions are not confused.
7. Test cold starts, hot-key expiry, Redis outages, slow DB, and invalidations.
8. Evaluate **marginal benefit** of longer TTLs rather than maximizing hit rate blindly.

## 21. Common Mistakes Configuring Caffeine Expiration

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using only `expireAfterAccess` for dynamic prices | Hot keys live far too long | Write TTL/hard deadline + invalidation |
| Assuming `expireAfterWrite` counts from source commit | Copying L2→L1 resets source age | Carry source deadline and remaining TTL |
| Extending TTL on every cache hit | Values may never expire | Return `currentDuration` on read if hard deadline needed |
| Comparing `Expiry.currentTime` with Unix epoch | Wrong units and time base | Use injected `Clock` for deadlines, ticker for durations |
| Treating milliseconds as nanoseconds | TTL off by 1,000,000x | Use `TimeUnit` or `Duration` conversions |
| Setting expiration without capacity bounds | Burst of keys inside TTL overflows heap | Set `maximumSize`/`maximumWeight` |
| Treating `maximumWeight` as exact heap bytes | Config ignores object overhead | Calibrate weigher + measure heap/GC |
| Calling DB/APIs inside `Expiry` callbacks | Adds contention and spikes latency | Keep callbacks fast using value metadata |
| Using `Thread.sleep` to test long TTLs | Slow, flaky tests | Fake `Ticker` and injected `Clock` |
| Equating expiration with physical cleanup | Wrong conclusions about size/memory at deadline | Check logical miss first, then `cleanUp()` |
| Calling `cleanUp()` on every request | Needless maintenance overhead | Use appropriate scheduler/maintenance |
| Treating `refreshAfterWrite` as a hard TTL | Serves stale data past deadline | Separate expiration/hard deadline |
| Caching `null` to stop penetration | Normal loaders do not retain null | Use `NOT_FOUND` wrapper with separate TTL |
| Caching timeouts as `NOT_FOUND` | Serves wrong errors during outages | Classify source outcomes |
| Skipping invalidation on `CREATE`/`DELETE` | Negative/positive entries go stale | Events/versions/tombstones |
| Treating local Caffeine as distributed cache | Pods serve diverging versions | L1 invalidation + L2/source protocol |
| Counting entries as memory bytes | Misses value size variance | Weigher/heap profiling |
| Ignoring source QPS under tiny TTLs | Expirations trigger stampedes | Single-flight, limiters, jitter |
| Reading lifetime stats instead of recent 5-min window | Misleading dashboard windows | Delta counters over matching populations |
| Optimizing hit rate while ignoring freshness SLO | Fast wrong answers | Prioritize correctness first |

## 22. Case Study Exercise

A **catalog** service runs 6 pods, each with Caffeine L1 over shared Redis L2. Product prices can change during the day, and the business requires displayed prices never to lag valid source confirmation by more than **5 minutes**. Rarely changing metadata may sit idle for 10 minutes; `NOT_FOUND` for new SKUs may be cached for at most **15 seconds**.

Current configuration:

```java
Cache<String, LookupResult> cache = Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterAccess(Duration.ofMinutes(10))
        .build();
```

Scenario:

```text
T0      Database/Redis L2 holds Product v41.
T+4m    A pod reads v41 from L2 and writes it into Caffeine L1.
T+4m10s L1 continues receiving reads every second.
T+5m    Hard freshness deadline of v41 arrives.
T+6m    Pod still returns L1 HIT if relying solely on access TTL.
```

**Questions:**

1. Why does `expireAfterAccess(10m)` fail the 5-minute hard freshness requirement for prices?
2. If you switch to `expireAfterWrite(5m)` on L1, does populating L1 at T+4m automatically solve the problem? Why or why not?
3. Above, how much longer should L1 hold v41 after T+4m if the source deadline is T+5m?
4. What metadata must the cached value carry so variable `Expiry` can compute remaining TTL?
5. When `Expiry.expireAfterRead` returns `currentDuration`, does it extend TTL?
6. When `Expiry.expireAfterRead` returns a full 5 minutes on every read, what is the risk for hot keys?
7. If you want a 15-second `NOT_FOUND` TTL and a 5-minute max `FOUND` TTL, can one shared `expireAfterWrite(5m)` solve it?
8. Briefly outline how to write `expireAfterCreate`, `expireAfterUpdate`, and `expireAfterRead` for `FOUND`/`NOT_FOUND`.
9. If `NOT_FOUND` was stored at T0 and `CREATE` succeeds at T+3s, what mechanism ensures the product becomes visible immediately without waiting for TTL?
10. Does an entry logically expiring at T+60s immediately drop used heap?
11. How does `Ticker` help test expiration? Why inject a `Clock` as well when policies rely on epoch deadlines?
12. If 10,000 keys expire simultaneously, what protects the database?
13. Does `refreshAfterWrite(4m)` guarantee v41 will not be served past the 5-minute hard deadline?
14. What does `maximumSize(50_000)` help control, and what can it not control directly?
15. Across 6 pods, does calling local Caffeine `invalidate(key)` on Pod A delete the key on B–F?
16. Which metrics prove a new TTL cuts staleness without pushing origin QPS and p99 past thresholds?

**Reference Hints:**

- Access TTL renews on reads; hot keys stay alive longer than source limits permit.
- Fixed write TTL starts when L1 writes at T+4m, risking extension until T+9m; it lacks source deadline awareness without metadata.
- Proper remaining TTL is only about **1 minute**, matching the T+5m hard deadline.
- Carry `sourceVersion`, `validUntil`/hard expiry, `FOUND`/`NOT_FOUND` status, and properly scoped keys.
- Returning `currentDuration` preserves remaining duration without renewing TTL.
- Returning a fresh duration turns reads into infinite extensions, violating the freshness budget.
- No. Use variable expiration or separate caches with distinct expirations.
- Create: FOUND 5m / NOT_FOUND 15s; Update: recompute from new value; Read: return `currentDuration` or cap to deadline rather than resetting arbitrarily.
- Post-CREATE/RESTORE invalidation events, or authoritative source checks for strict read paths.
- No. Logical expiration and physical cleanup/GC occur at different times.
- Fake `Ticker` tests durations without sleeping; testable `Clock` verifies epoch deadlines and clock skew.
- Per-key single-flight, source concurrency/rate limits, TTL jitter within hard deadline, and bounded queues.
- No. Refresh eligibility differs from expiration; enforce hard TTL/deadlines and test behavior.
- Max entry count bounds key cardinality relatively, neither measuring exact heap bytes nor guaranteeing freshness.
- No. Each pod holds a separate cache instance; multi-instance events/generations/invalidations are needed.
- Measure served staleness, source-version lag, `EXPIRED` removals, L1 hits, Redis L2 hits, origin QPS, loader concurrency, heap/GC, and p95/p99.

## Key Takeaways

**Caffeine offers three common expiration controls:** `expireAfterWrite` bounds age since write, `expireAfterAccess` evicts unused entries after an idle window, and `expireAfter(Expiry)` computes TTL at create/update/read from values and business metadata. Write TTL is not extended by reads, whereas access TTL **can keep hot keys alive indefinitely**; combining both fixed policies expires an entry at whichever deadline arrives first. With variable TTL, treat `currentDuration` in **nanoseconds** properly and never confuse `Ticker.currentTime` with Unix epoch. Especially in **Caffeine L1 – Redis L2**, never grant a full fresh TTL when copying an already-aged source value; apply **remaining hard TTL**, versions, and policy-driven invalidations. Logical expiration differs from physical cleanup; `Scheduler` and `cleanUp()` assist maintenance but are not real-time transactional timers. Test with a fake `Ticker` and evaluate **hit rate, origin QPS, heap/GC, p95/p99, and freshness** together to pick TTLs that improve performance while keeping data accurate.
