# `Future.cancel` and Conditions for a Task to Actually Stop

## 1. Cancelling a Future Does Not Mean Code Has Stopped

In Java applications, `Future.cancel()` allows requesting cancellation of an asynchronous task. However, three events must be distinguished:

1. **The Future result transitions to the cancelled state:** the caller will no longer receive a normal result from that `Future`.
2. **A cancel signal is sent to the task:** with `cancel(true)`, the implementation may interrupt the thread executing the task.
3. **The task actually terminates:** code has stopped running, closed resources, released locks/permits, and finished cleanup.

These three events do not necessarily occur at the same time. `cancel(true)` may return `true` right after the `Future` accepts the cancellation request and sends an interrupt; the running thread may still continue for a while or even fail to stop if code ignores interrupts. `Future.get()` after the `Future` is cancelled will throw `CancellationException`, but that does not prove the task's cleanup has finished.

Therefore, cancellation is a cooperative protocol among the caller, `Future`, executor, task, and the APIs the task uses. To guarantee resource reclamation, you must clearly design ownership, cancellation checkpoints, ways to abort blocking operations, and a confirmation signal that the task has terminated.

## 2. State of a Future

A `Future` indicates whether a task has completed, failed, or been cancelled. Common methods:

- `isDone()`: returns `true` when the task has completed according to the `Future`, including normal completion, termination via exception, or cancellation.
- `isCancelled()`: returns `true` if the `Future` was cancelled.
- `cancel(boolean mayInterruptIfRunning)`: requests cancellation and, depending on the implementation, may interrupt the running thread.
- `get()`: waits for the result; may throw `ExecutionException`, `CancellationException`, or `InterruptedException`.
- `get(timeout, unit)`: only limits how long the caller waits for the result.

For a typical `Future`, the outcomes can be summarized as follows:

| State | `isDone()` | `isCancelled()` | Result of `get()` |
|---|---:|---:|---|
| Waiting/running | `false` | `false` | Waits for completion |
| Completed normally | `true` | `false` | Returns result |
| Terminated by exception | `true` | `false` | Throws `ExecutionException` |
| Cancelled | `true` | `true` | Throws `CancellationException` |

`isDone()` is not a signal that "the task has released all resources." It only describes the state of the `Future`. If you need to know that physical cleanup has completed, the task must provide a separate completion signal or the caller must wait for the executor/worker to terminate via an appropriate mechanism.

## 3. Difference Between `cancel(false)` and `cancel(true)`

### 3.1. `cancel(false)`

`cancel(false)` requests cancelling the `Future` without requesting an interrupt on the running thread.

- If the task has not started, the `Future` may transition to cancelled and the task will not execute when a worker picks it up.
- If the task is already running, the running code may continue until it finishes on its own.
- The caller may receive `CancellationException` from the `Future` while the task is still performing side effects or holding resources.

Consequently, `cancel(false)` is suitable when you do not want to interrupt a running task, or only want to prevent an unstarted task from running. It is not a way to stop an already running task.

### 3.2. `cancel(true)`

`cancel(true)` requests cancellation and permits the implementation to interrupt the thread executing the task if it has already started.

- If the task has not run yet, it may be cancelled before starting.
- If the task is running on a standard executor, `FutureTask` typically sends an interrupt to the runner thread.
- Task code and blocking APIs must react to the interrupt for stopping to happen promptly.
- If the task is in code that does not check interrupts or calls a non-cancellable API, the task may keep running.

`true` means permitting sending an interrupt, not forcibly killing the thread. Java does not provide a safe mechanism to arbitrarily force-stop a running thread; force-stopping could leave locks, objects, or shared data in an inconsistent state.

### 3.3. Return Value of `cancel()`

A return value of `true` usually means the cancellation request was accepted under the `Future` state; `false` usually means the `Future` had already completed or been cancelled previously so the new request did not change state. Do not interpret `true` as "the thread has definitely stopped."

Example:

```java
Future<Result> future = executor.submit(this::performWork);

boolean accepted = future.cancel(true);
if (accepted) {
    // The Future accepted cancellation.
    // Cannot yet conclude performWork has finished cleanup.
}
```

## 4. Interrupt Is a Cooperative Signal

An interrupt is a signal asking a thread to stop waiting or check whether it should finish work. It does not automatically terminate loops or roll back side effects.

A thread can observe interrupts via:

- `Thread.currentThread().isInterrupted()`: reads the interrupt status without clearing the flag.
- `Thread.interrupted()`: reads and clears the current thread's interrupt flag.
- Interruptible blocking APIs may throw `InterruptedException` when the thread is interrupted.

