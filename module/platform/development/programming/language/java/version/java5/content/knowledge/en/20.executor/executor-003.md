# ExecutorService and Executor Lifecycle

## 1. Why Is ExecutorService Lifecycle Management Necessary?

When an application needs to run multiple tasks concurrently, manually creating a `Thread` for each unit of work forces code to manage thread creation, work distribution, result retrieval, error handling, and thread termination itself. Java 5 introduced the **Executor Framework** in `java.util.concurrent` to decouple task description from execution mechanism.

**`ExecutorService`** extends `Executor`: beyond accepting tasks, it also provides `submit`, `Future`, group execution operations, and lifecycle management methods. This API remains foundational in modern Java, used in servers, batch processing, desktop applications, data pipelines, and background components.

This lesson belongs to the **Executor** chapter of the **JAVA_VERSION_JAVA5** module. The focus is on the lifecycle of `ExecutorService`: creating, submitting work, receiving results, stopping acceptance of new tasks, waiting for accepted tasks to finish, and handling cases that require emergency stopping.

After this lesson, you should be able to:

- Distinguish `execute`, `submit`, `invokeAll`, and `invokeAny`.
- Understand the role of `Future` and the exceptions when retrieving results.
- Choose when to call `shutdown`, `shutdownNow`, and `awaitTermination`.
- Handle interruption properly so tasks can stop cooperatively.
- Choose appropriate pool configurations, queues, and rejection policies.
- Avoid thread leaks, unbounded backlog growth, and deadlocks caused by nested task submission.

## 2. From Executor to ExecutorService

`Executor` is the minimal abstraction for submitting a `Runnable`:

~~~java
public interface Executor {
    void execute(Runnable command);
}
~~~

Calling `execute` asks the executor to run the task. The executor may use a separate thread, a pool, or even run the task on the calling thread; **the `Executor` interface makes no commitment to a specific implementation**.

`ExecutorService` extends that capability:

~~~java
public interface ExecutorService extends Executor {
    void shutdown();
    List<Runnable> shutdownNow();
    boolean isShutdown();
    boolean isTerminated();
    boolean awaitTermination(long timeout, TimeUnit unit)
        throws InterruptedException;
    // Ngoài ra còn có submit, invokeAll, invokeAny...
}
~~~

The snippet above illustrates the main methods, not the entire interface declaration.

`ExecutorService` provides two groups of responsibilities:

1. **Task execution:** accepts `Runnable` or `Callable`, manages queues and workers.
2. **Lifecycle management:** stops accepting new tasks, waits for accepted tasks, requests cancellation, and determines when the pool has terminated.

The workflow typically looks like:

~~~text
Tạo ExecutorService
        |
        v
Gửi Runnable / Callable
        |
        v
Tác vụ được xếp hàng hoặc chạy
        |
        v
Nhận kết quả / xử lý lỗi qua Future
        |
        v
shutdown() - ngừng nhận việc mới
        |
        v
awaitTermination() - chờ tác vụ hoàn tất
        |
        +---- hết thời gian ----> shutdownNow()
        |                              |
        v                              v
isTerminated()                  yêu cầu interrupt
~~~

**Ownership principle:** the component that creates and owns an `ExecutorService` is usually responsible for closing it. A method that merely borrows an executor managed by another component should not arbitrarily call `shutdown()` on that executor.

## 3. Creating ExecutorService with Common Factories

Java 5 provides the `Executors` utility class to create several common configurations:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService fixed = Executors.newFixedThreadPool(4);
ExecutorService single = Executors.newSingleThreadExecutor();
ExecutorService cached = Executors.newCachedThreadPool();
~~~

| Factory | Characteristics | Suitable When |
|---|---|---|
| `newFixedThreadPool(n)` | Maintains at most `n` active workers; uses a shared queue to hold waiting work | Worker count needs to be bounded and workload is relatively steady |
| `newSingleThreadExecutor()` | One worker processing one after another; tasks execute sequentially | A sequential processing thread is needed for a component |
| `newCachedThreadPool()` | Reuses idle workers, can create additional threads when demand increases | Short tasks arriving unevenly and thread growth is already controlled |

Factories help get started quickly, but **they do not automatically solve every resource-bounding problem**:

