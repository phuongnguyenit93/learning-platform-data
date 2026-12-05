# Factory Executors Provided by Executors

## 1. Why Are Executors Needed?

When an application needs to run many tasks, manually creating a `Thread` for each unit of work forces code to manage thread lifecycles, resource limits, error handling, and application shutdown itself. `Executor` decouples **task description** from **how tasks are executed**. The `Executors` utility class provides factories to create executor types suited to common processing patterns.

The `Executor`, `ExecutorService`, and `ScheduledExecutorService` APIs as well as the basic factories of `Executors` were introduced in Java 5 and remain the foundation of modern Java concurrency programming. Newer JDK releases also add executors for virtual threads, suited to applications handling many I/O-waiting tasks.

This lesson focuses on **the executors created by `Executors`**, how to choose a factory, and the operational limits to know. The objectives are:

- Distinguish `Executor`, `ExecutorService`, and `ScheduledExecutorService`.
- Choose among fixed, single, cached, work-stealing, scheduled, and virtual-thread-per-task executors.
- Understand how `submit`, `Future`, shutdown, and `ThreadFactory` work with executors.
- Recognize unbounded queues, thread growth, resource bottlenecks, and task rejection.
- Choose an executor according to CPU-bound, I/O-bound, periodic task, and backpressure requirements.

## 2. Three Foundational Interfaces

### 2.1. Executor: Handing a Task to the Execution Site

`Executor` has a very small core contract:

```java
public interface Executor {
    void execute(Runnable command);
}
```

The caller passes a `Runnable` to the executor. The executor decides which thread the task runs on, whether it runs immediately or is queued, and may use a new thread, a reused thread, or another mechanism.

```java
Executor executor = command -> new Thread(command).start();
executor.execute(() -> System.out.println("Running task"));
```

The snippet above only illustrates the `Executor` contract, not a recommended pool configuration for large applications: it creates a new thread on every call and provides no centralized lifecycle management.

### 2.2. ExecutorService: Submitting, Retrieving Results, and Managing Lifecycle

`ExecutorService` extends `Executor`, adding operations:

- `submit(...)`: submits a `Runnable` or `Callable` and receives a `Future`.
- `invokeAll(...)`, `invokeAny(...)`: executes a collection of tasks.
- `shutdown()`, `shutdownNow()`: stops accepting tasks and controls the shutdown process.
- `awaitTermination(...)`: waits for the executor to terminate.

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

Future<Integer> result = executor.submit(() -> 20 + 22);
System.out.println(result.get()); // 42

executor.shutdown();
```

`Future.get()` waits for the result if the task has not completed yet. Exceptions thrown by the task are wrapped in `ExecutionException`; if the waiting thread is interrupted, `get()` throws `InterruptedException`.

### 2.3. ScheduledExecutorService: Running After a Delay or Repeatedly

`ScheduledExecutorService` extends `ExecutorService`, providing:

- `schedule(...)`: runs once after a delay.
- `scheduleAtFixedRate(...)`: runs at a fixed-rate cadence.
- `scheduleWithFixedDelay(...)`: runs again after a delay measured from when the previous execution finished.

This interface fits periodic work, timeouts, or tasks needing delay. It allows using one group of threads to manage multiple execution schedules instead of manually creating timer and thread mechanisms.

## 3. Common Factories in Executors

`Executors` is a utility class with static methods to create executors. Each factory represents a policy regarding thread count, queuing, or task distribution.

| Factory | Model | Strengths | Risks/Limits to Know |
| --- | --- | --- | --- |
| `newFixedThreadPool(n)` | Pool with a fixed worker count | Limits the number of concurrently executing threads | Shared task queue is unbounded |
| `newSingleThreadExecutor()` | One sequential worker | Simplifies sequential processing | Unbounded queue; a slow task piles up work behind it |
| `newCachedThreadPool()` | Creates extra workers when needed and reuses idle workers | Fits short tasks with uneven arrival | Can create a very large number of platform threads |
| `newWorkStealingPool(...)` | Work-stealing-based pool | Useful for many small splittable tasks | Execution order is not guaranteed; not suitable by default for long blocking tasks |
| `newScheduledThreadPool(n)` | Pool for delayed/periodic tasks | Runs one-shot or recurring schedules | Schedule queue is unbounded; long tasks can delay other scheduled runs |
| `newSingleThreadScheduledExecutor()` | Single-worker scheduler | Sequential schedule execution | One slow task affects other scheduled tasks |
| `newVirtualThreadPerTaskExecutor()` | One virtual thread per task | Fits many I/O-waiting tasks | Does not limit task count; external resources must still be bounded |

These factories remain standard APIs. What to avoid is using a factory without understanding its queue policy, thread count, and how to close the executor.

## 4. Fixed Thread Pool: Fixed Worker Count

`Executors.newFixedThreadPool(n)` creates an `ExecutorService` that reuses at most `n` worker threads to execute tasks. When all workers are busy, new tasks are placed into a shared queue to wait.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FixedPoolDemo {
    private static int square(int value) {
        return value * value;
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newFixedThreadPool(3)) {
            List<Future<Integer>> results = new ArrayList<>();

            for (int value : List.of(2, 3, 4, 5)) {
                results.add(executor.submit(() -> square(value)));
            }

            for (Future<Integer> result : results) {
                System.out.println(result.get());
            }
        }
    }
}
```

