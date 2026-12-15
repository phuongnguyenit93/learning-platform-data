# Distinguishing Timeout from Stopping Background Work in Java

## 1. Two Distinct Concepts

In asynchronous processing, timeout and stopping background work (cancellation) often appear together, yet they are not the same action.

- **Timeout** limits how long to wait for a result. When time expires, the caller may receive a TimeoutException or a fallback value.
- **Cancellation** sends a request to cancel pending or running work. Work actually stops only if the execution mechanism supports cancellation and the task responds to that request.

For example, an HTTP request may time out after two seconds. That only indicates that the application does not want to wait any longer. The task sending the request, reading data, or computing in the background may still continue if there is no corresponding cancellation mechanism.

It is necessary to distinguish three states:

1. The caller stops waiting for the result.
2. The Future is marked completed due to timeout or cancellation.
3. The actual work in the thread or external resource has stopped.

These three states can occur at different times. A completed Future does not prove that all associated background work has ended.

## 2. Timeout When Calling get(timeout, unit)

Future.get(timeout, unit) waits at most the specified duration to obtain the result:

~~~java
try {
    String value = future.get(2, TimeUnit.SECONDS);
    System.out.println(value);
} catch (TimeoutException e) {
    System.out.println("The wait timed out");
}
~~~

If the deadline expires before the Future completes, get(timeout, unit) throws TimeoutException to the calling thread. The wait operation itself ends, but the Future can still continue running and complete later.

This is useful when you only want to bound the wait time of one specific thread. If multiple callers wait on the same Future, each can choose its own wait timeout.

Do not interpret TimeoutException from get(timeout, unit) as a command cancelling the work. If you need to stop the task, you must send a separate cancellation request via Future.cancel or an application-managed cancellation signal.

With CompletableFuture, get(timeout, unit) also only bounds the caller's wait. It does not itself complete the CompletableFuture with TimeoutException and does not stop the running computation.

## 3. orTimeout: Completing CompletableFuture with TimeoutException

CompletableFuture.orTimeout(timeout, unit) was added in Java 9. If the Future has not completed when time expires, it is completed exceptionally with TimeoutException:

~~~java
CompletableFuture<String> result = CompletableFuture.supplyAsync(
    () -> callRemoteService()
);

result.orTimeout(2, TimeUnit.SECONDS);
~~~

An important point: orTimeout returns that same CompletableFuture and mutates its completion state. When a timeout occurs, consumers waiting on the Future receive a timeout error.

~~~java
result.orTimeout(2, TimeUnit.SECONDS)
    .whenComplete((value, error) -> {
        if (error instanceof TimeoutException) {
            System.out.println("Request timed out");
        }
    });
~~~

orTimeout manages the completion deadline of the CompletableFuture. It does not itself know how to stop threads, close sockets, cancel database queries, or interrupt a task running outside the Future.

If the work was launched via supplyAsync, the supplier may continue executing after the CompletableFuture has timed out. Any result the supplier later tries to complete with cannot replace the timeout state already recorded.

## 4. completeOnTimeout: Returning a Fallback Value

completeOnTimeout(value, timeout, unit) has also been available since Java 9. If the CompletableFuture has not completed on time, it is completed normally with the fallback value:

~~~java
CompletableFuture<String> result = CompletableFuture.supplyAsync(
    () -> loadDisplayName()
);

result.completeOnTimeout("Guest", 2, TimeUnit.SECONDS);
~~~

Key differences:

| API | Future state on expiration |
|---|---|
| get(timeout, unit) | Only the get call throws TimeoutException; the Future is unchanged |
| orTimeout(timeout, unit) | Future completes exceptionally with TimeoutException |
| completeOnTimeout(value, timeout, unit) | Future completes normally with the fallback value |

completeOnTimeout is suitable when the application can proceed with a default value, such as a display name, cached data, or fallback content.

However, a fallback value does not mean the background task has been cancelled. If the supplier is still querying or computing, it can keep consuming resources. A separate cancellation mechanism is needed if continuing to run is no longer useful.