- `newFixedThreadPool` and `newSingleThreadExecutor` use an unbounded queue in their default configuration. If the long-term submission rate exceeds the processing rate, queued tasks and memory usage can grow continuously.
- `newCachedThreadPool` can create a very large number of workers when many tasks arrive together. If load spikes or tasks block for a long time, the thread count can exceed desired resource limits.
- The parameter `n` of a fixed pool is the maximum number of workers in that configuration, not the maximum number of waiting tasks.

For small examples or controlled loads, the factories remain convenient. For services with fluctuating loads, you should proactively choose the pool, queue, thread factory, and rejection policy.

## 4. Submitting Tasks with execute and submit

### execute: Submit Runnable, No Future Returned

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);

executor.execute(new Runnable() {
    public void run() {
        System.out.println("Đang xử lý nền");
    }
});
~~~

`execute(Runnable)` returns `void`. The caller does not receive a `Future` to wait for a result or individually cancel the task through that handle.

### submit: Submit Task and Receive Future

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.Future;

Future<String> future = executor.submit(new Callable<String>() {
    public String call() {
        return "Hoàn tất";
    }
});
~~~

`submit` has common forms:

- `submit(Runnable)`: returns `Future<?>`; when `get()` succeeds, the result is typically `null`.
- `submit(Runnable, result)`: returns `Future<T>` with the provided result value once the task completes.
- `submit(Callable<T>)`: returns `Future<T>` carrying the result returned by `call()`.

`Callable<T>` differs from `Runnable` in that `call()` returns a value and can declare checked exceptions:

~~~java
Callable<Integer> calculate = new Callable<Integer>() {
    public Integer call() throws Exception {
        return Integer.valueOf(20 + 22);
    }
};
~~~

### Quick Comparison

| Criterion | execute | submit |
|---|---|---|
| Input | `Runnable` | `Runnable` or `Callable<T>` |
| Return value | `void` | `Future` |
| Retrieving task result | Not via the execute call | `Future.get()` |
| Cancelling an individual task via returned handle | No | Can call `Future.cancel(...)` |
| Receiving exceptions via Future | No | Yes; `get()` throws `ExecutionException` if the task fails |

When using `execute`, exceptions are not wrapped in a `Future` returned to the caller; how errors are observed depends on the executor and the worker's exception-handling mechanism. With `submit`, errors inside the task are held in the future result and thrown as `ExecutionException` when `get()` is called.

Do not pick `execute` or `submit` merely because one form is shorter to write. Base the choice on whether the caller needs a handle for results, status, or cancellation.

## 5. Future: Tracking the Result of an Asynchronous Task

`Future<V>` represents a result that will be available in the future. It does not necessarily hold the result right when returned from `submit`.

Commonly used methods:

| Method | Meaning |
|---|---|
| `get()` | Waits for completion and retrieves the result |
| `get(timeout, unit)` | Waits at most the specified duration |
| `cancel(mayInterruptIfRunning)` | Requests cancellation of the task |
| `isCancelled()` | Checks whether it has been cancelled |
| `isDone()` | Checks whether the task has completed, failed, or been cancelled |

Example:

~~~java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() {
        return Integer.valueOf(6 * 7);
    }
});

try {
    Integer answer = future.get();
    System.out.println(answer); // 42
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    System.err.println("Tác vụ thất bại: " + cause);
}
~~~

`get()` is a potentially blocking operation. If the task has not finished yet, the calling thread will wait. Therefore, do not call `get()` right after every `submit` if the goal is to run multiple tasks in parallel; doing so can turn the processing chain sequential.

### Exceptions to Distinguish

- `InterruptedException`: the waiting thread was interrupted. Handle or propagate it; if caught and unable to propagate, typically restore the interrupt status with `Thread.currentThread().interrupt()`.
- `ExecutionException`: the task terminated due to an error; the root cause is usually retrieved via `getCause()`.
- `CancellationException`: the task was cancelled before or while waiting for the result.
- `TimeoutException`: the `get(timeout, unit)` call ran out of wait time before the task produced a result.

