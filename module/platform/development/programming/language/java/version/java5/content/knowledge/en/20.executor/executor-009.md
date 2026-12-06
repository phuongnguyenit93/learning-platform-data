# ThreadFactory and Custom Thread Naming

## 1. Why Is ThreadFactory Needed?

In multi-threaded Java applications, an executor can create and manage many worker threads to execute tasks. When using only default convenience factories, threads typically receive auto-generated names following the JDK pattern. In real systems, thread names are useful for reading thread dumps, analyzing logs, tracking deadlocks, distinguishing workers of different components, and diagnosing operational errors.

`java.util.concurrent.ThreadFactory` is Java's standard interface, introduced in Java 5. It defines a small extension point: **creating a new thread for a Runnable**. The executor uses this factory when it needs to create a worker. Applications can customize the thread's name, daemon status, priority, or `UncaughtExceptionHandler` right at the creation site.

A good ThreadFactory helps answer operational questions:

- Which functional group does this thread belong to: HTTP, database, scheduler, billing, or background?
- Which worker was processing a task when an error occurred?
- Do threads of two different executors share duplicate names that make thread dumps hard to read?
- When a thread dies due to an unhandled exception, does the log show the thread name and cause?
- Is the new thread a platform thread or a virtual thread, and who is responsible for its lifecycle?

**Scope to distinguish:** ThreadFactory decides **how threads are created**. The executor decides **when workers are created, how many workers exist, how tasks enter the queue, and how shutdown works**. Naming threads does not create additional concurrency, does not control task priority order, and does not replace executor lifecycle management.

After this lesson, you can:

1. Explain the `ThreadFactory.newThread(Runnable)` contract.
2. Write a thread-naming factory with a counter that is safe when called concurrently.
3. Attach a factory to `ExecutorService`, `ThreadPoolExecutor`, and `ScheduledExecutorService`.
4. Choose daemon, priority, and exception handler purposefully.
5. Distinguish exceptions from tasks run with `execute()` vs. `submit()`.
6. Understand how to name platform threads and virtual threads in modern Java.
7. Design thread names useful for operations without putting sensitive data into names.

## 2. The ThreadFactory Contract

The interface has a very small form:

```java
@FunctionalInterface
public interface ThreadFactory {
    Thread newThread(Runnable r);
}
```

Each time the executor needs a new worker, it can call `newThread(r)` to ask the factory to create a thread to execute the provided runnable.

Key points of the contract:

- The factory creates a **new thread**, not reusing a previously created Thread.
- The returned thread must be in an **unstarted** state. The executor is responsible for calling `start()`.
- The factory may return `null` if the thread creation request is rejected.
- The factory should not call `start()` itself. If it starts the thread itself, the executor loses proper control of the worker lifecycle and might attempt to start an already-running thread.
- ThreadFactory is not required to create platform threads; a factory can create virtual threads on supporting JDKs.

A simple factory:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

final class SimpleNamedThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger(1);
    private final String prefix;

    SimpleNamedThreadFactory(String prefix) {
        this.prefix = prefix;
    }

    @Override
    public Thread newThread(Runnable task) {
        return new Thread(task, prefix + sequence.getAndIncrement());
    }
}
```

If passed the prefix `"payment-worker-"`, created threads are named `payment-worker-1`, `payment-worker-2`, etc.

### 2.1. Why Use AtomicInteger?

An executor can request worker creation from multiple threads or multiple execution paths. If using a plain `int` variable:

```java
// Không an toàn nếu nhiều thread cùng gọi newThread():
private int sequence;

