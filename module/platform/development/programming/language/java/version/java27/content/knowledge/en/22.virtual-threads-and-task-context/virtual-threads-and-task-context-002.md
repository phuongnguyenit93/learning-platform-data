# Creating Virtual Threads with Builders and Per-Task Executors in Java 27

A **virtual thread** is a kind of `Thread` managed by the Java runtime that has much lower resource overhead in typical cases than creating a dedicated platform thread for every request. It serves as the foundation for continuing to write Java code in the style of **one sequential execution flow per task**, while enabling an application to handle a great many tasks waiting on I/O.

In **Java 27**, there are two key ways to create virtual threads worth learning:

1. **`Thread.ofVirtual()` and `Thread.Builder.OfVirtual`** — directly create a virtual thread, name it, configure it, and explicitly call `start()`/`join()`.
2. **`Executors.newVirtualThreadPerTaskExecutor()`** — accept tasks and create **a new virtual thread for each task**, integrating `Future`, `submit`, `invokeAll`, and the `ExecutorService` lifecycle.

This lesson belongs to the chapter **Virtual Threads and Task Context** of the module **Java 27 and Related Topics**. All main examples use stable standard APIs, requiring no `--enable-preview`. The focus is on creating, managing, and choosing execution strategies, rather than simply calling a method.

## 1. What problem do virtual threads solve?

Under the **platform thread** model, most Java implementations map a Java thread to an operating system thread. The number of platform threads that can be created and maintained is bounded by memory, stack space, OS scheduling, and machine resources.

In **I/O-bound** applications such as HTTP services, database queries, remote service calls, or handling many connections with wait times, each task may consume very little CPU while being blocked for long periods. Virtual threads allow the Java runtime to **suspend a waiting task** and yield the underlying platform thread to another task when the blocking operation supports this mechanism.

```text
Many virtual threads (tasks):
    VT-A ── waiting on HTTP ───────────► continues
    VT-B ── waiting on database ──► continues
    VT-C ── executing ──► waiting on I/O ──► continues

A few platform threads (carriers):
    carrier-1: runs A → runs C → runs B → ...
    carrier-2: runs B → runs A → ...
```

The diagram is illustrative only. The runtime chooses when to attach (*mount*) a virtual thread onto a carrier and detach (*unmount*) it according to its scheduling mechanism; **there is no guarantee that a virtual thread always uses the same carrier**.

Virtual threads are very useful when there are **many tasks spending most of their time waiting**. They **do not make the CPU faster**, do not turn synchronous code into non-blocking code in the OS sense, and do not replace transaction management, connection limits, timeouts, or data synchronization.

### 1.1. Key differences

| Characteristic | Platform thread | Virtual thread |
| --- | --- | --- |
| Java execution unit | `Thread` | `Thread` |
| Who primarily schedules? | Operating system | Java runtime, running via carrier platform threads |
| Cost for large numbers of I/O-waiting tasks | Typically higher | Typically significantly lower |
| Suited for | CPU-bound and diverse workloads | Many independent tasks, mostly waiting on I/O |
| `Thread.currentThread()` behavior | Returns current platform thread | Returns current **virtual thread** |
| Completion waiting mechanism | `join()`, executor/Future | Also `join()`, executor/Future |
| Thread-local variables? | Yes | Yes, though cost/context must be considered |
| Infinite resource? | No | **No**: each task, stack, context, and I/O still consumes resources |

Do not picture "virtual thread = platform thread sliced into fixed slots." A virtual thread is a Thread object with its own lifecycle; a carrier is simply a runtime resource used to execute them.

## 2. Quickly creating a virtual thread with `Thread.ofVirtual().start(...)`

The simplest form:

```java
public class FirstVirtualThread {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofVirtual().start(() -> {
            System.out.println("Is virtual? "
                    + Thread.currentThread().isVirtual());
        });

        worker.join();
    }
}
```

Output:

```text
Is virtual? true
```

Explanation:

1. `Thread.ofVirtual()` returns a `Thread.Builder.OfVirtual`.
2. `start(Runnable task)` **creates and starts** a virtual thread executing `task`.
3. `Thread.currentThread()` inside the lambda returns the executing virtual thread, **not the carrier thread**.
4. `isVirtual()` checks the thread type.
5. `worker.join()` makes the calling thread wait until `worker` terminates.

**Do not omit `join()` in short examples just because "the thread is lightweight and fast."** Virtual threads are daemon threads; on their own they do not keep the JVM alive. If `main` finishes and no other non-daemon threads remain, the program can exit before the virtual task completes.