Example of bounded waiting:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try {
    String value = future.get(2, TimeUnit.SECONDS);
    System.out.println(value);
} catch (TimeoutException e) {
    future.cancel(true);
    System.out.println("Quá thời hạn chờ");
} catch (InterruptedException e) {
    future.cancel(true);
    Thread.currentThread().interrupt();
} catch (ExecutionException e) {
    System.err.println("Tác vụ lỗi: " + e.getCause());
}
~~~

**Waiting timeout does not automatically cancel the task.** If business requirements require stopping work after a timeout, the caller must proactively call `cancel(true)` or apply an appropriate cancellation policy.

## 6. invokeAll and invokeAny for Task Groups

`ExecutorService` also has methods to submit a group of `Callable` tasks:

- `invokeAll(tasks)` waits for all tasks in the collection to complete and returns the corresponding list of `Future` objects.
- `invokeAll(tasks, timeout, unit)` waits at most the specified time; tasks not yet completed when time expires are cancelled according to the API contract.
- `invokeAny(tasks)` returns the result of one task that completes successfully; the remaining tasks are cancelled once a successful result is obtained.
- `invokeAny(tasks, timeout, unit)` adds a wait time limit.

Example of `invokeAll`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;

static void runBatch(ExecutorService executor) throws InterruptedException {
    List<Callable<Integer>> jobs = new ArrayList<Callable<Integer>>();

    jobs.add(new Callable<Integer>() {
        public Integer call() {
            return Integer.valueOf(10);
        }
    });
    jobs.add(new Callable<Integer>() {
        public Integer call() {
            return Integer.valueOf(20);
        }
    });

    List<Future<Integer>> results = executor.invokeAll(jobs);

    for (Future<Integer> result : results) {
        try {
            System.out.println(result.get());
        } catch (ExecutionException e) {
            System.err.println(e.getCause());
        }
    }
}
~~~

`invokeAll` is a synchronous wait operation on the caller side: the method only returns when all tasks finish, or on timeout/interrupt depending on the overload used. The caller still needs to read each `Future` to retrieve results and handle errors.

Example of `invokeAny`:

This call can throw `InterruptedException` and `ExecutionException`, so place it inside a method that declares those two exceptions or handles them locally:

~~~java
static Integer runFirstSuccessful(
        ExecutorService executor,
        List<Callable<Integer>> jobs)
        throws InterruptedException, ExecutionException {
    return executor.invokeAny(jobs);
}
~~~

`invokeAny` fits when multiple tasks can produce the same kind of result and only one successful result is needed. It does not mean "take the first submitted task"; the result depends on which task completes successfully first.

Do not use `invokeAny` if all results must be collected or every individual error must be handled. Choose the API based on the business contract.

## 7. shutdown: Stopping New Work in an Orderly Manner

When the owning component no longer needs to submit additional tasks, call:

~~~java
executor.shutdown();
~~~

`shutdown()` is an **orderly shutdown** request:

1. The executor stops accepting new tasks.
2. Previously submitted tasks continue to be executed.
3. The call does not wait for all tasks to finish.
4. The executor transitions to terminated only after all accepted tasks have finished.

After `shutdown()`, submitting new tasks is usually rejected with `RejectedExecutionException`.

Example:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);

executor.submit(new Runnable() {
    public void run() {
        System.out.println("Công việc đã nhận");
    }
});

executor.shutdown();

System.out.println(executor.isShutdown()); // true
~~~

`isShutdown()` only indicates that shutdown has been requested (or the executor has been asked to stop immediately). It **does not** mean that all workers have stopped.

Use `shutdown()` when already-accepted work needs to finish, such as when an application shuts down a batch-processing component after stopping incoming requests.

## 8. awaitTermination: Waiting for the Executor to Finish

`awaitTermination(timeout, unit)` waits for the executor to terminate after a shutdown request has been made:

~~~java
executor.shutdown();