The example uses lambda/`List.of` syntax from Java 8/9 and `ExecutorService` in try-with-resources from Java 19. When closing the scope, `close()` initiates an orderly shutdown and waits for submitted tasks to finish.

**Results print in the order of the Futures in the list**, not as a guarantee that tasks completed in submission order. The tasks can still run concurrently.

### 4.1. Fixed Does Not Mean a Bounded Queue

The `newFixedThreadPool` factory uses an unbounded shared queue. If the task submission rate exceeds the processing rate over a long period, the number of waiting tasks can grow continuously, increasing latency and memory consumption.

For example, a service can only process 100 tasks per second but receives 500 tasks per second. A fixed pool does not automatically drop or reject the excess; the queue can keep growing.

**Use when:**

- You need to limit the number of tasks executing concurrently.
- Load is predictable and waiting task volume is controlled at the application layer.
- You want to reuse a group of workers rather than creating a thread per task.

If you need to bound both worker count and waiting tasks, see the `ThreadPoolExecutor` section with a bounded queue below.

## 5. Single-Thread Executor: Sequential Execution

`Executors.newSingleThreadExecutor()` creates an executor using a single worker, ensuring tasks are executed sequentially; at any given moment at most one task runs. If the worker terminates due to an error, the executor can create another worker to continue processing queued tasks.

```java
ExecutorService serial = Executors.newSingleThreadExecutor();
try {
    serial.execute(() -> System.out.println("step 1"));
    serial.execute(() -> System.out.println("step 2"));
    serial.execute(() -> System.out.println("step 3"));
} finally {
    serial.shutdown();
}
```

The order above is preserved according to the order in which the executor receives the tasks in this example. However, a single-thread executor **does not automatically make all shared application state safe**: external code can still access the same object from another thread.

### 5.1. Difference from a Fixed Pool with One Worker

`newFixedThreadPool(1)` also executes one task at a time. However, `newSingleThreadExecutor()` is returned wrapped so callers cannot arbitrarily reconfigure it into a multi-worker pool through the `ThreadPoolExecutor` API.

Choose a single-thread executor when the application's contract requires a long-lived sequential processing lane, such as serializing updates to a piece of state. You still need to control queue size and processing time to avoid task accumulation.

## 6. Cached Thread Pool: Creating Workers on Demand

`Executors.newCachedThreadPool()` reuses idle workers; when no worker is available, it can create a new worker to process the task. Workers idle past the default keep-alive duration are terminated.

```java
ExecutorService executor = Executors.newCachedThreadPool();
try {
    for (int i = 0; i < 20; i++) {
        int taskId = i;
        executor.execute(() ->
                System.out.println("Task " + taskId
                        + " on " + Thread.currentThread().getName()));
    }
} finally {
    executor.shutdown();
}
```

A cached pool is useful for short, uneven loads when concurrent task count is usually small and idle workers can be reused. However, this factory has a very large maximum worker limit; if a large batch of blocking tasks arrives together, it can create very many platform threads, putting pressure on memory, the scheduler, and OS resources.

**Do not use a cached pool as a load-limiting mechanism.** If concurrent task count must be controlled, choose a bounded pool or use an appropriate semaphore/backpressure mechanism.

## 7. Work-Stealing Pool: Distributing Tasks by Stealing Work

`Executors.newWorkStealingPool()` or `newWorkStealingPool(parallelism)` creates a pool based on the work-stealing mechanism, implemented with `ForkJoinPool`.

In this model, workers can have their own work queues. An idle worker can take a task from another worker's queue to balance load. This mechanism is useful for many small tasks that can be divided into subtasks and do not frequently block waiting on I/O.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Callable;
import java.util.concurrent.RecursiveTask;

