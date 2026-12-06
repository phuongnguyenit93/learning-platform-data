# Designing Capacity Limits and Cleaning Up Expired Entries

## Learning Objectives

In the **Caching in the JVM** chapter of the **DATA_CACHING** module, this lesson focuses on **keeping an in-process cache bounded in capacity with controlled entry lifecycles**. An in-JVM cache can lower latency compared to calling Redis, a database, or a source API, but it cannot grow indefinitely: the cache competes for heap with requests, application objects, thread stacks, and garbage collection (GC) activity.

After this lesson, you can:

- Distinguish **capacity eviction**, **time-based expiration**, **business invalidation**, and **GC object reclamation**.
- Choose `maximumSize` or `maximumWeight` in **Caffeine** based on entry count, value size, hot-set skew, and heap budget.
- Select `expireAfterWrite`, `expireAfterAccess`, or `expireAfter(Expiry)` when entries need differing lifetimes.
- Understand how **logical expiration** differs from **physical removal from the cache structure**, as well as the roles and limits of maintenance, `Scheduler`, and `Cache.cleanUp()`.
- Design immutable values, weight estimates, negative caching, stale data elimination, and avoid extending freshness beyond SLA.
- Use **Caffeine**, Java, and **Spring Cache** in multi-instance systems; know when to pair with **Redis** as L2.
- Measure cache size, weight, hits/misses, evictions, expirations, heap, GC, p95/p99, and source load to tune configuration from data.
- Test expiration/eviction with a **fake Ticker** and verify races among reads, loads, invalidations, and refreshes.

## 1. Why Does a JVM Cache Need Both Capacity Limits and Lifetimes?

Suppose a catalog service stores product information in a `HashMap<String, Product>` to avoid hitting the database. If the application reads millions of distinct SKUs, the map grows without bound. Over time, the system may suffer:

- Rapid heap growth, forcing GC to traverse and manage many live objects.
- Allocation pressure and degraded p95/p99 latency; when memory runs out, `OutOfMemoryError` can occur.
- One-time read items occupying space needed by hot items.
- Stale prices or product states lingering in the map even after the source changed.
- Rolling deployments spinning up additional cache replicas per pod, multiplying total RAM consumption.

A minimal design must answer **two independent questions**:

1. **Capacity:** how many entries or weight units may the cache retain at most?
2. **Lifetime:** until when is an entry eligible to be served?

```mermaid
flowchart TD
    A[Request lookup key] --> B{Entry exists and is still valid?}
    B -->|Yes| C[Return value from JVM]
    B -->|No| D[Cache miss]
    D --> E[Coordinate loader and call source]
    E --> F{Result cacheable?}
    F -->|No| G[Return directly]
    F -->|Yes| H[Write entry with capacity and expiry policies]
    H --> I{Capacity pressure or entry expired?}
    I -->|Yes| J[Evict/expire and perform cache maintenance]
    I -->|No| K[Retain for subsequent reads]
```

**A capacity policy does not guarantee freshness**; **TTL does not guarantee bounded capacity**. A cache with a 5-minute TTL can still accumulate millions of entries in the first 5 minutes. A cache capped at 10,000 entries can still serve wrong data for hours without expiration/invalidation.

## 2. Definitions: Eviction, Expiration, Invalidation, and GC

| Term | When Does It Occur? | Impact and Notes |
| --- | --- | --- |
| **Capacity eviction** | Cache exceeds size/weight limit | Some entries are evicted even before their TTL expires |
| **Expiration** | Entry exceeds its age limit since write/access per policy | Entry is no longer valid to return from cache; physical reclamation may lag |
| **Explicit invalidation** | Application calls `invalidate(key)`/`invalidateAll()` on business events | Can remove entries still within TTL that are no longer accurate |
| **Replacement** | Value for the same key is replaced by another value | Old value is no longer current; not necessarily eviction due to RAM pressure |
| **GC collection** | JVM reclaims objects with no strong references; or cache uses special reference policies | Does not mean the entry expired by business rules |
| **Refresh** | Application reloads value per refresh policy | Not deletion by expiration; may keep serving the old value per contract |

In Caffeine, `RemovalCause` distinguishes causes such as `SIZE`, `EXPIRED`, `EXPLICIT`, `REPLACED`, and `COLLECTED`. Do not call every entry disappearance “eviction due to lack of space”.

**An entry may be removed for several potential reasons**; how Caffeine assigns removal cause and notification timing depends on runtime operations. Provider `evictionCount` metrics must be interpreted under the provider's semantics, not assumed to mean “entries evicted solely by SIZE”.

### 2.1. Difference Between Logical Expiration and Physical Reclamation

Suppose an entry has `expireAfterWrite(60s)` and is never accessed after write:

```text
T0     put(K, V)
T+60s  K is past its serving lifetime per policy
T+70s  no requests; memory may still hold the entry awaiting maintenance
T+80s  get(K) call -> MISS; maintenance may clean up the entry
```

A cache like Caffeine may **not scan every entry continuously every millisecond** just to purge at the exact TTL instant. Caffeine performs maintenance during cache operations and can combine a scheduler depending on configuration.

**Conclusion:** “new requests do not receive expired values” is the lookup correctness goal, whereas “RAM is freed at second 60 on the dot” is a separate and harder requirement. If the application needs relatively timely physical cleanup during low traffic, check scheduling/maintenance configuration, without promising exact reclamation timestamps.

## 3. How Does a JVM Cache Consume Memory?

A Caffeine entry is not just `key.length + value.length`. Retained heap per object typically includes:

- Object headers, alignment, key object, value object, and the chain of objects they reference.
- Cache metadata/nodes and links managing eviction and expiration.
- Sizes of strings, arrays, collections, cache wrappers, and version/timestamp fields.
- Shared values or shared references; you cannot naively sum every reference as if each were an isolated copy.
- Temporary overhead during loading, serialization, and response handling.

Rough example:

```text
50,000 entries × 2 KiB estimated payload = 100,000 KiB
                                         ≈ 97.7 MiB payload
```

**That is only an estimated payload.** Actual heap usage can be significantly higher; measure on a real JVM and workload. If values are large object graphs, multiple references can retain objects in ways not easily attributed to single entries.

### 3.1. Separate the Cache Budget from Total JVM Heap

Suppose the application runs with `-Xmx=1 GiB`. Do not set the cache payload budget to the entire 1 GiB and assume heap is safe. Heap is also needed for:

