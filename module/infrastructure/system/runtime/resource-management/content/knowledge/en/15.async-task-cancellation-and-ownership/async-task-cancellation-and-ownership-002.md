# Preserving Interrupt Status When Handling InterruptedException

## 1. Interrupt Is a Cooperative Stop Signal

In Java, an interrupt is a mechanism for sending a signal to a thread asking it to stop waiting or finish work early. It does not forcibly terminate the thread. The receiving thread must check its status, clean up resources, and decide to exit according to the task's contract.

When an interruptible method such as `Thread.sleep()`, `Object.wait()`, `Thread.join()`, `BlockingQueue.take()`, or `Semaphore.acquire()` is interrupted while waiting, the method typically throws `InterruptedException` and clears the thread's interrupt status before throwing the exception. If code catches the exception and continues running as normal, the cancellation signal can be lost.

In the `RUNTIME_RESOURCE_MANAGEMENT` module, interruption directly affects the lifecycle of threads, executors, queues, connections, sockets, buffers, and native resources. A task that does not respond to interrupts can hold workers, permits, or resources beyond its deadline; a task that swallows interrupts can delay or prevent shutdown from completing.

This lesson focuses on how to preserve interrupt status when handling `InterruptedException`:

- Understand the interrupt flag and the APIs that read/clear the status.
- Distinguish between a thrown exception and an interrupt flag remaining set.
- Decide when to propagate `InterruptedException` and when to restore the flag.
- Clean up resources before the task finishes.
- Avoid swallowing interrupts in thread pools, callbacks, and asynchronous tasks.
- Coordinate interrupts with `Future` cancellation, shutdown, and virtual threads.

Key principle: if `InterruptedException` cannot be propagated to the caller, restore the interrupt status with `Thread.currentThread().interrupt()` after performing the necessary cleanup, then exit or transition to the appropriate cancellation path.

## 2. The Interrupt Flag Is Thread State

Every thread has an interrupt status. When another thread calls:

    worker.interrupt();

the JVM sets `worker`'s interrupt status. If `worker` is in a waiting operation that supports interruption, that operation may terminate with `InterruptedException` or an API-specific behavior.

An interrupt does not mean the thread has terminated. A thread running a CPU loop does not automatically stop just because the flag is set; code must check the status and exit explicitly.

Example:

    while (!Thread.currentThread().isInterrupted()) {
        processNextItem();
    }

`isInterrupted()` reads the current thread's status without clearing the flag. If an interrupt arrives while `processNextItem()` is running, the loop only reacts when it returns to the check point or when an internal API responds to the interrupt.

### 2.1. Two Different Interrupt Check APIs

`Thread` provides two commonly used ways to check:

| API | Which thread is read? | Clears interrupt status? |
|---|---|---|
| Thread.currentThread().isInterrupted() | Current thread | No |
| Thread.interrupted() | Current thread | Yes, reads then clears |
| someThread.isInterrupted() | Referenced thread | No |

`Thread.interrupted()` is a static method and checks the thread calling it, not an arbitrary thread. Because it clears the flag, calling it accidentally in library code can lose the signal the caller is waiting to handle.

If you only want to check in order to decide whether to exit, normally use `Thread.currentThread().isInterrupted()`. Only use `Thread.interrupted()` when intentionally consuming the signal and taking responsibility for handling the consequences.

### 2.2. Interrupt Status Is Not Future State

`Future.isCancelled()` indicates the `Future` has been marked cancelled per the implementation's contract. Thread interrupt status indicates the thread has received an interrupt signal. The two states are related but not identical.

A `Future` may be cancelled before the task starts, so no thread is ever interrupted. A thread may also be interrupted by another source even though the task's `Future` is not yet in the cancelled state.

Check the appropriate state for your purpose: `Future` state for managing task results/lifecycle; interrupt status for reacting to a thread's stop request.

## 3. InterruptedException Clears the Interrupt Status

