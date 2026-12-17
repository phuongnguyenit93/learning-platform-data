# Interrupts and Cooperative Cancellation Contracts in Java

## Objectives

In Java applications, requesting the cancellation of a task does not mean the JVM can immediately stop that thread. A thread that is processing data, waiting on I/O, or holding a lock must have an opportunity to observe the stop request, terminate at a safe point, and release the resources it owns.

Java uses the interrupt mechanism to send a signal asking a thread to stop or alter a waiting operation. This is a cooperative mechanism: the running thread must observe the signal and obey the application's cancellation contract. If code ignores interrupts, a loop may continue indefinitely, an executor may fail to shut down on time, and sockets, files, buffers, or connections may remain held.

After this lesson, learners will be able to:

- Explain the interrupt flag and the behavior of blocking APIs.
- Distinguish between propagating, restoring, and handling `InterruptedException`.
- Design cancellation checkpoints in loops and long-running tasks.
- Understand the limits of `Future.cancel()`, `shutdownNow()`, and `CompletableFuture.cancel()`.
- Determine who owns a resource and who is responsible for cleanup.
- Combine interrupts with timeouts, deadlines, and resource closing.
- Verify that a task has actually stopped and completed cleanup.

The Java snippets below illustrate the contract and control flow. Methods such as `processBatch()`, `recordCancellation()`, or `releaseApplicationResources()` represent application logic and must be implemented according to the actual system.

## 1. Task Cancellation Is a Multi-Step Process

An asynchronous task typically has the following lifecycle:

~~~text
Create and submit task
       |
       v
Task starts running
       |
       v
Receive cancellation request
       |
       v
Observe interrupt / cancellation token
       |
       v
Stop at a safe point
       |
       v
Close resources and complete cleanup
       |
       v
Confirm task has terminated
~~~

Three events should be distinguished:

- **Cancellation requested**: the caller has requested termination.
- **Cancellation observed**: the task has recognized the request and begun stopping.
- **Cancellation completed**: the task has exited and finished the required cleanup.

An API may report a future as cancelled as soon as the request is accepted, while the task's code is still running and has not yet closed its resources. Therefore, the cancelled state of a `Future` does not always prove that the underlying work has stopped completely.

A cancellation contract needs to define who has the authority to request a stop, where the task must observe the signal, which resources must be released, and how the caller waits for completion confirmation.

## 2. Interrupt Is a Signal, Not a Kill Command

Every Java `Thread` has an interrupt status. Another thread can call:

~~~java
worker.interrupt();
~~~

This call sets the target thread's interrupt status or affects a blocking operation the thread is currently performing. It does not forcibly terminate the thread and does not automatically roll back work.

A thread running CPU-bound code needs to check the interrupt status itself at appropriate points. A thread waiting on certain interruptible APIs may receive an `InterruptedException` or an API-specific outcome.

### Three APIs to Distinguish

| API | Meaning |
| --- | --- |
| Thread.currentThread().isInterrupted() | Reads the interrupt status of the current thread without clearing it |
| Thread.interrupted() | Reads the interrupt status of the current thread and clears it |
| thread.interrupt() | Sends an interrupt signal to the specified thread |

`Thread.interrupted()` is a static method and always checks the thread calling it. It does not check another thread.

Example:

~~~java
if (Thread.currentThread().isInterrupted()) {
    stopAtSafePoint();
}
~~~

This is typically how checks are written in loops because it does not clear the signal. Only use `Thread.interrupted()` when code intentionally wants to read and consume the interrupt status and has clearly decided how to propagate the stop request.

## 3. InterruptedException and Interrupt Status

Certain blocking APIs such as `Thread.sleep()`, `Object.wait()`, `Thread.join()`, `BlockingQueue.take()`, and similar interruptible methods can throw `InterruptedException` when the thread is interrupted while waiting.

When these methods throw `InterruptedException`, the interrupt status has usually already been cleared before the exception reaches the `catch` block. This is why code should not assume `isInterrupted()` still returns `true` inside `catch`.

Example:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException e) {
    // The interrupt status was already cleared by the API when throwing the exception.
}
~~~

Code must decide on one of three handling approaches:

1. Propagate `InterruptedException` to the caller if the method signature allows it.
2. Restore the interrupt status if the exception cannot be propagated and upper layers or the caller should still observe the stop request.
3. Handle cancellation locally according to the defined contract, then terminate the task without swallowing the meaning of the signal.

Do not catch `InterruptedException` and ignore it like a routine error. Doing so can cause the task to keep running even though its owner requested it to stop.

## 4. Proper Interruption Handling Patterns

### Pattern 1: Propagate the Exception to the Caller

If a method can declare `InterruptedException`, let the caller decide the policy:

~~~java
public Result loadData() throws InterruptedException {
    return blockingClient.fetch();
}
~~~

When the exception is propagated, there is no need to restore the interrupt status just to compensate for catching it, because the method does not retain the exception.

### Pattern 2: Restore the Interrupt Status and Terminate

If the signature cannot declare `InterruptedException`, restore the status before returning or translating it into another exception:

~~~java
public Result loadSafely() {
    try {
        return blockingClient.fetch();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new TaskCancelledException(
            "Task interrupted while loading data", e
        );
    }
}
~~~

Restoring the status enables higher calling layers to still detect the stop request. A custom exception helps represent the business outcome if the application needs to distinguish cancellation from normal failures.

### Pattern 3: Handle Cancellation and Exit the Worker

In a worker that can handle cancellation directly:

~~~java
public void run() {
    try {
        processBatches();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        recordCancellation();
    } finally {
        releaseApplicationResources();
    }
}
~~~

In this example, the worker exits after handling cancellation and cleanup. If cleanup can throw an error, cleanup errors should be recorded while still ensuring remaining resources are closed in order.

### Do Not Swallow Interrupts

Dangerous pattern:

~~~java
try {
    queue.take();
} catch (InterruptedException e) {
    log.warn("Interrupted, continue");
}
processNextItem();
~~~

After catching the exception, the code continues processing items as if no stop request had occurred. If this was a shutdown signal, the worker may pick up more work and prolong application termination.

If operation is intended to continue after an interruption that does not mean cancellation, there must be a clear contract regarding the interrupt source and recovery behavior. In most executor workers, interruption during shutdown should be respected.

## 5. Which APIs Respond to Interrupts?

Not every waiting operation in Java behaves the same way. You must know the specific API before designing cancellation.

| API or operation | Interrupt-related behavior |
| --- | --- |
| Thread.sleep(), Object.wait(), Thread.join() | Can throw InterruptedException and clears interrupt status |
| BlockingQueue.take()/put() | Can throw InterruptedException |
| Lock.lockInterruptibly() | Can abort waiting for lock with InterruptedException |
| Condition.await() | Can throw InterruptedException |
| ReentrantLock.lock() | No interrupt-based wait cancellation contract like lockInterruptibly() |
| synchronized monitor acquisition | Waiting to acquire a monitor is not cancelled solely by interrupt |
| InterruptibleChannel I/O | Interrupt can close channel, set interrupt status, and throw ClosedByInterruptException |
| Selector.select() | Interrupt wakes up selector and sets interrupt status |
| Certain blocking I/O or native calls | Behavior depends on API, driver, and operating system |

### BlockingQueue

Workers often wait on a queue:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    WorkItem item = queue.take();
    process(item);
}
~~~

If the thread is interrupted in `take()`, the method throws `InterruptedException`. Catch it at the worker boundary, restore the status if needed, and exit the loop:

~~~java
try {
    while (!Thread.currentThread().isInterrupted()) {
        WorkItem item = queue.take();
        process(item);
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
} finally {
    closeWorkerResources();
}
~~~

### Lock

If waiting on a lock must be cancellable, use an interruptible API:

~~~java
lock.lockInterruptibly();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
~~~

If using `lock.lock()` or waiting on a `synchronized` monitor, the interrupt status does not automatically pull the thread out of lock acquisition. When shutdown requires a deadline, consider short critical sections, lock timeouts, or interruptible lock APIs.

### I/O and Channels

Interrupt does not always cancel blocking socket reads, file I/O, or native calls. With NIO `InterruptibleChannel`, an interrupt can close the channel and terminate the waiting operation with `ClosedByInterruptException`. With other APIs, the specific contract must be checked.

Some systems require the owner to close the socket or channel to wake up a reading thread. Closing from another thread should only be done when the API permits it and ownership is defined. Socket timeouts may be needed to periodically check cancellation or bound wait time.

## 6. Long Loops Need Cancellation Safe Points

CPU-bound code does not automatically observe interrupts if it does not call interruptible APIs. Check at work boundaries where stopping is safe:

~~~java
for (int i = 0; i < records.size(); i++) {
    if (Thread.currentThread().isInterrupted()) {
        throw new InterruptedException("Processing cancelled");
    }

    processRecord(records.get(i));
}
~~~

A safe point is where a task can stop without leaving partial state. Examples:

- After finishing a batch.
- Before starting the next downstream request.
- After writing a durable checkpoint.
- Before taking another item from a queue.
- Before starting a large computation that can be split into parts.

It is not necessary to check interrupts on every statement. Checking too frequently can add small, unnecessary overhead; checking too rarely increases cancellation latency. Choose the check interval based on maximum processing time and system deadlines.

### Stopping at Batch Boundaries

~~~java
for (List<Record> batch : batches) {
    if (Thread.currentThread().isInterrupted()) {
        break;
    }

    processBatch(batch);
    persistCheckpoint(batch);
}
~~~

This example is only safe if each batch is a consistent unit of update and the checkpoint accurately reflects completed batches. If `break` is the result of cancellation, the caller still needs to know the task did not process all data; do not report full success simply because the loop ended.

## 7. Future.cancel() and Its Limits

A `Future` represents the result of an asynchronous task. The caller can invoke:

~~~java
future.cancel(true);
~~~

The `true` argument allows the `Future` implementation to send an interrupt to the executing thread if present. If the task has not started, it may be prevented from running. If the task is running, stopping depends on whether the task responds to interrupts.

`cancel(false)` does not request interrupting a running thread. It can cancel a task that has not started, but a task already running may continue.

### A Cancelled Future Does Not Prove Code Has Stopped

A `Future` can transition to the cancelled state while task code keeps running if it ignores interrupts. Therefore:

- `isCancelled()` indicates the `Future` was cancelled according to the `Future` contract.
- `isDone()` indicates the `Future` completed according to its contract.
- These two states do not always confirm that resources inside the task have been closed.

If the caller needs to know that cleanup has finished, design a separate completion signal, latch, or lifecycle handle. Only report that the task has stopped after the worker has actually exited and cleanup is complete.

### FutureTask and Cancellation Example

~~~java
Future<?> future = executor.submit(this::longRunningTask);

boolean cancellationAccepted = future.cancel(true);
~~~

The return value indicates whether the cancellation request was accepted under the `Future` state. It is not proof that `longRunningTask` has observed the interrupt or finished cleanup.

## 8. CompletableFuture Does Not Automatically Stop Background Computation

`CompletableFuture` has the `cancel(boolean mayInterruptIfRunning)` API, but the `mayInterruptIfRunning` parameter has no effect in controlling interrupts for a running computation. Cancelling a `CompletableFuture` completes the stage exceptionally with `CancellationException`; it does not guarantee that the supplier code running on an executor has stopped.

Example:

~~~java
CompletableFuture<Result> result =
    CompletableFuture.supplyAsync(
        this::performLongOperation,
        executor
    );

result.cancel(true);
~~~

You should not rely on the call above to stop `performLongOperation()`. If the computation needs cancellation, pass a cancellation token or retain the `Future`/handle of the actual work and design a dedicated interrupt mechanism. You must also ensure cleanup belongs to the executing worker.

## 9. Executor Shutdown and Interrupts

`ExecutorService.shutdown()` stops accepting new tasks and allows already submitted tasks to complete. It does not automatically interrupt running tasks.

`shutdownNow()` requests stopping running tasks by interrupting workers and returns the list of tasks that had not started and were removed from the queue. This is best-effort: tasks that do not respond to interrupts may continue running.

Example of shutdown with a deadline:

~~~java
static void stopExecutor(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
            List<Runnable> neverStarted = executor.shutdownNow();
            recordNotStarted(neverStarted.size());

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                reportExecutorStillRunning();
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

The 20- and 5-second timeouts are only examples. Choose durations according to the grace period of the container or deployment platform. If threads remain alive after the deadline, capture thread names and stack traces for investigation rather than assuming cleanup finished.

## 10. Cancellation Tokens and Shared State

Interrupts are bound to threads. However, a task may consist of multiple stages, callbacks, or child tasks running across different threads. In that case, a shared cancellation token can represent the stop request at the task level.

Simple example:

~~~java
public final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    public void cancel() {
        cancelled.set(true);
    }

    public boolean isCancelled() {
        return cancelled.get();
    }

    public void throwIfCancelled() {
        if (cancelled.get()) {
            throw new CancellationException("Task cancelled");
        }
    }
}
~~~

The task checks the token at safe points:

~~~java
for (WorkItem item : items) {
    token.throwIfCancelled();
    process(item);
}
~~~

A token does not automatically wake up a thread blocked in a socket read or `queue.take()`. It must be combined with interrupts, timeouts, or appropriate close operations to wake up waiting calls.

With multiple child tasks, the owner can share the token and cancel individual `Future` instances. Each child task must still release the resources it owns.

### Idempotent Cancellation

Cancellation may be requested multiple times due to timeouts, shutdown, and user actions acting concurrently. The `cancel` method should be safe under repeated calls:

- Transition state from active to cancellation requested only once.
- Do not close the same resource in a way that errors if already closed.
- Do not spawn extra threads or cleanup tasks for each cancel call.
- Do not record completion before cleanup has actually finished.

## 11. Ownership Determines Who Closes Resources

Interrupt only sends a signal. It does not automatically close files, sockets, database connections, buffers, or locks. Resources require a clear owner.

Common principles:

- The component that creates or acquires a resource is responsible for closing it.
- If a worker opens a resource during execution, the worker closes it in `try-with-resources` or `finally`.
- The caller may request cancellation, but must not arbitrarily close internal resources if the API does not permit concurrent close.
- If the caller needs to close a socket/channel to unblock a worker, that authority must be part of an explicit ownership contract.
- Shared resources need an owner managing lifecycle, references, or leases; do not let each child task close a shared resource on its own.

### Cleanup in try-with-resources

~~~java
public void copyFile(Path source, Path target)
        throws IOException, InterruptedException {
    try (InputStream in = Files.newInputStream(source);
         OutputStream out = Files.newOutputStream(target)) {
        byte[] buffer = new byte[8192];
        int count;

        while ((count = in.read(buffer)) >= 0) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Copy cancelled");
            }
            out.write(buffer, 0, count);
        }
    }
}
~~~

