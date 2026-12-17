# Choosing an Executor for CPU-Bound and I/O-Waiting Workloads

An executor determines how an application queues tasks, assigns workers, and limits the number of concurrent jobs. Choosing the right executor helps utilize CPU efficiently, keep latency stable, and protect runtime resources such as heap, native threads, sockets, connection pools, and buffers. A poor choice can cause CPU oversubscription, keep workers tied up while waiting on I/O, let queues grow unbounded, or overload downstream dependencies.

Two workload groups must be distinguished first:

- **CPU-bound:** most of the task's time is spent using the CPU for computation. Examples: encryption, compression, image processing, numerical computation, or in-memory data transformation.
- **I/O-bound:** most of the task's time is spent waiting for a database, network, file, or another service. Examples: HTTP calls, database queries, reading files, or waiting on a message broker.

A good executor is not just about having the right thread count. It also requires a bounded queue, an overload policy, timeouts, clear ownership, and a shutdown procedure. This lesson helps you choose an executor based on workload characteristics, estimate initial concurrency, and verify the configuration with metrics instead of using a single thread count for every type of load.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between CPU-bound, I/O-bound, and mixed workloads.
- Explain the roles of workers, the queue, `corePoolSize`, `maximumPoolSize`, and the rejection policy.
- Choose a fixed/bounded `ThreadPoolExecutor` for CPU-bound and blocking I/O tasks.
- Understand when `ForkJoinPool`, virtual threads, or non-blocking I/O are more appropriate.
- Estimate an initial worker count from effective CPUs and the wait/compute ratio.
- Bound queues and concurrency according to deadlines, heap, connection pools, and downstream capacity.
- Design backpressure and handle `RejectedExecutionException`.
- Manage executor ownership, shutdown, and cancellation.
- Measure throughput, p95/p99, queue wait, CPU, thread count, and dependency latency for tuning.

## 1. Classify Workloads Before Choosing an Executor

### 1.1. CPU-Bound

CPU-bound tasks continuously execute computation instructions and rarely yield the CPU for I/O. When a worker is processing, it typically needs CPU time from the scheduler for most of its execution.

Examples:

- Data encryption/decryption.
- Compression/decompression.
- Image resizing or transformation.
- Computing large reports in memory.
- Data analysis, scoring, or numerical processing.
- Parsing/transforming large payloads when CPU cost dominates.

For CPU-bound work, the useful number of workers is usually close to the effective CPU count allocated to the process/container. If the number of runnable workers significantly exceeds the CPU count, they must take turns on the CPU and can increase context switches, run queue length, cache misses, and tail latency.

### 1.2. I/O-Bound

I/O-bound tasks typically alternate between short bursts of CPU processing and waiting periods. While a platform thread waits on a database or network call, the CPU can process other work.

Examples:

- Calling REST/gRPC services.
- Querying a database.
- Reading/writing files.
- Waiting on a message broker or object storage.
- Waiting for a connection or response from a dependent service.

Because workers do not use the CPU continuously, the worker count can be larger than the effective CPU count. However, increasing workers is only useful if downstream systems can handle that concurrency. If the database only allows 30 connections, creating 300 workers waiting on the database can increase queue depth and memory usage without increasing throughput.

### 1.3. Mixed Workloads

A single request may consist of multiple stages:

1. Receive the request and validate data.
2. Read data from the database.
3. Compute or transform the payload.
4. Call an external service.
5. Write the result.

If a worker holds the same thread across the entire blocking chain, I/O wait time prevents the worker from processing other work. You can separate CPU-bound and I/O-bound stages onto separate executors, but splitting must account for task handoff overhead, queues, ordering, and deadlines.

Multiple executors are not always necessary. Only split when workloads have different resource characteristics, require isolation, or need separate concurrency limits.

## 2. What Does an Executor Manage?

An executor is an abstraction that accepts tasks and decides when and where they execute. For `ThreadPoolExecutor`, the key components include:

- **Core workers:** the baseline number of workers the pool maintains per its configuration.
- **Maximum workers:** the maximum number of workers that can be created.
- **Work queue:** where tasks wait for a worker.
- **ThreadFactory:** creates threads and configures their names/attributes.
- **Rejection handler:** handles new tasks when the executor cannot accept more.
- **Lifecycle:** task acceptance, shutdown, and termination states.

