# Cached Thread Pool Characteristics and On-Demand Thread Reuse

## 1. Why Is Thread Reuse Necessary?

Creating a new thread for every piece of work may be simple for small programs, but as task volume grows, continuously creating and terminating threads incurs OS resource management, stack, scheduling, and context-switching overhead. If an application receives many short tasks, thread lifecycle cost can become significant relative to the actual work.

The Executor framework decouples **task submission** from **how tasks are executed**. Instead of manually creating a thread per request, the application submits a `Runnable` or `Callable` to an `Executor`/`ExecutorService`. A pool-based executor retains worker threads, dispatches multiple tasks sequentially to active workers, and creates additional workers as demand grows according to configuration.

In Java, the Executor framework was introduced in Java 5 and remains an important foundation in modern Java. This lesson focuses on the characteristics of executors that reuse threads on demand, especially `Executors.newCachedThreadPool()`, and how to configure `ThreadPoolExecutor` safely for real workloads.

After this lesson, you can:

- Explain how an executor decouples task submission from thread management.
- Describe how `newCachedThreadPool()` creates workers when needed and reuses idle workers.
- Understand the roles of `SynchronousQueue`, `corePoolSize`, `maximumPoolSize`, and `keepAliveTime`.
- Distinguish a cached pool from a fixed pool and a bounded `ThreadPoolExecutor`.
- Choose a queue, rejection policy, and resource limits appropriate to the load.
- Manage `ExecutorService` lifecycle, `Future`, interrupts, and task failures.
- Identify risks from thread reuse, `ThreadLocal`, blocking tasks, and shared state.
- Distinguish platform thread pools from virtual thread-per-task in modern Java.

## 2. Executor Framework: Submitting Work Instead of Manually Managing Threads

`Executor` is the interface with the core operation:

~~~java
public interface Executor {
    void execute(Runnable command);
}
~~~

The application submits a `Runnable`; the executor decides whether to execute directly, queue, or hand off to a worker thread. `ExecutorService` extends lifecycle management, accepts `Callable`, returns `Future`, waits for termination, and cancels tasks.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class ExecutorSubmitDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<Integer> result = executor.submit(() -> 20 + 22);
            System.out.println(result.get()); // 42
        } finally {
            executor.shutdown();
        }
    }
}
~~~

`submit()` returns a `Future`, allowing result retrieval, status checking, or task cancellation. `execute()` accepts a `Runnable` and returns no `Future`. With a submitted task, exceptions are usually stored in the `Future`; if calling only `execute()`, exceptions are not wrapped in a `Future` for the caller to invoke `get()`.

Important point: **`ExecutorService` is a task-dispatching contract**, while a pool is a concrete execution strategy. Not every `Executor` creates or reuses threads; for instance, a direct executor can run tasks immediately on the calling thread.

## 3. How Does a Thread Pool Reuse Workers?

A thread pool typically consists of:

- **Worker threads:** threads managed by the pool to run tasks.
- **Task queue or handoff mechanism:** where waiting tasks are stored or handed directly to workers.
- **Pool sizing:** baseline worker count, maximum worker count, and idle worker retention time.
- **ThreadFactory:** creates new threads with names, daemon status, and needed settings.
- **Rejection policy:** decides what happens when the pool cannot accept more tasks.
- **Lifecycle:** task acceptance, shutdown, awaiting termination, and stopping the pool.

~~~text
Caller
  |
  | submit(task)
  v
ExecutorService
  |
  +--> Worker đang rảnh? ------ Có ------> Giao task cho worker
  |                                  |
  |                                  v
  |                             Chạy task
  |                                  |
  |                                  v
  |                         Worker quay lại chờ
  |
  +--> Chưa có worker rảnh? --> Tạo worker theo cấu hình
  |
  +--> Queue đầy / không thể handoff?
                               |
                               v
                         Rejection policy
~~~

A worker can execute task A, finish, return to waiting, and then execute task B. The pool reuses existing threads instead of creating a new thread for every task. Which task is assigned to which worker depends on pool state and submission timing; the application **must not assume a task always runs on a specific thread**.

