# Managing Executors Used in CompletableFuture Chains

A `CompletableFuture` chain can span multiple steps: reading data, transforming, calling another service, writing results, and handling errors. Each step may run on a different thread depending on how stages are chained. Without explicit executor management, a blocking task may occupy a common pool thread, a heavy computation step may run on an I/O thread, or an executor may be shut down before the next stage is scheduled.

`CompletableFuture` represents state and dependency relationships between asynchronous results. It does not own executors, does not determine application resource budgets, and does not manage the lifecycle of application-created thread pools. The component that creates an executor must define its owner, sharing scope, worker/queue limits, and shutdown timing. Each stage should be assigned an executor appropriate for its workload type or intentionally run inline when the operation is very brief.

## 1. Relationship Between CompletableFuture and Executor

`CompletableFuture` represents a result that can complete in the future. Methods such as `thenApply`, `thenCompose`, `thenCombine`, `handle`, and `whenComplete` create stages dependent on the previous result.

The executor determines where submitted asynchronous tasks execute. A chain may use multiple different executors; `CompletableFuture` itself neither holds ownership nor closes those executors automatically.

Example pipeline:

~~~text
load data (I/O executor)
       |
       v
normalize (CPU executor)
       |
       v
call downstream (I/O executor)
       |
       v
assemble response (lightweight continuation)
~~~

When each step is assigned the right execution context, blocking tasks do not occupy compute workers and CPU-bound tasks do not congest I/O pools. When left unspecified, some stages may run on the thread that completed the previous stage or on the default async facility.

### 1.1. CompletableFuture Does Not Own Executors

A `CompletableFuture` may reference another stage and store result state. When calling `thenApplyAsync(action, executor)`, that executor is used to execute the action. The future does not become the owner of the executor.

This means:
- Closing/cancelling a `CompletableFuture` does not shut down the executor.
- Completing a stage does not close the executor.
- Multiple chains may share one executor.
- The component that created the executor must manage shutdown.
- A component merely injected with a shared executor must not unilaterally close it.

Separate ownership of asynchronous results from ownership of thread pools. This is foundational to avoiding accidentally shutting down shared resources or leaving an executor alive after its component stops.

## 2. Distinguishing Synchronous Stages and Async Stages

Stage-chaining methods generally come in two groups: non-async and async.

### 2.1. Non-Async Continuations

Methods such as `thenApply`, `thenAccept`, `thenRun`, `handle`, and `whenComplete` do not accept an `Executor`. The action may run on the thread that completed the previous stage or another thread participating in stage completion, depending on state and how completion happens.

If the source stage has already completed before registering the continuation, the action may execute immediately on the thread calling the chaining method. Therefore, never assume a non-async continuation always runs on a specific pool's worker.

Non-async is suited for very brief, non-blocking, low-CPU operations—for example, null checks, mapping a few fields, or recording a simple metric.

Do not put DB queries, blocking HTTP calls, large file reads, or heavy CPU processing inside non-async continuations unless you want those operations occupying the thread that completed the preceding stage.

### 2.2. Async Continuations Without an Executor

Methods such as `thenApplyAsync(action)`, `thenComposeAsync(action)`, `handleAsync(action)`, and `whenCompleteAsync(action)` do not accept an executor. They use `CompletableFuture`'s default async execution facility.

On common JDKs, the default facility is `ForkJoinPool.commonPool()`. If the common pool does not support the minimum parallelism required by the implementation, the JDK may spawn a new thread per async task. Do not rely on this fallback when designing thread budgets.

The common pool is a JVM-wide shared resource. Other libraries or components can use it as well. Putting long blocking tasks into the common pool can force unrelated tasks to wait for workers.

### 2.3. Async Continuations with an Explicit Executor

Overloads with an `Executor` parameter let you explicitly choose where execution occurs:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(this::loadData, ioExecutor)
                .thenApplyAsync(this::transform, cpuExecutor)
                .thenApplyAsync(this::format, cpuExecutor);
~~~

