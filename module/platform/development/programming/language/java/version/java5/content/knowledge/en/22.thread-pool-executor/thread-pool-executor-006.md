# ThreadFactory in Custom Thread Pools

## 1. What problem does ThreadFactory solve?

`ThreadPoolExecutor` manages worker count, the work queue, worker lifetime, and task rejection policy. However, when a new worker thread needs to be created, the executor needs to know how that thread is created with its name, daemon status, priority, and uncaught error handling. The `java.util.concurrent.ThreadFactory` interface provides the extension point for that.

`ThreadFactory` was introduced alongside the concurrency APIs in Java 5 and is still used in modern Java. A custom factory usually handles:

- Naming threads so logs and thread dumps are easy to identify.
- Choosing daemon or non-daemon according to application lifecycle.
- Setting priority within reasonable bounds.
- Attaching an `UncaughtExceptionHandler` to record errors escaping `run()`.
- Setting the context class loader when the application has explicit requirements.
- Applying a consistent thread creation convention across a pool or group of services.

Key point to remember: **ThreadFactory creates worker threads, not a new thread for every task in a typical thread pool**. One worker is typically reused to run multiple tasks.

## 2. The ThreadFactory contract

The interface has one method:

```java
public interface ThreadFactory {
    Thread newThread(Runnable r);
}
```

The method takes a `Runnable` and returns the thread that will run it. For an executor, the `Runnable` passed in is usually the pool's internal worker object; that worker goes on to fetch and execute multiple tasks from the queue.

A valid factory must satisfy the following points:

1. Return a new `Thread` object for each worker creation.
2. The returned thread must **not yet be started**. The executor is responsible for calling `start()`.
3. Do not call `r.run()` directly inside `newThread()`.
4. Do not return an already-run thread or a thread already in use by another worker.
5. Do not return `null`; if a thread cannot be created, the executor cannot start the corresponding worker.

If the factory returns `null`, the executor may fail to create a worker and tasks in the queue may not execute. If the factory starts the thread before returning it, the executor may call `start()` again and hit `IllegalThreadStateException`. If the same `Thread` object is reused, a thread cannot be started a second time.

## 3. Using the default factory

`Executors.defaultThreadFactory()` returns the default factory commonly used by executor creation methods in `Executors`. The default factory creates threads that:

- Have names of the form `pool-N-thread-M`.
- Are non-daemon.
- Have standard priority `Thread.NORM_PRIORITY`.
- Belong to the thread group corresponding to the default factory.

Example:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

public class DefaultFactoryDemo {
    public static void main(String[] args) {
        ThreadFactory factory = Executors.defaultThreadFactory();
        ExecutorService executor = Executors.newFixedThreadPool(2, factory);

        try {
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println(Thread.currentThread().getName());
                }
            });
        } finally {
            executor.shutdown();
        }
    }
}
```

For ordinary applications, the default factory is usually sufficient. Only create a custom factory when there are explicit operational requirements such as thread naming conventions, daemon policy, or error-logging handlers.

## 4. Creating a NamedThreadFactory

A common factory is one that names threads by prefix and sequence number. Use `AtomicInteger` to assign numbers safely when multiple threads can concurrently request worker creation.

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class NamedThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger(1);
    private final String namePrefix;
    private final boolean daemon;

    public NamedThreadFactory(String namePrefix, boolean daemon) {
        if (namePrefix == null) {
            throw new NullPointerException("namePrefix");
        }
        this.namePrefix = namePrefix;
        this.daemon = daemon;
    }

    @Override
    public Thread newThread(Runnable task) {
        if (task == null) {
            throw new NullPointerException("task");
        }

        Thread thread = new Thread(
                task, namePrefix + sequence.getAndIncrement());
        thread.setDaemon(daemon);
        thread.setPriority(Thread.NORM_PRIORITY);
        return thread;
    }
}
```

Example:

```java
ThreadFactory factory = new NamedThreadFactory("payment-worker-", false);
Thread thread = factory.newThread(new Runnable() {
    @Override
    public void run() {
        System.out.println("Processing on "
                + Thread.currentThread().getName());
    }
});

// Thread chưa chạy; caller sở hữu việc start trong ví dụ độc lập.
thread.start();
```

The result has a name like `payment-worker-1`. When using this factory in `ThreadPoolExecutor`, do not manually call `start()` on the thread returned by the factory; the executor will start the worker.

### 4.1. Why does the name counter need to be thread-safe?