### 2.1. `Thread.startVirtualThread(...)`: shorthand syntax

Java provides a convenience factory:

```java
Thread task = Thread.startVirtualThread(() -> {
    System.out.println(Thread.currentThread().isVirtual());
});

task.join();
```

This form is suitable when you simply need to **launch a task immediately** without configuring the builder. It also returns a `Thread` so you can `join` or `interrupt` it.

There is no "virtual thread pool" behind these two calls; each invocation creates a new virtual thread for the supplied task.

## 3. `unstarted(...)`: create first, start later

If you want to create the Thread object before scheduling it to run:

```java
Runnable job = () -> System.out.println("Processing");

Thread worker = Thread.ofVirtual()
        .name("import-customer")
        .unstarted(job);

System.out.println(worker.getState()); // NEW
System.out.println(worker.isVirtual()); // true

worker.start();
worker.join();
```

Distinctions:

| API | On return | Next step |
| --- | --- | --- |
| `Thread.ofVirtual().start(task)` | Virtual thread **already started** | Can `join()`, `interrupt()` |
| `Thread.ofVirtual().unstarted(task)` | Virtual thread in `NEW` state | Must call `start()` when ready to run |
| `Thread.startVirtualThread(task)` | Virtual thread **already started** | Can `join()` |
| `ThreadFactory.newThread(task)` | An **unstarted** thread | Must call `start()` or pass to an appropriate management mechanism |

`Thread.start()` can only be called **once** per Thread. Attempting to call it again after the thread has been started causes the JVM to throw `IllegalThreadStateException`, even if that task has already finished. To run the behavior again, create a **new Thread**.

`unstarted` is useful when code needs to attach metadata or register the Thread object before starting. For batch-processing applications, it is usually better to hand lifecycle management to an executor rather than manually managing thousands of Thread objects.

## 4. Builders for naming, factories, and exception handling

`Thread.ofVirtual()` creates a builder with the current configuration operations:

```java
Thread.Builder.OfVirtual builder = Thread.ofVirtual()
        .name("order-", 0)
        .inheritInheritableThreadLocals(false)
        .uncaughtExceptionHandler((thread, error) ->
                System.err.println(thread.getName() + ": " + error));
```

Key APIs:

| Builder method | Purpose | Notes |
| --- | --- | --- |
| `name("worker-a")` | Sets a fixed name | Suitable for a single thread |
| `name("worker-", 0)` | Sets a prefix + counter | Threads created by the builder/factory get distinct names |
| `inheritInheritableThreadLocals(false)` | Does not inherit initial `InheritableThreadLocal` values | Important when you do not want to carry context from the creating thread |
| `uncaughtExceptionHandler(handler)` | Handles uncaught exceptions from a `Runnable` | Independent of error reporting via `Future` |
| `start(task)` | Creates and starts immediately | Returns `Thread` |
| `unstarted(task)` | Creates without starting | Returns `Thread` |
| `factory()` | Creates a `ThreadFactory` with the builder's configuration | Suitable for custom executors |

### 4.1. Naming for task observability

Virtual threads **do not have a default name**; `getName()` may return an empty string. When inspecting logs, stack traces, or diagnostic tools, meaningful names help identify tasks.

```java
Thread job = Thread.ofVirtual()
        .name("report-generator")
        .start(() -> System.out.println(Thread.currentThread().getName()));

job.join();
```

Output:

```text
report-generator
```

When there are multiple tasks, use a prefix and counter instead of giving all of them the same name:

```java
ThreadFactory factory = Thread.ofVirtual()
        .name("request-", 1)
        .factory();

Thread first = factory.newThread(
        () -> System.out.println(Thread.currentThread().getName()));
Thread second = factory.newThread(
        () -> System.out.println(Thread.currentThread().getName()));

first.start();
second.start();

first.join();
second.join();
```

The two threads are named `request-1` and `request-2` respectively, though **the order printed to the console is not guaranteed**. A factory created from a builder is safe for creating threads from multiple concurrent threads; you do not need to synchronize manually just to assign counter-based names from the factory.

### 4.2. Uncaught exception handlers do not replace `Future.get()`

When starting a `Runnable` directly and an exception goes uncaught in the task body, the thread's handler can receive the exception:

```java
Thread failed = Thread.ofVirtual()
        .name("failing-task")
        .uncaughtExceptionHandler((thread, error) ->
                System.out.println("Error in " + thread.getName()
                        + ": " + error.getMessage()))
        .start(() -> {
            throw new IllegalStateException("Unable to process");
        });

failed.join();
```

Output:

```text
Error in failing-task: Unable to process
```

**Note:** `Thread.join()` only waits for the thread to terminate; it **does not rethrow exceptions** from the task body. Conversely, when submitting a `Callable` via `ExecutorService.submit(...)`, exceptions are normally captured in the `Future` and retrieved via `Future.get()` as an `ExecutionException`. Do not assume a builder's handler will receive every error inside tasks managed by an executor.

## 5. `ThreadFactory`: bridging builders and frameworks

`ThreadFactory` is an interface that creates threads with a chosen configuration. A factory is not an executor; by itself it **does not accept queues, manage tasks, or start threads automatically**:

```java
import java.util.concurrent.ThreadFactory;

ThreadFactory factory = Thread.ofVirtual()
        .name("db-io-", 0)
        .factory();

Thread worker = factory.newThread(() -> {
    System.out.println("Reading data");
});

worker.start();
worker.join();
```

The value of a factory is separating **how threads are created** from **the component that uses threads**. It is especially useful when a framework or executor exposes a method accepting a `ThreadFactory`.

When you need an executor that names virtual threads as desired, you can pass this factory into `Executors.newThreadPerTaskExecutor(factory)` instead of managing many `Thread` objects yourself.

## 6. Per-task executor: `Executors.newVirtualThreadPerTaskExecutor()`

This is the essential API when you need to handle **many independent tasks**:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    executor.submit(() -> System.out.println("Task A"));
    executor.submit(() -> System.out.println("Task B"));
}
```

Each task accepted by the executor runs in **a new virtual thread**. When closing the executor with `try-with-resources`, the program performs an orderly shutdown and waits for submitted tasks to complete.

Two misconceptions to avoid:

- **This is not a pool** of a fixed number of virtual threads for reuse. Each task gets its own virtual thread; the executor is not a fixed counter of worker threads.
- **There is no limit on the number of virtual threads imposed by this API itself.** If millions of concurrent tasks are submitted, the application can still exhaust RAM, connection pools, file descriptors, or external API limits.

### 6.1. Comparison with a fixed thread pool

```java
ExecutorService platformPool = Executors.newFixedThreadPool(8);
ExecutorService virtualPerTask = Executors.newVirtualThreadPerTaskExecutor();
```

| Criterion | `newFixedThreadPool(8)` | `newVirtualThreadPerTaskExecutor()` |
| --- | --- | --- |
| Primary model | Reuses around 8 worker platform threads | New virtual thread for **each** task |
| Tasks waiting for CPU/I/O in executor | Tasks may sit in a queue | Can create very many coexisting virtual threads |
| Default concurrency limit | Number of worker threads (8) | **Not bounded by a pool size** |
| Typical fit | Work requiring bounded worker/CPU count | Many independent tasks waiting on I/O |
| Issues still to solve | Queueing, capacity, shutdown, errors | Downstream resources, backpressure, timeouts, shutdown, errors |

Do not use `newFixedThreadPool(n, Thread.ofVirtual().factory())` as a default "virtual thread pool." Virtual threads are designed so they **do not need pooling and reuse in this manner**. If you need to limit tasks, place the limit on **the resource or the number of admitted jobs**, rather than recreating a fixed-pool pattern simply out of habit.

## 7. `execute` and `submit`: different result tracking

With `ExecutorService`:

- `execute(Runnable)` submits a `Runnable` task and **does not return a `Future`**.
- `submit(Runnable)` returns a `Future<?>` to track completion/cancellation; `get()` returns `null` when the task completes normally.
- `submit(Callable<T>)` returns a `Future<T>`; `get()` returns the result or reports errors.
- `invokeAll(...)` submits a collection of `Callable`s and waits for the whole batch to complete (or until the timeout in the corresponding overload).

Example using `Callable`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {

    Future<Integer> a = executor.submit(() -> 20 + 7);
    Future<String> b = executor.submit(
            () -> Thread.currentThread().isVirtual() ? "virtual" : "platform");

    System.out.println(a.get()); // 27
    System.out.println(b.get()); // virtual
}
```

A `Callable<T>` is allowed to return a value and declare checked exceptions. Its body can use standard blocking APIs, but must obey timeouts, cancellation, and real resource limits.

### 7.1. How does `Future.get()` handle errors?

If the task throws an exception, `Future.get()` throws `ExecutionException`, whose cause can be retrieved via `getCause()`:

```java
import java.util.concurrent.ExecutionException;

try (var executor = java.util.concurrent.Executors
        .newVirtualThreadPerTaskExecutor()) {

    var result = executor.submit(() -> {
        throw new IllegalStateException("Invalid data");
    });

    try {
        result.get();
    } catch (ExecutionException error) {
        System.out.println(error.getCause().getMessage());
    }
}
```

Output:

```text
Invalid data
```

If the task was cancelled, `get()` can throw `CancellationException`. If the thread waiting on `get()` is interrupted, it can throw `InterruptedException`. Handle each of these branches properly according to the application layer's contract.

**Do not submit batches of tasks with `submit` and discard all `Future`s when knowing whether tasks failed matters.** Exceptions can remain trapped in the results unobserved.

## 8. Creating a per-task executor with a custom builder

`newVirtualThreadPerTaskExecutor()` suffices for most cases. When you want to name or configure how virtual threads are created, use:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

ThreadFactory factory = Thread.ofVirtual()
        .name("http-request-", 0)
        .inheritInheritableThreadLocals(false)
        .factory();

try (ExecutorService executor =
             Executors.newThreadPerTaskExecutor(factory)) {

    var future = executor.submit(() ->
            Thread.currentThread().getName());

    System.out.println(future.get()); // http-request-0
}
```

Two current APIs:

- `Executors.newVirtualThreadPerTaskExecutor()`: preconfigured with a virtual thread factory.
- `Executors.newThreadPerTaskExecutor(ThreadFactory)`: accepts a user-supplied factory; when the factory creates virtual threads, **each task still uses a new virtual thread**.

Both are **thread-per-task executors**, not pools that reuse threads. There is no official `newVirtualThreadPerTaskExecutor(factory)` overload — if you need a custom factory, use `newThreadPerTaskExecutor(factory)`.

### 8.1. Using one executor across a unit of work

```java
static java.util.List<String> fetchLabels(java.util.List<String> ids)
        throws Exception {

    try (var executor = java.util.concurrent.Executors
            .newVirtualThreadPerTaskExecutor()) {

        java.util.List<java.util.concurrent.Future<String>> futures =
                new java.util.ArrayList<>();

        for (String id : ids) {
            futures.add(executor.submit(() -> "label-" + id));
        }

        java.util.List<String> labels = new java.util.ArrayList<>();
        for (var future : futures) {
            labels.add(future.get());
        }

        return java.util.List.copyOf(labels);
    }
}
```

This is a readable way to organize a group of tasks spawned within the same scope: create the executor, submit tasks, retrieve results, and automatically close the executor.

The **completion** order of tasks is not guaranteed; the example intentionally reads `Future`s in list order so the **returned result order** matches `ids`.

## 9. Closing an executor and terminating tasks

`ExecutorService` implements `AutoCloseable`, so `close()` works with `try-with-resources`:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> performWork());
} // Calls close(); orderly shutdown and waits for completion.
```

In Java 27, `ExecutorService.close()` initiates an orderly shutdown and **waits for submitted tasks to finish**. It does not mean "immediately kill threads" or "all tasks are automatically cancelled upon leaving the scope."

Related operations:

| API | Meaning |
| --- | --- |
| `shutdown()` | Stops accepting new tasks; previously submitted tasks are allowed to finish |
| `shutdownNow()` | Attempts to stop running tasks (usually via interrupt), handles unstarted tasks per contract |
| `awaitTermination(timeout, unit)` | Waits for the executor to terminate up to the specified duration |
| `close()` | Orderly shutdown and waits for completion |
| `isShutdown()` | Has shutdown been requested? |
| `isTerminated()` | Has it terminated after shutdown? |

Note: if a task never finishes or does not respond to interruption, `close()` can **wait for a very long time**. Do not use try-with-resources as a timeout mechanism. I/O timeouts and task cancellation must be designed separately.

### 9.1. Two-phase shutdown for long-lived executors

For a service managing an executor across many requests, you can use this strategy:

1. Call `shutdown()` to stop accepting new tasks.
2. Wait a finite duration with `awaitTermination`.
3. If the timeout expires, call `shutdownNow()` and handle remaining tasks.
4. If the waiting thread is interrupted, restore the interrupt status after performing appropriate cleanup.

Do not create a **new executor for every individual task** when the service itself already has a sensible lifecycle scope; you can reuse the **executor**, while **not reusing virtual threads** inside the executor. This distinction keeps lifecycle management clear while preserving one-thread-per-task semantics.

## 10. Cancellation and interruption are cooperative mechanisms

A virtual thread still supports `interrupt()`. Interruption is a **request to cancel or stop work**, not a coercive command guaranteeing immediate task termination.