## 5. CompletableFuture.cancel Does Not Mean Interrupting the Thread

CompletableFuture.cancel(boolean mayInterruptIfRunning) marks the CompletableFuture as cancelled with CancellationException. By CompletableFuture's design, the mayInterruptIfRunning parameter is not used to control execution and has no effect on interrupting the thread running the supplier.

~~~java
CompletableFuture<String> work = CompletableFuture.supplyAsync(
    () -> longRunningOperation()
);

boolean cancelled = work.cancel(true);
~~~

The command above transitions the Future to the cancelled state if cancellation succeeds. It does not guarantee that the thread executing longRunningOperation is interrupted or stopped immediately.

This is an important difference compared to some Futures returned by ExecutorService.submit. Do not infer from the parameter value true that every CompletableFuture will interrupt a background thread.

CompletableFuture cancellation is primarily about changing the completion state and notifying dependent stages. If you need to control the actual work lifecycle, retain a separate execution handle, such as the Future<?> returned by ExecutorService.submit, or use a cooperative cancellation token.

## 6. Future.cancel(true): Sending an Interrupt Request to a Task

ExecutorService.submit returns a Future representing the executed task. For this Future, cancel(true) requests cancelling the task and, if the task is running, attempts to interrupt the thread executing it:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<?> task = executor.submit(() -> {
    performWork();
});

boolean accepted = task.cancel(true);
~~~

cancel(true) is not a command forcing the JVM to kill the thread. It sends an interrupt. The task must respond to interrupts or check its interrupted status to terminate properly.

If the task has not started yet, cancellation can prevent it from running. If the task is running, the thread may receive InterruptedException from interruptible waiting operations such as Thread.sleep, Object.wait, or BlockingQueue.take.

If the task ignores interrupts, stays in an infinite loop, or is performing an I/O operation that does not respond to interrupts, it may keep running after cancel(true). Therefore, design tasks with cancellation checkpoints and appropriate resource cleanup.

## 7. Handling InterruptedException Properly

When a waiting operation throws InterruptedException, the thread's interrupt flag is typically cleared. If you cannot propagate InterruptedException to the caller, restore the interrupt flag before exiting:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

For CPU-bound computation tasks, check the interrupt flag periodically:

~~~java
for (int i = 0; i < limit; i++) {
    if (Thread.currentThread().isInterrupted()) {
        return;
    }

    calculateNextValue(i);
}
~~~

If the task has multiple steps, check for interruption at reasonable boundaries. Do not check so frequently that it degrades performance unnecessarily, nor let a long loop ignore the stop signal for too long.

If you use a separate cancellation flag such as AtomicBoolean, check both that flag and the interrupt status. A cancellation flag is useful when you want to signal stopping without relying entirely on thread interruption.

## 8. Combining Timeout with Actual Cancellation

A common design is to separate the two objects:

- CompletableFuture represents the result observed by the caller.
- Future<?> from ExecutorService.submit represents the actual executing task.

When the result times out, a callback sends a cancellation request to the execution Future:

~~~java
CompletableFuture<String> result = new CompletableFuture<>();

Future<?> task = executor.submit(() -> {
    try {
        String value = performInterruptibleWork();
        result.complete(value);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        result.completeExceptionally(e);
    }
});

result.orTimeout(2, TimeUnit.SECONDS)
    .whenComplete((value, error) -> {
        if (error instanceof TimeoutException) {
            task.cancel(true);
        }
    });
~~~

Here the timeout completes the CompletableFuture exceptionally. The callback then calls cancel(true) on the ExecutorService's Future to request interrupting the executing thread.

If the task does not respond to interruption, it may keep running. If the task completed right before the callback ran, cancel may return false because the task is no longer in a cancellable state. This is a normal race condition; code must handle it according to actual state rather than assuming strict ordering.

Do not simply call result.cancel(true) and assume the task has stopped. If background work needs to stop, hold a handle to the task or provide a dedicated cancellation mechanism.

