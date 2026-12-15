# Executors.newThreadPerTaskExecutor with ThreadFactory

`Executors.newThreadPerTaskExecutor(ThreadFactory)` creates an `ExecutorService` that starts a new thread for each submitted task. The distinguishing feature of this API is that the application supplies a `ThreadFactory` to determine the type and configuration of threads created. The factory can create platform threads or virtual threads, depending on workload needs.

In Java 21, this API is useful when you want to keep the thread-per-task model while customizing thread creation, such as naming threads or choosing virtual threads. If you want virtual threads with default configuration, you can directly use `Executors.newVirtualThreadPerTaskExecutor()`. Both APIs create a new thread for each task; they do not create a worker pool to reuse threads.

## 1. API and How It Works

Syntax:

```java
ThreadFactory factory = ...;

ExecutorService executor =
        Executors.newThreadPerTaskExecutor(factory);
```

The method takes a `ThreadFactory` object. Each time the executor receives a task, it asks the factory to create a thread to execute that task. The executor is responsible for starting the thread and managing its execution lifecycle.

Key points:

- Each task is executed on a new thread provided by the factory.
- The number of threads the executor creates is not bounded by a fixed pool size.
- The thread type depends on the `ThreadFactory`: platform thread or virtual thread.
- The executor does not reuse a completed thread for the next task.
- Limiting resources or the number of accepted tasks is the application's separate responsibility.

`ThreadFactory` belongs to the `java.util.concurrent` package. It is an interface used to create threads for tasks. Java provides factories through the `Thread` builders, so you usually do not need to implement this interface yourself.

## 2. Creating an Executor with a Virtual Thread Factory

In Java 21, you can create a virtual thread factory with `Thread.ofVirtual().factory()`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

class Main {
    public static void main(String[] args) throws Exception {
        ThreadFactory factory = Thread.ofVirtual().factory();

        try (ExecutorService executor =
                     Executors.newThreadPerTaskExecutor(factory)) {

            var first = executor.submit(() -> {
                System.out.println("Virtual? "
                        + Thread.currentThread().isVirtual());
                return "profile loaded";
            });

            var second = executor.submit(() -> "orders loaded");

            System.out.println(first.get());
            System.out.println(second.get());
        }
    }
}
```

Each call to `submit` creates a new virtual thread. In the example, `Thread.currentThread().isVirtual()` returns `true` when the task runs on a virtual thread.

The factory only creates a thread with the chosen configuration; the executor still handles starting the thread for each task. Do not call `start()` inside the factory. Return a new unstarted thread so the executor manages execution.

## 3. Naming Virtual Threads with ThreadFactory

A common reason to pass a custom factory is to name threads so that logs, thread dumps, and diagnostic tools are easier to inspect.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

class Main {
    public static void main(String[] args) {
        ThreadFactory factory = Thread.ofVirtual()
                .name("request-", 0)
                .factory();

        try (ExecutorService executor =
                     Executors.newThreadPerTaskExecutor(factory)) {

            for (int i = 0; i < 3; i++) {
                executor.submit(() ->
                        System.out.println(Thread.currentThread().getName()));
            }
        }
    }
}
```

With the prefix `request-` and counter starting at 0, the created threads are named `request-0`, `request-1`, `request-2`. Each task still gets its own virtual thread.

Thread naming is useful for observability and diagnostics, but thread names are not a business identification mechanism. If you need to trace a request or job across multiple components, use a dedicated request ID or job ID in the logging/tracing context.

## 4. Using a Platform Thread Factory

`ThreadFactory` does not have to create virtual threads. You can use `Thread.ofPlatform().factory()` to create a platform thread for each task:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