A common source of bugs is that interruptible methods usually clear the interrupt status when throwing `InterruptedException`. Example:

    try {
        Thread.sleep(10_000);
    } catch (InterruptedException interrupted) {
        // Upon entering catch, interrupt status has usually been cleared.
    }

Upon entering `catch`, `Thread.currentThread().isInterrupted()` typically returns `false` because the signal was converted into an exception. If `catch` only logs and continues the loop, upper code can no longer see the interrupt status.

This is why one of two approaches must be chosen:

1. Propagate `InterruptedException` to the caller so the caller can decide.
2. If it cannot be propagated, call `Thread.currentThread().interrupt()` to restore the flag, then terminate or transition to cancellation handling.

Do not simply check `isInterrupted()` inside `catch` and conclude the thread was not interrupted, because the flag may have already been cleared when the exception was thrown.

## 4. Preferred Approach: Propagate InterruptedException

If a method can declare `throws InterruptedException`, propagate the exception to the calling layer:

    void refresh() throws InterruptedException {
        semaphore.acquire();
        try {
            performRefresh();
        } finally {
            releaseResources();
        }
    }

When `acquire()` is interrupted, the exception propagates outward. If the permit has not been acquired, the `finally` corresponding to the unopened resource region does not need to release it. If interruption occurs after acquiring and inside `performRefresh()`, `finally` still runs to clean up.

Propagating preserves the API's semantics: the caller knows the operation was interrupted and can decide to retry, cancel, or terminate the request.

### 4.1. Do Not Convert InterruptedException into a Generic Business Error

Do not catch `InterruptedException` and throw a generic `RuntimeException` without preserving cancellation information. If you must translate the exception type because an interface does not permit declaring checked exceptions, preserve the cause and maintain the interrupt flag before throwing.

Example at a boundary that cannot declare a checked exception:

    try {
        process();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new TaskInterruptedException(interrupted);
    }

The caller receives a domain error and the thread keeps its interrupt status so the executor or task-management layer can observe it.

### 4.2. Propagate Across Multiple Layers

If a chain of methods can all declare `throws InterruptedException`, let the exception pass straight through the layers instead of catching and restoring at every layer. Only a layer that cannot propagate or the boundary responsible for terminating the task should convert it into restore-and-exit.

Example:

    void handleRequest() throws InterruptedException {
        validate();
        loadData();
        writeResponse();
    }

    void loadData() throws InterruptedException {
        databaseSlots.acquire();
        try {
            queryDatabase();
        } finally {
            databaseSlots.release();
        }
    }

This approach keeps the API clean and avoids multiple layers reinterpreting the cancellation signal.

## 5. When Propagation Is Not Possible: Restore Interrupt Status

`Runnable.run()` does not declare `throws InterruptedException`. Therefore, when a periodic task or worker `Runnable` calls a method that can throw `InterruptedException`, it must be handled at the boundary.

Common pattern:

    @Override
    public void run() {
        try {
            performTask();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return;
        }
    }

Here, `performTask()` can propagate the exception through inner layers. When the exception reaches `run()`, the code restores the flag and exits the task.

Do not restore the flag and continue normal processing if the task has received a stop request. Subsequent calls to `sleep()`, `wait()`, or `acquire()` may immediately throw `InterruptedException`; continuing a loop can also cause a busy loop or leave logic half-finished.

### 5.1. Restore at the Boundary, Not in Every Catch

If a lower layer catches the exception solely to clean up and then rethrows it, there is no need to restore the flag there. The exception already carries the cancellation signal to the caller. Restoring too early can cause subsequent interruptible cleanup operations to be interrupted immediately before cleanup finishes.

A clear structure:

    void process() throws InterruptedException {
        acquireResource();
        try {
            doWork();
        } finally {
            closeResource();
        }
    }

    void runTask() {
        try {
            process();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return;
        }
    }

The `process` layer cleans up resources in `finally` and propagates. The `runTask` layer restores the flag and exits.

### 5.2. If Cleanup Can Also Be Interrupted

Cleanup must be designed with a clear deadline and semantics. If cleanup uses interruptible APIs, decide whether it may be cancelled immediately or must attempt to finish within a short window.

