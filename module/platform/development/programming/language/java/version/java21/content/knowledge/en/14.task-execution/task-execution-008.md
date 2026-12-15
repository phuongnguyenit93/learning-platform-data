# Managing shutdown, shutdownNow, and Waiting for Executor Termination

An executor decouples task submission from how threads are created and managed. Yet when an application stops, an explicit shutdown procedure is needed: stop accepting new tasks, give already submitted tasks a chance to finish, request remaining tasks to stop if a wait timeout expires, and verify the executor has terminated.

Java provides three primary lifecycle methods for this: `shutdown()`, `shutdownNow()`, and `awaitTermination()`. In Java 21, `ExecutorService` also implements `AutoCloseable`, so `try-with-resources` can be used to close an executor via orderly shutdown. Each approach has different behavior and waiting semantics; choosing the wrong one can drop queued tasks, keep the application from exiting, or prolong shutdown unexpectedly.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish graceful shutdown from an urgent stop request.
- Accurately explain the behavior of `shutdown()`, `shutdownNow()`, and `awaitTermination()`.
- Design a bounded shutdown sequence and handle interruption properly.
- Write tasks capable of responding to interrupts and releasing resources.
- Understand `ExecutorService.close()` in Java 21 and when to use `try-with-resources`.
- Avoid common mistakes such as submitting after shutdown, awaiting termination from a worker itself, or assuming `shutdownNow()` kills threads.

## 1. The ExecutorService Lifecycle

An `ExecutorService` generally goes through these high-level states:

1. **Running:** accepts new tasks and executes accepted tasks.
2. **Shutdown:** does not accept new tasks; previously submitted tasks continue to be processed according to executor policy.
3. **Terminated:** all tasks have finished and the executor has no remaining active workers.

```mermaid
stateDiagram-v2
    [*] --> Running
    Running --> Shutdown: shutdown()
    Running --> ShutdownNow: shutdownNow()
    Shutdown --> Terminated: Accepted tasks complete
    ShutdownNow --> Terminated: Workers respond to interrupt and terminate
```

Two methods, `isShutdown()` and `isTerminated()`, report state:

- `isShutdown()` returns `true` after `shutdown()` or `shutdownNow()` has been called.
- `isTerminated()` returns `true` only once shutdown has completed and all tasks have finished.

Therefore, `isShutdown() == true` does not mean the executor has fully stopped. If you need confirmation that no tasks remain running, await termination or check `isTerminated()` after waiting.

## 2. `shutdown()` — Stop Accepting New Work and Complete Accepted Work

`shutdown()` initiates an orderly shutdown:

- The executor stops accepting new tasks.
- Previously submitted tasks continue executing.
- The method returns immediately after initiating shutdown; it does not wait for all tasks to finish.
- Calling `submit()` or `execute()` after shutdown is rejected, typically with `RejectedExecutionException`.

Example:

```java
ExecutorService executor = Executors.newFixedThreadPool(3);

executor.submit(() -> generateReport("monthly"));
executor.submit(() -> generateReport("weekly"));

executor.shutdown();

System.out.println(executor.isShutdown()); // true
// No additional new tasks can be submitted to this executor.
```

The two already submitted tasks still get the chance to run to completion. `shutdown()` does not actively interrupt executing workers.

### 2.1. When to Use shutdown?

Use `shutdown()` when the application is stopping normally and you want to finish accepted work, such as:

- Completing already accepted report-generation tasks.
- Finishing processing messages already pulled from a queue.
- Completing data writes or flushing background jobs.
- Stopping a service without accepting additional new requests.

In a server, the typical coordination order is to stop accepting new requests at the ingress layer first, then shut down the request-processing executor and wait for in-flight requests to finish. If work keeps being submitted during shutdown, the application may receive `RejectedExecutionException`.

## 3. `shutdownNow()` — Best-Effort Early Stop Request

`shutdownNow()` asks the executor to stop as soon as possible:

- Stops accepting new tasks.
- Attempts to interrupt threads actively executing tasks.
- Prevents queued waiting tasks from starting.
- Returns a list of tasks that had not started executing at the time shutdown was processed.

```java
ExecutorService executor = Executors.newFixedThreadPool(2);

executor.submit(() -> processLongTask());
executor.submit(() -> processAnotherTask());

List<Runnable> notStarted = executor.shutdownNow();
System.out.println("Tasks not started: " + notStarted.size());
```

