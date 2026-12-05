# cancel, isCancelled, and isDone

## 1. What Does Cancelling a Future Mean?

Java 5 introduced `Callable<V>` and `Future<V>` to represent work whose result will appear in the future. In modern Java, APIs such as `ExecutorService.submit(...)`, `ScheduledExecutorService`, and many concurrency libraries still use this contract.

When the result of a piece of work is no longer needed, the caller can call `Future.cancel(boolean mayInterruptIfRunning)`. Afterward, the two methods `isCancelled()` and `isDone()` help observe the status of the Future.

The most important point: **cancelling a Future does not mean the running computation has definitely stopped**. Future describes the completion/cancellation state of the task per the API contract; whether the task code actually stops executing depends on timing of cancellation, the interrupt flag, and how the task cooperates with interrupts.

After this lesson, you can:

- Distinguish normal completion, completion with exception, and cancelled state.
- Explain the outcome of `cancel(false)` and `cancel(true)`.
- Use `isCancelled()` and `isDone()` for their intended purposes.
- Handle `CancellationException` when calling `get()`.
- Design tasks capable of responding to interrupts and cleaning up resources.
- Avoid assuming that cancelling a Future rolls back business operations, immediately removes the task from the queue, or terminates the thread instantly.

## 2. Lifecycle and States of a Future

A Future is typically obtained from `ExecutorService.submit(...)`. It represents the result of a task that may not have started, may be running, may have completed, or may have been cancelled.

| State | `isDone()` | `isCancelled()` | Result of `get()` |
| --- | --- | --- | --- |
| Incomplete (waiting or running) | `false` | `false` | Waits until a result or terminal state is reached |
| Completed normally | `true` | `false` | Returns the result |
| Completed due to exception | `true` | `false` | Throws `ExecutionException` |
| Successfully cancelled | `true` | `true` | Throws `CancellationException` |

The two methods do not replace each other:

- `isDone()` returns `true` if the task completed in any way: normally, via exception, or via cancellation.
- `isCancelled()` returns `true` only if the task was cancelled before completing.

Therefore, `isDone() == true` **does not mean** the task ran successfully. If the result is needed, call `get()` and handle the corresponding exceptions.

## 3. cancel(boolean mayInterruptIfRunning)

The `cancel(...)` method requests cancelling the task. The parameter determines whether the implementation may request interrupting the executing thread if the task has already started:

- `cancel(false)`: does not request interrupting the running thread. If the task has not started, the Future can still be cancelled to prevent it from running; if already running, the computation may continue.
- `cancel(true)`: if the task is running and the implementation knows the executing thread, requests interrupting that thread. The task must respond to the interrupt to stop early.

Return value:

- `true` if the cancellation request was accepted and the Future transitioned to the cancelled state.
- `false` if the task could not be cancelled, typically because it already completed or was already cancelled earlier.

Do not interpret `true` as "task code has completely stopped". This value indicates that **the Future has been cancelled under the contract**, while the worker may still be executing if it does not respond to interrupts or if `cancel(false)` was called when the task was already running.

### 3.1. Cancelling Before the Task Starts