- Request/response objects, JSON serialization, and temporary business data.
- Thread-local objects, database results, DTOs, query builders, and collections.
- Memory and overhead of the cache structures themselves.
- Headroom for traffic bursts and GC.

Beyond heap, there are metaspace, direct buffers, thread stacks, and native memory. `-Xmx` is not total container memory. When running on Kubernetes, **container memory limits** and JVM memory behavior must be evaluated together.

### 3.2. Defining an Operational Budget

A policy might start with:

```text
JVM max heap:          1,024 MiB
Cache entry budget:      128 MiB estimated payload
Headroom / app objects: remainder, verified by measurement
```

128 MiB is purely an **illustrative starting budget**, not a universal recommendation. Each service must run realistic load tests, monitoring used heap, live set, GC pauses, allocation rate, and RSS to tune.

## 4. Caffeine `maximumSize`: Limiting by Entry Count

When values are fairly uniform in size, Caffeine `maximumSize` is an easy starting point:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> productCache =
        Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(5))
                .recordStats()
                .build();
```

`maximumSize(20_000)` sets an **approximate capacity target of 20,000 entries**. Caffeine uses an eviction policy designed to favor retaining valuable entries based on access history; do not assume strict FIFO or naive LRU.

### 4.1. When to Choose `maximumSize`?

- Entries have comparable value/object graph sizes.
- Workloads involve many keys and need to stop unbounded map growth.
- Estimating meaningful per-value weights is difficult.
- Immediate goals are improving hit rate/GC without strict byte budgets.

### 4.2. Limits of Count-Based Capacity

If entry A holds a 100-byte string while entry B holds a 500 KiB list, both count as **one entry**. Thus a 20,000-entry cap **does not say how many MiB of heap are used**.

Signs to consider weighting:

- JSON/deserialized object sizes vary heavily by SKU or tenant.
- Query results return wildly different item counts.
- Values retain images, long collections, or complex object trees.
- A few heavy keys spike heap even though `estimatedSize()` looks low.

### 4.3. The Size Cap Is Not a Hard Limit at Every Nanosecond

Caffeine performs maintenance and certain operations asynchronously, so `estimatedSize()` is a **current estimate** that may not reflect all pending evictions or expirations. Do not build business logic requiring `estimatedSize() <= maximumSize` at every concurrent instant with absolute precision.

In benchmarks, take readings after steady state and consider `cleanUp()` in tests; do not compare a transient count against the threshold and conclude the cache is broken.

## 5. Caffeine `maximumWeight` and `weigher`: Limiting by Entry Cost

When value sizes vary, you can define an application-specified **weight**.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> weightedCache =
        Caffeine.newBuilder()
                .maximumWeight(64L * 1024 * 1024)
                .weigher((String key, ProductSnapshot value) ->
                        value.estimatedBytes())
                .expireAfterWrite(Duration.ofMinutes(3))
                .recordStats()
                .build();
```

Here `ProductSnapshot.estimatedBytes()` is an **assumed application-implemented method** returning a non-negative `int` for each value, e.g., total estimated cost of retaining the key/value. `64L × 1024 × 1024` equals **64 MiB weight units** if the weigher adopts the convention **1 weight unit = 1 byte**.

**Important:** `maximumWeight` does not measure heap automatically; it only caps the **sum of weights supplied by the application**. If `estimatedBytes()` undercounts overhead or omits referenced graph objects, actual heap usage can far exceed 64 MiB.

### 5.1. What Properties Should a Weight Function Have?

A good weigher should be:

- **Fast and deterministic:** avoid full JSON serialization or expensive graph traversal every time weight is needed.
- **Meaningfully correlated with memory pressure:** use byte estimates, collection lengths, or value complexity when appropriate.
- **Non-negative and within valid `int` range:** Caffeine's `weigher` returns `int`; policies must validate inputs.
- **Reflective of immutable objects:** never silently grow value size after caching without updating the entry.
- **Consistent across cached items:** uniform units and measurement method.

Simple model example:

```text
weight(ProductSnapshot)
    ≈ fixed overhead
     + estimated bytes of sku/title/description
     + estimated bytes of nested collections
```

You can compute and store `estimatedBytes` when constructing the value so it is not recalculated on every cache access. Calibrate factors using a heap profiler, since serialized bytes do not equal heap bytes.

### 5.2. Weight Does Not Update When Mutating Values In-Place

Suppose `value.items` is an `ArrayList` and after `cache.put`, the application appends 10,000 items **to the same object**. The cache has no way to know the object graph expanded and recalculate its weight.

Therefore:

- Use immutable records/values wherever possible.
- When a value changes, construct a new object and `put` it again so the cache re-weighs it.
- Do not share mutable collections between the cache and requests if mutations violate correctness or memory budgets.

### 5.3. `maximumSize` and `maximumWeight` Cannot Be Combined Arbitrarily

On a single Caffeine builder, `maximumSize` and `maximumWeight` are **mutually exclusive capacity choices**; you cannot configure both and expect the provider to enforce **simultaneously** a count ceiling and a byte ceiling.

If you need “no single entry over 1 MiB” and “total cache around 64 MiB”, you can:

1. Check value size at the **admission layer**; reject oversized values from entering the cache.
2. Use `maximumWeight` + `weigher` for total weight.
3. If separate key-count bounds are needed, manage them via workload admission/architecture or choose a different policy, rather than forcing unsupported dual limits onto one builder.

### 5.4. Oversized Values and Cache Pollution

A single multi-MiB query result read once can evict many small, hot entries. Consider:

- Skipping caching results above a size threshold.
- Bounding page sizes and payloads.
- Caching only hot queries/aggregates with measurable benefit.
- Separating cache names with distinct size/TTL profiles.
- Returning large, cold values directly or caching them in a more suitable tier (e.g., Redis L2) if business rules allow.

**Capacity planning must weigh per-entry cost against reuse frequency.**

## 6. `expireAfterWrite`: Bounding Age from Write Time

`expireAfterWrite(Duration.ofMinutes(5))` sets a maximum age based on **entry creation or write/replacement per policy**. Ordinary **reads** do not extend this expiration timestamp.

```text
T0    PUT K = v41
T+4m  GET K -> HIT
T+5m  Entry no longer valid under expireAfterWrite
T+6m  GET K -> MISS, loader may reload
```

Suitable when:

- You want to cap maximum staleness of cache-aside data at a fixed window from write time.
- Data is read continuously yet must still be periodically reloaded.
- A hot key must not live forever simply because it is frequently read.

### 6.1. TTL from Cache Write Is Not Freshness from Source Commit

