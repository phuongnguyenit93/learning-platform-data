# Refreshing with refreshAfterWrite and Its Relationship to Expiration

> **Chapter:** Caffeine  
> **Module:** DATA_CACHING  
> **Focus:** Using `refreshAfterWrite` to reduce cache misses on hot keys, clearly understanding differences from `expireAfterWrite` and `expireAfterAccess`, while enforcing limits on data freshness, source load, capacity, and correctness across concurrent threads or multiple JVMs.

## Learning Objectives

After completing this lesson, you can:

1. Accurately interpret a Caffeine entry's **refresh eligibility** point and **expiration** point.
2. Explain why `refreshAfterWrite` is normally triggered by an access past the age threshold rather than a scheduler refreshing every key on the dot.
3. Describe what readers receive while a refresh is running, when refresh succeeds, when it fails, or once the entry expires.
4. Build `LoadingCache` / `AsyncLoadingCache` with refresh and expiry properly configured with timeouts, executors, and operational observability.
5. Distinguish **age since cache write** from **staleness relative to DB commit**; never treat TTL as proof of consistency.
6. Control races between refresh, invalidation, write-through, read replica lag, and other loaders using appropriate revisions/generations.
7. Design time-based tests using a fake ticker and controllable async work rather than relying on `Thread.sleep`.
8. Evaluate refresh cost by hotness, DB QPS, heap/GC, and p95/p99 latency in a Caffeine L1 – Redis L2 – Spring Cache architecture.

## 1. Real-World Problem: A Hot Key Expires Right Under Heavy Traffic

Suppose a catalog service uses in-JVM Caffeine to cache product details:

```text
Product key: product:tenant-42:p17:vi-VN
Source: PostgreSQL / Product API
Normal cache hit: < 1 ms
Source load: 120–400 ms
Requests at peak: 2,000/s for a hot key
```

If the cache only uses `expireAfterWrite(5 minutes)`, after minute 5 the first request must reload from the source. Concurrent same-key requests wait on the same loader or—if poorly hand-rolled—each request calls the source independently.

Properly configured, `refreshAfterWrite` lets a live entry be **refreshed when an access arrives past the threshold**, while still serving the cached value per Caffeine semantics during the refresh. This reduces user-facing latency impact for certain reloads.

Still, serving the existing value is an **availability vs. freshness trade-off**. For permissions, checkout pricing, or quotas, returning a stale snapshot is not necessarily safe just because the response is fast.

## 2. Three Mechanisms to Distinguish Up Front

| Policy | Primary trigger | Meaning | What it does NOT mean |
| --- | --- | --- | --- |
| `refreshAfterWrite(T_r)` | Reading an entry past age threshold, or explicit refresh API | Entry becomes **eligible** to refresh after age from write/load | Every key proactively reloads at exact `T_r` |
| `expireAfterWrite(T_e)` | Elapsed time since entry creation/write per policy | Past deadline, lookup cannot use entry as a valid hit | Value stays newest before `T_e` |
| `expireAfterAccess(T_a)` | Idle time since last qualifying access | Entry expires if unused for an interval | Every access re-reads the source |

**Key distinctions:**

- **Refresh** attempts to fetch a *newer value* to replace an existing entry.
- **Expire** decides the entry is **no longer served as a hit** under cache policy.
- **Cache miss load** loads because no usable entry currently exists.
- **Invalidate** removes a mapping, typically upon a source update event.
- **Eviction** drops an entry per capacity policy; can occur **before** expiry.

Caffeine lets you apply both refresh and expiry policies to the same loading cache, yet they are **not identical** and do not replace each other.

## 3. Timeline: Refresh at Minute 5, Expire at Minute 15

Suppose:

```java
.refreshAfterWrite(Duration.ofMinutes(5))
.expireAfterWrite(Duration.ofMinutes(15))
```

An idealized event sequence:

```text
t = 00:00   get(K) miss -> load revision 10 -> write entry
t = 04:59   get(K) -> hits revision 10, below refresh threshold
t = 05:00   entry becomes refresh-eligible; if nobody reads, no reload needed yet
t = 07:00   get(K) -> may return revision 10 and trigger refresh
t = 07:00+L refresh completes revision 11 -> writes new value
t = 07:01   get(K) -> revision 11
t = 12:00   entry becomes refresh-eligible again (age from new write)
```

This timeline **illustrates a successful reload** with no competing events. Never assume Caffeine strictly calls the source at 05:00 or always finishes at 07:00+L.

### Why Does Expiry Reset After a Successful Refresh?

A successful refresh updates the cached value and **resets the write-age clock** for that entry. Thus, the replaced entry's expiry runs from the new write time, not permanently from the initial load.

Conversely, when a refresh **fails**, never infer that Caffeine acquired a fresh snapshot; the old copy may remain per refresh mechanics, and independent expiry will still eventually disallow serving it.

### What If No Read Arrives After Minute 5?

The entry remains in cache until expired/evicted; `refreshAfterWrite` alone **does not scan and reload** every key at threshold age. If the next request arrives after the entry expires, it takes the miss-load path rather than getting the old value during a refresh.

## 4. State Model to Use Instead of "TTL Yes/No"

```mermaid
flowchart TD
    A["Entry loaded/put successfully"] --> B["HIT: below refresh threshold"]
    B --> C{"Reached refresh threshold?"}
    C -- "No" --> B
    C -- "Yes, access arrives" --> D["Return current entry per policy, start refresh"]
    D --> E{"Reload finishes?"}
    E -- "Succeeded, valid" --> F["Write new snapshot, reset write age"]
    E -- "Failed" --> G["Keep old entry if still valid; record error"]
    B --> H{"Entry expired or evicted?"}
    G --> H
    H -- "Yes" --> I["MISS: load/fallback needed"]
    H -- "No" --> B
    F --> B
```

This diagram highlights two distinct transitions:

- **Refresh eligible:** an opportunity to reload when a reader arrives.
- **Expired/evicted:** the entry is no longer a valid cache hit at lookup time.

In practice, operations run concurrently. For instance, a refresh is running while a writer invalidates the key; verify Caffeine semantics and business invariants rather than treating this linear diagram as proof against races.

## 5. Caffeine Refresh Differs from a "Scheduled Refresh Cron"

A common misconception:

> Configuring `refreshAfterWrite(5 minutes)` means Caffeine automatically queries the DB every 5 minutes to refresh all keys.

That is **false** for Caffeine's access-triggered behavior. An entry reaching the refresh threshold becomes eligible; **the next read** can trigger refresh. A cold key receiving no reads need not trigger source reloads.

Comparison:

| Condition | Caffeine refresh-after-write | Scheduled job |
| --- | --- | --- |
| No request for K past threshold | Does not force loading K | Job can still load K |
| Hot key read continuously | Reads trigger reloads | Schedule runs independent of traffic |
| Many keys hit threshold together | Triggered by traffic arrivals | Can stagger via scheduler |
| Multiple JVMs | Each JVM has its own cache and can reload K | Can share a coordinator/sharding |
| Condition to stop refreshing | Tied to cache lifetime/eviction and provider | Controlled by scheduler/registry |

An architecture can combine **access-triggered refresh for the long tail** with **bounded scheduled refreshes for a special hot set**, accounting for source load and job ownership.

## 6. Minimal Caffeine LoadingCache Example

A Java example using common Caffeine APIs:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

public final class ProductCache {
    private final LoadingCache<ProductKey, ProductSnapshot> products;

    public ProductCache(ProductRepository repository) {
        products = Caffeine.newBuilder()
            .maximumSize(20_000)
            .refreshAfterWrite(Duration.ofMinutes(5))
            .expireAfterWrite(Duration.ofMinutes(15))
            .recordStats()
            .build(repository::loadSnapshot);
    }

    public ProductSnapshot get(ProductKey key) {
        return products.get(key);
    }

    public void invalidate(ProductKey key) {
        products.invalidate(key);
    }
}
```

`ProductKey`, `ProductSnapshot`, and `ProductRepository` are application-defined types; the snippet focuses on cache setup.

**Prerequisites for this snippet to make sense:**

1. Use an actual `LoadingCache` with a loader, not just a manual `Cache`.
2. Loader returns a snapshot matching the key without depending on unkeyed request state.
3. The cache instance is shared properly across the JVM, e.g., as a Spring singleton bean.
4. Values should be immutable; Caffeine's thread safety does not protect mutable fields modified by callers.
5. Loader enforces source timeouts and load caps across tiers, since refreshes still hit the DB/API.
6. Hit/miss, load, refresh, and staleness metrics are measured to verify the policy helps.

### Why Use LoadingCache?

`refreshAfterWrite` needs to know **how to reload a key automatically**. A manual `Cache<K,V>` taking per-call mapping functions in `get(key, function)` lacks a pre-configured cache-wide loader contract for refreshes. When automatic policy-driven refresh is needed, pick `LoadingCache` or `AsyncLoadingCache` and verify provider integration.

## 7. Do Not Confuse Refresh with getIfPresent

`getIfPresent(key)` retrieves an existing mapping without invoking a call-site loader like `get(key, loader)`.

In loading-cache applications, rely on lookup paths with **library-defined refresh semantics**, such as `LoadingCache.get(key)`, instead of hand-rolling an unsynchronized `getIfPresent → if old schedule async → put` loop.

### Problems with Hand-Rolled Refresh

```java
ProductSnapshot v = cache.getIfPresent(key);
if (v != null && isOlderThanFiveMinutes(v)) {
    executor.execute(() -> cache.put(key, repository.loadSnapshot(key)));
}
return v;
```

If 500 threads fetch K right as it ages past 5 minutes:

- All 500 threads can schedule 500 DB loads without single-flight.
- Results completing out of order can overwrite newer revisions.
- With an unbounded queue, memory and thread pools grow unchecked.
- If a writer invalidates K, a queued task can still `put` K back.
- Load failures can go unobserved.
- "Old enough" wall-clock checks can misbehave under thread/host clock skew.

**Prefer:** Caffeine's built-in refresh semantics, augmented with source budgets, version guards, and error policies via a tested adapter/loader.

## 8. Asynchronous Refresh and What Requests Receive

In a refresh-capable `LoadingCache`, when a **present entry becomes refresh-eligible**, an access can start an asynchronous reload while concurrent callers continue receiving the cached value until the reload finishes.

This creates an entry-level **stale-while-refresh** effect:

```mermaid
sequenceDiagram
    participant A as HTTP thread A
    participant B as HTTP thread B
    participant C as Caffeine LoadingCache
    participant L as Reload worker
    participant DB as Source
    A->>C: get(K), entry eligible
    C->>L: Start refresh
    C-->>A: Current value v10
    B->>C: get(K) while reload runs
    C-->>B: Current value v10 (if still valid)
    L->>DB: Load latest(K)
    DB-->>L: Snapshot v11
    L->>C: Publish per semantics/invariants
    A->>C: get(K) in later request
    C-->>A: New value v11
```

**Never say "every request past the threshold must wait for reload."** That defeats the typical goal of refresh, which is avoiding blocking the hit path—at the cost that returned values may lag the latest source update.

**Nor say "refresh always returns stale data."** If the entry expired, was evicted, or is missing, reads follow miss-loading or fallbacks. Exact behavior when concurrent events collide must be tested against your actual Caffeine version.

## 9. Successful Refresh Differs from Initial Loading

Within a `LoadingCache`, the two paths mean different things:

| Situation | Can the source be called? | Does the request have an existing value to use? |
| --- | --- | --- |
| K has never been cached | Yes, cold load | No |
| K expired and lookup treats as miss | Yes, fresh load | No valid hit left |
| K present, not yet refresh-eligible | No load needed by this policy | Yes |
| K refresh-eligible, accessed | Can trigger reload | May use existing entry during reload |
| K refreshing, another caller reads | Typically shared/not restarted per provider | May read retained copy |
| Reload failed | No new snapshot confirmed | Old copy usable only per expiry and policy |
| K evicted due to capacity | Next request must reload if mapping gone | No |

**Never cache source errors as valid data.** If the repository times out or throws exceptions, distinguish errors from genuine `NOT_FOUND`. For absent entities, design a negative cache with its own short TTL rather than letting nulls masquerade as a "fresh refresh".

## 10. Interaction with expireAfterWrite: Configuration Cases

Let `T_r` be the refresh threshold and `T_e` be expire-after-write.

### A. `T_r < T_e` — Refresh Window While Entry Remains Valid

```text
write ---- refresh eligible --------- expire
t=0             t=5m                  t=15m
```

If reads arrive between minute 5 and expiry, the cache can trigger reloads while still holding a servable copy. This is the standard pattern for hot keys.

### B. `T_r = T_e` — Refresh Window May Be Useless

```text
write -------- both thresholds reached
t=0                      t=5m
```

Once the entry reaches expiry, lookups can treat it as a miss rather than a refreshable hit. Equal thresholds **do not** guarantee "background refresh right at expiration".

### C. `T_r > T_e` — Entry Expires Before Refresh Eligibility

```text
write ------ expire ------------ refresh threshold
t=0          t=5m                      t=15m
```

Without other updates, the entry is no longer validly present to trigger an access-driven refresh at 15 minutes. Setting `T_r` larger adds little or no value toward avoiding misses.

**Starting rule:** to create a window for refreshing values **while still serving them**, choose `T_r < T_e`, sizing the window against source latency and staleness risk.

## 11. What If Only refreshAfterWrite Is Configured Without Expiry?

A system might configure only:

```java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofMinutes(5))
        .build(repository::loadSnapshot);