try {
    boolean finished =
        executor.awaitTermination(30, TimeUnit.SECONDS);

    if (finished) {
        System.out.println("Tất cả tác vụ đã kết thúc");
    } else {
        System.out.println("Hết thời gian chờ");
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

Result meanings:

- Returns `true`: the executor terminated within the wait time.
- Returns `false`: the wait time expired before the executor terminated.
- Throws `InterruptedException`: the waiting thread was interrupted.

`awaitTermination` **does not call shutdown itself**. If stopping has not been requested, you should not expect this method to close the pool on its own. A common pattern is to call `shutdown()` first and then `awaitTermination()`.

### Distinguishing the Three States

| Method | Meaning |
|---|---|
| `isShutdown()` | A shutdown or shutdownNow request has been received |
| `isTerminated()` | Shutdown has occurred and all tasks have finished |
| `awaitTermination(...)` | Waits until terminated, timed out, or interrupted |

An executor can have `isShutdown() == true` while `isTerminated() == false`, because accepted tasks are still running or waiting in the queue.

## 9. shutdownNow: Requesting an Early Stop

When faster stopping is needed, you can call:

~~~java
List<Runnable> notStarted = executor.shutdownNow();
~~~

`shutdownNow()` attempts to:

1. Stop accepting new tasks.
2. Request interruption of running workers.
3. Drain and return the list of tasks that have not started executing.

However, this is a **stop attempt**, not a forced kill command for all threads. A task may ignore interrupts, not check interrupt status, or be in an operation that does not respond to interruption. In that case, the executor may not terminate right away.

### Differences Between shutdown and shutdownNow

| Criterion | shutdown | shutdownNow |
|---|---|---|
| Accepting new tasks | Stops | Stops |
| Already-submitted and running tasks | Allowed to continue to completion | Requests interrupt |
| Waiting tasks | Continue to be executed | Removed from queue and returned |
| Waits for completion | Does not wait | Does not wait |
| Guarantees all tasks stop immediately | No | No |

`shutdownNow()` returns a `List<Runnable>` of tasks that had not started. For tasks submitted via `submit`, elements in the queue may be wrappers like `FutureTask`, not necessarily the exact original `Runnable` object that the application passed in.

You should not use `shutdownNow()` as the normal stopping mechanism for every pool closure. Prefer orderly shutdown, and only use shutdownNow when the wait time expires or application policy requires an emergency stop.

## 10. Interruption: Tasks Need to Cooperate to Stop

Executors usually ask workers to stop via interrupts. Tasks must have a way to respond to that signal.

For tasks waiting on an operation that can throw `InterruptedException`:

~~~java
Runnable task = new Runnable() {
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                doOneUnitOfWork();
                Thread.sleep(100);
            }
        } catch (InterruptedException e) {
            // Sleep đã nhận interrupt và xóa trạng thái interrupt.
            Thread.currentThread().interrupt();
            // Dọn dẹp tài nguyên cần thiết rồi kết thúc.
        }
    }
};
~~~

If there is no blocking operation, the task can check periodically:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    doOneUnitOfWork();
}
~~~

Tasks should break work into terminable steps, check the stop signal at reasonable boundaries, and release resources in `finally`.

### Do Not Swallow InterruptedException

The following snippet is a design error:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException e) {
    // Bỏ qua hoàn toàn.
}
~~~

When catching `InterruptedException`, the interrupt status has usually been cleared. If the exception cannot be propagated outward, restore the signal:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

In some high-level APIs, you may perform cleanup and return; the key is not to silently lose the stop signal. If a method can declare `throws InterruptedException`, propagating the exception up to the caller is usually the clearest option.

### Future.cancel(true) Is Also Only an Interrupt Request

`future.cancel(true)` requests cancellation and permits interrupting the task if it is running. It cannot guarantee stopping an uncooperative task. With `cancel(false)`, interrupting the running thread is not requested; the task may continue until it finishes on its own.

After cancellation, `Future.get()` may throw `CancellationException`. Do not assume `cancel(true)` means all side effects of the task have been rolled back.

## 11. Safe ExecutorService Shutdown Pattern

