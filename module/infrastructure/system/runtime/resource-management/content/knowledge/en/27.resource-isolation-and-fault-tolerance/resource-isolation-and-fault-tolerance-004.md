# Avoiding Sharing Executors Across Tasks with Different Waiting Profiles

An executor is where tasks are admitted and dispatched to worker threads. Using a single shared executor for every workload may look simple, but tasks with different execution times, I/O wait ratios, priorities, and deadlines can interfere with one another. A group of short requests may wait behind long batch jobs; CPU-bound tasks may have no workers left while other workers are blocked on sockets or databases; shutdown control tasks may get stuck in a queue behind thousands of background jobs.

The proper design is to classify workloads by resource behavior and then isolate queues and workers for groups with different profiles. For example, separate CPU-bound, blocking I/O, batch, and control-plane work; set thread, queue, wait-time, and concurrency limits based on real capacity. However, every executor still shares the same process's CPU, heap, file descriptors, and network. Separating executors reduces starvation and head-of-line blocking, but does not create extra physical resources. Service-wide budgets and admission control are still required.

## 1. Why Can One Shared Executor Cause Starvation?

An executor has a finite number of workers. When all workers are busy, new tasks must wait in a queue. If running tasks have different waiting profiles, one group can occupy workers for a long time and prevent other groups from making progress.

For example, a 16-worker executor receives:
- 8 CPU-bound tasks performing continuous computation.
- 6 blocking I/O tasks waiting on a remote service.
- 2 batch tasks holding workers for several minutes.

If the 8 I/O tasks hang due to a slow downstream dependency, only a fraction of workers remain for short requests. If the queue is FIFO, high-priority tasks can get stuck behind thousands of batch tasks.

### 1.1. Head-of-Line Blocking

Head-of-line blocking occurs when a task or group of tasks at the front of a queue delays tasks behind them even though those later tasks could finish quickly.

~~~text
Shared executor: 8 workers
+--------------------------------------------------+
| Worker 1..8: waiting on socket/database or batch |
+--------------------------------------------------+
                       |
                       v
                  Shared queue
     [5 ms request] [health check] [batch] [request]
          all must wait for a free worker
~~~

A request needing only 5 ms of CPU can wait several seconds because workers are held by 3-second I/O timeouts. Request latency is then dominated by queue wait rather than actual processing time.

### 1.2. Thread Starvation Due to Blocking I/O

Blocking calls hold a worker while waiting:
- Socket reads or connects.
- JDBC connection acquisition/queries.
- HTTP response bodies.
- File I/O.
- Semaphores or locks.
- Native calls that do not return on time.

During the wait, the worker cannot process other tasks. If all workers in the pool block, new tasks cannot start even though the CPU may be idle.

### 1.3. CPU-Bound Tasks Delaying I/O Completion

The reverse can also happen. A flood of CPU tasks running in a shared pool can saturate cores, delaying callbacks, timeout handlers, or continuations that need CPU to complete an I/O workflow. A shared queue cannot distinguish tasks needing CPU from tasks needed to release resources.

### 1.4. Background Tasks Consuming All Capacity

Batch exports, reporting, reindexing, cleanup, or retries can be submitted at high rates. If they share an executor with interactive requests, the background workload can push user requests past their deadlines even before total CPU saturates.

Average execution time is not the only metric that matters. Examine p95/p99 task duration, blocking time, queue residence time, and burstiness.

## 2. Classifying Workloads Before Splitting Executors

Do not create a pool for every class or endpoint. Group tasks by how they use resources and their latency requirements.

| Workload Group | Characteristics | Typical Mechanism |
| --- | --- | --- |
| CPU-bound | Continuous CPU usage, little I/O wait | Pool sized close to available CPU count |
| Blocking I/O | Workers often wait on sockets, DB, or files | Dedicated bounded pool with timeouts |
| Latency-sensitive | Short requests, tight deadlines | Small queue, fast admission, protected from batch preemption |
| Batch/background | Long work, deferrable | Separate pool/queue, low concurrency |
| Control-plane | Health, shutdown, lease renewal, coordination | Small protected capacity, independent of batch queue |
| Scheduled/maintenance | Cleanup, refresh, periodic work | Separate scheduler, short tasks that do not block scheduler threads |
| Native/device work | Handle/context limits or thread affinity | Pool or limiter matching device capacity |

