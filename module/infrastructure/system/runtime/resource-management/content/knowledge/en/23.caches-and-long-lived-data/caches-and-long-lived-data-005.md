# Cache Stampedes and Bounding Data-Loading Tasks

Caches avoid repeated backend accesses, yet a cache can also trigger a load spike when many requests concurrently need a key without a valid value. This situation is called a cache stampede: waves of concurrent requests detect a cache miss or expired entry and simultaneously load data from a database, HTTP service, or another data source.

A stampede negates the cache's benefit right when the backend is under heavy load. Duplicate queries occupy connections, threads, CPU, network, and buffers; a slower backend makes requests wait longer, queues grow, and retries amplify load further. A single hot key can bottleneck an entire service even though very few distinct keys actually need loading.

The solution must handle two things simultaneously:

- **Coalescing duplicate-key work:** only one loader performs the load for a given key at a time within the chosen coordination scope; other requests wait for the same result or use stale data if policy allows.
- **Bounding distinct-key work:** the number of loading keys, workers, queues, backend concurrency, pending bytes, and wait times must all be bounded.

Single-flight does not replace bounded concurrency. If millions of distinct keys miss together, each key can still spawn a separate loader. Conversely, a semaphore caps total load without automatically coalescing same-key requests. Combine both mechanisms with deadlines, backpressure, TTL jitter, stale-while-revalidate, and observability.

Within **RUNTIME_RESOURCE_MANAGEMENT**, this lesson helps learners control CPU, threads, connection pools, heap/direct buffers, and queues when cache misses or refreshes occur concurrently.

## Learning Objectives

After this lesson, learners will be able to:

- Explain cache stampedes and distinguish them from cache penetration/thundering herds.
- Identify root causes such as synchronized TTLs, cold starts, invalidations, and slow backends.
- Coalesce same-key requests using single-flight/request coalescing.
- Bound distinct-key loading tasks using semaphores and bounded executors.
- Apply stale-while-revalidate and refresh-ahead according to freshness requirements.
- Spread expiration times using TTL jitter.
- Distinguish single-JVM coordination from cross-replica coordination.
- Handle timeouts, cancellation, rejection, loader failures, and invalidation races.
- Apply negative caching, retry backoff, rate limits, and circuit breakers.
- Set limits on in-flight keys, queues, backend connections, and pending bytes.
- Monitor cache hits/misses, loader concurrency, queue depth, and backend pressure.

## 1. What Is a Cache Stampede?

Suppose a hot key has a 60-second TTL and receives 2,000 requests per second. When the entry expires, many requests arriving nearly simultaneously all observe a miss. If each request calls the backend independently, within a tiny window the backend can receive hundreds or thousands of identical queries.

~~~mermaid
flowchart TD
    A["Cache entry expired"] --> B["Many requests for same key"]
    B --> C1["Request 1: miss"]
    B --> C2["Request 2: miss"]
    B --> C3["Request N: miss"]
    C1 --> D1["Backend load"]
    C2 --> D2["Backend load"]
    C3 --> D3["Backend load"]
    D1 --> E["Backend load amplified"]
    D2 --> E
    D3 --> E
~~~

With single-flight, requests for the same key share a single load:

~~~mermaid
flowchart TD
    A["Cache entry expired"] --> B["Many requests for same key"]
    B --> C["Single-flight registry"]
    C --> D["One loader for key K"]
    D --> E["Backend"]
    E --> F["Store in cache and complete future"]
    F --> G["Waiters receive shared result"]
~~~

### 1.1. Impact on runtime resources

If 1,000 requests miss simultaneously and each loads independently:

- 1,000 tasks may be submitted to an executor.
- Thread pools can saturate and queues grow.
- 1,000 queries can occupy the connection pool.
- Response/body buffers and request contexts are retained in the heap.
- Timeouts fail requests; retries generate additional load.
- Slow backends prolong how long connections and threads are held.