General execution flow:

~~~mermaid
flowchart TD
    A[Caller submits task] --> B{Is executor running?}
    B -- No --> R[Reject task]
    B -- Yes --> C{Workers below core?}
    C -- Yes --> D[Create worker to run task]
    C -- No --> E{Queue accepts task?}
    E -- Yes --> F[Task waits in queue]
    E -- No --> G{Workers below maximum?}
    G -- Yes --> H[Create additional worker to run task]
    G -- No --> R
~~~

The diagram shows the typical logic of `ThreadPoolExecutor`. After a task is accepted by the queue, the executor also re-checks its state to handle races with shutdown; if the task cannot be kept in the executor, it may be removed and rejected.

An executor does not inherently make tasks faster. It organizes concurrency, queuing, and lifecycle. Processing capacity is still constrained by CPU, memory, network, connection pools, and dependencies.

## 3. How ThreadPoolExecutor Decides Between Creating a Worker and Queuing a Task

The decision order of `ThreadPoolExecutor` is critical when choosing a configuration:

1. If the number of running workers is less than `corePoolSize`, the executor generally creates a new worker to run the task.
2. Once `corePoolSize` is reached, the executor tries to place the task into the queue.
3. If the queue cannot accept the task, the executor tries to create a new worker up to `maximumPoolSize`.
4. If the queue is full and the pool has reached `maximumPoolSize`, the task is rejected according to the `RejectedExecutionHandler`.

This means queue capacity directly affects whether the pool ever scales from core to maximum.

### Example with an Unbounded Queue

`Executors.newFixedThreadPool(n)` uses a fixed number of workers but an unbounded queue by default. When all workers are busy, new tasks continue to be accepted by the queue. Because the queue never fills up, the pool never needs to scale beyond core size, and tasks can accumulate indefinitely.

`Executors.newSingleThreadExecutor()` also uses an unbounded queue. It is useful for sequential processing, but it does not protect the application from unbounded growth in pending tasks.

An unbounded queue can cause:

- Heap growth because the queue retains `Runnable`/`Callable` instances and the objects captured by tasks.
- Requests waiting longer than their deadlines.
- Increasing latency even though the worker count stays constant.
- Native resources being held if tasks acquired connections/buffers before submission.
- `OutOfMemoryError` if the sustained submission rate exceeds the processing rate.

Therefore, for workloads that can grow without bound, you need a bounded queue and a clear overload policy.

### Example with SynchronousQueue

`Executors.newCachedThreadPool()` uses a `SynchronousQueue`, which does not hold tasks in a conventional queue; tasks must be handed off directly to a worker. The pool can create a very large number of platform threads under increasing load, with a very high `maximumPoolSize`.

A cached pool can fit some short-lived, bursty workloads that are already bounded at another layer. However, if tasks block for long periods or traffic is unbounded, the native thread count can grow sharply. Do not use it as the default choice for every I/O service.

## 4. Choosing an Executor for CPU-Bound Workloads

For CPU-bound workloads, the baseline is typically a worker count close to the effective CPU count. You can start from:

**CPU worker baseline ≈ effective CPU count**

The runtime can report the number of available processors:

~~~java
int cpuCount = Runtime.getRuntime().availableProcessors();
~~~

This value is usually a reasonable starting point on modern container-aware JVMs. However, verify CPU quotas, cpusets, JDK version, and runtime configuration. With fractional quotas or complex environments, `availableProcessors()` may not perfectly represent the CPU time budget.

For example, if a container is allocated 4 effective CPUs, you can start benchmarking with 4 CPU-bound workers. If tasks have critical sections, memory bandwidth limits, or GC pressure, the optimal worker count may be lower or slightly different.

### Configuring a CPU Pool with a Bounded Queue

