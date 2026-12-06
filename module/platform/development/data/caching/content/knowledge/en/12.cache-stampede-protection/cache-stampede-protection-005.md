# Combining Single-Flight with Concurrent Source Load Limits

## 1. Why One Stampede Protection Mechanism Is Still Not Enough

On a cache miss, the application must read from a database, call an external API, or perform an expensive computation. If multiple concurrent requests need the same key missing from the cache, they can all rush the data source together. This is a form of **cache stampede** (*thundering herd*) that drives up latency, exhausts connections, and cascades errors.

**Single-flight** (*request coalescing*) reduces duplicate loads for the **same key**: requests share a single in-flight loading job. However, when thousands of **different keys** miss at once, thousands of separate load tasks can still exist. Therefore, single-flight should be paired with **bounded concurrent loading** and admission/rejection policies under overload.

This lesson belongs to the **Stampede Protection** chapter of the **DATA_CACHING** module: designing caches to reduce latency and source load while controlling correctness, freshness, and capacity. The focus is combining **request coalescing**, **concurrency limits**, **deadlines**, **backpressure**, and **safe recovery**. Examples use Caffeine, Redis, and Spring Cache.

After this lesson, you should be able to:

1. Distinguish the roles of single-flight, semaphores, bounded executors, and rate limiting.
2. Design a cache-miss path that coalesces same-key requests **before** acquiring a source-loading slot.
3. Correctly handle waiter timeouts, loader timeouts, load failures, and `inFlight` state cleanup.
4. Recognize that JVM-local limits differ from aggregate limits across multiple replicas, and understand the role and limits of distributed locks.
5. Measure effectiveness via actual source load, tail latency, active loaders, coalescing ratio, and rejected requests.

## 2. Two Dimensions of Protection: Same Key and Distinct Keys

Suppose an API receives 1,000 requests nearly simultaneously.

**Scenario A:** 800 requests ask for `product:SKU-42`, and the remaining 200 requests ask for 200 different keys.

- If every request loads on miss, up to 1,000 source queries can occur.
- If single-flight operates on one registry and all 800 requests join a single flight for `SKU-42`, that group needs only **one** loader. Still, the other 200 keys can spawn **200 loaders**.
- If a cap of **20 concurrent executing loaders** is added, at most 20 loaders within that limit may hit the source at once. Excess requests must wait in a bounded queue, use a fallback, or be rejected per policy.

**Scenario B:** 1,000 requests ask for 1,000 distinct keys.

Single-flight **has no duplicate requests to coalesce**, so it barely reduces task counts. The concurrency limiter becomes the primary shield against opening too many source connections.

**Scenario C:** 1,000 requests ask for `SKU-42` while only 20 slots exist.

When coalescing works properly, **one flight occupies one load slot**, not 1,000 waiters consuming 1,000 slots. If the program forces every waiter to acquire a slot before checking `inFlight`, it may reject 980 requests even though they only needed to wait on a single loader.

| Mechanism | What Does It Directly Limit? | What Does It Not Solve Alone? |
| --- | --- | --- |
| **Single-flight** | **Duplicate** loads for the same key within a scope | Many distinct keys missing concurrently |
| **Semaphore / max in-flight loads** | Concurrently executing loaders | Request rate over time or data correctness |
| **Bounded executor / queue** | Workers and queued tasks | Coalescing same-key requests without a registry |
| **Rate limiting** | Starts allowed over a time window | Concurrent active operations when runtimes vary |
| **Circuit breaker** | Calls to a failing source | Flight lifecycles and cache TTLs |
| **TTL / refresh / invalidation** | Age and validity of cached entries | Loader runtime or total source load |

Operational metrics must answer two independent questions: **"How many requests were coalesced?"** and **"How much real work is hitting the database/API?"**

## 3. Combined Architectural Model

A reference flow:

```mermaid
flowchart TD
    A["Request needs data K"] --> B{"Valid cache hit?"}
    B -->|Yes| H["Return cache hit"]
    B -->|No| C{"K already in inFlight?"}
    C -->|Yes| W["Join active future; wait under own deadline"]
    C -->|No| D["Register unique owner for K"]
    D --> E{"Valid loader slot and queue available?"}
    E -->|No| O["Complete flight with overload/fallback"]
    E -->|Yes| F["Execute source load with timeout"]
    F --> G{"Result still valid and safe to publish?"}
    G -->|Yes| P["Controlled cache put; complete flight"]
    G -->|No| Q["Discard stale result or return appropriate error"]
    O --> X["Clean inFlight entry if still owner"]
    P --> X
    Q --> X
    W --> R["Return result or individual timeout"]
    X --> R
```