In this example, `loadData` runs on `ioExecutor`; `transform` and `format` run on `cpuExecutor`. This expresses execution intent clearly and helps monitor pools by workload.

If a step returns another `CompletableFuture`, use `thenCompose` or `thenComposeAsync` to flatten the result. Do not call `join()` inside `thenApply` just to wait on a child future.

## 3. When Should the Common Pool Be Used?

The common pool is convenient for short, non-blocking async tasks with moderate CPU cost. It avoids creating many separate pools for small jobs.

Do not treat the common pool as the default home for every task:
- Blocking I/O tasks can occupy workers for long periods.
- An overly long CPU-bound task can slow down other tasks.
- Queue and worker capacity are not under your service's exclusive control.
- Multiple libraries in the same JVM may compete for the common pool.
- Shutting down a service does not mean shutting down the common pool; it is a JVM-wide shared resource.

If you need control over latency, concurrency, or per-dependency isolation, pass a dedicated executor to the relevant stage.

### 3.1. Do Not Block the Common Pool with get/join

Pattern prone to bottlenecks:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(() -> {
            return loadRemoteData().join();
        });
~~~

The task on the common pool waits for another future. If many tasks wait concurrently, workers can be held while the work needed to complete the future waits on the same resources or pool.

Compose stages instead of blocking:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(this::loadRemoteData)
                .thenCompose(Function.identity());
~~~

If `loadRemoteData` already returns a `CompletableFuture`, you can write directly:

~~~java
CompletableFuture<Result> result =
        loadRemoteData();
~~~

Use `thenCompose` when chaining a stage with a function returning a `CompletionStage`; avoid nested futures and avoid synchronous waiting inside workers.

## 4. Choosing Executors by Workload Type

A service can use multiple executors, but should separate them only when justified by resource isolation or lifecycle needs.

| Workload type | Typically suitable executor | Reason |
| --- | --- | --- |
| CPU-bound transform | Bounded pool sized to CPU budget | Avoids spawning too many runnable tasks competing for CPU |
| Blocking I/O | Dedicated bounded pool or virtual-thread executor with admission control | Isolates wait times and avoids occupying the common pool |
| DB query | Executor/bulkhead aligned with connection pool | Prevents many workers simultaneously waiting for connections |
| HTTP downstream | Per-dependency pool or bulkhead | One slow API does not exhaust capacity for other APIs |
| Very brief task | Non-async continuation or suitable shared pool | Avoids unnecessary executor-switching overhead |
| Scheduled work | Dedicated scheduler | Prevents periodic tasks from being blocked by long batches or I/O |

### 4.1. Separating CPU and I/O

Example:

~~~java
CompletableFuture<Response> pipeline =
        CompletableFuture.supplyAsync(this::readFromDatabase, dbExecutor)
                .thenApplyAsync(this::normalize, cpuExecutor)
                .thenComposeAsync(this::callRemoteService, httpExecutor)
                .thenApplyAsync(this::buildResponse, cpuExecutor);
~~~

Each stage is dispatched to an executor matching its workload type. `readFromDatabase` and `callRemoteService` may wait on I/O; `normalize` and `buildResponse` consume CPU.

If a stage only forwards data or performs a tiny transformation, a non-async continuation can avoid submitting an extra task. Base the decision on execution duration, blocking behavior, and thread context.

### 4.2. Isolating by Dependency

If DB and HTTP have different limits, you can use separate executors or semaphores per dependency. Not every dependency requires an independent thread pool; a bulkhead may suffice if adding pools increases overhead and complexity.

Example:
- DB connection pool has 24 connections for the service.
- HTTP downstream A permits 40 concurrent requests.
- HTTP downstream B permits only 8 concurrent requests.

The executor/permit budget must align with those limits. A pool with 100 workers does not mean the DB or downstream can handle 100 concurrent operations.

### 4.3. Do Not Create a New Executor per Request or Stage

Creating a new thread pool per request or per chain causes threads, queues, and schedulers to grow with load. It also makes lifecycle management difficult because there is no clear owner to shut down all pools.