~~~java
int cpuWorkers = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuExecutor = new ThreadPoolExecutor(
    cpuWorkers,
    cpuWorkers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(128),
    namedThreadFactory("cpu-worker"),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Both pool examples use the following worker-naming helper. Prefixing thread names by workload type helps filter thread dumps and distinguish CPU workers from I/O workers:

~~~java
static ThreadFactory namedThreadFactory(String prefix) {
    AtomicInteger sequence = new AtomicInteger();
    ThreadFactory delegate = Executors.defaultThreadFactory();

    return task -> {
        Thread thread = delegate.newThread(task);
        thread.setName(prefix + "-" + sequence.incrementAndGet());
        return thread;
    };
}
~~~

The helper requires imports for `ThreadFactory`, `Executors`, and `AtomicInteger`. In production code, you can add an uncaught exception handler and configure the daemon flag according to the service's lifecycle.

This configuration provides:

- A fixed worker count close to the effective CPU count.
- A queue of at most 128 tasks to absorb short bursts.
- `AbortPolicy` so callers receive `RejectedExecutionException` when both the pool and queue are full.

`128` is only an illustrative value. Choose the queue size according to deadlines and processing throughput. If a CPU-bound task takes 200 ms, a queue of 128 tasks can create wait times exceeding the deadlines of many requests.

### Why Not Increase the CPU Pool to Hundreds of Workers?

If a container only has 4 CPUs, 100 CPU-bound workers do not make the system compute in parallel on 100 cores. Many workers will compete for 4 CPUs, increasing run queue length, context switches, and cache pressure. Throughput may stagnate or drop while p95/p99 latency increases.

If you need to handle more requests, limit the number of concurrently running CPU tasks and use queues/admission control to regulate waiting work.

## 5. Choosing an Executor for I/O-Bound Workloads

For I/O-bound workloads using blocking APIs, workers may spend long periods waiting. The initial worker count can exceed the CPU count to compensate for wait time.

A commonly used heuristic is:

**N_threads ≈ N_CPU × U_CPU × (1 + W/C)**

Where:

- `N_CPU`: effective CPU count.
- `U_CPU`: target CPU utilization, between 0 and 1.
- `W`: average wait time of a task.
- `C`: average CPU time of a task.

Example:

- 8 effective CPUs.
- Target CPU utilization of 0.8.
- Each task uses 20 ms of CPU.
- Each task waits on I/O for 80 ms on average.

Estimate:

**N_threads ≈ 8 × 0.8 × (1 + 80/20) = 32**

You can start testing around 32 workers and measure from there. This is a heuristic, not a formula guaranteed to be optimal. Wait times can have long-tail distributions; dependencies have connection limits; requests have deadlines; and queues and memory are also finite.

### Configuring a Bounded I/O Pool

~~~java
ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
    16,
    64,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(256),
    namedThreadFactory("io-worker"),
    new ThreadPoolExecutor.AbortPolicy()
);

ioExecutor.allowCoreThreadTimeOut(true);
~~~

This example allows the pool to grow from 16 up to a maximum of 64 workers when the queue is full. Workers above core can terminate after an idle period; core workers are also allowed to time out via `allowCoreThreadTimeOut(true)`.

The values 16, 64, and queue size 256 are illustrative only. While the queue is not full, the pool queues tasks after reaching core rather than immediately scaling to 64. Keep this queue-before-grow order in mind when tuning.

### Constraining by Dependency Capacity

Suppose an I/O pool has 64 workers, but the database connection pool only has 20 connections. If all 64 workers need the database at the same time, at most 20 workers can use a connection simultaneously; the rest must wait for a connection while holding their threads, task contexts, and object graphs.

You can choose one of these approaches:

- Reduce the concurrency of database-accessing code closer to the connection capacity.
- Use a semaphore to bound concurrent operations.
- Separate executors per dependency if isolation is required.
- Use an async/non-blocking client where appropriate.
- Set acquisition timeouts and request deadlines.

Do not increase worker counts just to mask connection wait time. Inspect active/idle/pending pool metrics, acquisition latency, and database capacity.

## 6. Executors for Mixed Workloads

A workload with both CPU and I/O steps can use separate executors so each group has an independent budget.

Example:

~~~java
CompletableFuture
    .supplyAsync(() -> loadFromRemote(id), ioExecutor)
    .thenApplyAsync(data -> transform(data), cpuExecutor)
    .thenComposeAsync(result -> saveResult(result), ioExecutor);
~~~

This example uses the I/O executor for remote operations and the CPU executor for data transformation. In real applications, handle exceptions, timeouts, cancellation, and deadlines across the entire future chain. If an executor is not specified on async stages, some `CompletableFuture` overloads may fall back to `ForkJoinPool.commonPool()`.