For example, a CPU-bound loop needs to check proactively:

```java
void processChunks(List<Chunk> chunks) {
    for (Chunk chunk : chunks) {
        if (Thread.currentThread().isInterrupted()) {
            return;
        }
        process(chunk);
    }
}
```

If `process(chunk)` runs for a very long time without checking interrupts, the task only reacts at the start of the next chunk. For a long monolithic computation, split the work or place checkpoints at safe boundaries.

Do not call `Thread.interrupted()` merely to check if there is no intention to consume the interrupt flag. Because this method clears the flag, code above may no longer know cancellation was requested.

## 5. Handling InterruptedException Properly

Many interruptible blocking APIs such as `BlockingQueue.take()`, `Thread.sleep()`, and `Future.get()` can throw `InterruptedException`. When the exception is thrown, the interrupt status has usually already been cleared. The task should choose one of two approaches:

1. Declare `throws InterruptedException` so the caller/orchestration layer handles cancellation.
2. If the exception cannot be propagated, restore the flag with `Thread.currentThread().interrupt()` and then exit or forward the cancelled state.

Example task running inside a `Runnable`:

```java
Runnable task = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            WorkItem item = queue.poll(200, TimeUnit.MILLISECONDS);
            if (item == null) {
                continue;
            }
            process(item);
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    } finally {
        releaseTaskResources();
    }
};
```

Here, `finally` runs both when the loop ends due to interrupt and due to an exception. `releaseTaskResources()` needs clear cleanup semantics and must not throw errors that mask the original cause; production code should handle/log cleanup errors appropriately.

A common mistake is catching `InterruptedException` and continuing the loop as if nothing happened. In that case, the task may ignore cancellation and keep holding CPU, connections, buffers, or permits.

## 6. Blocking APIs That Can and Cannot Respond to Interrupts

The ability to stop depends on the waiting API. One cannot infer that every I/O call automatically terminates when the thread is interrupted.

| Operation type | Cancellation behavior to know |
|---|---|
| `Thread.sleep`, `BlockingQueue.take/poll(timeout)` | Can throw `InterruptedException` |
| `Future.get`, `CountDownLatch.await`, `Semaphore.acquire` | Have interruptible overloads and can throw `InterruptedException` |
| `InterruptibleChannel` such as certain NIO channels | Interrupt while blocked can close the channel and throw `ClosedByInterruptException`; closed channel must be handled |
| Classic socket I/O | Behavior depends on API; closing the socket from the owning thread/cancellation path is often the explicit way to release waiting I/O |
| JDBC driver/database call | Responsiveness to interrupt or `Statement.cancel()` depends on driver and database; query timeouts and testing are needed |
| Native/JNI/foreign call | May not respond to Java interrupts; needs dedicated cancel/close API or isolation in a bounded pool |
| CPU loop | Only stops early if code proactively checks interrupt/token or splits work |

With `InterruptibleChannel`, Java NIO's contract specifies that interrupting a thread waiting on I/O can cause the channel to be closed. This can affect other threads sharing the channel; channels require clear ownership.

With JDBC, do not assume `Thread.interrupt()` will cancel a SQL statement. Consult driver documentation, configure query/network timeouts, and check support for calling `Statement.cancel()`. Some drivers may only respond after a socket-level timeout.

## 7. Designing Tasks with Safe Stop Points

A task can stop properly when it has the following properties:

- **Checkpoints:** loops or long phases check interrupts/cancellation tokens.
- **Cancellable waiting operations:** use interruptible APIs, timeouts, or specialized cancel APIs.
- **Deterministic cleanup:** resources are closed in `try-with-resources` or `finally`.
- **Side-effect boundaries:** know which work has already committed and which can be discarded.
- **Deadline:** the task does not continue waiting past the request's remaining time.
- **Ownership:** identify which component has authority to close connections, sockets, streams, buffers, or permits.

Example reading data in chunks and closing resources:

```java
void copyFile(Path source, Path target) throws IOException {
    try (InputStream in = Files.newInputStream(source);
         OutputStream out = Files.newOutputStream(target)) {
        byte[] buffer = new byte[16 * 1024];
        int count;

        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedIOException("Copy cancelled");
            }

            count = in.read(buffer);
            if (count < 0) {
                break;
            }
            out.write(buffer, 0, count);
        }
    }
}
```

This example checks interrupts between chunks. If `read()` blocks on a filesystem or device that does not respond to interrupts, the checkpoint only runs after `read()` returns. When immediate stopping is needed, use an I/O API with appropriate cancel semantics or close the resource from the cancellation path if ownership allows.

