# Queued vs. Running Tasks During Executor Shutdown

## 1. Stopping an Executor Does Not Mean Stopping Every Task Immediately

In Java, `ExecutorService` manages accepting and executing asynchronous tasks. When an application needs to shut down, at least three groups must be distinguished: completed tasks, running tasks, and submitted tasks still sitting in the queue. The two methods `shutdown()` and `shutdownNow()` have different contracts for these groups.

This knowledge comes from the concurrency API introduced in Java 5 and still applies in modern Java. A proper executor shutdown sequence must decide whether waiting work is allowed to finish, whether running tasks are asked to stop early, and how long to wait before the application exits.

After this lesson, you can:

- Distinguish `shutdown()`, `shutdownNow()`, and `awaitTermination()`.
- Determine what happens to running tasks and unstarted tasks.
- Understand why interruption is a cooperative signal, not a forced thread-kill command.
- Handle the list of unstarted tasks returned by `shutdownNow()`.
- Avoid leaving the `Future` of a task removed from the queue in an incomplete state.
- Write a bounded graceful-shutdown procedure with fallback to emergency stopping.

## 2. Lifecycle of ExecutorService

`ExecutorService` has two main groups of actions: submitting tasks and managing lifecycle. Once shutdown begins, the executor stops accepting new work. However, how already-submitted work is handled depends on which shutdown method is called.

| State/Concept | Meaning |
| --- | --- |
| Active | Executor accepts new tasks and executes accepted tasks |
| `shutdown()` called | Stops accepting new tasks; previously submitted tasks continue to be executed |
| `shutdownNow()` called | Attempts to interrupt running tasks, stops processing waiting tasks, and returns the list of unstarted tasks |
| Terminated | Executor has no running or waiting tasks left; `isTerminated()` returns `true` |

Inspection methods:

- `isShutdown()` returns `true` after the executor begins shutting down, even while some tasks are still running.
- `isTerminated()` returns `true` only once shutdown has completed and no tasks remain executing.
- `awaitTermination(timeout, unit)` waits for the executor to terminate within a deadline; returns `true` if terminated, `false` if the deadline expired before termination. The method can throw `InterruptedException`.

`shutdown()` and `shutdownNow()` are **not** waiting methods. If you need to know tasks have finished before the application leaves its shutdown phase, use `awaitTermination()` or wait on individual `Future`s per an appropriate contract.

## 3. shutdown(): Stop Accepting New Work, Complete Accepted Work

`shutdown()` starts an **orderly shutdown**:

1. The executor stops accepting new tasks.
2. Previously submitted tasks, including tasks still in the queue, are still executed.
3. Running tasks are allowed to continue until completion.
4. The executor transitions to the terminated state only after all accepted work finishes.

Example:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class OrderlyShutdownDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        executor.execute(() -> System.out.println("task A"));
        executor.execute(() -> System.out.println("task B"));
        executor.execute(() -> System.out.println("task C"));

        executor.shutdown();

        // Các task A, B, C đã được nhận vẫn được xử lý.
        // Task gửi sau shutdown sẽ bị từ chối.
        System.out.println(executor.isShutdown()); // true
    }
}
```

The print order of the three tasks is not guaranteed to match submission order because the pool has two workers. What is guaranteed is that tasks accepted by the executor before shutdown still get a chance to run and finish under the orderly shutdown contract.

Submitting more tasks after shutdown typically results in `RejectedExecutionException` under the default rejection policy. With `ThreadPoolExecutor`, applications can configure a `RejectedExecutionHandler`; therefore, you must understand the pool's actual rejection policy.

### 3.1. Running Tasks Are Not Interrupted by shutdown()

`shutdown()` does not ask currently executing workers to stop immediately. If a task runs for a long time, the executor can remain in the shutdown state for a considerable duration:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

executor.execute(() -> {
    try {
        Thread.sleep(2_000);
        System.out.println("Task completed");
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
});

executor.shutdown(); // Không tự interrupt tác vụ đang chạy
```

These are illustrative statements inside a method. `shutdown()` allows the task to complete along its normal execution path. If the task is interrupted by another source, it still needs to handle interruption according to its own contract.

## 4. shutdownNow(): Requesting Early Stop and Reclaiming Waiting Tasks

`shutdownNow()` attempts to stop the executor faster:

1. Stops accepting new tasks.
2. Attempts to stop currently executing tasks, typically by interrupting worker threads.
3. Stops processing tasks waiting in the queue.
4. Returns a `List<Runnable>` containing tasks that **had not started executing** when drained from the queue.