If Redis L2 holds data created 4 minutes ago, and the app fetches from L2 and writes it into L1 with `expireAfterWrite(5m)`, L1 starts a fresh 5-minute age **from L1 population time**, unaware that the source data is already 4 minutes old.

For a requirement like “source may be at most 5 minutes stale”, carry `sourceUpdatedAt`, `cachedAtOrigin`, `expiresAt`, or equivalent metadata, and set the remaining TTL accordingly:

```text
Hard source freshness deadline = time source data was confirmed + 5 minutes
Remaining lifetime in L1       = max(0, deadline - currentTime)
```

Use a trustworthy time source/timestamp and a clock-skew handling policy; L1 `cachedAt` must not inadvertently refresh **source data age**.

### 6.2. TTL Does Not Replace Invalidation Events

When permission, price, or inventory changes must become visible sooner than TTL, source events must still invalidate the cache promptly. `expireAfterWrite(5m)` only bounds a staleness window via self-expiration, not a transaction ensuring readers immediately see post-commit changes.

## 7. `expireAfterAccess`: Dropping Unused Entries

`expireAfterAccess(Duration.ofMinutes(2))` expires an entry if no qualifying access resets its idle timer within that duration.

```text
T0     PUT K
T+1m   GET K -> HIT; idle timer reset
T+2m   GET K -> HIT; idle timer reset
T+4m+  if idle for over 2 minutes: K expires
```

Useful for reclaiming entries **no longer in use**, especially in caches with many rarely read keys.

**Risk:** a continuously read hot key can stay alive indefinitely under `expireAfterAccess` alone, even after source data changes. Never treat access-based expiration as a hard freshness deadline.

### 7.1. Combining Write-Based and Access-Based Expiration

Within one cache, both can be configured:

```java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .expireAfterAccess(Duration.ofMinutes(2))
        .build();
```

Practical meaning: an entry expires when **either condition triggers**. Roughly, the effective deadline is the earlier of “too old since write” and “too long without access”.

For example:

- A hot key read every minute still **cannot exceed the 5-minute write-based age** unless an eligible write/refresh occurs with proper semantics.
- A cold key unused for 2 minutes expires earlier than 5 minutes.
- Exact clock updates on value replacement or refresh depend on API/configuration; verify behavior on your specific Caffeine version.

### 7.2. Choosing Expiration by Data Type

| Cache Type | Policy to Consider | Reason |
| --- | --- | --- |
| Mutable-over-time product data | `expireAfterWrite` + invalidation | Caps age since write |
| Rarely changing metadata, many cold keys | `expireAfterAccess`, optionally with write TTL | Reclaims idle entries |
| Session/authorization snapshot | Hard deadline and properly scoped invalidation | Prevents activity from extending stale reads |
| Search/aggregation queries | TTL matching index/query staleness and capacity | High key variation, prone to churn |
| Negative cache `NOT_FOUND` | Shorter TTL than positive, invalidate on CREATE | Avoids masking newly created resources |
| Transactional pricing results | Version/source contract, possibly skip cache at decision | TTL does not replace source verification |

## 8. Per-Entry Lifetimes: `expireAfter(Expiry)`

If `FOUND` results may be cached for 5 minutes while `NOT_FOUND` only for 20 seconds, a single global TTL may be inappropriate. Caffeine supports **variable expiration** via `Expiry`.

Abbreviated example with a business cache value `LookupResult` exposing `notFound()`:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.util.concurrent.TimeUnit;

Cache<String, LookupResult> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfter(new Expiry<String, LookupResult>() {
            @Override
            public long expireAfterCreate(
                    String key, LookupResult value, long currentTime) {
                return value.notFound()
                        ? TimeUnit.SECONDS.toNanos(20)
                        : TimeUnit.MINUTES.toNanos(5);
            }

            @Override
            public long expireAfterUpdate(
                    String key, LookupResult value,
                    long currentTime, long currentDuration) {
                return value.notFound()
                        ? TimeUnit.SECONDS.toNanos(20)
                        : TimeUnit.MINUTES.toNanos(5);
            }

            @Override
            public long expireAfterRead(
                    String key, LookupResult value,
                    long currentTime, long currentDuration) {
                return currentDuration; // Do not extend merely on read.
            }
        })
        .build();
```

`LookupResult` is an assumed non-null type representing `FOUND` or `NOT_FOUND`. In Caffeine, a mapping function returning `null` stores no negative entry; a valid wrapper is needed for negative caching.

### 8.1. Meaning of the Three Callbacks

| Callback | When Invoked | Lifetime Decision |
| --- | --- | --- |
| `expireAfterCreate` | When a new entry enters the cache | Initial TTL based on value |
| `expireAfterUpdate` | When an entry's value is updated | Post-update TTL, adaptable to new state |
| `expireAfterRead` | When an entry is accessed | Remaining duration after read; can stay unchanged or be adjusted |

`currentDuration` is expressed in **nanoseconds**, not milliseconds. Depending on the callback, it represents the remaining duration as Caffeine tracks it at that moment; consult the API contract for your exact version and test with a fake ticker.

**Never make network or database calls inside `Expiry` callbacks.** An expiry policy must be fast, non-blocking, and deterministic from already-present value/metadata.

### 8.2. Expiry Policies Driven by Business Deadlines

For example, a promotional price has `promotionEndsAt`. The system can compute remaining time until that deadline and choose the cache lifetime:

```text
Effective TTL = min(
    configuredCacheTTL,
    max(0, promotionEndsAt - currentWallTime)
)
```

Keep in mind:

- Pod clocks can skew; establish a trustworthy time source.
- A TTL of 0 means never serve past the deadline; bypass caching altogether.
- If a payload is used past the deadline by a request that fetched it beforehand, **expiration cannot revoke an object already handed to a caller**.
- When permissions, transaction terms, or promotions have strict requirements, verify at the appropriate source during the decision step.

Caffeine `Expiry` is a **cache lifecycle management tool**, not a business transaction enforcement mechanism.

## 9. Cleaning Up Expired Entries: Lazy Maintenance and Read Correctness

A common misconception: “a 60-second TTL means RAM drops instantaneously at second 60”. In reality, Caffeine optimizes read/write throughput and uses maintenance passes to clean up entries that are no longer useful.

### 9.1. Logical Expiration

Once an entry passes its limit:

- A new lookup must not treat it as a **valid HIT**.
- Where applicable, the lookup can reload a fresh value via the loader.
- Values returned earlier may still reside in caller code; the cache cannot force callers to stop using an object already received.

### 9.2. Physical Cleanup During Maintenance

Expired entries may keep occupying slots in the cache structure **until appropriate maintenance runs**. Maintenance is typically amortized across cache operations and can be paired with scheduling depending on configuration.

This means:

- Low-traffic apps may not see `estimatedSize()` or used heap drop at the exact TTL instant.
- `getIfPresent(key)` returns `MISS` even if physical cleanup is still pending.
- Caffeine is not a cron job scanning the entire cache continuously per entry.
- Benchmarks checking cache size immediately after advancing fake time must know when to invoke `cleanUp()` to flush maintenance.

### 9.3. Why Not Call `cleanUp()` on Every Request?

`Cache.cleanUp()` forces the cache to execute pending maintenance work. Forcing it on every hot-path request:

- Increases CPU usage and unnecessary contention.
- Can worsen p95/p99 without improving lookup correctness.
- Creates disproportionate overhead under heavy workloads.

`cleanUp()` is primarily useful for **tests, diagnostics, and special operational scenarios**. For relatively timely cleanup in low-traffic apps, prefer configuring an appropriate scheduler/maintenance setup rather than manually sweeping the cache constantly.

## 10. `Scheduler`: Relatively Timely Cleanup During Low Traffic

Caffeine can use a scheduler to drive expiration maintenance even when cache traffic is sparse. Where runtime support is available:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Scheduler;
import java.time.Duration;

Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .scheduler(Scheduler.systemScheduler())
        .build();
```

