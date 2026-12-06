# Single-Thread and Fixed-Thread-Pool Executor Characteristics

## 1. Context and Objectives

Since Java 5, the `java.util.concurrent` package has provided `Executor`, `ExecutorService`, `Future`, and factories in `Executors` to decouple **submitting work** from **how work is executed**. These APIs remain foundational in modern Java: applications can submit tasks without manually creating, managing, and terminating individual `Thread` objects.

Two commonly used basic executor types are:

- **Single-thread executor** — `Executors.newSingleThreadExecutor()`: processes sequentially, with at most one active task at any time.
- **Fixed-thread-pool executor** — `Executors.newFixedThreadPool(n)`: uses at most `n` worker threads; multiple tasks can run concurrently.

The difference is not only in the thread count. The two types also differ in queue handling, concurrency level, completion order, behavior when a task fails, and resource limits.

After this lesson, you can:

- Choose a single-thread or fixed-thread-pool executor according to processing requirements.
- Distinguish submission order, start order, and completion order.
- Understand why an unbounded queue can increase memory usage when load exceeds processing capacity.
- Manage results and exceptions using `submit()`, `Future`, and `execute()`.
- Close executors properly and choose a task rejection strategy when load control is needed.

## 2. Executor Decouples Where Work Is Submitted from Where Work Runs

Without an executor, application code might create threads directly:

~~~java
Thread worker = new Thread(() -> doWork());
worker.start();
~~~

Every time a `Thread` is created this way, the application must take responsibility for lifecycle management, thread limits, error propagation, and result coordination itself. As task volume grows, uncontrolled thread creation can consume stack memory, OS resources, and context-switching time.

With `ExecutorService`, submission code describes **what needs to be done**:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();
executor.execute(() -> doWork());
executor.shutdown();
~~~

The executor decides **on which thread and when a task runs** according to its policy. `execute(Runnable)` does not require the caller to manually create a thread for each task.

| Component | Role |
| --- | --- |
| `Executor` | Basic contract accepting a `Runnable` for execution. |
| `ExecutorService` | Extends `Executor`, manages lifecycle, accepts `Callable`/`Runnable` via `submit`, returns `Future`, and supports shutdown. |
| `Executors` | Factory class creating common executors such as single-thread and fixed-thread pools. |
| `Thread` | Actual execution thread. The executor manages worker threads for the application. |
| `Runnable` | Task returning no result through the return type of `run()`. |
| `Callable<V>` | Task with a result of type `V` that can throw checked exceptions. |
| `Future<V>` | Represents a result receivable later, allowing waiting, cancelling, or checking task status. |

## 3. Single-Thread Executor: Sequential Processing

Creating a single-thread executor:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();
~~~

This executor uses one worker thread to process tasks through a shared queue. Tasks are executed **sequentially**, with no more than one task active at the same time. If the worker terminates due to an error while running a task before the executor shuts down, a new worker is created to execute subsequent tasks.

Example:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class SingleThreadExecutorDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        executor.execute(() ->
                System.out.println("Task A: " + Thread.currentThread().getName()));
        executor.execute(() ->
                System.out.println("Task B: " + Thread.currentThread().getName()));
        executor.execute(() ->
                System.out.println("Task C: " + Thread.currentThread().getName()));

        executor.shutdown();
    }
}
~~~

The three tasks are queued into the executor in submission order. They run one after another; the next task only starts after the previous task finishes. The default worker name typically looks like `pool-...-thread-1`, but you should not rely on the default name as an application contract.

### When Is It Appropriate?

- Serializing write operations to a resource that needs single-threaded processing.
- Processing events in arrival order within a component.
- Running tasks with internal state that is not safe under concurrent access by multiple threads, provided all relevant accesses go through this executor.
- Simplifying coordination when parallelization is unnecessary.

**Limitation:** a single-thread executor only serializes tasks submitted through that executor itself. Another thread in the application can still access the same resource; if multiple access paths exist, a unified synchronization design is still needed.

## 4. Fixed-Thread-Pool Executor: Bounded Concurrent Processing

Creating a fixed thread pool:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
~~~

The executor uses a worker group with a fixed size of `4`. At any time, at most four tasks can execute concurrently; tasks without an available worker wait in a shared queue.