Example:

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ImmediateShutdownDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        executor.execute(() -> {
            try {
                Thread.sleep(10_000);
            } catch (InterruptedException ex) {
                System.out.println("Running task received interrupt");
                Thread.currentThread().interrupt();
            }
        });

        executor.execute(() -> System.out.println("queued task A"));
        executor.execute(() -> System.out.println("queued task B"));

        List<Runnable> neverStarted = executor.shutdownNow();
        System.out.println("Tasks returned: " + neverStarted.size());
    }
}
```

The pool has one worker, so when `shutdownNow()` is called, one task may be running while the remaining tasks may still be waiting. The running task receives an interrupt request; tasks that have not started and are removed from the queue are returned in the list. Due to concurrent scheduling, examples should not assume an exact number of returned tasks on every run.

**The return value is not a list of tasks successfully cancelled.** It is a list of unstarted tasks that the executor will not continue processing. The application can log them, pass them to another executor, or mark them as unexecuted in business terms.

### 4.1. shutdownNow() Does Not Wait for Workers to Terminate

Having "Now" in the method name does not mean all workers have stopped the moment the method returns. `shutdownNow()` only performs a stop effort and returns the waiting list. Running tasks may still continue if they do not respond to interruption.

To wait for termination after a stop request, follow up with:

```java
executor.shutdownNow();
boolean terminated = executor.awaitTermination(
        5, java.util.concurrent.TimeUnit.SECONDS);
if (!terminated) {
    System.err.println("Executor vẫn chưa kết thúc");
}
```

`awaitTermination()` does not send interrupts itself. It only waits for termination status within the given duration.

## 5. Comparison Table: Running vs. Unstarted Tasks

| State When Called | `shutdown()` | `shutdownNow()` |
| --- | --- | --- |
| Completed tasks | Keeps completed results intact | Keeps completed results intact |
| Running tasks | Allowed to continue until completion | Worker is asked to interrupt; task may stop or continue depending on interrupt handling |
| Submitted tasks still in queue | Continue to be executed | Reclaimed from queue if not started; appear in returned list |
| Tasks submitted after shutdown begins | Rejected per executor policy | Rejected per executor policy |
| Waiting for entire executor to finish | Use `awaitTermination()` | Also use `awaitTermination()` after stop request |

There is a race boundary: a worker may pull a task from the queue and begin running it right as another thread calls `shutdownNow()`. In that case the task may be treated as running and receive an interrupt instead of appearing in the returned list. Business logic must not rely on an exact scheduling race.

## 6. Interruption Is a Cooperative Signal

Java does not provide a safe way to forcibly kill an arbitrary running thread. `shutdownNow()` typically uses `Thread.interrupt()` to ask workers to stop. Interruption does not terminate a task by itself; task code must respond to that signal.

Several waiting APIs can throw `InterruptedException`, for example:

- `Thread.sleep(...)`, `Object.wait(...)`, `Thread.join(...)`.
- `BlockingQueue.take()` and similar waiting operations.
- `Lock.lockInterruptibly()` and some other synchronization APIs.

When an interrupt occurs during these operations, the exception is usually thrown and the thread's interrupt status is cleared. The task must decide whether to stop, propagate the exception, or restore the interrupt status if the exception cannot be propagated.

### 6.1. Tasks Responding Properly to Interrupts

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class InterruptibleTaskDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        executor.execute(() -> {
            try {
                while (!Thread.currentThread().isInterrupted()) {
                    doOneUnitOfWork();
                }
            } finally {
                releaseResources();
            }
        });

        executor.shutdownNow();
    }

    static void doOneUnitOfWork() {
        // Một bước xử lý ngắn, có thể kiểm tra trạng thái giữa các bước.
    }

    static void releaseResources() {
        // Đóng tài nguyên do tác vụ sở hữu.
    }
}
```

The task checks interrupt status at work boundaries and exits the loop. `finally` releases resources whether the task finishes normally or due to interruption.

If the task waits using an API that throws `InterruptedException`, it can handle it as follows:

```java
try {
    blockingOperation();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return; // Kết thúc tác vụ sau khi khôi phục cờ interrupt
}
```

If the enclosing method can declare `throws InterruptedException`, the better choice is usually to propagate the exception upward so the caller decides. For a `Runnable` that cannot declare checked exceptions, restoring the interrupt flag and returning is the common pattern when propagation is impossible.

### 6.2. Do Not Swallow Interrupts

The following is a design mistake:

```java
try {
    Thread.sleep(1_000);
} catch (InterruptedException ignored) {
    // Tiếp tục làm việc như chưa có gì xảy ra
}
```

When an interrupt is ignored, the task can keep running while the executor is trying to shut down. If every task behaves that way, `shutdownNow()` cannot ensure the executor terminates.

Do not use `Thread.stop()` as a substitute for interruption. That legacy forced thread-termination approach is unsafe for invariants and shared resources, and the API has long been deprecated.

## 7. Handling Returned Unstarted Tasks

The return value of `shutdownNow()` has type `List<Runnable>`. The application must decide how to handle this list:

- Log or measure the count of left-behind tasks.
- Hand tasks to another executor if business rules permit and the tasks remain valid.
- Persist information to retry after restart.
- Mark business requests as incomplete for higher layers to handle.
- Cancel corresponding `Future` objects if the application is tracking them.

Not every `Runnable` in the list is the original task object the caller passed in. When `submit()` is called, the executor typically wraps the `Runnable` or `Callable` in an execution object such as `FutureTask`. Therefore, do not blindly cast to a business class.

### 7.1. Important Note on Futures of Unstarted Tasks

With `ThreadPoolExecutor` and the standard `submit()` implementation of `AbstractExecutorService`, a submitted task is wrapped in a `RunnableFuture` (usually `FutureTask`) and placed into the queue. If `shutdownNow()` drains that wrapper before it runs, do not assume the `Future` held by the caller automatically transitions to cancelled or completed. A `Future` remaining in an incomplete state can make `get()` wait forever.

If the application needs to manage these Futures, it must proactively cancel the corresponding Futures. The example below illustrates when the executor returns wrappers implementing `Future`:

```java
import java.util.List;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;

static void cancelReturnedFutures(ThreadPoolExecutor executor) {
    List<Runnable> neverStarted = executor.shutdownNow();

    for (Runnable task : neverStarted) {
        if (task instanceof Future<?>) {
            ((Future<?>) task).cancel(false);
        }
    }
}
```

This is an appropriate approach for tasks represented by the executor as inspectable `RunnableFuture` instances. Do not apply this cast as a universal guarantee for every custom `ExecutorService` implementation; check wrapper types and maintain a task-ID/Future mapping mechanism if the application needs to track individual tasks.

If the caller holds separate `Future`s, a cleaner approach is to maintain a pending list in the orchestration layer and call `cancel(false)` for tasks known not to have started. `cancel(true)` may request interrupting a running task; it does not guarantee task code will respond.

### 7.2. Returned Tasks Should Not Be Arbitrarily Re-Run

The returned `Runnable` list does not mean all tasks can safely be moved to another executor:

- Tasks may hold mutable state modified before being queued.
- Tasks may depend on ordering relative to other tasks.
- Tasks may have expired or been cancelled in business terms.
- Tasks may be internal wrappers or `FutureTask` objects already carrying internal state.

If durable retry is needed, store **a business work description** (ID, input, status, attempt count) separate from transient Runnable objects, and construct new tasks under a controlled retry policy.

## 8. Bounded Graceful Shutdown Procedure

In server or worker applications, a common approach is:

1. Call `shutdown()` to stop accepting new work and let accepted work finish.
2. Call `awaitTermination()` for a finite duration.
3. If time expires before the executor terminates, call `shutdownNow()` to request an early stop.
4. Wait an additional short duration for workers to respond to interruption.
5. If still not terminated, record the status and investigate unresponsive tasks; do not declare that stopping succeeded.

Helper example:

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ExecutorShutdown {
    private ExecutorShutdown() {
    }

    public static void stop(ExecutorService executor) {
        executor.shutdown(); // Graceful: hoàn tất việc đã nhận

        try {
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                List<Runnable> neverStarted = executor.shutdownNow();
                System.err.println("Tasks not started: " + neverStarted.size());

                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    System.err.println("Executor did not terminate");
                }
            }
        } catch (InterruptedException ex) {
            List<Runnable> neverStarted = executor.shutdownNow();
            System.err.println("Shutdown interrupted; tasks not started: "
                    + neverStarted.size());
            Thread.currentThread().interrupt();
        }
    }
}
```

The helper above is deliberate:

- Does not block indefinitely in the first wait step.
- Calls `shutdownNow()` only when graceful shutdown fails to finish in 30 seconds or the coordinating thread is interrupted.
- Restores the coordinating thread's interrupt status after handling.
- Records unstarted tasks so the application layer can decide the next step.

In real systems, the 30- and 10-second timeouts should be chosen based on SLA and resource cleanup times. Do not copy example numbers as a default for every service.

### 8.1. Using in finally

An executor created and owned by a method should be shut down in `finally` or an equivalent resource management mechanism:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
try {
    // submit các tác vụ
} finally {
    ExecutorShutdown.stop(executor);
}
```

If the executor is injected externally or shared among multiple components, the consuming component **must not arbitrarily shut it down**; lifecycle ownership belongs to where the executor is created/managed.

Modern Java also provides `ExecutorService.close()` since Java 19 for use with try-with-resources where appropriate. This API performs an orderly shutdown and awaits completion under its contract; if an application needs custom shutdown deadlines or specific fallback policies, a helper with `shutdown()`/`awaitTermination()`/`shutdownNow()` remains useful. Do not use `close()` in code that must stay compatible with Java 5.

## 9. Practical Scenarios

### 9.1. CLI Application Completing Work Before Exiting