Thread reuse reduces worker creation/destruction overhead, but also has a consequence: state attached to a thread can persist across multiple tasks. A later section covers `ThreadLocal`, interrupts, and context cleanup.

## 4. Characteristics of `Executors.newCachedThreadPool()`

`newCachedThreadPool()` creates an `ExecutorService` that uses worker threads on demand:

~~~java
ExecutorService executor = Executors.newCachedThreadPool();
~~~

Key characteristics according to the standard JDK implementation configuration:

| Property | Typical Cached Thread Pool Configuration |
| --- | --- |
| `corePoolSize` | `0` |
| `maximumPoolSize` | `Integer.MAX_VALUE` |
| `keepAliveTime` | 60 seconds |
| Work queue | `SynchronousQueue<Runnable>` |
| Idle worker | Can be reused for new tasks |
| Worker idle beyond keep-alive | Terminated; pool does not retain idle workers indefinitely |

You can visualize the factory method's configuration via `ThreadPoolExecutor`:

~~~java
new ThreadPoolExecutor(
        0,
        Integer.MAX_VALUE,
        60L,
        TimeUnit.SECONDS,
        new SynchronousQueue<Runnable>()
);
~~~

This is an equivalent configuration to explain behavior, not advice to manually create a cached pool with an uncontrolled maximum limit.

### 4.1. Why Does `SynchronousQueue` Matter?

`SynchronousQueue` does not store a conventional queue with capacity. Each insertion operation must hand off directly to a thread receiving the element. If a worker is already waiting to receive a task, the task can be transferred to that worker. If no worker is ready to receive, the handoff cannot hold the task in the queue; `ThreadPoolExecutor` will attempt to create a new worker if still below `maximumPoolSize`.

That is why a cached pool often grows workers rapidly when many tasks arrive concurrently. When a task completes, the idle worker can be reused. If no new task arrives within `keepAliveTime`, the idle worker terminates.

### 4.2. Advantages and Risks

| Advantages | Risks |
| --- | --- |
| Reuses idle workers | Worker count can grow very large when many tasks are busy at once |
| Does not retain a task backlog in a regular queue | No useful default bound on worker count |
| Idle workers terminate automatically after keep-alive | Bursts of blocking tasks can create many platform threads and consume resources |
| Fits short, unevenly arriving workloads within controlled load bounds | Does not create backpressure based on queue capacity |

**Do not choose a cached pool by default for a service that may receive an unbounded volume of tasks.** If tasks wait on I/O for long, get stuck, or surge abruptly, the pool can create a huge number of threads. Reusing workers does not mean the system has resource bounds.

## 5. Example Observing Thread Reuse

The following example submits multiple tasks to a cached pool and prints the executing worker's name. Thread count and distribution depend on task arrival timing, execution duration, and worker state; output does not follow a fixed order.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class CachedPoolDemo {
    private static ThreadFactory namedFactory(String prefix) {
        AtomicInteger sequence = new AtomicInteger();
        return task -> new Thread(
                task, prefix + "-" + sequence.incrementAndGet());
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor =
                Executors.newCachedThreadPool(namedFactory("cached-worker"));

        try {
            List<Future<String>> results = new ArrayList<>();

            for (int i = 0; i < 8; i++) {
                final int taskId = i;
                results.add(executor.submit(() -> {
                    String worker = Thread.currentThread().getName();
                    System.out.printf("task-%d on %s%n", taskId, worker);
                    return worker;
                }));
            }

            for (Future<String> result : results) {
                result.get();
            }
        } finally {
            executor.shutdown();
        }
    }
}
~~~

`ThreadFactory` in the example names threads for observation. When run, you may see one worker pick up multiple tasks or multiple workers processing concurrently. Do not write tests requiring a specific task ID to always run on a specific worker; the executor provides no such affinity guarantee.

This example uses `shutdown()` to stop accepting new tasks and let submitted tasks complete. In real applications, a wait timeout and a stronger shutdown fallback are needed if the pool does not terminate; Section 10 presents a fuller pattern.

