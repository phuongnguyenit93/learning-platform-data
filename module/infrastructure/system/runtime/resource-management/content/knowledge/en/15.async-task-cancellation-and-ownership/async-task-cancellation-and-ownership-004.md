# Future or CompletableFuture Timeouts and Background Work Lifecycles

In the **RUNTIME_RESOURCE_MANAGEMENT** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to resolve bottlenecks or leaks. When running asynchronous tasks, caller wait time and work lifetime are two different concepts. An HTTP request may expire after two seconds while a background task is still querying a database, reading a file, or holding a buffer.

`Future.get(timeout, unit)` limits how long the caller waits for a result. `CompletableFuture.orTimeout()` completes the future exceptionally upon expiration; `completeOnTimeout()` completes it with a fallback value. These timeout APIs do not automatically ensure that the background computation stops, the thread is interrupted, or the resources in use are released. To truly cancel the work, the application needs to design cooperative cancellation, identify the owner of the task and resources, propagate deadlines to dependencies, and then clean up where the resources are owned.

## 1. Separating Wait Time from Execution Lifecycle

An asynchronous task typically goes through the following stages:

1. The caller creates and submits the task.
2. The executor accepts the task and may hold it in a queue.
3. A worker starts executing the task.
4. The task uses CPU, heap, connections, sockets, files, or buffers.
5. The task completes, fails, or is requested to cancel.
6. The owner cleans up resources and publishes the terminal state.

The caller may stop waiting at any point during these stages. The caller timing out does not make the remaining stages vanish automatically.

For example, a request submits report-generation work to an executor and waits up to three seconds. After three seconds, the request returns a timeout to the client. If the task keeps running, it can continue holding request metadata, database connections, file handles, and buffers. If the client retries and submits again, two copies of the work may run concurrently.

### Four Types of Time Bounds to Distinguish

| Time bound type | What does it limit? | What must be done when it expires? |
|---|---|---|
| Queue wait timeout | How long a task is allowed to wait before starting | Reject or discard the unstarted task |
| Caller wait timeout | How long the caller waits for a result | Caller stops waiting; decide separately whether to request cancel |
| Execution timeout/deadline | How long a task is allowed to keep executing | Send cancellation and ask the task/dependencies to stop cooperatively |
| Dependency timeout | How long to wait on a database, HTTP call, socket, or specific resource | Abort/close the operation via the dependency's API and clean up |

An outer-layer timeout does not automatically configure timeouts for inner layers. For example, an HTTP request timeout does not automatically bound a JDBC query unless the driver/query has a dedicated deadline or query timeout configured.

## 2. `Future.get(timeout)` Only Limits Caller Wait Time

`Future.get(timeout, unit)` waits for a result up to the specified duration. If no result is available yet, the method throws `TimeoutException`. This timeout does not automatically call `cancel()` and does not guarantee the task stops.

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