`Scheduler.systemScheduler()` relies on the Java runtime's scheduling capabilities; verify your project's Caffeine/JDK version. If no scheduler is available or configured, maintenance still happens alongside cache activity.

### 10.1. What Does a Scheduler Provide?

- Helps **advance cleanup of expired entries** when reads/writes are infrequent.
- Helps bound memory held by already-expired entries.
- Reduces reliance on “waiting for a new request to trigger cleanup”.

### 10.2. What Does a Scheduler Not Promise?

- Does not promise RAM reclamation at the exact nanosecond of TTL expiry.
- Does not ensure invalidation events were broadcast to all instances.
- Does not change the case where “source updated while cache TTL is still active”.
- Does not guarantee every object once in an entry is immediately GC'd; requests or other structures may still hold references.
- Does not turn expiry into a **hard real-time timer**.

If a deadline is legally or commercially mandatory, **the read/decision path** must validate the deadline/version within proper scope; the scheduler only assists memory lifecycle optimization.

### 10.3. When Is a Scheduler Useful?

Consider it if:

- The cache receives bursts of keys populated once and rarely accessed afterward.
- Pods are long-lived under tight memory budgets where expired entries could linger.
- Avoiding retained expired entries during idle workloads is a priority.
- Measurement shows a significant gap between logical expiry and physical cleanup.

If the cache is very hot and maintenance already runs frequently, a scheduler may offer little measurable benefit; measure its overhead.

## 11. Removal Listener: Observing Exact Entry Removal Causes

Caffeine supports a `removalListener` to receive notifications when entries are removed or replaced:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.RemovalCause;
import java.time.Duration;

Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .removalListener(
                (String key, ProductSnapshot value, RemovalCause cause) -> {
                    if (cause != null) {
                        removalMetrics.increment(cause.name());
                    }
                })
        .recordStats()
        .build();
```

`removalMetrics` is an assumed application helper; in real systems, emit counters/telemetry using **very lightweight** code.

### 11.1. Common Removal Causes

| Removal Cause | Interpretation |
| --- | --- |
| `SIZE` | Entry evicted due to capacity policy |
| `EXPIRED` | Entry expired under expiration policy |
| `EXPLICIT` | Application explicitly invalidated it |
| `REPLACED` | Old entry was replaced by another value for the same key |
| `COLLECTED` | Reference policy allowed GC to reclaim the object |

Notification timing and execution mechanics (potentially asynchronous via an executor depending on listener type/configuration) are not synchronous transactions with the data source.

**Never use a removal listener as the sole mechanism for critical business logic**, such as “delete DB row when cache expires”, “send an email exactly once”, or “commit distributed invalidation events”. Callbacks can be delayed or lost if the process crashes.

### 11.2. Listeners Must Avoid Blocking

- Never call databases or HTTP APIs from a hot cache listener.
- Never serialize large payloads or log raw keys and values in full.
- Never create high-cardinality metric labels like `key=...`.
- Never retain references to removed values in long-lived queues or logs.
- Check executor/backpressure policies if listeners fire bursts during mass eviction/expiration.

To measure capacity-driven removals, prefer counters keyed by `RemovalCause.SIZE` alongside `CacheStats`, size/weight, and heap metrics; do not rely solely on a generic `evictionCount`.

## 12. Do `weakKeys`, `weakValues`, and `softValues` Replace Capacity Limits?

Caffeine supports **reference-based eviction** options. They depend on whether GC still sees strong reachability, and do not replace a predictable capacity budget.

### 12.1. Weak References

If a value is held weakly and no strong references exist elsewhere, GC can reclaim it; subsequent lookups will not return that value once collected.

Limitations:

- GC timing does not equal TTL or business freshness.
- Entries can vanish before policy expiry simply because no strong reference remains.
- You must understand identity (`==`) equality semantics for weak keys/values and how that affects lookups.
- Unsuitable when the application needs stable, predictable cache hit rates.

### 12.2. Soft References

Soft references respond to memory pressure/GC, but provide no deterministic byte cap or predictable eviction policy. Using them instead of `maximumSize/maximumWeight` to “let the JVM manage memory” frequently destabilizes latency and hit rates.

**More operable default:** explicit capacity limits, explicit expiry/invalidation, heap/GC monitoring, and budget tuning. Use reference policies only with clear justification, testing, and understanding of identity/hit-rate effects.

## 13. Refresh Differs from Expiration: Do Not Extend Stale Values Indefinitely

Caffeine offers `refreshAfterWrite` for loading caches; an entry past its refresh age can be refreshed when accessed, and the cache may temporarily serve the existing value while the loader runs under provider semantics.

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<String, ProductSnapshot> cache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .refreshAfterWrite(Duration.ofMinutes(4))
                .expireAfterWrite(Duration.ofMinutes(5))
                .build(key -> repository.loadSnapshot(key));
```

`repository` is an assumed business dependency. This is a configuration example, lacking full version/fencing or source error handling.

### 13.1. Distinguish Three Milestones