```

This may suit low-risk data, provided you understand:

- Entries can still be evicted due to `maximumSize`.
- Cold entries not accessed will not reload despite passing the threshold.
- A hot entry whose source continuously fails can keep serving stale values on failed refreshes without another hard-expiry/freshness guard.
- `refreshAfterWrite(5m)` alone sets no hard staleness cap after a DB commit.
- An entry can persist across many requests if refreshes keep failing.

**If the business has a strict staleness bound**, add `expireAfterWrite`, source revisions, invalidation, read validation, or an enforceable maximum-stale policy. Never just lower `refreshAfterWrite` from 5 minutes to 30 seconds and claim consistency is solved.

## 12. expireAfterAccess Does Not Replace refreshAfterWrite

Two ideas that sound similar yet behave differently:

```java
// Option 1: old enough to try loading a newer version (when read).
Caffeine.newBuilder()
    .refreshAfterWrite(Duration.ofMinutes(5));

// Option 2: expires if idle too long.
Caffeine.newBuilder()
    .expireAfterAccess(Duration.ofMinutes(5));
```

A key read every 100 ms may never sit idle for 5 minutes. With **expire-after-access alone**, that key stays cached without automatically pulling newer DB versions after source changes.

By contrast, `refreshAfterWrite` measures age from the last successful write/load and does not reset the refresh threshold on reads. Hot keys thus retain opportunities to reload past the threshold.

You can combine access expiry to evict cold keys and write-based refresh to update hot keys. Because combining multiple timers makes reasoning harder operationally, test threshold ordering and hit/miss transitions thoroughly.

## 13. Does RefreshAfterWrite Actually Lower p95/p99?

Hypothetical scenario:

- Caffeine cache hit: 0.2 ms.
- Source load: 250 ms.
- Hot key receives 200 requests/s.
- Fresh version needed roughly every 5 minutes.

### Expire-After-Write Only

The read after expiry must load. With proper per-key coalescing, only one load runs, yet concurrent requests wait or take fallbacks. Latency for that batch can spike up to the full load duration.

### Refresh-After-Write with Later Expiry

The first read after the refresh threshold triggers a background reload while returning the valid existing entry per cache policy. Most requests avoid waiting 250 ms.

**Trade-off:** requests in that window may receive a snapshot older than the source.

### Measuring by Percentiles

Skipping 250 ms for some requests does not guarantee lower overall p95/p99 across all workloads. If hit rates already near 100%, percentile shifts may be minor; if refresh tasks overload DB/CPU, application-wide percentiles can worsen.

Benchmark identical traffic under at least:

1. Expire-only.
2. Refresh-after-write + expire-after-write.
3. Refresh-ahead for hot set + load budget.
4. Combined with event invalidation on source changes.

Compare latency, DB QPS, loader wait, stale request counts, and memory/evictions.

## 14. Controlling Refresh Threads and Executors

Every refresh requires execution resources. For blocking loads like JDBC, refreshes tie up threads, connections, and transient heap.

Injected executor example:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.concurrent.Executor;

public final class ProductsWithExecutor {
    private final LoadingCache<ProductKey, ProductSnapshot> cache;

    public ProductsWithExecutor(
            ProductRepository repository,
            Executor refreshExecutor) {

        cache = Caffeine.newBuilder()
            .maximumSize(30_000)
            .refreshAfterWrite(Duration.ofMinutes(4))
            .expireAfterWrite(Duration.ofMinutes(12))
            .executor(refreshExecutor)
            .recordStats()
            .build(repository::loadSnapshot);
    }

    public ProductSnapshot get(ProductKey key) {
        return cache.get(key);
    }
}
```

Here `refreshExecutor` should have a **well-defined concurrency/queue budget**, not an unbounded thread pool that explodes when many keys reach refresh age.

### Common Dispatch Mistakes

- **Unbounded queue:** 50,000 keys turning eligible create huge task queues retaining references.
- **Pool too small:** a few slow source loads stall all other refreshes.
- **Pool too large:** Redis/DB receives heavy query bursts, raising p99 or exhausting connections.
- **No source timeout:** refresh tasks hold threads indefinitely even after requests end.
- **Saturated executor:** rejected jobs need explicit handling, logging, metrics, and fail-safe guarantees.
- **No foreground/background separation:** background refreshes starve user cold misses.

**Note:** setting an executor does not turn synchronous JDBC into async network I/O. It simply moves blocking work onto the designated pool.

## 15. Throttling Global QPS When Many Keys Reach Refresh Age Together

Suppose:

- 10 JVMs.
- Each JVM holds 20,000 Caffeine entries.
- Each entry has a 5-minute refresh threshold.
- Traffic hits many keys around the same window.
- Each JVM allows 100 concurrent refreshes.

If many distinct keys become eligible simultaneously, the cluster can launch up to:

\[
10 \times 100 = 1,000 \text{ refresh tasks}
\]

A database supporting only 300 concurrent loads gets overwhelmed even though Caffeine coalesces requests **per key within each JVM**.

Design controls:

- **Per-key single-flight:** prevents duplicate same-key refreshes within the provider.
- **Per-JVM in-flight cap:** protects local heap/threads/connections.
- **Global DB load budget:** keeps total cluster load within source headroom.
- **Per-tenant fairness:** prevents one tenant from consuming all permits.
- **Jitter** on load/refresh timing when workload allows.
- **Load shedding / fallback:** drop/defer rather than queuing indefinitely when over budget.

**A per-key distributed lock is not a global rate limiter.** With 50,000 distinct keys, 50,000 independent loads can still run without a single key conflict.

## 16. Successful Refreshes Must Rely on Versioned Snapshots

A `ProductSnapshot` should carry authoritative source metadata:

```java
public record ProductSnapshot(
    String tenantId,
    String productId,
    long revision,
    String name,
    java.math.BigDecimal price
) {}
```

For each request, cache keys must include tenant/locale/schema and any output-affecting fields. `revision` must be **assigned monotonically/orderably by the authoritative source**, never an arbitrary JVM clock timestamp.

Why are revisions needed?

- An in-flight refresh can read an old snapshot while a writer commits a newer one.
- Two refreshes can finish out of start order.
- DB invalidation events can arrive late.
- A read replica can return an older revision after the primary committed.
- A caller that just wrote revision 42 must not see revision 41 under read-your-writes.

**A network-successful refresh is not automatically a correctness success.** Returning HTTP 200 or an error-free SQL query is not enough; the snapshot must still satisfy the published source revision/generation.

## 17. Race Between Refresh and Invalidation