Example:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FixedThreadPoolDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);

        for (int i = 1; i <= 8; i++) {
            int taskId = i;
            executor.execute(() -> {
                System.out.printf(
                        "Task %d chạy trên %s%n",
                        taskId,
                        Thread.currentThread().getName());
            });
        }

        executor.shutdown();
    }
}
~~~

With three workers and eight tasks, at most three tasks run at the same time. The remaining tasks wait until a worker becomes free. Actual log line order can vary due to OS scheduling and each task's duration.

### When Is It Appropriate?

- Processing many independent tasks that can run concurrently.
- Limiting the number of tasks simultaneously using CPU, connections, or bounded resources.
- Running a batch of background tasks with a relatively steady workload.
- Increasing throughput when work can be subdivided and does not need to be processed entirely sequentially.

The worker count should be chosen based on workload characteristics and actual resources. There is no single fixed number suitable for every application. CPU-bound tasks, I/O-bound tasks, connection limits, and wait times have different demands.

## 5. Direct Comparison of the Two Executor Types

| Characteristic | `newSingleThreadExecutor()` | `newFixedThreadPool(n)` |
| --- | --- | --- |
| Active workers | One worker at a time. | Up to `n` workers. |
| Concurrent tasks | At most one. | At most `n`. |
| Task execution | Sequential. | Can be parallel. |
| Default queue | Unbounded. | Unbounded, shared across workers. |
| Task retrieval order | Processed sequentially in queue submission order. | FIFO queue; multiple workers process concurrently so completion order is not guaranteed. |
| Resources | Concurrency bounded to one task. | Concurrency bounded to `n` tasks. |
| Best suited for | Serializing work. | Increasing throughput for independent work. |
| High-load risk | Waiting queue can grow large. | Waiting queue can grow large despite fixed worker count. |

Both factories create an `ExecutorService`. When using them, application code should depend on the `ExecutorService` contract rather than assuming internal JDK implementation details.

If `n = 1`, `newFixedThreadPool(1)` also has at most one active worker and tasks are processed sequentially. However, `newSingleThreadExecutor()` carries a specific API guarantee: the returned executor **cannot be reconfigured to use more threads**. When you need to choose the queue, worker limits, `ThreadFactory`, or rejection policy yourself, construct `ThreadPoolExecutor` directly instead of casting factory results and depending on internal implementation classes.

The `n` parameter of `newFixedThreadPool(n)` must be greater than 0; an invalid value causes the factory to throw `IllegalArgumentException`.

### Why Does a Fixed Pool Not Mean Bounding Total Tasks?

`newFixedThreadPool(n)` limits **the worker count**, not the number of waiting tasks. This factory uses an unbounded queue. If the system receives tasks faster than workers can process them, the number of items in the queue can grow continuously and eventually exhaust memory.

For example, if 1,000 tasks are submitted per second while the worker group completes only 600 tasks per second, waiting work tends to grow by roughly 400 tasks per second during that load phase. Increasing the worker count can help in some cases, but if downstream resources are already saturated, adding workers makes overload worse.

**Limiting thread count does not equal backpressure.** When you also need to limit waiting tasks, you must use an executor configuration with a bounded queue or another load-throttling mechanism.

## 6. Submission Order, Start Order, and Completion Order

These three concepts are not the same:

1. **Submission order:** the order in which the caller invokes `execute` or `submit`.
2. **Start order:** the time when each worker actually begins running a task.
3. **Completion order:** the order in which tasks finish.

With a single-thread executor, because there is only one active task and the queue processes sequentially, tasks execute one by one in submission order. The second task cannot finish before the first task if they sit in the same queue and no cancellation alters progress.

With a fixed thread pool having multiple workers, the queue takes tasks in FIFO order, but workers process them concurrently. An earlier-submitted task may run longer and finish after a later-submitted task:

~~~text
Thứ tự gửi:       A --------> B --------> C --------> D

Worker 1:         [----- A chạy lâu -----]
Worker 2:                    [B xong]
Worker 3:                              [C xong]
Hàng đợi:                                      [D chờ worker]

Thứ tự hoàn tất có thể là B, C, A, D.
~~~

The diagram only illustrates the possibility of completing out of submission order. You must not rely on the log order from a single run to conclude that the executor always preserves a fixed completion order.

If results must be processed in submission order, store each `Future` at its original position and call `get()` in that order, or design a separate result-aggregation step. Waiting in order may cause the caller to block on a slow task even though later tasks have already finished.