## 8. Resource Ownership When a Task Is Submitted

Safe cancellation requires knowing who is responsible for reclaiming resources at every point in time. A simple rule is that a resource has one clear owner; ownership transfers only when the task is successfully accepted by the executor.

### 8.1. Before Submission

If the caller opens a file, borrows a connection, or allocates a buffer before calling `submit()`, the caller currently owns the resource. If submission is rejected or throws an exception, the caller must close/return the resource.

### 8.2. After the Task Is Accepted

If the task receives ownership of the resource, the task must close/return it in `try-with-resources` or `finally` on all exit paths: normal completion, exception, timeout, or interruption.

### 8.3. When Cancelled Before the Task Starts

If a task is cancelled while still sitting in the queue, the task body may never execute. Therefore, cleanup placed solely inside the task's `finally` will not run if the task has not started. Avoid opening resources before submission if possible; otherwise, the caller or a separate cancellation hook must be responsible for reclaiming them when the task has not taken ownership.

### 8.4. When a Resource Is Shared

Do not close a shared resource simply because one consumer is cancelled. For example, an HTTP client or connection pool usually belongs to the service, while each request only borrows a connection/response body. The request must close the resource portion it borrowed; the service closes the client/pool on shutdown.

Do not close a socket/channel from one task if other tasks are still using it, unless the operation's semantics are to tear down the entire connection. Ownership must clearly define whether a resource is task-private or shared.

## 9. Race Between Cancel and Task Completion

Cancellation can happen just as a task is about to finish. Scenarios to account for:

- Task completes before `cancel()` runs: `cancel()` usually returns `false`.
- Caller cancels while task is running: `Future` transitions to cancelled and may send an interrupt.
- Task finishes side effect right before receiving interrupt: caller sees `Future` cancelled even though the side effect already occurred.
- Task receives interrupt and is cleaning up: `Future` may already report cancelled before cleanup completes.
- Caller times out and cancels while task is committing data: transactions/idempotency are needed to determine the actual outcome.

Do not use `Future` state as the sole proof of business state. If the task writes to a database or sends messages, use transactions, idempotency keys, operation state, or reconciliation to determine whether the side effect has committed.

A business state model might look like:

```text
ACCEPTED -> RUNNING -> COMMITTING -> SUCCEEDED
    |          |             |
    |          |             +-> FAILED (if commit fails)
    |          +-> CANCELLING -> CANCELLED
    +-> CANCELLED_BEFORE_START
```

State names are application-defined. The crucial point is distinguishing "cancellation request received" from "stopped before commit" and "side effect committed." If cancellation arrives after an irreversible commit, the API must report the actual outcome instead of claiming data definitely did not change.

## 10. `Future.get(timeout)` Does Not Automatically Cancel the Task

`get(timeout, unit)` only limits how long the caller waits. When time expires, the method throws `TimeoutException`; the task may continue running normally.

```java
Future<Result> future = executor.submit(this::performWork);

try {
    return future.get(300, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true); // Send cancel request; task must cooperate to stop.
    throw timeout;
}
```

This example sends cancellation when the caller's wait time expires. It still requires the task to handle interrupts, close resources, and confirm termination if the caller needs to know cleanup has finished.

If a request has an overall deadline, propagate the deadline down to sub-steps rather than setting a fresh independent timeout on each `get()`. A task may wait on multiple `Future`s; summing separate timeouts can cause total duration to exceed the request deadline.

## 11. `CompletableFuture` and Cancellation of Asynchronous Pipelines

`CompletableFuture` also implements `Future`, but its distinct semantics must be understood. With `CompletableFuture`, the `mayInterruptIfRunning` parameter of `cancel()` is not used to control processing; cancellation completes the `CompletableFuture` exceptionally with `CancellationException`, but does not guarantee that the thread executing the supplier or stage has been interrupted.

Example:

```java
CompletableFuture<Result> result = CompletableFuture.supplyAsync(
        this::blockingCall,
        executor);

result.cancel(true);
```

The call above cancels the result state of the `CompletableFuture`. If `blockingCall()` has started, do not assume it stops. To stop the underlying work, keep a handle to the actual operation and invoke the cancel/close mechanism appropriate for that API.

Dependent stages like `thenApply` and `thenCompose` may complete exceptionally when the preceding stage is cancelled, but cancellation is not an automatic backward-propagating mechanism to cancel all I/O or tasks submitted elsewhere. With `HttpClient.sendAsync`, async JDBC wrappers, or reactive libraries, check the specific client/driver cancellation contract and write an adapter to forward cancellation down to the underlying operation.