This diagram illustrates **logical steps**, not a single mandatory locking order for every implementation. Each load ties to a canonical key, a flight identity, and a time budget. Protect the **check-absent → register-owner** transition so two requests cannot both become owners.

### 3.1. Distinguishing Owner, Flight, and Waiter

- **Owner:** the caller that initiates the loader for a key and is responsible for releasing resources.
- **Flight:** the object representing the load's outcome, typically a `Future`/`CompletableFuture`.
- **Waiter:** a request awaiting the flight. Each waiter has its own deadline and may leave before the loader finishes.
- **Registry:** the `inFlight[cacheKey] → flight` map, scoped to one instance or one coordinator.

In local caches, the registry is usually a `ConcurrentHashMap`. Across multiple machines, separate registries **do not know about each other** unless an external coordination layer exists.

### 3.2. The Coalescing Key Must Represent the Exact Data

Do not coalesce all requests by `productId` alone if output also depends on:

- Tenant, access permissions, account tier, or region;
- Language, currency, filters, page size;
- Schema version, generation, or snapshot;
- User-specific display rules.

For instance, `product:SKU-42:locale=vi-VN:tenant=A` and `product:SKU-42:locale=en-US:tenant=B` do not necessarily hold identical content. **Single-flight must use the exact same key differentiation rules as the cache itself**; a wrong key can leak or return wrong data, not just hurt performance.

## 4. Admission: Coalesce First, Acquire Slot Second

A conceptual algorithm:

```text
get(K, requestDeadline):
    if cache contains a valid entry:
        return HIT

    if inFlight contains a valid flight for K:
        return awaitWithOwnDeadline(existingFlight, requestDeadline)

    candidate = newFlight(K)
    winner = putIfAbsent(inFlight, K, candidate)
    if winner exists:
        return awaitWithOwnDeadline(winner, requestDeadline)

    // Only the owner passes through admission control
    if cannotAcquireLoaderCapacityWithinBound():
        finish(candidate, OVERLOADED)
        remove(inFlight, K, candidate)
        return OVERLOADED

    launchBoundedSourceLoad(candidate)
    onCompletionOrDeadline(candidate):
        if successful and version/generation permits:
            publishCacheResultWithRequiredAtomicity()
        completeSharedFlightOnce()
        remove(inFlight, K, candidate)
        releaseLoaderCapacityOnlyWhenWorkActuallyExits()

    return awaitWithOwnDeadline(candidate, requestDeadline)
```

Key principles:

1. **Check the cache first:** cache hits never consume source-loading slots.
2. **Coalesce by key:** waiters joining an active flight do not acquire separate slots.
3. **Register owner atomically:** only one candidate enters the registry.
4. **Bounded admission:** when full, fail with overload or use a bounded queue; avoid accumulating unbounded threads.
5. **Cleanup compares flight identity:** stale callbacks must never delete a newer flight.
6. **Real source needs timeouts:** logical flight timeouts do not mean the underlying query stopped.
7. **Publish checks correctness:** a loader finishing late after invalidation must never overwrite newer data.

This is design pseudocode, not runnable API syntax. In real implementations, callback registration, permit acquisition, future completion, and registry removal must be synchronized to avoid races.

## 5. Numerical Example: Why Does Capping Loaders Work?

Suppose the data source takes an average of **100 ms per load**, and we dedicate at most **20 concurrent loaders** to the cache layer.

```text
Concurrent loader cap: C = 20
Average source time:   L = 0.1 s

Ideal throughput estimate via Little's law:
  throughput ≈ C / L = 20 / 0.1 = 200 loads/second
```

This is **only an estimate** in steady state, assuming the source does not slow down under overload and ignoring queue waits/retries. If load time degrades to 500 ms under pressure, capacity drops to roughly `20 / 0.5 = 40` loads/second. If 1,000 distinct new keys miss every second with no hits or coalescing, the system **cannot** solve that merely by letting everything wait in RAM. It must reject excess work, apply backpressure, shed demand, or scale source capacity.

Note that **20 loaders** is not a cap of **20 HTTP requests**. One flight can serve hundreds of waiters, so waiting requests can far exceed 20. Waiters and queues must have separate bounds and deadlines.

### Concurrency Limit vs. Rate Limit