A dangerous design scenario:

```text
t0   Caffeine holds product revision 10, refresh-eligible
t1   Refresh R starts reading source; observes revision 10
t2   Writer W COMMITs revision 11 to DB
t3   Invalidation event or local invalidate runs
t4   R finishes late carrying revision 10
t5   An unguarded publish path writes revision 10 back
```

```mermaid
sequenceDiagram
    participant R as Refresh worker
    participant DB as DB
    participant W as Writer
    participant C as Cache
    R->>DB: Load rev10
    W->>DB: COMMIT rev11
    W->>C: Invalidate or bump generation
    DB-->>R: Result rev10 (late)
    R->>C: Attempt publish rev10
    Note over C: Accept only if generation/revision policy allows
```

**Distinguish two protection layers:**

1. Caffeine has internal concurrency semantics when an in-flight refresh races with replacement/removal; never assume every refresh path always resurrects deleted entries.
2. Application-level **data-source invariants** must guard all `load/refresh/put/write-through/repair` paths—especially across Redis L2, multiple JVMs, custom loaders, and callbacks.

Even if the provider discards a specific refresh racing a local invalidate, that **does not prove** every instance always ends up with the latest DB state.

### Comparing Against Current Entry Alone Is Insufficient

If a key was evicted/invalidated and the slot is empty, `candidate.revision >= current.revision` when `current == null` permits old revision 10 to enter. Blocking regression requires a **sufficiently durable revision floor/generation marker**, or reading the authoritative source at decision time.

## 18. Read Paths Need Their Own Freshness Contract

Let:

- `T_r = 5 minutes`: *refresh eligibility* threshold.
- `T_e = 15 minutes`: expiry since cache write.
- `SLO_stale = 30 seconds`: business requirement that "within 30 seconds of source commit, read paths stop returning stale data".

**These three numbers are not equivalent.**

If DB commits revision 11 at `t=00:01` while revision 10 was cached at `t=00:00`, a read at `t=00:02` can hit revision 10—only 2 minutes of cache age, yet already **1 minute stale** relative to the DB.

Thus `refreshAfterWrite(5m)` cannot satisfy a 30-second SLO by itself, even if every triggered load succeeds.

### Ways to Supplement Freshness

1. **Post-commit event invalidation** using durable delivery like transactional outbox when missed signals are unacceptable.
2. **Minimum revision tokens** returned after writes so subsequent GETs reject lower cached revisions.
3. **Versioned keys / generation pointers** to avoid reading snapshots from prior epochs.
4. **Authoritative reads / bypasses** at decision points needing strong consistency.
5. **Bounded stale grace** failing closed if freshness cannot be verified.
6. **L1 resync** when an instance may have missed Redis/broker messages.

TTL and refresh optimize latency and load; **they are not consistency protocols**.

## 19. Refresh with Read Replica Lag

Suppose PostgreSQL primary committed revision 20 while a read replica still lags on revision 19.

A Caffeine refresh worker queries the replica right after commit:

```text
Primary DB:    revision 20
Read replica:  revision 19
Caffeine reload: receives 19
Cached entry before refresh: revision 19
```

Operationally, the refresh "succeeded"; in freshness terms, it failed to advance to the needed version.

Even worse: if the cache already held revision 20 from write-through or a primary read, a refresh reading replica revision 19 could try to regress it.

**Design rules:**

- Embed revisions assigned by the authoritative source in snapshots.
- Never publish versions lower than the highest known minimum revision.
- When callers require read-your-writes, skip replicas that lag behind the minimum revision.
- If the replica does not catch up within deadline, read primary or fail per contract.
- Monitor replica lag and refreshes rejected for stale revisions.

Never equate time since refresh with DB freshness: `refreshedAt = now()` after reading a lagging replica does not mean the payload holds the latest commit.

## 20. Refresh Failure: How Long Can Stale Values Still Be Served?

Suppose refresh fires at minute 5 and the source times out. Depending on cache semantics, the existing entry may continue serving while still valid under policy, and a subsequent read may retry.

However, a refresh failure is never a reason to automatically **reset the TTL** of stale data.

### Failure Handling Matrix

| State | Low-risk display data | Critical decision data |
| --- | --- | --- |
| Refresh running; entry unexpired | Can return current snapshot within bounds | Check source/min revision if needed |
| Refresh timeout; entry still valid | Can continue hitting per policy; log error in background | Never assume stale copy is fresh enough |
| Entry already expired | Normally misses and loads or uses explicit fallback | Authoritative read or fail closed |
| Source returns genuine 404 | Negative cache with TTL and CREATE invalidation | Distinguish from timeouts/403 |
| Source returns 500/timeout | Bounded backoff retries, circuit breaker | Never cache as `NOT_FOUND` |
| Redis L2 unavailable | Use valid L1 or bounded DB fallback | Never silently widen staleness bounds |
| Refresh returns lower revision | Reject publish / keep valid entry | Verify primary/current generation |

### Why Not Retry Immediately Forever?

If 10,000 keys hit refresh eligibility and the DB starts timing out, aggressive retries bury the DB further. Use:

- Source timeouts.
- Exponential backoff with jitter.
- Per-service and per-tenant retry budgets.
- Circuit breakers and half-open probes.
- Bounded queues and in-flight caps.
- Separate metrics for refresh failures and staleness.

**Never hide inability to verify correctness behind a fast cache hit** when the domain requires fail-closed behavior.

## 21. Negative Caching, null, and Exceptions in Loaders

Caffeine does not treat `null` as a normal stored cache value. Returning `null` for missing keys can skip caching a positive hit depending on API/contract, causing subsequent reads to query the source again.

To cache confirmed absence, use an explicit wrapper type:

```java
sealed interface ProductLookup
    permits ProductLookup.Found, ProductLookup.NotFound {

    record Found(ProductSnapshot value) implements ProductLookup {}

    record NotFound(long sourceRevision) implements ProductLookup {}
}
```

Loaders then return `Found` or `NotFound` based on authoritative source responses.

**Conditions to preserve:**

- `NOT_FOUND` is produced only when the source **confirms non-existence**, never from Redis timeouts or DB failures.
- Keys carry proper tenant/permission scopes.
- Negative-cache TTLs typically differ from positive entry TTLs.
- On entity CREATE/RESTORE, invalidation/generation events must clear or supersede negative entries.
- DELETE followed by RECREATE on the same ID may need generation/incarnation IDs if revisions reset.
- Never cache "access denied" as a shared `NOT_FOUND` if permissions vary across callers.

Refreshing a negative entry must also verify whether the entity now exists rather than keeping a false 404 alive.

## 22. AsyncLoadingCache: Sharing Futures Across Callers