// sequence++ có thể mất cập nhật.
```

Two concurrent calls may read the same value, produce duplicate names, or lose an increment. `AtomicInteger.getAndIncrement()` provides an atomic increment operation, suited to a naming counter.

This counter only guarantees unique sequence numbers within **one existing factory instance**. Two factories with the same prefix can produce duplicate names; if executors must be distinguished, give each factory its own prefix.

## 3. Designing Useful Thread Names

A good name typically consists of:

```text
<application-or-component>-<role>-<sequence>
```

Examples:

| Name | Meaning |
| --- | --- |
| `orders-api-worker-1` | Worker of the order-processing executor |
| `billing-scheduler-2` | Second thread of the billing scheduler |
| `image-resize-1` | Image-processing worker |
| `cache-refresh-3` | Cache-refresh worker |
| `report-export-2` | Report-export worker |

Names should:

- Be short, stable, and describe **the worker's role**.
- Have a distinct prefix per executor to make thread dumps easy to distinguish.
- Have a sequence number to identify individual threads within the same group.
- Not contain tokens, emails, account numbers, request payloads, or personal data.
- Not depend on task names if the worker is reused for multiple tasks.

**A thread name usually represents the worker, not the current task.** In a thread pool, one thread can sequentially run hundreds of tasks. If you rename the thread per task without restoring the original name, later logs and thread dumps become misleading.

If you need to attach a request ID, job ID, or tenant ID, prefer a logging context (such as a logging library's MDC) or trace/span attributes. You should not turn thread names into storage for data that changes with every request.

## 4. Complete Example: A Naming Factory for a Worker Pool

The example below creates two workers to process billing tasks. The factory configures prefix, sequence, daemon status, priority, and exception handler.

Saved in `NamedExecutorDemo.java`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class NamedExecutorDemo {

    static ThreadFactory namedThreadFactory(String prefix) {
        AtomicInteger sequence = new AtomicInteger(1);

        return task -> {
            Thread thread = new Thread(
                    task,
                    prefix + sequence.getAndIncrement());

            // Chọn rõ chính sách worker.
            thread.setDaemon(false);
            thread.setPriority(Thread.NORM_PRIORITY);

            thread.setUncaughtExceptionHandler((failedThread, error) -> {
                System.err.printf(
                        "Uncaught in %s: %s%n",
                        failedThread.getName(),
                        error.getClass().getSimpleName());
            });

            return thread; // Chưa start; Executor sẽ quản lý.
        };
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(
                2,
                namedThreadFactory("billing-worker-"));

        try {
            for (int i = 1; i <= 4; i++) {
                int jobId = i;

                executor.execute(() -> {
                    System.out.printf(
                            "%s handles job-%d%n",
                            Thread.currentThread().getName(),
                            jobId);
                });
            }
        } finally {
            shutdown(executor);
        }
    }

    private static void shutdown(ExecutorService executor) {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Compile and run:

```text
javac NamedExecutorDemo.java
java NamedExecutorDemo
```

Illustrative output (task and worker order may vary):

```text
billing-worker-1 handles job-1
billing-worker-2 handles job-2
billing-worker-1 handles job-3
billing-worker-2 handles job-4
```

What to observe:

1. Two threads are created with the prefix `billing-worker-`.
2. The thread pool can reuse the same worker for subsequent tasks.
3. `sequence` is assigned when a thread is created, not each time a task is submitted.
4. The executor calls `start()` and manages worker reuse/shutdown.
5. `shutdown()` stops accepting new tasks while giving accepted tasks a chance to complete; `awaitTermination()` waits within the chosen deadline.

The example does not guarantee all tasks always run on two workers or in submission order. Executor scheduling depends on when tasks are received, execution time, and worker availability.

## 5. Attaching ThreadFactory to Executors

Many executor APIs accept a ThreadFactory in constructors or factory methods.

### 5.1. Utility ExecutorService

```java
ThreadFactory factory = namedThreadFactory("search-worker-");

ExecutorService pool = Executors.newFixedThreadPool(4, factory);
```

Some commonly used convenience overloads:

| API | Meaning |
| --- | --- |
| `Executors.newFixedThreadPool(n, factory)` | Pool with fixed core worker count using the provided factory |
| `Executors.newSingleThreadExecutor(factory)` | Sequential executor using the provided factory |
| `Executors.newScheduledThreadPool(n, factory)` | Scheduler with specified core thread count |
| `Executors.newCachedThreadPool(factory)` | Pool able to scale workers up and down on demand |
| `Executors.newThreadPerTaskExecutor(factory)` | Creates a new thread for each task using the factory |

Different executors have different queue policies, worker counts, and lifecycles. ThreadFactory only changes how threads are created; it does not turn `newFixedThreadPool` into a bounded-queue pool or turn `newSingleThreadExecutor` into a parallel executor.

### 5.2. Direct ThreadPoolExecutor

When more detailed configuration is needed, pass the factory into the constructor:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,                       // corePoolSize
        4,                       // maximumPoolSize
        30,                      // keepAliveTime
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        namedThreadFactory("invoice-worker-"),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Here responsibilities are separated:

- `ThreadFactory` defines how workers are created.
- `ArrayBlockingQueue` bounds the number of waiting tasks.
- `corePoolSize` and `maximumPoolSize` control worker count according to the executor's rules.
- `RejectedExecutionHandler` defines the response when the executor cannot accept a task.
- `shutdown()/shutdownNow()` manages stopping the executor.

If you only change the ThreadFactory without reviewing the queue and rejection policy, the application can still accumulate a backlog or reject tasks under the existing configuration.

### 5.3. ScheduledThreadPoolExecutor

Schedulers can also use a custom factory:

```java
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(
                2,
                namedThreadFactory("cleanup-scheduler-"));