You can record the interruption, perform bounded cleanup, and then restore the flag in `finally`. Do not clear the flag indefinitely or wait on cleanup indefinitely.

Skeleton example:

    boolean interrupted = false;
    try {
        performWork();
    } catch (InterruptedException error) {
        interrupted = true;
    } finally {
        try {
            closeOwnedResourcesWithDeadline();
        } finally {
            if (interrupted) {
                Thread.currentThread().interrupt();
            }
        }
    }

This example illustrates restoring the flag after cleanup. In production code, you must decide how to propagate the original exception and handle cleanup failures so the original cause is not lost.

## 6. What Is Swallowing Interrupts and Why Is It Dangerous?

Swallowing an interrupt happens when code catches `InterruptedException` or detects an interrupt, ignores the signal, and continues working as if no stop request had occurred.

Incorrect pattern:

    try {
        Thread.sleep(1000);
    } catch (InterruptedException ignored) {
        // Continue as normal.
    }

This pattern can cause:

- `shutdownNow()` failing to stop workers as expected.
- `Future.cancel(true)` having no real effect on the task.
- Schedulers or executors holding threads beyond deadlines.
- Timed-out requests continuing to hold connections or buffers in the background.
- Applications unable to unload a `ClassLoader` because old threads keep running.
- CPU or dependencies continuing to be consumed after the caller has abandoned the result.

If ignoring interrupts is intentional, there must be a clear contract and another stop mechanism. For most service tasks, the safe approach is propagate or restore-and-exit.

## 7. Do Not Use Thread.interrupted() as a Harmless Check

`Thread.interrupted()` reads and clears the flag. The following pattern can lose the signal:

    if (Thread.interrupted()) {
        log.info("Interrupted");
    }

After this line, the flag has been cleared. If the code does not stop or restore the flag, upper layers no longer know the thread was interrupted.

If you only want to log while keeping the signal:

    if (Thread.currentThread().isInterrupted()) {
        log.info("Interrupt requested");
    }

If you genuinely need to consume the flag to execute a special protocol, ensure the code takes responsibility for translating that state into cancellation or restoring the flag when needed.

Do not call `Thread.interrupted()` in helpers or libraries just for periodic checks without clearly documenting its state-clearing side effect.

## 8. Handling Interruption in Loops

A worker loop should check for interrupts at points where it can terminate safely:

    while (!Thread.currentThread().isInterrupted()) {
        Job job = queue.poll(500, TimeUnit.MILLISECONDS);
        if (job == null) {
            continue;
        }
        process(job);
    }

`queue.poll(timeout)` can throw `InterruptedException`. If the exception is propagated to the `run` boundary, the worker can clean up and exit.

Avoid writing:

    while (true) {
        try {
            Job job = queue.take();
            process(job);
        } catch (InterruptedException ignored) {
            // Repeat immediately.
        }
    }

After being interrupted, `take()` can throw immediately on the next iteration if the flag is restored or a new interrupt arrives, causing a hot loop. If caught without restoring, the worker loses the signal and continues waiting.

### 8.1. Distinguish Timeout Waiting from Being Interrupted

`poll(timeout)` may return `null` when the wait time expires; that is not an interruption. `InterruptedException` is a distinct signal. Do not collapse both into the same "no work" state if you need to react to shutdown.

### 8.2. Checking Between Long Steps

If a job consists of multiple CPU-bound steps, check `isInterrupted()` between batches:

    for (Batch batch : batches) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancelled");
        }
        processBatch(batch);
    }

Check at reasonable boundaries to reduce cancellation latency without adding excessive overhead. When throwing `InterruptedException` yourself, the flag remains set; if upper layers catch and restore again, it causes no harm, though consistent semantics should be maintained.

## 9. Interruption and Common Blocking APIs

Behavior on interrupt depends on the API. Not all waiting operations react the same way.