When sources or APIs are asynchronous, `AsyncLoadingCache` fits:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public final class AsyncProductCache {
    private final AsyncLoadingCache<ProductKey, ProductSnapshot> cache;

    public AsyncProductCache(
            ProductRepository repository,
            Executor boundedExecutor) {

        cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .refreshAfterWrite(Duration.ofMinutes(5))
            .expireAfterWrite(Duration.ofMinutes(15))
            .executor(boundedExecutor)
            .buildAsync((key, executor) ->
                CompletableFuture.supplyAsync(
                    () -> repository.loadSnapshot(key),
                    executor
                ));
    }

    public CompletableFuture<ProductSnapshot> get(ProductKey key) {
        return cache.get(key);
    }
}
```

This assumes `ProductRepository` returns snapshots synchronously; `supplyAsync` runs the blocking call on the executor and **does not** magically turn JDBC into native non-blocking I/O.

### Pitfall When Sharing One Future Across Requests

Multiple callers can receive the same shared `CompletableFuture`. If one caller applies `orTimeout(...)` **directly on the shared future**, it can complete the shared future exceptionally, breaking other callers with longer deadlines.

Pattern to isolate per-caller views:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

CompletableFuture<ProductSnapshot> shared = asyncCache.get(key);

CompletableFuture<ProductSnapshot> callerView =
    shared.thenApply(Function.identity());

callerView.orTimeout(150, TimeUnit.MILLISECONDS);
```

This keeps one caller's deadline from mutating `shared`. Still, it **does not cancel the underlying DB query**, does not enforce a global load budget, and does not guarantee freshness. Bound task lifecycles and cancel safely at the source layer.

## 23. Explicit Refresh: Proactively Refreshing a Hot Key

Beyond read-triggered thresholds, loading caches expose an API to **refresh a key**. Conceptual example:

```java
// cache is a LoadingCache<ProductKey, ProductSnapshot>.
cache.refresh(productKey);
```

Services may invoke this from:

- Bounded hot-key warmup jobs.
- Source-change event handlers preferring refresh over invalidation.
- Authorized operational tasks, after tenant and rate-limit checks.
- Refresh behavior tests.

**Never treat calling `refresh` as a transaction.** The work may run asynchronously, fail, be superseded by a newer update, or be throttled by the executor. Confirm which version actually published by inspecting completion results and revisions.

### When to Invalidate Instead of Refresh?

- **Invalidate** fits when stale values must vanish immediately, reloading can wait until the next request, and writing stale payloads must be avoided.
- **Refresh** fits when hot keys should stay warm to avoid miss latency and stale-while-refresh is business-approved.
- **Version/generation switch** fits when switching multi-key snapshots atomically or during rolling releases.

Across all three, if post-commit events must not be lost, use an outbox/reliable event channel; in-memory after-commit callbacks are not durable across crashes.

## 24. Scheduled Refresh and Caffeine refreshAfterWrite Can Complement Each Other

A hybrid strategy:

```text
Hot key registry (top 1,000 keys)
    -> scheduler staggers refreshes every 5 minutes (with jitter)
    -> calls LoadingCache.refresh(key)
    -> source loads stay within QPS budget

Long-tail keys
    -> Caffeine refreshAfterWrite on reads past threshold
    -> expire/evict when unused

Source updates
    -> event invalidates or bumps generation immediately on commit
```

Avoid scheduled refreshing for every key. If 50,000 keys are read once a day, a job refreshing all of them every 5 minutes generates:

\[
Q_{\text{scheduled}} =
\frac{50,000}{300}
\approx 166.7 \text{ loads/s}
\]

while very few of those keys will even be read before the next refresh cycle.

### Uncoordinated Schedules Across JVMs

If 10 API replicas each run a cron over the same 1,000 hot keys, you risk **10×** source load despite good per-JVM coalescing. Options:

1. Use a single coordinator/worker.
2. Shard hot keys across stable owners.
3. Use leases/tokens and fencing across multiple workers.
4. Share loaded results via Redis L2.
5. Enforce a cluster-wide rate limit.

Scheduled refreshes without backpressure can trigger self-inflicted cache avalanches or refresh storms.

## 25. Refresh in a Caffeine L1 – Redis L2 Architecture

A real topology:

```mermaid
flowchart TD
    A["API A + Caffeine L1(A)"] --> R["Shared Redis L2"]
    B["API B + Caffeine L1(B)"] --> R
    C["API C + Caffeine L1(C)"] --> R
    R --> D["DB / upstream"]
    E["DB commit + event/outbox"] --> F["Inval/generation consumer"]
    F --> R
    F --> A
    F --> B
    F --> C
```

If Caffeine's loader reads only from Redis:

- A successful L1 refresh **does not guarantee the latest DB state was read**.
- Redis values may be about to expire or already stale due to delayed invalidations.
- L1 refresh can **reset L1's write age**, prolonging stale Redis payloads unless deadlines/versions are propagated.
- Each JVM holds its own L1, so one JVM refreshing does not refresh other JVMs.

### Example Where TTL Extends Source Age

```text
t=0s    Redis stores revision 10, TTL 30s
t=1s    DB commits revision 11; invalidation delayed
t=28s   Caffeine refreshes L1 from Redis, receiving revision 10
        If L1 grants fresh 30s TTL, rev 10 stays in L1 until t=58s
t=30s   Redis expires revision 10
```

Respect **remaining TTL/deadlines from L2**, versions, and origin timestamps. Cap L1 TTL so it never exceeds L2's remaining validity budget; even then, source revisions/invalidations are still needed to bound staleness from DB commit.

**Tier conclusion:** Caffeine `refreshAfterWrite` is local; end-to-end freshness in distributed caches requires an L1/L2/source contract.

## 26. Impact on Heap, Eviction, and Cost

A successful refresh typically allocates a new value object. When many large entries refresh together:

- Allocation rate climbs, adding GC work.
- While loading runs, old copies, temporary buffers, and new copies can coexist in heap.
- Futures and queues hold references, increasing memory pressure.
- Caffeine `maximumSize` bounds entry count, not object graph bytes.
- An entry may be capacity-evicted right after refresh, wasting the load.

Example: 20,000 entries at an assumed 3 KiB footprint each:

\[
M_{\text{L1,rough}} =
20,000 \times 3\ \text{KiB}
\approx 58.6\ \text{MiB}
\]

This is a simple estimate, excluding Caffeine metadata, object graphs, temporary allocations, heap layout, and allocator overhead.

Across 15 replicas holding the same working set, total L1 memory approaches 879 MiB under this model, though actual footprints and overlap vary.

**Do not ramp refresh frequency endlessly to "keep the cache warm."** Measure source QPS, hit rate, memory, CPU, and latency gains.

## 27. Caffeine Stats: Use Properly and Do Not Over-Interpret

You can enable:

```java
LoadingCache<ProductKey, ProductSnapshot> cache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofMinutes(5))
        .expireAfterWrite(Duration.ofMinutes(15))
        .recordStats()
        .build(repository::loadSnapshot);

// Sample metrics readout:
var stats = cache.stats();
double hitRate = stats.hitRate();
long successLoads = stats.loadSuccessCount();
long failedLoads = stats.loadFailureCount();
long evictions = stats.evictionCount();
```

**Verify your Caffeine version's exact semantics** when distinguishing whether reloads count under initial loads vs. refreshes, and how async load durations are timed.

Add application-level instrumentation:

| Metric | Why needed |
| --- | --- |
| `cache_hits_total / misses_total` | Lookup efficiency across hot/cold keys |
| `cache_refresh_due_total` | Entries hitting refresh eligibility per app instrumentation |
| `cache_refresh_started_total` | Reloads actually started |
| `cache_refresh_success_total` | Reloads yielding valid published results |
| `cache_refresh_failure_total` | Source errors, timeouts, executor or deserialization failures |
| `cache_refresh_revision_rejected_total` | Stale snapshots blocked from overwriting newer ones |
| `cache_refresh_duration_seconds` | Refresh latency p50/p95/p99 |
| `cache_refresh_inflight` | Concurrent refresh tasks running |
| `cache_refresh_queue_wait_seconds` | Wait time for executor/permits |
| `cache_stale_served_total` | Requests actually serving stale data per trusted comparison |
| `cache_stale_age_seconds` | Lag from source commit to last stale response served |
| `cache_evictions_total` | Capacity-driven removals |
| `db_load_qps / pool_active` | Source load from refreshes and misses |
| `jvm_allocation / gc_pause` | Cost of creating snapshots and retaining objects |
| `api_latency_p95_p99` | End-user latency impact |

**Never replace DB freshness tracking with `recordStats()`.** Caffeine knows nothing about PostgreSQL commit timestamps or missed invalidations on sibling L1 caches.

## 28. Freshness SLOs and Latency SLOs Are Different Yardsticks

Two hypothetical requirements:

> **Latency SLO:** 99% of GET product detail requests complete under 40 ms on the published workload.

> **Freshness SLO:** 99.9% of committed display-state changes become visible on all read paths within 10 seconds; when freshness cannot be verified, requests must bypass or fail per contract.

`refreshAfterWrite` helps the latency SLO by serving existing entries during reloads. It does not by itself guarantee a 10-second freshness SLO.

### Measuring Freshness Meaningfully

- Anchor start time at **source commit**, not `cache.put` time.
- Anchor end time when read paths **stop returning the old revision**, not merely when one worker reports refresh success.
- When comparing timestamps across hosts, handle clock skew; source revisions/generations are far more trustworthy than arbitrary client clocks.
- With Redis L2 + multiple Caffeine L1s, sample across instances rather than checking just one pod.
- Explicitly count fallbacks and stale serves so fast responses never mask wrong versions.

SLOs only have value when workload, key/tenant scope, deadlines, and failure semantics are defined.

## 29. Boundary Testing with a Fake Ticker

Tests using `Thread.sleep(5_000)` are slow and flaky. Caffeine accepts a test-controlled ticker to simulate elapsed time.

Simple expiry test harness:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Cache;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class ExpireBoundaryTest {
    @Test
    void expireAfterWriteAtBoundary() {
        AtomicLong time = new AtomicLong();

        Cache<String, String> cache = Caffeine.newBuilder()
            .ticker(time::get)
            .expireAfterWrite(Duration.ofSeconds(10))
            .build();

        cache.put("K", "revision-1");

        time.set(Duration.ofSeconds(9).toNanos());
        assertEquals("revision-1", cache.getIfPresent("K"));

        time.set(Duration.ofSeconds(10).toNanos());
        assertNull(cache.getIfPresent("K"));
    }
}
```

**What this test proves:** lookups stop returning the entry after the expire-after-write threshold in this simple scenario. It does not test refresh, async scheduling, or source consistency.

### Why Use a Monotonic Ticker?

In-JVM TTLs measure elapsed duration. A fake nanosecond ticker decouples tests from wall-clock timezones and real-time waits. Never manually offset `System.currentTimeMillis()` to drive a cache built around a monotonic ticker.

## 30. Testing Refresh: Control Async Execution Instead of Guessing Timing

A thorough test checks **two separate moments**:

1. Entry is refresh-eligible, loader has not finished yet—what does a request receive?
2. Refresh completes successfully—does the cache expose the new version?

Build a `CacheLoader` whose `asyncReload` returns a test-controlled `CompletableFuture`:

```java
import com.github.benmanes.caffeine.cache.CacheLoader;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicLong;

record Snapshot(long revision) {}

AtomicLong nowNanos = new AtomicLong();
CompletableFuture<Snapshot> delayed = new CompletableFuture<>();

CacheLoader<String, Snapshot> loader = new CacheLoader<>() {
    @Override
    public Snapshot load(String key) {
        return new Snapshot(1);
    }

    @Override
    public CompletableFuture<Snapshot> asyncReload(
            String key, Snapshot oldValue, Executor executor) {
        return delayed;
    }
};

LoadingCache<String, Snapshot> cache = Caffeine.newBuilder()
    .ticker(nowNanos::get)
    .executor(Runnable::run) // deterministic scheduling in test example
    .refreshAfterWrite(Duration.ofSeconds(5))
    .expireAfterWrite(Duration.ofSeconds(20))
    .build(loader);

// t=0: cold load
assert cache.get("K").revision() == 1;

// Advance entry to refresh eligibility.
nowNanos.set(Duration.ofSeconds(5).toNanos());

// Triggers reload; while future is pending,
// still receives current snapshot per refresh semantics.
assert cache.get("K").revision() == 1;

// Complete the refresh.
delayed.complete(new Snapshot(2));

// Once cache processes completion, subsequent requests
// observe the newer revision per provider semantics.
```

This is an **illustrative test skeleton**: real production tests should use JUnit assertions, manage completion callbacks, and wait deterministically on futures/signals rather than assuming every async callback executes inline across all versions.

### Tests Must Also Cover Refresh Failures

- Future completes exceptionally.
- Loader returns a lower-revision snapshot.
- Entry expires while reload is in flight.
- Writer invalidates/puts a newer version mid-reload.
- Two callers call `get` on the same key while refresh is pending.
- Executor rejects tasks under saturation.
- Entry gets capacity-evicted between steps.
- Source read replica lags behind DB commit.
- No `GET` arrives past the refresh threshold: verify no background reload is assumed automatically.

**Do not only test that the cache API runs; assert invariants like "never serve a revision below the permitted floor".**

## 31. Testing Concurrency for Single Keys and Many Keys

Two burst patterns:

### A. Single Hot Key

```text
100 HTTP threads -> get(K) at refresh eligibility
                -> callers share refresh of K
                -> source loads for K coalesce per provider semantics