A cache stampede is therefore a concurrency and resource-budget management problem, not merely a cache hit-ratio problem.

### 1.2. Distinguishing related phenomena

| Phenomenon | Characteristics | Primary mitigation |
|---|---|---|
| Cache stampede | Many requests concurrently load one key on miss/expire | Single-flight, stale-while-revalidate |
| Cache penetration | Many requests ask for non-existent keys | Negative caching, input validation, Bloom filters where appropriate |
| Thundering herd | Many clients/tasks wake up or retry together after an event | Jitter, backoff, rate/concurrency limits |
| Hot key | One key receives a disproportionately large share of traffic | Coalescing, local replicas, partitioning, stale serving |
| Cache avalanche | Many keys expire simultaneously or a cache tier fails en masse | TTL jitter, bounded warm-up, fallbacks, and load shedding |

Multiple phenomena can appear together. For example, a cache restart causes cold misses across many keys, and subsequent simultaneous retries turn into a thundering herd.

## 2. Causes of Stampedes

### 2.1. Identical TTLs

If many entries are created in the same batch with the same TTL, they can expire nearly simultaneously. If keys are hot, concurrent requests spawn many loaders.

### 2.2. Cold starts or cache restarts

When a service deploys a new instance, its local cache is empty, or a cache cluster restarts, many popular keys miss together. Unbounded warm-up can trigger a similar load wave.

### 2.3. Bulk invalidation

Clearing a cache by namespace, tenant, or version can turn many keys into misses. If invalidation happens after a deploy or data migration, the backend can face a sudden load surge.

### 2.4. Slow or disconnected backends

Long-running loaders extend the in-flight window. During that window, new requests keep missing if single-flight is absent. If requests time out and retry immediately, load increases further.

### 2.5. High-cardinality cache keys

If keys contain unnormalized query parameters, user IDs, or inputs, multiple requests can produce different keys despite equivalent backend data. Per-key single-flight will not coalesce those requests.

Canonicalize keys per business semantics and constrain user-controlled keys. Do not merge requests with different access permissions or tenants just to raise cache hits.

## 3. Per-Key Single-Flight

Single-flight, also known as request coalescing, stores a promise/future per key currently being loaded. The first request becomes the loader; subsequent requests for the same key receive the existing future rather than calling the backend again.

### 3.1. Lifecycle of a key

1. Request checks the cache.
2. If hit and still fresh, return the value.
3. If miss/stale needing reload, check the in-flight registry.
4. If a future already exists for the key, join that future.
5. Otherwise, register a new future and submit exactly one loader.
6. Loader completes, stores in cache if the result is still valid.
7. Complete the future for waiters.
8. Remove that exact future entry from the registry.

Removal must match both key and future. If an old loader finishes after its entry was replaced, a plain `remove(key)` could accidentally delete a newer loader.

### 3.2. Bounded single-flight example

The following example uses a semaphore to bound how many distinct keys are loading or waiting in the executor. The executor has a bounded queue to limit actually queued tasks; worker count caps execution concurrency.

~~~java
final class SingleFlight<K, V> {
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
            new ConcurrentHashMap<>();
    private final Semaphore loadSlots;
    private final Executor loaderExecutor;
    private final Function<K, V> loader;
    private final BiConsumer<K, V> cacheWriter;

    SingleFlight(
            int maxInFlightKeys,
            Executor loaderExecutor,
            Function<K, V> loader,
            BiConsumer<K, V> cacheWriter) {
        this.loadSlots = new Semaphore(maxInFlightKeys);
        this.loaderExecutor = loaderExecutor;
        this.loader = loader;
        this.cacheWriter = cacheWriter;
    }