public class WorkStealingDemo {
    static final class RangeSum extends RecursiveTask<Long> {
        private final int from;
        private final int to;

        RangeSum(int from, int to) {
            this.from = from;
            this.to = to;
        }

        @Override
        protected Long compute() {
            if (to - from <= 1_000) {
                long sum = 0;
                for (int value = from; value < to; value++) {
                    sum += value;
                }
                return sum;
            }

            int middle = (from + to) >>> 1;
            RangeSum left = new RangeSum(from, middle);
            RangeSum right = new RangeSum(middle, to);
            left.fork();
            long rightResult = right.compute();
            return left.join() + rightResult;
        }
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newWorkStealingPool()) {
            Callable<Long> sumTask =
                    () -> new RangeSum(1, 100_001).invoke();
            Future<Long> total = executor.submit(sumTask);

            System.out.println(total.get());
        }
    }
}
```

The example uses a `RecursiveTask` dividing a computation range into smaller parts; workers can process subtasks or steal work from other workers. The pattern of calling `fork` on one branch, computing the other branch directly, and then calling `join` is a common organization in fork/join.

### 7.1. No FIFO Order Guarantee

A work-stealing pool is optimized for distributing work, not for guaranteeing that tasks run in submission order. If business logic requires sequential or FIFO execution, choose an appropriate structure rather than relying on the order observed in a single run.

### 7.2. Blocking Task Considerations

A work-stealing pool works effectively with small, CPU-bound, or fork/join-modeled tasks. Tasks waiting on network, databases, or locks for long periods can tie up workers and hurt the progress of other work. Use an executor suited to blocking workloads, or consider virtual threads for many I/O tasks.

## 8. Scheduled Executor: Delaying and Repeating Work

`Executors.newScheduledThreadPool(n)` creates a `ScheduledExecutorService` with the specified number of core workers. `newSingleThreadScheduledExecutor()` provides a single-worker scheduler.

### 8.1. Running Once After a Delay

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);

ScheduledFuture<String> result = scheduler.schedule(
        () -> "refreshed",
        5,
        TimeUnit.SECONDS);
```

`schedule` returns a `ScheduledFuture`, allowing you to retrieve the result, check status, or cancel the task. The delay is the minimum time before the task becomes eligible to run; it is not a guarantee of the exact start time if workers are busy or the system is under load.

### 8.2. Fixed Rate and Fixed Delay

Two periodic scheduling modes have different meanings:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);

ScheduledFuture<?> fixedRate = scheduler.scheduleAtFixedRate(
        () -> refreshMetrics(),
        0,
        10,
        TimeUnit.SECONDS);

ScheduledFuture<?> fixedDelay = scheduler.scheduleWithFixedDelay(
        () -> cleanTemporaryData(),
        0,
        10,
        TimeUnit.SECONDS);
```

| Method | Scheduling Calculation | When Suitable |
| --- | --- | --- |
| `scheduleAtFixedRate` | Start times are calculated at a fixed cadence from the initial anchor | Work needing a relatively steady periodic cadence |
| `scheduleWithFixedDelay` | Waits the delay interval after the previous execution completes before scheduling the next | Work needing a rest interval after each run |

If a fixed-rate task runs longer than the period, the next execution may start late; successive executions of the same periodic task **do not overlap**. The scheduler does not run two instances of that same periodic task concurrently.

### 8.3. Exceptions Can Stop the Periodic Execution Chain

If one execution of a periodic task terminates with an exception, subsequent runs of that task are suppressed. If you want the task to continue on the next cycle after a recoverable error, catch and handle the exception inside the task:

```java
scheduler.scheduleWithFixedDelay(() -> {
    try {
        refreshMetrics();
    } catch (RecoverableRefreshException e) {
        logRefreshFailure(e);
    }
}, 0, 10, TimeUnit.SECONDS);
```

Do not arbitrarily catch every `Throwable` to hide serious errors. Define which error types are recoverable and an appropriate retry/alert policy.

### 8.4. Cancelling and Closing the Scheduler

```java
fixedRate.cancel(false);
scheduler.shutdown();
```

`cancel(false)` requests not running subsequent executions if possible, without interrupting a currently running execution. `cancel(true)` may request interrupting a running task; the task must cooperate with the interrupt mechanism. `shutdown()` accepts no new tasks while allowing already-submitted tasks to continue to completion.

## 9. ThreadFactory: Controlling How Workers Are Created

Many `Executors` factories have an overload accepting a `ThreadFactory`, for example:

```java
ThreadFactory factory = Executors.defaultThreadFactory();
ExecutorService executor =
        Executors.newFixedThreadPool(4, factory);