## 7. `execute()` and `submit()` in an Executor

`execute(Runnable)` submits a task that does not require receiving a result via a `Future`:

~~~java
executor.execute(() -> updateCache());
~~~

`submit(...)` submits a `Runnable` or `Callable<V>` and returns `Future<?>`/`Future<V>`:

~~~java
Future<Integer> future = executor.submit(() -> 40 + 2);
Integer result = future.get(); // 42
~~~

| API | Input | Call Return | How Task Errors Are Received |
| --- | --- | --- | --- |
| `execute(Runnable)` | `Runnable` | No `Future`. | Unchecked errors may escape the worker when running the task. |
| `submit(Runnable)` | `Runnable` | `Future<?>`. | Errors are stored in `Future`; inspect via `get()`. |
| `submit(Callable<V>)` | `Callable<V>` | `Future<V>`. | Result or exception is stored; `get()` throws `ExecutionException` if the task fails. |

Example of collecting a result:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class SubmitFutureDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Callable<Integer> calculate = () -> 21 * 2;
            Future<Integer> future = executor.submit(calculate);

            try {
                System.out.println(future.get()); // 42
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Luồng chờ bị interrupt", e);
            } catch (ExecutionException e) {
                throw new IllegalStateException("Tác vụ thất bại", e.getCause());
            }
        } finally {
            executor.shutdown();
        }
    }
}
~~~

`Future.get()` waits for the result if the task has not finished. If the waiting thread is interrupted, `get()` throws `InterruptedException`; restore the interrupt status with `Thread.currentThread().interrupt()` when not handling that signal further.

### Differences in Exceptions Between `execute` and `submit`

With `ThreadPoolExecutor` used by common factories:

- A `Runnable` submitted via `execute` throwing an unchecked exception can cause the worker to terminate abnormally. The executor replaces the worker as needed to continue processing work.
- A task submitted via `submit` is wrapped in the result-storing mechanism of `FutureTask`. Task exceptions are held in the `Future`; the worker typically continues being used to process subsequent tasks.

Therefore, do not assume a failing task always stops the executor. Proactively inspect `Future.get()` or design an error-recording mechanism for fire-and-forget tasks.

## 8. Unbounded Queues and Load Control

The two factories:

~~~java
Executors.newSingleThreadExecutor();
Executors.newFixedThreadPool(4);
~~~

both use unbounded queues per these factories' contracts. If incoming load grows continuously, the executor can accept more tasks than it can process. Consequences include:

- Increased queue wait time.
- Increased heap usage because tasks and data are retained in the queue.
- Increased latency from request arrival to processing start.
- Risk of `OutOfMemoryError` if the queue grows beyond available memory.

### Using `ThreadPoolExecutor` When a Bounded Queue Is Needed

When you need to limit the backlog, you can create an executor directly with a bounded queue:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,                         // corePoolSize
        4,                         // maximumPoolSize
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
~~~

In the example, at most four workers are active and the queue holds at most 200 waiting tasks. When no more can be accepted, the `AbortPolicy` policy throws `RejectedExecutionException`. The application must handle rejection according to business requirements: return an error, retry with bounds, slow down ingestion, or route to another channel.

Some standard rejection policies:

| Policy | Behavior |
| --- | --- |
| `AbortPolicy` | Throws `RejectedExecutionException` for rejected tasks. |
| `CallerRunsPolicy` | Caller runs the task itself if the executor is not shut down; can create a submission throttling effect. |
| `DiscardPolicy` | Drops the rejected task without reporting an error. |
| `DiscardOldestPolicy` | Removes the task at the head of the queue and retries submitting the new task. |

Do not choose a policy merely because it avoids throwing exceptions. `DiscardPolicy` and `DiscardOldestPolicy` can lose work; `CallerRunsPolicy` can make tasks run directly on the request thread, changing latency or execution context. The policy must match the importance and retryability of the task.

## 9. Lifecycle: shutdown, Waiting for Termination, and Cancellation

An executor holds worker threads and can keep the JVM alive after tasks complete. Therefore, the application must manage the lifecycle explicitly.