- **Refresh eligibility:** 4 minutes after write, an access may trigger a reload.
- **Expiration:** 5 minutes after write per policy, the entry is no longer valid to serve as a cache hit.
- **Source freshness:** when the source was updated and whether the value meets the staleness SLA.

These three **do not automatically align**. `refreshAfterWrite` is not a cron job running at minute 4 regardless of traffic. A failed refresh may retain the old value per provider semantics, which must never be taken as permission to serve that value past a hard business deadline.

### 13.2. A Stale Refresh Can Overwrite Newer Data Without Publish Guards

```text
T1 Refresh A reads v41, runs slowly
T2 Source commits v42 and invalidation event
T3 Loader B loads v42
T4 Refresh A finishes late
```

Concurrency behavior depends on the API and loader/refresh implementation. **Do not assume a scheduler or refresh API guarantees monotonically increasing `sourceVersion`.** When regressions must be prevented, require:

- Payloads carrying a reliable `sourceVersion`.
- Conditional publish or generation/fencing when multiple writers exist.
- Properly scoped invalidation policies.
- Race tests on your actual provider version, especially across refresh, `put`, `invalidate`, and L2 population.

`expireAfterWrite`/`maximumSize` are cache lifecycle controls; **they do not replace a consistency protocol**.

## 14. Complete Example: Configuring L1 for a Product Cache

Suppose a read-heavy service queries products via Caffeine L1 and Redis L2. Values use an immutable record to simplify memory accounting and versioning:

```java
public record ProductSnapshot(
        String sku,
        String title,
        long sourceVersion,
        int estimatedBytes
) {}
```

A Caffeine L1 configuration combining **weight + write TTL + maintenance scheduling**:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.RemovalCause;
import com.github.benmanes.caffeine.cache.Scheduler;
import java.time.Duration;

Cache<String, ProductSnapshot> l1 = Caffeine.newBuilder()
        .maximumWeight(64L * 1024 * 1024)
        .weigher((String key, ProductSnapshot value) ->
                value.estimatedBytes())
        .expireAfterWrite(Duration.ofMinutes(2))
        .scheduler(Scheduler.systemScheduler())
        .removalListener(
                (String key, ProductSnapshot value, RemovalCause cause) -> {
                    // Increment counter by cause; never log raw key/value.
                    metricRecorder.recordRemoval(cause);
                })
        .recordStats()
        .build();
```

`metricRecorder` is an assumed component; `estimatedBytes` is computed/validated when building the snapshot and stays constant while cached. The 64 MiB / 2-minute settings are **illustrative parameters**, not universal defaults.

### 14.1. A Two-Tier Read Path

```text
Client
  |
  v
Caffeine L1 GET
  | HIT and valid value -> return immediately
  | MISS
  v
Redis L2 GET
  | HIT and valid version/TTL -> populate L1, return
  | MISS
  v
Single-flight / source load limit
  |
  v
DB/API origin load
  |
  v
Conditional write L2, then L1 per version/freshness
```

Conditions to watch:

- **L1 TTL** must not illegally extend source data age when copying from Redis.
- **L1 capacity** applies per JVM; 10 pods can hold 10 copies of the hot set in total RAM.
- **L1 eviction** increases Redis QPS without necessarily increasing origin QPS if L2 still hits.
- **L2 eviction** increases origin QPS, load latency, and stampede risk.
- **Invalidation** from source must cover L1 and L2 per SLA; a local cache does not automatically know another pod updated the database.
- If an L1 entry expires while Redis still holds a stale value, validate against deadline/version before re-populating.
- Never use a cache hit as proof of current price/inventory/permissions at transaction decision points.

## 15. Spring Cache: Lifetimes Depend on the Actual CacheManager

In a Spring app, `@Cacheable` can declare a cache name:

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#tenantId + ':' + #sku"
)
public ProductSnapshot loadProduct(String tenantId, String sku) {
    return repository.loadProduct(tenantId, sku);
}
```

**The annotation does not set `maximumSize` or `expireAfterWrite`.** Those settings must be configured in the corresponding cache provider/`CacheManager`.

Java configuration example:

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
public class ProductCacheConfig {
    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
                "product-detail");

        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(3))
                .recordStats());

        return manager;
    }
}
```

### 15.1. Limits to Understand

- `product-detail` in this example uses **per-JVM local Caffeine** when Spring uses `CaffeineCacheManager` as shown.
- If the app uses `RedisCacheManager`, TTL/eviction depend on Redis and its cache configuration, **not** the Caffeine builder.
- `@CacheEvict` triggers invalidation by key/cache name; it does not automatically emit distributed events or form an atomic transaction with the database.
- With Spring proxies, self-invocation `this.loadProduct(...)` can bypass the interceptor, causing calls **not to go through the cache** as expected.
- `@Cacheable(sync = true)` can ask the provider to synchronize loads for the same key, but does not guarantee distributed single-flight or global source QPS limits.
- When caching across tenants/locales/permission scopes, design keys/cache names to prevent cross-context leaks; annotations do not understand business invariants.

Verify the actual Caffeine, Spring Boot/Spring Cache versions, and provider configuration in your project, especially when using async loading or multiple cache names.

## 16. Preventing Cache Stampedes When Many Entries Expire or Evict

TTL expiry or eviction can cause many requests to cache-miss simultaneously:

```text
T0     Hot key K served from L1
T+TTL  K expires
T+TTL  500 concurrent requests ask for K
        -> naive GET then DB then PUT: can trigger many duplicate DB calls
```

Capacity/expiration bounds can **increase** transient misses; they must be paired with controlled loading.

### 16.1. Per-Key Loader in Caffeine

```java
ProductSnapshot product = l1.get(
        canonicalKey,
        key -> repository.loadSnapshot(key));