Concurrency limits control how many tasks **are running right now**. Rate limits control how many tasks **start over a time interval**. If loaders are fast, 20 slots can still start thousands of calls/second; if a source enforces a `100 requests/s` quota, an additional **rate limiter** is needed. Conversely, a `100 requests/s` rate limiter does not prevent 100 requests taking 30 seconds each from accumulating thousands of active tasks. Many systems need **both**.

## 6. Java: Local Single-Flight with a Source-Bounding Semaphore

The Java snippet below illustrates coordination **within a single JVM**. It returns an isolated future per waiter; same-key requests share the underlying source-loading future. Only the key owner attempts to acquire a permit.

```java
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.function.Function;

final class BoundedSingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
        new ConcurrentHashMap<>();
    private final Semaphore sourceSlots;
    private final Executor boundedExecutor;
    private final Function<K, V> sourceLoader;

    BoundedSingleFlight(int maxConcurrentLoads,
                        Executor boundedExecutor,
                        Function<K, V> sourceLoader) {
        this.sourceSlots = new Semaphore(maxConcurrentLoads);
        this.boundedExecutor = boundedExecutor;
        this.sourceLoader = sourceLoader;
    }

    CompletableFuture<V> load(K key, Duration waiterTimeout) {
        CompletableFuture<V> shared = inFlight.get(key);

        if (shared == null) {
            CompletableFuture<V> candidate = new CompletableFuture<>();
            CompletableFuture<V> existing = inFlight.putIfAbsent(key, candidate);

            if (existing != null) {
                shared = existing;
            } else {
                shared = candidate; // Only this branch becomes owner.

                // Attach cleanup AFTER candidate is in the map.
                candidate.whenComplete((v, error) ->
                    inFlight.remove(key, candidate));

                if (!sourceSlots.tryAcquire()) {
                    candidate.completeExceptionally(
                        new RejectedExecutionException("Source load capacity full"));
                } else {
                    try {
                        boundedExecutor.execute(() -> {
                            try {
                                V loaded = sourceLoader.apply(key);
                                candidate.complete(loaded);
                            } catch (Throwable failure) {
                                candidate.completeExceptionally(failure);
                            } finally {
                                // Only the actually executing owner releases the permit.
                                sourceSlots.release();
                            }
                        });
                    } catch (RuntimeException submitFailure) {
                        // No loader ran: release permit and fail the flight.
                        sourceSlots.release();
                        candidate.completeExceptionally(submitFailure);
                    }
                }
            }
        }

        // Create a per-waiter future: a waiter timeout will not cancel shared.
        CompletableFuture<V> waiterView =
            shared.thenApply(Function.identity());
        return waiterView.orTimeout(
            waiterTimeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
```

**Design points in this example:**

- `putIfAbsent` elects a single per-key owner within the map instead of making every request contend for permits.
- `tryAcquire` is **non-blocking** admission: when slots are full, the flight fails with overload; callers wishing to wait for slots must use a queue or `tryAcquire(timeout)` with **explicit bounds**.
- `whenComplete` cleans `inFlight` on success, failure, and rejection. `remove(key, candidate)` removes the entry only if it has not been replaced by a newer flight.
- `thenApply` creates an isolated waiter future. Attaching `orTimeout` to `waiterView` does not alter `shared`, so one waiter hitting its deadline does not break shared work for others.
- The permit is released in the executing loader's `finally` block; it is never released merely because a waiter timed out.

**Omissions kept intentional in this example:**

1. `sourceLoader.apply` needs real database/HTTP driver timeouts. If it hangs forever, the permit remains held and `shared` never finishes; add controlled owner deadlines/abort policies.
2. The executor **must be configured with bounded** workers and queues. An unbounded-queue executor can still retain queued tasks even if a semaphore caps owners.
3. The example omits cache reads/writes. In cache-aside, check the cache before calling `load` and only publish when version/generation remains valid. Synchronize publish with invalidation as required.
4. No retry/backoff, loader cancellation, eviction metadata, or tenant quotas are included; add those per requirements.
5. A local map **does not** coalesce loads across multiple JVMs. Permit counts here apply solely to the containing JVM.
6. For zero or negative `waiterTimeout`, validate/normalize per API contract; for huge timeouts, guard against overflow on unit conversion.

This example focuses on **separating the two control dimensions**. Do not treat it as production-ready without adding and testing deadlines, cache validity, resource cleanup, and observability.

### A Subtle Cleanup Bug: Flight Completing Before Registration

Never start the loader inside a `computeIfAbsent` creator function while attaching cleanup assuming the entry is already in the map. If the loader completes extremely fast **before the mapping is inserted into the map**, the cleanup callback may execute while no entry exists yet, leaving a completed future stuck in the map. Using `putIfAbsent` before attaching callbacks and starting the loader avoids that race.