A common helper is to request normal shutdown, wait for a period of time, and only then request shutdownNow:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ExecutorShutdown {

    private ExecutorShutdown() {
    }

    public static void shutdownAndAwaitTermination(
            ExecutorService pool) {

        pool.shutdown();

        try {
            if (!pool.awaitTermination(60, TimeUnit.SECONDS)) {
                pool.shutdownNow();

                if (!pool.awaitTermination(60, TimeUnit.SECONDS)) {
                    System.err.println("Executor chưa kết thúc");
                }
            }
        } catch (InterruptedException e) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

This pattern has the following steps:

1. `shutdown()` to stop accepting new work and give accepted tasks a chance to complete.
2. `awaitTermination` waits for the first timeout period.
3. If not finished, `shutdownNow()` requests interruption and removes waiting tasks.
4. Wait one more time to determine whether the executor has terminated.
5. If the managing thread is interrupted, request immediate stop and restore interrupt status.

If after the second wait it still has not terminated, the application needs to record that status and decide how to proceed. Do not declare that the pool has stopped when `awaitTermination` returns `false`.

### Using the Helper in finally

~~~java
ExecutorService executor = Executors.newFixedThreadPool(3);

try {
    executor.submit(new Runnable() {
        public void run() {
            performWork();
        }
    });
} finally {
    ExecutorShutdown.shutdownAndAwaitTermination(executor);
}
~~~

`finally` ensures both the normal exit path and exception exit paths go through the executor closing step. If the executor is owned by a container or another component, the borrowing component must not close it itself; the helper must be called where lifecycle ownership actually resides.

## 12. Complete Example: Submit, Retrieve Result, and Close Pool

The following example compiles with Java 5 syntax. It submits a `Callable`, retrieves the result via `Future`, and closes the executor in `finally`:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ExecutorLifecycleDemo {

    private static String buildReport() {
        return "Báo cáo đã sẵn sàng";
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Future<String> report = executor.submit(
                new Callable<String>() {
                    public String call() {
                        return buildReport();
                    }
                }
            );

            try {
                System.out.println(report.get());
            } catch (InterruptedException e) {
                report.cancel(true);
                Thread.currentThread().interrupt();
            } catch (ExecutionException e) {
                System.err.println(
                    "Không tạo được báo cáo: " + e.getCause()
                );
            }
        } finally {
            ExecutorShutdown.shutdownAndAwaitTermination(executor);
        }
    }
}
~~~

In the example:

- `submit` returns `Future<String>`.
- `get` waits for the result and can report interruption or task error.
- When the main thread is interrupted while waiting, it requests cancelling the task and restores the interrupt status.
- The `finally` block closes the executor whether the flow succeeds or encounters an exception.
- The helper uses orderly shutdown first and only requests immediate stopping when necessary.

If the application needs to continue serving requests after each task, do not create and close a pool per request. Let a longer-lived component own the pool and close it when that component stops.

## 13. Configuring ThreadPoolExecutor When Resource Control Is Needed

`Executors` factories fit common needs. When you need to bound the queue, worker count, and rejection policy, you can configure `ThreadPoolExecutor` directly.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor pool = new ThreadPoolExecutor(
    2,                          // corePoolSize
    4,                          // maximumPoolSize
    60L,                        // keepAliveTime
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(100)
);
~~~

Key parameters:

| Component | Meaning |
|---|---|
| `corePoolSize` | Number of core workers maintained by the pool per executor policy |
| `maximumPoolSize` | Upper limit on worker count |
| `keepAliveTime` | Time workers above core can remain idle before being removed |
| `TimeUnit` | Unit of keep-alive |
| `BlockingQueue<Runnable>` | Queue holding waiting tasks |
| `ThreadFactory` | Creates new threads for the pool |
| `RejectedExecutionHandler` | Decides handling when new tasks cannot be accepted |

With a bounded queue such as `ArrayBlockingQueue<Runnable>(100)`, the pool can create additional workers above `corePoolSize` when the queue is full, up to `maximumPoolSize`. If the queue is full and the maximum worker count has been reached, the rejection policy is applied.

### Understanding ThreadPoolExecutor Task Acceptance Order

With a standard configuration, the general flow is:

1. If the number of running workers is less than `corePoolSize`, the executor can create a new worker for the task.
2. Once core is reached, the executor tries placing the task into the queue.
3. If the queue cannot accept more, the executor tries creating workers up to `maximumPoolSize`.
4. If no worker can be added, the task is rejected according to `RejectedExecutionHandler`.

Therefore, `maximumPoolSize` is not always used immediately when a new task arrives. The queue and acceptance order determine when the pool grows workers.

### Choosing a Bounded Queue

A bounded queue gives the system a backlog control point. When load exceeds processing capacity, the application must have a clear policy: reject, run on the caller, record for retry, or throttle submission rate.

Do not pick a queue capacity arbitrarily. Too large a queue increases latency and retains many objects in memory; too small a queue can cause frequent rejections. Choose based on processing time, arrival rate, memory limits, and latency requirements.

## 14. Task Rejection Policies

When the pool has shut down or cannot accept more work due to worker and queue limits, the executor applies `RejectedExecutionHandler`.

Common built-in policies:

| Policy | Behavior | Notes |
|---|---|---|
| `AbortPolicy` | Throws `RejectedExecutionException` | Default; caller can handle rejection explicitly |
| `CallerRunsPolicy` | Runs the task on the calling thread if the executor is not shut down | Creates natural backpressure but slows down the caller |
| `DiscardPolicy` | Drops the rejected task | Only suitable when task loss is acceptable |
| `DiscardOldestPolicy` | Drops the task at the head of the queue and retries submitting the new task | May lose old work; must be evaluated carefully |

Example caller-runs configuration:

~~~java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    2,
    4,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(50),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
~~~

`CallerRunsPolicy` can reduce producer speed because the submitting thread itself must execute the task. However, once the executor has shut down, this handler does not run the task on the caller; the task is dropped according to the policy contract.

For work that must not be lost, avoid using `DiscardPolicy` or `DiscardOldestPolicy` unless there is a corresponding mechanism for persistence, error reporting, and retry. The rejection policy is part of the reliability contract, not just a performance-tuning parameter.

## 15. ThreadFactory: Naming and Controlling Workers

A `ThreadFactory` can be supplied to name threads, set daemon status, or attach needed properties:

~~~java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

final class NamedThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger(1);
    private final String prefix;

    NamedThreadFactory(String prefix) {
        this.prefix = prefix;
    }

    public Thread newThread(Runnable task) {
        Thread thread = new Thread(
            task,
            prefix + "-" + sequence.getAndIncrement()
        );
        return thread;
    }
}
~~~