```java
Thread worker = Thread.ofVirtual().start(() -> {
    try {
        Thread.sleep(10_000);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        System.out.println("Task was requested to cancel");
    }
});

worker.interrupt();
worker.join();
```

When `Thread.sleep` is waiting or checks interruption, it can throw `InterruptedException`. The code restores the interrupt status in case an upper layer needs to know the thread was interrupted; here the task exits normally after the `catch` block.

With `Future`:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(() -> {
        Thread.sleep(10_000);
        return "done";
    });

    try {
        System.out.println(future.get(100, TimeUnit.MILLISECONDS));
    } catch (TimeoutException timeout) {
        future.cancel(true); // Request task interruption.
        System.out.println("Timed out, requested task cancellation");
    }
}
```

`get(timeout, unit)` only bounds **how long the calling thread waits for the result**. It **does not automatically cancel the task** on expiration; the application itself must decide whether to call `cancel(true)` and clean up resources.

If the task is executing an operation that does not support interruption or intentionally ignores cancellation signals, `cancel(true)` does not guarantee immediate termination. For HTTP/SQL/network calls, configure **timeouts on the respective I/O API** alongside `Future.get(timeout, ...)`.

## 11. Virtual threads do not replace resource limits and backpressure

For example, a service might receive 100,000 requests, while the database connection pool allows only 40 connections. If 100,000 virtual threads are created and contend for 40 connections, the runtime can tolerate **many waiting tasks**, but the database cannot serve 100,000 concurrent queries.

**Virtual threads being cheaper than platform threads does not mean requests or I/O are cheap.** Resources that remain bounded:

- Database connections and concurrent transactions.
- API rate limits / concurrent connections to downstream services.
- Application memory and data retained per task.
- File descriptors, sockets, heap, caches, thread-local objects.
- Actual CPU and service queue limits.

A `Semaphore` can be used to limit resource access:

```java
import java.util.concurrent.Semaphore;

Semaphore dbSlots = new Semaphore(40);

String queryDatabase(String key) throws InterruptedException {
    dbSlots.acquire();
    try {
        return runDatabaseQuery(key);
    } finally {
        dbSlots.release();
    }
}
```

This is an **illustrative snippet** inside a class with the corresponding members; `runDatabaseQuery` represents a real method and must be implemented. If `acquire()` is interrupted before obtaining a permit, execution has not entered `try`, so an unowned permit is not released. Once a permit is acquired, `finally` guarantees releasing the permit.

A Semaphore placed **inside the task** only limits the number of tasks actually entering the database; it **does not limit the number of virtual threads created and waiting for a permit**. When incoming request rates can grow unchecked, you also need **admission control/backpressure at the work-intake boundary**, bounded queues, or load-appropriate request rejection.

Do not pool virtual threads to solve database limits. Pool and limit the actual resource—**database connections** or admitted requests.

## 12. Virtual threads suit blocking I/O, not CPU speedup

Typical example:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    var account = executor.submit(() -> loadAccountFromDatabase());
    var settings = executor.submit(() -> fetchSettingsOverHttp());

    return combine(account.get(), settings.get());
}
```

This is **method-context pseudocode**: `loadAccountFromDatabase`, `fetchSettingsOverHttp`, and `combine` must be implemented. If the two I/O waits are independent, running them concurrently can reduce total wait time while keeping code written in an easy-to-follow blocking style.

Conversely, long-running **CPU-bound** tasks—such as video encoding, matrix math, or large-scale data compression—usually require limiting parallelism to CPU capacity. Creating countless virtual threads does not add cores and can add scheduling overhead. An executor with controlled parallelism, work-splitting algorithms, or suitable parallel processing tools can be more effective.

In design terms:

- **Thread-per-request** with virtual threads can simplify applications that mostly wait on I/O.
- Keep **timeouts, cancellation, resource caps, and backpressure**.
- Evaluate realistically via latency, throughput, CPU, memory, and connection counts instead of concluding "virtual is always faster."
- Legacy I/O libraries might not take full advantage of unmounting; test on real workloads and the target JDK.

## 13. Carrier pinning in Java 27

A virtual thread is **mounted** on a carrier while executing code. During many supported blocking operations, the runtime can **unmount** it to free the carrier. However, there are situations where a virtual thread is **pinned** and cannot unmount while waiting; this can reduce scalability.

**Updated knowledge:** Starting in JDK 24, changes under JEP 491 allow virtual threads to block inside ordinary `synchronized` blocks **without pinning the carrier merely for being in synchronized**. Therefore, the old recommendation "you must replace every `synchronized` with `ReentrantLock` to use virtual threads" **is no longer true** for Java 27.