scheduler.schedule(
        () -> System.out.println(
                Thread.currentThread().getName() + " runs cleanup"),
        1,
        TimeUnit.MINUTES);
```

Worker names help identify the thread running periodic tasks. However, ThreadFactory does not govern the schedule, delay duration, policy for handling failed tasks, or whether a periodic task continues after an exception; those are separate contracts of the scheduler.

## 6. Thread Properties Commonly Configured in a Factory

ThreadFactory is the right place to configure stable worker properties before the executor starts them.

| Property | API | Meaning and Notes |
| --- | --- | --- |
| Name | `setName(String)` or constructor `Thread(Runnable, String)` | Use a stable prefix and sequence |
| Daemon | `setDaemon(boolean)` | Affects whether the thread keeps the JVM alive |
| Priority | `setPriority(int)` | Scheduler hint; not a task prioritization policy |
| Uncaught exception handler | `setUncaughtExceptionHandler(...)` | Handles uncaught errors escaping `run()` |
| Context class loader | `setContextClassLoader(...)` | Change only when the application/framework explicitly requires it |

### 6.1. Daemon vs. Non-Daemon

A new platform thread normally inherits daemon status from the thread that creates it. A factory can set it explicitly:

```java
thread.setDaemon(false);
```

- **Non-daemon threads** can keep the JVM running after other non-daemon threads have terminated.
- **Daemon threads** do not keep the JVM alive; when the JVM exits, remaining work on daemon threads can be stopped without completing a normal shutdown.

For workers processing tasks that must finish, generally keep them non-daemon and close the executor properly. Choose daemon for background tasks only when stopping work upon JVM exit is explicitly acceptable. Do not use daemon status to evade shutdown responsibility.

Virtual threads are daemon threads by Java's design; a virtual thread cannot be changed to non-daemon. If the application needs to wait for work to complete, manage the executor/lifecycle rather than relying on daemon status.

### 6.2. Thread Priority Does Not Replace Task Priority

`Thread.setPriority(...)` adjusts thread priority according to runtime/OS capabilities. It does not guarantee one business task executes before another, nor is it a reliable scheduling mechanism for SLAs.

Do not assign `MAX_PRIORITY` to urgent workers expecting every OS to process them first. If work prioritization is needed, use a queue/scheduler with a comparator or separate worker pools by policy. Thread priority should only be changed when there is a specific technical reason and it has been measured/tested on the deployment environment.

### 6.3. UncaughtExceptionHandler

A handler can be set per worker:

```java
thread.setUncaughtExceptionHandler((t, error) -> {
    System.err.printf(
            "Thread %s terminated: %s%n",
            t.getName(),
            error.getMessage());
});
```

The handler receives exceptions/errors that escape `run()` unhandled. This is a useful observation channel when a thread terminates abnormally, but **is not a general error handler for every task of an executor**.

You must distinguish `execute()` and `submit()`.

## 7. Exceptions Differ Between execute() and submit()

`ExecutorService.execute(Runnable)` submits a task to run without creating a result `Future`. If the task throws an uncaught unchecked exception outward, an executor implemented by `ThreadPoolExecutor` may let the exception escape the worker, terminating the worker; the thread's `UncaughtExceptionHandler` may be called. ThreadPoolExecutor can create another worker to keep maintaining the pool per configuration.

`submit()` usually wraps the task in a `FutureTask`. `FutureTask` records the exception into the future result; therefore the exception normally **does not escape the worker's `Runnable.run()`** and the uncaught handler does not receive it. The caller must call `Future.get()` to receive `ExecutionException`.

Example:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService executor = Executors.newSingleThreadExecutor(
        namedThreadFactory("task-worker-"));

try {
    executor.execute(() -> {
        throw new IllegalStateException("execute failed");
    });

    Future<?> future = executor.submit(() -> {
        throw new IllegalArgumentException("submit failed");
    });

    try {
        future.get();
    } catch (ExecutionException failure) {
        System.err.println(
                "Captured by Future: "
                + failure.getCause().getClass().getSimpleName());
    }
} finally {
    executor.shutdown();
}
```