Separating executors helps:

- Prevent I/O workers from exhausting the CPU worker budget.
- Prevent CPU-bound tasks from being delayed by network call backlogs.
- Maintain separate metrics and queue limits for each group.
- Apply rejection policies tailored to each task type.

However, splitting executors also introduces extra queues and task handoff points. If a chain has multiple stages, each queue can retain payloads or contexts. Avoid passing large objects across multiple queues unnecessarily; avoid holding connections or direct buffers while a task is merely waiting in another queue.

## 7. ForkJoinPool for Decomposable Tasks and Work Stealing

`ForkJoinPool` fits workloads that can be decomposed into small, independent, or recursive tasks—such as tree processing, parallel computation, and certain CPU-bound data pipelines.

Work stealing allows idle workers to take tasks from other workers' queues to balance load. This is useful when computation branches have uneven execution times.

Example:

~~~java
ForkJoinPool pool = new ForkJoinPool(
    Runtime.getRuntime().availableProcessors()
);

try {
    Result result = pool.invoke(new ComputeTask(input));
    consume(result);
} finally {
    pool.shutdown();
}
~~~

Here `ComputeTask` is an application-defined `RecursiveTask` or `RecursiveAction`. A pool with parallelism close to the effective CPU count is a common baseline for CPU-bound work.

### Do Not Arbitrarily Run Blocking I/O on the Common Pool

`ForkJoinPool.commonPool()` is a JVM-wide shared pool and may be used by parallel streams or `CompletableFuture` async stages without an explicit executor. If tasks in the common pool wait long periods on a database or network, workers can be occupied and starve other tasks.

For blocking operations:

- Use a dedicated executor for blocking I/O.
- Use async/non-blocking APIs where appropriate.
- If blocking inside `ForkJoinPool` is unavoidable, consider `ManagedBlocker` and test the workload behavior.
- Never allow an uncontrolled task to monopolize the shared common pool.

Do not use the common pool as the default executor for every kind of work in a server application.

## 8. Virtual Threads for High-Concurrency Blocking Tasks

Virtual threads have been officially supported since JDK 21 and fit models with many blocking tasks, especially when code uses synchronous APIs and benefits from a thread-per-task style.

You can create one virtual thread per task:

~~~java
try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Response> future = executor.submit(
        () -> httpClient.send(request, BodyHandlers.ofString())
    );

    Response response = future.get();
    process(response);
}
~~~

The example above requires JDK 21 or later. `ExecutorService` has implemented `AutoCloseable` since JDK 19; try-with-resources closes the executor and waits for managed tasks to finish according to the API contract.

A virtual thread executor is not a platform thread pool with a fixed worker count. The JVM scheduler maps many virtual threads onto carrier platform threads. When a virtual thread blocks on a runtime-supported operation, it can yield its carrier so another virtual thread can run.

### Virtual Threads Do Not Replace Load Limits

Creating many virtual threads does not mean you should send unlimited requests to a database or external service. You still must bound:

- Database connections and transactions.
- HTTP connections and concurrent requests.
- Sockets and file descriptors.
- Direct buffers and native memory.
- Queues/pending tasks and heap retaining request contexts.
- Downstream dependency rate limits.

You can use a `Semaphore` to limit concurrent operations to a dependency:

~~~java
Semaphore databaseSlots = new Semaphore(20);

Response queryDatabase(Query query) throws InterruptedException {
    databaseSlots.acquire();
    try {
        return databaseClient.query(query);
    } finally {
        databaseSlots.release();
    }
}
~~~

This example limits concurrent database operations to 20. In real code, apply a timeout/deadline to acquisition, handle interrupts, and ensure permits are released exactly once. If a semaphore protects only a specific operation, do not hold the permit while performing unrelated work.

Virtual threads reduce the overhead of managing many waiting tasks, but they do not increase CPU capacity and do not make dependencies process faster.

## 9. Non-Blocking I/O and Event Loops

With non-blocking I/O, a small number of event-loop threads can monitor many sockets and continue processing when events become ready. A thread is not tied up exclusively for each waiting I/O operation.