## 6. How `ThreadPoolExecutor` Decides to Create a Worker or Queue a Task

`ThreadPoolExecutor` enables explicit pool configuration. Three frequently cited parameters are:

- `corePoolSize`: the baseline worker count the pool aims to maintain.
- `maximumPoolSize`: the maximum worker count.
- `keepAliveTime`: the time workers exceeding core can remain idle before being removed; by default applies only to non-core workers, unless `allowCoreThreadTimeOut(true)` is enabled.

The task-acceptance process can be described as follows:

1. If the current worker count is less than `corePoolSize`, the executor attempts to create a new worker to run the task.
2. Once core size is reached, the executor tries placing the task into the work queue.
3. If the queue cannot accept the task, the executor tries creating a new worker if the worker count is still less than `maximumPoolSize`.
4. If the task can neither be queued nor have a worker created, the executor invokes the rejection handler.

~~~text
Task đến
  |
  v
workerCount < corePoolSize?
  | Có
  +--------------------> Tạo worker chạy task
  |
  Không
  v
Queue nhận được task?
  | Có
  +--------------------> Task chờ trong queue
  |
  Không
  v
workerCount < maximumPoolSize?
  | Có
  +--------------------> Tạo worker vượt core để chạy task
  |
  Không
  v
Rejection handler
~~~

An important detail: **the queue decides when the pool scales from core to maximum**. With an unbounded queue such as the default `LinkedBlockingQueue` of `newFixedThreadPool`, tasks are usually accepted by the queue once core workers have been created; therefore the pool does not need to grow workers above core, and `maximumPoolSize` has almost no effect in that configuration.

With `SynchronousQueue`, there is no storage to hold waiting tasks in the usual queue sense. When no worker receives directly, the pool tries creating workers up to the maximum limit. With a bounded-capacity `ArrayBlockingQueue`, the pool can hold a backlog up to the limit before growing workers above core.

## 7. Distinguishing Cached Pool, Fixed Pool, and Bounded Pool

Convenience factory methods have different contracts and trade-offs:

| Factory/configuration | Workers | Queue | Characteristics |
| --- | --- | --- | --- |
| `newCachedThreadPool()` | Core 0, very large max | `SynchronousQueue` | Creates workers on demand, reuses idle workers, can grow threads aggressively |
| `newFixedThreadPool(n)` | Core = max = `n` | Unbounded `LinkedBlockingQueue` | Keeps worker count fixed; backlog can grow without bound |
| `newSingleThreadExecutor()` | One sequential worker | Unbounded queue | Tasks run one after another; backlog can still grow |
| Self-configured `ThreadPoolExecutor` | Per core/max | Can be bounded | Controls concurrency, backlog, and rejection |

If a system needs resource bounds, a `ThreadPoolExecutor` with a bounded queue is usually easier to govern. Example:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class BoundedPoolFactory {
    public static ThreadPoolExecutor create() {
        AtomicInteger sequence = new AtomicInteger();

        ThreadFactory factory = task ->
                new Thread(task, "service-worker-" + sequence.incrementAndGet());

        return new ThreadPoolExecutor(
                2,                         // corePoolSize
                4,                         // maximumPoolSize
                30,                        // keepAliveTime
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(100), // queue capacity hữu hạn
                factory,
                new ThreadPoolExecutor.AbortPolicy()
        );
    }
}
~~~

With this configuration, two baseline workers are created as tasks arrive. When both workers are busy, up to 100 tasks can wait in the queue. When the queue is full, the pool tries creating a third and fourth worker. If all four workers are busy and the queue remains full, `AbortPolicy` throws `RejectedExecutionException` to the submitting side.

Bounding the queue is not just a performance detail. It establishes a predictable backlog limit and gives the application an opportunity to apply backpressure, return overload errors, or throttle work ingestion.

## 8. Meaning of Core Size, Maximum Size, and Keep-Alive

The three parameters must be understood together with the queue type:

### `corePoolSize`

The baseline number of workers the pool retains by default. Core workers are generally not terminated just for being idle; they are kept to pick up subsequent tasks. Core workers are typically created lazily as tasks arrive, unless prestarted.