Likewise, never call `inFlight.remove(key)` inside an old callback. If flight F1 timed out and a new flight F2 replaced F1, F1's late callback must not delete F2.

## 7. Bounded Executors and Queues: Never Turn Overload into Infinite Waiting

A `ThreadPoolExecutor` with fixed workers yet an unbounded queue can still hold tens of thousands of pending tasks:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor loaderExecutor = new ThreadPoolExecutor(
    20, 20,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(40),
    new ThreadPoolExecutor.AbortPolicy()
);
```

In this illustrative configuration, up to 20 workers run and the executor queue holds 40 pending tasks. `AbortPolicy` rejects excess submissions. However, **do not assume** using the same number `20` for both semaphore and executor always creates a useful queue: if owners hold permits **before** submitting, at most 20 owners hold permits, so the 40-slot queue sits unused in that flow. That is fine for **early rejection**, but not if you intended a slot-waiting queue.

If you want a bounded load queue, use a dedicated **scheduler/admission queue**:

```text
maxRunningLoads = 20
maxQueuedDistinctFlights = 40

onNewFlight:
    if running < 20:
        start loader
    else if queued < 40 and request has remaining budget:
        enqueue flight (no source connection opened yet)
    else:
        reject / serve acceptable stale fallback

when loader exits:
    release running slot
    promote next valid queued flight
```

A dedicated queue must evict timed-out/cancelled flights, avoid running tasks with zero remaining waiters, and skip flights already invalidated or superseded. Also, **queue wait time counts against the total deadline**: a request that waited 250 ms in the queue must not receive a fresh full 300 ms budget at the source step.

### Choosing Queue Size

| Queue Too Long | Queue Too Short |
| --- | --- |
| Increases memory, latency, and requests expiring before starting | May reject requests during brief transient source spikes |
| Masks real capacity shortages | Forces client backoff or fallback earlier |
| Risks retry bursts when many waiters time out together | Requires clear prioritization and overload UX |

There is no universal size. Choose based on **latency budget**, p95/p99 load times, source throughput, and peak demand, then validate via testing.

## 8. Deadlines, Cancellation, and Flight Lifecycle

Every waiter has its own deadline:

```text
remainingWait = requestDeadline - monotonicNow()
if remainingWait <= 0:
    return TIMEOUT
await ownViewOfSharedFlight for min(remainingWait, waitStageLimit)
```

A waiter timing out **must not** call `cancel()` on the shared source future if other requests are still waiting. The source load task needs its own **owner deadline** and client/driver timeouts; completing a `CompletableFuture` with a timeout error does not guarantee the underlying thread/socket/JDBC query stopped.

### States Requiring Cleanup

```mermaid
stateDiagram-v2
    [*] --> REGISTERED: Owner registers flight
    REGISTERED --> QUEUED: Bounded wait for slot
    REGISTERED --> RUNNING: Slot acquired
    QUEUED --> RUNNING: Turn arrives and still valid
    QUEUED --> REJECTED: Past deadline or overloaded
    RUNNING --> SUCCEEDED: Source returns valid value
    RUNNING --> FAILED: Source error
    RUNNING --> TIMED_OUT: Exceeded owner deadline
    RUNNING --> CANCELLED: Explicit owner cancel
    SUCCEEDED --> CLEANED: Clean registry
    FAILED --> CLEANED: Clean registry
    REJECTED --> CLEANED: Clean registry
    TIMED_OUT --> CLEANED: Clean registry
    CANCELLED --> CLEANED: Clean registry
    CLEANED --> [*]
```

A flight may be marked `TIMED_OUT` and removed from the registry while the underlying source task **is still running**. If the system releases the permit immediately upon logical timeout and launches a new loader, active real connections can exceed limits. Release the permit only when the worker exits/the source is confirmed freed; also enforce connection limits at the source pool itself.

### What If the Last Waiter Leaves?

You can **let the loader finish** to warm the cache for upcoming requests, or **attempt cancellation** when nobody needs it anymore. Both involve trade-offs. With reference counting, arrivals of new waiters and departures of old waiters must be synchronized so a flight is not cancelled right after a new waiter attaches.

Never cache `TIMEOUT`, `REJECTED`, or `CANCELLED` outcomes as "object does not exist." **Negative caching** is valid only when the source confirms absence, with its own TTL policy.

## 9. Late Completion and the Risk of Overwriting Newer Data

Suppose flight `F1` loads product version 21 slowly; a Writer updates the source to version 22 and invalidates the cache. A new flight `F2` loads version 22, and then F1 finally finishes:

```mermaid
sequenceDiagram
    participant F1 as Loader F1
    participant DB as Database
    participant W as Writer
    participant C as Cache/Registry
    participant F2 as Loader F2
    F1->>DB: SELECT K (rev V21, slow)
    DB-->>F1: V21
    Note over F1: Paused before publish
    W->>DB: COMMIT V22
    W->>C: INVALIDATE K, bump generation
    F2->>DB: SELECT K
    DB-->>F2: V22
    F2->>C: PUT K = V22
    F1->>C: Late PUT K = V21
    Note over C: Must reject V21 or guarantee no version regression