```

`ThreadFactory` decides how each `Thread` is created, which is useful for naming threads, setting uncaught exception handlers, or applying operational conventions. The default factory creates workers according to JDK defaults.

Example of naming threads:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sequence = new AtomicInteger();

ThreadFactory namedFactory = task -> {
    Thread thread = new Thread(
            task,
            "billing-worker-" + sequence.incrementAndGet());
    thread.setUncaughtExceptionHandler((t, error) ->
            System.err.println(t.getName() + " failed: " + error));
    return thread;
};

ExecutorService executor =
        Executors.newFixedThreadPool(4, namedFactory);
```

Naming threads makes logs and thread dumps easier to read. Do not arbitrarily make workers handling important business work into daemon threads just so the application exits quickly; daemon threads do not keep the JVM running when other non-daemon threads have exited.

## 10. Virtual-Thread-Per-Task Executor in Modern Java

Since Java 21, virtual threads have become a standard feature. `Executors.newVirtualThreadPerTaskExecutor()` creates a virtual thread for each task:

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class VirtualThreadExecutorDemo {
    static String callRemoteService(int id) {
        // Minh họa một tác vụ có thể chờ I/O.
        return "response-" + id;
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<String>> results = List.of(
                    executor.submit(() -> callRemoteService(1)),
                    executor.submit(() -> callRemoteService(2)),
                    executor.submit(() -> callRemoteService(3)));

            for (Future<String> result : results) {
                System.out.println(result.get());
            }
        }
    }
}
```

A virtual thread is a JVM-managed thread that is lighter than a platform thread across many I/O-waiting workloads. The one-virtual-thread-per-task model allows writing readable synchronous code while still serving many waiting tasks.

### 10.1. Virtual Threads Are Not a Free CPU Speedup

Virtual threads are most useful when many tasks frequently wait on I/O or resources. They do not make a CPU-bound computation run faster than CPU processing capacity. For heavy compute work, limit parallelism appropriately to core count and benchmark the workload.

### 10.2. Do Not Use Thread Count to Limit External Connections

`newVirtualThreadPerTaskExecutor()` does not limit the number of accepted tasks. If each task opens a connection to a database whose pool has only 50 connections, creating thousands of virtual threads does not create additional connections. Actual resources must be bounded with a semaphore, connection pool, or bulkhead:

```java
Semaphore permits = new Semaphore(50);

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> response = executor.submit(() -> {
        permits.acquire();
        try {
            return callDatabase();
        } finally {
            permits.release();
        }
    });

    System.out.println(response.get());
}
```

In the example, the semaphore limits at most 50 concurrent tasks entering the section that uses database resources. If `acquire()` is interrupted, the task terminates and the exception is propagated via `Future`; `finally` runs only after a permit has been acquired.

Virtual threads should not be placed into a fixed pool merely to reuse them like platform threads. The modern model is to create a virtual thread per task and limit **the resource needing protection**, rather than limiting the number of virtual threads with a small pool.

### 10.3. Thread Per Task with ThreadFactory

`Executors.newThreadPerTaskExecutor(ThreadFactory)` allows creating a new thread for each task using the supplied factory. If the factory creates virtual threads, you can name the virtual threads:

```java
ThreadFactory virtualFactory =
        Thread.ofVirtual().name("request-", 0).factory();