### `maximumPoolSize`

The upper limit on the number of workers the pool can hold. This parameter only takes scaling effect when the queue cannot accept more tasks. If using an unbounded queue, the executor can keep placing tasks into the queue without needing to create workers beyond core.

### `keepAliveTime`

The duration workers exceeding core are allowed to wait for a new task before being terminated. If `allowCoreThreadTimeOut(true)` is enabled, core workers can also time out; in that case `keepAliveTime` must be greater than 0.

For example, core 2, max 5, queue capacity 20:

- The first two tasks can create two core workers.
- When both workers are busy, subsequent tasks are queued.
- When the queue is full, new tasks can cause the pool to create the third, fourth, and fifth workers.
- When load drops, excess workers above core can terminate after `keepAliveTime`; the two core workers remain retained under the default configuration.

Do not read `maximumPoolSize = 5` as "the pool always has 5 threads". It is a ceiling, not the number of workers created up front.

## 9. Queue and Rejection Policy Are Part of Load Design

A thread pool does not only limit worker count. It must also decide how waiting tasks are handled.

| Queue | Characteristics | Consequence |
| --- | --- | --- |
| `SynchronousQueue` | Does not store tasks; direct handoff | Pool must hand off to a waiting worker or create another worker |
| `ArrayBlockingQueue` | Bounded queue, fixed capacity | Provides a backlog limit and a clear point to scale workers |
| `LinkedBlockingQueue` without capacity | Structurally has a very large limit, typically treated as unbounded | Risks backlog and high memory growth |
| `LinkedBlockingQueue(capacity)` | Bounded queue | Controls waiting task count |

When the pool cannot accept more tasks, standard rejection policies include:

- `AbortPolicy`: throws `RejectedExecutionException`; fits when the caller must know the task was not accepted.
- `CallerRunsPolicy`: runs the task on the thread calling submit if the executor is not shut down; can slow down the producer and create simple backpressure.
- `DiscardPolicy`: drops the new task without reporting an error; use only when task loss is explicitly acceptable.
- `DiscardOldestPolicy`: drops the task at the head of the queue and retries submitting; can lose older tasks and needs very careful evaluation.

No policy is right for every system. For payments, data persistence, or tasks that must not be lost, silently dropping tasks is usually inappropriate. Decide whether tasks can be retried, durably stored, rejected synchronously, or placed into an external queue.

## 10. Managing Pool Lifecycle and Handling Interrupts

`ExecutorService` must be shut down when no longer in use. Otherwise, worker threads may stay alive and hold resources, preventing the application from exiting as intended.

- `shutdown()`: stops accepting new tasks, continues processing already-accepted tasks.
- `shutdownNow()`: requests a stronger stop by interrupting running workers and returning the list of unstarted tasks; does not guarantee running tasks stop immediately.
- `awaitTermination(timeout, unit)`: waits for the pool to terminate within a bounded time.
- Tasks must cooperate with interrupts; if interrupts are ignored or code is stuck in an uninterruptible operation, shutdown may not complete as expected.

Shutdown pattern:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ExecutorShutdown {
    public static void stop(ExecutorService executor) {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();

                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    System.err.println("Executor did not terminate");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

If the thread managing shutdown is interrupted, the pattern above requests stopping the pool and restores the interrupt status via `Thread.currentThread().interrupt()`. Do not swallow `InterruptedException` and proceed as if there were no cancellation request.

In server applications, a pool usually has a lifecycle tied to the application/service, created once and shut down in an appropriate lifecycle hook. Do not create a new pool per request and leave it forgotten.

## 11. Future, Exceptions, and Task Cancellation

A thread pool can reuse workers, but each task still has its own lifecycle and result. `submit(Callable<T>)` returns `Future<T>`:

~~~java
Future<Integer> future = executor.submit(() -> calculate());
Integer result = future.get();
~~~

`get()` waits for the result; if the task throws an exception, `get()` throws `ExecutionException` and the cause is in `getCause()`. If the caller is interrupted while waiting, `get()` throws `InterruptedException`. If the task was cancelled, `get()` can throw `CancellationException`.

`cancel(true)` requests interrupting a running task; it does not force-stop arbitrary code. Tasks should check for interrupts or use blocking APIs that support interruption:

~~~java
Runnable task = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }
    } finally {
        releaseTaskResources();
    }
};
~~~