Normally, a component/service creates executors during startup lifecycle, shares them across chains within the component scope, and shuts them down when the component stops. Never allocate a dedicated pool per `thenApplyAsync` call.

## 5. Designing Bounded Executors

Thread pools used by `CompletableFuture` should bound both worker count and queue size. A pool with bounded workers but an unbounded queue can still retain vast numbers of tasks and payloads.

### 5.1. Example ThreadPoolExecutor with a Bounded Queue

~~~java
ExecutorService ioExecutor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        namedThreadFactory("service-io-"),
        new ThreadPoolExecutor.AbortPolicy());
~~~

The pool has 8 workers and a queue capacity of at most 256 tasks. When capacity is exhausted, `AbortPolicy` throws `RejectedExecutionException`. These numbers are illustrative; choose them based on memory/task, latency, downstream connections, and CPU quota.

`Executors.newFixedThreadPool(n)` uses an unbounded queue. It has a fixed worker count, yet the backlog can still grow if submission rate exceeds completion rate. For services facing variable load, consider `ThreadPoolExecutor` with a bounded queue.

### 5.2. Choosing Rejection Policies Carefully

With `CompletableFuture`, the rejection policy directly affects whether stages can complete.

| Policy | Behavior | Impact on CompletableFuture |
| --- | --- | --- |
| AbortPolicy | Throws RejectedExecutionException | Rejection can complete the async stage exceptionally; caller must handle |
| CallerRunsPolicy | Runs task on submitting thread if executor is not shut down | May block thread completing prior stage; standard policy drops task on shutdown |
| DiscardPolicy | Drops new task without reporting error | Stage may never execute and never complete |
| DiscardOldestPolicy | Drops head task of queue then retries submitting new task | Dropped stage may never complete |

Do not use policies that silently drop tasks on executors running `CompletableFuture` stages unless an alternative stage-completion mechanism exists. A `CompletableFuture` waiting forever can retain request contexts and associated objects.

`CallerRunsPolicy` can apply backpressure, but the async task may execute inline on the thread completing the previous stage. If that thread is an event loop, request worker, or a thread holding a lock/connection, latency and correctness may change. When the executor is shut down, standard `CallerRunsPolicy` neither runs the task nor throws an exception; a custom handler is needed if callers must receive an explicit signal.

### 5.3. Sizing Queue Capacity by Memory and Wait Time

Queue capacity should be based on:
- Maximum waiting task count.
- Average and high-percentile retained bytes per task.
- Maximum acceptable wait time.
- Arrival rate and completion rate.
- Request deadlines.
- Downstream capacity.

A simple estimate:

~~~text
queued memory ≈ queued task count × retained bytes per task
~~~

If each task holds a 512 KiB payload and the queue holds 500 tasks, payloads alone can retain roughly 250 MiB, excluding object overhead and captured object graphs. For highly variable payload sizes, bound by bytes or bound input size in addition to queue count.

### 5.4. Rejections Must Translate into Explicit Outcomes

When an executor rejects a stage, the application must record it and return an appropriate error. Do not retry immediately and infinitely, as retries can saturate the queue even further.

Options include:
- Returning an overload response.
- Waiting with a timeout before submitting.
- Retrying with backoff and deadline.
- Using a durable queue with quotas if business logic requires deferred processing.
- Slowing down producers with admission control.

## 6. Ownership: Who Creates and Who Closes the Executor?

Every executor needs a single owner responsible for configuration, observability, and shutdown. Sharing an executor does not transfer ownership to every component using it.

| Executor type | Owner | Rule |
| --- | --- | --- |
| Executor created by a service | That service/component | Component shuts it down when lifecycle ends |
| Executor injected from application | Application or managing container | Consuming component does not shut it down itself |
| Executor shared across multiple services | Higher-level managing module | Only owner closes after borrowers have stopped |
| ForkJoinPool.commonPool() | JVM | Do not shut down in service lifecycle |
| Framework-managed executor | Framework/container | Follow framework lifecycle and configuration |

### 6.1. Component-Owned Executors