If the task is still waiting in the executor queue, cancelling the Future usually prevents the computation from starting:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class CancelQueuedTaskDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<?> first = executor.submit(() -> {
                try {
                    Thread.sleep(2_000);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });

            Future<Integer> queued = executor.submit(() -> 42);
            boolean cancelled = queued.cancel(false);

            System.out.println(cancelled);
            System.out.println(queued.isCancelled());
            System.out.println(queued.isDone());
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

The example uses a single-worker executor to illustrate that the second task may be waiting behind the first task. However, whether the worker has started the first task yet still depends on scheduling; for the second task, `cancel(false)` may race with the moment the worker pulls it off the queue. If a specific state must be proved in tests, synchronize with latches instead of relying on timing.

Once a Future is successfully cancelled, calling `get()` on it throws `CancellationException` instead of returning a value.

### 3.2. Cancelling While the Task Is Running with cancel(false)

If the task is already running, `cancel(false)` does not request an interrupt. The Future may transition to the cancelled state and `get()` will no longer return a result, but the already-started code may keep running until it finishes on its own.

Example with latches to clearly see the two independent states:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class CancelWithoutInterruptDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch allowFinish = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);
        AtomicBoolean workFinished = new AtomicBoolean();

        try {
            Future<?> future = executor.submit(() -> {
                started.countDown();
                try {
                    allowFinish.await();
                    workFinished.set(true);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                } finally {
                    finished.countDown();
                }
            });

            started.await();
            boolean accepted = future.cancel(false);

            System.out.println(accepted);
            System.out.println(future.isDone());
            System.out.println(future.isCancelled());

            allowFinish.countDown();
            finished.await();
            System.out.println(workFinished.get());
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Calling `cancel(false)` does not interrupt the worker. Therefore, the task can continue after the Future already reports `isDone() == true` and `isCancelled() == true`. The `finished` latch confirms that the actual computation reached the `finally` block.

This illustrates the difference between **Future state** and **execution lifecycle of the code inside the task**.

### 3.3. Cancelling While the Task Is Running with cancel(true)

With `cancel(true)`, the implementation is requested to interrupt the executing thread if the task is running. If the task is waiting in an interruptible API such as `Thread.sleep()` or `CountDownLatch.await()`, it usually receives `InterruptedException`.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class CancelWithInterruptDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch interrupted = new CountDownLatch(1);

        try {
            Future<?> future = executor.submit(() -> {
                started.countDown();
                try {
                    new CountDownLatch(1).await();
                } catch (InterruptedException ex) {
                    interrupted.countDown();
                    Thread.currentThread().interrupt();
                }
            });

            started.await();
            boolean accepted = future.cancel(true);

            System.out.println(accepted);
            System.out.println(future.isCancelled());
            System.out.println(future.isDone());
            System.out.println(interrupted.await(2, TimeUnit.SECONDS));
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Here, the task is waiting in `await()`, so the interrupt causes the waiting operation to throw an exception. The task records the signal, restores the interrupt flag, and finishes. In a real application, handling inside `catch` can clean up resources before exiting.

Not every task stops upon receiving an interrupt. A CPU-bound loop must check the interrupt flag itself; an I/O or native call may have its own cancellation contract. `cancel(true)` only sends a request according to the implementation's capability, without forcibly terminating code.

## 4. isCancelled() and isDone() Answer Two Different Questions

Suppose:

```java
Future<Integer> success = executor.submit(() -> 10);
Future<Integer> failure = executor.submit(() -> {
    throw new IllegalStateException("invalid input");
});
Future<Integer> cancelled = executor.submit(() -> 20);
cancelled.cancel(false);
```

After each task reaches its terminal state:

| Future | `isDone()` | `isCancelled()` | How to read the result |
| --- | --- | --- | --- |
| `success` | `true` | `false` | `get()` returns `10` |
| `failure` | `true` | `false` | `get()` throws `ExecutionException` |
| `cancelled` | `true` | `true` | `get()` throws `CancellationException` |

Do not just check `isDone()` and assume the result succeeded. To know the real outcome, use `get()`; if only classifying status is needed, combine `isCancelled()` with `isDone()`.

### 4.1. Avoid Checking Then Acting Based on Mutable State

The following snippet does not form an atomic operation:

```java
if (!future.isDone()) {
    future.cancel(true);
}
```

Between calling `isDone()` and `cancel(true)`, the task may complete. In that case, `cancel(true)` may return `false`. This pattern is not wrong if the caller accepts the race and checks the return value; however, do not assume the condition just checked still holds in the next step.

Usually you can call `cancel(true)` directly if the goal is to request cancellation, and then check the boolean return value.

## 5. Reading the Result After a Future Is Cancelled

Under the `Future.get()` contract:

- Future completes normally: returns the result.
- Future completes because computation throws an exception: throws `ExecutionException`.
- Future was cancelled: throws `CancellationException`.
- Thread calling `get()` is interrupted while waiting: throws `InterruptedException`.

Example:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;

static void printResult(Future<String> future) {
    try {
        System.out.println(future.get());
    } catch (CancellationException ex) {
        System.out.println("Tác vụ đã bị hủy");
    } catch (ExecutionException ex) {
        System.err.println("Tác vụ thất bại: " + ex.getCause());
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        System.err.println("Luồng nhận kết quả bị interrupt");
    }
}
```

This is an illustrative method that can be placed inside a class. If the thread is interrupted while waiting, restoring the interrupt flag lets upper calling layers still notice the signal; in some APIs, `throws InterruptedException` can be declared to propagate the exception instead of handling it locally.

Do not call `get()` unboundedly just to confirm a Future was cancelled. If `isCancelled()` is already known to be `true`, `get()` will throw `CancellationException`. If the Future has not finished, `get()` may block; use `get(timeout, unit)` if wait time must be limited.

## 6. Tasks Must Cooperate with Interruption

Interrupt is a signal requesting a stop, not a command to kill a thread. Tasks should have interrupt check points or use waiting APIs that respond to interrupts.

### 6.1. CPU-Bound Loops

```java
import java.util.concurrent.Callable;

public class CooperativeCallable implements Callable<Long> {
    @Override
    public Long call() {
        long total = 0;

        for (long i = 0; i < Long.MAX_VALUE; i++) {
            if (Thread.currentThread().isInterrupted()) {
                return total;
            }
            total += i;
        }

        return total;
    }
}
```

The task checks the interrupt flag periodically and exits on its own. The return value here is just a partial result for illustration; real business logic must clearly decide whether cancellation means returning a partial result, throwing an exception, or saving a checkpoint.

### 6.2. Tasks Waiting with Interruptible APIs

```java
Callable<Void> task = () -> {
    try {
        while (true) {
            performOneStep();
            Thread.sleep(100);
        }
    } catch (InterruptedException ex) {
        closeResources();
        Thread.currentThread().interrupt();
        return null;
    }
};
```

If unable to propagate the exception upward, the task restores the interrupt flag after handling and exits. If the method can declare `throws InterruptedException`, propagating the exception is usually better so the caller can decide.

### 6.3. Do Not Swallow Interrupts

Avoid:

```java
try {
    blockingCall();
} catch (InterruptedException ignored) {
    // Tiếp tục vòng lặp vô hạn mà không ghi nhận interrupt
}
```

If the signal is ignored, `cancel(true)` may transition the Future to the cancelled state while the computation keeps using CPU, holding resources, or mutating data. This is especially dangerous if the application believes cancelling the Future completely released resources.

## 7. Cancelling a Future Does Not Equal Business Rollback

Cancelling a computation does not automatically undo side effects that already occurred:

- An HTTP request may already have been sent to the server.
- A transaction may already have committed in the database.
- A file may already have been partially written.
- A message may already have been sent to another system.
- A task may already have updated shared state before receiving the interrupt.

For example, if a task executes:

```java
chargeCreditCard();
writeAuditRecord();
sendConfirmation();
```

then cancelling between steps does not automatically reverse completed steps. To achieve safe business semantics, design transactions, idempotency keys, compensation actions, checkpoints, or a dedicated cancellation protocol.

`Future.cancel(...)` manages the computation in the Java API; it is not a transaction manager.

## 8. Cancelled Futures and Tasks Still in the Executor Queue

When a Future is created by `ExecutorService.submit(...)`, the executor usually uses a wrapper implementing `RunnableFuture` such as `FutureTask`. If the caller cancels the Future while the task is still waiting:

- The Future can transition to the cancelled state.
- The task will not execute its computation if cancellation wins before starting.
- The enqueued wrapper does not necessarily vanish immediately from the internal queue of every executor.
- The executor may dequeue the cancelled wrapper later and skip the computation.

With `ThreadPoolExecutor`, there are queue management mechanisms such as `remove(Runnable)` and `purge()` to remove some cancelled Future tasks from the queue. Only use these when queue capacity management is genuinely needed and the executor type is known; do not assume every `ExecutorService` has remove/purge APIs.

If the application submits a large volume of long-lived tasks, design queue bounds, backpressure, and explicit cancellation policies. Cancelling a Future is not a guarantee that all resources associated with the wrapper are immediately reclaimed.

## 9. Important Difference with CompletableFuture

`CompletableFuture<T>` was added in Java 8 and implements `Future<T>`, so it has `cancel`, `isCancelled`, and `isDone`. However, do not infer that every `Future` implementation handles interrupts like `FutureTask`.

For `CompletableFuture`, the `mayInterruptIfRunning` parameter of `cancel(boolean)` **has no effect on controlling interrupts** in this implementation, because interrupts are not used to control its processing. Cancelling a `CompletableFuture` completes it exceptionally with `CancellationException`; it does not automatically stop an arbitrary task running on another executor.

If an actual computation run by an executor needs to be cancelled, retain and cancel the `Future` representing that computation or design a dedicated cancellation mechanism (e.g., flag, token, or interrupt) that the task actively checks. Do not merely cancel a future representing a combined result and assume all upstream tasks stopped.

## 10. Comprehensive Example: Managing Future Lifecycle

The following program illustrates a running task capable of responding to interrupts, the caller observing Future status, and waiting for the executor to terminate:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class FutureCancellationLifecycleDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);

        try {
            Future<String> future = executor.submit(() -> {
                started.countDown();
                try {
                    while (true) {
                        Thread.sleep(100);
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    return "stopped cooperatively";
                }
            });

            started.await();
            boolean accepted = future.cancel(true);

            System.out.println("cancel accepted: " + accepted);
            System.out.println("isCancelled: " + future.isCancelled());
            System.out.println("isDone: " + future.isDone());

            try {
                System.out.println(future.get());
            } catch (java.util.concurrent.CancellationException ex) {
                System.out.println("get(): cancelled");
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                executor.awaitTermination(2, TimeUnit.SECONDS);
            }
        }
    }
}
```

The task is waiting in `Thread.sleep`, so `cancel(true)` sends an interrupt and transitions the Future to cancelled if the request wins the race against completion. The Future does not return the Callable's internal result string via `get()` after being cancelled; `get()` throws `CancellationException`.

## 11. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| `cancel(true)` definitely kills the thread immediately | It requests an interrupt if the implementation knows the thread; the task must cooperate |
| `cancel(false)` cannot cancel a running task | The Future can be marked cancelled without interrupting; computation may still continue |
| `isDone()` means the task ran successfully | It is also true when the task failed or was cancelled |
| `isCancelled()` true means all side effects rolled back | It only reflects the Future's cancelled status |
| `cancel()` true means the computation completely stopped | It indicates the cancellation request was accepted, not proof that code stopped |
| Cancelling a Future always removes the wrapper from the executor queue | Queue cleanup depends on the executor; cancelled wrappers may still remain in the queue |
| `get()` always returns null after cancellation | `get()` throws `CancellationException` |
| `CompletableFuture.cancel(true)` always interrupts the executing thread | The interrupt parameter does not control computation in the CompletableFuture implementation |
| Checking `isDone()` before cancelling eliminates races | State can change between the two calls; check the boolean returned by cancel |
| Catching `InterruptedException` and continuing normally is safe | Swallowing interrupts can prevent tasks from stopping when cancellation is requested |

## 12. Rules for Applying in Modern Java

- Use `cancel(false)` when you only need to cancel the Future and do not want to request interrupting a running task; remember the computation may still continue.
- Use `cancel(true)` when you want to request a running task to respond to an interrupt and the task code is designed cooperatively.
- Use `isCancelled()` to distinguish cancellation status; use `isDone()` to know whether the Future terminated in any way.
- Use `get()` to retrieve results and handle `CancellationException`, `ExecutionException`, `InterruptedException`.
- Do not rely on cancellation to roll back transactions, close all resources, or remove tasks from every queue.
- If using `CompletableFuture`, read the cancellation contract of the implementation accurately; do not assume `mayInterruptIfRunning` controls threads.

## References

- [Java SE 25 API – Future.cancel(boolean)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html#cancel(boolean)) — cancellation request contract and interrupt parameter.
- [Java SE 25 API – Future.isCancelled() and Future.isDone()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html) — meaning of Future states.
- [Java SE 25 API – Future.get()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html#get()) — results and exceptions when retrieving results.
- [Java SE 25 API – FutureTask](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/FutureTask.html) — Future/RunnableFuture implementation supporting cancellation.
- [Java SE 25 API – CompletableFuture.cancel(boolean)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html#cancel(boolean)) — specific cancellation semantics of CompletableFuture.
- [Java SE 25 API – Thread.interrupt()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html#interrupt()) — interrupt signal and interruptible operations.