## 9. Timeout for the Whole Workflow or Per Step?

An asynchronous chain may consist of multiple steps: calling a service, processing data, writing results. You must decide whether the timeout applies to each step or to the entire workflow.

If each step has its own two-second timeout, three sequential steps can consume nearly six seconds. If the business requirement is that the entire workflow must finish within two seconds, a shared deadline is needed.

You can compute the deadline using System.nanoTime(), as it is a monotonic clock suited for measuring elapsed time:

~~~java
long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(2);

long remaining = deadline - System.nanoTime();
if (remaining <= 0) {
    throw new TimeoutException("Deadline exceeded");
}

String value = future.get(remaining, TimeUnit.NANOSECONDS);
~~~

When moving to the next step, recompute remaining from the same deadline. Do not reset the full two seconds for each step if the requirement is to bound total time.

With CompletableFuture, you can apply orTimeout to the composite Future representing the whole chain. However, if the overall timeout triggers, you still need to cancel running background tasks if they are no longer needed.

## 10. Complete Example: Timing Out and Stopping the Worker via Interrupt

The following program creates a worker that waits for a long time. The CompletableFuture representing the result is time-bounded with orTimeout. On timeout, the callback calls Future.cancel(true) to send an interrupt to the worker.

**File CompletableFutureTimeoutDemo.java:**

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public class CompletableFutureTimeoutDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch stopped = new CountDownLatch(1);
        CompletableFuture<String> result = new CompletableFuture<>();
        AtomicBoolean cancelAccepted = new AtomicBoolean();

        Future<?> worker = executor.submit(() -> {
            started.countDown();
            try {
                Thread.sleep(TimeUnit.SECONDS.toMillis(10));
                result.complete("completed");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                result.completeExceptionally(e);
            } finally {
                stopped.countDown();
            }
        });

        try {
            started.await();

            CompletableFuture<String> timed =
                    result.orTimeout(100, TimeUnit.MILLISECONDS);

            timed.whenComplete((value, error) -> {
                if (error instanceof TimeoutException) {
                    cancelAccepted.set(worker.cancel(true));
                }
            });

            boolean timeoutObserved = false;
            try {
                timed.join();
            } catch (CompletionException e) {
                timeoutObserved = e.getCause() instanceof TimeoutException;
            }

            boolean workerStopped = stopped.await(2, TimeUnit.SECONDS);
            executor.shutdown();
            boolean executorStopped =
                    executor.awaitTermination(2, TimeUnit.SECONDS);

            System.out.println("timeout observed: " + timeoutObserved);
            System.out.println("worker cancel accepted: " + cancelAccepted.get());
            System.out.println("worker stopped: " + workerStopped);
            System.out.println("executor terminated: " + executorStopped);
        } finally {
            executor.shutdownNow();
        }
    }
}
~~~

Compile and run with Java 17 or later:

~~~bash
javac --release 17 -Xlint:all CompletableFutureTimeoutDemo.java
java CompletableFutureTimeoutDemo
~~~

Output:

~~~text
timeout observed: true
worker cancel accepted: true
worker stopped: true
executor terminated: true
~~~

The CountDownLatch `started` ensures the worker has begun before the timeout is applied. When the timeout occurs, the callback requests cancelling the execution Future with cancel(true). The sleeping thread receives InterruptedException, restores the interrupt flag, and exits. The finally block decrements the `stopped` latch so the main thread confirms the worker has exited the task.

This example shows that timeout and stopping the worker are two separate steps. orTimeout completes the CompletableFuture; the callback is what sends the interrupt request to the actual task.

## 11. Releasing Resources on Cancellation

Stopping a thread does not automatically guarantee that all external resources are properly released. A task must close the resources it owns:

- Close InputStream, OutputStream, Socket, or JDBC resources using try-with-resources.
- Use the dedicated timeouts of HTTP, JDBC, or network client libraries if the API provides them.
- When cancelling, close resources awaiting I/O if that is what the library requires to wake up the operation.
- Do not share a resource among multiple tasks if one task might close it while another is still using it.

