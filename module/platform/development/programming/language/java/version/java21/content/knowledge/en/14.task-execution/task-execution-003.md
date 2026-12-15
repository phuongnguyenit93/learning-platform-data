# Managing ExecutorService with try-with-resources

In Java 21, `ExecutorService` implements `AutoCloseable`, allowing executor lifecycles to be managed with `try-with-resources`. Upon leaving the `try` block, `close()` initiates an orderly shutdown and waits for submitted tasks to complete before returning control to the calling thread.

This approach helps avoid forgetting to call `shutdown()` on return branches or when an exception occurs. However, it is important to understand that `close()` waits for work to finish; it does not mean immediately cancelling all tasks. This lesson explains the executor lifecycle, how to retrieve results, error handling, and choosing the right executor in Java 21.

## 1. Why Does ExecutorService Need to Be Closed?

`ExecutorService` manages task acceptance, execution scheduling, worker threads, and work queues. When the application no longer uses an executor, it must instruct it to stop accepting new tasks and finish already accepted tasks.

If an executor is created and never closed, worker threads may remain alive and keep the JVM running, or task-management resources may be held longer than intended. For shared executors lasting the lifetime of the application, closing typically belongs to the component that owns the executor. For an executor serving a single operation or bounded scope of work, `try-with-resources` is a clean and safe way to manage it.

Since Java 19, `ExecutorService` extends `AutoCloseable` and provides `close()`. Consequently, this API is a stable feature in Java 21:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor = Executors.newFixedThreadPool(4)) {
    executor.submit(() -> generateReport());
}
// Exits the try block after the executor has closed and tasks have finished.
```

You do not need to write a manual `finally` block solely to call `shutdown()` for an executor owned by the `try` block. Java automatically calls `close()` when leaving the scope, even if the block body exits via an exception or `return`.

## 2. How Does close() Work?

In Java 21, `ExecutorService.close()` performs an orderly shutdown:

1. Stops accepting new tasks.
2. Allows previously submitted tasks to continue running.
3. Waits for tasks to complete and the executor to transition to the terminated state.
4. Returns only after the executor has terminated.

Therefore, after exiting the `try-with-resources` block, tasks submitted to the executor must have finished (whether successfully or with failure) before the program proceeds past the next statement.

The following example shows that the task continues running even after the `try` block body finishes:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ExecutorCloseExample {
    public static void main(String[] args) {
        try (ExecutorService executor = Executors.newFixedThreadPool(2)) {
            executor.submit(() -> {
                System.out.println("Task started");
                doWork();
                System.out.println("Task completed");
            });

            System.out.println("Task submitted");
        }

        System.out.println("Executor closed");
    }

    static void doWork() {
        // Process work.
    }
}
```

The `Executor closed` message is only printed after the task has finished. The ordering between `Task submitted` and `Task started` is not guaranteed because the task runs asynchronously; however, `Task completed` happens before `close()` returns.

If a task hangs indefinitely or waits on a resource that never becomes ready, `close()` may also wait indefinitely. Therefore, tasks should have timeouts, cancellation mechanisms, or clear termination conditions when business logic requires time bounds.

## 3. Comparing close(), shutdown(), and shutdownNow()

These three methods serve related purposes but behave differently:

| Method | Stops accepting new tasks | Submitted tasks | Waits for executor termination |
|---|---|---|---|
| `shutdown()` | Yes | Continue running | Does not wait; returns immediately |
| `shutdownNow()` | Yes | Attempts to stop running tasks, does not start queued tasks, and returns a list of unstarted tasks | Does not wait; returns immediately |
| `close()` | Yes | Orderly shutdown, allowing submitted tasks to complete | Yes; waits until terminated |

`shutdownNow()` only attempts to stop running tasks, typically by sending interrupts to workers. It does not guarantee tasks will stop immediately; tasks must cooperate by responding to interrupts or checking interrupt status. Tasks that ignore interrupts may keep running.