```

**Single-flight only coalesces loaders; concurrency limits only cap parallel loaders. Neither guarantees data version correctness.**

When a late result arrives, verify:

1. Is the flight still a valid owner for this key/generation?
2. Does the result meet the minimum source version watermark?
3. Does the cache already hold a newer version?
4. Is check-and-put **atomic with invalidation** within the required protection scope?

A design can use a `generation(K)` bumped after invalidation or a monotonic database version. Checking in one command and writing the cache in another leaves a gap where invalidation can slip in (*time-of-check to time-of-use*). When strictness is needed, use atomic synchronization/compare-and-set across the same scope.

TTLs alone do not solve stale fills: a late old value can start a fresh TTL right after invalidation. Where stale fallbacks are used, enforce **business-aligned data age limits** and never bypass authorization or billing rules to preserve hit rates.

## 10. Caffeine: Per-Key Coalescing and External Load Limits

Caffeine is an in-JVM cache. `LoadingCache` or `AsyncLoadingCache` provides per-key loading coordination, yet total source call limits still require explicit design.

Illustrative example with a bounded executor:

```java
import com.github.benmanes.caffeine.cache.AsyncLoadingCache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor sourcePool = new ThreadPoolExecutor(
    12, 12, 0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(24),
    new ThreadPoolExecutor.AbortPolicy()
);

AsyncLoadingCache<String, ProductDto> productCache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .buildAsync((String sku, java.util.concurrent.Executor ignored) ->
            CompletableFuture.supplyAsync(
                () -> repository.fetchProductWithQueryTimeout(sku),
                sourcePool)
        );

CompletableFuture<ProductDto> shared = productCache.get("SKU-42");
```

`ProductDto`, `repository`, and `fetchProductWithQueryTimeout` are assumed to be application components; the code belongs inside an appropriate class/method with proper pool shutdown handling.

- Caffeine coordinates loads for the **same key within the same cache instance**; `sourcePool` caps actually executing tasks and queued Java loaders.
- This is **one option using a bounded executor**, not a claim that all requests entering the cache wait safely. When the pool rejects tasks, handle errors/retries appropriately and verify how your Caffeine version propagates loader failures.
- Set database/HTTP timeouts inside the loader. `expireAfterWrite` or `refreshAfterWrite` governs cached/refreshed entry lifecycles, not I/O duration by default.
- Never apply one waiter's deadline timeout/cancel directly onto the **shared future** returned by the cache if other waiters exist. Derive per-request dependent futures and verify behavior against the API version in use.
- If using `refreshAfterWrite`, refreshes generate background source load. Count refresh load within budgets rather than assuming only cache misses hit the database.

Caffeine does not synchronize loaders across replicas. If 8 pods each hold a Caffeine cache, each pod can run its own flight for `SKU-42`.

## 11. Spring Cache: `@Cacheable(sync = true)` Solves Only Part of the Problem

```java
@Cacheable(cacheNames = "products", key = "#sku", sync = true)
public ProductDto findProduct(String sku) {
    return repository.fetchProductWithQueryTimeout(sku);
}
```

`sync = true` requests/hints that the provider synchronize concurrent loads for the **same key** when supported. It is **not**:

- A semaphore capping all missing keys;
- A rate limiter for the database or downstream HTTP services;
- A default timeout for source tasks;
- A cluster-wide distributed lock across JVMs;
- A consistency guarantee against commits/invalidations;
- A general queuing/backpressure mechanism.

If the backend is in-JVM Caffeine, enforce execution limits inside the service/repository or source executor. If the backend is shared Redis, instances can still miss Redis simultaneously and invoke the Spring method concurrently; never assume `sync = true` creates cluster-wide distributed single-flight. Verify the `CacheManager` and provider contract in your actual configuration.

**Where to place the limiter:** if source calls come not only from cache misses but also from other APIs, a semaphore inside the **source access adapter** protects the resource better than placing a semaphore solely on `@Cacheable` methods. Still, avoid nested locking across call chains and avoid holding permits across steps that do not actually use the source.

## 12. Redis: Multi-Instance Coordination Takes More Than a Distributed Lock

When multiple application instances share Redis L2, local single-flight does not coalesce misses across pods. One option is a per-key **distributed lock**:

```redis
# Illustrative example: owner generates a unique token per lock attempt
SET lock:product:SKU-42 unique-token-123 NX PX 3000
```

Receiving `OK` grants a temporary lock so the instance can act as loader. Other instances should recheck the cache, wait within bounds using jittered backoff, and never poll Redis at unlimited frequency.

Releasing the lock requires **atomic** token checking and deletion:

```lua
-- KEYS[1] = lock key; ARGV[1] = owner token
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