| Method | Meaning |
| --- | --- |
| `shutdown()` | Stops accepting new tasks; already-submitted tasks continue to be processed. |
| `shutdownNow()` | Attempts to stop running tasks via interrupt and returns the list of waiting tasks that have not started. Does not guarantee running tasks stop immediately. |
| `awaitTermination(timeout, unit)` | Waits for the executor to terminate within a deadline; returns `true` if terminated. |
| `isShutdown()` | Checks whether shutdown has started. |
| `isTerminated()` | Checks whether all tasks have terminated after shutdown. |

Example of closing an executor with a deadline:

~~~java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ShutdownDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        try {
            executor.submit(() -> processBatch());
        } finally {
            executor.shutdown();
            try {
                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    List<Runnable> notStarted = executor.shutdownNow();
                    System.out.println("Chưa bắt đầu: " + notStarted.size());
                    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                        System.err.println("Executor chưa dừng hoàn toàn");
                    }
                }
            } catch (InterruptedException e) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }

    private static void processBatch() {
        // Xử lý công việc
    }
}
~~~

`shutdownNow()` typically sends interrupts to workers. Tasks need to cooperate by checking interrupt status or handling `InterruptedException` properly. Do not use loops that ignore interrupts, as that can prevent the application from stopping.

### `try-with-resources` in Modern JDKs

Since Java 19, `ExecutorService` implements `AutoCloseable`, so it can be managed with `try-with-resources`:

~~~java
try (ExecutorService executor = Executors.newFixedThreadPool(4)) {
    executor.submit(() -> processBatch());
}
~~~

Closing an executor this way performs an orderly shutdown and waits for submitted tasks to finish. If the project still runs on JDKs older than Java 19, use `shutdown()` and `awaitTermination()` following the pattern above. Either way, a task stuck indefinitely can still make closing wait a long time; timeouts and interrupt support must be designed for long-running work.

## 10. Creating Named and Properly Configured Workers

Both factories have overloads accepting a `ThreadFactory`. Use it to name workers, set up uncaught error handling, or configure appropriate thread attributes:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sequence = new AtomicInteger();
ThreadFactory factory = task -> {
    Thread thread = new Thread(
            task, "report-worker-" + sequence.incrementAndGet());
    thread.setUncaughtExceptionHandler((worker, error) ->
            System.err.println(worker.getName() + ": " + error));
    return thread;
};

ExecutorService executor = Executors.newFixedThreadPool(4, factory);
~~~

Thread names make logs and thread dumps easier to read. However, a worker's handler does not replace reading exceptions in the `Future` of tasks submitted via `submit()`, because those exceptions are normally stored in the `Future` rather than escaping the worker.

Do not set workers as daemon threads just to avoid managing shutdown. The executor still needs to be closed properly; daemon threads can be terminated when the JVM exits and lose incomplete work.

## 11. Memory Guarantees When Submitting and Retrieving Results

`ExecutorService` also defines a useful memory effect:

- Actions in a thread **before submitting** a `Runnable` or `Callable` happen-before the actions of that task.
- Actions of the task happen-before another thread successfully retrieves the result via `Future.get()`.

Example:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FutureVisibilityDemo {
    static final class Request {
        String value;
    }

    public static void main(String[] args) throws Exception {
        Request request = new Request();
        request.value = "ready";

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<String> result = executor.submit(() -> request.value);
            System.out.println(result.get()); // ready
        } finally {
            executor.shutdown();
        }
    }
}
~~~

The write `request.value = "ready"` occurs before submitting the task; the task reads after being executed and therefore sees the configured value. When the caller successfully retrieves the result with `get()`, the actions inside the task are also published to the caller under the memory contract of `ExecutorService`.

This guarantee does not make every operation on a shared object safe throughout its lifecycle. If multiple tasks or multiple threads modify `request.value` concurrently after submission, proper synchronization design is still required.

## 12. Choosing Thread Count and Executor Type

You should not pick worker count using a single formula. Consider:

| Work Characteristic | Guidance |
| --- | --- |
| Tasks must run one by one to protect a single state flow | `newSingleThreadExecutor()`. |
| Many independent tasks needing concurrent execution with bounded workers | `newFixedThreadPool(n)`. |
| CPU-bound tasks | Start with worker count near available processor cores and measure actual load; increasing excessively can cause CPU contention. |
| I/O-bound tasks | May need more workers than cores, but must respect connection limits, target services, and queue limits. |
| Incoming traffic may exceed processing capacity | Use a bounded queue and an appropriate rejection/backpressure policy instead of relying solely on an unbounded-queue factory. |
| Tasks need results or error reporting to the caller | Use `submit()` and handle `Future`. |
| Background tasks needing no return value yet requiring error tracking | Can use `execute()` with an explicit error-logging mechanism, or `submit()` and monitor `Future`. |

