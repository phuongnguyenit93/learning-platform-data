# Bounding In-Flight Data Alongside Cached Data

Caches reduce accesses to databases, remote services, or expensive data sources. Yet a cache is only one part of the memory footprint. During a cache miss, the application also holds request contexts, futures/promises, responses being downloaded, decoding buffers, and temporary objects. When many requests miss or load different keys concurrently, in-flight data can exceed the cached portion.

Bounding resident cache size without bounding concurrent loads can still cause heap or direct memory spikes. Conversely, bounding concurrent load requests while letting the cache retain data indefinitely can still cause memory leaks over time. Both groups must be controlled separately:

- **Cached data:** data already loaded and retained for reuse.
- **In-flight data:** data currently being read, fetched, decoded, transformed, or awaiting consumer completion.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: learning to manage application runtime resources including CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. Learners control allocation and reclamation lifecycles, set timeouts, bound load, monitor JVM/container metrics, and address bottlenecks or leaks. The focus is budgeting both caches and data-loading work so a burst of cache misses does not exhaust runtime resources.

## 1. Two Data Groups, Two Budget Types

~~~text
Request
  |
  v
Cache lookup ---- hit ----> Return cached value
  |
 miss
  v
Admission control
  |
  v
In-flight load: request state + network buffers + response + decode objects
  |
  v
Completed value
  |
  +---- Cache admission ----> Cached data (resident)
  |
  +---- Caller response ----> Consumer
~~~

Budgets to separate:

| Budget | Controls |
|---|---|
| Cache resident budget | Total weight/bytes of cached entries |
| In-flight load budget | Number of distinct-key loads running or queued |
| In-flight byte budget | Payload/buffer bytes currently held by loads |
| Per-key coalescing | Concurrent loads for the same key |
| Waiter/request budget | Number of callers waiting on a load result |
| Executor queue budget | Data-loading tasks waiting for a worker |

Single-flight reduces duplicate work for the same key, but does not limit how many distinct keys miss concurrently. Cache max weight limits resident data, but does not limit responses being decoded. Both mechanisms must be used together.

## 2. Why Can a Bounded Cache Still Exhaust Memory?

Suppose a cache holds at most 256 MiB. During a traffic burst, 500 requests concurrently ask for different keys; each decoded response takes about 2 MiB and all are pending processing. In-flight data alone can reach roughly 1 GiB before a single entry enters the cache.

Objects commonly overlooked:

- HTTP response bodies or database results being materialized.
- Heap/direct `ByteBuffer`s and buffers managed by client libraries.
- Object graphs after decoding/deserialization.
- Futures, callbacks, request contexts, and tracing metadata.
- Retry payloads and data awaiting retry.
- Temporary copies created during decompression, parsing, or transformation.
- Callers waiting on the same future and retaining additional per-caller context.

The cache resident budget does not include all of these objects. They must be measured and bounded at the load pipeline layer.

## 3. Setting an Overall Memory Budget

\[
\text{memory budget}
=
\text{cache resident}
+
\text{in-flight loads}
+
\text{request working set}
+
\text{runtime headroom}
\]

Runtime headroom covers GC, frameworks, thread stacks, metadata, connection pools, logging, and load fluctuations. With direct/off-heap buffers, also account outside the heap:

\[
\text{process memory}
\approx
\text{heap}
+
\text{direct/native}
+
\text{thread stacks}
+
\text{metaspace/code cache}
+
\text{other native}
\]

This is a grouping model for budgeting, not an exact RSS formula; there is shared memory, page cache, and allocator overhead. Use container RSS/working set alongside JVM metrics to verify.

### 3.1. Allocation example

Suppose an application has 2 GiB of usable heap budget after reserving space for baseline and GC headroom. An initial plan for load testing:

| Category | Illustrative budget |
|---|---:|
| Cache resident | 512 MiB |
| In-flight load payloads/decoded objects | 256 MiB |
| Request working set | 512 MiB |
| Framework and runtime objects | 384 MiB |
| GC/variation headroom | 384 MiB |

Numbers are purely illustrative to demonstrate how to partition a budget. Do not assume fixed production ratios; measure retained heap, allocation rate, peak concurrency, and GC behavior.

### 3.2. Count retained memory, not just payload size

A 100 KiB payload entry may also retain keys, map nodes, wrappers, indexes, collections, and referenced object graphs. Even a small object can hold a large graph via field references. Therefore:

- Use weights estimating the retained cost of an entry.
- Measure with heap histograms/heap dumps when verification is needed.
- Do not count the same backing allocation multiple times when multiple views reference it.
- Reserve margin for overhead and weigher inaccuracy.
- Track cache size/weight alongside heap usage.