With tasks using `submit()`, if `get()` is not called or there is no other error-collection mechanism, exceptions can remain inside the Future without surfacing as uncaught exceptions. Do not rely on the ThreadFactory handler to observe all business errors.

If using `ThreadPoolExecutor` and centralized observation of `submit()` tasks is also needed, consider overriding `afterExecute(Runnable, Throwable)` or wrapping tasks to record outcomes. With `FutureTask`, the `Throwable` parameter of `afterExecute` can be `null` even though the task failed; the implementation must check the Future appropriately and avoid calling `get()` in a way that blocks unexpectedly.

## 8. Default ThreadFactory and When to Replace It?

`Executors.defaultThreadFactory()` provides a default factory for utility executors. By the API contract, created threads belong to the same ThreadGroup, have `NORM_PRIORITY`, non-daemon status, and names following the pattern `pool-N-thread-M`.

Example:

```java
ExecutorService pool = Executors.newFixedThreadPool(2);
```

For small applications or where default names are clear enough, the default factory is a reasonable choice. There is no need to create a custom factory just because you can.

Use a custom factory when:

- The application has multiple pools and needs to distinguish functions in thread dumps.
- Thread names need to follow operational naming conventions.
- An uncaught exception handler needs to be set on platform workers.
- Explicit daemon/priority choices are needed.
- Virtual threads with a dedicated naming prefix need to be created.
- A specific thread creation policy must integrate with the runtime or container.

Do not create one shared factory across all components if the prefix cannot distinguish pools. A name like `worker-1` appearing across multiple executors will not help identify a thread's origin.

## 9. ThreadFactory in Modern Java: Platform Threads and Virtual Threads

Java 21 made virtual threads an official feature. ThreadFactory remains the abstraction used to supply threads, while modern JDKs allow creating factories from `Thread.Builder`.

### 9.1. Factory for Platform Threads

```java
import java.util.concurrent.ThreadFactory;

ThreadFactory platformFactory =
        Thread.ofPlatform()
                .name("platform-worker-", 1)
                .factory();
```

This factory creates platform threads with incrementing names based on the prefix. It is useful when you need to customize thread creation for an executor that still uses platform threads.

### 9.2. Factory for Virtual Threads

```java
import java.util.concurrent.ThreadFactory;

ThreadFactory virtualFactory =
        Thread.ofVirtual()
                .name("request-", 0)
                .factory();
```

It can be combined with an executor that creates one virtual thread per task:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor =
        Executors.newThreadPerTaskExecutor(virtualFactory)) {

    executor.submit(() -> {
        System.out.println(Thread.currentThread().getName());
    });
}
```

`Thread.ofVirtual()` and `Executors.newThreadPerTaskExecutor` are modern Java (Java 21) APIs. Each task is assigned to a new virtual thread; this is **not** a pool reusing a fixed group of virtual workers.

Virtual threads fit many tasks with I/O wait time. However, creating very many virtual threads does not mean the application can accept unbounded load. Admission control, connection limits, downstream resource limits, and cancellation/timeouts are still required.

### 9.3. Naming Does Not Change Thread Nature

The name `request-42` does not reveal whether it is a platform or virtual thread. When diagnosing, you can use `Thread.isVirtual()` on supporting JDKs:

```java
Thread current = Thread.currentThread();