Result awaitResult(ExecutorService executor) throws Exception {
    Future<Result> future = executor.submit(this::performWork);

    try {
        return future.get(3, TimeUnit.SECONDS);
    } catch (TimeoutException timeout) {
        // Caller wait time expired. The task may still be running.
        throw timeout;
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw interrupted;
    } catch (ExecutionException failed) {
        throw new RuntimeException("Background task failed", failed.getCause());
    }
}
```

The example above only stops waiting on timeout. If business policy requires cancelling the task, you must call `future.cancel(true)` or use an appropriate cancellation mechanism while also ensuring the task actually cooperates with the cancellation request.

### Do Not Confuse TimeoutException with Task Failure

- `TimeoutException`: the caller waited past the time limit; the task state may still be queued or running.
- `ExecutionException`: the computation completed exceptionally; the cause is in `getCause()`.
- `CancellationException`: the future was marked cancelled.
- `InterruptedException`: the waiting caller thread was interrupted; the caller should handle interruption and usually restore the interrupt status if not propagating the exception upward.

Timeout only tells you the caller did not receive a result on time. It does not say the task stopped, rolled back, or released resources.

## 3. `Future.cancel()` and Interruption

With implementations such as `FutureTask`, `cancel(true)` requests cancellation of the computation and may interrupt the thread running the task. This is a best-effort request: the task must check interrupts or call blocking APIs that respond to interrupts in order to stop promptly.

```java
boolean cancelled = future.cancel(true);
```

The return value indicates whether the future could transition to the cancelled state. It is not proof that all side effects were rolled back or all resources were released.

### `cancel(false)` and `cancel(true)`

- `cancel(false)`: requests cancellation without requesting an interrupt on the running thread. If the task has not started, the executor/future may prevent it from running depending on the implementation; if already running, the computation may continue.
- `cancel(true)`: requests cancellation and permits interrupting the running thread if the implementation supports it. The task may still continue if it ignores interrupts or is inside an API that does not respond to interrupts.

If the task has already completed, cancel normally cannot change the published result. If the task is executing a native call or an API that does not support cancellation, an interrupt may not stop the underlying operation.

### Tasks Need to Check Interrupts

```java
void processItems(Iterable<Item> items) throws InterruptedException {
    for (Item item : items) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancellation requested");
        }
        process(item);
    }
}
```

For blocking operations, use APIs that support interrupt/cancel or dedicated timeouts. Do not catch `InterruptedException` and ignore it:

```java
try {
    queue.take();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
```

If a method can declare `throws InterruptedException`, propagating the exception to the caller is usually clearer. If it must be caught at a layer that cannot propagate further, restore the interrupt status and exit the work in a controlled manner.

## 4. Cleanup Must Reside with the Resource Owner

Tasks typically acquire resources after starting execution. The thread executing the task knows which resources were opened, which transaction was started, and which buffers are in use. Therefore, cleanup should live inside `try-with-resources` or `finally` within the task.

```java
Result performWork() throws Exception {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(SQL)) {
        statement.setQueryTimeout(5);
        try (ResultSet rows = statement.executeQuery()) {
            return mapResult(rows);
        }
    }
}
```

This snippet illustrates that the task owns the connection, statement, and result set within its processing scope. If the task is interrupted or throws an exception, `try-with-resources` still invokes `close()` in reverse order when control leaves the scope. `setQueryTimeout()` is a JDBC driver/database-side timeout according to driver semantics; it does not replace the task's overall deadline.

Do not let the caller time out and unilaterally close connections or buffers the task is using, unless the API is explicitly designed for the caller to coordinate safe cancellation/closing. Closing a resource from another thread can be a valid way to abort I/O in some APIs, but it can also cause races or use-after-close if there is no synchronization contract.

## 5. `CompletableFuture.orTimeout()` and `completeOnTimeout()`

`CompletableFuture` provides two timeout APIs since Java 9:

- `orTimeout(timeout, unit)`: if the future has not completed within the specified duration, it is completed exceptionally with `TimeoutException`.
- `completeOnTimeout(value, timeout, unit)`: if not yet completed, the future is completed normally with a fallback value.

Both methods return the `CompletableFuture` on which they are called and mutate its completion state. They govern the future's result; they do not automatically ensure the background computation is interrupted or stopped.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Result> work = CompletableFuture.supplyAsync(
    this::performWork,
    ioExecutor
);

CompletableFuture<Result> response = work.thenApply(result -> result)
    .orTimeout(3, TimeUnit.SECONDS);
```

In this example, `response` is a dependent stage. If a timeout occurs, the `response` stage may complete with `TimeoutException`, while `work` continues running. The caller may receive an early timeout while the source task still holds resources until it finishes on its own or is cancelled via a separate mechanism.

If `work.orTimeout(...)` is called directly, the state of `work` itself completes exceptionally on timeout. That still does not mean the executing computation stopped.

### `completeOnTimeout()` Is Not a Fallback Computation

`completeOnTimeout(fallback, ...)` only completes the future with a fallback value if no result is present yet. It does not run an alternative execution path and does not stop the source computation. If the source keeps running after the future has returned the fallback, the source's side effects may still occur.

Use fallback values only when business semantics accept a default result and background side effects do not create conflicts. If you genuinely need to switch to a backup data source, build an explicit fallback stage and control cancellation/ownership of the source.

## 6. Cancelling `CompletableFuture` Is Not Like Interrupting `FutureTask`

`CompletableFuture.cancel(true)` completes the future in the direction of cancellation (equivalent to completing exceptionally with `CancellationException`). The `mayInterruptIfRunning` parameter is not used to control the computation via interrupts; `CompletableFuture` does not own the thread executing the stage the way `FutureTask` manages its runner.

Therefore:

- Cancelling a `CompletableFuture` does not guarantee that the thread running `supplyAsync()` is interrupted.
- Cancelling a dependent stage does not automatically cancel the source stage.
- Timing out a dependent stage does not automatically cancel the source computation.
- If the underlying task must be stopped, retain a reference to the task handle/cancellation token or use client APIs with dedicated cancellation.