class Main {
    public static void main(String[] args) {
        ThreadFactory factory = Thread.ofPlatform()
                .name("platform-task-", 0)
                .factory();

        try (ExecutorService executor =
                     Executors.newThreadPerTaskExecutor(factory)) {

            executor.submit(() ->
                    System.out.println(Thread.currentThread()));
        }
    }
}
```

In this case, the executor creates a new platform thread for each task. This approach can be useful when platform thread behavior is required or when integrating with components that depend on platform threads. However, creating unbounded platform threads per task can consume significant OS resources as load increases.

Do not choose platform thread-per-task as a replacement for a thread pool in workloads with large task counts. If the goal is handling many concurrent blocking tasks, virtual threads are usually more appropriate. If the goal is limiting CPU-bound parallelism, an executor with a bounded number of platform workers is usually more appropriate.

## 5. Comparison with newVirtualThreadPerTaskExecutor

Java 21 also provides `Executors.newVirtualThreadPerTaskExecutor()`. This API is a convenient way to create an executor that runs one virtual thread per task without passing a factory yourself.

In terms of configuration, it is equivalent to:

```java
Executors.newThreadPerTaskExecutor(
        Thread.ofVirtual().factory()
);
```

| API | Thread created | When to use |
|---|---|---|
| `newThreadPerTaskExecutor(factory)` | Based on the thread type created by the factory | Need to choose platform/virtual threads or configure the factory |
| `newVirtualThreadPerTaskExecutor()` | Virtual thread | Want the default virtual-thread-per-task model |
| `newFixedThreadPool(n)` | A fixed number of platform worker threads by default | Need to limit the number of workers running in parallel |

If you do not need to customize the factory, `newVirtualThreadPerTaskExecutor()` generally expresses intent more clearly. If you need to name virtual threads or provide a custom factory configuration, `newThreadPerTaskExecutor(factory)` enables that.

Neither thread-per-task executor limits the number of threads by a pool size. Do not confuse using `ExecutorService` with using a thread pool: `ExecutorService` is an abstraction for managing task execution, while the thread creation and management strategy depends on the implementation.

## 6. What Are the Responsibilities of ThreadFactory?

`ThreadFactory` determines how a thread is created. A factory can choose the thread type and set certain attributes before the thread is started.

For example, a factory creating named virtual threads:

```java
ThreadFactory factory = Thread.ofVirtual()
        .name("worker-", 1)
        .factory();
```

Some attributes configurable through `Thread.Builder` before calling `factory()`:

- Thread type: `ofVirtual()` or `ofPlatform()`.
- Thread name: `name(prefix, start)` or `name(name)`.
- Uncaught exception handler: `uncaughtExceptionHandler(...)`.
- Other applicable attributes provided by the respective builder.

A factory is not the place to submit tasks, wait for results, or limit concurrency. Those responsibilities belong to the executor or the application's load coordination mechanism.

When implementing `ThreadFactory` yourself, follow these rules:

1. Create a new `Thread` object on each invocation.
2. Attach the received `Runnable` to the newly created thread.
3. Return an unstarted thread so the executor calls `start()`.
4. Do not return the same thread for multiple tasks.
5. Do not execute the task directly inside `newThread`; the factory only creates the thread.

A simple custom factory example:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

class NamedPlatformThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger();

    @Override
    public Thread newThread(Runnable task) {
        return Thread.ofPlatform()
                .name("job-" + sequence.getAndIncrement())
                .unstarted(task);
    }
}
```

You can pass this factory to `newThreadPerTaskExecutor`:

```java
try (var executor = Executors.newThreadPerTaskExecutor(
        new NamedPlatformThreadFactory())) {
    executor.submit(() -> processJob());
}
```

The example above intentionally uses platform threads to demonstrate a custom-implemented factory. In applications with many blocking tasks, consider a virtual thread factory to avoid creating large numbers of platform threads.

## 7. Managing the Executor Lifecycle

An executor created with `newThreadPerTaskExecutor` is still an `ExecutorService`, so you can submit tasks using `execute` or `submit`, obtain results via `Future`, and manage shutdown using standard APIs.

With Java 21, you can use `try-with-resources`:

```java
try (var executor = Executors.newThreadPerTaskExecutor(
        Thread.ofVirtual().name("io-", 0).factory())) {

    var result = executor.submit(() -> loadRemoteData());
    System.out.println(result.get());
}
```

Upon exiting the `try` block, `close()` closes the executor: it stops accepting new tasks and waits for submitted tasks to complete. This prevents the executor from outliving its intended scope of work.

If explicit shutdown management is required, you can use `shutdown()`, `awaitTermination(...)`, and `shutdownNow()` according to the application's stop policy. Cancelling a task via `Future.cancel(true)` sends an interrupt to the executing thread; task code must respond to interruption appropriately.

Do not create a new executor for each small request and forget to close it. Define an appropriate lifecycle scope for the task group and close the executor when that group of work finishes.

## 8. Thread-Per-Task Does Not Automatically Limit Resources

This executor creates one thread per task, so the thread count can grow with the number of submitted tasks. `ThreadFactory` only decides the thread type and configuration; it does not bound concurrent tasks and does not create backpressure.

With virtual threads, per-thread overhead is low, yet each task may still hold memory, sockets, request bodies, or wait on external resources. With platform threads, creating large numbers of threads places even heavier pressure on the operating system.

If you need to limit concurrent database accesses, use a semaphore or connection pool:

```java
import java.util.concurrent.Semaphore;

class DatabaseGateway {
    private final Semaphore permits = new Semaphore(12);

    String load(String id) throws InterruptedException {
        permits.acquire();
        try {
            return query(id);
        } finally {
            permits.release();
        }
    }

    private String query(String id) {
        return "row-" + id;
    }
}
```