    CompletionStage<V> load(K key) {
        CompletableFuture<V> current = inFlight.get(key);
        if (current != null) {
            return current.thenApply(Function.identity());
        }

        if (!loadSlots.tryAcquire()) {
            // A loader for the same key may have been registered after the first get.
            current = inFlight.get(key);
            if (current != null) {
                return current.thenApply(Function.identity());
            }
            return CompletableFuture.failedFuture(
                    new RejectedExecutionException("Load capacity exhausted"));
        }

        CompletableFuture<V> candidate = new CompletableFuture<>();
        current = inFlight.putIfAbsent(key, candidate);
        if (current != null) {
            loadSlots.release();
            return current.thenApply(Function.identity());
        }

        try {
            loaderExecutor.execute(() -> {
                try {
                    V value = loader.apply(key);
                    cacheWriter.accept(key, value);
                    candidate.complete(value);
                } catch (Throwable failure) {
                    candidate.completeExceptionally(failure);
                    if (failure instanceof Error) {
                        throw (Error) failure;
                    }
                } finally {
                    inFlight.remove(key, candidate);
                    loadSlots.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            inFlight.remove(key, candidate);
            loadSlots.release();
            candidate.completeExceptionally(rejected);
        }

        // Each caller receives its own dependent stage.
        // Canceling one caller's stage does not cancel the shared future.
        return candidate.thenApply(Function.identity());
    }
}
~~~

This is an illustrative skeleton; add cache lookups, timeouts, metrics, typed exceptions, and shutdown policies per application. The `loader` function in this example is synchronous and runs on `loaderExecutor`. `CompletableFuture.failedFuture()` was introduced in Java 9; on JDK 8, replace with a helper that constructs a `CompletableFuture` and calls `completeExceptionally()`.

Key points:

- Check `inFlight` first so same-key waiters can still join when `loadSlots` is full.
- Only the loader winning `putIfAbsent` retains a slot.
- If another loader wins the race, release the newly acquired slot and use the existing future.
- `RejectedExecutionException` must remove the entry and release the slot.
- `remove(key, candidate)` prevents deleting a newer future.
- Each caller receives a dependent stage; canceling one waiter does not abort the shared work.
- The loader must enforce its own backend timeout and clean up connections/bodies in `finally`.

### 3.3. Do not let callers cancel the shared future

Returning the exact same `CompletableFuture` to all waiters lets one caller call `cancel()` and transition the shared future to canceled, breaking all other requests.

Return a `CompletionStage` or separate dependent future per caller. Waiter cancellation only stops that caller from waiting/receiving the result; it does not abort the shared loader while other waiters still need it.

If you want to cancel the loader when zero waiters remain, use waiter reference counting and a state machine handling races between departing waiters, loader completion, and arriving waiters. Never cancel solely because one request timed out.

### 3.4. Single-flight only coalesces within registry scope

The `ConcurrentHashMap` in this example coordinates only within a single JVM. If a service has 10 replicas, each replica can run one loader for the same key, so the backend still sees up to 10 loaders.

This may be an acceptable bound if the backend handles that load. If cross-replica coalescing is required, use distributed coordination or a cache tier with an atomic load primitive.

## 4. Bounding Distinct-Key Loading Tasks

Single-flight reduces duplicate loaders per key, but does not cap distinct keys. A cold start with 50,000 keys can still spawn 50,000 loaders without admission control.

### 4.1. Bounded executor

~~~java
ThreadPoolExecutor loaderExecutor = new ThreadPoolExecutor(
        12,
        12,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(128),
        new ThreadPoolExecutor.AbortPolicy());
~~~

This example allows at most 12 concurrent loaders and 128 queued tasks. When full, submissions are rejected so callers can fall back to stale responses, retry later, or return controlled overload errors.

Do not use unbounded queues for cache loaders. Unbounded queues simply turn overload into heap retention and growing latency.

### 4.2. Distinguishing three bounds

| Bound | Protects |
|---|---|
| Worker count | Number of concurrently executing loaders |
| Executor queue capacity | Number of loaders waiting for a worker |
| In-flight key slots | Number of distinct keys with an active or queued loader |

The semaphore in the single-flight example bounds distinct load operations in existence. Worker count and queue capacity further govern execution. Limits must be aligned; do not set in-flight slots far higher than workers + queue without good reason.

### 4.3. Per-backend limits

If a cache loader calls a database, set concurrency limits according to database connection pool and capacity. If calling HTTP services, use separate bulkheads/semaphores per dependency so one slow backend cannot consume all loader capacity.

Do not share one global semaphore across backends with different capacities and SLOs. Nor should you create a new semaphore per key; bounds belong at dependency or service scope.

### 4.4. Per-tenant or priority admission control

One tenant can generate many unique keys and exhaust load slots. Use per-tenant quotas, priority classes, or rate limits to preserve capacity for critical traffic.

Do not let a single tenant fill the entire queue by generating random keys. Cap request rates, distinct in-flight keys, and total loading bytes.

## 5. Stale-While-Revalidate

Stale-while-revalidate allows returning old data during a grace period while a background loader fetches a fresh value. This lowers latency and avoids making many requests wait on a refresh.

### 5.1. Fresh, stale, and expired

A cache entry can store:

- `value`.
- `freshUntil`: timestamp when freshness expires.
- `staleUntil`: final timestamp until which stale serving is allowed.
- `version`/`generation` if invalidation protection is needed.

Policy:

1. Before `freshUntil`: return the fresh value.
2. Between `freshUntil` and `staleUntil`: return the stale value and trigger one single-flight refresh.
3. After `staleUntil`: do not return stale; wait for a new load or return error/fallback per contract.

~~~mermaid
flowchart TD
    A["Cache lookup"] --> B{"Fresh?"}
    B -->|Yes| C["Return fresh"]
    B -->|No| D{"Within stale window?"}
    D -->|Yes| E["Return stale"]
    E --> F["Trigger one refresh"]
    D -->|No| G["Bounded load or fail fast"]
    F --> H["Update cache when load is valid"]
~~~

### 5.2. Refresh at most once per key

Many stale requests may simultaneously request a refresh. Route refreshes through the same single-flight registry so only one task runs. Requests returning stale do not wait for the refresh to complete.

If the executor or load slots are full, keep serving stale within the grace period and record a refresh rejection. Do not spawn a new thread per stale hit.

### 5.3. Business bounds on stale data

Stale-while-revalidate fits delay-tolerant data such as catalogs, infrequently changing configs, or aggregated views. Do not automatically use it for access permissions, balances, transaction states, exact inventory, or strongly consistent data.

Set an explicit max stale age. Beyond `staleUntil`, a load must succeed, an approved business fallback must be used, or an error returned. Never turn a stale cache into permanent data.

## 6. Refresh-Ahead and TTL Jitter

### 6.1. Refresh-ahead

Refresh-ahead starts loading a new value before an entry expires, based on remaining lifetime, access frequency, or refresh probability. Requests keep using the current fresh value while refreshing.

Refresh only useful or frequently accessed keys. Scheduled refreshes of the entire cache can create a self-inflicted stampede.

### 6.2. TTL jitter

Rather than giving every entry the exact same TTL, add random variance to expiration times:

~~~java
long jitter = random.nextLong(maxJitterMillis);
long effectiveTtlMillis = baseTtlMillis - jitter;
~~~

This example uses negative jitter so entries expire earlier than the maximum TTL, never exceeding the freshness contract. Ensure effective TTL stays positive. If using bidirectional jitter, never let entries exceed the hard staleness limit.

`maxJitterMillis` must be greater than 0 and smaller than `baseTtlMillis`. When jitter is zero, use the base TTL directly rather than calling `random` with a bound of 0.

TTL jitter spreads expirations across many keys. It does not replace single-flight for a single hot key and does not solve bulk invalidation.

### 6.3. Staggering refresh schedules across replicas

If all replicas start at the same time and share the same refresh schedule, refresh-ahead can create synchronized load spikes. Add initial delay/jitter per replica or key and cap refresh concurrency.

## 7. Distributed Single-Flight and Locks

Local single-flight coalesces requests only within one process. Across multiple replicas, you can accept up to one loader per replica or coordinate via distributed locks.

### 7.1. Distributed locks with leases

One loader can acquire a lock for a key, load data, write the cache, and release the lock. Other replicas wait within bounds, re-read the cache, or serve stale if policy permits.

Locks require:

- Key scoping by tenant and namespace.
- Finite lease duration.
- Acquire timeout and retry backoff with jitter.
- Owner tokens so only the owner releases its own lock.
- Handling crashes and lease expiration.

### 7.2. Lease expiration does not mean the old loader stopped

Loader A may pause longer than the lease. The lock expires and Loader B acquires a new lock. When A resumes, both A and B can write to the cache. Without protection, A's stale result can overwrite B's newer result.

Use fencing tokens or monotonically increasing generations. On write, storage accepts only tokens newer than the previously written token. This prevents an expired holder from overwriting after losing its lease.

### 7.3. Never let waiters wait on locks indefinitely

Waiters need an overall deadline. While waiting, they can:

- Re-read the cache at short jittered intervals.
- Return stale within the grace window.
- Reject quickly when the wait budget is exceeded.

Do not poll distributed locks in tight short loops; polling also generates load on the lock service.

### 7.4. Locks do not replace capacity limits

Distributed locks reduce loaders per key, yet thousands of distinct keys can still lock and load concurrently. Global/per-backend concurrency limits and bounded queues are still needed on every replica.

## 8. Failure Handling and Retries

If a loader fails, complete the future exceptionally, remove the in-flight entry, and release the load slot. Leaving a failed future in the registry indefinitely causes all subsequent requests to receive the same error even after the backend recovers.

### 8.1. Do not retry immediately and infinitely inside loaders

Immediate retries when the backend fails can create an unbounded load loop. Use:

- Maximum retry count.
- Exponential backoff and jitter.
- Overall deadline.
- Circuit breakers when dependencies fail consistently.
- Rate limits and concurrency limits.
- Per-service/tenant retry budgets.

### 8.2. Negative caching

If a key genuinely does not exist, cache the not-found result briefly to avoid repeated queries. Negative TTL is usually shorter than valid-data TTL and must consider whether the resource could be created immediately afterward.

Do not cache every exception as not-found. Timeouts, connection resets, overload, and authorization errors have different semantics.

### 8.3. Stale-if-error

If a refresh fails and a stale entry remains within its grace window, you may continue serving stale per policy. Record stale-fallback metrics and raise alerts if stale age grows.

Do not extend the stale window indefinitely across repeated failures. Once max stale age is exceeded, return an explicit error or fallback.

### 8.4. Circuit breakers

When backend errors or latency cross thresholds, a circuit breaker can temporarily block new loaders. While open:

- Serve stale if allowed.
- Return a fallback or overload error.
- Avoid submitting futile tasks to the executor.
- Transition to half-open with bounded probes.

Circuit breakers and single-flight complement each other: one tracks dependency health, the other coalesces requests by key.

## 9. Timeouts, Cancellation, and Waiter Lifecycle

One key may have many waiters yet only one loader. One waiter timing out should not automatically cancel a loader still serving other waiters.

### 9.1. Deadlines for waiters and loaders

Distinguish:

- Waiter deadline: maximum time a caller will wait.
- Loader deadline: maximum time a backend load may run.
- Queue wait budget: how long a task may wait for a worker.
- Stale deadline: until when stale data may still be served.

Compute remaining time from a monotonic deadline. Do not add a fresh timeout on every retry and blow past the SLO.

### 9.2. Canceling one waiter

A caller can cancel its own dependent stage. The shared loader continues for other waiters and can still populate the cache. If zero waiters remain, the application may consider canceling the loader, but must avoid races with arriving waiters and clean up backend resources properly.

### 9.3. Canceling a loader

When a loader times out or the service shuts down, cancel the backend request via the dependency's API. Cancellation is best-effort; ensure connections, response bodies, files, and buffers are cleaned up on every path.

Do not release the load slot solely because a caller timed out if the loader still holds backend resources. Slots must stay bound to the actual loader lifecycle.

During executor shutdown, tasks sitting in the queue may not have run, so the loader's `finally` block never executes. If `shutdownNow()` or an equivalent mechanism returns unstarted tasks, the pool must fail their futures with a shutdown error, remove the exact in-flight entry, and release the corresponding load slots. Never leave queued futures hanging indefinitely after executor shutdown.

## 10. Invalidation Races and Stale Results

A loader can start before cache invalidation, yet finish after invalidation. If the old loader writes its result to the cache after data changed, the cache contains stale data despite invalidation having run.

### 10.1. Generation/version tokens

Each key or namespace has a generation. The loader captures the generation at start. On invalidation, increment the generation. The loader writes to the cache only if the current generation still matches the captured generation.

~~~java
long generation = generations.get(key);
V value = loadFromBackend(key);

if (generations.get(key) == generation) {
    cache.put(key, value);
}
~~~

This snippet illustrates version checking; production needs to ensure comparison and cache write have no race between check and put. Use compare-and-set, version-aware cache entries, or atomic scripts/transactions at the cache backend.

### 10.2. Invalidation and the single-flight registry

Invalidation can:

- Advance the generation so the old loader cannot publish.
- Keep the in-flight future for current waiters while forbidding it from updating the cache.
- Create a generation-specific key for a new loader if immediate loading is required.

Do not blindly delete the in-flight entry and allow old and new loaders to overwrite each other without version control.

## 11. Memory Bounds and Key Cardinality

The single-flight registry holds keys, futures, callbacks, and request contexts until loaders finish. If loaders hang or distinct keys explode, the registry itself becomes a source of heap retention.

Set bounds for:

- Number of distinct in-flight keys.
- Number of waiters per key if protecting callbacks/heap.
- Key and metadata sizes.
- Total request/response bytes currently loading.
- Cache size and entry weight.
- Refresh-ahead queues.
- Tasks waiting on backends.

If keys originate from user input, canonicalize, validate, and bound lengths. Do not store sensitive payloads or large object graphs inside keys.

### 11.1. Cache size by weight

Entry count does not reflect memory usage when values vary in size. Use maximum weight/bytes or entry size estimates, combined with eviction policies and single-value caps.

### 11.2. Avoid capturing request contexts in futures

Future callbacks can capture requests, sessions, or large object graphs. Capture only keys and minimal state. Never attach a full HTTP request context to a loader shared across multiple waiters.

## 12. Controlled Warm-Up and Bulk Refresh

Warm-up can cut cold misses after deploy, but loading all keys concurrently easily overloads the backend.

Practices:

- Select only high-frequency key sets.
- Run in small batches.
- Bound concurrency and pending bytes.
- Add jitter across batches/replicas.
- Pause or throttle when backend latency rises.
- Prioritize live user traffic per policy.

Bulk refreshes need rate limits and checkpoints. If a batch fails, do not immediately restart the entire batch.

## 13. Observability and Alerting

Monitor both the cache and resources to confirm coalescing actually reduces load rather than merely shifting it into queues.

| Metric | Meaning |
|---|---|
| Cache hit/miss ratio | Ratio of accesses served from cache |
| Fresh/stale hits | Counts of fresh vs. stale responses |
| Single-flight joins | Waiters coalesced into existing loaders |
| Distinct in-flight keys | Number of keys currently loading |
| Waiters per key | Key hotness and coalesced request count |
| Loader concurrency | Currently executing loaders |
| Loader queue depth | Tasks waiting in the executor |
| Load-slot utilization | Usage of in-flight key capacity |
| Backend load duration | Time taken to load data |
| Backend calls per key | Backend calls made per key |
| Load rejection count | Tasks rejected due to capacity |
| Timeout/cancellation count | Loads or waiters exceeding deadlines |
| Refresh failures/stale fallbacks | Failed refreshes and stale serves |
| TTL expiration rate | Rate of entry expirations |
| Invalidation count | Frequency of invalidations |
| Cache weight/direct/heap usage | Cache memory and related buffers |
| Backend connection usage | Connection pool slots held by loaders |

### 13.1. Signs of a stampede

- Sudden spike in cache misses alongside backend request rate.
- Multiple concurrent backend calls for a single key.
- Rising backend latency followed by growing executor queues.
- Active connection pool hitting max with rising pending acquisitions.
- Rising timeouts/retries after a batch of keys expires.

### 13.2. Signs single-flight is ineffective

- Low waiter counts despite high traffic to a key.
- Backend calls per key remain nearly equal to request count.
- Inconsistent key normalization across callers.
- Multiple replicas loading the same key without global coordination.
- In-flight entries removed too early or racing.

### 13.3. Signs limits are too tight

- Rising load rejections even though the backend has spare capacity.
- Queue wait consumes most of the deadline.
- Stale age climbs because refreshes cannot acquire slots.
- Cache-miss callers frequently receive overload errors.

Tune based on backend capacity, freshness SLOs, and resource budgets. Do not merely raise semaphores/queues to suppress rejections without checking the backend.

## 14. Example Cache Policy with Stale-While-Revalidate

A cache entry can store `freshUntil` and `staleUntil`. Pseudocode:

~~~java
V get(K key) {
    CacheEntry<V> entry = cache.get(key);
    long now = System.nanoTime();

    if (entry != null && now < entry.freshUntilNanos()) {
        return entry.value();
    }

    if (entry != null && now < entry.staleUntilNanos()) {
        refreshSingleFlight(key);
        return entry.value();
    }

    return loadSingleFlight(key)
            .toCompletableFuture()
            .join();
}
~~~

This is synchronous pseudocode to illustrate the policy. Production code should avoid `join()` on event-loop or non-blocking request threads; use async APIs or deadline-bounded waits. `refreshSingleFlight` must not block the stale-path caller and must go through load admission control.

### 14.1. When the stale window expires

If an entry is past `staleUntil`, callers must no longer receive stale data under this policy. You can:

- Wait for a new single-flight load within the deadline.
- Return an overload error if no load slot is available.
- Use another business-approved fallback.

Do not automatically fall back to unbounded loading when stale expires; that is precisely where stampedes tend to erupt.

## 15. Testing Cache Stampedes

Concurrency tests must verify backend load counts, not just returned results.

Scenarios:

- Hundreds of concurrent requests for one key on miss: only one loader per JVM.
- Thousands of distinct keys missing: in-flight count stays within capacity.
- Executor queue full: tasks are rejected and slots are released.
- Loader fails: future completes exceptionally, entry is removed, and subsequent attempts can retry.
- One waiter cancels: other waiters still receive the result.
- All waiters time out: loader continues or cancels with proper cleanup per policy.
- Identical TTLs across many keys: jitter spreads expirations.
- Stale-while-revalidate: stale returns quickly and only one refresh runs.
- Invalidation occurs while loader is in-flight: stale result does not overwrite the new generation.
- Distributed lock lease expires: old holder cannot publish using an old fencing token.
- Slow backend: queues, timeouts, and circuit breakers keep resources within budget.
- Service shutdown: queued tasks, loaders, and executors stop within deadline.

## 16. Common Mistakes

- **Using a cache without coalescing misses:** concurrent requests hit the backend together.
- **Using only single-flight:** many distinct keys still generate unbounded load.
- **Using unbounded executor queues:** heap retains tasks and callbacks when the backend slows down.
- **Returning the exact same future to all callers:** one caller canceling affects other waiters.
- **Removing by key alone:** an old loader can delete a newer loader's entry.
- **Not releasing semaphore permits on rejection:** capacity leaks.
- **Releasing permits on caller timeout:** the loader is still running and holding backend resources.
- **Using a local lock thinking it protects the cluster:** each replica still runs its own loader.
- **Distributed locks without fencing:** old holders can overwrite newer results.
- **Synchronized TTLs:** many keys expire simultaneously.
- **Unbounded refresh-ahead:** refreshes themselves trigger a stampede.
- **Stale without max age:** stale data is served indefinitely.
- **Caching all exceptions:** transient errors are retained as valid results.
- **Retrying without backoff:** failing backends are amplified.
- **Unversioned invalidation:** old loaders rewrite deleted data.
- **Unbounded in-flight maps:** key cardinality grows the heap.
- **Measuring only cache hit ratio:** ignoring queues, loaders, connections, and pending bytes.

## 17. Controlled Cache Miss Handling Workflow

**1. Lookup cache.** Distinguish fresh, stale within grace window, and expired.

**2. Normalize key.** Use keys accurately representing data and tenant/security boundaries.

**3. Coalesce same key.** Join an existing future or create a single loader.

**4. Admit new key.** Acquire a load slot non-blockingly; if capacity is exhausted, serve stale/fallback or reject.

**5. Submit bounded task.** Executor has bounded workers and queues; rejections must clean up entries and permits.

**6. Bound backend.** Use dedicated bulkheads/rate limits for databases or dependencies.

**7. Enforce deadlines.** Bound queue wait, backend load, and waiter wait under an overall deadline.

**8. Publish with version.** Write to cache only if generation remains valid.

**9. Clean up.** Complete future, remove exact entry, and release load slot only after loader actually ends.

**10. Serve bounded stale.** When refreshes fail, serve stale only within the defined grace window.

**11. Monitor.** Measure in-flight keys, waiters, queues, backend calls, rejections, stale age, and memory.

## 18. Operational Checklist

- [ ] Same-key cache misses are coalesced via single-flight.
- [ ] Single-flight registry bounds distinct in-flight keys.
- [ ] Waiters receive dependent futures or an API preventing cancellation of the shared future.
- [ ] Executors have finite worker counts and queue capacities.
- [ ] Rejections clean up in-flight entries and release load slots.
- [ ] Load slots are released only when loaders finish or cleanup completes.
- [ ] Shutdown cleans up both running loaders and queued tasks in the executor.
- [ ] Backends have dedicated concurrency/rate limits.
- [ ] Queue waits, waiters, and loaders have explicit deadlines.
- [ ] TTL jitter spreads expirations across keys.
- [ ] Stale-while-revalidate has a max stale age and at most one refresh/key.
- [ ] Refresh-ahead/warm-up has batch, concurrency, and rate limits.
- [ ] Distributed coordination uses leases, owner tokens, and fencing when needed.
- [ ] Old loaders cannot overwrite after invalidation.
- [ ] Negative caching applies only to appropriate not-found results.
- [ ] Retries have backoff, jitter, deadlines, and budgets.
- [ ] Cache keys are canonicalized and bounded in cardinality/size.
- [ ] Caches, loaders, executors, connection pools, and memory are monitored.
- [ ] Concurrent misses, failures, rejections, cancellations, and shutdown are tested.

Cache stampedes happen when multiple requests create duplicate loading work or pile onto the backend after misses/expiries. Single-flight coalesces requests per key; bounded executors, in-flight slots, and backend bulkheads bound distinct keys. TTL jitter and stale-while-revalidate reduce synchronized expirations, while deadlines, backoff, version tokens, and metrics keep loaders from consuming unbounded resources or rewriting invalidated data.