| API / API Group | Behavior on interrupt |
|---|---|
| Thread.sleep(), Object.wait(), Thread.join() | Throws InterruptedException and clears interrupt status |
| BlockingQueue.take()/put()/poll(timeout) | Interruptible operations can throw InterruptedException |
| Semaphore.acquire()/tryAcquire(timeout) | Throws InterruptedException if interrupted while waiting |
| Lock.lockInterruptibly() | Throws InterruptedException if interrupted while waiting for lock |
| Condition.await() | Throws InterruptedException per await contract |
| LockSupport.park() | Returns when interrupted; interrupt status remains set |
| InterruptibleChannel | Usually closes channel and throws ClosedByInterruptException; interrupt status is set |
| Non-interruptible I/O | May not react; requires close/timeout/dedicated API |

Always read the contract of the specific API. Do not assume a native call, socket, or third-party library will stop simply because the thread is interrupted.

### 9.1. Lock.lock() and lockInterruptibly()

`ReentrantLock.lock()` waits for the lock without providing a mechanism to throw `InterruptedException` to cancel waiting. If lock waiting must be cancellable, use `lockInterruptibly()` or `tryLock(timeout, unit)`.

Do not hold a lock for a long time while waiting on I/O or another semaphore. Interruption does not solve deadlocks caused by wrong lock ordering or overly long critical sections.

### 9.2. NIO and Channels

An interrupt on a thread waiting on I/O in an `InterruptibleChannel` can close the channel and throw `ClosedByInterruptException`. The closed channel is a side effect that must be handled; do not continue using the channel as if it were still open.

For other sockets or client libraries, semantics may be timeout, close, cancellation token, or no reaction. Use the appropriate API to cancel I/O.

## 10. Interruption in ExecutorService and Thread Pools

`ExecutorService` manages task lifecycles and worker threads. `shutdown()` stops accepting new tasks but normally lets already accepted tasks keep running. `shutdownNow()` attempts to interrupt running workers and returns unstarted tasks.

Tasks must respond to interrupts so shutdown completes promptly:

    executor.shutdown();
    if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
        List<Runnable> pending = executor.shutdownNow();
        cleanupPendingTasks(pending);
    }

If tasks swallow `InterruptedException`, `awaitTermination` may expire while workers stay alive. This can retain application context, `ClassLoader`, queue entries, and other resources.

### 10.1. Thread Pools Reuse Workers

Worker threads are typically reused across multiple tasks. Do not use the interrupt flag as a channel to pass business state between two different tasks. The current task must exit when receiving a stop request and clean up any `ThreadLocal`/context it owns.

Executors may manage or clear a worker's interrupt status between tasks depending on the implementation and pool state. Tasks should not assume a worker will carry the interrupt flag into the next task as a reliable message.

### 10.2. Do Not Accidentally Interrupt Shared Workers

If an application holds a reference to a pool `Thread` managed by a container or library, calling `interrupt()` directly can affect a task that does not belong to the current owner. Cancel the `Future` or use the lifecycle API of the executor owning the task.

Ownership is critical: only the owner of the executor/task decides shutdown or cancellation according to the contract.

## 11. Future.cancel(true), shutdownNow, and Cancellation Tokens

`Future.cancel(true)` requests task cancellation; with thread-based implementations such as `FutureTask`, if the task is running, the runner thread may be interrupted. However, interrupt remains a cooperative signal, not a forced kill.

`CompletableFuture` has different semantics: `cancel(true)` does not guarantee interrupting the thread executing the asynchronous computation. If the underlying work must be stopped, design a cancellation token or retain a handle to the operation and call the corresponding cancel/close API.

A task can combine multiple mechanisms:

- `Future` cancellation to represent task state.
- Thread interrupt to request the worker to stop.
- Cancellation token to propagate signals across layers not on the same thread.
- Timeout/deadline to limit total duration.
- Closing channels/connections to wake up I/O if the API supports it.

Do not treat a cancelled flag as proof that all resources have been reclaimed. Only end ownership once the operation has stopped and resources have been returned/closed.

## 12. Resources Must Be Cleaned Up Before the Worker Exits