Using it in a pool:

~~~java
ThreadPoolExecutor pool = new ThreadPoolExecutor(
    2,
    4,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<Runnable>(50),
    new NamedThreadFactory("report-worker"),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Thread names are useful when reading thread dumps, logs, and diagnosing hung tasks. Do not arbitrarily set all workers as daemon threads just to let the JVM exit faster: daemon threads can be terminated when the JVM exits without completing work or cleanup. For tasks that must complete, close the executor properly according to its lifecycle.

## 16. Deadlock and Starvation When Submitting Nested Tasks

A subtle bug occurs when a task running in a pool submits another task to the same pool and then waits on `Future.get()`.

Example with a single-worker pool:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<Integer> outer = executor.submit(new Callable<Integer>() {
    public Integer call() throws Exception {
        Future<Integer> inner = executor.submit(new Callable<Integer>() {
            public Integer call() {
                return Integer.valueOf(42);
            }
        });

        return inner.get();
    }
});
~~~

The sole worker is running `outer`. It submits `inner` to the same executor and waits on `inner.get()`. But `inner` must wait for an idle worker to run, while the worker is not idle because it is waiting on `inner`. This is starvation/deadlock caused by resource dependency within the same pool.

How to avoid it:

- Do not synchronously wait for another task that requires the same pool when the pool lacks sufficient workers.
- Split dependent stages into a non-blocking pipeline, or use a separate executor with clearly calculated resource limits.
- If possible, perform the subtask directly inside the parent task instead of re-submitting and waiting.
- Design pool and queue limits based on the task dependency graph, not solely on CPU count.

Increasing the worker count may mask the bug under some test loads, but it is not a general solution if nested task chains are unbounded.

## 17. Lifecycle Design Principles

### A Component Should Have One Clear Pool Owner

If a service creates a pool at initialization, that service must close the pool when stopping. Request-handling methods only use the pool to submit work and do not call shutdown after each request.

### Do Not Create a Pool for Each Small Task

Repeatedly creating and destroying workers has overhead and makes resource control harder. Reuse an executor whose lifecycle matches the using component.

### Always Bound the Wait When Closing

`awaitTermination` with a timeout lets the application transition from graceful shutdown to an emergency stop policy. Do not wait indefinitely if the process needs a clear shutdown deadline.

### Record Rejected or Unstarted Tasks

If tasks are important, there must be a way to observe `RejectedExecutionException`, cancellation results, and the list returned from `shutdownNow`. Do not treat calling `shutdownNow` as having finished handling all remaining queued work.

### Do Not Use Forced Thread-Termination Mechanisms

Current design relies on cooperative shutdown, interruption, locks, and abstractions in `java.util.concurrent`. Do not use forced thread termination to replace controlled executor lifecycles.

## 18. Self-Check Exercises

### Exercise 1 — Distinguishing shutdown and terminated

After calling `executor.shutdown()`, `executor.isShutdown()` returns `true` while `executor.isTerminated()` returns `false`. Is that contradictory?

**Answer:** No. `shutdown()` only stops accepting new tasks; already-accepted tasks may still be running or waiting. Only when all have finished does the executor become terminated.

### Exercise 2 — Does Future.get Make the Task Run?

A program calls `Future<String> f = executor.submit(task);` and immediately calls `f.get()`. What happens?

**Answer:** `get()` waits for the result if the task has not completed yet. The task is still executed by the executor; the caller blocks until a result is available, it is interrupted, it is cancelled, or the task fails. Calling `get()` immediately after each submit can make the caller lose parallel processing benefits.

### Exercise 3 — Does Timeout Automatically Cancel the Task?

`future.get(1, TimeUnit.SECONDS)` throws `TimeoutException`. Has the task definitely stopped?

**Answer:** No. The timeout only bounds the wait time of the `get` call. To request cancellation, the caller must call `future.cancel(true)` and the task must cooperate with interruption.

### Exercise 4 — Unstarted Tasks on shutdownNow

`shutdownNow()` returns a `List<Runnable>`. Can you assume each element is the exact original `Runnable` object passed to `submit`?

**Answer:** No. `submit` usually wraps the task in an object such as `FutureTask`. The returned list contains unstarted waiting tasks in the representation the executor held in the queue; it is not guaranteed to be the exact original object.

### Exercise 5 — Choosing a Factory

A service has four workers processing short tasks with steady load, and does not need sequential ordering. Which factory is a reasonable starting choice? If the backlog can grow without limit, what needs to be considered?

**Answer:** `newFixedThreadPool(4)` is a simple choice to start with. However, this factory uses an unbounded queue; if the submission rate exceeds the processing rate, you need to configure `ThreadPoolExecutor` with a bounded queue and an appropriate rejection policy.

### Exercise 6 — Restoring Interruption

A `Runnable.run()` method calls `Thread.sleep(1000)` and catches `InterruptedException`. If it does not propagate the exception outward, what should be done when an interrupt is received?

**Answer:** Perform necessary cleanup, restore the status with `Thread.currentThread().interrupt()` if not continuing to handle the interrupt, and then terminate or return control to a responsible layer. Do not swallow the signal.

### Exercise 7 — Deadlock in a Single-Worker Pool

A task running in `newSingleThreadExecutor()` submits a subtask to the same executor and then calls `get()` on the subtask's Future. Why can it hang forever?

**Answer:** The sole worker is occupied by the parent task waiting for the result; the subtask sits in the queue, but there is no free worker to run it. Avoid waiting on tasks that depend on the same pool resource.

## 19. Takeaways When Applying in Modern Java

`ExecutorService` decouples **submitting work** from **managing threads**, while providing `Future` to track results and APIs to manage lifecycle. `shutdown()` stops accepting new work while giving accepted tasks a chance to complete; `awaitTermination()` performs a bounded wait; `shutdownNow()` requests interruption and returns unstarted tasks but does not guarantee forcibly terminating all workers.

Clearly identify who owns the executor, always close pools at the right lifecycle boundary, handle `InterruptedException` responsibly, and bound backlogs when load can grow. Use `ThreadPoolExecutor` with a queue and rejection policy when resource control is needed; use `Future` to retrieve results/errors and avoid nested waiting that causes starvation. These principles of the Executor Framework from Java 5 remain just as valuable in modern Java.