When using a thread-per-task executor, each task can still execute on its own thread; the semaphore limits how many tasks enter the database access section concurrently. If you also need to limit how many tasks are accepted overall, design admission control or a bounded queue at the work intake layer.

Do not create a fixed pool of virtual thread workers just to replace a semaphore. Doing so throttles all tasks to that worker count, including tasks that do not use the resource being protected.

## 9. Exception Handling and Task Tracking

When using `submit`, the executor returns a `Future`. Exceptions thrown inside the task are stored in the `Future` and observed when `get()` is called:

```java
try (var executor = Executors.newThreadPerTaskExecutor(
        Thread.ofVirtual().factory())) {

    var result = executor.submit(() -> {
        throw new IllegalStateException("Unable to load data");
    });

    try {
        result.get();
    } catch (java.util.concurrent.ExecutionException ex) {
        System.err.println("Task failed: " + ex.getCause());
    }
}
```

If using `execute(Runnable)`, the task has no `Future` to retrieve results. With a thread factory configured with an uncaught exception handler, the handler can receive unhandled exceptions that escape the task thread. Choose `submit` when you need to retrieve results or observe exceptions via `Future`.

`ThreadFactory` can configure a handler, but a handler does not replace business error handling. With `submit`, the exception is captured inside the `Future`, so do not expect the uncaught exception handler to receive that exception. The application must read the `Future` or use an appropriate result-collection mechanism to avoid missing errors.

## 10. When to Use newThreadPerTaskExecutor?

| Need | Choice |
|---|---|
| One virtual thread per task with no extra configuration | `newVirtualThreadPerTaskExecutor()` |
| One virtual thread per task with custom name or handler | `newThreadPerTaskExecutor(Thread.ofVirtual()...factory())` |
| One platform thread per task with custom configuration | `newThreadPerTaskExecutor(Thread.ofPlatform()...factory())`, only when load and resources allow |
| Need to bound the number of platform workers for CPU-bound tasks | Executor with a bounded number of workers |
| Need to limit concurrent database/API accesses | Thread-per-task combined with Semaphore, connection pool, or rate limiter |
| Need to limit the number of queued tasks accepted | Admission control or bounded queue |

## 11. Common Mistakes

| Issue | Cause | Remedy |
|---|---|---|
| Thinking `newThreadPerTaskExecutor` is a thread pool | Confusing `ExecutorService` with a worker pool strategy | Remember that each task receives a new thread |
| Factory creates platform threads for a very large I/O workload | Platform threads consume substantial OS resources | Consider a virtual thread factory |
| Factory returns the same `Thread` for multiple tasks | A `Thread` cannot be restarted after it finishes | Create a new thread for each factory call |
| Calling `start()` inside the factory | The executor is also responsible for starting the thread | Return an unstarted thread |
| Thinking `ThreadFactory` limits concurrency | The factory only creates and configures threads | Use a semaphore, admission control, or bounded queue |
| Not closing the executor | Tasks and threads may persist outside the intended scope | Use `try-with-resources` or explicit shutdown |
| Relying on an uncaught exception handler to receive errors from every submitted task | `submit` stores exceptions in the `Future` | Inspect the `Future` or collect task results |

## 12. Usage Rules in Java 21

When using `Executors.newThreadPerTaskExecutor(ThreadFactory)`, determine the thread type to use up front:

1. Choose `Thread.ofVirtual().factory()` for workloads with many blocking tasks and high concurrency needs.
2. Choose `Thread.ofPlatform().factory()` when a dedicated platform thread per task is genuinely needed and resource limits are accounted for.
3. Use `Thread.Builder` to name or configure threads before creating the factory.
4. Ensure the factory returns a new, unstarted thread for every task.
5. Use `newVirtualThreadPerTaskExecutor()` if factory customization is not needed.
6. Limit resources at the exact point of use with a semaphore, connection pool, or rate limiter.
7. Manage the executor lifecycle, `Future` instances, and interruption explicitly.

`newThreadPerTaskExecutor(ThreadFactory)` decouples the thread creation policy from task execution logic. As a result, the same executor model can use platform threads or virtual threads depending on the factory configuration. In Java 21, combining this API with a virtual thread factory is a flexible way to apply thread-per-task while retaining control over thread names and selected thread attributes.

## References

- [Oracle Java SE 21 API — Executors.newThreadPerTaskExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html#newThreadPerTaskExecutor(java.util.concurrent.ThreadFactory))
- [Oracle Java SE 21 API — ThreadFactory](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadFactory.html)
- [Oracle Java SE 21 API — Thread.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.html)
- [Oracle Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