```

Goal: actual loads are far fewer than requests; 100 requests must not spawn 100 background refreshes.

### B. Many Independent Keys

```text
1000 HTTP threads -> get(K1), get(K2), ..., get(K1000)
                  -> 1000 distinct keys become eligible
                  -> need overall work-level load budget
```

Goal: the DB/upstream does not receive 1,000 concurrent loads if its budget is only 200.

**Test both.** Proving "100 same-key requests trigger 1 load" does not prove the system prevents cache avalanches when many keys hit their refresh threshold together.

### Reliable Testing Practices

- Use `CountDownLatch`/barriers for concurrency.
- Use fake tickers for cache age.
- Use bounded executors and count accepted jobs.
- Have fake repositories hold work pending via futures/latches.
- Assert zero permit leaks and bounded queue depths.
- Record load counts, latencies, and final revisions.

## 32. Under Spring Cache, Does refreshAfterWrite Work Automatically?

Consider a service:

```java
@Cacheable(
    cacheNames = "product-details",
    key = "#tenantId + ':' + #productId"
)
public ProductSnapshot getProduct(
        String tenantId, String productId) {
    return repository.load(tenantId, productId);
}
```

**`@Cacheable` alone does not guarantee `refreshAfterWrite` is wired.** Real behavior depends on your `CacheManager` and cache provider.

Checklist:

1. Is `CaffeineCacheManager` or a custom `CaffeineCache` actually active?
2. Is the underlying cache a **loading cache with a loader**, or a manual cache that only runs the method on misses?
3. Does the Caffeine builder specify `refreshAfterWrite` and policy-compliant expiry?
4. How does the loader receive keys normalized for tenant/locale/version?
5. When refresh triggers, does it invoke the `@Cacheable` method or a different configured loader?
6. Do cache names and key formats align with `@CacheEvict`/refresh calls?
7. Under `sync=true`, within what scope does the provider synchronize misses?
8. Does self-invocation bypass the Spring proxy, changing actual source call counts?

Spring Cache primarily abstracts lookup/put/evict; it **does not imply** every advanced Caffeine policy works automatically across all cache managers.

### Integration Tip

To genuinely use `refreshAfterWrite`, either inject an explicit **Caffeine `LoadingCache`** into the read service or configure a provider adapter registering loading caches with a `CacheLoader`. With multiple cache names, match each loader to its key schema rather than forcing a schema-blind loader onto every cache.

**Never treat key renaming or annotations as proof of architectural safety.** Verify via integration tests checking refresh thresholds, source call counters, and failed-reload behavior.

## 33. Hands-On Scenario: Product Catalog with Bounded Freshness

Suppose:

- 8 Spring Boot replicas, each with its own Caffeine L1.
- Shared Redis L2, PostgreSQL source.
- 20,000 product keys per L1, with 2,000 hot keys taking 85% of reads.
- L1 refresh threshold 3 minutes, expire-after-write 10 minutes.
- Redis TTL 6 minutes.
- Source load averages 180 ms, p99 800 ms.
- DB has a budget of only **150 refresh/miss loads/s** atop normal transactional traffic.
- Product name updates may lag at most 30 seconds before UI displays the update.
- After a user edits a product, their very next GET must see at least the committed revision.

### Preliminary Design

**L1:** `LoadingCache` with `refreshAfterWrite(3m)`, `expireAfterWrite(10m)`, `maximumSize`/weight, and a bounded executor. Values immutable with revisions.

**L2:** L1's loader can read Redis; never assume Redis is always fresh or has long TTL left. Propagate remaining TTL/deadlines or acceptance conditions so stale payload ages do not reset endlessly.

**Source updates:** DB write commits new revision; emit reliable invalidation/version events to L2 and all L1s. Never rely on a 3-minute refresh to meet a 30-second SLO.

**Read-your-writes:** PUT responses return the min revision; GET checks revisions in L1/L2 and bypasses/reads an authoritative source if unmet.

**Load budget:** keep global QPS under 150/s with headroom, per-pod caps, per-tenant quotas, bounded timeouts/retries, and overload responses.

**Measure:** L1 hits before/after refresh, source load counts, CPU/GC, p95/p99, stale serves, revision mismatches, and refresh backlogs.

## 34. Calculation and Design Exercise

Using Section 33's scenario, answer:

1. Why does `refreshAfterWrite(3m)` not prove the UI sees DB updates within 30 seconds?
2. If no GET arrives for a key for 4 minutes, is the entry guaranteed to have refreshed?
3. If an entry was written at `t=0`, nobody reads it, and a request arrives at `t=11m`, what read path executes?
4. If a refresh triggers at `t=3m` and finishes at `t=3m+500ms`, how does expire-after-write behave after the new snapshot is stored?
5. If the source times out from minute 3 to minute 12, can stale data be served indefinitely? What decides?
6. If 8 replicas each run 100 concurrent refresh tasks, what is total concurrency? Why can that endanger the DB budget?
7. If Caffeine refreshes from Redis L2 when L2 has 2 seconds of TTL left and L1 grants 10 full minutes, what is the risk?
8. If a writer commits rev22 while a refresh worker already loaded rev21 and finishes late, how do you protect the cache?
9. If `@Cacheable` is on a method while `CacheManager` creates a manual cache without a loader, will annotations automatically run `refreshAfterWrite` properly?
10. Pick the five most important metrics and three most important tests to prove both performance **and** correctness.

### Suggested Answers

**1. Source freshness:** refresh threshold measures cache age; it has no awareness of DB commits and readers can get stale values awaiting requests/reloads. Needs invalidation/min revision or authoritative reads.

**2. No GETs:** no. The entry only became refresh-eligible; no reload may have started.

**3. Post-expiry:** the entry likely expired, so the minute-11 read follows cold/miss loading or fallback; there is no valid stale copy for stale-while-refresh under standard expiry.

**4. New write clock:** once reload succeeds and publishes the new snapshot, the write-age timer resets from that update rather than staying pinned to `t=0`.

**5. Prolonged source errors:** serve stale only while permitted by expiration and freshness contracts. Never reset stale TTLs on failed refreshes. For critical data, hit source or fail if freshness is unverifiable.

**6. Total concurrency:** 8 × 100 = **800 tasks**, which can overwhelm DB capacity—even though 150 loads/s is a QPS rate rather than concurrency directly. Sizing concurrency properly requires source latency and headroom (e.g., Little's Law for in-flight loads), never equating 150/s with 150 concurrent tasks.

**7. Multi-tier leak:** without propagating remaining TTL/source revision, L1 keeps serving stale Redis payloads long after Redis expires.

**8. Race:** version/generation fencing and conditional publishing across all load paths (including empty slots), plus min-revision checks on read-your-writes paths.

**9. Spring integration:** no. You need an actual loading cache or a `CacheManager`/adapter genuinely supporting refresh, verified across beans, proxies, and providers.

**10. Metrics/tests:** refresh attempts/success/fail, DB QPS, API p99, stale-served age, revision rejects; test fake ticker before/after threshold, failing source near expiry, and rev22 update racing rev21 refresh.

## 35. Runbook When refreshAfterWrite Causes High Load or Stale Data

When p99 spikes, DB QPS rises, or users report stale pre-update data:

1. **Verify config:** Is `refreshAfterWrite` actually active on a running `LoadingCache`? What TTLs apply?
2. **Isolate path:** Are requests hitting stale entries, blocking on miss loads, or triggering refreshes?
3. **Check traffic/age:** Did many hot keys hit threshold together after warmup, deploy, or bulk invalidation?
4. **Check executors:** Active threads, queue depth, task rejections, starvation, and wait times.
5. **Check sources:** DB/Redis timeouts, read replica lag, QPS, connection pools, circuit breakers.
6. **Check source revisions:** Are refreshes loading and publishing versions older than primary?
7. **Check invalidation:** Are commit events reaching all JVMs, with retries/outbox/resync?
8. **Check multi-tier TTLs:** Is Caffeine resetting full TTL from nearly expired Redis values?
9. **Check heap:** Are large-object refreshes spiking allocations/GC and evictions?
10. **Shave peaks:** Throttle loads, stagger hot-key refreshes, pause unnecessary proactive jobs, keep read paths safe.
11. **Do not blindly raise TTL:** improves hit rate while worsening staleness.
12. **Add race tests:** use tickers, controlled futures, and fault injection to reproduce the exact bug.

**Never blindly wipe the whole cache** to "fix staleness": `invalidateAll` across replicas triggers an avalanche that crushes an already struggling source. If broad clearing is unavoidable for correctness, plan warmup, backpressure, and fallbacks.

## 36. Common Anti-Patterns

| Anti-pattern | Why wrong or risky | Alternative |
| --- | --- | --- |
| "`refreshAfterWrite` = 5-min cron" | Cold keys do not reload automatically at threshold | Understand access-triggered refresh; dedicated job if needed |
| Refresh only, no staleness bound | Failed refreshes let stale data serve indefinitely | Expiry + source revision/freshness policy |
| `T_r >= T_e` expecting background refresh to avoid misses | Entry can expire before refresh window opens | Choose meaningful thresholds and test |
| Using `expireAfterAccess` as refresh | Reads reset idle timer without hitting DB | Use refresh-after-write with a loader |
| Refreshing every key on every JVM via identical cron | N× duplicate loads and DB storms | Coordinator/sharding + QPS budget |
| Unbounded executor | Unbounded backlogs, threads, and memory | Bounded executor/queues and timeouts |
| Applying caller timeout directly on shared Future | One request breaks shared Future for others | Dependent caller view with separate lifecycle |
| Overwriting values without comparing revisions | Slow reload regresses newer data | Version/generation fencing |
| Assuming Caffeine thread-safe = DB consistent | Cache knows nothing about DB transactions | Invalidation/versioning/read validation |
| Caching source errors as `NOT_FOUND` | Transient errors turn into bogus 404s | Distinct error types; verified negative caching only |
| Resetting full TTL when refreshing L1 from Redis | Extends stale data age across tiers | Remaining TTL/deadline + source revision |
| Using only Caffeine stats to track freshness | Stats do not know DB commit times | Instrument revision mismatches and served staleness |
| Adding `@Cacheable` assuming refresh works automatically | Provider may be manual cache | Verify `LoadingCache`/`CacheLoader` and integration |
| Using `Thread.sleep` in time-based tests | Slow, flaky tests | Fake `Ticker` and controlled loaders |
| Raising TTL to cut DB load regardless of business rules | Masks misses while widening staleness | Load budgeting + proper freshness contract |

## 37. Refresh and Expiry Acceptance Checklist

- [ ] Understood refresh threshold is not an automatic background schedule for all keys.
- [ ] `LoadingCache`/`AsyncLoadingCache` and real loader are wired for refresh policies.
- [ ] `T_r < T_e` when a stale-while-refresh window before expiry is desired.
- [ ] Defined request behavior before/after refresh threshold and expiry.
- [ ] Not confusing `expireAfterAccess` with reloading fresh data from the source.
- [ ] Cold entries are not refreshed wastefully unless a dedicated scheduler is intended.
- [ ] Loader/refresh executor has bounded concurrency/queues and timeouts.
- [ ] One hot key does not trigger duplicate loads per tested provider semantics.
- [ ] Many keys hitting refresh eligibility do not exceed the global DB QPS budget.
- [ ] Retry/backoff/jitter and circuit breakers exist for slow or failing sources.
- [ ] TTL of stale values is never renewed when refresh fails.
- [ ] Snapshots and cache keys are immutable, including tenant/locale/schema.
- [ ] Every populate path enforces revision/generation guards where needed.
- [ ] Race tests cover refresh, invalidation, writer commits, and read replica lag.
- [ ] Policies cover `NOT_FOUND`, `CREATE`, `DELETE`, and negative caching.
- [ ] Caffeine L1 and Redis L2 never extend old values past contracted age.
- [ ] Invalidation/events and read-your-writes exist separately without relying on refresh.
- [ ] Spring `CacheManager`/provider, annotations, proxies, and cache names tested.
- [ ] Metrics track refresh attempted/success/failure, queues, source QPS, hits/misses.
- [ ] Metrics track stale-served/revision mismatch, p95/p99 latency, and heap/GC.
- [ ] Time tests use fake tickers; async tests use controlled futures/latches.
- [ ] Runbooks exist for refresh storms, source timeouts, stale events, and eviction storms.

## Conclusion

**`refreshAfterWrite` lets Caffeine reload an actively used entry without forcing requests to wait on the source as a cache miss would.** An eligible entry does not reload until triggered per loading-cache semantics; meanwhile, `expireAfterWrite` defines an independent boundary where entries cease to be valid cache hits, and `expireAfterAccess` relates purely to idle time.

Pairing refresh and expiry properly reduces hot-key latency, yet **does not guarantee freshness after DB commits, does not throttle multi-key refresh load, and does not synchronize across JVMs**. In DATA_CACHING, a safe design adds immutable snapshots, source revisions/generations, invalidations, bounded executors/QPS, coherent multi-tier TTLs, and end-to-end staleness/latency observability. That achieves lower source load and fast caches while protecting correctness, freshness, and capacity.