```

On a Caffeine cache object, `Cache.get(key, mappingFunction)` atomically computes the value for a missing key, allowing concurrent threads for the same key to share one load within that cache object.

This **does not**:

- Prevent other pods from loading the same key from the source.
- Bound total concurrent loads across **different keys**.
- Protect the cache from stale refills after database updates/invalidations.
- Cache a `null` result; negative caching requires a non-null wrapper.
- Prevent caller waiters from timing out if the source is slow.

### 16.2. Combining TTL Jitter and Budgeted Loading

If tens of thousands of entries are warmed together and expire at the same instant, origin QPS can spike. You can:

- Add TTL jitter within the allowed **hard freshness budget**.
- Bound concurrent refresh/load tasks and source request rates.
- Prewarm only hot keys, avoiding prewarming everything.
- Apply circuit breakers/backpressure when the source degrades.
- For stale-tolerant data, apply explicit soft/hard TTLs and stale-while-revalidate per policy.

**Never increase TTL beyond SLA just to dodge stampedes.** If the maximum TTL is 5 minutes, jitter should pick lifetimes **not exceeding 5 minutes** unless the source contract permits otherwise.

### 16.3. Eviction Is Not Necessarily a Bug

A cache with `maximumSize=10,000` experiencing a scan of 1 million rare keys will evict continuously. That may simply reflect the workload, not a Caffeine bug.

The goal is keeping the **useful hot set** within budget and protecting the source on misses—not achieving zero evictions by removing all bounds.

## 17. Sizing Capacity Based on Workload

To choose sensible size/weight limits, gather or estimate:

1. **Distinct keys** within a TTL window and the truly hot working set.
2. **Access frequency distribution** (hot/cold skew).
3. **Value sizes** by percentile, not just average.
4. **Source mutation rate** and invalidation requirements.
5. **Target read hit rate** and resulting QPS to Redis L2/origin.
6. **Heap/GC budget** per JVM, pod count, and container memory limit.
7. **Miss cost** across different keys/queries.
8. **Maximum allowed staleness** and domain-appropriate TTLs.

### 17.1. Capacity Selection Experiment Table

Assume identical workload, TTL, and hardware; the following numbers are **simulated** to illustrate how to read trade-offs:

| Max L1 Entries | L1 Hit Rate | Redis L2 Lookups/s | Used Heap | GC Pause p99 |
| ---: | ---: | ---: | ---: | ---: |
| 1,000 | 58% | 4,200 | 340 MiB | 15 ms |
| 5,000 | 77% | 2,300 | 395 MiB | 18 ms |
| 10,000 | 84% | 1,600 | 460 MiB | 25 ms |
| 20,000 | 87% | 1,300 | 620 MiB | 65 ms |

Reading this table, do not pick 20,000 entries merely for the highest hit rate. Raising from 10,000 to 20,000 adds only 3 percentage points of hits while driving up used heap and GC significantly in this simulation. Under a tight p99 SLO, 10,000 may be far better.

**This is not a real benchmark**, and you cannot extrapolate that every JVM with 20,000 entries has a 65 ms GC pause. Measure your real app, value shapes, JDK/GC, and workload.

### 17.2. Choosing Weights from Value Sizes

Suppose search results follow this distribution:

```text
70% entries:   2 KiB
25% entries:  12 KiB
 5% entries: 256 KiB
```

Estimated average payload weight:

```text
0.70 × 2 + 0.25 × 12 + 0.05 × 256
= 1.4 + 3 + 12.8
= 17.2 KiB/entry
```

Although only 5% of entries are large, they account for `12.8 / 17.2 ≈ 74.4%` of total estimated payload in this model. **Count-based limits** can fail to control memory well. Consider a weigher, admission size thresholds, and splitting caches by value class.

This weight **is not a heap measurement**; object overhead, shared references, and metadata still require evaluation.

### 17.3. Is One Cache for Every Domain Appropriate?

Often suboptimal when:

- Product details are small and read very frequently.
- Search results are large, highly variable, and rarely reused.
- Negative markers are tiny yet require short TTLs.
- Configuration data changes rarely and needs dedicated invalidation.

You can separate caches by **domain/size/freshness profile** so each group gets an appropriate budget and TTL. Avoid letting a high-churn query-result cache evict hot product details from the same cache.

## 18. Observability: Measure Both Cache Logic and JVM Memory

### 18.1. Cache Metrics

| Metric | Question |
| --- | --- |
| **Cache requests/hits/misses** | How many lookups actually avoided lower tiers? |
| **Hit rate by cache name** | Which caches are retaining their hot set? |
| **Eviction count/rate** | How frequently are entries being evicted? |
| **Removal cause = SIZE** | Sign of genuine capacity pressure? |
| **Removal cause = EXPIRED** | Is expiration working per policy? |
| **Estimated entry count** | How many entries are currently retained? |
| **Total estimated weight** | Is weight budget approaching its cap, if exported by API/provider? |
| **Loader success/failure/load time** | Are misses causing DB/network bottlenecks? |
| **Invalidation count/rate** | How much is business activity cooling the cache? |
| **Negative hit rate** | Is `NOT_FOUND` cutting penetration without masking `CREATE`? |
| **Old-generation bytes** | Is the cache retaining stale key generations too long? |

### 18.2. JVM/Infrastructure Metrics

| Metric | What to Observe |
| --- | --- |
| `jvm.memory.used` / max | Live heap and headroom over time |
| GC pause duration p95/p99 | Are large caches lengthening pause times? |
| Allocation rate | Are values/loaders/serialization allocating heavily? |
| Old-generation occupancy | Are cache entries keeping many long-lived objects? |
| Container RSS/working set | Is there memory pressure outside heap? |
| Application response latency p50/p95/p99 | Are hits high yet users still slowed by GC/network? |
| Redis L2 QPS/latency | Are L1 evictions shifting load to Redis? |
| Origin QPS/p95/p99 | Are Redis misses overloading the source? |
| Errors/timeouts/OOM/restarts | Are budget overruns causing real incidents? |
| Stale served/freshness lag | Are TTL/invalidation meeting data freshness requirements? |

### 18.3. Caffeine `recordStats()`

```java
var stats = productCache.stats();

long hits = stats.hitCount();
long misses = stats.missCount();
long evictions = stats.evictionCount();
double hitRate = stats.hitRate();

long approxEntries = productCache.estimatedSize();
```

These are statistics **for a single cache object in one JVM**. They do not calculate overall API or Redis L2 hit rates. One HTTP request can read multiple keys; some code paths may bypass the cache.

Caffeine Stats are cumulative counters over the cache object's lifecycle, not 5-minute windowed figures. When reporting rates/trends, compute **counter deltas over the same time window**, handle restarts/resets, and aggregate weighted by traffic rather than taking unweighted averages of percentages across pods.

### 18.4. Metrics in Spring/Micrometer

Spring Boot can expose metrics for cache providers when configured with an appropriate instrumentation/binder; level of detail depends on `CacheManager`, Spring version, and metrics backend.

Example binding a cache with Micrometer in standalone code:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.cache.CaffeineCacheMetrics;

CaffeineCacheMetrics.monitor(
        meterRegistry,
        productCache,
        "product-detail");
```