If tasks share state, evaluate thread safety before increasing worker count. A fixed pool increases parallel execution capability, but does not automatically make `ArrayList`, `HashMap`, or mutable business objects thread-safe.

## 13. Common Misconceptions

1. **"A fixed pool has a fixed thread count, so the number of waiting tasks is also bounded."** False. The factory uses an unbounded queue; a fixed worker count does not bound the backlog.
2. **"A fixed pool completes in submission order."** False. Multiple workers run concurrently; a shorter task can finish before an earlier-submitted task.
3. **"A single-thread executor guarantees all tasks always run on the exact same Thread object throughout its lifecycle."** Do not rely on that. The worker can be replaced after terminating abnormally.
4. **"If a task throws an exception, the executor shuts down automatically."** False. The executor usually continues accepting and processing tasks; worker behavior depends on whether submission used `execute` or `submit`.
5. **"shutdownNow() definitely stops all tasks."** False. It attempts to interrupt; tasks must cooperate with the cancellation mechanism.
6. **"Calling submit means the result has already been handled."** False. `submit()` returns a `Future`; the caller must wait or check the result when needed.
7. **"Having an executor means shared data needs no synchronization."** False. A fixed pool can run multiple tasks simultaneously; shared state still needs protection.
8. **"ThreadFactory uncaught exception handler catches every error from submit."** False. Exceptions from tasks submitted via `submit` are typically stored in `Future`; `get()` must be checked.

## 14. Self-Check Exercises

**Question 1.** Five tasks are submitted to `newSingleThreadExecutor()`. What is the maximum number of tasks executed concurrently?

**Answer:** One. Tasks are processed sequentially by one worker at a time.

**Question 2.** Ten tasks are submitted to `newFixedThreadPool(3)`. What is the maximum number of tasks running concurrently?

**Answer:** Three. Remaining tasks wait in the shared queue.

**Question 3.** A fixed pool has three workers and three tasks A, B, and C are submitted in that order. Is A guaranteed to complete before B and C?

**Answer:** No. They can run concurrently; differing processing times mean completion order can differ from submission order.

**Question 4.** Why can `newFixedThreadPool(4)` still consume a lot of memory when incoming load keeps increasing?

**Answer:** Because the default queue is unbounded. Worker count is bounded at four, but waiting task count is configurationally unbounded.

**Question 5.** When a `Callable<Integer>` throws an exception and is submitted with `submit`, where does the caller receive the error?

**Answer:** When calling `Future.get()`, the caller receives `ExecutionException`; the root cause can be retrieved via `getCause()`.

**Question 6.** Does `shutdownNow()` guarantee that a task ignoring interrupts will stop?

**Answer:** No. This is a best-effort stop request; the task must cooperate with interrupts or have its own cancellation mechanism.

**Question 7.** When you need to limit the number of waiting tasks, what should you configure?

**Answer:** Create a `ThreadPoolExecutor` with a bounded queue, such as `ArrayBlockingQueue`, and choose an appropriate `RejectedExecutionHandler`.

## Key Takeaways

`newSingleThreadExecutor()` executes sequentially with at most one active task; `newFixedThreadPool(n)` allows at most `n` tasks to run concurrently. Both factories use unbounded queues, so **limiting workers is not limiting waiting load**. Multi-threaded executors do not guarantee completion order and do not automatically protect shared state. Choose `execute` or `submit` according to result requirements, observe errors via `Future`, close executors with `shutdown`/`awaitTermination` or `try-with-resources` on JDK 19+, and use a bounded queue when backlog control is needed.

### References

- [Java SE API — `Executors.newSingleThreadExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html#newSingleThreadExecutor()): single-worker executor characteristics and sequential execution.
- [Java SE API — `Executors.newFixedThreadPool`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html#newFixedThreadPool(int)): fixed worker count and shared queue.
- [Java SE API — `ExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, shutdown, lifecycle, and memory consistency effects.
- [Java SE API — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): queues, thread factories, and rejection policies.
- [Java SE API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): retrieving results, cancellation, and task status.