System.out.println(current.getName());
System.out.println(current.isVirtual());
```

Virtual threads have several characteristics different from platform threads:

- Are daemon threads.
- Priority is always normal; changing priority does not create a business priority policy.
- Should not be treated as a scarce resource needing pooling like platform workers.
- ThreadFactory only creates and configures threads; the executor remains responsible for task lifecycle.

If a module must stay compatible with JDKs older than Java 21, `Thread.ofPlatform`/`Thread.ofVirtual` API usage must be kept in source dedicated to modern JDKs or separated into an appropriate module. Do not call these APIs in code that must compile on older JDKs.

## 10. Thread Names and Observability

Thread names are most useful when used consistently across multiple tools:

- **Thread dumps:** identify which pool is blocking, waiting on a lock, or running a specific stack trace.
- **Logs:** each log event can include the thread name to identify the executing component.
- **Java Flight Recorder (JFR):** thread names aid in reading thread events and activity.
- **Metrics:** names/prefixes help group metrics by worker pool if the instrumentation system supports it.

An easy-to-manage convention:

```text
<service>-<subsystem>-<role>-<number>
orders-payment-worker-1
orders-payment-scheduler-1
orders-index-refresh-2
```

Avoid putting into names:

- Access tokens, session IDs, or authentication info.
- Emails, phone numbers, customer IDs, or personal data.
- URLs with query strings, SQL, or payloads.
- Request IDs that change continuously if workers are reused.

If logs need to show which task is running on a worker, attach the task ID to the log context and clear/restore the context after the task. Thread names should remain stable per worker so observability data is not polluted.

### 10.1. Should You Rename the Thread per Task?

You can call `Thread.currentThread().setName(...)`, but with a thread pool this requires discipline:

1. Save the old name before changing it.
2. Rename only for the duration of the task if truly needed.
3. Restore the old name in `finally`.
4. Do not put sensitive information into the name.
5. Consider overhead and impact on profilers/monitoring.

Example:

```java
Runnable task = () -> {
    Thread thread = Thread.currentThread();
    String previousName = thread.getName();

    try {
        thread.setName(previousName + "-job-17");
        process();
    } finally {
        thread.setName(previousName);
    }
};
```

This approach is only illustrative. For production systems, log context/tracing is usually more appropriate than changing thread names per task. If code fails to restore the name, the next task may run on a worker carrying the previous task's name.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `thread.start()` right inside `newThread()` | Executor receives an already-started thread and loses proper lifecycle control | Return a new thread in an unstarted state |
| Returning the same Thread for multiple calls | A thread cannot be restarted; the executor hits thread-state errors | Each worker creation must return a new Thread |
| Using `int sequence++` in a shared factory | Can create duplicate names on concurrent calls | Use `AtomicInteger` or a thread-safe numbering mechanism |
| Every pool using prefix `worker-` | Hard to distinguish in thread dumps and logs | Use prefixes by service/subsystem/role |
| Setting `daemon=true` for tasks that must complete | JVM can exit while work is unfinished | Use non-daemon and shut down the executor in a controlled way |
| Using thread priority to prioritize tasks | Does not guarantee business processing order | Use a queue/scheduler or policy-based worker pools |
| Thinking uncaught handler catches all exceptions from `submit()` | Exceptions stored in Future may never reach the handler | Observe `Future.get()`, `afterExecute`, or a task wrapper |
| Renaming worker per task without restoring | Subsequent tasks carry the previous task's name | Keep names stable or restore in `finally` |
| Factory returning `null` without a policy | Executor may fail to create workers to process the queue | Only reject thread creation intentionally and monitor consequences |
| Using ThreadFactory in place of shutdown management | Workers may stay alive or tasks be cut short | Manage `ExecutorService` lifecycle separately |
| Using virtual threads and assuming unlimited load | Database/API overload or downstream exhaustion | Admission control, timeouts, and resource limits |
| Putting sensitive data into thread names | Leaks through logs, dumps, or monitoring tools | Use only stable role labels, never user data |

## 12. Implementation Checklist

Before deploying a ThreadFactory into an application:

1. **Role:** Does the thread name prefix identify the service and pool?
2. **Uniqueness:** Is the sequence safe when multiple threads request worker creation concurrently?
3. **Contract:** Does the factory return a new, unstarted thread without reusing old threads?
4. **Daemon:** Is work allowed to be terminated when the JVM exits?
5. **Priority:** Is there a concrete reason to alter priority, or should task priority be handled in the queue?
6. **Exceptions:** Do tasks use `execute` or `submit`? Are errors observed via handler, Future, or hook?
7. **Lifecycle:** Who shuts down the executor, awaits completion, and handles interruption?
8. **Queue/rejection:** Is the queue appropriately bounded and is the rejection policy clear?
9. **Observability:** Are thread names helpful in thread dumps, logs, and JFR?
10. **Security:** Do names contain no tokens, personal data, or payloads?
11. **Thread model:** Does the executor use platform or virtual threads? Are APIs chosen correctly for the target JDK?
12. **Testing:** Have prefix, sequence, daemon/priority settings, and behavior when the factory fails to create a thread been verified?

## 13. Self-Assessment Exercises

### Exercise 1. Thread Name Counter

Why can the following snippet produce duplicate names if the factory is called concurrently?

```java
final class UnsafeFactory implements ThreadFactory {
    private int sequence;