`meterRegistry` is an assumed dependency. Enable `recordStats()` on Caffeine and inspect the actual metrics emitted by your registry; **do not assume identical metric names across versions or setups**.

Never create high-cardinality time-series labels for individual `cacheKey`, `userId`, or `eventId` values. Use `cacheName`, `tier`, `result`, `environment`, and bounded tags.

## 19. Testing Expiration with a Fake Ticker

Tests relying on `Thread.sleep(60_000)` are slow and flaky. Caffeine supports a `Ticker` to control time for expiration in tests.

### 19.1. Java Test Example Without Waiting on Wall Clock

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

AtomicLong virtualNanos = new AtomicLong(0L);
Ticker fakeTicker = virtualNanos::get;

Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(100)
        .expireAfterWrite(Duration.ofSeconds(10))
        .ticker(fakeTicker)
        .build();

cache.put("SKU-123", "v41");
assert "v41".equals(cache.getIfPresent("SKU-123"));

virtualNanos.addAndGet(TimeUnit.SECONDS.toNanos(11));

assert cache.getIfPresent("SKU-123") == null;

// Used in tests to drive cleanup of expired entries.
cache.cleanUp();
assert cache.estimatedSize() == 0;
```

In this example:

- `Ticker` supplies “time” in nanoseconds to test expiration.
- No waiting 11 real-world seconds.
- `getIfPresent` verifies **logical expiration**, while `cleanUp` helps test maintenance progress.
- Java's `assert` keyword may require `-ea`; in real JUnit tests, use `assertEquals/assertNull` so assertions always execute.
- For schedulers using real time, do not assume a fake ticker automatically controls external timers; test scheduling behavior separately.

### 19.2. Testing Access-Based TTL

```text
TTL after access = 10 seconds
T0:    put(K,V)
T+6s:  get(K) -> HIT (resets idle timeout)
T+12s: get(K) -> HIT (only 6s since last read)
T+23s: get(K) -> MISS (11s idle)
```

This test distinguishes `expireAfterAccess` from `expireAfterWrite`. When both are enabled, also test that the write TTL still caps entry lifetime despite continuous accesses.

### 19.3. Testing Variable Expiry for FOUND/NOT_FOUND

```text
FOUND:     TTL=5 minutes
NOT_FOUND: TTL=20 seconds

T0:    put(K1, FOUND)
       put(K2, NOT_FOUND)