This model can suit systems with many concurrent connections, but it requires:

- No blocking calls on event-loop threads.
- No long-running CPU-bound tasks on the event loop.
- Offloading heavy CPU work to a dedicated executor.
- Bounding pending operations and buffers.
- Applying backpressure when downstream is slow.
- Managing cancellation and timeouts for every operation.

Having few event-loop threads does not mean the system has no concurrency limits. Sockets, memory, request state, queues, and downstream dependencies can still be exhausted.

Do not mix blocking database calls or long file I/O into the event loop because a single blocked thread can stall many other connections.

## 10. Scheduled Executors and Periodic Tasks

`ScheduledThreadPoolExecutor` is suitable for timers, delayed execution, and periodic tasks. It should not become the place where heavy CPU work or slow I/O runs without control.

Example:

~~~java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(2);

ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
    this::refreshMetrics,
    0,
    30,
    TimeUnit.SECONDS
);
~~~

If a task runs longer than the period, successive executions of the same periodic task do not run concurrently in `scheduleAtFixedRate`; the next run may start late. With `scheduleWithFixedDelay`, the delay interval is measured after the previous run finishes.

If a scheduled task calls a slow dependency, consider dispatching the processing to an appropriate executor and keeping the scheduler solely as the trigger. Keep the `ScheduledFuture` so you can cancel it when the component shuts down.

## 11. Queue Capacity, Latency, and Backpressure

Queues absorb short bursts, but they do not create additional processing capacity. If the long-term arrival rate exceeds the processing rate, the queue will keep growing until it fills up or memory runs out.

Key principles:

- Use bounded queues for workloads that can spike.
- Choose capacity based on burst size and deadlines, not "as large as possible."
- Measure queue wait time separately from task execution time.
- Do not hold connections, file handles, or direct buffers while a task is only waiting in a queue.
- Do not queue tasks whose deadline has already expired; drop them early if their result is no longer useful.
- When the queue is full, reject, slow down intake, or apply backpressure.

### Little's Law

In a stable system, Little's Law states:

**L = λ × W**

Where:

- `L` is the average number of items in the system.
- `λ` is the average throughput.
- `W` is the average time an item spends in the system.

For example, if a system completes 200 tasks/second and the average time from admission to completion is 0.5 seconds, the average number of tasks in the system is approximately 100. This count includes running tasks and waiting tasks according to the chosen measurement boundary.

Little's Law explains why queue depth and latency grow together. It does not prescribe an optimal queue capacity, but it reminds us that holding too many concurrent tasks increases live objects and contexts.

### Estimating Queue Wait Time

A simple estimate when a pool is saturated:

**Queue wait ≈ tasks ahead / total processing throughput**

If 8 workers each process an average of 40 tasks/second, total throughput is nearly 320 tasks/second when tasks are independent and CPU/dependencies are not bottlenecks. A queue with 320 tasks ahead can produce roughly one second of wait time. This is only an estimate; variable service times, heterogeneous tasks, and scheduling cause actual results to differ.

Queue capacity must stay below the level where tasks miss their deadlines before starting.

## 12. Rejection Policies and Overload Handling

When an executor cannot accept a task, its `RejectedExecutionHandler` is invoked. Common policies:

| Policy | Behavior | When Appropriate / Risks |
|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Appropriate when the caller needs to know the task was rejected and handle it explicitly |
| `CallerRunsPolicy` | Caller executes the task itself if the executor is not shut down | Can apply backpressure to the caller; dangerous if the caller is an event loop or latency-sensitive thread |
| `DiscardPolicy` | Drops the new task without reporting an error | Only appropriate if task loss is acceptable and tracked with dedicated metrics |
| `DiscardOldestPolicy` | Drops the oldest task in the queue and retries submitting the new task | Can lose older tasks; requires understanding ordering and idempotency |

`AbortPolicy` is usually the most observable option because overload surfaces as an exception. Callers must catch it and translate it into an appropriate response, bounded retry, or backpressure.

Do not retry immediately upon rejection. Hot retries add load to the very executor that is already full. When retrying is appropriate, use a deadline, backoff, and jitter; in many cases it is better to fail fast so the caller can back off.

