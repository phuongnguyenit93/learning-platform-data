# Decoupling Task Submission from Execution with Executor

## 1. What Problem Does Executor Solve?

In a Java program, a task is a unit of work to be performed, such as sending an email, computing a report, processing an image, or calling another service. If business code creates and manages a `Thread` itself for each task, the work logic becomes tightly coupled to how threads are created, started, tracked, and terminated.

**Executor** separates those two responsibilities:

- **The task** describes what needs to be done, usually with `Runnable` or `Callable`.
- **The Executor** decides how to execute the task: running immediately on the calling thread, running on a separate thread, using a thread pool, or applying another scheduling strategy.

The Executor framework was introduced in Java 5 and remains the foundation of concurrency APIs in modern Java. `Executor` frees calling code from needing to know by which mechanism a task is executed.

For example, a service only needs to submit work for execution:

```java
import java.util.concurrent.Executor;

final class ReportService {
    private final Executor executor;

    ReportService(Executor executor) {
        this.executor = executor;
    }

    public void requestReport() {
        executor.execute(() -> {
            generateReport();
        });
    }

    private void generateReport() {
        System.out.println("Generating report...");
    }
}
```

`ReportService` only depends on the `Executor` contract. It does not need to decide for itself whether to create a new thread, use a thread pool, or use an application-managed executor.

**Main benefit:** separating the work description from the execution policy makes it possible to change scalability, resource limits, testing, and lifecycle management without rewriting business logic.

The lambda expression in the example is **Java 8+** syntax; `Executor`, `Runnable`, and `execute` themselves have existed since Java 5. If you need to write strict Java 5 syntax, you can replace the lambda with an anonymous class directly inside `requestReport()`:

```java
executor.execute(new Runnable() {
    @Override
    public void run() {
        generateReport();
    }
});
```

## 2. The Minimal Contract of `Executor`

`java.util.concurrent.Executor` is a very small interface with only one method:

```java
public interface Executor {
    void execute(Runnable command);
}
```

The caller submits a `Runnable` to `execute`; the executor is responsible for carrying it out according to its strategy.

Several important points in the contract:

- `execute` does not return a result.
- `execute` does not provide a standard handle to cancel or wait for the task to complete.
- `execute` may carry out the task on another thread, an existing worker thread, or directly on the calling thread.
- The `Executor` contract **does not guarantee that every implementation runs asynchronously**.
- An executor may reject a task, such as when it is shut down or cannot accept more work.

Example of an executor running directly on the calling thread:

```java
import java.util.concurrent.Executor;

Executor directExecutor = new Executor() {
    @Override
    public void execute(Runnable command) {
        command.run();
    }
};

directExecutor.execute(() ->
        System.out.println(Thread.currentThread().getName())
);
```

In this case, the task runs immediately on the thread calling `execute`. This is a valid implementation of `Executor`, often useful in testing or when a direct execution strategy is needed.

Therefore, when writing an API that accepts an `Executor`, you should not assume that `execute` always returns control immediately or always runs on a different thread. If the business contract requires an asynchronous guarantee, it must explicitly specify that the provided executor satisfies that requirement.

## 3. Decoupling Task Description with `Runnable`

`Runnable` describes work that does not return a result:

```java
Runnable task = () -> {
    System.out.println("Rebuild search index");
};

executor.execute(task);
```

A `Runnable` has a `run()` method that takes no parameters and declares no checked exceptions. It fits work with side effects such as sending notifications, writing data, or updating a cache.

You can write a dedicated class if the work needs to be reused or holds multiple pieces of state:

```java
final class SendNotification implements Runnable {
    private final String recipient;
    private final String message;

    SendNotification(String recipient, String message) {
        this.recipient = recipient;
        this.message = message;
    }

    @Override
    public void run() {
        System.out.println("Send to " + recipient + ": " + message);
    }
}
```

Then submit the task:

```java
executor.execute(new SendNotification("user-01", "Your report is ready"));
```

This design makes it possible to test task logic independently of the execution mechanism. You can call `run()` directly in a unit test to verify the synchronous logic, or pass the task into an appropriate executor in an integration environment.

