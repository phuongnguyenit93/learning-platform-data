# Verifying Eviction Under Load and Slow Data Sources

## 1. Why Must Eviction Be Verified Under Realistic Load?

Caches reduce database reads or downstream service calls, yet that effectiveness depends on how entries are inserted, accessed, updated, expired, and removed. A cache that behaves correctly in sequential unit tests may behave differently when multiple threads concurrently write keys, hit hot keys, load bursts of cold keys, or wait on a slow data source.

Eviction under load involves several simultaneous dynamics:

- Entry counts and total weights change continuously.
- Multiple requests concurrently read or update the same key.
- Entries expire while active requests are using values.
- Slow data sources cause loaders and waiters to linger.
- Many distinct keys miss together, triggering concurrent loads.
- Executors, queues, and callbacks handling eviction/refresh can saturate.

Testing aims not just to prove the cache removes entries when full. It must confirm the cache holds configured bounds, requests do not multiply unboundedly when sources slow down, valid entries are not unexpectedly lost, stale data does not overwrite newer data, and memory/latency remain stable under sustained load.

## 2. Distinguishing Eviction, Expiration, Invalidation, and Replacement

Each mechanism can cause an entry to disappear from the cache, for different reasons:

| Mechanism | Cause | Expected behavior |
|---|---|---|
| Eviction | Cache exceeds maximum size/weight or policy selects removal | Cache removes entries to maintain bounds; later reads may reload |
| Expiration | Entry exceeds TTL or idle timeout | Entry is no longer valid under time policy |
| Invalidation | Application explicitly deletes keys or clears cache | Data removed due to business events |
| Replacement | Same key written with a new value | Old value replaced; new value stays cached |
| Collection | Cache uses weak/soft references and GC reclaims objects | Entry disappears due to reference strength and GC |

Do not lump all of these into a single `cache_remove_total` metric. In testing and operations, you need to know whether entries left due to capacity pressure, expiration, explicit invalidation, or replacement.

## 3. Eviction Is Not Synchronous with Every Put

Many modern caches optimize throughput by recording changes and performing maintenance incrementally at opportune times. Thus, immediately after a batch of `put()` calls, observed entry count/weight may not reflect post-maintenance state.

With Caffeine:

- `maximumSize` caps retained entries per policy.
- `maximumWeight` caps total weight supplied by `Weigher`.
- Eviction policies are adaptive; never assume a specific key will always be evicted under every access sequence.
- `cleanUp()` asks the cache to execute pending maintenance, useful in tests and when inspecting post-cleanup state.
- `estimatedSize()` is a point-in-time estimate, not an exact heap measurement.

In production, never call `cleanUp()` after every request merely to force immediate eviction. Let the cache run maintenance as designed; invoke explicit cleanup only where justified and measured.

## 4. Testing Size/Weight Bounds

Basic tests should verify overall limits after maintenance, rather than relying on a specific key being evicted:

```java
Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(2)
        .executor(Runnable::run)
        .recordStats()
        .build();

cache.put("a", "alpha");
cache.put("b", "bravo");
cache.put("c", "charlie");
cache.cleanUp();

assertTrue(cache.estimatedSize() <= 2);
assertTrue(cache.stats().evictionCount() >= 1);
```

Tests should not assert strictly that `a` or `b` was evicted if the goal is simply checking capacity. Caffeine uses an adaptive admission/eviction policy; the fate of a particular key can depend on access frequency, history, and library version.

For weight:

```java
Cache<String, String> cache = Caffeine.newBuilder()
        .maximumWeight(10)
        .weigher((String key, String value) -> value.length())
        .executor(Runnable::run)
        .recordStats()
        .build();

cache.put("short", "1234");
cache.put("other", "5678");
cache.put("large", "0123456789");
cache.cleanUp();

long retainedWeight = cache.policy().eviction()
        .orElseThrow()
        .weightedSize()
        .orElse(0L);
assertTrue(retainedWeight <= 10);
```

`Weigher` in Caffeine returns `int`, so this example uses string length for illustration. In applications, weights must be fast, consistent estimators; tests should cover large entries, value updates, zero weights if policy permits, and values exceeding `int` bounds.

