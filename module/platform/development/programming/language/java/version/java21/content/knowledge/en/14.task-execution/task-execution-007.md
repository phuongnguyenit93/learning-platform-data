# Cancelling Tasks with Future.cancel and the Limits of Interruption

`Future.cancel()` lets you request cancellation of a task already submitted to an executor. Calling `cancel(true)` allows the `Future` to interrupt the thread executing the task if the task has already started. However, interruption is a cooperative mechanism: it sends a signal giving running code the opportunity to stop, rather than forcibly killing the thread or rolling back changes already made.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), you must distinguish the cancelled state of a `Future` from whether the task code has actually finished running. A `Future` can report itself cancelled while the task continues executing if the task does not respond to interruption. This is especially important for CPU-bound tasks, I/O calls that do not support interruption, and tasks with resource cleanup steps.

## Future Is a Handle to Track and Request Task Cancellation

When submitting a task via `ExecutorService.submit()`, the program receives a `Future`. This object allows checking status, retrieving the result, and requesting cancellation:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor = Executors.newSingleThreadExecutor()) {
    Future<String> future = executor.submit(() -> {
        performWork();
        return "completed";
    });

    // Can check status or request cancellation via future.
    boolean cancelled = future.cancel(true);
}
```

`Future` is a handle to the submitted task, not the executing thread itself. With an executor, the thread performing the work is managed by the executor and should not be manipulated directly by the submitting code. When cancellation is needed, use `Future.cancel()` or the appropriate task-management mechanism rather than hunting down threads inside the executor.

## How Do cancel(true) and cancel(false) Differ?

The method has the signature `cancel(boolean mayInterruptIfRunning)`. The parameter decides whether interrupting the thread executing a running task is permitted:

| Call | Task not yet started | Task currently running |
| --- | --- | --- |
| `cancel(true)` | Prevents task from starting if cancellation succeeds | Requests interrupting the thread running the task |
| `cancel(false)` | Prevents task from starting if cancellation succeeds | Marks the `Future` cancelled without requesting interruption; task code may keep running |

If the task has already completed or already been cancelled, subsequent calls normally return `false`. If cancellation succeeds, `cancel()` returns `true` and the `Future` transitions to the cancelled state. For a running task, `cancel(true)` only requests an interrupt; the final outcome depends on how the task code and the APIs it calls respond to that signal.

One easy misconception: `future.isDone()` returns `true` when the task finishes normally, finishes with an error, or has been cancelled. Thus, `isDone()` together with `isCancelled()` describe the state of the `Future`; they do not prove the task code has finished running its cleanup.

## Example of Cancelling a Running Task

The following example uses a `CountDownLatch` to ensure the task has started before sending the cancel request. The task checks the interrupt status in a loop and handles `InterruptedException` while sleeping:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class CancellationExample {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch started = new CountDownLatch(1);

        try (ExecutorService executor = Executors.newSingleThreadExecutor()) {
            Future<?> future = executor.submit(() -> {
                started.countDown();
                try {
                    while (!Thread.currentThread().isInterrupted()) {
                        doOneUnitOfWork();
                        Thread.sleep(100);
                    }
                } catch (InterruptedException e) {
                    // Restore status because InterruptedException cleared the flag.
                    Thread.currentThread().interrupt();
                } finally {
                    releaseResources();
                }
            });

            started.await();
            boolean accepted = future.cancel(true);
            System.out.println("Cancellation accepted: " + accepted);

            try {
                future.get();
            } catch (CancellationException e) {
                System.out.println("Future is cancelled");
            }
        }
    }

    private static void doOneUnitOfWork() {
        // Perform a bounded unit of work.
    }

    private static void releaseResources() {
        // Close or release resources owned by the task.
    }
}
```

`cancel(true)` requests interrupting the thread executing the task. If the thread is inside `Thread.sleep()`, that operation throws `InterruptedException`; the `finally` block still executes to release resources. If the interrupt arrives before the task enters `sleep()`, the loop also sees the interrupt flag and stops.

`future.get()` throws `CancellationException` because the `Future` transitioned to the cancelled state. This exception is not proof that cleanup has already finished at the exact instant `get()` throws. In the example, `ExecutorService.close()` is called upon exiting `try-with-resources`; it performs an orderly shutdown and waits for running tasks to finish. Because the task responds to interruption, it can terminate and release resources.

`doOneUnitOfWork()` and `releaseResources()` represent application logic. In real code, cleanup should live in `finally` or use `try-with-resources` for resources supporting `AutoCloseable`.

## Interruption Is a Cooperative Signal, Not a Kill Command