Note: calling `task.run()` directly **does not submit the task to an executor**. It is simply a normal method call on the current thread.

## 4. Using `Callable` When a Result or Checked Exception Is Needed

When a task needs to return a result, Java provides `Callable<V>`:

```java
public interface Callable<V> {
    V call() throws Exception;
}
```

Compared to `Runnable`:

| Characteristic | `Runnable` | `Callable<V>` |
| --- | --- | --- |
| Method | `run()` | `call()` |
| Return value | `void` | Type `V` |
| Checked exception declaration | No | Can declare `Exception` |
| Commonly used with | `Executor.execute` | `ExecutorService.submit` |

Example:

```java
import java.util.concurrent.Callable;

Callable<Integer> countProducts = () -> {
    int count = 12;
    return count;
};
```

`Callable` only describes the work and the result type. To submit it to an executor and receive a result handle, `ExecutorService.submit` is typically used to obtain a `Future<V>`.

## 5. `ExecutorService`: Managing Lifecycle and Obtaining Results

`ExecutorService` extends `Executor`, adding lifecycle management operations, result-bearing task submission, and completion waiting.

Commonly used methods:

| Method | Purpose |
| --- | --- |
| `execute(Runnable)` | Submits a task that does not require a result |
| `submit(Runnable)` | Submits a task and receives a `Future<?>` to track completion/cancellation |
| `submit(Callable<T>)` | Submits a task and receives a `Future<T>` holding the result |
| `invokeAll(...)` | Submits a group of tasks and waits for all to complete or be cancelled |
| `invokeAny(...)` | Waits for one task in the group to complete successfully |
| `shutdown()` | Stops accepting new tasks, continues processing already-accepted tasks |
| `shutdownNow()` | Requests stopping, typically by interrupting running tasks and returning waiting tasks that have not started |
| `awaitTermination(...)` | Waits for the executor to terminate within a given duration |

Example of submitting a task and retrieving the result:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class SubmitCallableDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Callable<Integer> calculation = () -> 20 + 22;
            Future<Integer> result = executor.submit(calculation);

            System.out.println(result.get()); // 42
        } finally {
            executor.shutdown();
        }
    }
}
```

`submit` immediately returns a `Future` representing the result that will be available in the future. `get()` waits until the task completes and returns the result, or throws an exception if the task fails or is cancelled.

This is a minimal example; in a real application, explicit timeout policies, exception handling, and executor lifecycle management are needed.

## 6. `Future`: Tracking Results, Timeouts, and Task Cancellation

`Future<V>` represents the result of an asynchronous task. Key operations:

| Method | Meaning |
| --- | --- |
| `get()` | Waits for the result; may throw `InterruptedException` or `ExecutionException` |
| `get(timeout, unit)` | Waits at most the specified time; throws `TimeoutException` if expired |
| `isDone()` | Checks whether the task has completed, including normal completion, failure, or cancellation |
| `isCancelled()` | Checks whether the task has been cancelled |
| `cancel(mayInterruptIfRunning)` | Requests cancellation; if permitted, may send an interrupt to the running thread |

Example with timeout:

```java
import java.util.concurrent.*;