## 5. Testing Expiration with a Fake Ticker

Never use `Thread.sleep()` to wait out TTLs in unit tests. Sleeps make tests slow, scheduler-dependent, and flaky in CI. Caffeine accepts a `Ticker` so tests control time:

```java
AtomicLong clock = new AtomicLong();
List<RemovalCause> causes = new CopyOnWriteArrayList<>();

Cache<String, String> cache = Caffeine.newBuilder()
        .expireAfterWrite(Duration.ofMinutes(5))
        .ticker(clock::get)
        .executor(Runnable::run)
        .removalListener((String key, String value, RemovalCause cause) ->
                causes.add(cause))
        .build();

cache.put("session-1", "value");
assertEquals("value", cache.getIfPresent("session-1"));

clock.addAndGet(Duration.ofMinutes(6).toNanos());
assertNull(cache.getIfPresent("session-1"));
cache.cleanUp();

assertTrue(causes.contains(RemovalCause.EXPIRED));
```

A fake ticker advances time instantaneously without real waiting. A direct executor in tests makes notification callbacks easy to observe; production should typically use an executor tailored to workload rather than running heavy listeners inline on cache operation threads.

## 6. Removal Listeners Are Not Business-Data Storage

Removal listeners are useful for metrics, logging causes, or releasing explicitly owned resources. However:

- Notifications may execute asynchronously on the cache's executor.
- Callbacks may execute after the entry has already left the map.
- Callbacks can lag if the executor backs up.
- Listeners can receive causes `SIZE`, `EXPIRED`, `EXPLICIT`, `REPLACED`, or `COLLECTED`.
- Listeners must not be used as the sole mechanism to write critical data or guarantee durable side effects.

If values are plain objects, listeners usually just count evictions. If values hold file handles, native buffers, or sockets, closing immediately on cache eviction can break requests still holding references to the value. Lifecycle-managed resources need dedicated leases/reference counting; cache removal only drops one ownership reference, not necessarily the entire resource lifecycle.

In tests, use `executor(Runnable::run)` to run callbacks directly, or use `CountDownLatch`/futures to await listener completion. Never assume callbacks finished as soon as `invalidate()` or `put()` returns if the executor is asynchronous.

## 7. Testing Eviction Under Multi-Key Contention

Real workloads typically mix multiple key groups:

- Hot keys read repeatedly at high frequency.
- Warm keys read periodically.
- Cold keys read only once.
- Scan workloads continually introducing new keys.
- Large keys with high weights.
- Frequently updated or invalidated keys.

A useful test replays mixed workloads and observes:

1. Does the cache retain hot keys at a reasonable rate?
2. Does a cold-key scan flush all hot keys out of the cache?
3. Do large entries drastically shrink the count of useful small entries?
4. How do hit/miss ratios change as concurrency increases?
5. Does eviction rate spike when the source slows down?
6. Does estimated weight stabilize after load subsides?

Do not assert a specific set of keys must remain after eviction unless testing an application-defined policy. For adaptive-policy caches, compare hit rates, miss rates, eviction rates, and latency on deterministic workloads while verifying capacity bounds.

## 8. How Do Slow Data Sources Alter Pressure on Caches?

On a cache hit, requests normally receive values quickly. On a cache miss, loaders hit databases, HTTP services, filesystems, or other data sources. When the source slows down, requests retain state longer:

- Threads or futures awaiting load results.
- Downstream connections/sockets and buffers.
- Request contexts, deadlines, traces, and payloads.
- Entries being computed before entering the cache.
- Waiters needing either the same key or distinct keys.

If many keys miss while the source is slow, in-flight loads can climb even when `maximumSize` is small. `maximumSize` bounds entries retained in the cache; it does not automatically bound running loaders, futures, or waiting requests.

This is why caches must be tested alongside admission control and loader concurrency bounds. A cache bound is not a bulkhead for database/HTTP dependencies.

## 9. Same Key vs. Distinct Keys

Two scenarios must be tested separately:

### 9.1. Many requests missing the same key