`close()` is suitable when you want accepted work to finish before leaving the scope. If you need to stop early due to operation cancellation or a deadline, use `shutdownNow()`/`Future.cancel(true)` and design tasks to respond to interrupts appropriately. Do not replace `close()` with `shutdownNow()` just to exit a `try` block faster if business rules require preserving submitted work.

### Using shutdown and awaitTermination When Manual Control Is Needed

`try-with-resources` fits executors whose lifecycle is tied to a local scope. If an executor is an application-level resource managed by a server or framework lifecycle, the owning component may need to invoke shutdown in an application stop callback and control wait times explicitly:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopExecutor(ExecutorService executor) {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                System.err.println("Executor did not terminate");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

This manual control pattern is useful when a specific timeout is required. Do not call `shutdown()` and forget about the executor; you must decide how to handle timeout expiration and interruption of the closing thread.

## 4. Retrieving Results and Handling Task Exceptions

`submit()` returns a `Future`. When you need the result or need to know whether a task failed, retain the `Future` and call `get()`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor = Executors.newFixedThreadPool(2)) {
    Future<Integer> total = executor.submit(() -> calculateTotal());

    try {
        int result = total.get();
        System.out.println("Total: " + result);
    } catch (ExecutionException e) {
        throw new IllegalStateException("Failed to calculate total", e.getCause());
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Interrupted while waiting for result", e);
    }
}
```

`Future.get()` waits for the task to complete if it is not yet done. If the task throws an exception, `get()` throws `ExecutionException` and the root cause can be obtained via `getCause()`. If the calling thread is interrupted while waiting, `get()` throws `InterruptedException`; restore the interrupt status or propagate the cancellation signal according to the application contract.

`close()` waits for tasks to complete, but it **does not automatically rethrow business exceptions from every submitted task**. With `submit()`, exceptions are stored inside the `Future`; if you do not call `get()` or inspect the result otherwise, task failures may go unobserved by the calling thread. With `execute()`, uncaught exceptions inside the task may go to the worker's uncaught exception handler.

If a task only needs to run in the background without returning a result, you can use `execute(Runnable)`. If you need results, error observation, or per-task cancellation, use `submit()` and manage the corresponding `Future`.

## 5. What Happens When the try Body Throws an Exception?

`try-with-resources` always calls `close()` when exiting the block, even if the `try` body throws an exception. For example:

```java
try (ExecutorService executor = Executors.newFixedThreadPool(2)) {
    executor.submit(() -> saveData());
    throw new IllegalStateException("Error in main flow");
}
```

Before the exception exits the `try-with-resources` statement, Java calls `executor.close()`. Previously submitted tasks are still allowed to complete under orderly shutdown. Thus, an exception on the calling thread does not automatically cancel running tasks.

If `close()` also throws an exception while the `try` body has already thrown one, the exception from `close()` is recorded as a *suppressed exception* on the primary exception according to `try-with-resources` rules. These can be inspected with `getSuppressed()` for diagnostics.

This is especially important when tasks depend on other resources within the same block. Order resource declarations so the executor closes before the resources that tasks rely on. A resource declared later is closed first; a resource declared earlier is closed later.

```java
try (var connection = openConnection();
     ExecutorService executor = Executors.newFixedThreadPool(2)) {
    executor.submit(() -> writeUsing(connection));
}
```

In this example, `executor` is declared after `connection`, so `executor.close()` runs first and waits for tasks to finish; only then is `connection` closed. Ensure that sharing `connection` across tasks also complies with the thread-safety contract of the JDBC driver and API in use.

## 6. Handling Interruption While close() Is Waiting

`close()` may have to wait for a long time. If the thread calling `close()` is interrupted while waiting, the Java 21 contract specifies that the executor escalates to a more forceful stop behavior: it invokes `shutdownNow()`, continues waiting for tasks to finish, and then restores the interrupt status on the calling thread once waiting finishes.

This means interruption does not cause `close()` to return immediately. If a task does not respond to interrupts, the closing process may still keep waiting. Consequently:

- Design blocking tasks with timeouts or clear cancellation mechanisms.
- Do not swallow `InterruptedException` in tasks; restore the interrupt status or exit the task per contract.
- Avoid calling `close()` on a thread that needs fast responsiveness if the executor may contain long-running or unbounded tasks.
- For shutdowns requiring a strict deadline, use a `shutdown()`, `awaitTermination()`, and `shutdownNow()` sequence with timeouts managed by the owning component.

## 7. Choosing an ExecutorService Type in Java 21

`try-with-resources` works with different `ExecutorService` implementations. Choosing an executor depends on workload and resource constraints:

| Executor | Suitable when | Points to note |
|---|---|---|
| `Executors.newFixedThreadPool(n)` | Want to limit the number of platform worker threads | Uses an unbounded queue by default; submission rates exceeding processing capacity can cause the queue to grow large |
| `Executors.newSingleThreadExecutor()` | Sequential execution on a single worker is needed | A long-running task blocks subsequent tasks in the queue |
| `Executors.newCachedThreadPool()` | Short-lived tasks, variable load, and worker reuse needed | Can create many platform threads under load spikes; consider limits |
| `Executors.newVirtualThreadPerTaskExecutor()` | Many concurrent tasks, mostly waiting on I/O or using blocking APIs | Each task gets its own virtual thread; external resources like connection pools or remote services still need limits |

Java 21 example with virtual threads:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (int i = 0; i < 1_000; i++) {
        int taskId = i;
        executor.submit(() -> callRemoteService(taskId));
    }
}
```

