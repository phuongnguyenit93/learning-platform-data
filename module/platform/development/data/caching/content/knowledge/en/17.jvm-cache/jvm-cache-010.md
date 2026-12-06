# Managing Scheduler and Background Task Lifecycles

## Learning Objectives

After this lesson, you can:

- Distinguish a **scheduler** from an **executor** and decide which work is allowed on each thread type.
- Design a cache refresh task's lifecycle from application startup, scheduling, queuing, execution, and retries through graceful shutdown.
- Configure **Caffeine, Spring `TaskScheduler`, `ThreadPoolTaskExecutor`**, and Java `ExecutorService` with explicit thread bounds, queue caps, timeouts, and shutdown behavior.
- Coalesce per-key refreshes via **single-flight**, avoiding spawning thousands of futures or duplicate tasks for the same cache entry.
- Handle failures, rejections, cancellations, hung tasks, periodic task exceptions, and backpressure without exhausting threads.
- Distinguish local single-JVM refreshes from multi-instance coordinated refreshes while protecting against stale workers overwriting newer versions.
- Design startup warmup, rolling deployments, and graceful shutdown without triggering cache stampedes or leaving uncontrolled orphaned tasks.
- Measure queue age, task duration, refresh success/failure, stale versions, heap/GC, and latency to evaluate operational health.

## 1. Why Do Caches Need Background Task Lifecycle Management?

In the **DATA_CACHING** module, caches reduce latency and source load while controlling **correctness, freshness, and capacity**. Many caching strategies rely on work running outside request threads:

- Refreshing entries before expiry (*refresh-ahead*).
- Refreshing when a request reads an entry past its soft TTL (*stale-while-revalidate*).
- Warming a set of hot keys after deployment.
- Receiving invalidation events and evicting or refreshing entries.
- Reconciling versions/generations when an instance missed notifications.
- Cleaning up metadata, retrying failed tasks, and emitting metrics.

If every request spawns a new thread, or every key schedules an unbounded recurring task, systems suffer **thread leaks, bloating queues, GC pressure, refresh storms, and incomplete shutdowns**. Background refreshing meant to relieve the database can end up generating more background load than original request traffic.

A solid design must answer:

1. **Who triggers work?** Requests, timers, events, or a work-distributing scheduler?
2. **Who executes work?** Which threads are permitted to perform I/O, serialization, and cache updates?
3. **How many concurrent tasks?** What are the per-key, per-instance, and cluster-wide limits?
4. **What if tasks fail or queues fill up?** Serve stale if valid, retry, drop refresh, or surface error?
5. **What happens on shutdown?** When to stop accepting work, how long to wait on active tasks, and when to close clients?

## 2. Schedulers and Executors Have Distinct Responsibilities

A **scheduler** decides *when* work should trigger. An **executor** decides *which threads and how many tasks* run it.

```text
                 Scheduler
             "Time to check yet?"
                     |
                     v
        Pick due keys / receive events
                     |
                     v
            Bounded work queue
                     |
                     v
                 Executor
          "Any worker available?"
                     |
                     v
        Refresh / load / update cache
                     |
                     v
       Metrics, outcome, and retry state
```

For example:

- A scheduler ticks every 30 seconds to claim **a bounded batch of due keys** from an index.
- An executor provides 4 workers to query the source and update the cache.
- If the queue is full, non-urgent refreshes can be rejected; stale entries keep serving while still valid.
- Request handlers never spawn threads directly; they read cache or ask a coordinator to schedule a refresh.

### Never Run Long I/O on Scheduler Threads

If a scheduler thread both checks schedules and runs a 5-second database query, every other task scheduled on that thread gets delayed. Use the scheduler only to **dispatch lightweight work**, handing I/O off to a bounded executor.

In tiny systems, both may share one executor, provided you understand that pool and queue carry **both timing and I/O**. For critical or latency-sensitive refreshes, separating scheduler and executor limits blast radius far better.

## 3. Lifecycle of a Refresh Task

A background task should have observable states:

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> SCHEDULED: Scheduled time set
    NEW --> QUEUED: Dispatched immediately
    SCHEDULED --> QUEUED: Due time reached
    QUEUED --> RUNNING: Worker picks up task
    QUEUED --> REJECTED: Queue full / executor closing
    RUNNING --> SUCCEEDED: Loaded and written validly
    RUNNING --> FAILED: Timeout / exception
    RUNNING --> CANCELLED: Cooperative cancellation
    FAILED --> SCHEDULED: Retry with backoff
    FAILED --> DEAD: Retry budget exhausted / permanent error
    REJECTED --> SCHEDULED: Retry later if still needed
    SUCCEEDED --> [*]
    CANCELLED --> [*]
    DEAD --> [*]
