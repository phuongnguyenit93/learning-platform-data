# Avoiding Unbounded Per-Key Locks and Tracking Tables

## Objectives

Applications often need to synchronize work per key: allowing only one thread to update an account at a time, coalescing requests loading the same cache entry, or tracking the state of running tasks. An obvious approach is creating a lock or record per key and storing it in a `ConcurrentHashMap`.

If keys have high cardinality or change continuously, that map can grow forever. If locks are deleted too early, two threads can use two different locks for the same key and break mutual exclusion. If never deleted, memory grows with every key ever seen. Request, tenant, session, subscription, or metric-label tracking tables can suffer the exact same issue.

Proper design must separate two goals:

- Temporary synchronization for work currently in progress.
- Retaining long-lived state or caches under an explicit bounding policy.

After this lesson, learners will be able to:

- Explain why a per-key lock map can grow unbounded.
- Identify race conditions when deleting lock entries.
- Choose among striped locks, reference-counted per-key locks, and single-flight.
- Manage ownership and lifecycles of lock entries.
- Bound caches/registries via maximum size, weight, TTL, and eviction.
- Distinguish authoritative data from temporary state tables.
- Avoid high-cardinality metrics and per-request tracking tables.
- Design safe cleanup, timeouts, and backpressure.
- Test concurrent access, eviction, and key churn.

Examples use Java concurrency APIs. Code snippets are illustrative skeletons; adjust exceptions, timeouts, and APIs for your JDK version and application contracts.

## 1. The Problem with Per-Key Lock Maps

A common implementation stores a lock per key:

~~~java
ConcurrentHashMap<String, ReentrantLock> locks =
    new ConcurrentHashMap<>();

ReentrantLock lock = locks.computeIfAbsent(
    accountId,
    ignored -> new ReentrantLock()
);

lock.lock();
try {
    updateAccount(accountId);
} finally {
    lock.unlock();
}
~~~

This pattern creates a lock for every key ever seen. If keys are account IDs from a small finite set, the map may stay stable. If keys are request IDs, arbitrary URLs, user inputs, or high-churn tenants, lock count can grow with total keys ever encountered.

For instance, a service processes 100,000 distinct requests per hour. If each request generates a new key and the lock map never removes entries, after a few days the map can hold millions of locks even though no active work uses them.

Even a small lock object carries overhead: object headers, map nodes, key references, bucket capacity, and `ReentrantLock` metadata. Total cost scales with key count.

## 2. Why Removing the Lock After Unlock Is Unsafe

An intuitive-looking fix:

~~~java
lock.lock();
try {
    updateAccount(accountId);
} finally {
    lock.unlock();
    locks.remove(accountId);
}
~~~

This code has a race condition:

1. Thread A obtains lock `L1` for key `K` and starts working.
2. Thread B obtains the same `L1` from the map and waits on the lock.
3. A unlocks `L1` and removes `K` from the map.
4. Thread C arrives, finds no `K`, and creates lock `L2`.
5. B proceeds under `L1` while C proceeds under `L2`.

Threads B and C can now update the same key concurrently. Removing the entry ignores that B already holds a reference to the lock and is waiting.

~~~text
Map[K] = L1
    |
    +-- Thread A owns L1
    +-- Thread B waits on L1
    |
Thread A unlocks and removes K
    |
Thread C creates Map[K] = L2
    |
Thread B enters L1  ||  Thread C enters L2
    |
Mutual exclusion is broken
~~~

Never delete a lock entry solely because the current thread just unlocked. You must be certain no thread still holds or waits on that entry.

## 3. Choose the Right Mechanism Before Creating Per-Key Locks

Not every per-key operation needs a dedicated lock object.

| Need | Typically suitable mechanism |
| --- | --- |
| Atomically update a map in one short step | `ConcurrentHashMap.compute`/`merge` |
| Tolerate cross-key blocking across some keys | Striped locks |
| Require exact per-key exclusive locking | Registry with reference counts/lifecycle |
| Coalesce concurrent requests loading one result | Single-flight with `CompletableFuture` |
| Limit number of running tasks | Semaphore or bounded executor |
| Store long-lived per-key data | Bounded cache or storage with retention |
| Synchronize across multiple JVMs | Database constraints, atomic operations, or distributed locks with fencing |

