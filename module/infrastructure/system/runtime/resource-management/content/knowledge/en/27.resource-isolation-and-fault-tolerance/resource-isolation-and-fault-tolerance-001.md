# Bulkhead by Downstream and Workload Class

## Objectives

A service often calls multiple dependencies and processes multiple types of work concurrently. If all requests share the same thread pool, queue, connection pool, or concurrency limit, a slow dependency can consume all workers and cause healthy dependencies to stop serving requests as well. A large batch job can monopolize workers needed by interactive requests. A failing downstream dependency can trigger a cascading failure across the entire service.

A bulkhead partitions capacity into independent regions so that a failure or high load in one region cannot exhaust the resources of another. It must be designed by both dependency and workload class, while also setting limits for each region and for the entire process.

After completing this lesson, learners can:

- Explain the bulkhead principle and its isolation scope.
- Choose between a semaphore bulkhead and a thread-pool bulkhead.
- Partition resources by downstream dependency and workload class.
- Design bounded queues, queue wait limits, and rejection policies.
- Manage permits across timeouts, cancellations, exceptions, and async completion.
- Size capacity based on downstream quotas, replica counts, and fan-out.
- Distinguish bulkheads from rate limiters, timeouts, and circuit breakers.
- Maintain fairness across tenants and workload classes.
- Avoid creating too many pools that fragment capacity.
- Monitor saturation, queueing, rejection, and downstream latency.

The examples use Java concurrency APIs and pseudocode. Always check the contract of the HTTP client, JDBC driver, executor, and framework in use; the moment a `Future` completes does not always mean the transport has released all resources.

## 1. Cascading Failures from Shared Resources

Suppose an API calls three dependencies:

- A database to read state.
- A search service to look up data.
- A payment provider to confirm payments.

If all three share a single thread pool of 40 workers, a slow search service can cause all 40 workers to wait on search. Payment requests and database queries have no workers left to run, even though those two dependencies are still healthy.

Similarly, if batch exports and interactive requests share one queue, a large export burst can fill the queue and cause interactive requests to be rejected or wait too long.

A bulkhead limits the blast radius: search workers and queues have their own cap; payment has its own cap; batch has its own capacity. When search saturates, the remaining capacity can still serve other work.

## 2. The Bulkhead Principle

Bulkhead takes its idea from watertight compartments on a ship: one flooded compartment does not cause the entire ship to lose buoyancy. In a service, each compartment is a bounded and independently managed portion of capacity.

~~~text
                    Incoming requests
                           |
                    Global admission
                           |
          +----------------+----------------+
          |                |                |
          v                v                v
    Payment pool      Search pool       Database pool
    cap + queue       cap + queue       cap + queue
          |                |                |
          v                v                v
    Payment API       Search API        Database
~~~

A bulkhead does not make a dependency faster. It limits the number of operations allowed to occupy resources and prevents one region from consuming another region's capacity.

## 3. What Does a Bulkhead Isolate?

Depending on the implementation, a bulkhead can limit:

- The number of in-flight operations to a dependency.
- The number of workers dedicated to a type of blocking I/O.
- The number of tasks allowed to wait in a queue.
- The number of open connections or streams.
- The number of jobs in a workload class.
- The number of bytes or payloads currently held.

A bulkhead only isolates the resources it manages. A separate thread pool does not automatically limit the number of connections if the client creates connections outside the pool. A separate semaphore does not automatically limit queueing if callers still enqueue work into another queue.

## 4. What a Bulkhead Does Not Automatically Isolate

Separate pools still share the process and host:

- CPU cores.
- Heap and garbage collector.
- Direct/native memory.
- File descriptor and socket budgets.
- Network bandwidth.
- Container memory and CPU quotas.
- Garbage collection pauses and safepoints.

If the search pool allocates many objects or uses excessive CPU, it can still impact the payment pool even though the thread pools are separated. You also need a global resource budget, per-request work limits, and container limits.

A bulkhead is one layer of protection in a load-limiting system, not a complete sandbox.

## 5. Choosing Isolation Boundaries

Good boundaries usually align with a dependency or a group of tasks with distinct resource characteristics.