```

Not every state needs database persistence. Still, the system must distinguish:

- **Scheduled** but not yet due.
- **Queued** waiting for a worker.
- **Running** on a worker.
- **Rejected** due to capacity limits.
- **Failed** due to source or logic errors.
- **Cancelled** because the entry was invalidated or the app is shutting down.
- **Completed** with the cache updated under a valid version/generation.

If you only keep a boolean `refreshing=true` without timeouts or cleanup, a dead worker or missed callback wedges that key as “refreshing” forever.

## 4. Never Create a Scheduler or Thread per Key

A common anti-pattern:

```java
// DO NOT DO THIS: spawns a brand-new thread on every request
public ProductView get(ProductKey key) {
    new Thread(() -> refresh(key)).start();
    return cache.getIfPresent(key);
}
```

With 5,000 requests for the same key, this spawns 5,000 threads. OS limits, stack memory, context switching, and connection pools collapse quickly.

Another anti-pattern is creating an individual recurring schedule per key:

```java
// DO NOT DO THIS: every key owns an unmanaged infinite schedule
for (ProductKey key : allProducts) {
    scheduler.scheduleAtFixedRate(
        () -> refresh(key), 0, 30, TimeUnit.SECONDS);
}
```

With millions of keys, scheduled tasks and metadata vastly outnumber keys actually read, and many schedules outlive evicted keys.

### A Better Structure

- One scheduler (or a small fixed-size scheduler pool).
- One executor with **bounded workers and bounded queues**.
- An index/list of **keys actually needing refresh**, processed in bounded batches.
- Per-key single-flight so repeated requests never duplicate tasks.
- Completion clears in-flight state and drops references.
- Invalidated/evicted keys unschedule or fail generation checks before running.

You do not need to refresh every Caffeine entry at the exact instant soft TTL ends. Refresh only the **active working set**, unless business rules demand a specific sync job.

## 5. Periodic Scheduling: Fixed Rate vs. Fixed Delay

Java's `ScheduledExecutorService` provides two common periodic modes:

| Mode | Meaning | When Suitable |
| --- | --- | --- |
| `scheduleAtFixedRate` | Executions align to periodic timestamps based on initial schedule | Lightweight tasks needing steady cadence |
| `scheduleWithFixedDelay` | Waits a fixed gap after the previous execution finishes before starting the next | Polling or batch scans where catching up missed ticks is undesirable |
| One-shot `schedule` | Runs once after a specified delay | Backoff retries, individually scheduled refreshes |

Fixed-delay example:

```java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(2);

scheduler.scheduleWithFixedDelay(
    this::dispatchDueRefreshes,
    5,
    30,
    TimeUnit.SECONDS
);
```

This illustrates JDK API usage and is **not production-ready configuration** since shutdown and full error handling are omitted.

### Fixed Rate Does Not Force Workers to Finish on Time

If a periodic task takes 40 seconds on a 30-second cadence, the scheduler cannot force it to finish in 30 seconds. In `ScheduledExecutorService`, successive runs of the same periodic task do not overlap; slow runs delay subsequent ones. However, if the periodic task quickly dispatches a batch to an executor and returns, **executor batches can overlap** whenever worker capacity remains.

### Choose Fixed Delay to Prevent Back-to-Back Polling Piles

An 8-second poll with a 30-second fixed delay starts the next poll 30 seconds after the previous poll completes. This is predictable when each check depends on the prior run's completion.

### Jitter Prevents Multi-Instance Synchronization

If 20 instances boot together and all refresh at second 0, they hammer the source simultaneously. Adding a **bounded random initial delay**, or jittering cadence per instance/key, spreads load. Jitter never replaces concurrency caps and must never violate hard business deadlines.

## 6. Using a Scheduler to Dispatch Bounded Batches

Never scan the entire cache for expired entries on every tick. Use a due-work index or a curated hot-key set:

```java
@Component
public class RefreshDispatcher {
    private final DueKeyIndex dueKeys;
    private final RefreshCoordinator coordinator;

    public RefreshDispatcher(
            DueKeyIndex dueKeys,
            RefreshCoordinator coordinator) {
        this.dueKeys = dueKeys;
        this.coordinator = coordinator;
    }

    @Scheduled(fixedDelay = 30_000, initialDelay = 5_000)
    public void dispatchDueKeys() {
        // Claim only a finite batch; never load all keys into RAM.
        List<ProductKey> batch = dueKeys.claimBatch(200);
        for (ProductKey key : batch) {
            coordinator.requestRefresh(key);
        }
    }
}
```

`DueKeyIndex` is an application abstraction; it might be backed by a local priority queue, Redis sorted set, or durable work queue. Determine whether `claim` is atomic, whether multiple instances can claim the same key, and how recovery works if a process dies mid-claim.

This coordinator only dispatches; never run source I/O directly on the scheduler thread. If `requestRefresh` can block or perform large scans, the scheduler still risks stalling.

### Batch Size and Cadence

Claiming 200 keys every 30 seconds gives a theoretical dispatch rate of:

\[
200/30 \approx 6.67\ \text{keys/sec}.
\]

This is only **dispatch throughput**, not successful refresh throughput. If the source sustains only 5 refreshes/sec, shrink batch/concurrency or lengthen the poll interval; if queues back up, track **queue age** and drop or prioritize keys by importance.

## 7. Executors Must Have Bounded Threads and Bounded Queues

Never use unbounded pools for refreshes. Illustrative JDK setup:

```java
AtomicInteger sequence = new AtomicInteger();
ThreadFactory threadFactory = runnable -> {
    Thread thread = new Thread(
        runnable, "cache-refresh-" + sequence.incrementAndGet());
    thread.setDaemon(false);
    return thread;
};