Pinning can still occur in certain operations involving:

- Native methods or foreign function calls.
- Certain VM/native operations or specific situations documented by the JDK.
- Blocking sections that cannot release the carrier while holding non-unmountable state.

Pinning is **not necessarily a functional bug**; the main risk is performance and scalability when many carriers are held for long periods.

Recommended practices:

1. Prefer current Java SE APIs with minimal reliance on native blocking.
2. Inspect the JFR event `jdk.VirtualThreadPinned` when there are signs of throughput drops or hanging requests.
3. Identify the specific stack trace and operation before fixing.
4. Neither replace every `synchronized` automatically nor assume every blocking operation unmounts.

Pinning descriptions from documentation **prior to JDK 24** should be checked against Java 27 before applying them.

## 14. Task context: ThreadLocal and InheritableThreadLocal

Virtual threads still support `ThreadLocal`:

```java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();
```

If a task assigns a value:

```java
Thread worker = Thread.ofVirtual().start(() -> {
    REQUEST_ID.set("req-27");
    try {
        System.out.println(REQUEST_ID.get());
    } finally {
        REQUEST_ID.remove();
    }
});
worker.join();
```

Each thread has its own local value. Calling `REQUEST_ID.set(...)` in thread A **does not automatically propagate** to thread B. `ThreadLocal` is not a shared global map and is not a mechanism that automatically propagates all request context across executors.

### 14.1. InheritableThreadLocal is inherited at thread creation according to configuration

`InheritableThreadLocal` can copy/initialize values from the parent thread **at the time the child thread is created** per the API rules. Builders allow inheritance by default; you can disable it if you do not want to carry context over:

```java
Thread worker = Thread.ofVirtual()
        .inheritInheritableThreadLocals(false)
        .start(() -> handleRequest());
```

In applications with many tasks, **do not assume by default that all context** such as security principals, transactions, trace spans, and locales will automatically appear accurately in every task. Context propagation depends on the context type and framework mechanisms; clearly define who sets it, who restores it, and when it ends.

### 14.2. Consider Scoped Values and explicit parameter passing

For **read-only, dynamically scoped context**, modern Java provides `ScopedValue`, which is the right API in properly designed scenarios. Binding scopes and propagation rules to child tasks **do not automatically apply to every `ExecutorService.submit`**. If a task needs context, you can pass parameters explicitly or establish a binding inside the task itself per `ScopedValue` rules.

Example of the simplest, most controllable approach:

```java
record RequestContext(String requestId, String userId) {}

static String process(RequestContext context) {
    return "Processing " + context.requestId();
}

static void dispatch(ExecutorService executor, RequestContext context) {
    executor.submit(() -> process(context));
}
```

Context data is passed into the task via argument and lambda capture; it does not depend on the carrier thread or the caller's thread-local. `RequestContext` is a record, and the thread running the task can be a virtual thread.

**Memory note:** Each virtual thread can carry its own `ThreadLocal` objects and context. If creating hundreds of thousands of tasks, holding a heavy object in every thread-local can negate resource savings. Avoid uncontrolled caching of large objects in per-thread state.

## 15. Observing and debugging virtual threads

Useful diagnostic information:

- `Thread.currentThread().getName()` — the thread name when configured.
- `Thread.currentThread().isVirtual()` — confirms the task is running on a virtual thread.
- `Future.get()` — retrieves the result/exception of a submitted task.
- JDK Flight Recorder (JFR) — observes runtime events, pinning, and related activity.
- Thread dumps/diagnostic tools suited for large numbers of virtual threads.

Oracle Java 27 describes JFR events such as:

| Event | Meaning |
| --- | --- |
| `jdk.VirtualThreadStart` / `jdk.VirtualThreadEnd` | Start/end timestamps (not enabled by default in all configurations) |
| `jdk.VirtualThreadPinned` | Virtual thread was pinned and held a carrier beyond the event threshold |
| `jdk.VirtualThreadSubmitFailed` | Runtime could not schedule/unpark a virtual thread, potentially resource-related |

Do not enable logging for **every** virtual thread in high-throughput systems without evaluating the cost. When tracing requests, prefer correlation IDs and business identifiers rather than treating the Thread name as a durable user identifier.

## 16. Complete Java 27 example: builder and per-task executor