When `InterruptedException` exits the `try` block, `try-with-resources` closes both input and output streams. The example assumes the `read` operation returns control so interrupts can be checked; if `read` can block indefinitely, a timeout or suitable stream/channel closing mechanism is required.

### Cleanup in finally

If not using `AutoCloseable`, place cleanup in `finally`:

~~~java
Resource resource = acquireResource();
try {
    use(resource);
} finally {
    resource.close();
}
~~~

If there are multiple resources, all of them must be closed even if one close operation fails. `try-with-resources` generally handles closing order and suppressed exceptions more cleanly.

## 12. Combining Interrupts with Timeouts and Deadlines

Interrupt is a cancellation signal; timeout limits the wait time of a single operation; deadline limits the total duration of the entire work.

For example, a request with a 3-second deadline makes two downstream calls. If each call sets an independent 3-second timeout, the total time can exceed the deadline. Instead, pass the remaining time:

~~~java
long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(3);

long remaining = deadline - System.nanoTime();
if (remaining <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}

Response response = client.call(
    request,
    remaining,
    TimeUnit.NANOSECONDS
);
~~~

This example assumes the client supports timeouts in the provided unit. In real systems, every retry or downstream call must recompute remaining time; do not reset the full timeout at each stage.

When the deadline expires:

1. Mark cancellation requested.
2. Cancel related `Future` / child tasks.
3. Interrupt the worker if API and ownership allow.
4. Close or abort the I/O operation according to the client's contract.
5. Wait for cleanup within the remaining budget.
6. Report timeout/cancellation to the caller with a clear status.

Timeouts do not guarantee an operation has stopped. If a library or driver does not respond to timeouts, metrics and procedures are needed to detect tasks past their deadline.

## 13. I/O Resources and Cancellation

### Sockets

A thread can block while reading a socket. `Thread.interrupt()` is not always enough to release every kind of socket I/O. Depending on the API, you can use:

- Socket read timeout to limit wait duration.
- Closing the socket from the owner to terminate the waiting operation if the API supports that behavior.
- NIO channels with interruptible I/O.
- Cancellation APIs of the HTTP client or protocol in use.

When closing a socket to cancel, the worker should treat the resulting exception as a cancellation outcome if the owner indeed requested a stop; do not misclassify it as an uncategorized system error.

### Databases

Interrupting a thread running JDBC does not guarantee that every driver will stop the query immediately. You may need query timeouts, network timeouts, `Statement.cancel()`, or transaction cancellation according to the driver/database API. Check the specific driver's contract and limitations.

If a transaction is cancelled, it must be rolled back or the connection returned to the pool in a valid state. Do not return a connection with an unfinished transaction to the pool.

### Files and Channels

With NIO channels that support interruption, an interrupt can close the channel and fail I/O with `ClosedByInterruptException`. With other streams or native libraries, check API documentation and use appropriate close/timeout mechanisms.

### Connection Pools

Workers holding a connection while waiting on downstream calls can exhaust the pool even after the thread receives cancellation. Use `try-with-resources` to return connections to the pool on all exit paths, including `InterruptedException`, timeouts, and regular exceptions.

## 14. Cancellation in Transactions and Data Updates

Not every point in a task is safe to stop at. If a task updates multiple records, a consistent unit of work must be defined:

- Check cancellation before starting a transaction.
- Inside a transaction, only check at points where rollback still guarantees data consistency.
- Upon receiving cancellation, roll back and close resources.
- Only commit after all business invariants have been satisfied.
- If processing in batches, write checkpoints after a batch has successfully committed.

Do not use interrupts to bail out mid-way through a sequence of updates without rollback or a compensation mechanism. Cancellation is a control-flow outcome; data consistency is still guaranteed by transactions and business logic.

## 15. Race Conditions Between Completion and Cancellation

Cancellation can arrive right as a task is about to finish. Example:

1. Worker checks the token and sees it is not cancelled.
2. Caller requests cancellation.
3. Worker finishes writing data and returns success.

The application must define which outcome takes precedence. If a commit has occurred before cancellation took effect, you cannot pretend the data was not written. Use explicit state and synchronization points to determine who wins the race.

A simple model:

~~~text
NEW
 |
 v
RUNNING
 | \
 |  \ cancellation requested
 |   v
 | CANCEL_REQUESTED
 |   |
 |   v
 | CLEANING_UP
 |   |
 v   v
COMPLETED / CANCELLED / FAILED
~~~

The terminal state is only published after the task finishes its work or cleanup per contract. Use `AtomicReference`, locks, or an appropriate state machine to guard state transitions; avoid multiple independent booleans that can form invalid combinations.

## 16. Controlled Cancellation Testing

Do not test cancellation only by using a long sleep and hoping the thread stops on time. Use `CountDownLatch`, barriers, or test hooks to synchronize milestones:

1. Start the task.
2. Wait for the task to signal it has entered the blocking region or safe point.
3. Send interrupt or call cancel.
4. Wait for the completion signal with a timeout.
5. Verify the task does not continue processing new items.
6. Verify resources are closed or connections returned to the pool.
7. Verify the interrupt is propagated or handled according to contract.

Example test harness:

~~~java
CountDownLatch started = new CountDownLatch(1);
CountDownLatch cleaned = new CountDownLatch(1);

Future<?> future = executor.submit(() -> {
    try {
        started.countDown();
        blockingOperation();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    } finally {
        closeOwnedResource();
        cleaned.countDown();
    }
});

assertTrue(started.await(2, TimeUnit.SECONDS));
future.cancel(true);
assertTrue(cleaned.await(2, TimeUnit.SECONDS));
~~~

This is an illustrative harness; in real tests you must ensure `blockingOperation()` actually responds to interrupts and `closeOwnedResource()` is observable. Because `Future` can report cancelled before cleanup finishes, the test waits on the `cleaned` latch rather than only calling `future.isDone()`.

Tests should also cover:

- Cancelling before the task starts.
- Cancelling while waiting on an interruptible API.
- Cancelling inside a CPU-bound loop.
- Cancelling while the task holds a file/socket/connection.
- Cancelling right as the task completes.
- A task ignoring interrupts to verify deadline alerts work.

## 17. Observing and Diagnosing Non-Stopping Tasks

Useful metrics:

| Metric | Purpose |
| --- | --- |
| Cancellation requested | Number of times the owner requested cancellation |
| Cancellation observed | Number of tasks that recognized the request |
| Cancellation completed | Number of tasks that stopped and finished cleanup |
| Cancellation latency | Time from request to completion |
| Tasks past deadline | Number of tasks still running after deadline |
| Interrupt ignored | Number of tasks continuing execution after receiving interrupt |
| Cleanup duration | Time spent closing resources |
| Active resource count | Files, sockets, connections, or buffers currently held |
| Executor active count / queue depth | Work currently running and waiting |

Logs should include task ID, owner, task type, timestamps for request/observe/complete, and cancellation reason. Avoid logging tokens, payloads, or sensitive data.

If a task does not stop:

1. Take a thread dump and locate the worker's stack trace.
2. Determine whether the worker is running CPU, waiting on a lock, or blocked on I/O.
3. Check whether the blocking API supports interrupts.
4. Verify whether the task checks interrupts at safe points.
5. Check timeouts and close/abort operations.
6. Verify whether resources are released in `finally`.
7. Check whether `Future` is already cancelled while the worker is still alive.
8. Measure cancellation latency and identify the uncooperative code section.

Do not use `Thread.stop()` to force termination. Stopping threads arbitrarily can leave shared state and resources in an inconsistent state.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Catching InterruptedException and continuing | Stop request is ignored | Propagate exception, restore status, or exit task |
| Calling Thread.interrupted() without knowing it clears status | Upper layers no longer see the signal | Use isInterrupted() when only checking |
| Thinking interrupt always cancels all I/O | Worker may remain blocked | Use timeouts, close, or appropriate cancellation APIs |
| Using synchronized and expecting interrupt to abort monitor wait | Thread stays waiting on lock | Short critical sections or interruptible locks |
| Trusting Future.cancel(true) stopped the code | Task ignoring interrupts keeps running | Provide a completion signal and verify cleanup |
| Trusting CompletableFuture.cancel(true) interrupts the supplier | Background computation may continue | Pass a token or retain handle to actual work |
| Calling shutdownNow() and assuming executor stopped | Uncooperative workers stay alive | Call awaitTermination and report tasks past deadline |
| Closing resources from caller without ownership | Races or use-after-close errors | Define owner and concurrent close permissions |
| Cleanup only on the success path | Leaks on cancel or exception | Use try-with-resources/finally |
| Checking cancellation too infrequently | High cancellation latency | Place safe points according to time bounds |
| Reporting completed immediately on receiving cancel | Caller assumes resources were released | Separate requested, observed, and completed |
| Using Thread.stop() | Shared state can be corrupted | Cooperative cancellation and controlled cleanup |

## 19. Cancellation Contract Design Checklist

- [ ] Clear owner exists for the task and each resource.
- [ ] Defined who may request cancellation and through which handle.
- [ ] Defined safe points and maximum time for the task to observe requests.
- [ ] Do not swallow `InterruptedException`.
- [ ] Use `isInterrupted()` when checking without clearing status.
- [ ] Restore interrupt status when catching without propagating `InterruptedException`.
- [ ] Choose blocking APIs that are interruptible or have appropriate timeouts.
- [ ] Do not assume interrupts automatically cancel all socket, database, or native I/O.
- [ ] `Future` cancellation is treated as a request; completion cleanup is confirmed separately when needed.
- [ ] `CompletableFuture` cancellation is not used in place of a mechanism to stop the supplier.
- [ ] Executor shutdown has deadlines and checks termination.
- [ ] Resource cleanup runs on all exit paths.
- [ ] Transactions have rollback or consistent checkpoints.
- [ ] Cancellation is idempotent and handles races with completion.
- [ ] Metrics distinguish requested, observed, and completed.
- [ ] Tests exist for cancellation before start, while blocking, during processing, and during cleanup.

Interrupt is a cooperative signal letting a thread know it needs to stop; the task must observe the signal, stop at a safe point, and release the resources it owns. Futures, executors, and cancellation tokens help transmit the request, but do not replace the cleanup contract or confirmation that the task has actually terminated. By combining interruptible APIs, timeouts, clear ownership, and cancellation latency metrics, applications can stop asynchronous tasks in a controlled manner without leaving workers or resources held indefinitely.