If a component creates an executor, the component must:
- Retain a reference to the executor.
- Configure workers, queue, and thread factory.
- Block new tasks when shutdown begins.
- Wait for chains using the executor to complete.
- Shut down the executor during lifecycle stop.
- Record rejected or incomplete tasks.

### 6.2. Injected or Shared Executors

If a constructor receives an `Executor` from the application:

~~~java
final class ReportService {
    private final Executor ioExecutor;

    ReportService(Executor ioExecutor) {
        this.ioExecutor = ioExecutor;
    }

    CompletableFuture<Report> createReport() {
        return CompletableFuture.supplyAsync(this::loadReport, ioExecutor);
    }
}
~~~

`ReportService` only borrows the executor to run stages. It must not call shutdown because doing so can break other services sharing the same pool.

A component may own a `CompletableFuture` chain without owning the executor. Both ownership boundaries must be documented clearly in docs and dependency injection configuration.

### 6.3. Do Not Shut Down the Common Pool

The common pool is shared across the JVM. Never call shutdown on `ForkJoinPool.commonPool()` from a service merely because that service uses `thenApplyAsync` without specifying an executor. Doing so can disrupt other components in the same process.

## 7. Managing Chain and Executor Lifecycles

An executor must remain available when async stages are scheduled. Shutting down too early can cause a subsequent stage to be rejected even after the preceding stage succeeded.

A common mistake:
1. Create an asynchronous chain.
2. Shut down the executor right after returning the `CompletableFuture`.
3. The first stage finishes later.
4. The continuation tries to submit to the already shut-down executor.
5. The chain fails to complete as expected or transitions to exceptional completion.

### 7.1. Do Not Shut Down the Executor Immediately After Submit

~~~java
CompletableFuture<Result> future =
        CompletableFuture.supplyAsync(this::load, executor)
                .thenApplyAsync(this::transform, executor);

executor.shutdown(); // Too early if the chain has not completed yet.
~~~

`shutdown` prevents new tasks from being accepted. Already queued tasks may proceed, but a continuation not yet submitted because the prior stage is still pending will need the executor later. An already shut-down executor will reject that continuation.

Do not close an executor just because the chain-building method returned. Tie the executor's lifecycle to its owning component and only shut it down after stopping new work and once chains have completed or been cancelled per policy.

### 7.2. Controlled Shutdown Sequence

A common sequence:
1. Stop accepting new requests or tasks.
2. Prevent creating new chains using the executor.
3. Wait for in-flight chains to complete within a deadline.
4. Cancel or mark timed-out remaining chains per policy.
5. Ensure callbacks/resource cleanup have finished.
6. Call `shutdown` on component-owned executors.
7. Wait for termination within a bounded duration.
8. If expired, call `shutdownNow` and record unstarted tasks.

Example:

~~~java
static void shutdownAndAwait(
        ExecutorService executor,
        Duration timeout) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(
                timeout.toMillis(), TimeUnit.MILLISECONDS)) {
            List<Runnable> pending = executor.shutdownNow();
            recordPendingTasks(pending.size());
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

This example applies only to executors owned by the component. Before calling this method, the component must stop creating new chains and handle stages that may still submit continuations. `shutdownNow` attempts to interrupt workers; it does not guarantee every running task stops immediately.

### 7.3. Tracking In-Flight Chains

For services handling continuous requests, track the count of accepted but not-yet-completed chains. During shutdown, stop admission first and wait for the counter to reach 0 within a deadline.

The counter should be incremented exactly once when a chain is accepted and decremented exactly once when the chain completes, including exceptional completion or cancellation. `whenComplete` can be used to record completion; the callback should be short and must not depend on an executor about to shut down unless necessary.

## 8. Composing Stages Properly and Avoiding Blocking Waits

`CompletableFuture` provides `thenApply`, `thenCompose`, and async variants to express dependencies. Using the right method avoids nested futures and avoids holding workers while waiting.

### 8.1. Use thenCompose for Async Operations

Avoid:

~~~java
CompletableFuture<CompletableFuture<User>> nested =
        loadAccountAsync().thenApply(this::loadUserAsync);
~~~

Prefer:

~~~java
CompletableFuture<User> user =
        loadAccountAsync().thenCompose(this::loadUserAsync);
~~~

`thenCompose` chains the future returned by the function into the pipeline. The caller receives one future representing the final result instead of having to handle nested futures.

### 8.2. Avoid join/get Inside Workers

Do not submit tasks to the same bounded executor and then block waiting on child tasks needing workers from that same pool. If every worker waits on queued child tasks, the pool can experience starvation.

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(() -> {
            return anotherFuture().join();
        }, executor);
~~~

Compose instead:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(this::loadInput, executor)
                .thenCompose(this::continueAsync);
~~~

`join`/`get` may be appropriate at synchronous boundaries of the application where the caller genuinely needs the result and uses a suitable timeout. Avoid using them inside stages to simulate asynchronous composition.

### 8.3. Non-Async Callbacks Must Be Lightweight

`thenApply`, `whenComplete`, and `handle` may run on the thread completing the stage. If a callback logs synchronously, serializes large payloads, or calls remote services, the completing thread may be tied up for long periods.

Keep non-async callbacks short. If substantial work is needed, specify an executor explicitly using the `Async` overload.

## 9. Managing Resources Inside Stages

Each stage must identify which resources are allocated and who closes them. Do not keep connections, streams, or native buffers alive across multiple stages without a clear reason and owner.

### 9.1. Close Connections Inside the Stage Using Them

~~~java
CompletableFuture<User> user =
        CompletableFuture.supplyAsync(() -> {
            try (Connection connection = dataSource.getConnection()) {
                return queryUser(connection);
            } catch (SQLException failure) {
                throw new CompletionException(failure);
            }
        }, dbExecutor);
~~~

The connection is closed/returned to the pool when the query finishes, rather than being held while the chain moves on to HTTP calls or CPU transforms.

### 9.2. Do Not Return Closed Resources to Subsequent Stages

Do not return an `InputStream` or `Connection` out of a stage if `try-with-resources` already closed it before the next stage uses it. Pass already-read data, immutable DTOs, or a resource handle with explicitly transferred ownership.

If a resource must be passed across multiple stages, determine:
- Which stage owns the resource.
- Which stages only borrow it.
- When the resource is closed.
- What happens when a stage fails or is cancelled.
- Whether two stages can use it concurrently.

### 9.3. Cleanup When a Chain Fails

Use `try-with-resources` for resources scoped to a single stage. For resources spanning more than one stage, design an owner wrapper with idempotent closing and attach cleanup to every exit path: success, exceptional completion, timeout, and cancellation.

`whenComplete` can be used for recording or lightweight cleanup. If cleanup needs a separate executor, that executor must stay alive until the callback runs. Critical cleanup must not depend on a pool that has already shut down.

## 10. Exceptions and Exceptional Completion

When a stage throws an exception, normal dependent stages usually do not run. The chain transitions to exceptional completion until an error-handling stage such as `exceptionally`, `handle`, or `whenComplete` handles it.

### 10.1. exceptionally

Use `exceptionally` when mapping failures to a fallback of the same result type:

~~~java
CompletableFuture<Result> safe =
        pipeline.exceptionally(failure -> fallbackResult());
~~~

`exceptionally` handles only the failure branch. Do not use fallbacks to hide overload errors or rejections without recording metrics and preserving diagnosability.

### 10.2. handle

`handle` receives both result and error:

~~~java
CompletableFuture<Response> response =
        pipeline.handle((value, failure) -> {
            if (failure != null) {
                return mapFailure(failure);
            }
            return toResponse(value);
        });
~~~

If `handle` performs heavy work, use `handleAsync` with a suitable executor. Non-async `handle` may run on the thread that completed the prior stage.

### 10.3. whenComplete

`whenComplete` is suited for recording results, latency, or lightweight cleanup without modifying the original result when the callback succeeds:

~~~java
CompletableFuture<Result> observed =
        pipeline.whenComplete((value, failure) ->
                recordCompletion(value, failure));
~~~

If the `whenComplete` callback throws an exception, the returned stage may complete exceptionally. Do not let metrics/logging callbacks unintentionally alter business semantics.

### 10.4. Handling RejectedExecutionException

When an executor rejects an async task, the associated stage can complete exceptionally. Inspect the cause chain because the error may be wrapped in `CompletionException` or `ExecutionException` depending on how it is observed.

Record separately:
- Rejections due to a full queue.
- Rejections due to executor shutdown.
- Failures inside the task itself.
- Dependency timeouts.
- Caller cancellations.

Do not retry all exceptional completions as the same kind of error. Rejection due to shutdown is typically a lifecycle failure; retrying on a shut-down executor does not help.

## 11. Cancellation and Timeouts of CompletableFuture

Cancelling a `CompletableFuture` does not mean the background task is definitely interrupted or stopped. `CompletableFuture` manages completion state; it does not always control the execution mechanism of the underlying task.

### 11.1. cancel Does Not Guarantee Stopping Computation

~~~java
future.cancel(true);
~~~

With `CompletableFuture`, the `mayInterruptIfRunning` parameter is not used to control processing the way a typical `FutureTask` does; cancellation completes the future in the cancelled state but does not guarantee interrupting the thread running the computation.

If the task is performing I/O, timeouts/cancellations are needed at the HTTP client, JDBC statement, or corresponding API. If the task is computing, pass a cancellation token and check at safe points. Do not release permits or close resources solely because the future was cancelled if the operation is still using them.

### 11.2. orTimeout Does Not Automatically Stop the Task

~~~java
CompletableFuture<Result> bounded =
        pipeline.orTimeout(500, TimeUnit.MILLISECONDS);
~~~

`orTimeout` completes the `CompletableFuture` exceptionally if it has not completed within the specified time. It does not automatically ensure underlying I/O or CPU work stops. `completeOnTimeout` likewise only completes the future with a substitute value; it does not cancel the source computation.

Coordinate:
- Overall request deadline.
- Timeouts for connection acquisition and I/O.
- Cancellation tokens or real cancel APIs.
- Cleanup in `finally`.
- The rule of holding permits until the operation actually ends.

### 11.3. Cancellation Does Not Automatically Propagate Through the Entire Chain as Intended

Cancelling a dependent future does not automatically cancel every upstream stage, sibling stage, or out-of-JVM operation. A chain may have launched multiple independent tasks.

If business logic requires cancelling all work, design explicit cancellation propagation:
1. Create a cancellation token or scope for the request.
2. Pass the token into stages and downstream APIs that support cancel.
3. When the caller cancels, request each operation to stop.
4. Wait for or confirm operations stopped before cleaning up resources.
5. Record which stages completed, are stopping, or could not be cancelled.

## 12. Context Propagation Across Executors

When a stage switches to another executor, it may run on a different thread from the request-receiving thread. Do not assume `ThreadLocal` is automatically propagated across executors.

Contexts commonly requiring consideration:
- MDC/logging correlation IDs.
- `SecurityContext` or tenant identity.
- Trace/span context.
- Locale and request metadata.
- Transaction context if the framework has dedicated propagation.

You can capture context before submission and install/restore context inside a task wrapper. With frameworks, prefer official context propagation mechanisms. Avoid copying entire large request contexts into every stage as that increases retained heap.

When using wrappers, always restore the prior state in `finally` to prevent context leaks across tasks sharing worker threads.

## 13. Example Pipeline with Explicitly Owned Executors

The following example illustrates a component owning two executors: one for I/O and one for CPU. The component uses them across many requests and closes them when its lifecycle ends.

~~~java
final class DataPipeline implements AutoCloseable {
    private final ExecutorService ioExecutor =
            new ThreadPoolExecutor(
                    12, 12,
                    0L, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(300),
                    namedThreadFactory("pipeline-io-"),
                    new ThreadPoolExecutor.AbortPolicy());

    private final ExecutorService cpuExecutor =
            new ThreadPoolExecutor(
                    4, 4,
                    0L, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(100),
                    namedThreadFactory("pipeline-cpu-"),
                    new ThreadPoolExecutor.AbortPolicy());

    CompletableFuture<Response> execute(Request request) {
        return CompletableFuture
                .supplyAsync(() -> load(request), ioExecutor)
                .thenApplyAsync(this::normalize, cpuExecutor)
                .thenComposeAsync(this::enrich, ioExecutor)
                .thenApplyAsync(this::toResponse, cpuExecutor);
    }

    private Data load(Request request) {
        // Blocking I/O with its own timeout and resource cleanup.
        return loadFromStore(request);
    }

    private Normalized normalize(Data data) {
        return normalizeData(data);
    }

    private CompletableFuture<Enriched> enrich(Normalized data) {
        return callRemoteAsync(data);
    }

    private Response toResponse(Enriched data) {
        return buildResponse(data);
    }

    @Override
    public void close() {
        // Stop admission and wait for in-flight chains before this point.
        shutdownAndAwait(ioExecutor, Duration.ofSeconds(30));
        shutdownAndAwait(cpuExecutor, Duration.ofSeconds(30));
    }
}
~~~

The worker and queue numbers are illustrative. In production applications, factor in total CPU budget, DB/HTTP connection capacity, payload size, and replica count. `close` is called only by the owner after the service stops accepting new requests and in-flight chains have finished or been handled against deadlines.

If executors are injected from the application, the component should not implement `close` to shut down those executors; the application/container owns their lifecycle.

## 14. Observing Executors and CompletableFuture Chains

Monitor both executors and chains. A pool with a low queue depth yet slow chains may be waiting on external dependencies; a chain with many async stages can incur noticeable task-scheduling overhead.

| Group | Metrics to track | Purpose |
| --- | --- | --- |
| Executor | Pool size, active count, queue depth, completed task count | Identify worker saturation and backlog |
| Rejection | Rejected task count, cause, executor state | Distinguish overload from shutdown |
| Queue | Queue wait time, oldest task age | Identify tasks waiting too long |
| Stage | Stage duration, stage failure, executor name | Locate slow or failing stages |
| Chain | End-to-end latency, in-flight chain count | Monitor the entire request |
| Resource | DB pending, HTTP in-flight, sockets, RSS | Identify downstream or memory bottlenecks |
| Cancellation | Cancel requested, operation stopped, cleanup completed | Detect tasks still running after timeout |
| Context | Missing trace/security context, context cleanup | Ensure observability and isolation |

### 14.1. Naming Threads

Thread factories should assign names identifying the pool and workload, such as `pipeline-io-` and `pipeline-cpu-`. When reading thread dumps or JFR, thread names help pinpoint which stage is occupying workers.

Do not rely solely on thread names to identify tasks; add trace IDs, stage names, and executor metrics at the application level.

### 14.2. Timing Each Stage

Record start/end times for each stage, including:
- Time waiting in executor queue.
- Action execution time.
- Time waiting for semaphore/connection.
- I/O time.
- CPU transform time.

If only total chain time is measured, it is hard to tell which pool needs tuning. Separate queue wait from execution time to know whether to increase capacity, shed load, or optimize dependencies.

## 15. Testing Lifecycle and Failure Modes

Critical tests:
- Async stages run on the designated executor.
- Non-async continuations are not assumed to run on a fixed thread.
- Full queues trigger rejections that are observed and translated into proper errors.
- Executor shutdown before submitting the next stage is detected.
- Running chains complete before the owner shuts down the executor.
- Components using injected executors do not shut down shared executors.
- Exceptions in each stage reach the right handler.
- Cancellation does not release permits before operations stop.
- Timeouts are not mistaken for underlying computations having finished.
- Context/MDC is restored when stages execute on shared workers.
- Blocking stages do not occupy the common pool or CPU executor unexpectedly.

Overload tests should use latches/barriers to control workers and queues rather than relying on random timing. Shutdown tests should create a controlled pending stage, initiate shutdown, and verify continuations are handled per policy.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using async methods without an executor for all stages | Work runs uncontrolled on default facility | Specify executors for workloads needing isolation |
| Running blocking I/O on the common pool | Starvation affects other tasks | Use an I/O executor or virtual threads with admission limits |
| Running CPU transforms on the I/O pool | I/O workers occupied by computation | Separate a CPU executor |
| Creating a pool per request/chain | Threads and queues grow with load | Scope executors to component lifecycle |
| Closing executor right after returning future | Later continuations get rejected | Wait for in-flight chains before shutdown |
| Component shutting down injected executor | Breaks other components | Define a single owner |
| Using DiscardPolicy | Async stages may never run/complete | Use signaling rejection and error handling |
| Using CallerRuns on an event loop | Blocking task occupies the event loop | Explicit rejection or admission control |
| Calling join/get inside a stage | Holds workers and risks starvation | Use thenCompose/async composition |
| Assuming cancel(true) always interrupts task | Background operation keeps running and holding resources | Cancellation tokens and timeouts on real APIs |
| Assuming orTimeout stops I/O | Request future times out while I/O continues | Set client timeouts/cancel and clean up |
| Using ThreadLocal without propagation/restore | Lost trace/security context or leaked context | Capture, install, and restore in finally |

## 17. Design and Operational Process

1. **List stages:** classify each step as CPU, blocking I/O, DB, HTTP, or lightweight work.
2. **Choose execution policies:** non-async for short callbacks; async with executor for isolated work.
3. **Define owners:** which component creates the executor and which components only borrow it?
4. **Set budgets:** workers, queues, CPU, memory/task, and downstream concurrency.
5. **Choose rejection behavior:** ensure rejected tasks neither vanish silently nor block latency-sensitive callers.
6. **Manage resources:** close connections/streams in the stage using them; do not hold across stages unnecessarily.
7. **Design error handling:** handle exceptional completion, rejection, timeout, and cancellation separately.
8. **Design shutdown:** stop admission, wait for in-flight chains, and only then close owner executors.
9. **Propagate context:** define trace/security/MDC across executor boundaries.
10. **Measure:** queue wait, stage duration, rejections, in-flight chains, and resource utilization.
11. **Test:** overload, shutdown races, cancellation, timeouts, slow dependencies, and context cleanup.
12. **Tune:** benchmark against SLOs and maintain headroom for bursts/failures.

## 18. Practical Principles

- `CompletableFuture` models completion dependencies; it does not own executors.
- Non-async continuations may run on the thread completing the previous stage or the registering thread if the source already completed.
- Async stages without an explicit executor use the default async facility; do not rely on the common pool for blocking I/O.
- Pass explicit executors for CPU-bound stages, blocking I/O, and dependencies needing isolation.
- Create executors at component/application lifecycle, not one pool per request.
- Only the owner shuts down an executor; components using injected executors merely borrow them.
- Use bounded workers and queues; rejections must be observed and turned into clear outcomes.
- Avoid rejection policies that silently drop tasks because stages might never complete.
- Use `thenCompose` instead of nested futures or blocking `join`/`get` inside workers.
- Close resources in the stage using them and define ownership if a resource must cross multiple stages.
- Future cancellation and timeouts do not guarantee the underlying operation stopped.
- Wait for chains that may submit continuations to finish before shutting down executors.
- Capture/restore context across executor boundaries and measure each stage along with queue wait.
- Test overload, rejections, cancellation, shutdown races, and slow dependencies.

A stable `CompletableFuture` chain requires appropriate executors for each workload type and a single owner managing each executor's lifecycle. Specifying executors explicitly isolates CPU and I/O; bounded queues and rejection policies protect resources under overload; waiting for in-flight chains before shutdown prevents rejected continuations; and timeouts, cancellation, and cleanup must tie to real operations. When these rules are designed together, asynchrony increases concurrency without losing control over threads, memory, and dependencies.