Example separating the execution handle from the future used to return the result:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Result> work = CompletableFuture.supplyAsync(
    this::performWork,
    ioExecutor
);

CompletableFuture<Result> response = work.copy()
    .orTimeout(3, TimeUnit.SECONDS);
```

`copy()` creates a dependent future so the caller can apply a timeout without directly mutating the state of `work`. Nevertheless, when `response` times out, `work` still needs its own cancellation mechanism if it should not continue running. `copy()` does not create a new task and does not manage the computation's lifecycle.

## 7. Timeouts and Cancellation in Stage Chains

A pipeline may consist of multiple stages:

```text
load request -> query database -> call HTTP service -> transform -> persist
```

A timeout at the final stage does not automatically stop earlier stages or running I/O operations. `CompletableFuture` models dependencies between results, not an automatic cancellation scope for all work.

Key points to determine:

- Which stage owns the root task and the thread/executor executing it?
- Which stages are only views or transformations of the result?
- Does the timeout apply to the whole pipeline or a single dependency?
- When the caller cancels, which child tasks must be requested to cancel?
- If a stage has already written side effects, is cancellation still safe?
- Who closes connections, streams, response bodies, and buffers?

### Async Stages Without an Explicit Executor

Methods like `thenApplyAsync`, `thenComposeAsync`, or `supplyAsync` that do not accept an explicit executor typically use `ForkJoinPool.commonPool()` (with certain runtime-dependent fallbacks). Do not run long blocking I/O in the common pool without evaluating capacity. Use an appropriate executor for blocking I/O or a virtual thread executor, while bounding dependencies with connection pools/semaphores.

Methods without the `Async` suffix may run the continuation on the thread that completed the previous stage or the calling thread if the stage is already complete. Avoid placing heavy work or uncontrolled blocking inside non-async continuations.

## 8. Use an Overall Deadline Instead of Summing Independent Timeouts

A request has an overall deadline of 5 seconds. If every dependency is granted a 5-second timeout, a three-step pipeline can run far longer than the request deadline.

Compute a monotonic deadline and pass the remaining time to each dependency:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

final class Deadline {
    private final long deadlineNanos;

    Deadline(Duration budget) {
        this.deadlineNanos = System.nanoTime() + budget.toNanos();
    }

    long remainingNanos() {
        return Math.max(0L, deadlineNanos - System.nanoTime());
    }

    long remainingMillis() {
        return TimeUnit.NANOSECONDS.toMillis(remainingNanos());
    }
}
```

Initialize with `new Deadline(Duration.ofSeconds(5))` and pass the same object down to layers that need it. `System.nanoTime()` is suitable for measuring durations because it is monotonic; do not use `currentTimeMillis()` to compute elapsed deadlines because the system clock can be adjusted. For user-supplied budgets, validate positive values and reasonable upper bounds before converting to nanoseconds.

Before each operation:

1. Compute remaining time.
2. If the deadline has expired, do not start a new operation.
3. Set the dependency timeout not to exceed remaining time.
4. On expiration, send cancellation and clean up per the dependency's contract.
5. Do not start retries if the deadline does not have enough time left or if retrying is unsafe.

An overall deadline bounds the useful lifetime of a request. It still needs to be combined with cooperative cancellation to stop running work.

## 9. Queue Timeouts and Unstarted Tasks

A task may expire while still sitting in an executor queue. At that point, no executing worker exists to receive an interrupt. Cancelling a `Future` before the task starts will prevent that computation from running; however, the queue may still retain the cancelled wrapper/task for some time if the implementation does not automatically remove it from the queue.

With `ThreadPoolExecutor`, you can hold a reference to the `RunnableFuture` to call `remove()` if the task is in the queue. `purge()` can remove cancelled `Future` instances from the queue, though scanning the queue has a cost and should not be called too frequently without measuring.

Another strategy is for the task to check the deadline itself as soon as it starts. If already expired, the task skips the work and returns unacquired resources. This does not free payloads early while the task sits in the queue, so bounded queues and admission control are still needed.

## 10. Cancellation Is a Cooperative Request

Java cannot safely force-stop an arbitrary thread at an arbitrary instruction. `Thread.stop()` has long been deprecated because it can leave objects in an inconsistent state. Cancellation should be a signal that tasks check at safe points.

A task that cooperates with cancellation typically:

- Checks interrupts/tokens between processing steps.
- Uses timeouts for blocking I/O, locks, and queue waits.
- Propagates cancellation to HTTP/database clients if the API supports it.
- Does not catch and ignore `InterruptedException`.
- Stops spawning child tasks once cancellation is received.
- Does not initiate new side effects past the deadline.
- Releases resources in `finally`.
- Publishes a clear terminal state: cancelled, failed, succeeded, or timed out.

If a native operation or library does not support interruption, use a dedicated cancel/close API, bound duration with library mechanisms, or isolate work in a process that can terminate safely. Do not assume interrupts will cancel every system call.

## 11. Cancellation Tokens for Multi-Layer Logic

A cancellation token lets the calling layer send a stop signal without depending directly on a specific thread. Java does not have a single universal cancellation token across all APIs; applications can define an abstraction or use framework/client tokens.

Minimal example:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    void cancel() {
        cancelled.set(true);
    }

    boolean isCancelled() {
        return cancelled.get();
    }

    void throwIfCancelled() {
        if (cancelled.get() || Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Cancellation requested");
        }
    }
}
```

Each layer checks the token before starting the next step. For blocking I/O, the token must be wired to the corresponding cancel/close API; checking the token only after I/O returns will not help stop a blocked operation.

A token does not replace ownership. It only signals intent to cancel; the task owner still must decide when it is safe to stop, close resources, and record state.

## 12. Resource Ownership in Asynchronous Tasks

When submitting a task, determine who owns each resource:

| Resource | Typically suitable owner | Rule on cancellation |
|---|---|---|
| Executor/task handle | Service or component that created the executor | Service manages shutdown; caller only requests cancel per API |
| Connection/statement/result set | Executing task or transaction scope | Task closes in `finally`/try-with-resources |
| HTTP response body/stream | Task reading the response | Task closes body on completion or cancellation |
| File/channel | Task opening the file or component owning the file lifecycle | Owner closes after operation stops |
| Direct/native buffer | Owner/lease/refcount per buffer API | Do not release while another consumer is still using it |
| Request context/MDC | Task scope | Capture explicitly and restore/clear after task |
| Background job record | Job service/workflow manager | Update status and persist cancellation outcome |

Do not hand off a resource to an async task by capturing an object whose lifetime is shorter than the task. For example, a request thread opens a stream and submits a lambda capturing the stream; the request thread closes the stream when returning the response while the worker is still reading. Explicitly transfer ownership to the task or let the task open the resource itself using an ID/metadata.

### Acquire Resources Late, Release Early

If a task sits in a queue, avoid acquiring connections or opening files before a worker begins. Acquire resources when actually needed, hold them for the shortest time possible, and release them immediately when done. This prevents queue waits from holding connections, transactions, or buffers unnecessarily.

## 13. Request Timeouts and Independent Background Work

Not every task should be cancelled when an HTTP request ends. Distinguish two types of work:

**Request-scoped work:** only meaningful within the current request. When the client disconnects or the deadline expires, unnecessary steps should usually be requested to cancel and resources cleaned up.

**Durable/background job:** has a lifecycle independent of the request, such as generating a large report, processing an imported file, sending batch notifications, or syncing data. The request only creates the job and receives a `jobId`; the job continues under a service-managed lifecycle even if the client disconnects.

For durable jobs, the HTTP request timeout only limits the time to create/look up the job. Do not automatically cancel the background job simply because the caller stopped waiting, unless business logic explicitly defines the request as the job's owner.

### Clear Job Lifecycle

A state model:

```text
ACCEPTED -> QUEUED -> RUNNING -> SUCCEEDED
                         |  \-> FAILED
                         \----> CANCEL_REQUESTED -> CANCELLED