### 2.1. CPU-Bound

CPU-bound tasks mainly compute: heavy encoding, image processing, compression, cryptography, large parsing, or algorithms. Adding workers beyond the core count can increase context switching without increasing throughput.

A typical starting point is a worker count near the CPU cores the process is permitted to use. Tune via benchmarks, accounting for container CPU quotas and other JVM threads. Never assume a 64-core host lets a container use 64 cores.

### 2.2. Blocking I/O

Blocking I/O tasks hold threads while waiting, so worker counts can exceed core counts. Still, the pool must remain bounded by:
- Connection pools or remote quotas.
- Maximum concurrent requests.
- Queue capacity.
- Connect/read/query timeouts.
- Overall deadlines.
- Cancellations that actually stop the operation.

Adding workers without increasing dependency capacity merely shifts queueing from the executor to the connection pool or downstream server.

### 2.3. Latency-Sensitive

Interactive requests require short queues and clear wait limits. If no worker is available within budget, failing fast can be better than admitting more tasks only for them to expire in the queue.

You do not need a separate pool for every route. Group routes sharing similar SLOs, costs, and downstream dependencies into one bulkhead.

### 2.4. Batch and Background

Batch work can usually run slower, but must not monopolize workers meant for requests. Configure:
- Low concurrency.
- Bounded queues.
- Rate limits per dependency.
- Deadlines or maximum runtimes.
- Pause/resume when interactive requests need capacity.
- Separate quotas for CPU, DB, and object storage if needed.

### 2.5. Control-Plane Work

Certain tasks must run for a service to self-heal or shut down safely: heartbeats, health signals, lease renewals, timeout handling, shutdown coordinators, and metrics export. If they share a queue with batch or blocking workloads, the service may lose its ability to govern itself under high load.

Keep control-plane capacity small and protected. Do not run heavy work on this pool; it should only coordinate, signal, or execute short operations.

## 3. What Does Executor Isolation Actually Isolate?

Separating executors typically isolates:
- Worker threads and worker count.
- Work queues and queue capacity.
- Rejection policy.
- Scheduling order within the group.
- Metrics and lifecycle.
- The degree to which one workload consumes another workload's workers.

Separating executors does not automatically isolate:
- CPU cores and CPU quotas.
- Heap, direct memory, and native memory.
- File descriptors and sockets.
- Connection pools if shared across executors.
- Database/remote service quotas.
- Garbage collector and safepoints.
- Process-wide locks or synchronized objects.

~~~text
                    JVM process
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
     CPU executor    I/O executor   Batch executor
     workers + Q     workers + Q    workers + Q
          |              |              |
          +--------------+--------------+
                         |
               Shared CPU / heap / FD
                         |
             Shared downstream budgets
~~~

Therefore, executor isolation must coordinate with resource isolation: connection pools, semaphores, rate limiters, byte budgets, and dependency bulkheads.

## 4. When Should Executors Be Separated?

Separate executors when there is at least one clear operational reason:
- One workload can block for a long time and starve another workload.
- Workloads have significantly different deadlines or SLOs.
- A background workload can generate large bursts.
- A dependency needs an independent concurrency limit.
- A task group needs a different rejection policy or queue policy.
- Control tasks must continue running when the batch queue is full.
- Capacity needs to be observed and tuned independently.

Do not split simply because two tasks call different services if they share the same latency, resource usage, failure mode, and SLO. Over-splitting pools inflates thread counts, stack memory, scheduler overhead, and the number of queues to manage.

### 4.1. Decision Matrix