In real code, `doOneUnitOfWork()` should be a bounded operation or have an appropriate cancellation mechanism. Do not catch `InterruptedException` and ignore it; if the exception cannot be propagated upward, typically restore the interrupt status and exit per task contract.

Distinguishing `execute()` and `submit()`:

| Submission Style | Result | Exception Handling |
| --- | --- | --- |
| `execute(Runnable)` | Does not return a `Future` | Exceptions may reach the worker's uncaught handling mechanism |
| `submit(Runnable/Callable)` | Returns a `Future` | Exceptions are stored in the Future; caller must observe `get()` if failure needs to be known |

If tasks are submitted and the `Future` is never read, errors inside the task can be ignored at the application layer even though the task failed.

## 12. Impact of Thread Reuse: ThreadLocal and Context Must Be Cleaned Up

Because workers live across multiple tasks, data stored in `ThreadLocal` can still persist when a worker picks up the next task. This is an important difference from assuming "each task has a fresh thread".

Example of a request attaching a user ID to a thread local:

~~~java
private static final ThreadLocal<String> CURRENT_USER = new ThreadLocal<>();

void handleRequest(String userId) {
    CURRENT_USER.set(userId);
    try {
        processRequest();
    } finally {
        CURRENT_USER.remove();
    }
}
~~~

If `remove()` in `finally` is omitted, the next task running on the same worker may erroneously read the previous request's context. Beyond wrong data, a thread local holding references for a long time can needlessly extend object lifetimes.

Contexts such as tenant ID, security identity, correlation ID, and locale should be set at the beginning of a task and restored/cleared at the end of the task. If using a framework's context propagation, follow the framework's mechanism rather than manually copying partial state.

Similarly, tasks should not rely on leftover interrupt status or thread mutable variables from a previous task. Each task needs its own contract, cleaning up the resources and state it owns.

## 13. Sharing Data Between Tasks Still Requires Thread Safety

Reusing workers does not automatically serialize tasks. If a pool has multiple workers, multiple tasks can run concurrently and access the same object.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
List<String> results = new ArrayList<>();

for (int i = 0; i < 100; i++) {
    final int id = i;
    executor.submit(() -> results.add("task-" + id)); // ArrayList không an toàn concurrent
}
~~~

The snippet above has a data race because multiple workers modify the same `ArrayList`. Using an executor does not turn ordinary collections into thread-safe ones. Choose one of the following strategies:

- Collect results via `Future` on the coordinating thread.
- Use a concurrent collection suited to the required operations.
- Protect mutable structures with a shared lock.
- Partition data per worker to avoid sharing mutable state.

Additionally, avoid having all workers in a pool wait on `Future.get()` of other tasks queued in that same pool when there are not enough workers to run them. That can cause thread starvation or deadlock because the tasks that need to run have no worker available.

## 14. Cached Pool and Virtual Threads in Modern Java

Java 21 introduced virtual threads as an official feature. They still integrate with the Executor API, but the common model is **one virtual thread per task**, not pooling and reusing virtual threads like platform workers.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class VirtualThreadPerTaskDemo {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            executor.submit(() -> callRemoteService()).get();
        }
    }

    private static String callRemoteService() {
        return "done";
    }
}
~~~

The example uses `try-with-resources` because `ExecutorService` implements `AutoCloseable` in modern JDKs supporting virtual threads. Each task runs on a new virtual thread; when the task finishes, the virtual thread terminates. **There is no need to pool virtual threads to reuse them**.

Distinction:

| Model | Worker/task | When Appropriate |
| --- | --- | --- |
| Platform thread pool | A group of platform threads running multiple tasks in turn | Bounding concurrency, controlling CPU-bound work, integrating traditional blocking APIs |
| Cached platform thread pool | Platform threads created on demand and reused if idle | Uneven workload where concurrent task count is still controlled in the system |
| Virtual thread-per-task | One virtual thread per task | Many concurrent tasks, especially blocking I/O workloads, designed with virtual-thread-friendly APIs |