Choose the mechanism matching the invariant to protect. Locks only provide mutual exclusion within their scope; they do not inherently bound key count, request count, or retained data volume.

## 4. Striped Locks: Fixed Lock Count, Keys Mapped to Stripes

Striped locking uses a fixed-size array of locks. Each key maps to a stripe via hashing:

~~~java
public final class StripedLocks {
    private final ReentrantLock[] stripes;

    public StripedLocks(int stripeCount) {
        if (stripeCount <= 0) {
            throw new IllegalArgumentException("stripeCount must be positive");
        }
        this.stripes = new ReentrantLock[stripeCount];
        for (int i = 0; i < stripeCount; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    public ReentrantLock forKey(Object key) {
        Objects.requireNonNull(key, "key");
        int index = Math.floorMod(key.hashCode(), stripes.length);
        return stripes[index];
    }
}
~~~

Usage:

~~~java
ReentrantLock lock = stripedLocks.forKey(accountId);
lock.lock();
try {
    updateAccount(accountId);
} finally {
    lock.unlock();
}
~~~

The lock count is always fixed. Different keys may map to the same stripe and wait on each other, while the same stable key always maps to the same lock.

### Advantages

- Clearly bounded memory for the lock registry.
- No need to delete lock entries.
- No race from deleting a lock while another thread waits.
- Easy to reason about and operate.

### Trade-offs

- Hash collisions create contention between unrelated keys.
- Fewer stripes increase false contention.
- Too many stripes still increase memory without necessarily improving throughput.
- Keys must have stable `hashCode` throughout use.

Select `stripeCount` via benchmarking and expected concurrency. Do not default to one stripe per key.

## 5. Key Hashing Must Be Stable and Normalized

If a key changes its `hashCode` after being used, the same logical key can map to a different stripe or fail lookups in a map.

Avoid:

- Using mutable objects as keys.
- Using arrays lacking content-based `equals`/`hashCode`.
- Letting keys depend on time-varying fields.
- Using unnormalized URLs when multiple equivalent representations can appear.
- Using unbounded-length input strings.

Canonicalize keys at boundaries: trim or canonicalize per business rules, cap length, and validate character sets. Do not collapse two distinct business keys merely to reduce entries.

## 6. Exact Per-Key Locks Require Tracking User Counts

If distinct keys must execute concurrently without false contention, use a per-key registry. Entries must track how many callers hold a reference to the lock, including both holders and waiters.

Lifecycle rules:

1. Atomically increment the entry's user count before waiting on the lock.
2. Acquire the lock and run the critical section.
3. Unlock upon completion.
4. Atomically decrement the user count.
5. Delete the entry only when user count hits 0 and the map entry is still that exact object.

Example:

~~~java
final class LockEntry {
    final ReentrantLock lock = new ReentrantLock();
    // Read/written only inside ConcurrentHashMap.compute(key, ...).
    int users;
}

final class KeyedLockRegistry<K> {
    private final ConcurrentHashMap<K, LockEntry> entries =
        new ConcurrentHashMap<>();

    <T> T withLock(K key, Callable<T> action) throws Exception {
        LockEntry entry = entries.compute(key, (ignored, current) -> {
            LockEntry selected =
                current == null ? new LockEntry() : current;
            selected.users++;
            return selected;
        });

        boolean acquired = false;
        try {
            entry.lock.lockInterruptibly();
            acquired = true;
            return action.call();
        } finally {
            try {
                if (acquired) {
                    entry.lock.unlock();
                }
            } finally {
                entries.compute(key, (ignored, current) -> {
                    if (current != entry) {
                        return current;
                    }
                    entry.users--;
                    return entry.users == 0 ? null : entry;
                });
            }
        }
    }
}
~~~

This is a minimal pattern illustrating lifecycle management. Real implementations must handle null keys, exception policies, cancellation, timeouts, and contention testing. Never run I/O or business logic inside `compute` callbacks; callbacks only increment/decrement reference counts and select entries.

### Why increment `users` before locking?

A thread waiting on a lock already holds a reference to the entry. If only the lock-owning thread were counted, the last thread to unlock could delete the entry while a waiter is still queued. Incrementing `users` before waiting allows waiters to prevent premature removal.

### Why check identity when removing?

Verifying `current == entry` guarantees cleanup affects only the exact entry the caller acquired. If a newer entry was installed in the map, stale cleanup must never delete it.

### Why nest cleanup in `finally`?

Even if `unlock` throws an error, decrementing `users` must still execute. With properly paired locks, unlocking by the owner normally succeeds; nested `finally` blocks protect cleanup against exceptions.

## 7. Do Not Perform Slow Work Inside `ConcurrentHashMap.compute`

`compute` and `computeIfAbsent` may execute the mapping function inside the map's internal synchronization bins. Long callbacks can block other operations, especially when colliding in the same bin.

Never do these inside callbacks:

- Make HTTP or JDBC calls.
- Await Futures.
- Read files or perform I/O.
- Acquire other locks without a clear ordering.
- Run CPU-heavy algorithms.
- Recursively call back into the map with potentially colliding keys.

Only construct small objects or update local state. Separate launching work from installing entries.

## 8. Avoid Using `String.intern()` as a Lock Registry

Pattern:

~~~java
synchronized (accountId.intern()) {
    updateAccount(accountId);
}
~~~

Do not use the string intern pool as a business lock registry:

- Interned strings are shared more broadly than the component.
- Unrelated code in the same JVM may accidentally synchronize on the same string.
- User-controlled keys can grow the interned string table.
- Ownership and cleanup boundaries are unclear.
- No business quotas or lifecycle policies apply.

Use striped locks or an explicitly owned registry instead of relying on the global intern pool.

## 9. Avoid `synchronized` on Caller-Supplied Key Objects

Pattern:

~~~java
synchronized (key) {
    update(key);
}
~~~

This synchronizes on object identity, not logical key equality. Two distinct `String` instances with identical contents are two separate monitors. Conversely, external code might synchronize on the same object and cause unexpected contention.

Use lock objects owned by the component or striped locks. Never use caller-supplied input objects as shared monitors.

## 10. Single-Flight: Coalescing Duplicate In-Flight Key Work

A scenario often confused with per-key locking is cache stampede: multiple requests concurrently ask for a key missing from the cache and all fetch data from upstream.

Single-flight holds one `Future` per key currently being loaded. The first request launches the work; subsequent requests receive the same in-progress result instead of starting duplicate work.

The map holds only in-flight operations, not every key ever accessed.

Coalesce requests only when the same key guarantees the same data and access scope. If results depend on tenant, user, locale, credentials, or consistency level, include those dimensions in the canonicalized key or use separate loading paths. Shared results should be immutable; if mutable, return copies or read-only views so one caller cannot mutate data received by another.

~~~text
Request A for key K ----+
Request B for key K ----+----> one in-flight future ----> load K
Request C for key K ----+              |
                                       +---- shared result
~~~

## 11. Single-Flight Example with `CompletableFuture`

~~~java
final class SingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
        new ConcurrentHashMap<>();
    private final Executor executor;

    SingleFlight(Executor executor) {
        this.executor = executor;
    }

    CompletableFuture<V> loadOnce(
            K key,
            Function<K, V> loader) {
        CompletableFuture<V> candidate = new CompletableFuture<>();
        CompletableFuture<V> existing =
            inFlight.putIfAbsent(key, candidate);

        if (existing != null) {
            // Return a dependent stage so caller cancellation
            // does not cancel the shared future for other callers.
            return existing.thenApply(value -> value);
        }

        try {
            executor.execute(() -> {
                try {
                    candidate.complete(loader.apply(key));
                } catch (Throwable failure) {
                    candidate.completeExceptionally(failure);
                    if (failure instanceof Error) {
                        throw (Error) failure;
                    }
                } finally {
                    inFlight.remove(key, candidate);
                }
            });
        } catch (RejectedExecutionException rejected) {
            inFlight.remove(key, candidate);
            candidate.completeExceptionally(rejected);
        }

        return candidate.thenApply(value -> value);
    }
}
~~~

Verify this pattern against your actual executor and loader. If loaders throw checked exceptions, wrap them or define a suitable functional interface. When writing results into a cache, populate the cache before completing the future so immediate follow-up requests do not observe a cache miss right after in-flight completion.

### Why `remove(key, candidate)`?

In more complex designs, the map may already hold a new operation for the same key when cleanup runs. Removing by both key and value ensures cleanup only deletes the exact future this operation registered.

### Why does the map not become a cache?

Once loading succeeds or fails, the entry is removed. Long-lived results must reside in a dedicated cache with `maximumSize`/`maximumWeight` and expiration policies.

## 12. Single-Flight Needs Timeouts and In-Flight Bounds

If a loader hangs, the future never completes and the entry stays in the map. Single-flight therefore requires:

- Deadlines or timeouts for loaders.
- Cancellation or appropriate work-stopping mechanisms.
- Bounded executors/queues.
- Caps on total in-flight operations.
- Metrics for active operation count, age, and timeouts.
- Cleanup when executors reject.

A semaphore can cap how many new loaders may start. If no permit is available, reject or wait within a deadline. Never let waiting Futures grow unbounded.

Never use a timeout merely to delete the map entry while the old work keeps running and mutating state. If a timeout only stops callers from waiting while the loader continues, the loader's entry and resources must still be managed until it actually finishes.

## 13. Caller Cancellation Should Not Automatically Cancel Shared Work

In single-flight, many callers await one future. If one caller cancels the root future, all other callers break.

Returning a dependent future per caller prevents one caller's cancellation from automatically canceling the source future. However, that alone does not cover every cancellation policy:

- If zero interested callers remain, consider canceling the loader.
- If the loader already produced side effects, cancellation may not undo them.
- If one caller's deadline expires, other callers may still need the result.
- Resource cleanup belongs to the loader, not any arbitrary caller.

Define explicitly who owns shared operations and the conditions for stopping them.

## 14. `computeIfAbsent` Is Not the Place to Run Slow Data Loads

Problematic pattern:

~~~java
values.computeIfAbsent(key, k -> remoteClient.fetch(k));
~~~

The mapping function executes a remote call while the map processes the per-key computation. A slow upstream can stall map updates for a long time. Exceptions also leave the mapping unstored, causing subsequent requests to repeat the work.

If single-flight is needed, install a placeholder `Future` via `putIfAbsent` first, then run work outside map callbacks. If caching results, use a cache library with loading semantics or coordinate the cache with an in-flight map.

## 15. Separate Lock Registries, In-Flight Maps, and Data Caches

These three tables have distinct lifecycles:

| Structure | What it stores | When to remove |
| --- | --- | --- |
| Lock registry | Lock entries and active/waiting caller counts | When neither holders nor waiters remain |
| In-flight map | Futures for currently executing operations | When the operation actually finishes |
| Cache | Reusable results | Per maximum size/weight, TTL, and invalidation |

Never use one map for all three purposes. A cache may evict an entry while a lock still has waiters; a lock map may hold results too long; an in-flight map can turn into a cache if removal is forgotten.

## 16. Never Use Cache Eviction to Delete Active Locks

Cache libraries typically offer `maximumSize` or expiration. This works well for reloadable data, but is not automatically safe for lock entries.

If a cache evicts lock `L1` while Thread A holds it and Thread B waits, Thread C can create `L2` for the same key. B and C then execute concurrently.

Therefore:

- Never store per-key lock objects in caches with arbitrary eviction.
- Never use TTL to delete locks without knowing holder/waiter counts.
- Use striped locks if a hard memory bound is needed without per-key locks.
- Use a reference-counted registry if exact per-key isolation is required.

TTL on a lock entry does not replace lifecycle tracking.

## 17. Data Caches and Registries Need Explicit Bounds

A `ConcurrentHashMap` holds strong references to keys and values. Without removal, keys and entire object graphs referenced by values can outlive expectations.

Tables prone to unbounded growth:

- Previously processed request IDs.
- User IDs or tenant IDs with temporary state.
- URLs or query strings.
- Ended sessions/subscriptions.
- Retry/deduplication markers.
- Futures of completed work.
- Per-key counters or timers.
- Error maps recording every exception.
- Listener registries missing unregistration.

Every table must answer four questions:

1. Who creates entries?
2. Who owns and updates entries?
3. What event ends the lifecycle?
4. What policy bounds entry count and total memory?

If these cannot be answered, the table risks becoming a long-lived memory leak.

## 18. Bounded Caches: Maximum Size and Maximum Weight

Caches of regenerable data should have hard caps:

- `maximumSize` limits entry count.
- `maximumWeight` limits total estimated weight.
- `expireAfterAccess` removes entries unused for a duration.
- `expireAfterWrite` limits age since write.
- Explicit invalidation removes entries when data changes.

Example with Caffeine:

~~~java
Cache<String, Value> cache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .expireAfterAccess(Duration.ofMinutes(10))
    .recordStats()
    .build();
~~~

This is an example for a reloadable data cache, not a lock registry. Choose `maximumSize` based on memory budget, average key/value size, and target hit rate.

When entry sizes vary widely, `maximumWeight` with a weigher reflects memory budgets better than `maximumSize`. Weight is usually an estimate; include map node overhead, keys, object graphs, and allocator overhead.

## 19. TTL Alone Does Not Guarantee Memory Bounds

`expireAfterAccess` can keep an entry alive indefinitely if accessed continuously. `expireAfterWrite` can still leave huge numbers of entries created during a burst alive until TTL expires.

TTL is not a hard cap on cardinality.

Combine:

- Maximum size or maximum weight.
- TTL aligned with data semantics.
- Timely cleanup.
- Rate limits on creating new keys.
- Admission policies for rare or non-cache-worthy keys.

If keys can be created at high rates, even short TTLs can cause large memory peaks before expiration.

## 20. Cleanup Must Follow the Exact Lifecycle

Entries can be cleaned up when:

- Requests finish.
- Subscriptions cancel or disconnect.
- Sessions expire.
- In-flight operations complete.
- Lease/reference counts reach 0.
- Cache entries are invalidated or evicted.
- Tenants or components close.

Cleanup must be idempotent when triggered from multiple paths: normal completion, timeouts, cancellations, shutdown, and error handling.

For registries holding closeable resources, define which component calls `close` and handles exceptions. Never run heavy synchronous cleanup inside cache or map callbacks if those callbacks hold internal locks.

## 21. Conditional Removal Checking Value to Avoid Wrong Deletion

When a map can install a new entry for the same key, use conditional removal:

~~~java
map.remove(key, expectedValue);
~~~

Instead of:

~~~java
map.remove(key);
~~~

For example, an old task finishes late. Meanwhile, a new entry for that key has already been installed. Unconditional key removal would delete the new entry. Removing by both key and expected value deletes the old entry only if it is still the current mapping.

Conditional removal is useful for in-flight maps, generation-tracked registries, and retry state. It does not solve lifecycles by itself; you must still ensure old entries have no active owners.

## 22. Scheduled Cleanup Does Not Replace Hard Bounds

Some registries use schedulers to sweep expired entries periodically. This works when entry counts are bounded and cleanup lag is acceptable.

Risks:

- Expired entries still occupy memory until the next sweep.
- A spike in key creation can sharply raise memory before the sweep.
- Full-map sweeps cause CPU spikes or lock contention.
- If the scheduler stops, entries go uncollected.
- Sweeping too frequently adds overhead.

Use maximum size/weight as hard bounds, TTL as freshness policy, and scheduled cleanup as supplemental reclamation. For very large tables, consider batched cleanup or timing wheels instead of scanning everything every cycle.

## 23. Request-Tracking Tables Must Not Retain Every Request Forever

Some applications store request IDs to prevent duplicate processing:

~~~java
processedRequests.put(requestId, Boolean.TRUE);
~~~

Without expiration or bounds, the map grows with total requests ever processed.

Choose storage according to requirements:

- Idempotency keys required across restarts or multiple instances: store in a database/Redis with appropriate TTL and unique constraints.
- Short-window, single-process deduplication: a bounded cache with TTL may suffice.
- Business replay prevention: retention must follow security/business policy, never evicted early merely to save memory.
- Request count metrics: use aggregate counters, never store one entry per request ID.

Do not use a heap `ConcurrentHashMap` as long-term idempotency storage if guarantees span restarts or multiple JVMs.

## 24. Subscription and Listener Registries

Listener registries usually hold strong references to subscribers. If a subscriber disconnects without unregistering, its object graph remains retained in memory.

Registration APIs should return closeable handles:

~~~java
interface Registration extends AutoCloseable {
    @Override
    void close();
}

Registration registration = eventBus.subscribe(handler);
try {
    runSession();
} finally {
    registration.close();
}
~~~

Handles clarify ownership: the registering component is responsible for unregistering when its lifecycle ends. If frameworks provide lifecycle callbacks, tie unregistration to those callbacks.

Weak references can help avoid pinning subscribers in certain designs, yet do not replace explicit unregistration. Weak references make semantics harder to predict and fail when subscriptions must persist until explicitly closed.

## 25. Per-Key Counters and Unbounded Tracking Tables

Maps counting by user, URL, or request ID can turn into a copy of full traffic history:

~~~java
ConcurrentHashMap<String, LongAdder> counts = new ConcurrentHashMap<>();
counts.computeIfAbsent(key, ignored -> new LongAdder()).increment();
~~~

If key cardinality is unbounded, `LongAdder` instances and map entries grow without bound.

Alternatives depending on needs:

- Aggregate counters by event type.
- Top-N keys using bounded heavy-hitter algorithms.
- Sampling a subset of keys.
- Bounded time windows.
- Bounded caches if only recent metrics are needed.
- Dedicated analytics storage if long-term history is required.

Never store every key just to find top keys. Top-N structures must cap entry counts and use replacement policies.

## 26. High-Cardinality Metric Labels

Never place these values into metric labels if they can vary on nearly every request:

- Request IDs.
- User IDs.
- Session IDs.
- Emails or account IDs.
- Full URLs with query strings.
- SQL parameters or exception messages.
- Arbitrary tenant-provided keys.

Every label combination can create a new time series. Millions of keys can blow up monitoring memory, storage, ingestion cost, and query latency.

Use low-cardinality labels:

- `service`
- `operation`
- `route template`
- `status class`
- `region`
- `workload class`
- `outcome`

For instance, instead of labeling full URL `/orders/12345?token=...`, use route template `/orders/{id}`. Detailed investigative data belongs in sampled traces or logs with dedicated retention.

## 27. Bounded Top-N and Sampling

When you need to identify keys driving high load, retain top-N instead of all keys.

Options:

- Space-Saving or Count-Min Sketch to estimate heavy hitters.
- Reservoir sampling to sample events.
- Fixed-size ring buffers.
- Per-minute or per-hour windowed aggregations.
- Top-N by route template or tenant tier rather than raw IDs.

Probabilistic structures yield approximate results. Document error bounds and semantics; never use them for exact business decisions such as authorization or billing.

## 28. Per-Key Locks Apply Only Within One JVM

Striped locks or per-key lock registries synchronize threads only inside a single process. If a service runs multiple replicas, each JVM has its own independent locks.

For example, two instances concurrently processing account A:

~~~text
Instance 1: lock(A) -> L1
Instance 2: lock(A) -> L2

L1 and L2 are unrelated JVM objects.
~~~

When invariants span the cluster, enforce them where shared state lives:

- Unique constraints or optimistic versioning in databases.
- Atomic updates/compare-and-set in datastores.
- Durably persisted idempotency keys.
- Distributed locks with leases and fencing tokens when genuinely required.

Distributed locks must handle lease expiration, client pauses, network partitions, and stale owners continuing to run. Fencing tokens or monotonic versions let underlying resources reject stale owners after a lock passes to a new owner.

Never use a local lock assuming it protects data across multiple replicas.

## 29. Do Not Hold Locks While Waiting on I/O or Long Work

The longer the critical section, the worse the contention. Avoid holding per-key locks while:

- Calling HTTP/JDBC.
- Awaiting Futures or queues.
- Reading large files.
- Sleeping/retrying.
- Waiting on users or message brokers.
- Running heavy CPU work not requiring lock protection.

If a multi-step flow must be serialized, isolate only the state genuinely needing protection. Read state/version, perform I/O outside the lock, then use compare-and-set or optimistic checks to commit.

If holding locks long-term is unavoidable, set timeouts, measure lock wait/hold durations, and define clear cancellation policies.

## 30. Lock Ordering and Deadlocks

When an operation needs to lock multiple keys, threads might acquire them in different orders:

- Thread A acquires `lock(K1)`, then waits for `K2`.
- Thread B acquires `lock(K2)`, then waits for `K1`.

To reduce deadlocks:

- Canonicalize key ordering before acquiring multiple locks.
- Use a consistent total order, e.g., sorting by canonical key.
- Use `tryLock` with deadlines where appropriate.
- Never invoke external callbacks while holding multiple locks.
- Keep critical sections short.

With striped locks, two keys can map to the same stripe. When acquiring multiple stripes, deduplicate and sort by index first to avoid self-deadlock or inconsistent ordering.

## 31. Timeouts and Interruption When Waiting on Locks

Never let threads wait indefinitely on locks when requests have deadlines. `ReentrantLock` supports:

- `lockInterruptibly()` to respond to interrupts.
- `tryLock()` to avoid waiting.
- `tryLock(timeout, unit)` to wait up to a deadline.

Example:

~~~java
if (!lock.tryLock(100, TimeUnit.MILLISECONDS)) {
    throw new TimeoutException("Timed out waiting for key lock");
}
try {
    update();
} finally {
    lock.unlock();
}
~~~

If a method is interrupted, preserve interrupt semantics. Never catch `InterruptedException` and swallow it; typically propagate or restore the interrupt flag per API contract.

Lock timeouts do not automatically roll back side effects. Timing out only happens before entering the critical section; if work already started, separate cancellation/transaction policies are needed.

## 32. Bounding New Keys and Preventing Key Churn

Even bounded caches can suffer churn: new keys continually push old keys out, driving hit rates down and CPU up.

Mitigations:

- Validate keys and cap length.
- Cap new keys per tenant or per client.
- Enforce rate limits.
- Bypass the cache for likely single-use keys.
- Use admission policies to cache only reusable keys.
- Cap in-flight operations and waiters.

Never allow arbitrary user input to spawn locks, futures, cache entries, or metric series without a budget.

## 33. Observing Lock Registries and Tracking Tables

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `registry_entries` | Current entry count |
| `registry_entries_created_total` | Total entries created |
| `registry_entries_removed_total` | Total entries removed |
| `in_flight_operations` | Currently running operations |
| `in_flight_oldest_age_seconds` | Age of oldest operation |
| `lock_wait_seconds` | Lock wait duration |
| `lock_hold_seconds` | Lock hold duration |
| `lock_timeouts_total` | Lock wait timeouts |
| `cache_size` / `cache_weight` | Cache footprint |
| `cache_evictions_total` | Evicted entry count |
| `cache_hit_ratio` | Hit/miss ratio |
| `rejected_new_keys_total` | Rejected new keys |

Never export raw keys as labels. Aggregate by registry name, operation, or tenant tier. To inspect anomalous keys, use sampled logs/traces with bounded retention.

Monitor entry count trends alongside creation/removal rates. A registry steady at 100,000 entries may indicate a capped design; a registry rising steadily with zero removals signals an investigation target.

## 34. Diagnosing Unbounded Registry Growth

When heap or entry counts rise:

1. Identify which map/registry holds the memory.
2. Count distinct keys over time.
3. Inspect key sources: request IDs, URLs, tenants, sessions, or business IDs.
4. Check lifecycle termination and removal paths.
5. Determine whether entries retain large object graphs or callbacks.
6. Distinguish lock entries, in-flight operations, cache values, and telemetry.
7. Look for hung tasks, incomplete Futures, or unregistered subscriptions.
8. Check whether TTL refreshes on access.
9. Verify actual maximum size/weight bounds exist.
10. Apply caps or lifecycle cleanup and re-run load tests.

Never wipe an active registry just to free heap. For a lock map, clearing can create two locks for the same key. For an in-flight map, clearing can permit duplicate loads while old operations still run.

## 35. Testing Concurrency and Lifecycle

Tests should include:

1. Multiple threads updating the same key; verify critical sections never overlap.
2. Many distinct keys; measure striped-lock false contention.
3. Thread interrupted while waiting on lock; verify reference count decrements.
4. Lock-holding thread throws; verify unlock and cleanup run.
5. Waiter thread present while owner unlocks; verify entry is not deleted prematurely.
6. Single-flight receiving concurrent same-key requests; only one loader executes.
7. Loader fails or times out; future completes and entry is cleaned up.
8. Executor rejects; placeholder is not retained.
9. One caller cancels dependent future; other callers still receive results per policy.
10. Cache exceeds maximum size; memory/cardinality stay bounded.
11. Subscription closes; listener is unregistered.
12. High key churn; registries and metrics do not grow unbounded.
13. Multiple JVMs processing the same key; verify invariants are protected at the shared-state layer.

Use stress tests and barriers to reproduce races. Sequential tests alone cannot catch lock-deletion bugs while waiters are queued.

## 36. Checklist for Avoiding Unbounded Lock Maps and Tracking Tables

- [ ] Identified invariants genuinely requiring per-key locking.
- [ ] Considered `ConcurrentHashMap` atomic operations before introducing locks.
- [ ] Considered striped locks for fixed memory bounds.
- [ ] If using per-key locks, entries count both holders and waiters.
- [ ] Entries are removed only when zero users remain and the mapping matches identity.
- [ ] Lock entries are never deleted by TTL or arbitrary cache eviction.
- [ ] `String.intern()` and caller objects are never used as global locks.
- [ ] Keys are immutable, canonical, and length-bounded.
- [ ] In-flight maps hold only active operations and enforce timeouts.
- [ ] Single-flight cleans up on success, failure, and executor rejection.
- [ ] One caller's cancellation does not accidentally abort shared operations.
- [ ] Caches have `maximumSize`/`maximumWeight` alongside appropriate expiration.
- [ ] TTL is never treated as the sole hard cap.
- [ ] Listener/subscription registries have explicit unregistration.
- [ ] Idempotency/dedupe state has retention matching business requirements.
- [ ] Metrics never use raw request/user/session keys as labels.
- [ ] Admission control protects against key churn and in-flight overload.
- [ ] Local locks are never mistaken for distributed locks.
- [ ] Timeouts, interruption handling, and lock ordering are implemented.
- [ ] Dashboards and tests cover entry counts, wait/hold times, evictions, and leaks.

Avoid unbounded per-key lock growth by matching the mechanism to the invariant: striped locks for fixed memory bounds, reference-counted per-key registries when exact isolation is required, and single-flight when coalescing duplicate-key operations. Never remove locks right after unlock because waiters may still hold old locks; never apply TTL eviction to active locks. For caches and tracking tables, enforce maximum size/weight, expiration, cleanup, and admission control. Metrics must use low-cardinality labels. Finally, local locks protect only within one JVM; invariants spanning multiple instances must be enforced at the shared-state layer.