| Scenario | Decision |
| --- | --- |
| CPU tasks and blocking JDBC in the same pool | Usually should separate |
| Short requests and long batches in the same queue | Should separate or use a scheduler with explicit priority/fairness |
| Two HTTP routes with the same dependency and SLO | Can share a pool with a shared bulkhead |
| Two dependencies with independent quotas | Consider separate bulkheads/pools per dependency |
| Health/shutdown tasks and batch queue | Protect control-plane capacity |
| Many short tasks with identical profiles | Can share a bounded executor |
| Different business names only, identical resource profiles | No separate pool needed |

## 5. Designing a Bounded ThreadPoolExecutor

A production executor needs to define:
- Core/max worker counts.
- Queue type and capacity.
- `ThreadFactory` and thread naming.
- Rejection policy.
- Task deadline.
- Shutdown behavior.
- Metrics.
- The owner responsible for closing the executor.

Example of two executors for CPU and blocking I/O:

~~~java
int cpuCount = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
        cpuCount,
        cpuCount,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(128),
        namedThreadFactory("cpu-work"),
        new ThreadPoolExecutor.AbortPolicy());

ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
        32,
        32,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        namedThreadFactory("blocking-io"),
        new ThreadPoolExecutor.AbortPolicy());
~~~

The values 32, 128, and 256 are just examples, not default sizing. The I/O pool must be sized based on wait times, connection limits, and downstream capacity. The CPU pool must also account for other process threads.

### 5.1. Why Must Queues Be Bounded?

An unbounded queue can accumulate tasks and payloads indefinitely when producers outpace workers. As the queue grows:
- Heap retains closures and object graphs.
- Deadlines can expire before tasks run.
- Latency rises even when task duration stays constant.
- Shutdown must deal with a huge backlog.
- Rejection is delayed until the process runs out of memory.

Bounded queues create an explicit admission point. When full, callers must handle rejection or apply backpressure.

### 5.2. How Unbounded Queues Render maxPoolSize Ineffective

With `ThreadPoolExecutor`, once `corePoolSize` workers exist, the executor normally prefers to enqueue tasks. If an unbounded queue always accepts tasks, the executor never needs to grow workers up to `maximumPoolSize`. Thus, a configuration of `core=8`, `max=64` with an unbounded queue can end up running only 8 workers.

If you want workers to scale up when the queue fills, use a bounded queue and understand `ThreadPoolExecutor`'s admission order. Do not increase `maximumPoolSize` without checking queue policy.

### 5.3. Choosing a Rejection Policy