When interrupted, a task typically needs to release what it owns:

- Acquired permits.
- Database connections or transactions.
- HTTP response/body streams.
- Files, sockets, and channels.
- Direct buffers or native handles.
- Locks and `ThreadLocal` state.
- Callbacks, listeners, or task-bound contexts.

Common pattern:

    databaseSlots.acquire();
    try {
        try (Connection connection = dataSource.getConnection()) {
            executeQuery(connection);
        }
    } finally {
        databaseSlots.release();
    }

If `executeQuery()` is interrupted and propagates `InterruptedException`, `try-with-resources` closes the connection; `finally` releases the permit. Then the boundary can restore the interrupt status and terminate the task.

If `close()` can block or throw errors, a dedicated timeout/cleanup policy is needed. Do not release a permit representing a resource slot before the resource itself is actually returned or safely disposed of.

### 12.1. Do Not Wait Indefinitely in Cleanup

Cleanup must also be bounded. A task that is interrupted but then waits indefinitely on close or flush can still stall shutdown.

Use close timeouts, socket timeouts, or shutdown APIs with deadlines if supported by the library. Record cleanup timeouts and unreclaimed resources for investigation.

### 12.2. Preserve the Original Exception

If work is interrupted and cleanup also fails, do not let the cleanup exception silently replace the cancellation cause. Use `try-with-resources` or an appropriate suppressed-exception structure; record cleanup errors as well while preserving the interrupt signal.

## 13. Virtual Threads and Interruption

Virtual threads support interruption following Java's `Thread` model. Compatible blocking operations can park the virtual thread; when interrupted, they respond according to the API's contract.

Virtual threads do not make interruption preemptive. A virtual thread running a CPU loop without checking interrupts will continue. A native call or an API that does not support interruption may continue holding a carrier or resources depending on the JDK and call path.

Principles:

- Use `isInterrupted()` at safe checkpoints for CPU-bound work.
- Use timeouts/deadlines for I/O and dependencies.
- Do not hold connections/buffers when a virtual thread has been cancelled while the operation continues running.
- Inspect pinning and native blocking using the target JDK's runtime tools.
- Do not spawn millions of tasks waiting indefinitely just because virtual threads are cheaper than platform threads.

Interruption is part of the cancellation protocol, not a load-limiting mechanism. Admission control, semaphores, and bounded queues are still required.

## 14. Periodic Tasks and Interruption

`ScheduledExecutorService` can interrupt a running task when its future is called with `cancel(true)` or when `shutdownNow()` is invoked on the executor. If a periodic task catches `InterruptedException` and continues, the scheduler may be unable to stop the work as expected.

Pattern for a periodic `Runnable`:

    Runnable job = () -> {
        try {
            refresh();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return;
        } catch (RecoverableJobException failure) {
            recordFailure(failure);
        }
    };

Interruption must end the current execution. Recoverable business exceptions are handled separately per retry policy. Do not lump `InterruptedException` into a generic catch and log it like a normal error.

When cancelling a periodic future, check both the future state and that the worker has actually exited. A cancelled future does not automatically guarantee resources inside the task have been closed.

## 15. Common Errors

1. Catching `InterruptedException` and ignoring it.
2. Catching the exception, logging, and continuing an infinite loop.
3. Calling `Thread.interrupted()` just to check, accidentally clearing the flag.
4. Checking `isInterrupted()` inside `catch` and assuming the flag must still be set.
5. Failing to restore interrupt when a `Runnable` boundary cannot propagate.
6. Restoring the flag too early and then calling interruptible cleanup, causing cleanup to be aborted immediately.
7. Catching generic `Throwable` and treating interruption as a retryable business failure.
8. Assuming interrupt will automatically stop CPU loops or native calls.
9. Assuming `Future.cancel(true)` always stops a `CompletableFuture` computation.
10. Returning a permit or connection before the operation actually finishes.
11. Shutting down an executor while tasks swallow interrupts so workers never stop.
12. Using the interrupt flag to pass state between tasks on a pooled thread.
13. Interrupting shared threads owned by the container.
14. Omitting timeouts on I/O and cleanup.
15. Checking only `Future.isCancelled()` without checking the resource lifecycle.
16. Not testing interruption at all blocking points.