Cache weight is an admission/eviction mechanism based on an estimation model; it is not an exact absolute heap measurement.

## 4. Bounding Cache by Size or Weight

Limiting entry count is suitable only when entry sizes are relatively uniform. When entry sizes vary, a 10,000-entry cache can hold a few MiB or many GiB.

- **Maximum size:** caps entry count.
- **Maximum weight:** caps total application-estimated weight.

For weight, define a consistent unit such as estimated bytes or cost points. If using bytes, include key/value overhead where measurable; do not call payload length "heap size".

### 4.1. Example with Caffeine

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, CachedDocument> cache = Caffeine.newBuilder()
        .maximumWeight(512L * 1024 * 1024)
        .weigher((String key, CachedDocument value) ->
                Math.max(1, value.estimatedRetainedBytes()))
        .expireAfterWrite(Duration.ofMinutes(10))
        .recordStats()
        .build();
~~~

This example assumes `estimatedRetainedBytes()` returns a positive integer estimating retained bytes without overflowing the `int` type required by `weigher`. The cache library uses weight to make eviction decisions; the estimated value does not strictly include every JVM object header, map node, or shared object. Verify the exact Caffeine API and version used in your project before applying specific configurations.

Do not cache very large objects simply because room remains in entry count. For large data, consider caching metadata or file/object-store references, then streaming payloads when needed.

## 5. TTL, Idle Expiry, and Stale Data

Weight limits do not prevent old entries from lingering if the cache has spare capacity. TTL/expiry defines how long an entry may be retained:

| Policy | Meaning | Appropriate when |
|---|---|---|
| Expire after write | Expires after an interval from write | Data changes over time |
| Expire after access | Expires after an interval without access | Removing infrequently used entries |
| Refresh after write | Eligible for refresh on access after threshold | Stale values acceptable during update |
| Explicit invalidation | Removed on event/update | Syncing with business events is required |

TTL is not a guarantee that an entry is freed at the exact millisecond; many caches run maintenance on a schedule or during operations. Even so, expiry establishes a logical age bound for entries.

### 5.1. Jittering TTL to avoid synchronized expiry

If thousands of keys are cached at the same time with identical TTLs, they can expire together and trigger a cache stampede. Add jitter:

\[
TTL_{actual}=TTL_{base}+\text{random}(-j,+j)
\]

Or pick a random TTL within a controlled range. Do not apply jitter if business rules require an exact hard freshness deadline; in that case, design refresh/admission around explicit deadlines.

## 6. Bounding In-Flight Data Loads

Cache misses must go through admission control before launching expensive work:

1. Check the cache.
2. Look for an already running load for the same key.
3. If none exists, reserve a load slot and byte budget.
4. Enqueue the task in a bounded executor.
5. Read and decode data in bounded chunks.
6. Insert the result into the cache if admitted.
7. Complete the future and release the load slot/byte reservation.

Never use an executor with an unbounded queue. If the backend slows down, queued tasks retain request contexts, keys, and sometimes buffers. Queues must have capacity, deadlines, and a rejection policy.

### 6.1. Bounding concurrent loads

~~~java
Semaphore loadSlots = new Semaphore(64);

if (!loadSlots.tryAcquire()) {
    throw new ServiceOverloadedException("Too many cache loads in flight");
}