Similarly, `orTimeout()` completes a `CompletableFuture` exceptionally on timeout; it does not automatically ensure the underlying task has stopped or resources have been closed. Result timeout and work cancellation are two concerns that must be coordinated separately.

## 12. Tasks Cancelled While Still in the Queue

With `ThreadPoolExecutor`, a `FutureTask` cancelled while still in the queue will generally not run its callable part when a worker dequeues it. However, the cancelled node may remain in the queue until a worker dequeues it or it is removed. During that time, it can retain references to payloads, closures, request contexts, and other objects.

Mitigations:

- Use bounded queues to cap the number of waiting tasks.
- With `ThreadPoolExecutor`, consider `purge()` to remove cancelled `FutureTask` instances from the queue when appropriate.
- If holding a reference to the submitted `RunnableFuture` and the executor supports it, `remove()` can be used to remove a specific task.
- With `ScheduledThreadPoolExecutor`, consider `setRemoveOnCancelPolicy(true)` so cancelled tasks are removed from the schedule queue.
- Avoid capturing large object graphs in lambdas/tasks if only a small ID is needed.

Do not call `purge()` continuously on hot paths without measuring cost; it is a queue traversal operation. It can be run periodically or governed by a policy suited to the workload.

## 13. Shutdown and Bulk Cancellation

`ExecutorService.shutdown()` stops accepting new tasks while allowing already accepted tasks to continue to completion. `shutdownNow()` attempts to stop running tasks via interrupts and returns the list of tasks that have not started. Neither guarantees that uncooperative code will stop immediately.

A typical shutdown procedure includes:

1. Stop accepting new requests/messages and stop producers.
2. Call `shutdown()` to grant current tasks a grace period.
3. Wait on `awaitTermination()` for the configured duration.
4. If expired, call `shutdownNow()` to send interrupts and retrieve unstarted tasks.
5. Handle returned tasks: mark cancelled, complete/cancel `Future`s, and release resources the tasks never took ownership of.
6. Wait an additional short period for cooperative tasks to finish cleanup.
7. Record tasks that failed to stop and close dependencies in proper ownership order.

Do not close connection pools or HTTP clients while tasks may still be using them, unless intentionally closing to abort I/O and the API supports that behavior. Shutdown order should follow dependencies: stop consumers first, drain/cancel tasks, and only then close shared resources.

## 14. Cancellation Tokens for Tasks Not Running on a Single Thread

A pipeline may consist of multiple subtasks, callbacks, or native operations. Interrupting a single thread is insufficient to signal cancellation to all components. A shared cancellation token or context can be used:

```java
final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    boolean cancel() {
        return cancelled.compareAndSet(false, true);
    }

    boolean isCancelled() {
        return cancelled.get();
    }

    void throwIfCancelled() {
        if (isCancelled() || Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Operation cancelled");
        }
    }
}
```

The token can be passed across multiple components so they check cancellation status. However, the token itself does not interrupt threads, close sockets, or cancel JDBC statements. It is only a signal; each adapter must translate that signal into the appropriate action for the API it owns.

In a multi-branch pipeline, a cancellation coordinator should retain handles to child operations, send cancellation requests to each branch, and wait for cleanup signals against a deadline. One failing branch can trigger cancellation of sibling tasks, but side effects already committed in another branch still require idempotency or business compensation.

## 15. Observing Cancellation and Resource Cleanup

Counting only the number of cancelled `Future`s is insufficient. Measure the following milestones:

| Metric | Meaning |
|---|---|
| `cancel_requested_total` | Number of cancellation requests issued |
| `cancel_accepted_total` | Number of Futures that accepted transitioning to cancelled |
| `task_stopped_total` | Number of tasks confirmed to have ended execution |
| `cleanup_completed_total` | Number of tasks that completed resource cleanup |
| `cancel_to_stop_duration` | Time from cancellation request to when task stops |
| `cancel_timeout_total` | Number of tasks that did not stop within the grace period |
| `active_after_cancel` | Tasks still active after the Future was cancelled |
| `queue_cancelled_depth` | Number of cancelled tasks still in the queue if measurable |
| `resource_in_use_after_cancel` | Connections/sockets/permits still held after cancellation |

Distinguishing cancellation request, Future cancelled, task stopped, and cleanup completed helps detect tasks ignoring interrupts or leaking resources. Use JFR, thread dumps, and connection pool/socket metrics to locate tasks still running after cancellation.

Do not use request IDs or task IDs as high-cardinality metric labels. IDs can be recorded in logs/traces with appropriate sampling and retention.

## 16. Testing Conditions Under Which a Task Actually Stops