ExecutorService refreshExecutor = new ThreadPoolExecutor(
    4, 8, 30, TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(500),
    threadFactory,
    new ThreadPoolExecutor.AbortPolicy()
);
```

Here we have 4 core workers, max 8 workers, and a 500-task queue. Numbers must reflect source latency, connection pools, and load budgets—not arbitrary defaults.

### Why Must Queues Be Bounded?

If the source slows down 10x and the app keeps enqueuing endlessly, tasks sit waiting for minutes and execute long after keys were invalidated or hard-expired. Huge queues merely delay failure visibility while retaining objects and futures in heap.

Bounded queues provide **backpressure**:

- Space in queue: accept refresh.
- Queue full: reject or skip non-critical refreshes.
- Requests can still serve stale values if still valid.
- Once hard-expired, the read path must run a bounded load or error out; a full queue is never an excuse to serve stale data past hard deadlines.

### Rejection Policies

`AbortPolicy` throws when capacity is full; the app catches the rejection, records a metric, and schedules a backed-off retry if still needed.

`CallerRunsPolicy` executes the task on the submitting thread. If the caller is a scheduler or HTTP request thread, it turns background work into blocking I/O right on the main path. Use it only when caller behavior is understood and desired.

Never spawn new threads inside a rejection handler; that defeats pool bounds.

## 8. Configuring Executors and Schedulers in Spring

Spring offers `ThreadPoolTaskExecutor` and `ThreadPoolTaskScheduler` to integrate task lifecycles with the application context.

```java
@Configuration
public class CacheTaskConfiguration {

    @Bean(name = "cacheRefreshExecutor")
    public ThreadPoolTaskExecutor cacheRefreshExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("cache-refresh-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }

    @Bean(name = "cacheScheduler")
    public ThreadPoolTaskScheduler cacheScheduler() {
        ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(2);
        scheduler.setThreadNamePrefix("cache-scheduler-");
        scheduler.setWaitForTasksToCompleteOnShutdown(true);
        scheduler.setAwaitTerminationSeconds(20);
        return scheduler;
    }
}
```

When declared as Spring beans, `ThreadPoolTaskExecutor` and `ThreadPoolTaskScheduler` follow Spring lifecycle management. These shutdown settings wait for active tasks up to the configured timeout; verify exact behavior for your Spring version and task types.

Enable scheduling:

```java
@Configuration
@EnableScheduling
class SchedulingConfiguration {
}
```

A dedicated scheduler bean is not mandatory if using Spring's default scheduler, provided you **know which pool runs `@Scheduled`**. Keep long refresh I/O off tiny default scheduler pools.

### Error Handlers for Periodic Tasks

In JDK `ScheduledExecutorService`, an uncaught exception in a periodic execution suppresses all future runs of that periodic task. In Spring schedulers, error handling depends on task type and framework version; never assume “exceptions are auto-logged and the task always keeps running”.

Poll methods should classify errors, log with context, and keep a single key failure from halting an entire batch:

```java
@Scheduled(fixedDelay = 30_000)
public void poll() {
    try {
        dispatchBatch();
    } catch (Exception ex) {
        log.error("Cache refresh dispatch failed", ex);
        metrics.incrementDispatchFailure();
    }
}
```

`dispatchBatch()` must still catch per-key errors or delegate error tracking to the coordinator; the outer catch protects the poll loop from unhandled exceptions without silently swallowing errors without metrics/alerts.

## 9. Single-Flight: At Most One Active Refresh per Key in a JVM

If 1,000 requests read `product:42` past soft TTL, do not enqueue 1,000 tasks. An in-flight registry coalesces requests:

```java
public class RefreshCoordinator {
    private final ConcurrentMap<ProductKey, CompletableFuture<ProductView>>
        inFlight = new ConcurrentHashMap<>();

    private final Executor refreshExecutor;
    private final ProductRepository repository;

    public RefreshCoordinator(
            Executor refreshExecutor,
            ProductRepository repository) {
        this.refreshExecutor = refreshExecutor;
        this.repository = repository;
    }