Virtual threads are lighter than platform threads, but do not make the CPU faster and do not create unlimited external resources. If you need to bound database connections or requests to a service, bound those resources with a semaphore, connection pool, or corresponding backpressure mechanism; do not use a virtual thread pool to simulate resource bounds.

Therefore, when building modern Java applications, choose the model according to workload type. Knowledge of cached/fixed/bounded platform thread pools remains important, though not every new blocking task calls for a cached thread pool.

## 15. Case Study Exercise

An image-processing service receives tasks in batches. Each task can take from 100 ms to 20 seconds depending on image size. The development team plans to use:

~~~java
ExecutorService executor = Executors.newCachedThreadPool();
~~~

**Questions:**

1. When many tasks arrive together and are all processing large images, can the cached pool create additional workers?
2. Does `SynchronousQueue` hold a backlog of waiting tasks like `LinkedBlockingQueue`?
3. Why can a very large `maximumPoolSize` pose a risk to the service?
4. If switched to `newFixedThreadPool(8)`, are there still resource risks?
5. Which `ThreadPoolExecutor` configuration bounds both workers and waiting tasks?
6. If a task sets a `ThreadLocal` containing a request ID, what must be done before the worker runs the next task?
7. If migrating to virtual thread-per-task, where should image-processing resource limits be placed?

### Suggested Answers

1. Yes. When workers are busy and `SynchronousQueue` cannot hand off to a waiting worker, the cached pool can create new workers up to maximum.
2. No. `SynchronousQueue` is a direct handoff mechanism and does not store an ordinary backlog.
3. Many blocking tasks can create very many platform threads, increasing memory/native thread usage, scheduling overhead, and potentially exhausting resources.
4. Yes. Worker count is limited to 8, but the fixed pool factory uses an unbounded queue; backlog and memory can grow when producers outpace consumers.
5. Use finite core/max along with a bounded queue, e.g., core 4, max 8, `ArrayBlockingQueue<>(200)`, and a clear rejection policy.
6. Call `ThreadLocal.remove()` in `finally`, or restore context before the task ends.
7. Use a semaphore, limit concurrent image-processing tasks, bound downstream resources, or apply backpressure; virtual threads do not replace CPU/memory limits.

## 16. Executor Selection and Operations Checklist

Before putting a pool into an application:

1. **Classify the workload:** CPU-bound, blocking I/O, short tasks, or long tasks?
2. **Estimate concurrency:** how many tasks can run concurrently under normal and peak load?
3. **Choose the queue:** direct handoff, bounded queue, or unbounded queue; what is the rationale?
4. **Set reasonable core/max:** do not treat maximum as always-existing workers.
5. **Set keep-alive:** how long are idle workers kept; should core workers time out?
6. **Define overload behavior:** when the queue is full, reject, run on caller, or use another mechanism?
7. **Name workers:** use ThreadFactory to make logs, metrics, and investigation easier.
8. **Observe the pool:** monitor active count, pool size, queue size, completed task count, rejections, and wait times.
9. **Manage lifecycle:** shut down with a deadline, support interrupts, and do not leave workers alive beyond service lifecycle.
10. **Clean context:** clear ThreadLocal and restore state on every task exit path.
11. **Protect shared data:** different workers can run concurrently; use locks/atomics/concurrent collections when needed.
12. **Evaluate virtual threads:** use the per-task model when appropriate, but bound external resources via dedicated mechanisms.

Thread-reusing executors reduce worker creation overhead and decouple task scheduling from business logic. `newCachedThreadPool()` creates workers on demand, hands off directly via `SynchronousQueue`, reuses idle workers, and terminates idle workers after keep-alive; that very large maximum is precisely why it must be used with control. For services needing load bounds, bounded queues, explicit pool sizing, and rejection policies generally yield more predictable behavior. These principles remain valuable in modern Java, even as applications add virtual threads for suitable workloads.