When using loading caches or `Cache.get(key, mappingFunction)` per contract, multiple requests for the same key can coordinate to avoid running identical computations concurrently for that key. This is commonly called per-key single-flight.

Benefits:

- One slow load can serve many waiters.
- Reduces duplicate queries to the source.
- Reduces allocations and connections spent on the same data.

Yet waiters still exist and hold request contexts until the load finishes, cancels, or times out. Single-flight does not eliminate the need to bound waiter counts and deadlines.

### 9.2. Many requests missing distinct keys

Per-key single-flight does not coalesce distinct keys. If 2,000 requests concurrently access 2,000 uncached keys, many loaders can execute concurrently depending on executors and cache usage.

Enforce total load concurrency limits, bounded queues, and slot-acquisition timeouts. If a source sustains only 32 concurrent queries, the loader bulkhead should cap near that capacity after deducting budget for other workloads.

## 10. Example Testing Single-Flight with a Slow Source

Use latches to hold a loader in progress, then let multiple callers request the same key:

```java
AtomicInteger loadCount = new AtomicInteger();
CountDownLatch loaderEntered = new CountDownLatch(1);
CountDownLatch allowLoaderToFinish = new CountDownLatch(1);

LoadingCache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(100)
        .build(key -> {
            loadCount.incrementAndGet();
            loaderEntered.countDown();
            allowLoaderToFinish.await();
            return "value-for-" + key;
        });

ExecutorService callers = Executors.newFixedThreadPool(8);
CountDownLatch start = new CountDownLatch(1);
List<Future<String>> results = new ArrayList<>();

try {
    for (int i = 0; i < 8; i++) {
        results.add(callers.submit(() -> {
            start.await();
            return cache.get("same-key");
        }));
    }

    start.countDown();
    assertTrue(loaderEntered.await(2, TimeUnit.SECONDS));
    assertEquals(1, loadCount.get());
    allowLoaderToFinish.countDown();

    for (Future<String> result : results) {
        assertEquals("value-for-same-key", result.get(2, TimeUnit.SECONDS));
    }
    assertEquals(1, loadCount.get());
} finally {
    allowLoaderToFinish.countDown();
    callers.shutdownNow();
}
```

The test uses a shared key and latches to control when the loader finishes. Timeouts in `await()`/`get()` are only test guards so CI does not hang; they are not production loader timeouts. Production requires deadlines, downstream timeouts, and dedicated waiter bounds.

## 11. Testing Multiple Keys with Bounded Loader Concurrency

To protect a slow data source, wrap loaders in a bulkhead. The following example limits active source calls:

```java
Semaphore sourceSlots = new Semaphore(16, true);
AtomicInteger activeLoads = new AtomicInteger();
AtomicInteger peakLoads = new AtomicInteger();

String loadFromSource(String key) throws Exception {
    if (!sourceSlots.tryAcquire(500, TimeUnit.MILLISECONDS)) {
        throw new TimeoutException("Source load capacity is busy");
    }

    int active = activeLoads.incrementAndGet();
    peakLoads.accumulateAndGet(active, Math::max);
    try {
        return repository.fetch(key);
    } finally {
        activeLoads.decrementAndGet();
        sourceSlots.release();
    }
}
```

The cache loader invokes `loadFromSource()` per key. Tests drive many distinct keys simultaneously, hold the source with latches, and assert `peakLoads` never exceeds 16. Add waiter bounds or fail-fast limits for threads waiting on the semaphore; a timeout alone does not cap waiting thread count.

In production, you do not necessarily create a new semaphore per cache loader. Share a bulkhead across caches/operations hitting the same downstream so total concurrency never exceeds the source's quota. With multiple replicas, in-JVM limits only protect each process; plan fleet-wide capacity.

## 12. `AsyncLoadingCache` When Data Sources Are Slow

To avoid blocking request threads during loads, use `AsyncLoadingCache` with a dedicated bounded-queue executor:

```java
ThreadPoolExecutor loaderExecutor = new ThreadPoolExecutor(
        8,
        16,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(64),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy());

AsyncLoadingCache<String, Profile> profiles = Caffeine.newBuilder()
        .maximumSize(20_000)
        .executor(loaderExecutor)
        .buildAsync((key, executor) ->
                CompletableFuture.supplyAsync(
                        () -> repository.fetchProfile(key), executor));
```

This example separates loading from request threads and bounds the queue. Manage `loaderExecutor` under service lifecycles: stop accepting new loads, await or cancel in-flight work within a deadline, then shut down the executor. With `AbortPolicy`, when the queue is full, submissions reject; callers must convert rejections into controlled errors/fallbacks without leaking futures or permits.

Async does not mean zero waiters. Many callers can still hold futures awaiting the same result; futures, callbacks, and request contexts still consume memory. Cap in-flight requests, distinct-key loaders, queue capacity, and wait times.

If `repository.fetchProfile()` blocks on JDBC or HTTP, the executor still needs finite workers and client/driver timeouts. Avoid the default common `ForkJoinPool` for long blocking I/O unless impact on other tasks has been evaluated.

## 13. Cache Stampedes and Slow Sources

A cache stampede occurs when many requests reload data together due to misses or closely aligned expirations. The slower the source, the longer requests wait together and the higher the odds of spawning extra load.

Common scenarios:

- Many keys hit TTL at the same time.
- Caches invalidated en masse after deploys.
- A hot key evicted during peak traffic.
- Source timeouts failing loaders, prompting callers to retry.
- Multiple replicas missing a key in local caches simultaneously.

Controls:

- Per-key single-flight to coalesce same-key loads within a process.
- Global loader bulkheads to bound distinct-key loads.
- Bounded queues and waiter caps.
- Timeouts/deadlines paired with backoff and jittered retries.
- Stale-while-revalidate if business rules allow serving stale data briefly.
- Jittering expiration/refresh times to avoid synchronized expiry.
- Short-lived negative caching for certain not-found results if semantics allow.
- Distributed coordination if cross-replica stampedes must be prevented; weigh distributed lock costs and failure modes.

Never retry immediately when sources slow down or loaders reject. Backoff-free retries turn a congested source into sustained overload.

## 14. Refresh Differs from Expiration

`expireAfterWrite` expires entries based on time since write. Once expired, the next request may have to reload.

`refreshAfterWrite` makes entries eligible for refresh after an interval. With loading caches, qualifying accesses can trigger refreshes; old values may continue to be returned while refreshes run, depending on cache type and load state. Refresh is not a hard TTL and must not be treated as a guarantee of absolute data freshness at a given instant.

When sources are slow:

- Active refreshes hold tasks/futures and downstream resources longer.
- Many keys needing refresh can create loader bursts.
- Failed refreshes need policies for keeping old values, retrying, or reporting errors per business rules.
- If stale data is unacceptable, do not rely on stale-while-refresh; use expiration and explicit error handling.

Tests should distinguish `EXPIRED` from `REPLACED`/refresh replacements and verify what callers receive during slow refreshes.

## 15. Races Between Load, Invalidate, and Data Updates

A common race:

1. Request A misses the cache and begins loading version 1 from the source.
2. Source data updates to version 2.
3. The application invalidates the key or Request B loads version 2.
4. Loader A finishes late and attempts to write version 1 into the cache.

Without consistency rules, stale values can reappear after invalidation or overwrite newer results. Never assume cache libraries automatically solve every business race.

Safeguards:

- Attach versions/generations to keys or values and accept results only if matching the current generation.
- Synchronize invalidation and publication via per-key state/locks when strict ordering is needed.
- Use source versions/ETags/sequence numbers to reject stale responses.
- Ensure loaders never manually `put()` into the cache via side paths when the cache manages load results.
- Test cases where old loads finish after invalidation and after newer loads.

When strict consistency is required, caches must act as version-fenced acceleration layers; the source of truth still governs valid data.

## 16. Eviction While Values Are Actively Used by Requests

Eviction removes entries from the cache map, yet does not make objects vanish immediately if other requests hold strong references. This is normal behavior in a garbage-collected heap.