Create file `VirtualThreadCreationDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadFactory;

public class VirtualThreadCreationDemo {

    static String simulateIo(int id) throws InterruptedException {
        // Simulate a task blocked while waiting on I/O.
        Thread.sleep(30);

        Thread current = Thread.currentThread();
        return "task-" + id + " -> " + current.getName()
                + ", virtual=" + current.isVirtual();
    }

    public static void main(String[] args) throws Exception {
        // 1. Builder: create a virtual thread and start immediately.
        Thread direct = Thread.ofVirtual()
                .name("direct")
                .start(() -> System.out.println(
                        "Builder -> " + Thread.currentThread().isVirtual()
                ));
        direct.join();

        // 2. Builder: create first, start later.
        Thread delayed = Thread.ofVirtual()
                .name("delayed")
                .unstarted(() -> System.out.println(
                        "Unstarted -> " + Thread.currentThread().getName()
                ));
        delayed.start();
        delayed.join();

        // 3. Default executor: one new virtual thread per task.
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            Future<Boolean> result = executor.submit(
                    () -> Thread.currentThread().isVirtual()
            );
            System.out.println("Executor -> " + result.get());
        }

        // 4. Custom executor using a ThreadFactory from the builder.
        ThreadFactory factory = Thread.ofVirtual()
                .name("io-worker-", 0)
                .inheritInheritableThreadLocals(false)
                .factory();

        try (ExecutorService executor =
                     Executors.newThreadPerTaskExecutor(factory)) {

            List<Future<String>> futures = new ArrayList<>();

            for (int id = 1; id <= 3; id++) {
                int taskId = id;
                futures.add(executor.submit(() -> simulateIo(taskId)));
            }

            // Retrieve Futures in submission order, though execution order is not guaranteed.
            for (Future<String> future : futures) {
                System.out.println(future.get());
            }
        }
    }
}
```

Compile and run with JDK 27 (no preview needed):

```bash
javac -encoding UTF-8 VirtualThreadCreationDemo.java
java VirtualThreadCreationDemo
```

Output:

```text
Builder -> true
Unstarted -> delayed
Executor -> true
task-1 -> io-worker-0, virtual=true
task-2 -> io-worker-1, virtual=true
task-3 -> io-worker-2, virtual=true
```

Why is the output above stable in the **order of printed lines**?

1. `direct.join()` makes the main thread wait for the first builder task to finish printing before continuing.
2. `delayed.join()` waits for the virtual thread named `delayed` to complete.
3. `Future.get()` waits for the default executor task to complete and returns `Boolean.TRUE`.
4. The custom executor uses a `ThreadFactory` that assigns names in thread-creation order.
5. The list of `Future`s is iterated **in submission order**, so results are printed in task ID order even though each task's completion time may differ.

The program does not prove which carrier a task ran on, nor does it prove the three tasks **always** executed concurrently. It demonstrates correct API usage and lifetime management without relying on scheduler timing.

## 17. Common design mistakes

| Mistake | Problem | Proper approach |
| --- | --- | --- |
| Creating a virtual thread and omitting `join()` in a short main program | JVM may exit when only daemon virtual threads remain | Use `join()` or an executor scope that waits for completion |
| Calling `start()` twice on the same Thread | Throws `IllegalThreadStateException` | Create a new Thread for a new run |
| Thinking `newVirtualThreadPerTaskExecutor()` is a fixed pool | No thread reuse or fixed worker limit per task | Understand one virtual thread per task |
| Pooling virtual threads to restrict database connections | Limits the wrong resource | Use a connection pool, semaphore, or admission control |
| Using virtual threads for massive CPU-bound computations | Does not add CPU cores | Bound CPU parallelism appropriately |
| Calling `executor.submit(...)` and discarding all `Future`s | Task exceptions may go unobserved | Track Future/logs or error-reporting mechanisms |
| Thinking `close()` cancels tasks immediately | `close()` waits for orderly shutdown | Design timeouts/cancellation separately |
| Thinking `Future.get(timeout)` stops the task itself | Only bounds waiting for the result | Consider `cancel(true)` and I/O timeouts |
| Assuming `cancel(true)` always stops immediately | Interruption is cooperative | Write code that handles interrupts and frees resources |
| Using large `ThreadLocal`s per request across hundreds of thousands of virtual threads | Increases memory footprint | Pass compact/explicit context and limit per-thread caches |
| Relying on the carrier thread to identify a request | A virtual thread can switch carriers | Use a request ID or the task's own context |
| Believing `synchronized` always pins virtual threads | Pre-JDK 24 conclusion is outdated | Review current JDK 27 pinning behavior; analyze with JFR |
| Submitting unbounded tasks because virtual threads are cheap | Easy to exhaust downstream resources and heap | Limit incoming work, apply backpressure |
| Using thread names as business identifiers | Names are for debugging only, not durable IDs | Use domain ID/request ID |
| Failing to define executor lifecycle in a service | Tasks may outlive expectations, resources not cleaned up | Manage lifecycle alongside application/service |