**Critical caveats:**

1. Per-key locks reduce duplicate loads of `K` across instances, **without capping** total loaders across `K1..K10000`. Add source quotas at the desired scope.
2. Lock TTL expiration does not mean the old owner's work stopped. The old owner can finish late and overwrite newer data after another owner acquired the lock.
3. A random unlock token **is not a monotonically increasing fencing token**. When correctness requires it, enforce versions/fences at the write destination.
4. Coordination reliability depends on Redis deployment, failover, network partitions, and failure policies; never assume locking commands alone give strong database consistency.
5. Waiting for locks and loading data both need deadlines. If a lock owner fails, another request may retry after lease expiry while still respecting load caps.

### Cluster-Wide Limits Differ from Per-Pod Limits

If 8 pods each allow up to 20 loaders, total local concurrency can reach **160 source tasks** running concurrently, excluding other workloads. If the database handles only 60 concurrent queries, establish a **cluster-wide limit** or partition the budget across pods and services.

A simple option when pod count is stable is assigning conservative local quotas. With autoscaling or multiple services sharing a source, consider a distributed limiter with leases, deadlines, dead-worker recovery, and slot accounting—a harder problem than per-key locking. **Never implement cluster quotas with a Redis `INCR` counter while ignoring release on owner crash.** Define ownership lifetimes, identities, cleanup, failover drift, and Redis-unavailability handling.

## 13. Prioritization and Fairness When Many Keys Miss Together

A shared limiter can let one tenant or a "hot" key group consume all slots. When designing capacity:

- Classify workloads by business priority—for instance, critical transactional queries and reporting queries can have separate budgets.
- Set per-tenant/per-endpoint quotas when needed to prevent one customer from starving others.
- Consider fair queues, while avoiding stalling everything due to one slow task group.
- For keys with many waiters, prioritizing that flight can unblock many requests; avoid starving less popular keys.
- **Total** and **per-group** limits must stay consistent so sums never exceed real source capacity.

Never merge distinct values under one key just to increase coalescing. Key correctness and tenant isolation always outrank lowering loader counts.

## 14. What to Do Under Overload Instead of Spawning More Loaders

| Option | When Appropriate | Safety Condition |
| --- | --- | --- |
| **Join existing flight** | Same key and flight still valid | Waiter has own deadline, cannot break owner |
| **Wait in bounded queue** | Time budget remains and source will free soon | Queue bounded by size + wait time |
| **Serve bounded stale** | Business permits limited staleness | Know data age; never bypass permissions/billing |
| **Return overload/timeout error** | Insufficient slots or deadline expired | Clients use jittered backoff, no immediate mass retry |
| **Degraded fallback** | Minimal data or safe default is acceptable | Fallback produces no misleading transactional info |
| **Quota-bounded prewarm** | Predictable hot keys after deploy/invalidation | Must share budget with live traffic |
| **Circuit breaker** | Source repeatedly slow/failing | Bounded half-open/probes; no recovery flood |

Avoid **mass cache bypass** when slots run out: if every rejected request falls back straight to the database, cache-path limits are neutralized in load terms. All paths hitting the same source should pass through appropriate capacity policies.

TTL jitter, proactive refresh, or stale-while-revalidate can reduce simultaneous expirations, yet background refreshes must also **count against the loader budget**; otherwise, hiding latency from callers shifts the problem into a background source storm.

## 15. Measuring and Tuning Limits with Data

Metrics should separate **requests**, **flights**, **real loaders**, and **source calls**:

| Metric | Meaning |
| --- | --- |
| `cache_hit_rate` / `miss_rate` | Share of requests served from cache vs. needing loads |
| `singleflight_join_total` | Waiters joining an existing flight |
| `singleflight_owner_total` | New flights created per key |
| `source_load_started_total` | Actual jobs calling database/API |
| `source_load_inflight` / `max_observed` | Concurrent loaders and peak concurrency |
| `source_load_queue_depth` / `queue_wait_ms` | Queue waiting and pressure |
| `loader_admission_rejected_total` | Loaders rejected when capacity was exhausted |
| `waiter_timeout_total` / `loader_timeout_total` | Distinguishes caller deadlines from source timeouts |
| `loader_late_result_discarded_total` | Late results rejected at publish |
| `db_connections_active` / `source_qps` | Actual load borne by the source |
| p50/p95/p99 of `source_load_duration` and `api_latency` | Behavior under peak load, not just averages |
| `cache_stale_read_total` / `version_regression_total` | Is stale data served or version regressed? |

Metric names are **naming suggestions**, not built-in properties of Caffeine/Redis/Spring Cache. Avoid placing raw `cacheKey` values in metric labels: high cardinality overloads observability systems.

### Calculating the Coalescing Ratio Accurately

Example over a measurement window:

```text
cache misses             = 10,000 requests
single-flight new owners = 2,000 flights
single-flight joins      = 8,000 waiters
actual source calls      = 1,700 (some flights rejected or timed out before running)

Reference metrics:
  joins_per_new_flight  = 8,000 / 2,000 = 4
  source_calls_per_miss = 1,700 / 10,000 = 0.17
```

These are **hypothetical numbers**, not a benchmark. Do not call `83%` a "successful savings rate" merely from the gap between misses and source calls: some requests may have been **rejected** rather than served. To evaluate accurately, inspect **successful requests, timeouts, fallbacks, latency, value freshness**, and source load together.

### Tuning Limits via Load Testing

1. Test with a warm cache at normal operational hit rates.
2. Test cold-cache bursts on one hot key: verify one owner and multiple served waiters.
3. Test cold-cache bursts across many independent keys: verify `source_load_inflight` stays under the cap.
4. Scale up instance count: verify actual cluster-wide quotas, not just per-JVM behavior.
5. Slow the source gradually: check queue waits, timeouts, fallbacks, connection pools, and throughput.
6. Test source recovery after failures: ensure no retry herd.
7. Choose limits based on **p95/p99 latency**, connection utilization, errors, and source throughput—not just average CPU.

## 16. Reproducible Concurrency Testing

Use latches/barriers or controllable fake loaders instead of relying solely on `Thread.sleep`. Test cases:

### 16.1. Same Key: Only One Loader

```text
Start 100 concurrent requests for K.
Hold K's loader via a latch.

Assert:
  owners for K = 1;
  source loads for K = 1;
  remaining 99 requests join the same flight;
  permits acquired = 1.

Release latch.
Assert all waiters within deadline receive the same valid result.
```

### 16.2. Distinct Keys: Never Exceed the Cap

```text
Set maxConcurrentLoads = 5.
Send 100 concurrent requests for 100 different keys.
Each running loader waits on a latch.

Assert:
  at most 5 loaders execute concurrently;
  remaining requests are rejected or enter bounded queue per policy;
  100 source connections are never opened.
```

### 16.3. Waiter Timeout Does Not Cancel the Shared Flight

```text
A and B wait together on flight F1.
A times out at 100 ms; B has a 1-second deadline.
Loader finishes at 300 ms.

Assert:
  A returns timeout;
  B still receives the result;
  F1 is not cancelled just because A timed out;
  permit is released when the loader finishes.
```

### 16.4. Owner Fails or Stalls

```text
Loader K fails immediately, then a new loader for K is created.
Loader K2 blocks past the source deadline.

Assert:
  failed flight's inFlight[K] is not stuck forever;
  flight K2 transitions logically to timeout;
  attempt to abort real I/O and do not release permit before worker exits;
  retries do not spawn real loaders exceeding the limit.
```

### 16.5. Late Cleanup Does Not Delete a Newer Flight

```text
F1 for K finishes logically; registry drops F1.
A new request creates F2 for K.
F1's cleanup callback runs late.

Assert:
  inFlight[K] remains F2;
  no F3 is created because F1 accidentally removed F2.
```

### 16.6. Invalidation While a Loader Is Running

```text
F1 reads V21 and pauses before cache put.
Writer commits V22 and invalidates K.
F2 loads V22 and publishes.
F1 resumes and finishes late.

Assert:
  cache does not regress from V22 to V21;
  version/generation blocks the stale fill;
  late-result discarded metric increments.
```