    public CompletableFuture<ProductView> requestRefresh(ProductKey key) {
        CompletableFuture<ProductView> current = inFlight.get(key);
        if (current != null) {
            return current;
        }

        CompletableFuture<ProductView> promise = new CompletableFuture<>();
        current = inFlight.putIfAbsent(key, promise);
        if (current != null) {
            return current;
        }

        try {
            refreshExecutor.execute(() -> {
                try {
                    promise.complete(repository.load(key));
                } catch (Throwable error) {
                    promise.completeExceptionally(error);
                } finally {
                    inFlight.remove(key, promise);
                }
            });
        } catch (RejectedExecutionException rejected) {
            inFlight.remove(key, promise);
            promise.completeExceptionally(rejected);
        }
        return promise;
    }
}
```

This is an **illustrative pattern**, not a complete production coordinator:

- `inFlight` needs a cap on active keys and proper cleanup on submission rejections.
- Inserting the placeholder into the map before `execute()` avoids races if the task finishes before registration returns.
- On executor rejection, remove that exact placeholder and fail the future so callers do not hang forever.
- Cleanup uses `remove(key, promise)` so an old callback never removes a newer future.
- Repository/client I/O needs its own timeouts; future timeouts alone do not abort sockets/queries.
- Before writing refreshed data into the cache, check `sourceVersion`/generation.
- Sharing a future across callers does not mean every caller must block on it; with SWR, callers can immediately return stale data while the future runs.

### Single-Flight vs. Distributed Locks

Single-flight on `ConcurrentHashMap` coalesces only within **one JVM**. Across 6 instances, up to 6 refreshes per key can still run. When refreshes are expensive and cluster-wide deduplication is needed, add distributed leases or claim work from a shared queue.

Distributed locks introduce their own failure modes: lease expiry does not halt a paused worker, which can still wake up and write. Hence **sourceVersion/CAS/fencing at the write target** remains essential whenever stale writers could corrupt state.

## 10. Caffeine: Internal Refresh and Cache Executor

Caffeine supports expiration and refresh, with clear distinctions:

- `expireAfterWrite`: entry expires after elapsed time since write.
- `refreshAfterWrite`: entry becomes refresh-eligible after a duration; in loading caches, refreshes trigger upon entry access rather than a scheduler sweeping every key to the second.
- `executor`: executor used for async operations per cache config; understand the underlying pool and avoid unbounded or congested shared pools.
- `recordStats`: provides hit/miss/load/eviction counts; does not replace version and source freshness metrics.

`AsyncLoadingCache` example:

```java
AsyncLoadingCache<ProductKey, ProductView> cache =
    Caffeine.newBuilder()
        .maximumSize(50_000)
        .refreshAfterWrite(Duration.ofMinutes(1))
        .expireAfterWrite(Duration.ofMinutes(5))
        .executor(refreshExecutor)
        .recordStats()
        .buildAsync((key, executor) ->
            CompletableFuture.supplyAsync(
                () -> repository.load(key), executor
            )
        );
```

Here `refreshExecutor` is an application-managed bounded executor; `ProductKey`, `ProductView`, and `repository` are application components. Async caches return `CompletableFuture<ProductView>`, so controllers/services must handle deadlines, cancellation, and exceptions properly.

**Never rely on the default common pool unmeasured** for blocking I/O refreshes. `ForkJoinPool` is tuned for specific workloads and is neither a connection pool nor a DB/HTTP bulkhead. Use a dedicated executor and configure timeouts on source clients.

### Failed Refreshes

Caffeine can retain the existing value when a refresh throws instead of overwriting it with an error. However, **hard TTLs, invalidations, and business policies must still be enforced**. Never treat an entry's continued presence as proof it is still allowed to be served.

### Expiration Schedulers Are Not Refresh Schedulers

Caffeine can use a scheduler for expiration maintenance in certain configs. Cleaning expired entries out of internal structures **differs** from proactively reading the source to refresh. Never attach a job sweeping the entire cache just to “refresh everything” when `refreshAfterWrite` and access-driven loading already cover demand.

## 11. Timeouts and Cancellation: Stopping a Future May Not Stop I/O

A refresh task can hang on databases, DNS, HTTP, or Redis. Define explicit deadlines:

```text
refresh deadline:
  queue wait budget       = 500 ms
  source connect timeout  = 300 ms
  source request timeout  = 2 s
  total task budget       = 3 s
```

This is an **example budget breakdown**; tune to actual latency and SLOs.

`CompletableFuture.orTimeout` completes the future exceptionally after the deadline, yet **does not guarantee** underlying blocking JDBC/HTTP calls abort. Therefore:

- Set connect/read/request timeouts on source clients.
- Use cancellation tokens or interrupts where libraries support them.
- Close/cancel queries or HTTP requests via client APIs when available.
- Release semaphores/permits exactly once in `finally`.
- Never mark a task succeeded merely because the caller stopped waiting.
- If a task lost its lease or its generation changed, discard its result upon completion.

### Cancellation Is Cooperative

`Future.cancel(true)` requests interruption/cancellation, requiring executing code to cooperate. A library ignoring interrupts or a request already sent to a remote server can continue running. **Write-time version guards** protect data even when cancellation arrives late.

Never clear an in-flight marker simply because a caller timed out if the background task is still running and might write. If a new task is permitted concurrently, enforce version/generation guards so the older task cannot regress data.

## 12. Retries and Backoff Must Be Separate from Normal Refresh Schedules

Do not retry a failing key on every request or every scheduler tick. Maintain separate retry state:

```text
RefreshState:
  inFlight
  failedAttempts
  lastFailureAt
  nextRetryAt
  lastFailureClass
  lastSuccessAt
```

Example backoff:

\[
delay(n)=\min(30\,000,\;250\times2^{n-1})\ \text{ms}
\]

Add jitter so multiple instances do not retry in lockstep. Cap **attempt counts**, **total event age**, and **concurrent retries**.

| Outcome | Handling |
| --- | --- |
| Transient timeout/5xx | Retry with backoff while entry still needs refresh |
| Version read below floor | Do not `put`; wait for fresh source or route to primary |
| Authoritative 404 / deleted record | Invalidate/tombstone per contract; stop retrying endlessly |
| Schema/deserialization error | Permanent failure for this payload; alert and fix versions |
| Executor queue full | Rejected/backpressure; never spawn extra threads |
| Entry invalidated or stale generation | Cancel/discard task; never write stale result |
| Application shutdown | Stop dispatching, wait within grace period, discard invalid results |

**A failed refresh must never extend hard TTL.** Retry metadata updates; the last successful source fetch timestamp does not.

## 13. Startup and Warmup: Do Not Trigger a Deploy-Time Stampede

When 10 new instances boot simultaneously:

- All Caffeine L1s start empty.
- If each instance warms all 50,000 keys, that fires 500,000 source/L2 reads.
- Even if Redis L2 is warm, 10 instances loading together spike Redis network and CPU.
- If Redis also failed over or deployed a new namespace, the source gets hammered.

### Startup Rules

1. **Never warm the entire dataset by default.** Pick a proven hot set.
2. Wait until connections, configs, and readiness prerequisites stabilize.
3. Apply per-instance initial delays and jitter.
4. Warm in small batches with concurrency and QPS caps.
5. Prioritize high-value keys; skip cold, high-cardinality keys.
6. Warmup failures must back off and retry, never blocking startup indefinitely.
7. Monitor time-to-warm, source QPS, and heap.

### Do Not Gate Readiness on a Full Cache

An application can serve valid requests with a cold L1 as long as L2/source and backpressure handle misses. If readiness blocks until the entire cache warms, deploys can stall or overload the source. Gate readiness on warmup only when **SLOs and architecture explicitly require it**, with hard deadlines and bounded key scopes.

## 14. Graceful Shutdown: Stop Scheduling Before Closing Sources

When a Spring application context stops or a pod receives termination:

1. Stop accepting new requests per readiness/drain policies.
2. Stop creating new refresh schedules and halt polling/dispatching.
3. Stop claiming new work batches.
4. Grant active tasks a bounded grace period to finish cleanly.
5. Cancel remaining tasks cooperatively; never wait forever.
6. Close Redis/database/HTTP clients **after** workers exit or timeout expires.
7. On restart, recover pending work from outboxes/due indexes or recompute; never depend on RAM-only schedules.

Closing Redis clients before stopping the refresh executor triggers cascades of exceptions across active workers. Waiting endlessly on the executor exceeds orchestrator termination windows and triggers a hard kill.

### JDK Executor Shutdown Example

```java
public static void stopExecutor(
        ExecutorService executor, Duration grace) {
    executor.shutdown(); // rejects new tasks, lets queued/active finish
    try {
        if (!executor.awaitTermination(
                grace.toMillis(), TimeUnit.MILLISECONDS)) {
            List<Runnable> neverStarted = executor.shutdownNow();
            // Record metric/log for unstarted task count.
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`shutdownNow` attempts to interrupt active workers and returns queued tasks; it **does not guarantee all running I/O stops**. Tasks must carry client timeouts and validate generation/leases before writing.

### Spring Bean Lifecycle

`ThreadPoolTaskExecutor`/`ThreadPoolTaskScheduler` expose lifecycles and shutdown-wait properties. Verify:

- Which bean submits tasks and which shuts them down.
- Whether the scheduler stops dispatching before the executor stops.
- Whether the executor waits too long for hung tasks.
- Whether Redis/DB clients close prematurely before workers finish.
- Whether periodic tasks keep getting scheduled while the context is closing.

For complex ordering, use `SmartLifecycle` or phased shutdown orchestration rather than relying on arbitrary bean destruction order.

## 15. Periodic Schedules Across Instances: Avoid Duplicate Work

`@Scheduled` in each JVM creates an **independent per-instance schedule**. With 8 replicas polling every minute:

- 8 polls can fire at once.
- Multiple polls can pick identical keys and run redundant refreshes.
- Identical initial delays produce sharp periodic load spikes.

Options:

| Mechanism | Scope | When Appropriate |
| --- | --- | --- |
| Local scheduler + jitter | Each JVM independently | Idempotent work or strictly local working sets |
| Local single-flight | One JVM / key | Coalescing requests/refreshes per instance |
| Distributed lease | Multiple JVMs sharing a resource | Cutting cluster-wide duplicate refreshes, accepting lease failure semantics |
| Durable queue / claim | Partitioned workers | Work needing retries, replay, and backlog visibility |
| Single leader scheduler | One active dispatcher | Global jobs avoiding duplicate dispatch, handling leader failover |

**Distributed locks are not needed for every refresh.** If refreshes are idempotent, cheap, and within source capacity, minor duplication is simpler than coordination overhead. When strictly one cluster-wide refresh is needed, use bounded leases/claims—remembering expired leases do not halt paused old workers.

### Fencing and Versions Still Matter

Worker A acquires a lease, reads v17, and pauses; its lease expires, and worker B refreshes v18; A resumes and puts v17. A plain distributed lock cannot stop A. Writes must pass a **`sourceVersion`/generation guard** at the cache write boundary or authoritative source.

## 16. Avoiding Scheduler Drift and Overlapping Batches

A periodic task starts late due to:

- Too small a scheduler pool.
- Tasks running blocking I/O.
- GC pauses or CPU throttling.
- Saturated dispatch queues.
- A batch taking longer than the schedule period.

Measure **scheduled time → actual start time** to spot drift. Track **queue wait** separately from task execution duration; measuring only worker run time hides queue backlogs.

### Overlap from Asynchronous Dispatch

A scheduler returns fast:

```text
Tick 1: dispatches batch A -> returns immediately
Tick 2: dispatches batch B -> returns immediately
Tick 3: dispatches batch C -> returns immediately

Executor:
  batch A still running
  batch B queued
  batch C keeps piling on
```

Even though the scheduler method itself does not overlap, **dispatched executor batches can pile up**. Enforce:

- An in-flight flag/coordinator per batch or partition.
- Bounded queues and concurrency.
- Skipping keys that already have an active refresh.
- Handling keys invalidated while sitting in queue.
- Halting new batch dispatches whenever backlog exceeds thresholds.

## 17. Propagating Context, Traces, and Sensitive Data

Background tasks run on separate threads and do not automatically inherit request contexts:

- **MDC/log correlation IDs** may disappear on worker threads.
- Security or tenant contexts may not propagate accurately.
- Request-scoped objects become invalid once requests finish.
- Request-thread transaction contexts never travel automatically to executors.

Never capture `HttpServletRequest`, sessions, or tokens inside long-lived tasks. Pass **minimal immutable data** instead:

```java
record RefreshCommand(
    ProductKey key,
    String tenantId,
    long expectedGeneration,
    String correlationId
) {}
```

Workers should authenticate/authorize via service identity and policies rather than relying on expired request contexts. When propagating MDC, use a decorator/wrapper to **set before and clear after** on the worker thread; skipping cleanup leaks prior request contexts into subsequent tasks.

Transactions open on request threads never span async tasks. When tasks must run after commit, emit post-commit commands/events or use an outbox—never share a thread-local transaction.

## 18. Background Tasks Must Tolerate Ambiguous Outcomes

A worker issuing a refresh/cache write that times out may not know whether the server applied it. Therefore:

- Source-read refreshes are usually safe to retry, whereas cache writes must enforce version/generation guards.
- `INCR` commands or business side effects must never retry blindly if they might have executed.
- Outbox events can be delivered more than once; consumers must be idempotent.
- Recording `refreshCompleted` metadata must reflect **verified completion of side effects**, not just Java method return.
- If a worker dies mid-flight, claims/leases must expire or recover cleanly.

For cache refreshes, a useful invariant is **reloading the same `sourceVersion` is safe**, while writing a version below the accepted floor is forbidden. If identical versions carry different payloads, treat it as a source/schema bug or redefine version semantics.

## 19. Backpressure by Key, Source, and Instance

Capping one pool at 8 threads is insufficient if each thread opens 50 concurrent source calls or 100 instances each run 8 threads.

Layer limits across scopes:

| Limit | Scope | Purpose |
| --- | --- | --- |
| Single-flight | One key / JVM | Stops duplicate refreshes per key per instance |
| Per-tenant quota | Tenant or tenant tier | Prevents one tenant from starving refresh capacity |
| Executor worker count | One JVM | Caps execution threads |
| Queue capacity | One JVM | Bounds queued tasks and memory |
| Source semaphore/bulkhead | One source / instance | Caps concurrent DB/API queries |
| Global rate/concurrency | Cluster or partition | Protects source limits during scale-out |
| Retry budget | Key / partition / time window | Prevents retry storms |

Across 20 instances with 8 workers each, theoretical refresh concurrency reaches 160 tasks before counting live request reads. Compare that against connection pools, rate limits, and actual source capacity.

## 20. Metrics and Alerts for Scheduler Lifecycles

| Metric | Question |
| --- | --- |
| `scheduler_last_success_timestamp` | Is polling/scheduling still alive? |
| `scheduler_drift_ms` | How late did tasks start compared to schedule? |
| `refresh_scheduled_total` | How many tasks are being scheduled? |
| `refresh_queue_depth` / `queue_wait_ms` | How long is work backing up in queues? |
| `refresh_inflight` | How many tasks are running right now? |
| `refresh_rejected_total` | Are queues/pools rejecting work? |
| `refresh_success/failure/cancel_total` | What are task outcomes? |
| `refresh_duration_p95/p99` | How slow are sources or workers? |
| `refresh_timeout_total` / `source_timeout_total` | Which layer is timing out? |
| `refresh_retry_attempts` / `retry_age` | Are retries exceeding budget? |
| `refresh_coalesced_requests` | How many requests did single-flight merge? |
| `refresh_stale_write_rejected` | How many stale workers did version/generation guards block? |
| `cache_age_at_serve_ms` / `version_mismatch_rate` | Are background tasks keeping data fresh enough? |
| `executor_active_threads` / `pool_size` | Is the pool saturated continuously? |
| `executor_completed_tasks` | Actual worker throughput |
| `executor_shutdown_duration_ms` | Is shutdown stalling too long? |
| `jvm_heap_used` / `gc_pause_p99` | Are queues/tasks/futures pressuring heap? |
| `origin_qps` / `origin_latency_p99` | Are refreshes overloading the source? |

Tag metrics with low-cardinality dimensions like cache name, task type, outcome, instance/partition, and failure class. Never put unbounded cache keys/`productId`/`userId` in labels. Use sampled traces/logs with correlation IDs to inspect specific keys.

### Recommended Alerts

- Scheduler has had no successful run within the expected window.
- Queue age exceeds budget or queues stay persistently near full.
- Sudden spike in rejections.
- Refresh timeouts/failures rising alongside source p99.
- Worker tasks remaining in-flight past task deadlines.
- Stale-version rejections spiking after deploy or resharding.
- Shutdown exceeding grace period.
- Heap/GC climbing after enabling refresh-ahead or increasing tasks.

## 21. Testing Lifecycles and Controlled Failures

| Test | How to Induce | Condition to Verify |
| --- | --- | --- |
| **Bounded pool** | Submit more than queue + worker capacity | Rejections/backpressure measured; no unbounded threads spawned |
| **Scheduler drift** | Hold scheduler thread past interval | Drift recorded; tasks do not silently vanish |
| **Periodic exception** | Throw inside one poll run | Subsequent runs keep executing per error policy |
| **Single-flight** | 1,000 requests for same key | One local refresh runs; not 1,000 tasks |
| **Many keys** | 100,000 keys past soft TTL | Bounded batch/queue; no per-key schedules created |
| **Refresh timeout** | Source hangs without response | Task finishes within budget; client enforces timeout |
| **Cancel stale task** | Invalidation occurs mid-worker run | Stale worker never writes outdated generation |
| **Rejected refresh** | Queue full while key past soft TTL | Stale entry served only within hard deadline |
| **Retry backoff** | Source returns continuous 503 | Does not retry on every request/tick |
| **Synchronized cluster start** | Boot multiple instances together | Jitter and rate limits spread load |
| **Graceful shutdown** | Stop app while workers refresh | Rejects new tasks, waits boundedly, closes clients in order |
| **Forced shutdown** | Uncooperative task ignores cancel | Shutdown times out cleanly; late results cannot regress cache |
| **Redis unknown outcome** | Script runs yet ACK drops | Retries produce no corrupt side effects |
| **Caffeine refresh failure** | Loader throws exception | Old entry served only within TTL/policy |
| **Replica lag** | Loader reads version below floor | Skips `put`; retries/routes per policy |
| **Tenant isolation** | Two tenants sharing product ID | Tasks/keys never mix contexts |
| **Context leak** | Sequential tasks with different MDCs | Second task never sees first task's correlation/security context |

### Sample Shutdown Test

```text
Given:
    4 active refresh workers
    200 queued tasks
    grace period = 20 seconds
When:
    Application begins shutdown
Then:
    scheduler stops dispatching new batches
    executor rejects new submissions
    in-flight tasks may finish within grace
    remaining tasks are cancelled/interrupted after grace
    Redis/DB clients close after worker shutdown sequence
    late task results cannot overwrite a newer cache generation
```

Do not just assert “Application stopped” in logs. Verify **threads have terminated**, queues are drained/accounted for, connection pools did not close prematurely, and stale tasks cannot write post-shutdown or overwrite newer process generations.

## 22. Practice Exercise: Refresh-Ahead for Product Catalog

A Product API runs **8 Spring instances**, each with Caffeine L1, shared Redis L2, and PostgreSQL Catalog as source of truth. Roughly 20,000 hot products are read heavily. Ops wants proactive refresh before hard TTL expiry:

- L1 soft TTL: 45 seconds.
- Source hard TTL: 5 minutes.
- Refresh executor: 4 core workers, max 8 workers, queue 500 per instance.
- Scheduler: polls a batch of up to 200 keys every 30 seconds.
- Peak request rate: 8,000 req/s.
- Source query p95: 250 ms, occasional 3-second timeouts.

**Events:**

1. All 8 instances boot together after a rolling deployment.
2. Hot key `product42` is hit by 1,000 concurrent requests past soft TTL.
3. Redis stalls for 4 seconds, timing out several refresh tasks.
4. Refresh queue on instance A fills up.
5. Database commits `product42` version 19 and sends invalidation to B, while an old worker on A is still running version 18.
6. Application enters graceful shutdown while A still has 2 tasks in-flight.

**Tasks:**

1. Diagram `scheduler → due key index → bounded queue → executor → source → version guard → cache`.
2. Calculate theoretical max refresh workers across 8 instances; explain why it must be checked against connection pools and source capacity.
3. Estimate theoretical dispatch rate when each instance claims 200 keys / 30s. Why is that not actual successful refresh throughput?
4. Design single-flight so 1,000 same-key requests trigger one local refresh; must stale-tolerant requests wait for the future?
5. When the queue fills, how should refreshes be rejected? Why avoid `CallerRunsPolicy` by default?
6. Explain how to stagger startup warmup across 8 instances and cap aggregate source load.
7. If A's refresh reads v18 while invalidation v19 arrives mid-flight, what prevents A from regressing the cache?
8. If `CompletableFuture.orTimeout` fires, is the underlying JDBC/HTTP call guaranteed to stop? Where must timeouts be configured?
9. On shutdown, what is the shutdown order for scheduler, executor, and Redis/DB clients? What happens if the grace period expires?
10. Specify at least 8 metrics covering scheduler drift, queue age, rejections, in-flight tasks, refresh failures, stale rejections, source QPS, and shutdown duration.
11. Define fault-injection tests before rollout and canary abort criteria.

**Hints:** `8 instances × 8 max workers = 64` cluster-wide refresh workers under this config, excluding request threads and other jobs. Local single-flight coalesces within one JVM only. Full queues trigger backpressure and metrics; stale data may only be served prior to hard deadlines. Stale workers must be rejected by version/generation guards at write time. Graceful shutdown stops dispatching first, waits boundedly on in-flight work, and only then closes clients.

## 23. Production Readiness Checklist

- [ ] Scheduler solely triggers/dispatches; executor runs I/O on a bounded pool.
- [ ] No per-request threads or unmanaged per-key periodic schedules exist.
- [ ] Worker counts, queue capacities, timeouts, rejection policies, and backpressure are explicit.
- [ ] Periodic tasks catch exceptions so future runs continue and metrics/alerts fire.
- [ ] Dispatch batches are finite; never perform uncontrolled full-cache scans.
- [ ] Per-key single-flight cleans up in-flight state matching the exact key/future pair.
- [ ] Local single-flight is never mistaken for cluster-wide coordination.
- [ ] Caffeine async refreshes use an appropriate executor, keeping blocking I/O off the common pool.
- [ ] Retries use exponential backoff, jitter, budgets, and error classification.
- [ ] Queue wait, task duration, future timeouts, and source client timeouts are measured separately.
- [ ] Cancellation is never assumed to automatically abort underlying I/O.
- [ ] Workers enforce version/generation checks before writing; stale tasks never resurrect invalidated entries.
- [ ] Startup warmup uses batching, jitter, and concurrency limits without blocking readiness forever.
- [ ] Scheduler/dispatch stops before executor; executor stops before closing Redis/DB clients.
- [ ] Shutdown grace period is bounded; hung tasks are handled and logged cleanly.
- [ ] Multi-instance runs, full queues, Redis/source failures, failovers, shutdown, and context propagation are tested.
- [ ] Dashboards track scheduler drift, queue age, rejections, in-flight tasks, refresh outcomes, stale rejections, heap/GC, and origin QPS.

## Conclusion

**The scheduler decides when refreshes should run; the executor controls where and under what concurrency limits they run.** Proper lifecycle management prevents thread leaks, unbounded queues, retry storms, scheduler drift, and broken shutdowns. Caffeine provides its own refresh/expiration mechanics, Spring integrates task schedulers and executors with context lifecycles, and Redis helps coordinate across instances without automatically stopping stale workers once leases expire. Use bounded pools, single-flight, backpressure, source-client timeouts, bounded retries, version/generation guards, and ordered shutdown. Validate effectiveness through queue age, task duration, rejections, source QPS, data freshness, heap/GC, and clean recovery across restarts and shutdowns.