Cancellation tests need to verify both `Future` state and that the task stops holding resources.

Test cases to include:

1. **Cancel before task starts:** hold workers with a latch, submit a second task, cancel the second task, and verify the callable does not run.
2. **Cancel while waiting on an interruptible API:** block with `CountDownLatch.await()` or `BlockingQueue.take()`, call `cancel(true)`, and verify the task enters cleanup.
3. **Cancel during a CPU-bound task:** run a loop with interrupt checkpoints and verify stop time stays within budget.
4. **Cancel with `cancel(false)`:** verify a running task is not interrupted and can continue until finishing on its own.
5. **Cancel during cleanup:** verify resources are closed/returned only once and cleanup errors are recorded.
6. **Cancel concurrently with completion:** verify side effects and business state are not misinterpreted.
7. **Timeout on `get()`:** verify timeout does not automatically stop the task; it only stops when explicit cancellation or a dedicated timeout API is used.
8. **CompletableFuture:** verify cancelling future state is not treated as proof the supplier stopped.
9. **Tasks sitting in queue:** verify cancelled tasks do not retain large payloads too long and queues are cleaned per policy.
10. **Shutdown:** verify producers stop first, tasks are drained/cancelled, and dependencies only close after ownership is released.

Use latches/barriers to control ordering instead of relying on timing-sensitive `Thread.sleep()`. Every test must have an overall timeout so it does not hang if code ignores interrupts. Check connection/permit counts before and after tests to detect resource leaks.

## 17. Common Mistakes

- **Assuming `cancel(true)` kills the thread:** it only sends an interrupt as supported by the implementation. The task must cooperate.
- **Assuming `cancel(false)` stops a running task:** the task may continue executing and producing side effects.
- **Using `isDone()` to confirm cleanup:** the `Future` may be done/cancelled before the task physically ends.
- **Using `get(timeout)` as cancellation:** timeout only stops the caller from waiting. You must send cancel or abort the underlying operation.
- **Catching and ignoring `InterruptedException`:** the task keeps running and holding resources.
- **Closing a shared resource when one consumer is cancelled:** this can break other consumers. Distinguish owner from borrower.
- **Putting cleanup only inside the task body:** a task cancelled before starting may never run `finally`. The caller must clean up resources whose ownership has not transferred.
- **Forgetting cancelled tasks in the queue:** payloads and closures can still be retained. Use purge/remove or an appropriate policy.
- **Treating `CompletableFuture.cancel` like interrupt:** the `mayInterruptIfRunning` parameter does not control processing in `CompletableFuture`.
- **Retrying side effects after timeout without idempotency:** the old task may have committed before receiving cancellation. Verify state before retrying.
- **Closing dependencies before tasks finish:** still-running tasks may use closed connections/clients. Shut down in ownership order.

## 18. Cancellation Design Checklist

- Is a cancelled `Future` distinguished from the task actually stopping?
- Does the task have interrupt checkpoints or a cancellation token?
- What interrupt/cancel semantics do the blocking APIs in use have?
- Do native/JDBC/HTTP operations have timeouts or dedicated cancel/close APIs?
- Which resources are task-private, which are shared, and who is the owner?
- If the task is cancelled before starting, who reclaims prepared resources?
- Does cleanup run on every exit path and execute exactly once?
- Does the caller wait for task stopped/cleanup completed signals when needed?
- Could side effects have committed before cancellation arrived?
- Do retries have idempotency keys or state-check mechanisms?
- Are cancelled tasks in queues removed to avoid retaining payloads?
- Does shutdown stop producers, drain/cancel tasks, and close dependencies in the right order?
- Do metrics distinguish cancel requested, accepted, stopped, and cleanup completed?
- Do tests cover races, interruption, timeouts, queue cancellation, and resource release?

## 19. Conclusion

`Future.cancel(true)` sends a cancellation request and may interrupt the running thread, but does not forcibly terminate code. A task only stops promptly when it checks interrupts, uses cancellable blocking APIs, or receives a dedicated cancel signal; afterward it must close resources and release ownership in cleanup. `cancel(false)` does not send an interrupt, `get(timeout)` only limits wait duration, and `CompletableFuture.cancel()` does not use `mayInterruptIfRunning` to control processing.

Designing cancellation requires separating `Future` state from execution state and business state. Identify the owner of each resource, handle cancellation before start separately, propagate cancellation to I/O and child tasks, use deadlines and idempotency for side effects, and measure the time from cancel to stop/cleanup. Only when these conditions are controlled does cancellation truly release the threads, connections, sockets, buffers, and memory held by the task.