## 18. Choose builder or executor?

| Scenario | Preference | Reason |
| --- | --- | --- |
| Run one small job and wait for completion | `Thread.ofVirtual().start(...)` + `join()` | Clear, minimal abstraction layers |
| Want to create Thread first, start later | `unstarted(...)` | Explicit control over `NEW` state and start time |
| Need naming, handler, inheritable locals policy | `Thread.ofVirtual()` builder | Thread configuration |
| Framework requires a thread factory | `Thread.ofVirtual().factory()` | Delegate thread creation to the framework |
| Many independent tasks needing Futures and error handling | `Executors.newVirtualThreadPerTaskExecutor()` | One virtual thread/task, result management |
| Many tasks with prefix-based names | `newThreadPerTaskExecutor(Thread.ofVirtual().name(...).factory())` | Executor with custom factory |
| Need to finish when a batch of work completes | `try (ExecutorService e = ...)` | Lifecycle with shutdown and waiting |
| Need to cap load to database/external API | Appropriate Semaphore/backpressure/resource pool | Virtual threads do not automatically limit I/O |
| Want to limit CPU parallelism | CPU-bounded executor/parallel design | More virtual threads do not create more cores |

A simple rule of thumb: **a builder returns a Thread for you to manage directly; an executor accepts tasks and returns Futures for you to manage results**. Both create virtual threads, at different levels of abstraction.

## 19. Production readiness checklist

1. **Are tasks mostly waiting on I/O or burning CPU?** Use virtual threads primarily for many waiting tasks.
2. **Should each task be independent or share state?** Prefer immutable data and avoid race conditions.
3. **Who is responsible for awaiting completion?** Use `join`, `Future.get`, or scope/executor management.
4. **Who closes the executor?** Tie its lifetime to the service/request and shut it down when no longer needed.
5. **Can tasks fail?** Read `Future`/logs and define retry policies; do not swallow errors.
6. **Can tasks hang?** Set I/O timeouts, wait timeouts, cancellation, and cleanup.
7. **Are downstream services bounded?** Apply semaphores/connection pools/rate limits and backpressure.
8. **Could huge task volumes occur?** Monitor heap, sockets, queues/admission, and memory per task.
9. **Is task context needed?** Pass explicit context or use an appropriate mechanism; do not rely on carriers.
10. **Using InheritableThreadLocal?** Only inherit when truly desired; consider `inheritInheritableThreadLocals(false)`.
11. **Is there native/FFM blocking?** Monitor pinning with JFR if throughput issues arise.
12. **Applying workarounds from older JDKs?** Re-verify: ordinary `synchronized` is no longer a pinning cause as it was prior to JDK 24.
13. **Need tracing?** Naming threads helps, but use request IDs for log correlation.
14. **Tested shutdown/cancellation with slow tasks?** Verify error paths and cleanup, not just the happy path.

**Takeaway:** In Java 27, `Thread.ofVirtual()` is the way to **create and configure virtual threads directly**, while `Executors.newVirtualThreadPerTaskExecutor()` is the way to **run many tasks, one virtual thread per task**. Virtual threads make waiting on I/O more scalable; managing resources, errors, and lifecycles remains the application's responsibility.

## 20. Official Java SE 27 documentation

- [`java.lang.Thread` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): virtual/platform threads, `ofVirtual`, `startVirtualThread`, `isVirtual`, interruption, and daemon lifecycle.
- [`java.lang.Thread.Builder` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.Builder.html): `start`, `unstarted`, `factory`, names, and InheritableThreadLocal.
- [`java.lang.Thread.Builder.OfVirtual` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.Builder.OfVirtual.html): virtual thread configuration operations.
- [`java.util.concurrent.Executors` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html): `newVirtualThreadPerTaskExecutor`, `newThreadPerTaskExecutor`, and `ThreadFactory`.
- [`java.util.concurrent.ExecutorService` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html): `submit`, `close`, `shutdown`, `awaitTermination`.
- [`java.util.concurrent.Future` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html): retrieving results, timeouts, and `cancel(true)`.
- [`java.util.concurrent.Semaphore` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Semaphore.html): limiting resource access concurrency.
- [Oracle Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): guide to using virtual threads, scheduling, pinning, and JFR.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): design background and thread-per-request goals with virtual threads.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): key change since JDK 24 regarding pinning and `synchronized`.