    @Override
    public Thread newThread(Runnable task) {
        return new Thread(task, "worker-" + sequence++);
    }
}
```

**Answer:** `sequence++` is not atomic. Multiple calls can read the same value before writing back, creating duplicate names or losing increments. Use `AtomicInteger.getAndIncrement()`.

### Exercise 2. Who Starts the Thread?

A ThreadFactory creates a thread and calls `start()` before returning. The executor then receives this thread. Why is this a design error?

**Answer:** The contract requires a new unstarted thread; the executor manages starting and worker lifecycle. A factory starting the thread itself strips the executor of control and may cause the executor to call start again on an already-running thread.

### Exercise 3. Exception Handler

A task throws `IllegalStateException`. When submitted via `execute()` and when submitted via `submit()`, is the handler guaranteed to receive the error in both cases?

**Answer:** No. For tasks via `execute()`, uncaught unchecked exceptions escaping the worker can reach the uncaught handler. With `submit()`, FutureTask usually catches the exception and stores it in the Future; the caller needs to observe `Future.get()` or another error-collection mechanism.

### Exercise 4. Thread Name or Task Name?

A pool of 4 workers handles millions of requests. Should the thread name be set to the request ID for every task?

**Answer:** Not by default. Workers are reused, so thread names should stay stable to identify workers. Use log context or tracing to record request IDs; if renaming is unavoidable, restore the name in `finally` and avoid sensitive data.

### Exercise 5. Virtual Threads

An application uses `Thread.ofVirtual().name("request-", 0).factory()`. Does this factory create a fixed-size pool of virtual threads?

**Answer:** No. It is a factory creating named virtual threads; count and usage are decided by the executor. `newThreadPerTaskExecutor` creates a new thread for each task, not reusing a fixed pool of virtual workers.

### Exercise 6. Setting Daemon

A worker processing critical payments is set to `daemon=true` so the application "exits easily". What is the risk and what should be done?

**Answer:** The JVM does not wait for daemon threads to keep the process alive; running tasks may be halted when the JVM exits. Use an explicit executor lifecycle, shut down with a deadline, wait for tasks to finish, and handle unfinished work under a durability contract.

## 14. References

- [Java SE 25 API — `java.util.concurrent.ThreadFactory`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadFactory.html): contract for creating new threads for an executor.
- [Java SE 25 API — `Executors`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): factory methods for executors and thread-per-task executors.
- [Java SE 25 API — `Thread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): thread names, daemon, priority, uncaught exception handler, and platform/virtual thread builders.
- [Java SE 25 API — `Thread.Builder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.Builder.html): creating factories from platform or virtual thread builders.
- [Java SE 25 API — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): how executors use ThreadFactory, worker lifecycle, queues, and rejection policies.
- [Java SE 25 API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): retrieving results and exceptions of submitted tasks.

**Takeaway:** ThreadFactory is the extension point for **creating and configuring threads**, most commonly used to name workers consistently and aid diagnostics. The factory must return a new unstarted thread; the executor owns the lifecycle. Use a thread-safe counter, role-based prefixes, deliberate daemon/priority settings, and distinguish errors escaping `execute()` from exceptions stored in `Future` when using `submit()`.