The pool may need to create multiple workers nearly simultaneously. If unsynchronized `int sequence++` is used, two calls to `newThread()` can receive the same number. `AtomicInteger.getAndIncrement()` performs atomic numbering, avoiding duplicate numbers from race conditions.

Thread names are an observation and diagnostic tool. They are not business identifiers of tasks; a worker can process many different tasks over its lifetime.

## 5. Customizing UncaughtExceptionHandler

A thread can have a `Thread.UncaughtExceptionHandler` attached to handle an exception escaping `run()` uncaught. The factory is a convenient place to attach the same handler to new workers.

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class LoggingThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger();

    @Override
    public Thread newThread(Runnable task) {
        Thread thread = new Thread(
                task, "report-worker-" + sequence.incrementAndGet());

        thread.setUncaughtExceptionHandler(
                new Thread.UncaughtExceptionHandler() {
                    @Override
                    public void uncaughtException(Thread failed, Throwable error) {
                        System.err.println("Uncaught in "
                                + failed.getName() + ": " + error);
                    }
                });

        return thread;
    }
}
```

This handler only handles errors that actually escape the thread's `run()`. Distinguish how tasks are submitted:

| Submission method | How exceptions are typically handled |
| --- | --- |
| `executor.execute(runnable)` | If `run()` throws an unchecked exception and does not catch it, the exception can escape the worker; the thread's uncaught exception handler is invoked |
| `executor.submit(runnable)` | The executor usually wraps the task in a `FutureTask`; the exception is stored in the Future, so it usually does not escape the worker's `run()` |
| `executor.submit(callable)` | The Callable's exception is stored in the Future; the caller receives it via `Future.get()` as `ExecutionException` |

Therefore, **attaching an UncaughtExceptionHandler is not a way to log all errors of submitted tasks**. For tasks sent via `submit()`, keep the Future and inspect `get()`, or implement an appropriate monitoring policy at the executor layer.

Example with `submit()`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService executor = Executors.newSingleThreadExecutor(
        new LoggingThreadFactory());

try {
    Future<?> future = executor.submit(new Runnable() {
        @Override
        public void run() {
            throw new IllegalStateException("report failed");
        }
    });

    try {
        future.get();
    } catch (ExecutionException ex) {
        System.err.println("Task failed: " + ex.getCause());
    }
} finally {
    executor.shutdown();
}
```

These are illustrative statements placed in a method that handles `InterruptedException` or declares `throws InterruptedException`. Without calling `get()` or otherwise observing the Future, an exception stored in the Future may go unrecorded by the application layer.

## 6. Combining ThreadFactory with ThreadPoolExecutor

`ThreadPoolExecutor`'s constructor allows passing a factory alongside pool parameters:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class CustomPoolDemo {
    public static void main(String[] args) {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                2,                              // corePoolSize
                4,                              // maximumPoolSize
                60L, TimeUnit.SECONDS,          // keepAliveTime
                new ArrayBlockingQueue<Runnable>(100),
                new NamedThreadFactory("invoice-worker-", false),
                new ThreadPoolExecutor.AbortPolicy());

        try {
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println("Handled by "
                            + Thread.currentThread().getName());
                }
            });
        } finally {
            executor.shutdown();
        }
    }
}
```

The factory at the sixth parameter position is responsible for creating threads when the pool needs new workers. The other parameters still determine worker count, queue, idle time, and rejection policy. **ThreadFactory does not determine queue capacity, accepted task count, or how backpressure operates.**

### 6.1. When is the factory called?

`ThreadPoolExecutor` does not necessarily create all workers when the constructor runs. A worker can be created when:

- A task is submitted and the running worker count is below `corePoolSize`.
- The queue has accepted a task, yet the pool needs to create the first worker to process the queue.
- A worker terminates abnormally and the pool needs a replacement to continue processing remaining work.
- The application explicitly calls `prestartCoreThread()` or `prestartAllCoreThreads()`.

Hence, `newThread()` is usually not called per task. A single worker thread can run many `Runnable`s consecutively.

### 6.2. Do not do heavy work inside newThread()

`newThread()` sits on the worker creation path. Avoid performing I/O, network calls, long lock waits, heavy system initialization, or waiting on an external service in this method. The factory should create and configure the thread quickly; if initializing business resources takes time, do it inside the task or a separate lifecycle with error management.

## 7. Daemon threads and application lifecycle

A daemon thread is a background thread that does not prevent the JVM from exiting when only daemon threads remain. Once all non-daemon threads finish, the JVM can exit even if daemon threads are still running. Therefore:

- Use non-daemon for work that must complete or clean up in a controlled manner before the application exits.
- Only use daemon for background work that can be abandoned when the JVM terminates.
- Do not rely on `finally` blocks of daemon threads to guarantee writing data or closing resources on JVM exit.
- Always have an explicit shutdown procedure for executors owning non-daemon workers.

`Executors.defaultThreadFactory()` creates non-daemon workers. If you set daemon to `true` yourself, understand that the JVM does not wait for those workers to finish merely because they are still running.

Daemon configuration example:

```java
ThreadFactory backgroundFactory =
        new NamedThreadFactory("metrics-background-", true);