| Policy | Behavior | Risk |
| --- | --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` | Caller must handle and clean up |
| `CallerRunsPolicy` | Submitting thread runs the task | Can block event loop/request threads |
| `DiscardPolicy` | Drops the new task | Work loss and missed resource cleanup |
| `DiscardOldestPolicy` | Drops the head of the queue and retries submission | May drop critical tasks or tasks holding resources |

`AbortPolicy` is usually the most observable option for service requests; callers can return an overload response or apply backpressure. `CallerRuns` is only suitable when the submitter is allowed to execute that workload and is not an event-loop or control thread.

Never use discard policies if tasks hold ownership of `ByteBuf`s, files, connection leases, or quotas without cleanup hooks.

## 6. Sizing CPU Pools and I/O Pools

There is no single formula valid for every workload. Sizing must start from CPU quota, service time, wait time, downstream limits, and SLOs.

### 6.1. CPU-Bound Pool

A common starting point is near the available core count. If tasks have small wait portions, worker counts equal to or slightly below core count can yield good throughput. If the JVM also runs GC, Netty event loops, JIT compilers, schedulers, and framework threads, leave headroom.

Raising CPU workers too high can:
- Increase context switching.
- Lengthen run queues.
- Worsen cache locality.
- Degrade p99 latency.
- Compete with event loops and GC threads.

Measure CPU utilization, run queues, throughput, and latency while adjusting incrementally.

### 6.2. Blocking I/O Pool

A common heuristic to estimate worker count:

~~~text
threads ≈ cores × (1 + wait_time / compute_time)
~~~

For example, a task with 10 ms CPU and 90 ms I/O wait has a wait/compute ratio of 9. On 4 cores, the heuristic suggests about 40 workers. This is only a theoretical starting point; it does not account for connection quotas, downstream saturation, memory per task, or tail latency.

Never treat the heuristic number as the final max concurrency. If the database only permits 20 connections, a 100-worker I/O pool can create 80 threads blocked on the pool while retaining request contexts.

### 6.3. Bound by Downstream First

For example:
- JDBC pool max is 30 connections.
- Each operation needs one connection.
- At most 30 queries can hold connections concurrently.
- The I/O executor can have more than 30 workers if tasks perform other steps before/after DB access, but the DB call section needs a bulkhead of 30 or fewer.

If a task holds a connection while waiting on another HTTP call, revisit resource acquisition order and split phases so scarce connections are not held long.

### 6.4. Container CPU Quotas

`Runtime.availableProcessors()` depends on the JDK version and container support configuration. Verify the JVM version and actual container CPU limits. In environments with fractional CPU quotas or cgroup throttling, processor count may not fully reflect achievable throughput.

Do not size worker counts based solely on host core counts.

## 7. Isolating via Executor vs. Semaphore

An executor limits workers and queued tasks. A semaphore limits how many operations may use a resource or dependency concurrently.

| Need | Appropriate Tool |
| --- | --- |
| Keep blocking I/O from occupying CPU workers | Separate executor |
| Cap at most 20 queries holding connections | Semaphore or connection pool limit |
| Bound waiting tasks | Bounded executor queue |
| Cap requests/second | Rate limiter |
| Cap pending payloads by bytes | Weighted semaphore/byte budget |
| Prevent a failing dependency from taking down the service | Bulkhead + circuit breaker |
| Keep control tasks running during large batch backlogs | Dedicated executor/control queue |

An I/O executor with 100 workers and a semaphore of 20 for the database allows at most 20 operations into the DB. The remaining 80 workers can process other phases or wait on the semaphore; if they merely sit waiting, queue and worker sizing are not well tuned.

### 7.1. Place Semaphores Close to the Resource

Acquire permits right before using the scarce resource and release them when the operation truly finishes. Do not acquire at the start of a workflow and hold permits during CPU processing or backoff if the permit only bounds active DB operations.

For async operations, release permits when the `Future`/publisher completes or cancellation has stopped the underlying operation. Do not release simply because the caller received a timeout.

## 8. Do Not Share Executors for Blocking and CPU Work

Anti-pattern example:

~~~java
ExecutorService shared = Executors.newFixedThreadPool(16);

CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(
                () -> computeHeavyResult(),
                shared)
        .thenApplyAsync(
                value -> blockingHttpCall(value),
                shared);
~~~

If many `blockingHttpCall` invocations occupy all 16 workers, `computeHeavyResult` or other continuations can starve for workers. Conversely, long CPU tasks can delay I/O completions.

Separate by profile:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(
                () -> computeHeavyResult(),
                cpuExecutor)
        .thenApplyAsync(
                value -> blockingHttpCall(value),
                ioExecutor);
~~~

Keep in mind:
- Each executor hop is an async boundary.
- Payloads are retained across stages.
- Exceptions and cancellations must propagate through the chain.
- Every executor's queue must be bounded.
- If the next stage rejects, resources created in the prior stage must be cleaned up.

Do not add async boundaries just to "run in parallel." Each boundary carries queue and ownership costs.

## 9. CompletableFuture and the Common Pool

Async overloads without an explicit executor typically use `ForkJoinPool.commonPool()` per the `CompletableFuture` contract. The common pool is shared across other parts of the JVM/application; blocking calls inside it can impact unrelated work.

Avoid this when `callBlockingDatabase` blocks:

~~~java
CompletableFuture.supplyAsync(() -> callBlockingDatabase());
~~~

Prefer passing an executor suited for blocking workloads:

~~~java
CompletableFuture.supplyAsync(
        () -> callBlockingDatabase(),
        databaseExecutor);
~~~

Do not assume the common pool grows workers indefinitely under blocking. `ForkJoinPool` has compensation mechanisms in some cases and supports `ManagedBlocker`, but that is no reason to dump all blocking I/O into the common pool.

If you use `ForkJoinPool` for CPU-oriented fork/join work, keep blocking I/O in a dedicated executor or another appropriate API.

## 10. Virtual Threads Change Thread Management, Not Resource Limits

Virtual threads fit many blocking I/O tasks because per-thread overhead is lower than platform threads. You can spawn one virtual thread per task:

~~~java
try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Response> future =
            executor.submit(() -> blockingHttpCall());
    Response response = future.get();
}
~~~

You do not need to pool virtual threads like platform worker pools for thread reuse. However, virtual threads do not make the following resources unlimited:
- Connection pools.
- Sockets/file descriptors.
- Database sessions.
- Native memory.
- Remote service quotas.
- CPU.
- Pending payloads and request contexts.

### 10.1. Bound with Semaphores/Bulkheads

If the database only sustains 25 concurrent operations, use a semaphore or connection pool to limit DB access even when thousands of virtual threads exist.

~~~java
if (!databasePermits.tryAcquire()) {
    throw new RejectedExecutionException("database capacity exhausted");
}

try {
    return queryDatabase();
} finally {
    databasePermits.release();
}
~~~

In real code, the permit must be held until the query actually finishes. If the operation hands off to an async callback, do not release the permit immediately when the method returns a `Future`.

### 10.2. Do Not Turn Virtual Threads into an Unbounded Queue

Creating millions of virtual threads can still retain millions of request objects, payloads, and continuations. Admission control must happen before spawning tasks or capturing large payloads.

Virtual threads reduce thread scheduling overhead in many cases; they do not replace bounded ingress, queues, byte budgets, and downstream concurrency limits.

## 11. Isolating Schedulers and Event Loops

Some frameworks have dedicated schedulers for CPU, blocking work, and event loops. Never submit blocking work to an event loop or a scheduler meant for short callbacks.

### 11.1. Netty Event Loop

An event loop serves many channels. A handler blocking for a few hundred milliseconds can slow down every channel attached to that loop. Offload blocking work to a bounded worker executor, then return results to the event loop if channel state needs updating.

Do not create an unbounded executor per channel. Use shared pools by workload class with per-channel/per-connection admission if needed.

### 11.2. Reactor Schedulers

Reactor provides schedulers for CPU-oriented and blocking-oriented workloads. You can use `publishOn`/`subscribeOn` to switch execution contexts, though each boundary can hold queues and prefetch buffers.

Use appropriate bounded schedulers; avoid creating a new scheduler per request. Manage the dispose lifecycle of application-owned schedulers. Never dispose shared schedulers owned by the framework or other components.

### 11.3. Scheduled Executors

A scheduled executor should execute short callbacks such as firing timeouts or enqueueing work. Do not run blocking cleanup, report generation, or long network calls directly on scheduler threads; hand off to an appropriate executor.

One blocked periodic task can delay other scheduled tasks sharing the same scheduler.

## 12. Queue Isolation and Deadlines

Separating workers while keeping oversized queues does not protect latency. A latency-sensitive pool with a 100,000-task queue can hold requests past their deadlines before a worker even starts.

### 12.1. Queue Wait Budget

If the total deadline is 500 ms and a task has already waited 450 ms, only 50 ms remain for execution and cleanup. Do not start the task if the remaining budget is no longer useful.

Attach the deadline to the task context and check it:
- On submission.
- When a worker dequeues/claims it.
- Before each blocking phase.
- Before retries or downstream calls.

### 12.2. Choosing Queue Capacity by Allowed Wait Time

If average arrival rate is 200 tasks/second and queue capacity is 1,000, a full backlog can equal roughly 5 seconds of wait at that rate. This is a rough estimate; when service rate drops below arrival rate, the queue stays full and wait times grow larger.

Queue capacity should be derived from queue wait SLOs and memory budgets, not just a large round number.

### 12.3. Byte-Bounded Queues

Tasks can capture payloads of varying sizes. Bounding a queue by item count alone is insufficient. Consider a byte budget:
- Reserve bytes before enqueueing.
- Reject if budget is insufficient.
- Release reservations on completion, cancellation, or rejection cleanup.
- Keep reservations while workers still use the payload.
- Do not count one shared allocation multiple times if only one physical memory block exists.

## 13. Rejection, Cancellation, and Cleanup

When an executor rejects a task, the task may already be constructed and holding resources. The caller must clean up resources whose ownership has not yet transferred.

When a queued task is cancelled:
- Remove the exact task wrapper from the queue if the API supports it.
- Prevent workers from starting the task via an atomic state transition.
- Clean up payloads/leases owned by the task.
- Release byte budgets and semaphore reservations.

When a running task is cancelled:
- Send a cancellation token/interrupt or call a dedicated cancel API.
- Wait for the operation to stop using resources.
- Worker cleans up in `finally`.
- Never close a connection or `ByteBuf` from the caller if the worker is still using it.

### 13.1. Do Not Use DiscardPolicy for Resource-Holding Tasks

`DiscardPolicy` can drop tasks without adequately notifying the code that owns resources. If the task holds files, buffers, or leases, discarding without cleanup causes leaks.

`AbortPolicy` lets callers handle rejections explicitly. If using another policy, provide a rejection handler with an explicit cleanup contract and avoid running blocking cleanup on event loops.

### 13.2. CallerRunsPolicy Can Break Isolation

`CallerRunsPolicy` runs tasks on the submitting thread. While this can apply backpressure in some apps, it can also cause:
- Event loops to execute blocking I/O.
- HTTP request threads to run long batch jobs.
- Scheduler threads to block.
- Control-plane callbacks to miss deadlines.

Use it only when every submitter is allowed to run that workload and task duration is controlled.

## 14. Avoiding Nested Pools and Dependency Deadlocks

A task running on executor A may submit a task to executor B and block waiting on the `Future`. If B is full or B in turn waits on A, starvation/deadlock can occur.

Example:
- A has 4 workers.
- All 4 workers submit tasks to B and call `get()`.
- B has 4 workers, but B's tasks need callbacks or locks held by A.
- Neither side makes progress.

Mitigations:
- Avoid blocking on child tasks inside small worker pools.
- Use async composition instead of `get`/`join` where appropriate.
- Never hold locks or scarce resources across `Future.get()`.
- Define dependency ordering across executors.
- Avoid circular waits between pools.
- Enforce deadlines on every wait.

### 14.1. One Executor per Layer Can Create Queue Chains

Splitting executors at every method creates chains of queues and context switches. A single task might wait sequentially in a CPU queue, I/O queue, transform queue, and logging queue. Each queue has its own capacity, but latencies accumulate.

Split according to real resource contention, not mechanically by package structure or call graph.

## 15. Context Propagation Across Executors

When passing tasks across executors, `ThreadLocal` values do not automatically propagate as applications expect. Common contexts include:
- Trace/span.
- MDC/log correlation ID.
- Security principal.
- Tenant context.
- Locale.
- Request deadline/cancellation token.

Use wrappers/task decorators or framework context-propagation APIs to capture context on submission and restore/clear it on the worker. Always clear context after a task finishes so one request's context does not leak to the next task.

Do not hold entire request object graphs in `ThreadLocal` longer than the task. Context should retain only required data.

## 16. Lifecycle and Shutdown of Multiple Executors

The application owner that creates executors must close them in dependency order.

A general sequence:
1. Stop admitting new requests/tasks.
2. Stop producers and schedulers generating more work.
3. Drain latency-sensitive tasks within an appropriate deadline.
4. Cancel or persist batch/background tasks per policy.
5. Wait for I/O operations to finish and return connections/streams.
6. Shut down child executors before coordinating executors if dependencies exist.
7. Wait for workers to finish within a finite timeout.
8. Clean up unstarted tasks returned from `shutdownNow()`.
9. Close clients, pools, and resource owners once workers are no longer using them.
10. Record tasks/resources still pending when the shutdown deadline expires.

The specific order must follow the dependency graph: stop producers and upstream executors first; keep downstream executors running while upstream tasks can still submit to them. Only drain and shut down target executors after upstream has quiesced. If a target pool shuts down too early, late-submitted continuations or cleanup tasks will be rejected.

### 16.1. shutdown and shutdownNow

`shutdown()` stops accepting new tasks while letting already submitted tasks continue running. `shutdownNow()` attempts to interrupt workers and returns a list of unstarted tasks; it does not guarantee running tasks have stopped.

Resources owned by unstarted tasks must be cleaned up. For running tasks, workers must finish cleanup after operations stop.

### 16.2. Do Not Shut Down Shared Executors Owned by Other Components

A component injected with an executor should normally only submit tasks. The application-level or framework-level owner decides when to shut down. Closing a shared executor can cause other components to receive `RejectedExecutionException`.

### 16.3. Shutdown Deadlines

Do not wait indefinitely for an executor. Set a graceful timeout, then issue cancellations and handle never-started tasks. If an operation refuses to stop, log the stuck state and let the process termination policy handle it; never report successful resource cleanup while workers are still using the resources.

## 17. Observability by Workload Class

Each executor should expose separate metrics:
- Active worker count.
- Pool size and largest pool size.
- Queue depth and remaining capacity.
- Queue wait duration.
- Task execution duration.
- Rejected task count.
- Cancelled-before-start count.
- Running cancellation requests/completions.
- Completed/failed task count.
- Long-running task count.
- Shutdown drain duration.

Combine with resource metrics:
- CPU utilization and throttling.
- JVM heap and allocation rate.
- Direct/native memory.
- Open file descriptors and sockets.
- Connection pool active/idle/pending.
- Downstream latency and error rates.
- Retry rates and circuit breaker states.

### 17.1. Queue Depth Must Be Paired with Queue Age

Low queue depth paired with high oldest-task age can indicate blocked workers or poor task priority/fairness. High queue depth with low age can represent a short burst being drained.

Monitor p50/p95/p99 queue wait and task duration by workload class.

### 17.2. Thread Names Aid Investigation

Use a `ThreadFactory` with structured naming:
- `cpu-work-1`.
- `blocking-db-1`.
- `blocking-http-1`.
- `batch-export-1`.
- `control-plane-1`.

Thread names are valuable in thread dumps, JFR, and logs. Do not include request IDs or sensitive data in thread names.

### 17.3. Detecting Starvation

Signs:
- Queue wait rises while CPU is not high.
- Worker thread dumps mostly show `WAITING`/`BLOCKED` in the same dependency.
- Short tasks wait long periods behind long tasks.
- Rejections rise while throughput is low.
- Control-plane heartbeats or scheduled tasks are delayed.
- Connection pool pending counts rise alongside executor queues.

Distinguish executor starvation from downstream saturation and lock contention before raising worker counts.

## 18. Example Executor Architecture by Workload

A service might manage the following groups:

~~~text
Application task admission
        |
        +--> CPU pool (bounded queue)
        |       +--> transform / compression
        |
        +--> DB I/O pool (bounded queue)
        |       +--> DB bulkhead / connection pool
        |
        +--> HTTP I/O pool (bounded queue)
        |       +--> per-dependency semaphore
        |
        +--> Batch pool (small concurrency)
        |       +--> rate limit / pause
        |
        +--> Control scheduler (small protected capacity)
                +--> timeout / heartbeat / shutdown signals
~~~

Each pool has:
- An owner and shutdown lifecycle.
- A worker limit.
- Queue capacity and byte budget if needed.
- A rejection policy.
- Deadline/cancellation semantics.
- Metrics.
- A downstream resource budget.

You do not necessarily need all five pools. This shows how to split by workload class when groups genuinely have distinct failure modes or SLOs.

## 19. Design and Tuning Process

1. List task classes and note CPU time, blocking time, payload size, and deadlines.
2. Identify dependencies and resources held by each task.
3. Find task groups that can block or starve one another.
4. Choose which executors/bulkheads to separate.
5. Set worker counts according to CPU quotas and downstream limits.
6. Set bounded queues according to queue wait SLOs and memory budgets.
7. Choose rejection policies matching the submitting threads.
8. Propagate deadlines and cancellations across stages.
9. Ensure rejection/cancel/shutdown cleans up resources by owner.
10. Load-test with slow dependencies, bursts, and batch backlogs.
11. Monitor queue wait, task duration, CPU throttling, and pool pending counts.
12. Adjust one limit at a time and verify p95/p99.
13. Verify fleet-wide behavior during autoscaling and rolling deployments.

### 19.1. When to Increase Workers?

Increasing workers may make sense when:
- Queue wait is high.
- Workers are frequently waiting on I/O.
- Dependencies have spare capacity.
- Connection pools have free slots.
- Memory per task stays within budget.
- CPU is not heavily throttled.

Do not increase workers when:
- Downstream is already saturated.
- Pool pending counts rise due to connection shortages.
- CPU throttling/run queues are high.
- Tasks hold resources long due to locks or deadlocks.
- Queues contain expired tasks.
- Retries are amplifying load.

### 19.2. When to Shrink Queues?

Shrink queues when latency-sensitive tasks wait too long, payloads are large, or tasks frequently expire before running. Smaller queues may increase rejections, but keep the system responsive and protect memory.

Large queues make sense only when workloads have finite bursts, small payloads, and sufficiently long deadlines.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sharing one executor for CPU and blocking I/O | Worker starvation | Separate workload classes |
| Using unbounded queues | Heap and latency grow indefinitely | Bounded queues/admission |
| Increasing `maxPoolSize` with an unbounded queue | Pool may still use only core workers | Understand `ThreadPoolExecutor` queue admission |
| Creating a pool per endpoint | Too many threads and queues | Group by resource profile/SLO |
| Increasing I/O workers past downstream quotas | More waiters and connection pressure | Bulkhead by dependency |
| Using common pool for blocking I/O | Impacts shared work | Dedicated executor or appropriate API |
| `CallerRuns` on an event loop | Event loop blocks | Reject or offload to dedicated workers |
| Using `DiscardPolicy` for resource-holding tasks | Payload/lease leaks | Cleanup-aware rejection |
| Spawning unbounded virtual threads without admission | Retains requests/payloads and overloads dependencies | Semaphores, bounded admission |
| Measuring active threads only | Misses queue wait and starvation | Queue depth, age, task duration |
| Shutting down pools before the resources they use | Workers access closed resources | Drain workers before closing dependencies |
| Holding locks while waiting on Futures in another pool | Deadlock/starvation | Async composition and dependency ordering |

## 21. Implementation Checklist

- [ ] Classify CPU-bound, blocking I/O, latency-sensitive, batch, and control-plane work.
- [ ] Separate executors only when real workload/SLO/failure-mode differences exist.
- [ ] Size CPU pools by CPU quota and headroom.
- [ ] Size I/O pools by wait time and downstream capacity.
- [ ] Give each executor a bounded queue and explicit rejection policy.
- [ ] Base queue capacity on queue wait SLOs and memory budgets.
- [ ] Enforce byte budgets for tasks holding large payloads.
- [ ] Add semaphores/bulkheads per connection pool or dependency.
- [ ] Keep blocking work off event loops and the common pool.
- [ ] Virtual threads still enforce admission and resource concurrency limits.
- [ ] Propagate deadlines/cancellations across async stages.
- [ ] Rejection, cancellation, and shutdown clean up resources by ownership.
- [ ] Never hold locks/connections/permits while blocking on another pool or during backoff.
- [ ] Context propagation does not leak `ThreadLocal` state.
- [ ] Executor owners and shutdown order are explicit.
- [ ] Monitor queue wait, queue age, execution duration, and rejections.
- [ ] Load-test slow dependencies, bursts, batch backlogs, and shutdown.

Do not share executors across workloads with different waiting profiles when they can starve one another or break each other's SLOs. Separate CPU-bound, blocking I/O, batch, and control-plane work as actually needed; set independent worker, queue, and downstream concurrency limits; maintain a global budget for CPU, memory, file descriptors, and dependencies. Executor isolation prevents one task group from taking workers from another, while bounded admission, deadlines, cancellations, and clear resource ownership keep the whole service stable under rising load or downstream degradation.