try {
    loaderExecutor.execute(() -> {
        try {
            loadAndPublish(key);
        } finally {
            loadSlots.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    loadSlots.release();
    throw new ServiceOverloadedException("Loader queue is full", rejected);
}
~~~

This example caps slots across both running tasks and tasks accepted into the executor queue. `loaderExecutor` must still have a bounded queue; the semaphore should be sized appropriately for workers plus desired queue slots. If submission succeeds, the worker releases the permit in `finally`; if the executor rejects before accepting the task, the submitter releases the permit.

Do not acquire the permit inside the worker after the task has already entered the queue if your goal is to bound queued tasks as well. Doing so still lets the queue grow unbounded before workers start.

### 6.2. Bounding bytes currently loading

A per-task semaphore does not stop a single response from consuming 500 MiB. For large payloads, reserve a byte budget before reading or materializing data:

- Cap maximum response size.
- Read in fixed-size chunks.
- Reserve total bytes before buffering chunks, or increment reservations per chunk.
- Stop reading when budget is exhausted and resume when consumers free space.
- Release reservations on every success/failure/cancellation path.

If response size is unknown upfront, use incremental reservation and abort or stream to disk when over budget. Never wait until the entire payload is downloaded before checking size.

## 7. Single-Flight: One Load per Key

When a key expires, many requests can miss simultaneously and call the backend together. Single-flight merges same-key requests into a single load:

~~~text
Request A --\
Request B ----> in-flight map[key] ---> one loader ---> shared result
Request C --/                              |
                                           v
                                      cache.put(key)
~~~

Single-flight reduces duplicate requests, but does not replace a global load limit. A thousand distinct keys can still trigger a thousand loads without admission control.

### 7.1. Contract of the in-flight map

- The map holds futures only for currently running/queued loads.
- When a load ends, the entry is removed even on failure.
- Callers for the same key receive the outcome of the same operation.
- One caller canceling its own wait must not automatically cancel the shared load for other callers.
- Both the in-flight map and waiter counts must be bounded or subject to admission control.
- The cache must be re-checked around load registration to avoid duplicates when a load just finished.

### 7.2. Single-flight example with CompletableFuture

~~~java
final class CachedLoader<K, V> {
    private final Cache<K, V> cache;
    private final ConcurrentHashMap<K, CompletableFuture<V>> inFlight =
            new ConcurrentHashMap<>();
    private final Semaphore loadSlots = new Semaphore(64);
    private final Executor loaderExecutor;
    private final Function<K, V> loader;

    CachedLoader(Cache<K, V> cache,
                 Executor loaderExecutor,
                 Function<K, V> loader) {
        this.cache = cache;
        this.loaderExecutor = loaderExecutor;
        this.loader = loader;
    }

    CompletableFuture<V> get(K key) {
        V cached = cache.getIfPresent(key);
        if (cached != null) {
            return CompletableFuture.completedFuture(cached);
        }

        CompletableFuture<V> candidate = new CompletableFuture<>();
        CompletableFuture<V> shared = inFlight.putIfAbsent(key, candidate);
        if (shared != null) {
            return shared.thenApply(value -> value);
        }

        cached = cache.getIfPresent(key);
        if (cached != null) {
            inFlight.remove(key, candidate);
            candidate.complete(cached);
            return candidate.thenApply(value -> value);
        }

        if (!loadSlots.tryAcquire()) {
            inFlight.remove(key, candidate);
            candidate.completeExceptionally(
                    new ServiceOverloadedException("Load capacity exhausted"));
            return candidate.thenApply(value -> value);
        }

        Runnable task = () -> {
            V value = null;
            Throwable failure = null;
            try {
                value = loader.apply(key);
                cache.put(key, value);
            } catch (Throwable loadFailure) {
                failure = loadFailure;
            } finally {
                loadSlots.release();
                inFlight.remove(key, candidate);
            }
            if (failure == null) {
                candidate.complete(value);
            } else {
                candidate.completeExceptionally(failure);
                if (failure instanceof Error error) {
                    throw error;
                }
            }
        };

        try {
            loaderExecutor.execute(task);
        } catch (RejectedExecutionException rejected) {
            loadSlots.release();
            inFlight.remove(key, candidate);
            candidate.completeExceptionally(
                    new ServiceOverloadedException("Loader queue is full", rejected));
        }

        return candidate.thenApply(value -> value);
    }
}
~~~

This is an illustrative single-flight example; add exception types, imports, timeouts, byte reservations, and application-specific policies. `loaderExecutor` must be bounded. The permit is acquired before submission so it bounds both active loads and tasks accepted into the queue. The executor rejection branch releases the permit immediately because the task never runs and its `finally` block is not invoked.

Returning a dependent future allows each caller to cancel its own wait without directly canceling the shared `candidate`. However, if all callers depart, the shared load still continues; define a policy deciding whether to let the load finish to warm the cache or cancel when zero waiters remain. Do not cancel the underlying load before confirming no consumers still depend on it.

The code catches `Throwable` to guarantee the shared future completes and cleanup runs; `Error` is rethrown after exceptional completion. In real systems, define clearly how fatal errors are reported and stop accepting new load if the JVM is in an unsafe state.

## 8. Cache Stampedes and Concurrent Refreshes

A cache stampede occurs when a popular entry expires or gets evicted, causing many requests to reload simultaneously. Per-key single-flight is the foundational mitigation. Others include:

- TTL jitter to spread expiration times.
- Refreshing ahead of expiry when stale data is tolerable.
- Background refreshes with concurrency limits.
- Stale-while-revalidate: returning the old value within a stale window while refreshing in the background.
- Negative caching for "not found" results with short TTLs.
- Admission control for rarely accessed keys.

Do not retain stale data indefinitely. Define stale windows, version/freshness semantics, and handling when refreshes fail.

### 8.1. Negative caching

If a key does not exist, repeated requests can continually query the backend. Absence results can be cached with a short TTL. Distinguish:

- "Not found" is a valid cacheable result.
- Timeouts, permission denied, or backend unavailable are not "does not exist".

Do not cache transient errors as absence; otherwise the backend may recover while the application continues returning wrong results for the duration of the TTL.

## 9. Admission Policy: Not All Data Deserves Caching

Cache admission decides which entries are allowed to occupy the resident budget. If every single-use key is cached, scan traffic across millions of keys can evict hot data.

Policies may include:

- Caching only after a second access or sufficient frequency.
- Skipping entries exceeding max weight.
- Caching small metadata instead of large payloads.
- Using tenant quotas or namespace budgets.
- Separating caches for data with different freshness/SLA requirements.
- Using admission frequency sketches or cache library policies.

Do not put a very large object into the cache simply because it showed up in one request. If large payloads have low reuse, streaming from origin or storing in object storage is usually more appropriate.

## 10. Cache Keys and Multi-Tenant Isolation

Cache keys must include every factor affecting the result: tenant, authorization scope, locale, version, or relevant query parameters. A key missing tenant or permission dimensions can return another user's data.

At the same time, one tenant must not consume the entire cache or in-flight load budget. You can enforce:

- Per-tenant resident weight quotas.
- Per-tenant concurrent load limits.
- Per-tenant waiter/request limits.
- Fair scheduling across tenants.
- A global hard cap as the final safeguard.

If using multiple separate caches, sum their capacities. Multiple caches each with their own max weight can add up beyond the process memory budget.

## 11. Long-Lived Data and Cache Invalidation

Resident cache entries have lifetimes longer than a request. Define clearly:

- Who is permitted to invalidate?
- Do source data updates emit events?
- Do entries carry versions or generations?
- Can an old load finishing late overwrite newer data?
- If cache refresh fails, how long is a stale value kept?

A common race:

1. Load A starts reading version 1.
2. Database updates to version 2 and the cache is invalidated.
3. Load B reads version 2 and caches the new value.
4. Load A finishes late and overwrites the cache with version 1.

Mitigations include version/generation checks on publish, versioned compare-and-set, or forbidding old loads from writing if the generation changed. Invalidation must coordinate with the in-flight map; deleting a cache entry without controlling active loads can let an old load bring stale data back.

## 12. Do Not Let Callers Retain Cached Values Too Long

Eviction from the cache only removes the reference owned by the cache. If a caller stores the value in a field, session, or another collection, the object stays alive. Cache max weight does not bound references held outside the cache.

Avoid:

- Storing cached values in unbounded singleton collections.
- Returning mutable objects and letting callers mutate the cached copy directly.
- Keeping large snapshots in requests/sessions longer than necessary.
- Caching object graphs referencing short-lived requests, classloaders, or resources.

Prefer immutable cached values or copying DTOs when callers need mutation. If an object owns resources such as streams, file handles, or buffer leases, do not put it directly into a cache unless the cache manages that resource lifecycle.

## 13. TTL Does Not Replace Weight Limits

TTL bounds entry age; weight bounds resident data volume. A cache with a 10-minute TTL can still receive millions of entries within 10 minutes under high request rates. A cache with a max weight but no expiry can retain rarely used entries until evicted.

Often you need to combine:

- Maximum weight/size to hard-bound resident cache per policy.
- Expiry to limit data age.
- Admission to prevent scan pollution.
- Invalidation for early business updates.
- Refresh to reduce cache miss bursts.

If data must always be fresh, do not enable stale-while-revalidate merely because it lowers load. Freshness is a business constraint that must be honored.

## 14. Metrics to Monitor

| Group | Metric |
|---|---|
| Cache | Estimated weight, entry count, hits/misses, evictions, expirations |
| Load | In-flight distinct keys, active loads, queued loads |
| Waiters | Callers waiting per key, total waiter count |
| Memory | In-flight bytes, decoded bytes, heap/direct memory |
| Latency | Load duration, cache lookup latency, waiter duration |
| Failure | Load errors, timeouts, rejections, cancellations |
| Refresh | Refresh successes/failures, stale response count |
| Admission | Rejected loads, oversized entries, tenant quota rejections |
| Backend | Request rate, latency, connection pool wait, error rate |

Monitor cache hit ratio alongside backend load and latency; a high hit ratio does not guarantee safe memory. A cache can hit well while holding huge entries. Conversely, rising misses can rapidly increase in-flight bytes and backend concurrency.

Do not use raw cache keys or tenant IDs as metric labels if cardinality is high. Use stable cache names, workload classes, and error categories; use sampled traces/logs to investigate specific keys.

## 15. Procedure for Investigating Memory Growth During Cache Misses

1. Check heap, direct memory, and container RSS at the same time.
2. Check cache estimated weight, entry count, evictions, and expirations.
3. Measure in-flight distinct keys, active/queued loads, and in-flight bytes.
4. Inspect response sizes and decoded object sizes by percentile.
5. Check whether single-flight properly coalesces same-key requests.
6. Verify executor queues are bounded and have a rejection policy.
7. Look for retry queues, waiters, and long-lived request contexts.
8. Check whether cache admission accepts large payloads or key scans.
9. Check whether old loads overwrite newer data after invalidation.
10. Reduce load concurrency/admission if memory or backends are overloaded.
11. Verify in-flight bytes drop after completion/failure/cancellation.
12. Verify resident cache stays within weight budget and stale entries are removed per policy.

If heap dumps show no growth while RSS/direct memory climbs, check loader/client-library native/buffer allocations. If heap grows alongside future/waiter counts, look for pipelines holding request contexts or unconsumed results.

## 16. Load Testing Cache and In-Flight Budgets

A test suite should include these scenarios:

1. Warm cache with hot/cold key distributions.
2. Burst of many requests for the same missing key.
3. Burst of many distinct keys missing simultaneously.
4. Simultaneous expiration of many popular entries.
5. Slow or failing backend while many loads wait.
6. Large responses, small responses, and responses exceeding max size.
7. Full executor queue with task rejections.
8. Caller timeouts/cancellations while shared loads continue running.
9. Invalidation occurring while an old load is in flight.
10. Multiple tenants competing for resident and load budgets.

Measure peak heap/direct memory, in-flight bytes, active loads, waiter count, cache weight, backend concurrency, p95/p99 latency, and rejections. After the burst ends, verify in-flight count/bytes return to baseline and resident cache stays within budget.

## 17. Common Mistakes

1. **Bounding only resident cache:** responses being fetched can still exhaust memory.
2. **Bounding only load count:** a single huge response can consume excessive bytes.
3. **Single-flight without bounding distinct keys:** thousands of distinct keys still spawn thousands of loads.
4. **Unbounded executor queues:** queued tasks retain request contexts and memory.
5. **Reading the entire response before checking size:** memory is already allocated prior to admission checks.
6. **Relying solely on TTL:** high rates of new keys can fill the cache very quickly.
7. **Using only maximum size:** varying entry sizes make memory unpredictable.
8. **Treating weight as exact heap size:** object overhead and retained graphs may be missed.
9. **Caching backend errors as absence:** produces wrong results after backend recovery.
10. **Letting one caller cancel the shared future:** breaks loads other callers await.
11. **Not removing in-flight entries on failure:** keys get stuck in a loading state.
12. **Not handling executor rejections:** permits or futures can leak.
13. **Synchronized refreshes:** triggers cache stampedes.
14. **Old loads writing after invalidation:** newer data overwritten with stale values.
15. **Equating eviction with immediate GC:** callers may still hold references.
16. **One tenant consuming the entire cache/load budget:** other workloads suffer starvation.

## 18. Checklist for Bounding Caches and In-Flight Data

- Cache has an appropriate maximum size or maximum weight.
- Weight reflects estimated retained cost and includes headroom.
- TTL/expiry and invalidation align with freshness semantics.
- Admission policy handles oversized entries and scan pollution.
- Same-key single-flight is enabled.
- Distinct in-flight loads are bounded.
- In-flight bytes and maximum response sizes are bounded.
- Loader executor has a bounded queue and rejection policy.
- Permits are reserved before submission and released on success/failure/rejection.
- Caller cancellation does not accidentally cancel shared loads.
- Retries/refreshes have concurrency, deadline, and byte budgets.
- Invalidation coordinates with in-flight loads/versions to avoid stale overwrites.
- Cache keys preserve tenant and authorization scopes.
- Quotas/fairness exist when multiple tenants share a cache.
- Cache weight, in-flight bytes, waiter counts, heap, and direct memory are monitored.
- Load tests cover same-key bursts, distinct-key bursts, slow backends, and cancellations.
- Post-load, resident cache and in-flight usage return to expected limits.

Cached data and in-flight data are two distinct portions of the memory footprint. When the cache has weight/expiry limits, the load pipeline has single-flight and admission control, responses are bounded by bytes, executor queues are bounded, and all permits are released along every exit path, the application reuses data effectively without letting cache-miss bursts exhaust heap, off-heap memory, threads, and connections.