public class FutureTimeoutDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<String> future = executor.submit(() -> {
                Thread.sleep(500);
                return "completed";
            });

            try {
                System.out.println(future.get(100, TimeUnit.MILLISECONDS));
            } catch (TimeoutException ex) {
                System.out.println("Chưa có kết quả trong thời hạn");
                future.cancel(true);
            } catch (ExecutionException ex) {
                System.out.println("Tác vụ thất bại: " + ex.getCause());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                System.out.println("Luồng chờ bị interrupt");
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Some notes:

- The timeout of `get(timeout, unit)` limits **the wait time for the result**, and does not automatically limit the task's execution time. If the time expires, the application must decide whether to call `cancel` or not.
- `cancel(true)` only requests an interrupt if the task is running; the task must cooperate with the interrupt mechanism. Not every piece of code can be safely force-stopped.
- `ExecutionException` wraps the root cause thrown by the task; read `getCause()` to investigate.
- If the thread calling `get()` is interrupted, restore the interrupt status when not propagating/handling that signal further, usually with `Thread.currentThread().interrupt()`.

You should not call `get()` immediately after each `submit` if the goal is to run multiple tasks in parallel; doing so can turn the flow into sequential waiting. Submit the group of tasks first, then collect results using an appropriate strategy.

## 7. How Executor Decouples Execution Policy from Tasks

The same `Runnable` can be submitted to different executors without changing the logic:

```java
Runnable task = () -> processOrder("order-123");

// Chính sách A: chạy ngay trên luồng gọi
Executor direct = Runnable::run;

// Chính sách B: thực thi bằng nhóm luồng
ExecutorService pool = Executors.newFixedThreadPool(4);

direct.execute(task);
pool.execute(task);

pool.shutdown();
```

This example illustrates the ability to swap strategies, not that the same task should be run twice in a real application. If a task has side effects, executing it twice can produce duplicate data.

Different execution policies:

- **Direct executor:** executes immediately on the calling thread; has no handoff overhead to a worker, but also does not decouple execution time from the caller.
- **Thread-per-task:** creates a dedicated thread for each task; easy to understand, but can consume significant resources if the number of tasks is large.
- **Thread pool:** reuses a group of workers; limits the number of threads and manages a queue.
- **Fork/join or work-stealing:** suitable for tasks that can be subdivided and support parallel computation.
- **Virtual-thread-per-task executor (Java 21+):** creates a virtual thread for each task; suitable for many I/O-waiting tasks, though external resources such as database connections or remote services still need to be bounded.

The `Executor` contract keeps the task-calling code from depending directly on any one of these strategies.

## 8. Creating Executors with Factory Methods

Java provides factory methods in `Executors` to create common configurations:

| Factory | Characteristics | Notes |
| --- | --- | --- |
| `newSingleThreadExecutor()` | One worker processing sequentially | The pending work queue is unbounded |
| `newFixedThreadPool(n)` | At most `n` workers processing concurrently | Uses an unbounded queue; load arriving faster than processing speed can cause the backlog to grow |
| `newCachedThreadPool()` | Flexibly creates/reuses workers on demand | Can grow to a very large number of threads under increased load |
| `newScheduledThreadPool(n)` | Runs delayed or periodic tasks | Uses `ScheduledExecutorService` |
| `newWorkStealingPool()` (Java 8+) | Work-stealing-based executor | Execution order is not guaranteed to be FIFO |

Example of a sequential executor:

```java
ExecutorService serial = Executors.newSingleThreadExecutor();

serial.execute(() -> System.out.println("first"));
serial.execute(() -> System.out.println("second"));

serial.shutdown();
```

A single worker processes accepted tasks one after another from the queue. This is a useful choice when a group of tasks needs to be serialized within the scope of an executor.

**Operational warning:** convenience factories like `newFixedThreadPool` and `newSingleThreadExecutor` use unbounded queues. If task submission rate exceeds processing rate over a sustained period, the queue can grow continuously and cause excessive memory consumption. You should not choose a pool based solely on worker count while ignoring queue capacity.

## 9. Explicit Configuration with `ThreadPoolExecutor`

When you need to control the worker count, queue capacity, worker keep-alive time, and rejection policy, you can configure `ThreadPoolExecutor` directly.

Important components:

| Parameter | Meaning |
| --- | --- |
| `corePoolSize` | The number of core workers the pool maintains per policy |
| `maximumPoolSize` | The maximum number of workers |
| `keepAliveTime` | The time excess workers above core can wait for a new task before being terminated |
| `workQueue` | The queue holding waiting tasks |
| `threadFactory` | Creates worker threads and configures thread names/properties |
| `RejectedExecutionHandler` | Defines how to handle tasks that cannot be accepted |

Example of a pool with a bounded queue:

```java
import java.util.concurrent.*;

public class BoundedPoolDemo {
    public static void main(String[] args) {
        int workers = 4;
        int queueCapacity = 100;

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                Executors.defaultThreadFactory(),
                new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            executor.execute(() -> System.out.println("Process event"));
        } finally {
            executor.shutdown();
        }
    }
}
```

With the above configuration, the pool has at most four workers and a queue holding at most 100 waiting tasks. When no more tasks can be accepted, the default `AbortPolicy` throws `RejectedExecutionException`.

This is a clearer **bounded resource** policy than letting the queue grow without bound. In a real application, a capacity of 100 is only an illustrative number; it must be chosen based on load, processing time, memory, and latency requirements.

## 10. Rejection Policy and Backpressure

When the pool has reached its limit and the queue cannot accept more tasks, the executor needs a rejection policy. Built-in policies of `ThreadPoolExecutor`:

| Policy | Behavior |
| --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` |
| `CallerRunsPolicy` | The calling thread executes the task if the executor has not been shut down |
| `DiscardPolicy` | Drops the new task without reporting an error |
| `DiscardOldestPolicy` | Drops the task at the head of the queue and retries submitting the new task |

Choosing a policy must match the business semantics:

- `AbortPolicy` fits when silent task loss is unacceptable and the caller needs to handle the error.
- `CallerRunsPolicy` can create **backpressure** by slowing down the caller when the pool is overloaded. However, it can increase request latency, run work on an unexpected thread, or cause issues if the caller is holding a lock.
- `DiscardPolicy` and `DiscardOldestPolicy` are only appropriate when dropping tasks is explicitly acceptable, such as certain types of replaceable status updates. Do not use them for payments, order recording, or tasks that must not be lost without another guarantee mechanism.

A rejection handler should not be treated as a minor detail. It is part of the system's **load and reliability contract**.

## 11. Lifecycle Management: shutdown and awaitTermination

An executor service typically owns worker threads; if not closed properly, the workers may stay alive and prevent the application from exiting.

Two important methods (plus `awaitTermination`):

- `shutdown()`: stops accepting new tasks, but allows already-accepted tasks to continue running.
- `shutdownNow()`: requests stopping, usually interrupting running tasks and returning waiting tasks in the queue that have not started. It **does not guarantee every task immediately terminates**.
- `awaitTermination(timeout, unit)`: waits for the executor to terminate within the specified duration.

Pattern for closing an executor with a timeout:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopExecutor(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                System.err.println("Executor chưa kết thúc");
            }
        }
    } catch (InterruptedException ex) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

Some principles:

1. Call `shutdown` when there is no longer a need to submit new tasks.
2. Wait for running tasks to complete within an appropriate deadline.
3. Call `shutdownNow` only when an early stop needs to be requested.
4. Tasks should check for interrupts and stop cooperatively; do not ignore this signal indefinitely.
5. Restore the interrupt status when the managing thread is interrupted.

**Ownership matters greatly:** if a component receives an application/container-managed executor, it should not arbitrarily call `shutdown()` without being granted lifecycle ownership. The component that creates the executor is usually responsible for closing it.

On Java 19+, `ExecutorService` also supports `AutoCloseable` for use with try-with-resources. When writing libraries that need Java 5 or Java 8 compatibility, do not use this syntax; use `shutdown` and `awaitTermination` explicitly.

## 12. Memory Consistency: Submitting a Task Is Also a Safe Publication Point

Executor is not just a thread scheduler. The API contract also specifies memory guarantees:

**Actions in a thread prior to submitting a `Runnable` to an `Executor` happen-before execution of that task begins.**

With `ExecutorService`, actions taken inside the task happen-before successful retrieval of the result via `Future.get()`.

This means data prepared before submission can be observed by the task under the API's guarantees:

```java
import java.util.concurrent.*;

final class Request {
    final String id;
    final int limit;

    Request(String id, int limit) {
        this.id = id;
        this.limit = limit;
    }
}

public class ExecutorVisibilityDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Request request = new Request("R-100", 20);

            Future<String> result = executor.submit(() ->
                    request.id + ":" + request.limit
            );

            System.out.println(result.get()); // R-100:20
        } finally {
            executor.shutdown();
        }
    }
}
```

In the example, `request` is initialized before `submit`; the task reads the data after starting according to the executor's memory consistency relationship.

This **does not mean** every modification to `request` after submission is published automatically. If the calling thread modifies a mutable field while the task reads that field, separate synchronization is required. It is best to finalize input data before submitting, use immutable objects, or pass a snapshot.

## 13. Task Failures: Differences Between execute and submit

How a task is submitted affects how exceptions are observed:

- With `execute(Runnable)`, there is no `Future` to retrieve the result or exception. Unchecked exceptions not handled by the task itself may reach the worker thread's exception handler; worker management behavior also depends on the executor.
- With `submit(...)`, the executor typically wraps the task in a `Future`; exceptions from the task are stored in the result and observed when calling `Future.get()` via `ExecutionException`.

Example:

```java
import java.util.concurrent.*;

