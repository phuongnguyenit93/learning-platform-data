# `Thread.ofVirtual` and the Virtual Thread Builder

## 1. Creating Virtual Threads with `Thread.ofVirtual()`

In Java 21, virtual threads are a standard feature and no longer require enabling preview features. The `Thread.ofVirtual()` API provides a builder to configure and create virtual threads. This is the direct way to create a thread when you need control over its name, `InheritableThreadLocal` inheritance policy, or handling of uncaught exceptions in a task.

Minimal example:

```java
Thread thread = Thread.ofVirtual().start(() -> {
    System.out.println("Running in a virtual thread");
});

thread.join();
```

`Thread.ofVirtual()` returns a `Thread.Builder.OfVirtual`. Calling `start(task)` creates the virtual thread and begins executing the task, while returning the `Thread` object so the program can wait on it, inspect its state, or interact with it using the `Thread` API.

Virtual threads are well suited for tasks that spend a lot of time waiting, such as I/O or concurrent request handling. The JVM manages scheduling virtual threads onto platform threads (carrier threads). The application does not need to manually manage a separate platform thread for each virtual thread.

## 2. `Thread.Builder.OfVirtual`

`Thread.Builder.OfVirtual` is a specialized builder type for creating virtual threads. You can store the builder in a variable or chain configuration method calls:

```java
Thread.Builder.OfVirtual builder = Thread.ofVirtual()
        .name("worker-", 1);

Thread first = builder.start(() -> process("first"));
Thread second = builder.start(() -> process("second"));
```

A builder can be used to create multiple threads. However, the builder is not thread-safe; methods on the same builder should not be called concurrently from different threads. If you need to create threads from multiple places, you can create a `ThreadFactory` via `factory()` and share the factory according to the application's contract.

Configuration methods return the builder so calls can be chained:

```java
Thread thread = Thread.ofVirtual()
        .name("report-worker")
        .inheritInheritableThreadLocals(false)
        .uncaughtExceptionHandler((t, error) ->
                System.err.println(t.getName() + " failed: " + error))
        .start(() -> generateReport());
```

This example names the thread, disables `InheritableThreadLocal` inheritance, and installs a handler for exceptions not caught by the task. These options are applied when the builder creates the thread.

## 3. Naming Virtual Threads

The builder supports two main naming approaches:

- `name(String name)`: assigns the same fixed name to threads created from the builder.
- `name(String prefix, long start)`: assigns names with a prefix followed by an incrementing sequence number, starting at `start`.

Example with a fixed name:

```java
Thread thread = Thread.ofVirtual()
        .name("database-query")
        .start(() -> queryDatabase());

System.out.println(thread.getName()); // database-query
```

Example with a prefix and counter:

```java
Thread.Builder.OfVirtual builder = Thread.ofVirtual()
        .name("request-", 1);

Thread a = builder.unstarted(() -> handleRequest("A"));
Thread b = builder.unstarted(() -> handleRequest("B"));

System.out.println(a.getName()); // request-1
System.out.println(b.getName()); // request-2

a.start();
b.start();
```

Counter-based naming is useful when distinguishing tasks in logs, thread dumps, or monitoring tools. If a fixed name is used across many threads, logs can make it hard to identify which thread emitted a message.

Thread names are intended for observability and diagnostics. Do not use thread names as business identifiers or rely on them to pass data between threads.

## 4. `start`, `unstarted`, and `factory`

The builder provides three common ways to create threads:

| Method | Result | When to use |
|---|---|---|
| `start(task)` | Creates the thread and starts running immediately | When you want to launch the task directly |
| `unstarted(task)` | Creates the thread without starting it yet | When you want to configure or decide when to call `Thread.start()` |
| `factory()` | Creates a `ThreadFactory` using the builder's configuration | When supplying a thread creation mechanism to another API, such as an executor |

### 4.1. Starting Immediately with `start`

```java
Thread worker = Thread.ofVirtual()
        .name("worker")
        .start(() -> doWork());

worker.join();
```

`start` returns a thread that has already been started. The task may begin running immediately after this call; do not assume the task only starts after the method returns or after `join` is called on the thread.

### 4.2. Creating First, Starting Later with `unstarted`

```java
Thread worker = Thread.ofVirtual()
        .name("delayed-worker")
        .unstarted(() -> doWork());

// Additional preparation steps can be performed here.
worker.start();
worker.join();
```

`unstarted` creates a thread in the unstarted state. Call `start()` on the thread object to execute the task. A thread can only be started once; calling `start()` a second time throws `IllegalThreadStateException`.

### 4.3. Creating a `ThreadFactory` with `factory`

`factory()` returns a `ThreadFactory` that creates threads according to the builder's configuration. The factory's `newThread(task)` method creates an unstarted thread; the caller or framework starts it.

```java
ThreadFactory factory = Thread.ofVirtual()
        .name("job-", 1)
        .factory();

Thread first = factory.newThread(() -> processJob(1));
Thread second = factory.newThread(() -> processJob(2));

first.start();
second.start();
```

A factory is useful when an API accepts a `ThreadFactory` rather than a `Thread.Builder` directly. The name and handler configuration are set once on the builder, and the factory is then used to create multiple virtual threads.

## 5. `InheritableThreadLocal` Inheritance

By default, a virtual thread inherits the initial values of `InheritableThreadLocal` variables from the thread that created it. You can disable this behavior with:

```java
Thread thread = Thread.ofVirtual()
        .inheritInheritableThreadLocals(false)
        .start(() -> doWork());
```

This option only controls **`InheritableThreadLocal`** inheritance. It does not automatically copy regular `ThreadLocal` variables, nor is it a general-purpose context propagation mechanism between tasks.

Example:

```java
private static final InheritableThreadLocal<String> REQUEST_ID =
        new InheritableThreadLocal<>();

static void runRequest() throws InterruptedException {
    REQUEST_ID.set("req-42");

    Thread inherited = Thread.ofVirtual().start(() ->
            System.out.println(REQUEST_ID.get()));

    Thread isolated = Thread.ofVirtual()
            .inheritInheritableThreadLocals(false)
            .start(() -> System.out.println(REQUEST_ID.get()));

    // inherited sees req-42; isolated gets null unless it sets a value itself.
    inherited.join();
    isolated.join();
}
```

In real-world applications, carefully consider what data should be inherited and its lifecycle. Inheritance is no substitute for explicit context design; in particular, do not store shared mutable state in an `InheritableThreadLocal` if multiple tasks may access it concurrently.

## 6. Handling Uncaught Exceptions

`uncaughtExceptionHandler(handler)` installs a `Thread.UncaughtExceptionHandler` for threads created by the builder. The handler is invoked when a task terminates due to an exception escaping the task without being caught.

```java
Thread thread = Thread.ofVirtual()
        .name("payment-worker")
        .uncaughtExceptionHandler((t, error) -> {
            System.err.println("Thread: " + t.getName());
            error.printStackTrace();
        })
        .start(() -> {
            throw new IllegalStateException("Payment processing failed");
        });

thread.join();
```

The handler receives two arguments:

- `Thread t`: the thread that terminated abnormally.
- `Throwable error`: the exception or error not caught by the task.

An uncaught exception handler is the final observation point for thread errors. It does not keep the task running and does not automatically propagate the exception back to the thread that called `start()`. If you need to return results or errors to the task orchestrator, use an appropriate abstraction such as `Future` via `ExecutorService`.

Do not merely log the error and treat the task as successful. The application must define how errors are reported, retried, or rolled back according to business logic at the task management layer.

## 7. Combining the Builder with an Executor

An application can use `factory()` to pass a virtual thread configuration into `Executors.newThreadPerTaskExecutor`. This executor creates a new virtual thread for each submitted task; it is not a pool that reuses a fixed group of virtual threads.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

ThreadFactory factory = Thread.ofVirtual()
        .name("request-", 1)
        .factory();

try (ExecutorService executor =
             Executors.newThreadPerTaskExecutor(factory)) {
    executor.submit(() -> handleRequest("A"));
    executor.submit(() -> handleRequest("B"));
}
```

When using try-with-resources, `close()` waits for submitted tasks to complete per the `ExecutorService` contract, then closes the executor. In server applications, an executor's lifecycle is typically managed at the component or application level rather than creating a new executor per request.

Note: when using `submit`, an executor typically wraps the task in a `FutureTask` to capture its result or exception. Because the task's exception is held inside the `Future`, it does not escape the thread's `run()` method, and `uncaughtExceptionHandler` is normally not invoked for that error. Inspect `Future.get()` or use an appropriate result-collection mechanism to observe errors from submitted tasks.

If no custom thread name or handler is needed, Java 21 also provides `Executors.newVirtualThreadPerTaskExecutor()` as a convenient factory. Use `Thread.ofVirtual().factory()` when you want control over the configuration of created threads.

## 8. Virtual Thread Specifics to Remember

- Virtual threads are daemon threads; they do not keep the JVM alive once all non-daemon platform threads have terminated.
- Virtual threads are not resources to be gathered into a small pool for reuse. The standard model is to create one virtual thread per task.
- `Thread.Builder.OfVirtual` only exposes options appropriate for virtual threads; platform-thread-specific settings such as stack size or daemon selection are not present.
- Thread name, uncaught exception handler, and `InheritableThreadLocal` inheritance policy can be configured via the builder.
- Virtual threads still follow the thread lifecycle: new, started, running, and terminated; a thread cannot be started more than once.
- Do not use `Thread.sleep` or blocking operations for task coordination when a higher-level abstraction is appropriate; virtual threads make blocking cheap, but they do not eliminate the need to manage timeouts, cancellation, and external resource limits.

## 9. Choosing How to Create Virtual Threads

| Requirement | Usage |
|---|---|
| Run a task immediately | `Thread.ofVirtual().start(task)` |
| Create a thread but decide when to run later | `Thread.ofVirtual().unstarted(task)` |
| Assign a fixed name | `.name("worker")` |
| Generate unique names with a prefix | `.name("worker-", 1)` |
| Disable `InheritableThreadLocal` inheritance | `.inheritInheritableThreadLocals(false)` |
| Record uncaught errors | `.uncaughtExceptionHandler(handler)` |
| Provide a thread factory to an executor | `.factory()` |
| Create one virtual thread per task | `Executors.newThreadPerTaskExecutor(factory)` or `Executors.newVirtualThreadPerTaskExecutor()` |

## 10. Official References

- [Java SE 21 API — `Thread`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html): `ofVirtual`, `Thread.Builder`, `Thread.Builder.OfVirtual`, and thread lifecycle.
- [Java SE 21 API — `Thread.Builder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.html): configuring name, thread-local inheritance, handler, `start`, `unstarted`, and `factory`.
- [Java SE 21 API — `ThreadFactory`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadFactory.html): thread creation contract for executors and concurrency APIs.
- [Java SE 21 API — `Executors`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html): executors that create a virtual thread per task.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): design and finalized status of virtual threads in Java 21.

`Thread.ofVirtual()` is the entry point for configuring virtual threads with a builder. Use `start` when you need immediate execution, `unstarted` when you want to decide the start time yourself, and `factory` when integrating with an executor or an API requiring a `ThreadFactory`. Assign observable names, define context inheritance policies clearly, and install an uncaught exception handler aligned with how your application tracks errors.