Upon exiting the `try` block, the executor stops accepting tasks and waits for the created virtual threads to finish. Virtual threads reduce thread-management overhead for many blocking tasks, but they do not give databases, connection pools, remote APIs, or CPUs infinite capacity. Limits must still be placed on finite-capacity resources.

## 8. Common Mistakes

| Symptom | Cause | Remedy |
|---|---|---|
| Program keeps running after tasks are submitted | Executor was not closed or is owned by another component | Close the executor at its owning site via `try-with-resources` or a lifecycle callback |
| Exiting the `try` block is slow | `close()` is waiting for tasks to finish | Inspect blocking tasks, timeouts, and termination conditions |
| Task throws an exception but calling thread is unaware | Used `submit()` without reading the `Future` | Call `Future.get()` or collect results/errors via an appropriate mechanism |
| Tasks keep running after `shutdownNow()` | Tasks do not respond to interrupts | Design tasks to cooperate with interrupts and timeouts |
| Queue grows continuously | Fixed pool has producers submitting faster than workers process | Add backpressure, bound the queue, or choose an appropriate executor |
| Resource used by tasks is closed too early | Resource was declared after the executor in `try-with-resources` | Order resources so the executor closes before task dependencies |

## 9. Checklist for Managing ExecutorService with try-with-resources

- [ ] The executor's lifecycle is scoped to the current block and declared in `try-with-resources`.
- [ ] Understood that `close()` performs an orderly shutdown and waits for submitted tasks to finish.
- [ ] Do not expect `close()` to cancel tasks immediately.
- [ ] Keep and inspect the `Future` if results or exceptions from `submit()` need to be observed.
- [ ] Blocking tasks have timeouts or appropriate interrupt-handling mechanisms.
- [ ] The executor is chosen according to workload and real resource constraints.
- [ ] If using `newFixedThreadPool`, the risk of an unbounded queue has been evaluated.
- [ ] If tasks use resources in the same block, resources are declared in proper closing order.
- [ ] Application-wide shared executors are closed by their owning component, not closed after each service call.
- [ ] Handling is defined for when shutdown is interrupted or tasks fail to terminate.

## References

- [ExecutorService — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): `AutoCloseable`, `close()`, `shutdown()`, `shutdownNow()`, `awaitTermination()`, and executor lifecycle.
- [Executor — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executor.html): difference between `execute` and submitting tasks to an executor.
- [Future — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): retrieving results, cancelling tasks, and handling completion state.
- [Executors — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html): factories for creating thread pools and virtual-thread-per-task executors.
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444): using virtual threads in Java 21 for workloads with many blocking tasks.