| Boundary | Example | Goal |
| --- | --- | --- |
| By downstream | Payment, search, database | A slow dependency does not consume workers of other dependencies |
| By workload | Interactive, batch, background | Batch jobs do not starve interactive requests of workers |
| By resource | CPU-bound, blocking I/O | Workloads with different behaviors do not compete for the same workers |
| By priority | Critical, normal, best-effort | Protect critical work |
| By tenant class | Shared, premium, internal | Reduce noisy neighbors |

Do not create a separate pool for every URL or every user if the workloads share the same characteristics. Too many pools fragment capacity and complicate operations.

## 6. Semaphore Bulkhead

A semaphore limits how many operations can cross a boundary concurrently. It fits well when:

- The client is already asynchronous and does not need a dedicated thread pool.
- You need to limit concurrent calls to a downstream dependency.
- You want to protect a connection pool or a dependency's quota.
- You want to reject early when saturated.

Example:

~~~java
Semaphore searchPermits = new Semaphore(24);

SearchResult search(Query query) throws Exception {
    if (!searchPermits.tryAcquire()) {
        throw new BulkheadFullException("Search capacity is full");
    }
    try {
        return searchClient.search(query);
    } finally {
        searchPermits.release();
    }
}
~~~

The permit is acquired before calling the dependency and released in `finally` after the operation finishes. If the call blocks, the calling thread blocks; a semaphore does not create dedicated workers.

## 7. Bounded Permit Waiting

You can allow a short wait instead of rejecting immediately:

~~~java
boolean acquired =
    searchPermits.tryAcquire(50, TimeUnit.MILLISECONDS);

if (!acquired) {
    throw new BulkheadFullException("Search bulkhead timed out");
}

try {
    return searchClient.search(query);
} finally {
    searchPermits.release();
}
~~~

The permit wait time must fit within the request's overall deadline. Do not grant 50 ms at every layer if the request only has 20 ms remaining.

If the request deadline expires while waiting for a permit, stop waiting and do not start downstream work.

## 8. Semaphore Fairness

A semaphore can be constructed in fair mode:

~~~java
Semaphore permits = new Semaphore(24, true);
~~~

A fair semaphore prioritizes threads that have been waiting longer according to the semaphore's queue order. This can reduce starvation, but adds scheduling overhead and does not guarantee fairness across tenants or request classes.

Note: Java `Semaphore`'s non-waiting `tryAcquire()` does not honor the fairness setting; only `acquire` or timed `tryAcquire` calls enter the fair queue. If strict fairness is required, do not assume every admission path guarantees FIFO ordering.

Semaphore-level fairness is different from scheduler-level fairness. If you must ensure tenant A does not consume all permits, you need per-tenant quotas or a per-tenant scheduler.

Choose fair or non-fair based on benchmarks and latency requirements. Do not assume a fair semaphore is a complete solution for noisy neighbors.

## 9. Releasing Permits at the Right Time in Async Operations

With asynchronous clients, you do not hold a thread waiting for the response. The permit must be released when the operation actually finishes:

~~~java
CompletableFuture<Response> sendAsync(Request request) {
    if (!permits.tryAcquire()) {
        CompletableFuture<Response> rejected = new CompletableFuture<>();
        rejected.completeExceptionally(
            new BulkheadFullException("Dependency is saturated")
        );
        return rejected;
    }

    try {
        CompletableFuture<Response> upstream =
            client.sendAsync(request);

        return upstream.whenComplete((response, failure) ->
            permits.release()
        );
    } catch (RuntimeException | Error failure) {
        permits.release();
        throw failure;
    }
}
~~~

This example assumes the client's `Future` only completes when the transport has finished the operation and released the resource the permit protects. If the `Future` completes immediately when the caller cancels while the socket/request is still running, do not use that callback to release the permit early; attach the permit release to the callback/lifecycle event indicating the transport has actually finished.

If the client throws a synchronous exception before returning a `Future`, the `catch` block must release the permit. If the `Future` has already been created, the completion callback is responsible for releasing the permit. Each permit must be released exactly once.

## 10. Caller Timeout Does Not Automatically Free the Bulkhead

A request may time out while the downstream operation is still running. If the permit is released when the caller stops waiting, the service can launch new operations while old operations still occupy connections or downstream capacity.

Distinguish between:

- Caller timeout: the caller is no longer waiting for the result.
- Cancellation requested: the application has requested cancellation of the operation.
- Operation terminated: the operation has actually stopped and released its resources.