```

`CANCEL_REQUESTED` is a requested state; the task may still be cleaning up or waiting for a dependency to stop. Mark `CANCELLED` only when the worker has stopped per application semantics and resources have been released. Do not report cancelled immediately when the API receives the cancel request if the computation is still running.

The job service should persist status, start/end timestamps, progress, cancellation reason, retry count, and result/error. If jobs must survive restarts, use a durable queue/job store instead of holding state solely in an in-heap map.

## 14. Designing APIs for Background Jobs

A typical API looks like:

1. Client sends a job creation request with an idempotency key.
2. Service validates, writes a job record, and durably enqueues the work.
3. Service returns `202 Accepted` along with `jobId`.
4. Worker claims the job and updates to `RUNNING`.
5. Client polls or receives a callback to view status.
6. Client sends a cancel request by `jobId` if business rules allow.
7. Worker observes cancellation, stops cooperatively, and cleans up.
8. Job service updates to `CANCELLED`, `FAILED`, or `SUCCEEDED`.

The cancel API should distinguish:

- Unstarted job: can be removed from queue and marked cancelled.
- Running job: send cancellation signal and wait for worker confirmation.
- Completed job: return current status; do not reverse committed side effects.
- Non-existent job / not owned by caller: return an appropriate error without leaking sensitive information.

Do not use HTTP connection state as the source of truth for job state. A client may lose network connectivity while the job still completes normally.

## 15. Idempotency, Retries, and Side Effects

Timeouts leave the caller uncertain whether a task performed its side effect. For example, the server wrote data to the database, but the response was delayed; the client times out and retries, creating duplicate operations.

To handle this:

- Use an idempotency key for retryable requests.
- Record status/claim jobs atomically.
- Place unique constraints or deduplication keys where side effects commit.
- Use transactional outbox when synchronizing a database and a message broker.
- Retry with limits, backoff, and jitter; do not retry once the deadline has expired.
- Distinguish pre-commit failures from uncertain post-commit outcomes.
- For non-rollbackable side effects, design compensation or reconciliation states.

Cancellation does not mean automatic rollback. If a task has already sent an email, called an external API, or committed a transaction, a cancellation arriving afterward cannot erase the side effect that already occurred. Commit boundaries and business states must be clearly designed.

## 16. Shutdown and Executor Ownership

The component that creates an executor usually owns its lifecycle. Do not let an executor outlive its service scope or create a new executor per request without shutting it down.

A controlled shutdown sequence:

1. Stop accepting new tasks.
2. Stop producers or schedulers from creating more jobs.
3. Let running tasks finish within a graceful shutdown window.
4. After the deadline, send cancellation/interrupts to remaining running tasks.
5. Handle unstarted tasks: persist, requeue, or mark an appropriate state.
6. Wait for workers to clean up resources.
7. Close clients, pools, and resources used by workers after workers stop.

`ExecutorService.shutdown()` stops accepting new tasks while letting already submitted tasks continue. `shutdownNow()` attempts to interrupt workers and returns unstarted tasks; it does not guarantee running tasks stop. Tasks must respect interruption and have timeouts for dependencies.

If a service requires durable background jobs, shutdown should usually stop consumers, leave unclaimed messages in the broker, or release leases/visibility timeouts so other workers can process them. Do not lose jobs merely because a process restarts.

## 17. Monitoring Timeouts, Cancellation, and Task Ownership

Necessary metrics:

| Metric | Meaning |
|---|---|
| Task submitted/queued/running/completed | Workload throughput and status |
| Queue wait duration | Time from submit to start |
| Execution duration | Time task actually executes |
| Caller timeout count | Caller wait time expired, does not yet mean task stopped |
| Cancellation requested/confirmed | Distinguishes stop requests from tasks actually stopping |
| Cancellation latency | Time from cancel request to cleanup/terminal state |
| Task still running after caller timeout | Work continuing after the caller stopped waiting |
| Active resource count | Connections, files, streams, direct buffers, or permits currently held |
| Task expired before start | Tasks whose deadline expired in the queue |
| Retry/idempotency duplicate count | Impact of timeouts/retries on duplicate work |
| Background job age/progress | Jobs making no progress for a long time or stuck |

Track caller timeouts and confirmed cancellations separately. If both metrics are always collapsed into a single "timeout count," operations teams may think work has stopped while workers are still holding connections and memory.

### Useful Alerts

- Tasks still running long after caller timeout.
- Cancellation requests rising while cancellation confirmations stay low.
- Queue age or execution duration exceeding deadlines.
- Active resource count not dropping after tasks finish.
- Jobs remaining in `CANCEL_REQUESTED` too long.
- Retries/duplicates rising after spikes in dependency latency.
- Executor failing to terminate after graceful shutdown.

## 18. Investigation Process When Tasks Keep Running After Timeout

1. **Identify the timeout type:** `Future.get`, `orTimeout`, HTTP request timeout, queue deadline, or dependency timeout.
2. **Identify the task state:** queued, running, completed, cancelled, or only the caller stopped waiting.
3. **Identify the executor/runner:** which thread runs the task, and whether the task is still queued or blocked.
4. **Check cancellation semantics:** was `cancel(true)` called; does the task check interrupts; do dependencies have cancel APIs?
5. **Find the resource owner:** where are connections, streams, buffers, transactions, or contexts acquired and who closes them?
6. **Inspect thread dumps/JFR:** is the task CPU-bound, blocked on I/O, waiting on a lock, or stuck in a native call?
7. **Check side effects:** has the transaction committed, can the request be safely retried, and do idempotency keys work?
8. **Check job state:** does the background job actually depend on the request or have an independent lifecycle?
9. **Fix and test:** cancellation, deadline propagation, cleanup, retries, and shutdown under timeout/cancel races.
10. **Monitor after fixing:** cancellation latency, resource counts, task age, duplicate side effects, and memory trends.

Do not conclude "the task has stopped" solely from `Future.isCancelled()` or because an HTTP response returned a timeout. Verify that the worker has exited and the resource owner has cleaned up.

## 19. End-to-End Example: Request Timeout While Report Job Keeps Running

An endpoint receives requests to generate large reports. A flawed design submits a task and waits 30 seconds for the result; on timeout, the handler returns 504, yet the task keeps running and holding connections, file streams, and buffers. The client retries, creating duplicate reports.

If report generation is legitimately background work, a better design is:

1. The endpoint writes a job record with an idempotency key.
2. The endpoint enqueues the job and quickly returns `202 Accepted` with `jobId`.
3. A worker claims the job and opens connections/files within its own task scope.
4. The worker uses bounded pages/batches and passes deadlines to each dependency.
5. The job service persists progress and status.
6. The client polls status using `jobId`; HTTP request timeouts do not cancel the job.
7. When a user requests cancel, the job service marks `CANCEL_REQUESTED` and sends a token/interruption to the worker.
8. The worker checks cancellation between pages, stops I/O via supported APIs, closes resources in `finally`, and confirms `CANCELLED`.
9. If side effects partially committed, the job uses checkpoints/idempotency or compensation to proceed safely.

If the work is only meaningful during the request, it should not be turned into a durable job. When the caller times out, send cancellation, wait for the task to stop within a reasonable bound, and return resources. Choose ownership according to business semantics rather than merely how the task is submitted.

## 20. Review Checklist

When reviewing asynchronous code, check:

1. Does the timeout bound caller wait, queue wait, execution, or a dependency?
2. On timeout, does the source task keep running?
3. Is `Future.cancel(true)` called and does the task cooperate with interrupts?
4. If using `CompletableFuture`, do timeout/cancel only complete the stage or is there a mechanism to stop the actual computation?
5. Is cancellation propagated to child tasks and dependencies?
6. Who owns connections, streams, buffers, files, and contexts; where does cleanup live?
7. Does a caller timeout close resources that a worker is still using?
8. Does the task have an overall deadline with remaining time passed down to dependencies?
9. Do background jobs have lifecycles/statuses/ownership independent of the HTTP request?
10. Do retries have idempotency and handling for post-commit side effects?
11. Does shutdown stop producers, drain/cancel queues, and wait for worker cleanup?
12. Do metrics distinguish cancellation requested from cancellation confirmed?

## 21. Key Takeaways

- `Future.get(timeout)` only limits how long the caller waits; `TimeoutException` does not automatically stop the task.
- `Future.cancel(true)` can request an interrupt, but the task must cooperate; cancellation does not automatically roll back side effects.
- `CompletableFuture.orTimeout()` completes the future exceptionally; `completeOnTimeout()` completes with a fallback. Neither guarantees the background computation stops.
- `CompletableFuture.cancel(true)` does not use interrupts to control computation; cancelling a dependent stage does not automatically cancel the source task.
- Separate the task handle from the result-returning future/view when cancellation and timeouts must be managed independently.
- Use an overall monotonic deadline, pass remaining time to databases/HTTP/sockets, and do not start new steps past the deadline.
- Task owners should acquire resources when actually running and clean up in `finally`/`try-with-resources`.
- Do not let callers close connections/buffers still used by a task without a safe cancel/close contract.
- Request-scoped tasks are usually tied to request lifecycles; durable background jobs have independent owners and states.
- Retries need idempotency; timeouts do not confirm whether side effects have occurred.
- Track caller timeouts, cancellation requests, cancellation confirmations, resource counts, and tasks still running after timeout as separate metrics.

Proper timeout management means managing wait time, execution time, and when resources are released. By clearly separating caller, task owner, and background job lifecycles, applications can return timeouts promptly without leaving ownerless work holding resources or creating unexpected side effects.