`CallerRunsPolicy` should not be used on an event-loop thread or a thread serving many other requests if running the task can block for a long time. It can slow down the caller and create useful backpressure in some pipelines, but you must evaluate the call path.

## 13. Setting Task Timeouts and Deadlines

Timeouts bound how long a task waits or runs. Distinguish among:

- **Queue wait timeout:** how long a task is allowed to wait before starting.
- **Execution timeout:** how long a task is allowed to execute.
- **Dependency timeout:** how long to wait on a database/network/file operation.
- **Request deadline:** total time from receiving the request to completing the response.

A request with a 2-second deadline should not sit in a queue for 3 seconds before starting. When submitting, pass the deadline or remaining time budget into the task; before each I/O step, recompute the remaining budget.

`Future.get(timeout)` only bounds how long the caller waits for the result. It does not automatically stop the running task. On timeout, call `cancel(true)` or use an appropriate cancellation mechanism, and ensure the task responds to interrupts or cancellation tokens.

Do not configure per-layer timeouts independently without accounting for the total deadline. For example, three dependencies each with a 2-second timeout can cause a sequential request to take nearly 6 seconds.

## 14. Do Not Hold Expensive Resources While Waiting in a Queue

A queue retains references to its tasks. If a task captures request contexts, payloads, buffers, or service objects, those objects remain reachable until the task completes or is removed from the queue.

A serious bug is acquiring a connection or direct buffer before submitting:

~~~java
Connection connection = dataSource.getConnection();
executor.submit(() -> process(connection));
~~~

If the task waits long in the queue, the connection is held even though it is unused. Many such tasks can exhaust the connection pool.

A better approach is to acquire resources close to the point of use inside the task while enforcing timeouts:

~~~java
executor.submit(() -> {
    try (Connection connection = dataSource.getConnection()) {
        process(connection);
    }
});
~~~

This example assumes pool acquisition has a configured timeout. Handle exceptions and deadlines appropriately. If the task is rejected before running, no connection needs to be returned.

The same principle applies to file handles, sockets, direct buffer leases, and semaphore permits. Acquire them only when the task is about to use them, and release them in `finally` / `try-with-resources`.

## 15. Choosing an Executor by Workload Group

| Workload | Initial Choice | Concurrency | Key Controls |
|---|---|---|---|
| Independent CPU-bound | Fixed `ThreadPoolExecutor` | Close to effective CPUs | Bounded queue, CPU saturation, rejection |
| Recursive/decomposable CPU-bound | `ForkJoinPool` | Parallelism close to effective CPUs | Avoid arbitrary blocking, task granularity |
| Blocking I/O with platform threads | Bounded `ThreadPoolExecutor` | Can exceed CPUs based on wait/compute | Connection cap, timeout, queue, native threads |
| High-concurrency blocking tasks | Virtual-thread-per-task executor | High task count with admission control | Semaphores, downstream limits, memory |
| Event-driven network | Non-blocking I/O / event loop | Many sockets on few event-loop threads | Never block event loop, buffers and backpressure |
| Timer / periodic triggers | `ScheduledThreadPoolExecutor` | Few scheduler threads | Cancel tasks, offload heavy work to another executor |
| Ordered sequentialization | Single-thread executor or dedicated queue | One worker for sequential stream | Bounded queue, tasks must not block indefinitely |

These are starting points, not rigid rules. A service may need multiple executors by dependency or work type, but keep the pool count small enough to manage ownership, queues, and shutdown cleanly.

## 16. End-to-End Example: Image Processing and Database Persistence Service

An API receives images, resizes them, and stores metadata:

- Reading the image from the request or object storage: I/O-bound.
- Decoding, resizing, encoding: CPU-bound.
- Writing metadata: database I/O-bound.

It can be organized as:

1. Admission control limits the number of in-flight image-processing requests.
2. An I/O executor or virtual threads perform the read operation.
3. A CPU executor with workers close to effective CPUs performs decode/resize/encode.
4. An I/O executor performs metadata persistence.
5. A connection pool bounds concurrent database transactions.
6. A buffer pool bounds direct memory and lease duration.
7. A deadline spans the entire request so tasks do not linger in queues too long.
8. Rejections are translated into observable overload responses.
9. Shutdown stops accepting requests, drains tasks, and closes resources in order.