Because a permit represents occupied resources, it must usually be held until the operation terminates. If the transport supports cancellation and confirms the operation has stopped, the permit can be released in that lifecycle callback.

## 11. Thread-Pool Bulkhead

A thread-pool bulkhead uses a dedicated executor for a dependency or workload. It isolates:

- The number of workers allowed to run.
- The queue of waiting tasks.
- Rejection when both workers and queue are full.
- Thread context and lifecycle for that group of work.

Example:

~~~java
ThreadPoolExecutor searchExecutor = new ThreadPoolExecutor(
    12,
    12,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(48),
    namedThreadFactory("search-bulkhead-"),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

The pool has at most 12 workers and a queue of at most 48 tasks. When both workers and queue are full, `AbortPolicy` throws `RejectedExecutionException` so the caller can handle the admission failure.

Do not use an unbounded queue for a bulkhead. An unbounded queue merely delays rejection and can retain many request contexts, payloads, or buffers on the heap.

## 12. Why Not Use Executors.newFixedThreadPool by Default?

`Executors.newFixedThreadPool()` uses a fixed number of threads, but its default queue is unbounded. If the submission rate exceeds the processing rate, the queue can grow indefinitely.

A stable thread count does not mean stable memory. Tasks in the queue can retain:

- Request bodies.
- Closures and object graphs.
- Trace contexts.
- Buffers.
- Futures and callbacks.
- Tenant/request metadata.

Use `ThreadPoolExecutor` with a bounded queue to have explicit limits and an observable rejection policy.

## 13. How ThreadPoolExecutor Uses Core, Queue, and Max

With `ThreadPoolExecutor`:

1. If the worker count is less than `corePoolSize`, the executor creates a new worker.
2. Once `corePoolSize` is reached, the executor tries to enqueue the task.
3. If the queue is full, the executor creates additional workers up to `maximumPoolSize`.
4. If no worker can be created and the queue is full, the task is rejected.

When `corePoolSize` equals `maximumPoolSize`, the executor runs a fixed number of workers and rejects new tasks once the queue is full.

If the queue is large, the executor may keep queueing tasks instead of creating workers up to max; this affects latency. Choose `core`, `max`, and queue capacity as a combined parameter set, not independently.

## 14. Bounded Queues and Queue Wait Budgets

Queues absorb short bursts, but they also increase latency. If a task waits longer than the request's deadline, running it afterward only wastes resources.

Define:

- Maximum queue size.
- Maximum queue wait.
- Request deadline.
- Task expiry behavior.
- Rejection policy.

When a worker dequeues a task, the task should check the deadline before calling downstream. If the deadline has expired, skip the work and complete the future with a timeout.

~~~java
searchExecutor.execute(() -> {
    if (deadline.isExpired()) {
        result.completeExceptionally(
            new TimeoutException("Expired while queued")
        );
        return;
    }
    runSearch(result);
});
~~~

An expired task can still sit in the queue until a worker dequeues it, unless the executor has an appropriate remove/cancel mechanism. When queue wait is critical, support removing cancelled tasks or use an expiration-aware scheduler/queue.

## 15. Choosing a Rejection Policy

The rejection policy determines behavior when a pool has no remaining capacity:

| Policy | Behavior | Risk |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Caller must handle it explicitly |
| `CallerRunsPolicy` | Submitting thread runs the task itself | Can block request/event loop threads |
| `DiscardPolicy` | Silently drops the task | Silent work loss, hard to detect |
| `DiscardOldestPolicy` | Drops the head of the queue and retries submission | Can drop old tasks and break fairness |

`AbortPolicy` is usually the easiest to observe and handle on the request path. `CallerRunsPolicy` sometimes creates natural backpressure, but do not use it on event-loop threads or threads that must stay responsive.

Do not silently drop tasks for critical business work. If best-effort tasks are allowed to be dropped, record metrics and define the semantics clearly.

## 16. Isolating by Downstream

Each dependency has its own latency, quota, and failure mode. You can create separate bulkheads:

| Dependency | Bulkhead | Additional limits |
| --- | --- | --- |
| Payment API | Semaphore or dedicated executor | Request rate, timeout, circuit breaker |
| Search service | Dedicated executor for blocking client | Queue cap, query cost, response size |
| Database | Connection pool and concurrency cap | Query timeout, transaction duration |
| Object storage | Async semaphore | Upload/download bytes, in-flight transfers |
| Identity provider | Small dedicated pool | Timeout, cache, retry budget |

Not every dependency needs both a semaphore and a thread pool. Choose the right primitive for the execution model.

## 17. Isolating by Workload Class

Workloads have different goals and behaviors:

- Interactive: low latency, short deadlines.
- Batch: high throughput, long execution time.
- Background: can be deferred or dropped according to policy.
- Maintenance: cleanup, compaction, refresh, and housekeeping.
- Critical: essential work that requires reserved capacity.

~~~text
Incoming work
     |
     +---- Interactive pool ----> short request path
     |
     +---- Batch pool ----------> bulk processing
     |
     +---- Background pool -----> best-effort jobs
     |
     +---- Maintenance pool ----> cleanup / refresh
~~~

Separating workloads prevents batch jobs from taking interactive workers. However, the total workers, queues, and resource caps across all pools must stay within the process budget.

## 18. Reserved Capacity and Fairness

If all workloads share one pool, batch work can fill the queue before interactive requests arrive. You can reserve capacity specifically for interactive or critical workloads.

Illustrative example on a single service:

| Workload | Worker cap | Queue cap |
| --- | ---: | ---: |
| Interactive | 16 | 32 |
| Batch | 4 | 8 |
| Background | 2 | 4 |
| Maintenance | 1 | 2 |

These numbers are only examples. Pools might not run all workers at all times; the maximum total worker count and stack memory still need to be counted in the budget.

Reserved capacity protects critical work, but can leave workers idle while another workload is rejected. Work-conserving sharing is more complex and requires a scheduler with explicit policies.

## 19. Avoiding Too Many Pools

One pool per endpoint or per tenant can cause:

- Many idle threads.
- Many small queues that poorly utilize capacity.
- Total thread count exceeding budget.
- Increased thread stack memory.
- Difficult observability and tuning.
- Fragmented capacity, where one pool saturates while others sit idle.

Group workloads by resource characteristics, deadlines, and failure domains. Create a new pool when there is a measurable reason: an independent downstream, distinct blocking behavior, or clear fairness requirements.

## 20. Sizing Bulkheads by Downstream Capacity

Concurrency limits must respect downstream capacity and the number of callers sharing the dependency.

If a downstream dependency supports at most 80 concurrent operations and there are 4 service replicas, dividing evenly gives about 20 permits per replica. If rolling deployments allow 5 replicas to be active during overlap, size for 5 replicas or use a coordinator.

If each request makes 3 parallel downstream calls, 20 request permits can generate up to 60 downstream operations. Factor fan-out into capacity.

For example, if the downstream budget is 80 concurrent calls, there are at most 4 replicas, and each request can issue 3 concurrent calls, a simple per-replica ingress cap is only about 6 concurrent requests. If the semaphore is placed directly around each downstream call, you can set about 20 call permits per replica. The two numbers protect different operation types; do not use request permits as a substitute for downstream-call permits when fan-out is large.

A safe upper bound:

\[
C_{\text{replica}} \leq
\frac{C_{\text{downstream budget}}}
{N_{\text{replicas max}} \times F}
\]

Where \(F\) is the maximum number of concurrent downstream operations generated by a single request. This formula is a simple upper bound; subtract capacity reserved for other callers and headroom.

## 21. Sizing with Little's Law

Little's Law:

\[
L = \lambda \times W
\]

If a downstream dependency processes 50 calls/second with an average latency of 200 ms:

\[
L = 50 \times 0.2 = 10
\]

Average concurrency demand is about 10 operations. Capacity must include headroom for bursts and tail latency, but you should not increase the cap arbitrarily because the downstream can saturate when concurrency is too high.

Measure p95/p99 latency, error rate, and saturation as concurrency increases. Pick a cap in the region where throughput still grows without latency spiraling out of control.

## 22. CPU-Bound and Blocking I/O Need Different Bulkheads

CPU-bound tasks use CPU continuously. Creating too many workers does not increase core count; it can increase context switching and contention.

Blocking I/O tasks typically wait on network or disk. You may need more workers than cores, but worker count must still be bounded by connections, memory, and downstream capacity.

| Workload | Common isolation approach |
| --- | --- |
| CPU-bound transformation | Pool close to available core count, bounded queue |
| Blocking HTTP/JDBC | Dedicated bounded executor and connection cap |
| Async HTTP client | Per-dependency semaphore and in-flight cap |
| Large batch | Small batch pool, bounded queue, batch-size limit |
| Background cleanup | Low-priority executor with small cap |

Do not share one thread pool between CPU-bound and blocking I/O work if one group can monopolize workers from the other.

## 23. Event Loops Must Be Protected

Reactive frameworks or Netty typically use event loops to handle many connections. A blocking call on an event loop can slow down many connections simultaneously.

Do not call JDBC, blocking HTTP, or file I/O directly on the event loop. Offload blocking operations to a dedicated executor with a bounded queue and concurrency cap.

Do not use `CallerRunsPolicy` for an executor submitted to from an event loop if tasks can block; when the queue fills, the event loop will run the task itself and lose its ability to process other I/O.

When an async client is already non-blocking, a semaphore bulkhead is usually more appropriate than adding a thread pool just to wait on `Future`s.

## 24. Virtual Threads Do Not Replace Bulkheads

Virtual threads reduce thread creation and waiting overhead compared to platform threads in many blocking workloads. However, they do not give downstream dependencies extra capacity.

You still need to limit:

- Concurrent database connections.
- In-flight HTTP requests.
- File descriptors.
- Memory for requests and responses.
- Downstream quotas.
- Queues or admitted task counts.

Do not spawn millions of virtual threads to wait on a dependency with a 50-connection capacity. Enforce admission limits before creating work or acquiring downstream resources.

## 25. Combining Bulkheads with Timeouts and Deadlines

Timeouts must include admission wait time and execution time:

~~~text
Request deadline
      |
      +-- wait for bulkhead permit
      |
      +-- wait in executor queue
      |
      +-- call downstream
      |
      +-- consume response
      |
      +-- cleanup and release
~~~

Before each step, compute the remaining deadline. If it expires in the queue, discard the task before calling the dependency. If it times out while an operation is running, the request caller may finish, but the permit must only be released when the operation releases its resources.

## 26. Combining Bulkheads with Circuit Breakers

Bulkheads and circuit breakers solve two different problems:

| Mechanism | Role |
| --- | --- |
| Bulkhead | Limits the number of operations and resources occupied |
| Circuit breaker | Temporarily stops calling a dependency when failure/slow-call rates exceed thresholds |
| Timeout | Limits how long to wait for an operation |
| Rate limiter | Limits admission rate |
| Retry budget | Limits extra work generated by retries |

When a dependency fails, the circuit breaker prevents new requests from calling it. The bulkhead still protects capacity while the breaker is closed or while failures are being detected.

Do not use a circuit breaker in place of a semaphore. A breaker may still be closed when many concurrent requests start waiting on a slow dependency.

## 27. Retries Must Share the Bulkhead Budget

Retries create additional operations and can occupy permits multiple times. You need to decide:

- Does each attempt acquire a new permit, or hold one logical-operation permit?
- Is the permit released between attempts or held throughout backoff?
- Do retries have their own quota?
- Can retries fill the dependency's queue?

Normally, do not hold a connection permit during backoff if the operation has ended and resources were returned. However, keep a logical request budget so retries do not exceed total concurrency or the retry budget.

Retries must have exponential backoff, jitter, a deadline, and an attempt limit. Do not immediately retry rejections caused by a full bulkhead; that only adds more load.

## 28. Fallbacks Also Need Their Own Bulkheads

A fallback can be a cache, another replica, or a degraded response. If the fallback uses the same saturated executor or downstream dependency, it provides no escape path.

Examples:

- Search service is slow: return cached results from a local cache.
- Payment provider fails: route the transaction to a durable workflow instead of retrying repeatedly.
- Batch report is rejected: move it to an asynchronous job queue with its own quota.

Fallbacks must have:

- Dedicated capacity or minimal resource cost.
- An independent timeout within the overall deadline.
- Concurrency limits.
- Consistent semantics and acceptable stale data if using a cache.

Do not let every failing request simultaneously execute an expensive CPU fallback and overload the service a second time.

## 29. Isolating Connection Pools and Executors Together

An executor limits workers, but does not necessarily limit connections. If 40 workers concurrently call an HTTP client with a 10-connection pool, 30 workers may block waiting for connections and occupy threads.

Conversely, a 10-connection pool does not limit how many tasks are created to wait for a connection.

Set consistent caps:

- Executor concurrency should not exceed a meaningful level relative to connection capacity.
- Connection acquisition timeout stays within the deadline.
- Bounded queue in front of the executor.
- Downstream in-flight cap accounts for all other callers.

With async HTTP clients, connection/stream counts differ between HTTP/1.1 and HTTP/2. A single HTTP/2 connection carries multiple streams; limits must be based on concurrent streams and downstream quotas rather than socket count alone.

## 30. Global Resource Budget Across Bulkheads

If there are multiple pools, sum their maximum capacities:

\[
T_{\text{max}} =
\sum_i T_i
\]

Maximum total threads must fit within the thread budget. Likewise, total queue retained bytes, buffers, connections, and in-flight operations must fit within the resource budget.

Example:

| Pool | Max workers | Queue cap |
| --- | ---: | ---: |
| Payment | 8 | 16 |
| Search | 12 | 24 |
| Database blocking | 10 | 20 |
| Batch | 4 | 8 |
| Background | 2 | 4 |
| Total | 36 | 72 |

This is not total memory yet. Add thread stacks, task object graphs, request payloads, client buffers, and connection state. Include headroom for schedulers, frameworks, and shutdown.

## 31. Bulkhead Shutdown and Lifecycle

An executor is a lifecycle-managed resource. When a service shuts down:

1. Stop admitting new work.
2. Close or drain queues according to policy.
3. Wait for running operations within a deadline.
4. Cancel remaining tasks if the contract allows.
5. Ensure resources owned by tasks are cleaned up.
6. Close clients/connection pools after operations have stopped.

Do not shut down an executor before components still depending on it finish cleanup. Do not hold queues indefinitely during shutdown; choose drain, cancel, or persist according to workload semantics.

## 32. Per-Bulkhead Observability

Track each region separately:

| Metric | Meaning |
| --- | --- |
| `bulkhead_active` | Number of running operations |
| `bulkhead_permits_available` | Remaining permits |
| `bulkhead_queue_depth` | Waiting tasks |
| `bulkhead_queue_wait_seconds` | Queue wait duration |
| `bulkhead_rejected_total` | Rejected task count |
| `bulkhead_execution_seconds` | Execution duration |
| `bulkhead_timeouts_total` | Timeout count |
| `bulkhead_cancelled_total` | Cancelled operation count |
| `downstream_in_flight` | In-flight calls to dependency |
| `downstream_latency_seconds` | Dependency latency |
| `downstream_errors_total` | Errors from dependency |

Use low-cardinality labels such as dependency name, workload class, and outcome. Do not put request IDs or raw tenant IDs into labels.

## 33. Dashboards and Alerts

Dashboards should show:

- Active workers versus maximum.
- Queue depth versus queue cap.
- Queue wait p50/p95/p99.
- Rejection and timeout rates.
- Downstream latency/error rates.
- Connection pool active/idle/pending.
- CPU, heap, direct memory, and thread counts.
- Saturation comparison across bulkheads.

Alerts should distinguish:

- Bulkhead full while downstream latency is normal: the cap may be too low or traffic increased.
- Bulkhead full and downstream latency rising: the dependency may be saturating.
- Queue growing while workers are not increasing: check core/max/queue behavior.
- One pool full while others are idle: may indicate proper isolation or fragmented capacity.
- Rejections spiking after a rollout: check pool configuration, replica count, and surge.

## 34. Runbook When a Downstream Saturates

1. Identify which bulkhead is hitting its cap.
2. Compare active count, queue depth, and queue wait.
3. Check the dependency's latency and error rate.
4. Check connection acquisition wait and downstream quota.
5. Stop unnecessary retries and check the circuit breaker.
6. Reduce fan-out, batch size, or admission rate.
7. Keep queues bounded and enforce deadlines.
8. Use fallback only if the fallback has independent capacity.
9. Verify other dependencies are still being served.
10. Increase caps only after confirming the downstream has headroom.

Do not increase thread counts when the bottleneck is downstream connections or quotas. Doing so can increase waiting threads without improving throughput.

## 35. Runbook When a Workload Monopolizes Workers

1. Inspect active workers and queues by workload class.
2. Determine whether batch/background work shares an executor with interactive requests.
3. Check task duration and queue wait.
4. Confirm queues are bounded and rejections are handled.
5. Pause or reduce admission for best-effort workloads.
6. Protect reserved capacity for critical/interactive work.
7. Check total thread count and CPU utilization.
8. Re-evaluate pool sizing with load tests.

Do not just increase queue capacity to reduce rejections. Large queues can cause requests to expire before running and increase heap retention.

## 36. Testing Bulkheads

Tests should cover:

- Blocking dependency A does not starve dependency B of workers.
- A full batch queue does not fill the interactive queue.
- Semaphore never allows exceeding the concurrency cap.
- Permits are released on both success and exception.
- Async permits are not released when the caller times out while the transport is still running.
- Executor rejection does not leak already acquired resources.
- Tasks expiring in the queue do not call downstream.
- Cancellation cleans up according to ownership.
- Downstream connection caps and executor caps coordinate properly.
- Rolling deployments do not exceed total quota.
- Shutdown drains/cancels according to policy.
- Circuit breakers and bulkheads coordinate when a dependency is slow.

Use latches/barriers to simulate a blocked dependency. Measure active count, queue depth, and rejections to prove one saturated bulkhead does not affect other pools.

## 37. End-to-End Design Example

A data-aggregation API serves interactive requests calling search and database, while the service also runs batch exports:

~~~text
                        API
                         |
                  Request admission
                         |
            +------------+------------+
            |                         |
       Interactive                Batch export
       bounded pool               bounded pool
            |                         |
       +----+----+                    |
       |         |                    v
       v         v              Object storage
    Search     Database          bulkhead
    semaphore  connection cap
       |         |
       v         v
   Search API  Database
~~~

Design:

- Interactive and batch have separate executors/queues.
- Search has a semaphore matching the search service's quota.
- Database has a connection pool and query timeout.
- Each request carries an end-to-end deadline.
- Fan-out is bounded.
- Batch has a bounded queue and per-tenant admission.
- Fallback cache has its own limits.
- Metrics are labeled by dependency and workload class.

When search slows down, the search semaphore/queue hits its cap and new requests are rejected or degraded. Database and batch still retain their own capacity. A global CPU/memory budget continues to monitor the entire process.

## 38. Bulkhead by Downstream and Workload Class Checklist

- [ ] Identified failure domains and resources requiring isolation.
- [ ] Selected semaphore or thread-pool bulkhead according to execution model.
- [ ] Each critical downstream dependency has an appropriate concurrency cap.
- [ ] Blocking dependencies use dedicated executors where isolation is needed.
- [ ] Queues bound both task count and retained bytes.
- [ ] Queue wait stays within the overall deadline.
- [ ] Rejections are handled and observed, never silently dropped.
- [ ] Permits are released only when the operation actually releases resources.
- [ ] Timeouts/cancellations do not release permits prematurely.
- [ ] Interactive, batch, background, and maintenance workloads are partitioned appropriately.
- [ ] Fairness or reserved capacity exists for critical workloads.
- [ ] Total workers, queues, connections, and memory stay within the global budget.
- [ ] Pool sizing accounts for downstream quotas, replica surges, and fan-out.
- [ ] CPU-bound and blocking I/O do not compete uncontrolled in the same pool.
- [ ] Event loops do not run blocking work or `CallerRuns` tasks.
- [ ] Virtual threads still enforce downstream concurrency caps.
- [ ] Bulkheads coordinate with timeouts, circuit breakers, and retry budgets.
- [ ] Fallbacks have dedicated capacity and independent limits.
- [ ] Executors and clients have clear shutdown lifecycles.
- [ ] Dashboards and runbooks distinguish saturation, queueing, and dependency failures.
- [ ] Concurrency tests prove bulkheads operate independently.

Bulkheads by downstream and workload class partition capacity into bounded regions so a slow dependency or heavy workload cannot exhaust a service's workers and queues. Semaphores are well suited to limiting concurrent operations, especially with async clients; thread-pool bulkheads are well suited to isolating blocking work and bounded queues. Queues, permits, timeouts, and cancellations must have explicit lifecycles: permits are returned only when operations actually release resources. Sizing must account for downstream quotas, replica surges, fan-out, and global thread/memory budgets. Combine bulkheads with deadlines, circuit breakers, retry budgets, and isolated fallbacks; monitor active counts, queue depth, wait times, rejections, and dependency latency to detect incidents before they spread to other regions.