public class TaskFailureDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Callable<Integer> failingTask = () -> {
                throw new IllegalStateException("Invalid state");
            };
            Future<Integer> future = executor.submit(failingTask);

            try {
                future.get();
            } catch (ExecutionException ex) {
                System.out.println(ex.getCause().getMessage());
                // Invalid state
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

A common mistake is calling `submit` and never checking the `Future`. In that case, the task can fail without the calling thread observing the error. If the result or failure matters, you must retain and handle the Future, or use an appropriate error-reporting mechanism.

For `Runnable` tasks with only side effects, decide clearly where errors will be recorded: logs, metrics, callbacks, or a retry system. Do not let exceptions disappear without a policy.

## 14. Choosing the Right Executor for the Workload

No single pool configuration fits every application. Some guiding principles:

| Task Type | Considerations | Notes |
| --- | --- | --- |
| CPU-bound work, independent computations | Pool with worker count close to available CPUs, or ForkJoinPool for appropriately splittable tasks | Too many workers can increase context switching |
| I/O-bound work, waiting on network/disk | Reasonably bounded thread pool or virtual threads on Java 21+ | Downstream resources like connection pools must still be bounded |
| Sequential work per resource | Single-thread executor or dedicated sequential queue | One slow task makes subsequent tasks wait |
| Scheduled work | ScheduledExecutorService | Do not use repeated sleep calls to simulate a scheduler |
| Tasks with bounded latency and backlog capacity | ThreadPoolExecutor with bounded queue | Choose a clear rejection/backpressure policy |
| Small tasks that can be split and combined | ForkJoinPool or parallel stream when appropriate | Avoid long blocking in workers unless designed for it |

### 14.1. Virtual Threads in Modern Java

Starting in Java 21, you can use:

```java
ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor();
```

This executor creates a virtual thread for each task, rather than reusing a fixed group of platform threads. It fits many tasks with I/O wait time, but **is not a reason to remove resource limits**. For example, the number of database connections still needs to be bounded with a connection pool or semaphore.

Virtual threads do not change the goal of `Executor`: business code still submits tasks through an execution contract. They simply add a modern execution strategy.

Do not use virtual threads as a way to speed up purely CPU-bound tasks; the number of concurrent compute tasks is still bounded by CPU capacity.

## 15. Designing APIs That Accept Executor and Testing

A business class should accept an `Executor` via constructor or configuration method when execution policy needs to be decoupled:

```java
import java.util.concurrent.Executor;

final class ImageService {
    private final Executor executor;

    ImageService(Executor executor) {
        this.executor = executor;
    }

    public void resizeAsync(String imageId) {
        executor.execute(() -> resize(imageId));
    }

    private void resize(String imageId) {
        System.out.println("Resize " + imageId);
    }
}
```

Benefits:

- **Simple testing:** pass a direct executor to run tasks immediately on the test thread, without waiting for threads.
- **Flexible deployment:** the real application passes an executor backed by a thread pool or virtual threads.
- **Centralized resource management:** the place that creates the executor is responsible for configuration and shutdown.
- **Reduced coupling:** business classes do not depend on `ThreadPoolExecutor`, `Executors`, or specific thread creation logic.

However, a direct executor makes tasks run synchronously. If a test relies on asynchronous behavior, use an appropriate test executor and wait for results with a Future or latch; do not assume direct executor results fully reflect all concurrency characteristics of production.

You should also specify clearly whether an executor is shared among multiple components, who owns its lifecycle, and its task rejection policy. Do not let every service create its own unbounded pool without a shared resource budget.

## 16. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating a `Thread` for every request without bounds | Increases thread count, memory, and scheduling overhead | Use an executor with appropriate limits |
| Assuming `Executor.execute` is always asynchronous | A direct executor may run the task on the caller | Specify the execution contract clearly |
| Calling `run()` instead of `execute(task)` | Task runs immediately on the current thread, bypassing the executor | Submit the task via the executor when an execution policy is needed |
| Using `submit` but ignoring the Future | Task results or errors may be missed | Retain and handle the Future when results/errors matter |
| Calling `Future.get()` immediately after each submit | Reduces parallel execution capability | Submit the batch of tasks first, collect results afterward |
| Using a fixed pool with an unbounded queue for uncontrolled load | Backlog can grow to out-of-memory levels | Consider ThreadPoolExecutor with a bounded queue and rejection policy |
| Calling `shutdownNow()` and assuming tasks definitely stop | Interrupt is only a request; tasks may not cooperate | Write interrupt-responsive tasks and await termination |
| A consumer shutting down an executor owned elsewhere | Breaks other components sharing it | Clearly define the lifecycle owner |
| Modifying shared data after submit without synchronization | Race condition or visibility issue | Finalize data before submit, use an immutable snapshot, or synchronize |
| Using virtual threads without bounding database/network | Too many concurrent requests hitting downstream | Bound external resources with a semaphore/pool |
| Choosing a rejection policy that drops tasks without considering business logic | Loss of critical work | Choose an explicit error, retry, or backpressure policy |

## 17. Practice Exercises

**Exercise 1 — Decoupling tasks from threads.** Write an `InvoiceService` class that accepts an `Executor` via constructor and has a `generate(invoiceId)` method. Do not create a `Thread` inside the class. Try passing a direct executor and then a single-thread executor; observe the difference in execution threads.

**Exercise 2 — Runnable and Callable.** Write a `Runnable` that logs and a `Callable<Integer>` that calculates the total value of an order. Submit both via `ExecutorService`, and retrieve the Callable's result using a Future.

**Exercise 3 — Error handling and timeouts.** Create a Callable that can throw an exception. Use `Future.get(timeout, unit)` and handle `TimeoutException`, `ExecutionException`, and `InterruptedException`. Explain why a timeout does not automatically stop the task.

**Exercise 4 — Queue bounds.** Configure a `ThreadPoolExecutor` with two workers and a small-capacity queue. Submit more tasks than it can accept and observe `RejectedExecutionException`. Try `CallerRunsPolicy` and explain its impact on the caller.

**Exercise 5 — Lifecycle.** Write a function that stops an executor with `shutdown`, `awaitTermination`, `shutdownNow`, and interrupt restoration. Create a task that responds to interruption by exiting its loop when `Thread.currentThread().isInterrupted()` returns true.

**Exercise 6 — Choosing a strategy.** For three scenarios—CPU-bound image processing, calling multiple I/O-bound services, and running a periodic task—choose the appropriate executor type. State the resource limits and how to handle load exceeding acceptance capacity.

## 18. Key Takeaways

- **`Executor` decouples tasks from the execution mechanism**: callers submit a `Runnable`, and the executor decides how to run it.
- `Executor.execute` does not guarantee asynchrony; a task may run on the caller, an existing worker, or another thread.
- Use `Runnable` for tasks without a return value; use `Callable<V>` and `Future<V>` when a result, timeout, or cancellation is needed.
- `ExecutorService` manages lifecycle and task groups; the executor must be closed according to ownership with `shutdown`, waiting for termination, and requesting a stronger stop only when needed.
- Pool configuration must account for **worker count, queue, rejection policy, and backpressure**; a fixed pool with an unbounded queue can accumulate backlog.
- Executor provides memory consistency guarantees upon submit/execute; that does not replace synchronization for mutable state modifications after a task starts.
- Modern Java provides a virtual-thread-per-task executor, but downstream resource limits and clear lifecycle design are still necessary.