## 16. Interruption Review and Testing Process

When writing or reviewing code that may be interrupted, verify:

1. Can the method declare `throws InterruptedException`? If yes, prefer propagating.
2. If it cannot propagate, which boundary will restore the flag and exit?
3. Does the specific blocking API clear the flag, preserve the flag, or close resources when interrupted?
4. Does the code call `Thread.interrupted()`? If so, is consuming the flag intentional?
5. Are all acquired resources closed/released in `finally`?
6. Does cleanup have a deadline and separate exception handling?
7. Do `Future.cancel(true)`, `shutdownNow`, or cancellation tokens actually reach the operation?
8. Do native calls, sockets, and dependencies have appropriate timeout/cancel/close APIs?
9. Can the task be cancelled before starting? If so, where are resources reserved prior to submit cleaned up?
10. Are `ThreadLocal` and TCCL cleared/restored before the worker is reused?
11. Are there metrics for task cancellations, interrupt counts, shutdown duration, and cleanup timeouts?
12. Are there tests for interrupts occurring before acquire, while waiting, after acquire, during I/O, in CPU loops, and during cleanup?

### 16.1. Fault-Injection Tests

A useful test creates a latch to steer the worker into a waiting state:

    CountDownLatch started = new CountDownLatch(1);

    Future<?> future = executor.submit(() -> {
        started.countDown();
        try {
            blockingOperation();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            cleanup();
        }
    });

    started.await();
    future.cancel(true);

After cancelling, verify the task finished, resources were cleaned up, and the worker pool still operates normally. Tests must have a total timeout so they do not hang if code accidentally swallows interrupts.

For thread pools, run a subsequent task to confirm no `ThreadLocal` or context from the previous task remains.

### 16.2. Cases to Test Individually

| Point of receiving interrupt | Expected outcome |
|---|---|
| Before task starts | Task does not run or finishes per Future state |
| During sleep/wait/queue take | Exception propagated or restore-and-exit |
| While waiting on semaphore | Unacquired permit is not released |
| After acquiring resource | `finally` closes/returns resource |
| Inside CPU loop | `isInterrupted()` is checked and task exits |
| During I/O | Timeout/close/cancel API per contract |
| Inside native call | Uses dedicated cancel/timeout mechanism if interrupt is insufficient |
| During cleanup | Cleanup has deadline and interrupt status is preserved |
| On executor shutdown | Workers terminate within time budget |
| Before worker picks up next task | No `ThreadLocal`/TCCL leak from previous task |

## 17. Operational Checklist

- No empty `catch (InterruptedException)` blocks or blocks that only log and continue.
- Methods that can propagate interruption keep appropriate `throws` declarations.
- `Runnable`/`Callable` boundaries restore interrupt when unable to propagate and exit the task.
- `isInterrupted()` is used when only reading status.
- `Thread.interrupted()` is only used when intentionally reading and clearing the flag.
- Resources are released in `finally` or `try-with-resources`.
- Permits are only returned if acquired successfully.
- `Future` cancellation is distinguished from the operation actually stopping.
- I/O, native calls, and cleanup have appropriate timeouts/cancellation.
- Executor shutdown has deadlines and tracks non-terminating tasks.
- `ThreadLocal`/TCCL are cleaned up before pooled workers are reused.
- Metrics exist for cancellations, interruptions, task duration, cleanup duration, and shutdown timeouts.
- Fault-injection tests cover blocking points and exit paths.

Preserving interrupt status allows the stop signal to travel across processing layers without getting lost. Propagate `InterruptedException` when the API permits; at boundaries unable to propagate, clean up resources, restore the flag, and exit the task. Combine this rule with timeouts, cancellation protocols, and clear ownership so workers stop on time, resources are returned exactly once, and shutdown is not held up by uncooperative tasks.