ThreadPoolExecutor backgroundPool = new ThreadPoolExecutor(
        1, 1, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(50),
        backgroundFactory);
```

This is only appropriate if measurement tasks may be abandoned per application policy. Do not apply daemon status to payment transactions, critical data writes, or tasks that must be guaranteed to complete.

## 8. Priority and thread attributes

`ThreadFactory` can set priority, but priority is only a scheduling hint dependent on the JVM and operating system. Do not use priority to guarantee execution order, fairness, or SLAs.

In most application thread pools:

- Keep `Thread.NORM_PRIORITY` unless there is clear measured justification.
- Do not set maximum priority to "make important tasks run first"; use a priority queue or separate pools by work class if a priority policy is needed.
- Do not rely on priority to replace synchronization or resource limits.

The factory can also set the context class loader. A new thread usually inherits context class loader, daemon status, priority, and some context from the thread that created it. With a pool that reuses workers, context inherited when the worker is created **does not automatically update per task**.

In plugin, container, or application server applications, the context class loader must be set according to the platform contract. If per-request/task context is needed, wrap the task to set and restore context in `try/finally`; do not expect `ThreadFactory` to handle each task individually.

`InheritableThreadLocal` can also be inherited when the worker thread is created. Because workers are reused, the inherited value does not automatically change with the thread submitting each task. Do not use this inheritance mechanism as a general request-context propagation solution for thread pools.

## 9. Limitations and common mistakes

| Mistake or assumption | Consequence | Correct approach |
| --- | --- | --- |
| Returning `null` from `newThread()` | Executor cannot create worker; tasks may not progress | Always return a valid thread or report thread creation error clearly |
| Calling `thread.start()` inside the factory | Executor may start again and throw `IllegalThreadStateException` | Return thread in NEW state |
| Returning the same Thread across multiple calls | A thread cannot be restarted; new worker does not start | Create a new Thread each time |
| Calling `r.run()` instead of creating a Thread | Task runs immediately on the factory caller thread, breaking the worker model | Pass `r` to the Thread constructor |
| Thinking the factory is called for every task | Wrong assumption about thread count and lifecycle | Factory is called when the pool needs a worker |
| Setting daemon on every pool | JVM may exit while important work is still running | Choose daemon per lifecycle and shutdown policy |
| Thinking UncaughtExceptionHandler catches errors from every submit | FutureTask exceptions are usually held in the Future | Inspect the Future or design monitoring hooks |
| Using priority for business ordering | No guarantee of desired ordering | Use an appropriate queue/pool and scheduling policy |
| Inheriting request context from the worker-creating thread | Reused workers can retain stale context | Pass context explicitly and restore after the task |
| Performing I/O in newThread() | Slows worker creation, can stall submissions | Keep factory fast with minimal side effects |

## 10. Notes on using ThreadFactory in modern Java

`ThreadFactory` remains a useful interface for executors using platform threads, especially when consistent naming, daemon policy, and handlers are needed. However, modern Java also has virtual threads starting in Java 21:

- A virtual thread factory can be created with `Thread.ofVirtual().factory()`.
- `Executors.newThreadPerTaskExecutor(ThreadFactory)` can be used to create an executor running each task on a thread provided by the factory.
- For many blocking workloads, virtual threads are typically used in a one-thread-per-task model rather than pooling virtual threads into a fixed pool for reuse.

This is a different architectural choice from `ThreadPoolExecutor` managing a fixed number of platform workers. When using virtual threads, read the API contracts of the executor and factory carefully; do not carry platform-thread assumptions about daemon, priority, or pool sizing verbatim to every thread type.

For problems needing `ThreadPoolExecutor` and platform workers, a custom `ThreadFactory` remains the right configuration point. If only thread names or basic handlers are needed, keep the factory simple; if per-task context propagation is needed, implement it in a task wrapper rather than cramming all logic into the factory.

## 11. Combined example: pool with named threads and error logging

The following example uses a custom factory, a bounded queue, and an explicit rejection policy:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class ReportingPool {
    static final class ReportingThreadFactory implements ThreadFactory {
        private final AtomicInteger sequence = new AtomicInteger(1);

        @Override
        public Thread newThread(Runnable task) {
            Thread thread = new Thread(
                    task, "reporting-" + sequence.getAndIncrement());
            thread.setDaemon(false);
            thread.setPriority(Thread.NORM_PRIORITY);
            thread.setUncaughtExceptionHandler(
                    new Thread.UncaughtExceptionHandler() {
                        @Override
                        public void uncaughtException(
                                Thread failed, Throwable error) {
                            System.err.println("Worker terminated: "
                                    + failed.getName() + ", cause=" + error);
                        }
                    });
            return thread;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                2,
                4,
                30L,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<Runnable>(100),
                new ReportingThreadFactory(),
                new ThreadPoolExecutor.AbortPolicy());

        try {
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println("Running on "
                            + Thread.currentThread().getName());
                }
            });
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

In the example:

- Each worker is named `reporting-N`.
- Workers are non-daemon so the application lifecycle must manage shutdown explicitly.
- Priority is kept at standard level.
- The uncaught handler logs exceptions escaping the worker's `run()`.
- The queue is bounded to avoid unbounded work accumulation.
- `AbortPolicy` signals rejection with `RejectedExecutionException` when the pool cannot accept tasks under the configuration.

If `execute()` is changed to `submit()`, the task's exception is usually held in the Future. In that case, keep the Future and call `get()` to observe errors; the handler does not automatically receive all business errors.

## 12. Self-check exercises

1. Write a `ThreadFactory` naming `search-worker-1`, `search-worker-2`, ... using `AtomicInteger`. Explain why unsynchronized `int++` should not be used.
2. Use that factory with `ThreadPoolExecutor`. Submit multiple tasks and observe a single worker processing multiple different tasks.
3. Create a task throwing `RuntimeException`, run it with `execute()`, then run it with `submit()`. Compare the behavior of `UncaughtExceptionHandler` and `Future.get()`.
4. Test a factory returning `null` and explain why the executor cannot create workers to process the queue.
5. Try calling `start()` before returning the thread from the factory. Observe why the executor cannot start the same thread a second time.
6. Compare daemon and non-daemon. Why shouldn't critical data-writing tasks depend on daemon threads?
7. An application needs to pass a request ID per task. Why is setting `InheritableThreadLocal` only in `ThreadFactory` insufficient when workers are reused?
8. State a case where a virtual-thread-per-task executor should be used instead of a fixed platform-thread pool; explain the role of `ThreadFactory` in that choice.

## 13. Application principles

- Use `Executors.defaultThreadFactory()` when there are no custom configuration requirements.
- Use a custom factory to standardize names, daemon status, reasonable priority, and uncaught exception handlers.
- Return a new, unstarted `Thread`; let the executor manage starting and worker lifecycle.
- Keep `newThread()` fast, without performing business work or long I/O.
- Distinguish exceptions escaping a worker from exceptions held in a Future when using `submit()`.
- Do not treat daemon status, priority, or thread names as synchronization mechanisms or task priority policies.
- Pass per-task request context explicitly, without relying on context inherited when the worker is created.
- Manage executor shutdown according to lifecycle ownership; `ThreadFactory` does not replace the pool shutdown procedure.

`ThreadFactory` is a small extension point that directly impacts thread pool observability and operations. A simple factory that obeys the thread creation contract and standardizes lifecycle policy makes workers easier to track, errors easier to diagnose, and pool configuration easier to maintain.

## References

- [Java SE 25 API – ThreadFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadFactory.html) — contract for creating new threads for executors.
- [Java SE 25 API – ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — constructors taking `ThreadFactory`, worker management, and rejection policies.
- [Java SE 25 API – Executors.defaultThreadFactory()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html#defaultThreadFactory()) — default factory configuration.
- [Java SE 25 API – Thread.UncaughtExceptionHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.UncaughtExceptionHandler.html) — handling uncaught exceptions when a thread terminates.
- [Java SE 25 API – Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html) — daemon, priority, context class loader, and virtual threads.
- [Java SE 25 API – Executors.newThreadPerTaskExecutor(ThreadFactory)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html#newThreadPerTaskExecutor(java.util.concurrent.ThreadFactory)) — executor creating a separate thread per task.