try (ExecutorService executor =
             Executors.newThreadPerTaskExecutor(virtualFactory)) {
    executor.submit(() -> handleRequest());
}
```

This API is for Java 21+. Like the dedicated virtual-thread-per-task executor, a thread-per-task executor is not a pool with a bound on task count. With a factory creating platform threads, heavy load can create many platform threads and cause resource pressure.

## 11. Lifecycle Management: shutdown, shutdownNow, and awaitTermination

Creating an executor without closing it properly can keep worker threads alive after the application no longer needs them. Treat an executor as a resource with an explicit lifecycle.

| Method | Effect |
| --- | --- |
| `shutdown()` | Stops accepting new tasks; submitted tasks continue running |
| `shutdownNow()` | Attempts to stop running tasks via interrupt and returns tasks that have not started |
| `awaitTermination(timeout, unit)` | Waits for the executor to terminate within a bounded time |
| `isShutdown()` | Checks whether shutdown has started |
| `isTerminated()` | Checks whether all tasks have completed after shutdown |

Explicit management example:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
try {
    executor.submit(() -> performTask());
    // Gửi các tác vụ cần thiết.
} finally {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`shutdownNow()` only asks running tasks to stop via interrupt; it does not force-stop a task that ignores interrupts or is stuck in an uninterruptible operation. Code running in an executor must check interrupt status, use interrupt-aware APIs, and release resources in `finally`.

### 11.1. Try-with-resources for ExecutorService

Starting in Java 19, `ExecutorService` implements `AutoCloseable`, so try-with-resources can be used:

```java
try (ExecutorService executor = Executors.newFixedThreadPool(4)) {
    executor.submit(() -> performTask());
}
// close() thực hiện shutdown và chờ các tác vụ đã gửi hoàn tất.
```

This is a concise approach in modern Java when you want the executor's scope to match the processing scope. On Java versions prior to 19, use `shutdown()` and `awaitTermination()` following the explicit pattern.

## 12. Backpressure: When Default Factories Are Not Enough

Convenience factories do not always have an appropriate load-limiting policy:

| Factory | Notable Queue/Thread Characteristics |
| --- | --- |
| Fixed pool | Fixed worker count, unbounded queue |
| Single-thread executor | One worker, unbounded queue |
| Cached pool | Can create very many workers when load increases |
| Scheduled pool | Unbounded delayed task queue |
| Virtual-thread-per-task | Creates a virtual thread per task, no task count limit |

If the system needs to limit the number of waiting tasks, you can configure `ThreadPoolExecutor` directly with a bounded `BlockingQueue`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.Executors;

ThreadPoolExecutor bounded = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        Executors.defaultThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy());
```

With the configuration above:

1. The executor creates workers up to the core level of 4.
2. When core workers are busy, new tasks are queued into a queue of capacity 200.
3. When the queue is full, the executor can increase workers up to a maximum of 8.
4. When all 8 workers are busy and the queue is full, `AbortPolicy` rejects tasks with `RejectedExecutionException`.

This is an example of configuring `ThreadPoolExecutor` directly, not an `Executors` factory. This approach fits when an application needs to control capacity, reject tasks, or apply a backpressure policy.

Several built-in `RejectedExecutionHandler` options:

- `AbortPolicy`: throws `RejectedExecutionException`, making overload easy to detect.
- `CallerRunsPolicy`: runs the task on the submitting thread if the executor is not shut down, applying back pressure to the caller; if the executor is already shut down, the handler does not run the task.
- `DiscardPolicy`: drops the rejected task without reporting an error; use only when task loss is acceptable.
- `DiscardOldestPolicy`: drops the task at the head of the queue and retries submitting; requires careful evaluation because it can lose older work.

The rejection policy is part of the system's contract. Do not choose a task-dropping handler for payments, data updates, or work that must not be lost.

## 13. Common Operational Mistakes

| Problem | Cause | Fix |
| --- | --- | --- |
| Memory grows despite fixed worker count | Fixed pool's queue is unbounded | Use a bounded queue and a rejection/backpressure policy |
| Sudden spike in platform threads | Cached pool or thread-per-task received too many blocking tasks | Bound concurrency or use virtual threads and bound external resources |
| Periodic task stops running | One run threw an exception | Handle recoverable errors inside the task, monitor errors |
| Later tasks experience long delays | Earlier task occupies a worker for long or scheduler has too few workers | Separate workloads, increase workers carefully, or use a different executor |
| Application does not exit | Executor not shut down or task ignores interrupt | Close the executor and design tasks for cooperative stopping |
| Tasks are rejected | Executor is shut down or bounded queue is full | Handle `RejectedExecutionException`, apply backpressure |
| Deadlock in small pool | Parent task occupies all workers and waits on child task in the same pool | Avoid waiting synchronously on child tasks in the same pool; separate dependencies or use composition |
| Results print out of completion order | Reading Futures in submission list order | Distinguish result-retrieval order from task completion order |
| Using work-stealing for long I/O-waiting tasks | Workers get blocked, reducing work-stealing capability | Choose an executor suited to blocking workloads |

### 13.1. Deadlock from Task Waiting on Subtask in a Small Pool