For example, Request A retrieves a value, Request B triggers cache eviction of that entry, and Request A can still safely use the object provided it is neither mutated nor closed by a listener. Therefore:

- Cached values should be immutable or thread-safe.
- Do not close resources immediately on eviction while borrowers still use them.
- If caches retain lifecycle-managed resources, use leases/reference counts to separate cache ownership from borrower ownership.
- Monitor off-cache memory pinned by requests holding values.

Cache weight/entry counts reflect what the cache manages, not all memory retained after callers retrieve values.

## 17. Testing Removal Causes and Callbacks

Track causes to understand why entries leave the cache:

```java
Map<RemovalCause, AtomicInteger> removals = new ConcurrentHashMap<>();

Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(2)
        .executor(Runnable::run)
        .removalListener((String key, String value, RemovalCause cause) ->
                removals.computeIfAbsent(cause, ignored -> new AtomicInteger())
                        .incrementAndGet())
        .build();

cache.put("a", "A");
cache.put("b", "B");
cache.put("c", "C");
cache.cleanUp();

assertTrue(removals.getOrDefault(RemovalCause.SIZE,
        new AtomicInteger()).get() >= 1);
```

Tests can add `invalidate()` cases to verify `EXPLICIT`, overwriting the same key to verify `REPLACED`, and fake tickers to verify `EXPIRED`. When using weak/soft references, testing `COLLECTED` requires care because GC is non-deterministic; avoid relying on `System.gc()` as a test clock.

## 18. Mixed-Load Testing

A load test should combine multiple behaviors simultaneously:

| Traffic group | Purpose |
|---|---|
| Hot-key reads | Measure retention of frequently used data |
| Cold-key reads | Measure cache pollution and admission |
| Large-value writes | Verify weight bounds and oversized entries |
| Updates | Verify replacement and weight recalculation |
| Expiration/refresh | Verify TTLs and refresh bursts |
| Invalidation | Test races with active loaders |
| Slow source | Verify waiters, load concurrency, and deadlines |
| Source errors/timeouts | Verify retries, negative caching, and recovery |

Measure throughput, p50/p95/p99 latency, hit ratio, miss ratio, eviction causes, cache weight, in-flight loaders, waiter counts, source concurrency, timeouts/rejections, heap/direct memory, and GC pauses.

Run warm-up before measuring to avoid confusing class-loading/JIT costs with cache behavior. Run both burst tests and soak tests: bursts probe instantaneous limits; soak tests uncover memory/queue/future accumulation over time.

## 19. Failure Injection Testing with Slow or Failing Sources

Simulate sources exhibiting:

- Immediate responses.
- Controlled delays before responding.
- Transient failures like timeouts or connection resets.
- Permanent errors like validation failures or not found.
- Large payloads or high-weight values.
- Stale responses arriving after keys were invalidated.
- Unfinished calls until tests explicitly release latches.

Verify:

1. Loader concurrency never exceeds the bulkhead.
2. Waiters and in-flight futures do not grow unbounded.
3. Deadlines terminate requests on time.
4. Retries use backoff and finite attempt caps.
5. When the source recovers, the cache resumes loading.
6. Failed entries are not cached long unless policy allows.
7. Old loads do not overwrite newer versions.
8. Full executor queues trigger controlled rejections.
9. Cancellations do not leave downstream tasks or connections held indefinitely.
10. The cache still respects size/weight bounds after load ends and maintenance runs.

Never use `Thread.sleep()` as the primary delay mechanism in unit tests. Use latches, fake tickers, controllable futures, or controllable mock servers. Short sleeps belong only in integration/load tests needing real-time simulation, paired with overall timeouts.

## 20. Metrics and Alerting

Monitor caches and sources together:

| Metric | Meaning |
|---|---|
| `cache_entries` / `cache_estimated_weight` | Cache cardinality and weight |
| `cache_hit_total` / `cache_miss_total` | Hits/misses |
| `cache_eviction_total` | Total evictions |
| `cache_eviction_by_cause` | Evictions by cause (`SIZE`/`EXPIRED`/...) |
| `cache_load_in_flight` | Currently running loaders |
| `cache_load_waiters` | Callers waiting on loads |
| `cache_load_duration` | Load duration |
| `cache_load_failure_total` | Loader failures |
| `cache_load_timeout_total` | Loader timeouts |
| `cache_load_rejected_total` | Loads rejected by bulkhead/queue |
| `cache_refresh_in_flight` | Active refreshes |
| `cache_stale_served_total` | Stale values served if policy allows |
| `source_active_requests` | Active calls to source |
| `source_pending_requests` | Queued calls to source |
| `source_latency` | Source latency |
| `source_timeout_total` | Source timeouts |
| `loader_executor_queue_depth` | Tasks queued in loader executor |

Correlate with heap used/committed, allocation rate, GC pauses, thread counts, active/pending connection pools, and container RSS. If cache weight is steady while memory climbs, inspect loader futures, queues, response bodies, and requests holding values.

Avoid metric labels with cache keys, full URLs, or unbounded tenant IDs. Use cache names, route templates, and bounded cause enums.

## 21. Common Mistakes

- **Testing eviction only sequentially:** misses races and queue pressure. Add concurrency and mixed workloads.
- **Asserting exact keys evicted:** depends on admission/eviction policies and access history. Assert bounds/causes or workload hit rates.
- **Assuming `put` returning means maintenance finished:** observed state may need `cleanUp()` in tests. Never force cleanup on every production request.
- **Using sleep to test TTL:** slow and flaky tests. Use fake tickers.
- **Assuming removal listeners execute immediately:** callbacks may be asynchronous. Use direct executors/latches in tests.
- **Using listeners to persist durable business data:** notifications are not transaction logs. Use durable events/outboxes.
- **Assuming `maximumSize` bounds loaders:** many distinct-key misses still spawn many loads. Use bulkheads and bounded queues.
- **Assuming single-flight prevents all stampedes:** only coalesces same keys within that scope. Bound distinct keys and replicas.
- **Not bounding waiters:** slow sources pin threads/futures/contexts. Add waiter caps and deadlines.
- **Retrying immediately on source timeouts:** triggers retry storms. Apply backoff, jitter, and retry budgets.
- **Not testing invalidate/load races:** stale results can reappear. Use version fencing or synchronization.
- **Closing values immediately on eviction:** breaks active borrowers. Use immutable data or lease/reference ownership.
- **Not monitoring executors:** queues can fill even when cache size is small. Monitor loader executors and source concurrency.

## 22. Eviction Verification Checklist

- Were size bounds and weight bounds verified after maintenance?
- Are `SIZE`, `EXPIRED`, `EXPLICIT`, `REPLACED`, and `COLLECTED` distinguished?
- Are TTLs tested with a fake ticker?
- Are removal listeners tested with async/sync executors matching real semantics?
- Do workloads include hot keys, cold scans, large values, updates, and invalidations?
- Do tests include multiple callers missing the same key concurrently?
- Do tests include many distinct keys missing concurrently?
- Are loader concurrency, waiters, and executor queues bounded?
- Do slow sources enforce deadlines, timeouts, and retry budgets?
- Is refresh distinguished from expiration?
- Are old loads finishing after invalidation blocked from publishing?
- Are evicted values safe when borrowers still hold references?
- Do metrics cover cache weight, eviction causes, in-flight loads, waiters, and source latency?
- Have burst tests, failure injection, and soak tests been executed?

## 23. Conclusion

Eviction must be verified under concurrent cache accesses, updates, and misses. Sequential tests validate only part of the behavior; verify size/weight bounds after maintenance, expiration via fake tickers, removal causes, callbacks, and mixed hot/cold/large-value workloads.

When data sources slow down, cache bounds do not bound active loaders, waiters, or queued futures. Combine per-key single-flight with global loader bulkheads, bounded executor queues, waiter caps, timeouts/deadlines, and backoff retries. Test races across loads, invalidations, and refreshes; use version fencing when stale data must never reappear. Monitor cache eviction alongside source latency, loader concurrency, queues, heap, and connection pools to confirm caches keep memory bounded and protect downstreams under rising load or degraded sources.