### 16.7. Multi-Replica Load and Redis Locks

- Each pod has its own registry: verify whether multi-instance coordination is enabled or duplicate loads are accepted.
- Redis lock expires: old owner must neither delete the new owner's lock nor publish stale data where version protection is required.
- Cluster scales from 4 to 8 pods: total loaders must not unexpectedly exceed cluster budget.
- Redis or database failure: waiting flights have deadlines and cleanup paths; connections/locks are never held indefinitely.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Implementing single-flight alone | Thousands of loaders still run for distinct keys | Add concurrency limits and bounded queues |
| Acquiring semaphore before checking flight | Same key consumes multiple permits, needlessly rejecting waiters | Coalesce by key first; only owner requests slot |
| Unbounded queue | Backlog piles up; requests expire while loaders keep waiting | Bounded queues, backpressure, cancel expired work |
| Attaching request timeout to shared future | One waiter timing out fails all other waiters | Create isolated waiter futures |
| Releasing permit immediately on future timeout | Source loader still runs, exceeding real capacity | Release permit when worker/I/O actually exits |
| Cleanup callback calling `remove(key)` | Old flight accidentally deletes newer flight | Use `remove(key, expectedFlight)` |
| Using cache TTL as loader timeout | Source hangs even if entry was never loaded | Enforce I/O/driver timeouts and owner deadlines |
| Limiting only per pod | Scale-out pushes total DB load past budget | Set cluster-wide quotas or per-pod allocations |
| Redis lock without fencing | Old owner past lease can overwrite newer data | Enforce versions/fences at publish |
| Caching timeout errors as "not found" | Temporary source failure turns into wrong data | Negative cache only on confirmed absence |
| Running background refresh outside quotas | Background stampede when many items refresh | Count refreshes in the same source budget |
| Watching hit rate alone | Misses timeouts, overload, and poor p99 | Measure requesters, flights, loaders, and source load separately |

## 18. Self-Check Questions

**Q1.** One thousand concurrent requests read the same key. If single-flight creates only one loader, should the semaphore consume one thousand permits? Why or why not?

**Q2.** One thousand concurrent requests read one thousand distinct keys. Does single-flight prevent 1,000 loaders from being created? What mechanism is missing?

**Q3.** Request A times out while waiting on a flight alongside request B. Why is cancelling the shared future wrong? How should deadlines be managed?

**Q4.** A loader has logically timed out and been removed from the registry, yet the JDBC query is still running. What can happen if its semaphore permit is released immediately?

**Q5.** There are 8 pods, each allowing up to 20 loaders. How many loaders from this pod group can run concurrently? If the DB only handles 60, what should you do?

**Q6.** A Redis distributed lock lets only one owner hold the lock at a time. Why can two loaders still overlap when the lock expires? How do you stop the old owner from overwriting data?

**Q7.** Why shouldn't `@Cacheable(sync=true)` be treated as a cap on total DB queries?

**Q8.** Why is observing 10,000 misses and only 1,700 source calls insufficient to claim all requests were served successfully?

**Suggested answers:**

1. **No.** One coalesced flight uses one loader; waiters simply await the shared result.
2. **No.** Independent keys still get separate loaders; you need concurrency limits, bounded executors/queues, and overload policies.
3. Cancelling the shared future can fail B even though B still has remaining deadline. Give each waiter its own future/timeout, and give the owner a separate deadline.
4. The system launches additional loaders while old connections remain open, exceeding real resource limits.
5. Up to **160** under local configs (assuming all pods are active with identical limits). You need cluster quotas or conservative per-pod allocations to stay within DB capacity.
6. Owner A may still be running after lease expiry when B acquires a new lock; use token-checked unlocks and version/fencing to reject late writes.
7. The annotation only requests synchronized loading per key when supported by the provider; it does not cap distinct keys or source load across pods.
8. Some misses may have been rejected, timed out, or fallen back; you must measure success rates, errors, latency, and freshness.

**Conclusion:** Single-flight and concurrent source load limits address **two distinct dimensions** of cache stampedes: one reduces **per-key duplicate load**, while the other protects the **real capacity of the database/API**. Combining them correctly requires coalescing before slot acquisition, bounded queues, separate deadlines for waiters and loaders, cleanup that never removes newer flights, and version checks when publishing late results. This enables **DATA_CACHING** to cut source load without sacrificing stability, freshness, or correctness.