Example of a pool with only one worker:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<Integer> parent = executor.submit(() -> {
    Future<Integer> child = executor.submit(() -> 42);
    return child.get(); // Worker duy nhất đang chờ child.
});
```

The parent task occupies the sole worker and waits for the child result. The child task sits in the queue, but there is no free worker to run it. This is a deadlock caused by task dependency structure, not a bug specific to `newSingleThreadExecutor`.

Redesign by not synchronously waiting on child tasks in the same insufficiently sized pool, or use an appropriate asynchronous coordination structure.

## 14. Choosing an Executor by Workload

| Workload | Starting Choice | Questions to Verify |
| --- | --- | --- |
| CPU-bound, bounded concurrent tasks needed | Fixed pool or work-stealing | Which worker count matches CPU cores and contention levels? |
| Sequential tasks on a piece of state | Single-thread executor | How large can the queue grow? |
| Short load arriving in bursts, low concurrency | Cached pool | Is there an effective bound on platform worker count? |
| Many small splittable tasks | Work-stealing pool | Do tasks block for long or depend on order? |
| Periodic or delayed scheduling | Scheduled executor | Can tasks throw exceptions, overrun periods, or overlap load? |
| Many I/O-waiting requests | Virtual-thread-per-task executor | Are external resources like connections and API quotas bounded? |
| Queue must have a defined capacity | `ThreadPoolExecutor` with bounded queue | What are the rejection and backpressure policies? |

There is no single worker number suitable for every application. Measure wait time, run time, queue depth, rejection rate, and CPU/I/O utilization before tuning configurations.

## 15. Self-Check Exercises

### Exercise 1: Choosing Fixed or Single

An application needs to record incoming events in arrival order into an in-memory state, not allowing two updates to run concurrently. Which factory is a suitable starting choice?

**Answer:** `newSingleThreadExecutor()` is suitable if you want one sequential worker. Keep in mind the queue is unbounded, so you must have policies to control submission rate and shutdown.

### Exercise 2: Does a Fixed Pool Limit Total Tasks?

A pool is created with `newFixedThreadPool(4)`. When all four workers are busy and the application submits 100,000 more tasks, does the factory automatically reject tasks because four workers are already full?

**Answer:** No. The factory uses an unbounded queue; new tasks can continue to be queued. If limits are needed, configure `ThreadPoolExecutor` with a bounded queue and rejection handler.

### Exercise 3: Fixed Rate or Fixed Delay?

A data cleanup task needs to rest at least 30 seconds after the previous cleanup finishes. Which API should be used?

**Answer:** `scheduleWithFixedDelay`, because the delay is measured after the previous run ends. `scheduleAtFixedRate` schedules on a cadence from the start anchor.

### Exercise 4: Periodic Task Stops Running

A `scheduleAtFixedRate` task throws an exception on its third run. Will subsequent runs continue automatically?

**Answer:** No. If a periodic execution terminates with an exception, subsequent executions are suppressed. You must handle recoverable errors inside the task body if you want it to continue.

### Exercise 5: Virtual Threads and Connection Pools

A service creates tens of thousands of virtual threads, each task needing one connection from a pool of only 40 connections. Should you create more virtual threads to increase concurrent connections?

**Answer:** No. Virtual threads do not increase the capacity of the database connection pool. Keep the virtual-thread-per-task model if appropriate, but limit the section using connections with a semaphore or connection pool.

### Exercise 6: Parent Task Waiting on Child Task

A task running in a single-thread executor submits another task to the same executor and calls `Future.get()`. Why can it hang?

**Answer:** The parent task holds the sole worker and waits; the child task is in the queue with no worker to run it. You need to change how tasks coordinate or use an appropriate execution structure.

### Exercise 7: Choosing a Rejection Policy

A critical order-processing system uses a bounded queue. When the queue is full, should you use `DiscardPolicy` to avoid exceptions?

**Answer:** Not if losing orders is unacceptable. Choose an error-reporting or backpressure policy that fits, record rejections, and let the calling layer decide on retry or load shedding.

## 16. Reference Documentation

- [Java SE 25 API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): executor factories and thread factories.
- [Java SE 25 API — Executor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executor.html): the `Runnable` execution contract.
- [Java SE 25 API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, Future, shutdown, awaitTermination, and close.
- [Java SE 25 API — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): schedule, fixed rate, and fixed delay.
- [Java SE 25 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker pool, queue, and rejection policy.
- [Java SE 25 API — ForkJoinPool](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work-stealing and parallelism.
- [Java SE 25 API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): platform threads and virtual threads.

**Takeaway:** `Executors` provides factories to choose an execution policy, but factories do not automatically solve every load and lifecycle problem. Choose by workload type, understand worker count and queue behavior, bound real resources, handle Futures/exceptions, and shut down executors properly.