T+21s: K1 still HIT; K2 MISS
T+5m+: both no longer valid
```

Add a test for `CREATE` invalidating the negative marker and verify timeout errors **are not cached as NOT_FOUND**.

## 20. Testing Capacity and Race Conditions

Do not write tests asserting “after the 10,001st put, the very first key is definitely evicted” if Caffeine's policy does not promise strict FIFO/LRU. Instead, verify proper invariants:

- The cache does not grow unboundedly across large workloads.
- After maintenance, `estimatedSize()` is controlled near the configured threshold as guaranteed by the provider.
- Hot keys retain significantly higher survival rates than cold keys under steady workloads as operationally expected (statistical checks, not predicting exact individual victims).
- Changed or oversized values affect weight as computed by the weigher.
- No expired hits occur past TTL on valid lookup paths.
- After invalidation, requests must not treat stale entries as valid.
- Under mass cache misses, loaders do not trigger duplicate origin calls beyond budget.

### 20.1. Recommended Test Matrix

| Scenario | Pass Condition |
| --- | --- |
| Put keys exceeding capacity | Memory/entry count does not grow unboundedly |
| One very heavy value | Weight policy/admission handles it properly without breaking heap budget |
| Mutable value grows after put | Test catches that weight does not auto-update; switch to immutable |
| Entry past write TTL with frequent reads | Stops hitting after hard write TTL |
| Entry idle past access TTL | GET after idle threshold returns MISS |
| Variable TTL FOUND/NOT_FOUND | Separate lifetimes enforced accurately |
| Expired entry with zero traffic | Logical expiry works; verify cleanup/scheduler progress separately |
| `cleanUp()` in tests | Pending maintenance completes for tested state |
| Mass synchronized expiration | Origin QPS bounded without uncontrolled stampede |
| Removal listener receives `SIZE/EXPIRED` | Counters incremented by cause, callbacks non-blocking |
| Redis L2 hit populates L1 | Does not extend source data age past SLA |
| Multiple JVMs using L1 | Capacity/TTL are local, invalidation does not auto-sync |
| Refresh reads v41, DB commits v42 | Stale result not published per version/fencing rules |
| DELETE/RESTORE and negative cache | Deleted object never resurrected, `NOT_FOUND` not retained wrongly |
| JVM GC pressure | Heap/GC p99 within operational threshold |
| New pod after rolling deploy | L1 cold misses absorbed by L2/source budget |
| Misconfigured cache name in Spring | Test confirms `@Cacheable` uses expected provider/builder |
| Tight container memory limit | Stays within RSS/heap budget even when `estimatedWeight` looks valid |

### 20.2. Benchmarking Under Controlled Conditions

A process for measuring capacity/TTL:

1. Record a baseline with L1 off or minimal size, keeping Redis/source and workload identical.
2. Define hot and cold key sets; fix read/write ratio, item sizes, and key distribution.
3. Test `maximumSize=1k/5k/10k` or suitable weight thresholds.
4. Test write and access TTLs **within the freshness SLA**.
5. Measure L1 hit rate, Redis L2 QPS, origin QPS, p50/p95/p99, and memory/GC.
6. Induce synchronized expiration and scan-driven eviction to observe stampedes.
7. Test data mutations: invalidation events, DELETE/RESTORE, and `sourceVersion`.
8. Run long enough to warm the cache across multiple GC cycles and fluctuating workloads; record both cold start and steady state.
9. Pick a sensible **marginal-benefit** point, not merely the highest hit rate.

**Comparisons must share identical data, traffic, and SLOs.** A benchmark with a 100% warm cache does not represent fresh deploys, query churn, or multi-tenant workloads.

## 21. Common Mistakes

| Mistake | Why It Is Dangerous | Alternative |
| --- | --- | --- |
| Using unbounded `HashMap` | Unbounded memory growth, no TTL or eviction | Caffeine with capacity + expiry |
| Setting TTL only, no capacity bound | Millions of entries can accumulate within one TTL window | `maximumSize`/`maximumWeight` |
| Setting capacity only, no TTL/invalidation | Hot entries can remain stale forever | Freshness-based TTL, event invalidation |
| Treating `maximumWeight` as exact heap bytes | Weigher is app-defined and does not measure full object graphs | Heap profiling, GC/weight calibration |
| Mutating values after caching | Weight and data change outside cache control | Immutable snapshots, replace entries |
| Using only `expireAfterAccess` for changing data | Hot keys never expire even when source changes | Write TTL/hard deadline + invalidation |
| Assuming physical expiration happens at exact TTL | Maintenance and GC are not hard real-time | Separate logical expiry, add scheduler if needed |
| Calling `cleanUp()` on every request | Adds unnecessary maintenance overhead | Default/scheduled maintenance, dedicated tests |
| Making network calls inside `Expiry` callbacks | Blocks cache operations, increases contention | Compute TTL from already-present metadata |
| Treating removal listeners as reliable event buses | Callbacks can lag/crash, non-transactional | Dedicated outbox/event pipeline |
| Mixing `EXPIRED` and `SIZE` removals | Cannot diagnose why misses happen | `RemovalCause` + stats |
| Increasing TTL purely to maximize hit rate | Serves stale data past SLA | Hard freshness, versions, invalidation |
| Populating L1 from L2 and resetting freshness | Source value ages while L1 gets a fresh TTL | Carry source deadline, remaining TTL |
| Caching exceptions as `NOT_FOUND` | Serves wrong responses during source errors | Separate errors/timeouts from negative results |
| Using `@Cacheable` without knowing the `CacheManager` | Capacity/TTL may not apply as assumed | Verify provider/config/proxy behavior |
| Ignoring pod count in RAM calculations | N copies of L1 multiply total memory | Multiply by pods, measure across fleet |
| Reporting lifetime stats as 5-minute hit rates | Wrong denominator and time window | Windowed counter deltas |
| Treating `estimatedSize` as an exact instantaneous count | Maintenance may still be pending | Track trends and test after cleanup |

## 22. Case Study

A catalog API runs **8 pods**, each with 1 GiB JVM max heap, Caffeine L1, and shared Redis L2. The `product-detail` cache uses `maximumSize=100,000` and `expireAfterAccess(15 minutes)`. Value sizes fall into two groups:

```text
90% of products have a 1 KiB payload
10% of products have a 200 KiB payload
```

Workload:

- Several ultra-hot SKUs are read continuously all day.
- An inventory import scan reads 50,000 rare SKUs.
- Product prices may change during the day; display staleness requirement is at most 5 minutes.
- L1 cache hit ratio is ~92%, yet some pods see spiking GC pause p99.
- After rolling deploys, L1 is empty and Redis L2 sees a QPS surge.
- Some `NOT_FOUND` keys may be created a few seconds later.

**Questions:**

1. Why does `maximumSize=100,000` fail to prove the cache uses less than a specific RAM budget?
2. Why is `expireAfterAccess(15 minutes)` unsuitable as the sole freshness mechanism if price data may be at most 5 minutes stale?
3. Given 90% × 1 KiB and 10% × 200 KiB, what is the estimated average payload per entry? What share of total payload comes from the 10% large entries?
4. If switching to `maximumWeight`, what must the `weigher` reflect and what risks remain?
5. Why can mutating a value after `put` break the planned weight budget?
6. Explain the difference between logically expired and reclaimed from heap.
7. Does `Scheduler.systemScheduler()` guarantee heap drops at exactly second 300?
8. With the same configuration across 8 pods, is the fleet-wide L1 budget one copy or eight copies?
9. Why should removal listeners not be the primary mechanism to delete business data or emit critical events?
10. For negative caching of non-existent SKUs, what TTL should be picked and what event prevents masking newly created resources?
11. When populating L1 from Redis L2, why must you not grant another 5 minutes from now if the L2 copy is already 4 minutes old?
12. Which metrics should be tracked to balance hit rate, GC, Redis QPS, source QPS, and freshness?
13. Write a test scenario using a fake ticker proving `expireAfterWrite(5 minutes)` still expires despite frequent reads.
14. When all hot keys expire simultaneously, what mechanisms protect the source from a cache stampede?

**Reference Hints:**

- Entry-count limits ignore value sizes; memory also includes object graphs and cache metadata.
- Access TTL resets on every read, letting hot keys outlive 5 minutes without write TTL/invalidation.
- Average payload `0.9×1 + 0.1×200 = 20.9 KiB/entry`; the large group contributes `20/20.9 ≈ 95.7%` of total estimated payload.
- A weigher estimates per-entry memory/bytes without measuring real heap directly; calibrate and cap oversized values if needed.
- In-place mutation does not re-trigger Caffeine weighing; use immutable values and replacement.
- Not returning expired values on lookup is logical; physical removal/GC can lag behind.
- No. The scheduler assists maintenance without real-time promises or forcing immediate GC.
- Eight JVMs can hold eight L1 copies; use fleet-wide heap/RSS when budgeting cost.
- Removal listeners are neither transactional nor durable; use business events/outbox when reliability is needed.
- `NOT_FOUND` should have a domain-appropriate short TTL, and CREATE/RESTORE events must invalidate the negative marker.
- Because only about 1 minute remains from source confirmation to the hard freshness deadline; copying must never reset source age.
- Track Caffeine hits/misses, `SIZE`/`EXPIRED` removals, weight/count, used heap, GC pause p99, Redis QPS/evictions, origin QPS, stale served, and invalidation lag.
- Advance a fake ticker just shy of 5 minutes while reading repeatedly, then advance past 5 minutes: the next `get` must MISS.
- Per-key single-flight, rate/concurrency limits, TTL jitter within the freshness budget, bounded queues, and stale-while-revalidate if permitted.

## Key Takeaways

**A sound JVM cache must be bounded in both capacity and data age.** `maximumSize` caps entry count, while `maximumWeight` with `weigher` approximates a budget by value size; **neither is an exact heap measurement by itself**. `expireAfterWrite` bounds age since write, `expireAfterAccess` drops idle entries, and `Expiry` enables per-value/conditional TTLs. **Logical expiration** does not mean physical entries or objects are immediately GC'd: Caffeine uses maintenance and optionally a `Scheduler`, whereas `cleanUp()` is mainly for intentional maintenance flushing or tests. Capacity/TTL must work alongside versioning, invalidation, negative caching, single-flight, and source budgets to prevent stale data or stampedes. Measure **hits/misses, removal causes, weight/count, heap/GC, Redis/origin QPS, p95/p99, and freshness** before finalizing Caffeine/Spring Cache settings per JVM and across the fleet.