If a program submits a finite batch of tasks and wants to wait for results, it can call `shutdown()` once submission finishes, then wait via `Future.get()` or `awaitTermination()`. `shutdownNow()` is unnecessary if there is no request to cancel work.

### 9.2. Service Receiving a Stop Signal

Upon receiving a shutdown signal from the runtime, a service usually stops accepting new requests first, then waits for in-flight requests to complete within a deadline. If the deadline expires, it requests interrupting workers and handles unstarted requests per business policy. A request dropped from the queue may need to return an error, be retried, or be re-enqueued in a durable system.

### 9.3. Long-Lived Background Task with a Loop

A task running an infinite loop must check a stop condition or call interruptible APIs. Otherwise, `shutdownNow()` may send an interrupt while the worker never exits, preventing the executor from terminating.

### 9.4. Task with I/O or External Resources

Interruption does not guarantee cancelling arbitrary I/O. Read the contract of the API in use, configure timeouts, close resources according to ownership, and design dedicated cancellation if operations outside the JVM can continue after the thread is interrupted.

## 10. Common Misconceptions

| Misconception | Correct API Behavior |
| --- | --- |
| `shutdown()` immediately stops running tasks | It stops accepting new tasks; accepted tasks still execute and complete |
| `shutdownNow()` kills all workers immediately | It only attempts to interrupt workers; tasks must cooperate to stop |
| `shutdownNow()` waits for all tasks to finish | It returns after the stop attempt and waiting list; use `awaitTermination()` to wait |
| The returned list contains completed tasks | The list contains unstarted tasks reclaimed by the executor |
| Unstarted tasks can always be retried as-is | Must check business state, wrappers, and idempotency |
| `isShutdown()` means the executor has terminated | Only `isTerminated()` confirms termination |
| `awaitTermination()` calls shutdown automatically | It only waits; caller must invoke `shutdown()` or `shutdownNow()` |
| Catching `InterruptedException` and ignoring it is safe | Can keep tasks from responding to shutdownNow; must propagate or restore interrupt flag |
| Futures of tasks removed from queue are definitely cancelled | Do not assume; manage and cancel corresponding Futures if needed |
| Any component using an executor has the right to shut it down | Only the executor's lifecycle owner should decide to stop it |

## 11. Self-Check Exercises

1. Create a fixed thread pool with one worker and submit three tasks. Compare states when calling `shutdown()` vs. `shutdownNow()`.
2. Write a task waiting with `Thread.sleep()`, call `shutdownNow()`, and observe how the task receives `InterruptedException`.
3. Write a task that intentionally ignores interrupts. Why can `awaitTermination()` return `false` after the timeout?
4. Collect the `List<Runnable>` returned from `shutdownNow()`. Explain why these are unstarted tasks, not a list of all incomplete tasks.
5. Submit a `Callable` and keep its `Future`. With `ThreadPoolExecutor`, analyze the scenario where the `FutureTask` in the queue is reclaimed before running; why is managing Future state necessary?
6. Write a graceful shutdown helper including `shutdown()`, `awaitTermination()`, fallback `shutdownNow()`, and interrupt restoration.
7. Analyze lifecycle ownership: should a service receiving `ExecutorService` via constructor shut down the executor in its own `close()`? State the necessary conditions.

## 12. Principles for Applying in Modern Java

When stopping an executor, choose the policy based on business goals:

- Use `shutdown()` if you want all accepted tasks to finish.
- Use `shutdownNow()` when you need to request an early stop and reclaim unstarted tasks.
- Use `awaitTermination()` to wait with a deadline and know whether the executor has truly terminated.
- Write tasks that respond to interrupts, release resources, and do not swallow stop signals.
- Handle the list of unstarted tasks, especially when they are `Future` wrappers.
- Only the owner of an executor controls its lifecycle.

A sound shutdown procedure clearly separates **stopping new work acceptance**, **asking running tasks to stop**, **reclaiming unstarted tasks**, and **confirming executor termination**. These four actions have different APIs and completion times; understanding each step helps services shut down cleanly and avoid dropping work silently.

## References

- [Java SE 25 API – ExecutorService.shutdown()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html#shutdown()) — orderly shutdown and handling submitted tasks.
- [Java SE 25 API – ExecutorService.shutdownNow()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html#shutdownNow()) — attempting to interrupt running tasks and returning unstarted tasks.
- [Java SE 25 API – ExecutorService.awaitTermination()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html#awaitTermination(long,java.util.concurrent.TimeUnit)) — waiting for executor termination within a deadline.
- [Java SE 25 API – Thread.interrupt()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html#interrupt()) — Java thread cooperative interruption mechanism.
- [Java SE 25 API – ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — queue, worker, shutdown behavior, and returned tasks.
- [Java SE 25 API – Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html) — task cancellation and asynchronous result state.