`Thread.interrupt()` sets the thread's interrupt status or wakes the thread from certain interruptible blocking operations. It does not force the JVM to terminate the thread immediately. Running code must check the signal or call APIs that support interruption in order to respond.

Typical behavior in Java:

- If a thread is sleeping in `Thread.sleep()`, or waiting via `Object.wait()` or `Thread.join()`, an interrupt causes the operation to throw `InterruptedException` and clears the interrupt status.
- If a thread is not inside a blocking operation with that exception behavior, the interrupt status is normally set to `true`.
- Other interruptible APIs follow their own rules. For example, operations on an interruptible channel may close the channel and throw `ClosedByInterruptException`.
- Computational code or a library that neither checks nor responds to interruption may keep running.

Therefore, `cancel(true)` can be very effective for tasks using `sleep`, `wait`, `join`, interruptible APIs, or loops checking the flag. It does not guarantee immediately stopping a native call, a library that ignores interrupts, or an infinite CPU loop that never checks status.

## Checking the Interrupt Status Correctly

Java provides two common inspection methods:

- `Thread.currentThread().isInterrupted()` reads the current thread's interrupt status without clearing the flag.
- `Thread.interrupted()` is a static method that reads the current thread's interrupt status and clears the flag at the same time.

In a task-processing loop, `isInterrupted()` is usually better when you only need to check whether to stop:

```java
while (!Thread.currentThread().isInterrupted()) {
    processNextChunk();
}
```

Do not call `Thread.interrupted()` just to inspect status if the program needs to preserve the signal for outer layers. Because it clears the flag, calling it can prevent subsequent code from seeing the cancellation request.

If a blocking operation throws `InterruptedException`, the interrupt flag has typically been cleared. If the current method can propagate `InterruptedException`, declare `throws InterruptedException` and let the caller decide. If it cannot propagate the exception, you normally need to restore the status and then exit or transition to a cancellation path:

```java
try {
    Thread.sleep(1_000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

Do not catch `InterruptedException`, ignore it, and continue as if no cancellation was requested. Doing so loses the signal and can prevent `Future.cancel(true)` from achieving its purpose.

## CPU-Bound Tasks Must Check the Signal Themselves

A computation loop that never calls blocking APIs will not receive `InterruptedException`. It must proactively check the interrupt status at safe points:

```java
static void calculate() {
    while (!Thread.currentThread().isInterrupted()) {
        calculateOneBatch();
    }
}
```

`calculateOneBatch()` should be a bounded chunk of work so the program gets a chance to recheck the flag between batches. If a single batch runs uninterruptibly for several minutes, cancellation can still be delayed for that entire duration.

You do not need to check the interrupt flag on every tiny operation if doing so complicates code or adds unnecessary overhead. Choose checkpoints matching your cancellation latency and data consistency requirements.

## Limits When Tasks Wait on I/O or External Libraries

Not all I/O APIs respond to interruption in the same way. Some blocking APIs support interrupts; certain native calls or third-party libraries may keep blocking the thread until the operation completes or times out. In such cases, `cancel(true)` does not guarantee freeing the thread immediately.

For I/O and external resources, combine multiple mechanisms:

- Configure connect timeouts, read timeouts, or request deadlines.
- Use APIs supporting interruption/cancellation when the library provides them.
- Close task-owned sockets, channels, or resources when cancellation is needed, in accordance with the API contract.
- Use a separate cancellation token or stop flag if business libraries require cooperative cancellation beyond interrupts.
- Design retries and cleanup so partial side effects are not repeated after a task has done part of its work.

Interrupts do not automatically close every resource, roll back transactions, or cancel a request already sent to a remote system. The application must explicitly define the effects of stopping mid-flight.

Interrupts also do not automatically cancel child threads spawned by the task itself. If a task launches additional asynchronous work or sends requests to remote services, the application must manage and propagate cancellation to that work via the appropriate APIs.

## Cancelling a Future Differs from Interrupting a Thread Waiting on Future.get()

There are two distinct threads and two distinct states in this scenario:

1. Thread A submits a task and receives a `Future`.
2. Thread A calls `future.get()` to wait for the result.
3. Thread B is executing the task.

If Thread A is interrupted while `get()` is waiting, `get()` throws `InterruptedException`. This only indicates that the waiting thread was interrupted; it does not automatically call `future.cancel()` and does not mean Thread B has stopped.

To cancel the task, you must call `future.cancel(true)` or an equivalent task-cancellation mechanism. Example of handling interruption on the calling thread:

```java
try {
    return future.get();
} catch (InterruptedException e) {
    future.cancel(true); // Actively request task cancellation.
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Waiting thread was interrupted", e);
}
```

The example chooses a policy of cancelling the task when the waiting thread is interrupted. An application can choose a different policy, but it must be explicit in code. Restoring the interrupt status ensures higher-level callers still know the thread was interrupted.

Besides `InterruptedException`, `Future.get()` can throw `ExecutionException` if the task fails with an error, or `CancellationException` if the `Future` was cancelled. These three cases mean different things and should not be collapsed into a single generic failure without distinguishing them.

## cancel(false) May Let the Task Keep Running

`cancel(false)` does not send an interrupt to the thread executing the task. If the task has not started yet, the `Future` can be cancelled before the executor runs it. If the task has already started, the `Future` transitions to the cancelled state, yet running code may continue until it finishes on its own.

This implies:

- `future.isCancelled()` can be `true` while the task is still performing side effects.
- `future.get()` will throw `CancellationException` instead of returning the task's final result.
- The executor must still wait for the task to actually finish before completing an orderly shutdown.

Only choose `cancel(false)` when you do not need to interrupt a running task and accept that the work may proceed. If the goal is to ask a running task to stop early, `cancel(true)` is usually more appropriate, provided the task is designed to respond to interruption.

## Executor Shutdown Does Not Forcibly Terminate Tasks

`ExecutorService` has two primary shutdown operations:

| Method | Behavior |
| --- | --- |
| `shutdown()` | Stops accepting new tasks; lets submitted tasks continue to completion |
| `shutdownNow()` | Attempts to stop running tasks by interrupting their executing threads and returns a list of tasks that have not started; does not guarantee running tasks will terminate |

`shutdownNow()` likewise relies on tasks responding to interruption. If a task ignores interrupts, the executor may not terminate immediately. When you need to wait for executor termination, use `awaitTermination()` with an appropriate timeout and handle timeout expiration.

In Java 21, `ExecutorService` supports `AutoCloseable`, allowing `try-with-resources`. When closed, the executor performs an orderly shutdown and waits for submitted tasks to finish. If a task ignores interruption or never finishes, closing the executor can still wait for a long time. `try-with-resources` manages the executor lifecycle; it does not turn cancellation into a kill switch.

## Applying with Virtual Threads

Virtual threads follow the same interruption model. If a `Future` represents a task running on a virtual thread, `cancel(true)` requests interrupting that virtual thread. For JDK-supported blocking operations, the virtual thread can typically be awakened and unmounted from its carrier; task code must still handle the exception, stop work, and clean up.

Example using an executor that creates a virtual thread per task:

```java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> future = executor.submit(() -> {
        try {
            callRemoteService();
            return "done";
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return "cancelled";
        }
    });

    // When the result is no longer needed:
    future.cancel(true);
}
```

`callRemoteService()` here represents an API capable of throwing `InterruptedException`; real applications should use an appropriate client and timeouts. Running on a virtual thread does not alter the cooperative nature of interruption and does not automatically make every I/O library cancellable.
In this example, `return "cancelled"` is merely the exit path of the task code; once `cancel(true)` succeeds, the caller still receives `CancellationException` from the `Future` rather than reading that string.

## Workflow for Designing Reliable Cancellation

1. **Keep the task's Future.** Use this handle to retrieve results, inspect state, and request cancellation.
2. **Choose the interrupt policy.** Use `cancel(true)` when you want to ask a running task to respond; only use `cancel(false)` when you accept that the task may continue.
3. **Design cooperative tasks.** Check `isInterrupted()` in CPU-bound loops and use blocking APIs that support interruption or timeouts.
4. **Never swallow InterruptedException.** Propagate the exception if possible; otherwise, restore the interrupt status and exit or follow an explicit cancellation path.
5. **Release resources.** Place cleanup in `finally` or `try-with-resources`; define how partially completed side effects are handled.
6. **Distinguish Future status from actual termination.** `isCancelled()` and `isDone()` do not replace waiting for the task/executor to complete cleanup.
7. **Manage executor bounds.** Choose `shutdown()` or `shutdownNow()` according to policy and use `awaitTermination()` when you need to confirm the executor terminated.
8. **Test cancellation scenarios.** Verify unstarted, blocking, computing, I/O, and cleanup states; confirm response time alongside resource state.

`Future.cancel()` changes the state of the `Future` and, with `cancel(true)`, sends an interrupt signal to the thread executing a running task. Whether the task actually stops depends on the cooperativeness of its code and the APIs it invokes. Good cancellation design requires checkpoints, timeouts, interrupt handling, and explicit cleanup rather than relying on threads terminating instantly.