~~~mermaid
flowchart TD
    A[Receive request] --> B[Admission control]
    B --> C[I/O: read image]
    C --> D[CPU executor: decode/resize/encode]
    D --> E[I/O: write metadata]
    E --> F[Return response]
    C -. timeout/reject .-> X[Cancel or report overload]
    D -. timeout/reject .-> X
    E -. timeout/reject .-> X
~~~

If the CPU pool has 8 workers and each image takes 100 ms of CPU, CPU processing capacity is bounded. Increasing I/O workers will not make resizing faster. If the database pool only has 20 connections, increasing I/O concurrency to 200 may simply leave 180 additional tasks waiting for a connection.

Each stage must measure queue wait and execution time separately to pinpoint the bottleneck. Do not look only at total latency and increase every thread pool at once.

## 17. Metrics to Monitor When Selecting an Executor

### Executor Metrics

- Pool size, core size, and maximum size.
- Active worker count.
- Queue depth and queue wait time.
- Task submission rate, completion rate, and execution duration.
- Rejected task count.
- Completed task count.
- Shutdown/termination state.

### JVM and OS Metrics

- Platform thread count and thread state distribution.
- Virtual thread/task count if applicable.
- CPU utilization, run queue, context switches, and throttling.
- Heap usage, allocation rate, and GC pauses.
- Native memory/RSS and thread stack budget.
- Container memory limit and pids limit.

### Dependency Metrics

- Connection pool active/idle/pending counts.
- Connection acquisition latency and timeouts.
- HTTP in-flight requests, response latency, and error rates.
- Socket/file descriptor counts.
- Direct buffer pool count/capacity/memory used.
- Retry rate and deadline exceeded count.

### Reading Signals

| Observation | Likely Cause | Investigation Direction |
|---|---|---|
| CPU near saturation, CPU queue growing | CPU pool under-provisioned or tasks too heavy | CPU profile, algorithms, worker count |
| High CPU, throughput flat as workers increase | Oversubscription or contention | Run queue, context switches, locks |
| High active I/O pool, connection pending growing | Dependency/pool is the bottleneck | Connection cap, query latency, concurrency |
| Queue continuously growing, rejections rising | Arrival rate exceeds service rate | Backpressure, admission control, capacity |
| Thread count/RSS growing with pool max | Pool scaling too large or tasks blocking | Thread dump, native stack, timeouts |
| Low queue, low CPU, high latency | Waiting on dependency or external lock | Thread dump, dependency latency |
| Rejections rising while dependency is healthy | Queue/worker sizing or burst policy mismatch | Task duration, queue wait, arrival pattern |

## 18. Benchmarking Procedure for Choosing Worker Count

1. Classify the workload and measure CPU time versus wait time percentages.
2. Determine effective CPUs, memory limit, pids limit, and dependency capacity.
3. Choose a baseline worker count: near CPU count for CPU-bound; wait/compute heuristic for blocking I/O.
4. Configure a bounded queue and an observable rejection policy.
5. Keep dataset, JDK, JVM flags, CPU quota, memory limit, and dependencies identical when comparing.
6. Warm up the JVM, JIT, connection pools, and caches before measuring.
7. Test a controlled concurrency sweep, e.g., 1, 2, 4, 8, 16, 32 depending on the budget.
8. Record throughput, p50/p95/p99, queue wait, execution time, CPU, thread count, GC, rejections, and dependency latency.
9. Run each configuration long enough to reduce noise.
10. Pick a configuration region that meets SLOs with headroom, not just the configuration with the highest peak throughput.
11. Test bursts, slow dependencies, timeouts, cancellation, and shutdown.

Do not change worker count, queue size, and CPU limit simultaneously if the goal is to isolate cause and effect. Each experiment should vary one intentional parameter group.

### When to Stop Increasing Workers

Stop increasing concurrency when:

- Throughput stops improving meaningfully.
- p95/p99 latency begins to degrade.
- CPU is saturated or throttling increases.
- Queue wait grows rapidly.
- Dependency latency or pending connections increase.
- Rejections/timeouts rise.
- Native memory or thread count approaches limits.

A good configuration usually lies in a stable plateau, not a fragile point optimum.

## 19. Executor Ownership and Shutdown

Every executor needs a clear owner. The owner is responsible for:

- Creating the executor and naming its threads.
- Configuring workers, the queue, and the rejection policy.
- Monitoring tasks and handling failures.
- Stopping admission of new tasks on shutdown.
- Canceling or draining pending tasks according to policy.
- Waiting for running tasks to complete within a deadline.
- Cleaning up dependencies after workers have stopped using them.
- Recording tasks that failed to stop on time.

If a component is injected with a shared executor, that component is only a borrower. It must not shut down the owner's executor; it should only cancel tasks it submitted itself if the contract permits.

Graceful shutdown example:

~~~java
executor.shutdown();

try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        recordUnstartedTasks(neverStarted);
    }
} catch (InterruptedException interrupted) {
    List<Runnable> neverStarted = executor.shutdownNow();
    recordUnstartedTasks(neverStarted);
    Thread.currentThread().interrupt();
}
~~~

`shutdown()` stops accepting new tasks while allowing already-accepted tasks to continue running. `shutdownNow()` attempts to interrupt running tasks and returns tasks that never started; it does not guarantee every running task stops immediately. Tasks must support interruption/cancellation and clean up resources in `finally`.

## 20. Common Anti-Patterns

- Using a single executor for CPU-bound, blocking I/O, and scheduled work together.
- Using an unbounded queue without measuring queue wait or heap retention.
- Using a cached thread pool for workloads whose concurrency can grow unbounded.
- Increasing `maximumPoolSize` without understanding queue-before-grow behavior.
- Using the common `ForkJoinPool` for prolonged blocking I/O.
- Using `CallerRunsPolicy` on an event loop or latency-sensitive request thread.
- Retrying immediately when a task is rejected.
- Acquiring a connection or direct buffer before the task actually executes.
- Setting per-layer timeouts without an overall deadline.
- Creating an executor per request and forgetting to shut it down.
- Shutting down a shared executor owned by another component.
- Increasing worker counts without measuring dependency capacity.
- Watching only CPU utilization while ignoring queue wait and p95/p99.
- Using virtual threads without bounding requests sent to dependencies.

## 21. Executor Selection Checklist

- [ ] Workload classified as CPU-bound, I/O-bound, or mixed.
- [ ] Effective CPU count and CPU quota verified.
- [ ] CPU worker baseline set near effective CPUs and benchmarked.
- [ ] I/O concurrency estimated from wait/compute and bounded by dependencies.
- [ ] Core worker → queue → maximum worker → rejection order understood.
- [ ] Queue is bounded with capacity aligned to deadlines.
- [ ] Rejection policy handled explicitly.
- [ ] Common pool not arbitrarily used for prolonged blocking I/O.
- [ ] Virtual threads used for suitable workloads with admission control.
- [ ] Event loops never blocked by long-running tasks.
- [ ] Tasks do not hold connections/buffers while waiting in queues.
- [ ] Queue wait, execution time, active workers, rejections, and dependency metrics collected.
- [ ] Timeouts/deadlines and cooperative cancellation implemented.
- [ ] Executor has explicit ownership, `ThreadFactory`, and shutdown procedure.
- [ ] Benchmarks use representative workloads and resource limits.
- [ ] Configuration meets target throughput and tail latency with headroom.

## Conclusion

CPU-bound and I/O-bound workloads require different executor choices. CPU-bound work usually starts with workers close to the effective CPU count because adding workers beyond CPU capacity leads to oversubscription. Blocking I/O may require more workers due to wait time, yet concurrency must remain bounded by connection pools, sockets, memory, deadlines, and dependency capacity.

`ThreadPoolExecutor` must be understood together with its queue and rejection policy: after reaching core size, the executor typically queues tasks first; only when the queue cannot accept a task does it try to expand up to maximum size. Unbounded queues can retain tasks and object graphs indefinitely. `ForkJoinPool` fits decomposable CPU-bound tasks; virtual threads help with many blocking tasks; non-blocking I/O suits event-driven workloads as long as the event loop is never blocked.

Choose a baseline, measure queue wait, execution time, throughput, p95/p99, CPU, thread/native memory, and dependency latency, and then tune. An executor with a bounded queue, backpressure, deadlines, clear ownership, and proper shutdown keeps runtime resources under control as load increases.