For tasks awaiting I/O, an interrupt does not always mean the I/O operation will stop immediately. Behavior depends on the API type and implementation. Use the cancellation/timeout mechanisms provided by the library and close resources according to that API's contract.

Do not use Thread.stop to forcibly halt work. That can leave objects in an inconsistent state and is not a safe cancellation mechanism.

## 12. Race Conditions and Cases to Handle

Timeout and normal completion can occur almost simultaneously. CompletableFuture accepts only the first completion result:

- If the task completes first, the timeout no longer changes the result.
- If the timeout completes first, a late successful result does not overwrite the timeout state.
- The timeout callback may run concurrently with cleanup or other callbacks.
- cancel(true) may return false if the task has already completed or already been cancelled.

Therefore:

- Use complete() or completeExceptionally() and check the boolean return value if you need to know whether the completion won the race.
- Cleanup should be idempotent: calling it multiple times remains safe.
- Do not assume callbacks run on the caller thread; callbacks depend on the stage and executing executor.
- Do not hold locks for long inside a timeout callback, because the callback may run on a thread servicing Future completion.
- If you need to distinguish timeout from user-initiated cancellation, represent the cause with a distinct state or exception instead of collapsing all cases into a single generic error.

## 13. Common Mistakes

- **Treating timeout as cancellation:** timeout only bounds waiting time or completes the Future. Send a separate cancellation request if the worker needs to stop.
- **Assuming orTimeout automatically interrupts the supplier:** orTimeout only completes the CompletableFuture with TimeoutException. Background work may continue.
- **Assuming completeOnTimeout stops the computation:** the fallback value only completes the Future; the supplier may keep running.
- **Using CompletableFuture.cancel(true) to interrupt a thread:** the mayInterruptIfRunning parameter does not control threads in CompletableFuture. Keep the Future from ExecutorService if you need to request an interrupt.
- **Ignoring InterruptedException:** terminate the task or propagate the error; if caught and not rethrown, restore the interrupt flag when appropriate.
- **Not checking interrupts in CPU-bound loops:** the task may fail to respond to cancellation.
- **Not closing resources:** the worker may stop, yet sockets, streams, or connections remain held if cleanup is missing.
- **Resetting the timeout at each stage:** total workflow duration can exceed the business deadline. Use one shared deadline when bounding total time.
- **Assuming cancel(true) always stops immediately:** it is an interrupt request, not a guarantee of forcibly halting the thread.
- **Not testing race conditions:** test both the task completing before timeout, timeout before result, and cancellation while running.

## 14. Choosing the Right API for Your Need

| Goal | Suitable API |
|---|---|
| Bound only the caller's wait time | Future.get(timeout, unit) |
| Complete CompletableFuture with TimeoutException | CompletableFuture.orTimeout |
| Return a fallback value on expiration | CompletableFuture.completeOnTimeout |
| Mark CompletableFuture as cancelled | CompletableFuture.cancel |
| Request interrupting an ExecutorService task | Future.cancel(true) |
| Check whether a thread received an interrupt | Thread.currentThread().isInterrupted() |
| Wait for an asynchronous result | thenApply, thenAccept, whenComplete |
| Wait for a worker to stop within a time limit | CountDownLatch.await or ExecutorService.awaitTermination |
| Bound total time across multiple steps | Deadline based on System.nanoTime() |

## 15. Takeaways

Timeout and cancellation solve two different problems. get(timeout, unit) only bounds the caller's wait time. orTimeout and completeOnTimeout complete the CompletableFuture according to a deadline policy, but do not automatically stop the supplier or background task. CompletableFuture.cancel(true) also does not send an interrupt to control the computation. If you need to stop actual work, retain the Future from ExecutorService and call cancel(true), while designing tasks to respond to interruption, check cancellation signals, and release resources. Always test races among timeout, completion, and cancellation.