The return value is not a list of running tasks that were interrupted. It is the tasks that had not started executing and were removed from the executor's queue. For tasks submitted via `submit()`, returned elements may be wrappers such as `FutureTask`, so do not assume they are always the original business `Runnable` objects.

### 3.1. shutdownNow Does Not Kill Threads

The method name might lead readers to believe every thread stops immediately. In reality, the executor only attempts to interrupt workers. Java does not forcibly terminate a running thread.

If a task:

- Does not check the interrupt flag.
- Catches `InterruptedException` and ignores it.
- Is invoking a blocking API that does not respond to interrupts.
- Is executing a long computation without cancellation checkpoints.

then the task may continue running after `shutdownNow()`. The executor transitions to terminated only after workers and tasks actually finish.

Design tasks with cooperative stop points, configure timeouts on I/O, and always release resources in `finally` or `try-with-resources`.

## 4. `awaitTermination()` — Waiting for the Executor to Terminate

`awaitTermination(timeout, unit)` makes the calling thread wait for the executor to terminate, up to the specified duration. This method does not initiate shutdown on its own.

Outcomes:

- Returns `true` if the executor terminated within the wait duration.
- Returns `false` if the timeout elapsed before the executor terminated.
- Throws `InterruptedException` if the waiting thread is interrupted.

Normally, call `shutdown()` first, then call `awaitTermination()`:

```java
executor.shutdown();

try {
    boolean finished = executor.awaitTermination(30, TimeUnit.SECONDS);
    if (!finished) {
        System.out.println("Executor still has remaining tasks");
    }
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
}
```

If 30 seconds elapse and the method returns `false`, the executor remains in the shutdown state and remaining tasks may still continue running. The application must decide whether to wait longer, request an early stop with `shutdownNow()`, or record that shutdown did not complete.

### 4.1. Waiting Does Not Mean Cancelling

`awaitTermination()` only observes and waits for state. It does not interrupt tasks, clear queues, or alter the shutdown policy.

If you need to force a stop request after a deadline, combine steps:

1. Call `shutdown()` to stop accepting new work and give accepted work a chance to finish.
2. Call `awaitTermination()` for a reasonable period.
3. If time expires, call `shutdownNow()` to request interrupting workers and remove unstarted tasks.
4. Optionally wait an additional period for tasks to react to interrupts.

## 5. Time-Bounded Graceful Shutdown Pattern

This is the standard pattern when you want to prioritize task completion while enforcing a bounded stop time:

```java
static void shutdownAndAwaitTermination(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                System.err.println("Executor still has not terminated");
            }
        }
    } catch (InterruptedException interrupted) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

This sequence has two phases:

- **Grace period:** waits for tasks to finish naturally after `shutdown()`.
- **Forced cancellation request:** if the grace period expires, calls `shutdownNow()` to request stopping active tasks and discard unstarted tasks.

If the second wait also times out, the method logs that the executor has not terminated. Do not report that the application has shut down cleanly while `isTerminated()` is still `false`.

### 5.1. Handling InterruptedException While Waiting

`awaitTermination()` throws `InterruptedException` when its calling thread is interrupted. When the exception is thrown, the thread's interrupt status is cleared. If the current layer cannot propagate `InterruptedException` to the caller, restore the status with:

```java
Thread.currentThread().interrupt();
```

During shutdown, if the coordinating thread is interrupted, it is standard to invoke `shutdownNow()` to request stopping the executor and then restore the interrupt flag before returning control upward.

Never catch `InterruptedException` and ignore it. Doing so hides the stop request from higher orchestration layers, which may keep waiting or processing unexpected work.

## 6. Writing Interrupt-Responsive Tasks

For `shutdownNow()` to be effective, tasks must cooperate with interruption.

### 6.1. Loop Checking the Interrupt Flag

```java
static void consumeMessages() {
    while (!Thread.currentThread().isInterrupted()) {
        Message message = pollNextMessage();
        if (message != null) {
            process(message);
        }
    }
}
```

`isInterrupted()` checks the state without clearing the interrupt flag. If a task runs a long loop, place checkpoints at appropriate locations so it can stop within expected bounds.

### 6.2. Handling APIs That Throw InterruptedException

APIs such as `Thread.sleep()`, `BlockingQueue.take()`, or `BlockingQueue.put()` can throw `InterruptedException`:

```java
static void workerLoop(BlockingQueue<Task> queue) {
    try {
        while (true) {
            Task task = queue.take();
            task.run();
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    } finally {
        releaseWorkerResources();
    }
}
```

When `take()` is interrupted, the task exits the loop and releases resources. Restoring the interrupt flag lets higher calling layers observe the interrupt request.

If the current method can declare `throws InterruptedException`, you can propagate the exception instead of catching and restoring right away. The key point is never to swallow the cancellation signal.

### 6.3. Do Not Swallow Interrupts

Avoid the following pattern:

```java
try {
    Thread.sleep(10_000);
} catch (InterruptedException ignored) {
    // Keep running as if nothing happened.
}
```

This pattern discards the stop request. Propagate the exception or restore the interrupt status and exit the task:

```java
try {
    Thread.sleep(10_000);
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
```

For I/O, verify whether the specific API supports interruption or timeouts. Interruption does not guarantee cancelling every native, socket, or database call immediately.

## 7. Queued Tasks and Future Behavior During shutdownNow

`shutdownNow()` returns `Runnable` instances that had not started running. This is especially noteworthy for tasks submitted via `submit()`:

```java
Future<Result> future = executor.submit(this::calculate);
```

The executor may store an internal wrapper representing the `Future`, so the list returned by `shutdownNow()` does not necessarily contain the original business method or object submitted. If the application needs to track tasks removed from the queue, manage task IDs or business state explicitly rather than casting the returned elements.

`Future` instances corresponding to unstarted tasks may not complete as the application expects if the executor removes them from the queue. When you need to guarantee callers receive a cancellation state, design cancellation and result-notification mechanisms at the application level and verify the behavior of your specific executor.

For running tasks, `shutdownNow()` requests interrupting the worker. `Future.cancel(true)` also requests an interrupt if the task is running, yet still depends on whether the task responds to interrupts. Neither `cancel(true)` nor `shutdownNow()` guarantees that a task has stopped.

## 8. `ExecutorService.close()` and try-with-resources in Java 21

Since Java 19, `ExecutorService` extends `AutoCloseable`. Java 21 therefore lets you manage executors with `try-with-resources`:

```java
try (ExecutorService executor = Executors.newFixedThreadPool(4)) {
    executor.submit(() -> writeAuditRecord("started"));
    executor.submit(() -> refreshCache());
}
```

Upon exiting the `try` block, `close()` begins an orderly shutdown and waits for submitted tasks to finish before returning. If the thread closing the executor is interrupted while waiting, `close()` escalates to requesting an early stop via `shutdownNow()`, continues waiting for tasks to finish, and restores the interrupt status upon completion per the `ExecutorService` contract.

This makes `try-with-resources` well suited to executors performing bounded work, such as running a batch of tasks and waiting for all to complete. However, `close()` can block for a long time if tasks hang or ignore interruption.

### 8.1. When to Use try-with-resources?

Use it when executor ownership has a clear local scope and you want to close the executor after submitting a group of tasks:

```java
static List<Result> calculateAll(List<Input> inputs) throws Exception {
    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        List<Future<Result>> futures = new ArrayList<>();

        for (Input input : inputs) {
            futures.add(executor.submit(() -> calculate(input)));
        }

        List<Result> results = new ArrayList<>();
        for (Future<Result> future : futures) {
            results.add(future.get());
        }
        return results;
    }
}
```

`close()` ensures the executor is shut down upon leaving the `try` block, even if an exception occurs while collecting results. If `get()` is interrupted, `try-with-resources` still closes the executor according to the `close()` contract.

### 8.2. When Is Manual Shutdown Needed?

For executors that live for the application lifetime, shutdown usually belongs in an application or owning component's lifecycle hook. In those cases, you need a concrete timeout policy and the ability to report if the executor failed to stop. Using `shutdown()` + `awaitTermination()` + `shutdownNow()` gives clearer control over the grace period and wait limit.

Do not wrap an application-wide executor inside `try-with-resources` of a single request or short method if that executor must remain alive to serve subsequent requests.

## 9. Distinguishing Executor Shutdown from Application Shutdown

Calling `shutdown()` affects only that specific executor. It does not automatically stop a server, scheduler, message consumer, or other executors in the application.

An application-level shutdown sequence typically needs to:

1. Stop accepting new requests or messages.
2. Stop generating new background tasks.
3. Call `shutdown()` on executors owned by the application.
4. Wait for executors to finish within a time limit.
5. If time expires, call `shutdownNow()` and wait further per policy.
6. After workers finish, close shared resources needed by workers, such as connection pools or clients.
7. Explicitly record which components terminated and which failed to stop on time.

Closing order matters greatly. If you close a database pool before the executor finishes processing, remaining tasks may fail when acquiring connections. Shut down the executor first, wait for workers to finish, and only then close dependencies they rely on.

## 10. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Calling only `shutdown()` and assuming the executor has stopped | Tasks may still be running | Use `awaitTermination()` or `close()` when waiting is needed |
| Treating `shutdownNow()` as a thread-kill command | Tasks ignoring interrupts keep running | Design tasks with cooperative cancellation and timeouts |
| Calling `awaitTermination()` before shutdown | Thread waits while executor still accepts work | Call `shutdown()` or `shutdownNow()` first |
| Submitting after shutdown | Receives `RejectedExecutionException` | Stop producers first or handle rejections |
| Catching `InterruptedException` and ignoring it | Cancellation signal is lost | Propagate the exception or restore interrupt status |
| Closing connection pools before the executor | Running tasks fail to acquire connections | Stop and await the executor before closing dependencies |
| Awaiting termination from a worker of the executor itself | May wait on itself and fail to finish | Coordinate shutdown from a thread outside the executor |
| Having no wait timeout | Shutdown can hang indefinitely | Use timeouts and report unterminated state |

## 11. Complete Example: Managing an Executor Lifecycle

The example below demonstrates a component owning a fixed thread pool, stopping new work acceptance on close, and awaiting worker termination with a time limit:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

final class ReportService implements AutoCloseable {
    private final ExecutorService executor = Executors.newFixedThreadPool(4);

    void submitReport(String reportId) {
        executor.submit(() -> generate(reportId));
    }

    @Override
    public void close() {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
                executor.shutdownNow();

                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    System.err.println("Report workers did not terminate");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    private void generate(String reportId) {
        // Generate report; blocking operations require appropriate timeouts.
    }
}
```

Callers can use it as:

```java
try (ReportService reports = new ReportService()) {
    reports.submitReport("monthly");
    reports.submitReport("weekly");
}
```

`ReportService.close()` enforces the executor's shutdown policy. If the second wait still times out, the component logs so operations know workers have not stopped. In production applications, you may need to return shutdown status, emit metrics, or report errors per the service's lifecycle contract.

Note: this pattern is only appropriate when `ReportService` truly owns the executor. If an executor is injected externally and shared with other components, the service must not shut it down unilaterally unless the ownership contract specifies otherwise.

## 12. Pre-Implementation Shutdown Checklist

- Identify which component owns the executor and is responsible for closing it.
- Stop sources generating new tasks before shutting down the executor.
- Choose graceful shutdown or an early stop request based on task type.
- Set a grace period and a post-`shutdownNow()` wait timeout.
- Ensure tasks respond to interrupts and release resources.
- Configure timeouts on I/O that could wait indefinitely or ignore interrupts.
- Handle `RejectedExecutionException` if submissions may occur concurrently with shutdown.
- Restore interrupt status when catching `InterruptedException` without propagating it.
- Do not await executor termination from a task running inside that same executor.
- Await the executor before closing connection pools, clients, or dependencies used by workers.
- Log/emit metrics for shutdown duration, dropped task counts, and unterminated executors.
- Use `ExecutorService.close()` when the executor scope has a bounded lifetime and its waiting behavior fits.

## 13. Design Principles

- Use `shutdown()` to stop accepting new work while allowing accepted tasks to finish.
- Use `shutdownNow()` when an early stop request is needed; understand it only sends interrupts and does not kill threads.
- Use `awaitTermination()` to wait and verify whether the executor stopped within the time limit.
- Combine a grace period with a forced cancellation request for time-bounded shutdown.
- Design tasks to support cooperative interruption, timeouts, and cleanup.
- Never swallow `InterruptedException`; propagate it or restore the interrupt flag.
- Use `try-with-resources` for short-lived owned executors; use explicit lifecycle management for long-lived executors.
- Close shared dependencies only after the executor has finished tasks needing them.

Managing shutdown is part of task-execution design, not a last-minute cleanup step. By clearly distinguishing `shutdown`, `shutdownNow`, and `awaitTermination`, and by writing tasks capable of cooperative cancellation, applications can shut down predictably and reduce the risk of dropped work or leaked resources.

## References

- [Java SE 21 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown`, `shutdownNow`, `awaitTermination`, `close`, and executor lifecycle.
- [Java SE 21 API — `Executor`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executor.html): task execution contract.
- [Java SE 21 API — `Future`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): completion state and cancellation via interrupt.
- [Java SE 21 API — `Thread`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html): interrupt status and interruption mechanism.
- [Java SE 21 API — `Executors`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html): factory methods for creating executors, including the virtual-thread-per-task executor.
