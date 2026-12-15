# Thread Naming, Sequence Numbers, and Creating a ThreadFactory

Thread names help identify execution flows in logs, debuggers, thread dumps, and monitoring tools. When an application creates many workers, relying solely on default names makes it hard to tell which thread belongs to which processing group. Java provides the Thread Builder and `ThreadFactory` to name threads consistently, add sequence numbers, and pass thread creation rules into executors.

In Java 21, you can create platform threads or virtual threads using the `Thread.ofPlatform()` and `Thread.ofVirtual()` builders. Both support naming; a builder can also create a `ThreadFactory` reusable across many threads. This lesson focuses on structured naming conventions and integrating factories with `ExecutorService`.

## Learning Objectives

After this lesson, you will be able to:

- Name platform threads and virtual threads before they run.
- Generate names with a prefix and an incrementing sequence number using Thread Builder.
- Explain the role of `ThreadFactory` and why a factory returns unstarted threads.
- Pass a `ThreadFactory` into an executor to manage worker names uniformly.
- Choose appropriate naming approaches for thread pools and the virtual-thread-per-task model.
- Avoid using thread names as business identifiers or synchronization mechanisms.

## 1. Why Name Threads?

A server application may have many kinds of threads: handling HTTP requests, writing logs, syncing data, running background tasks, or communicating with external services. When an issue occurs, thread names help identify each thread's role in observability tools.

For example, names like these are easier to read than a series of default names:

```text
http-worker-1
http-worker-2
report-export-1
virtual-request-42
```

Thread names are useful when:

- Reading logs that print `Thread.currentThread().getName()`.
- Analyzing thread dumps to locate groups of waiting or blocked threads.
- Inspecting threads in a debugger or profiler.
- Identifying which executor is running a task.
- Tracking down bugs that only appear in a specific type of worker.

Thread names are strictly diagnostic metadata. Do not use a name to determine access permissions, business state, processing order, or request uniqueness. Those purposes require dedicated IDs and business data.

## 2. Naming Threads Directly with Thread Builder

Java 21 provides two primary builders:

- `Thread.ofPlatform()` creates a builder for platform threads.
- `Thread.ofVirtual()` creates a builder for virtual threads.

Set the name with `name(String)`, then create and run the thread with `start(Runnable)`:

```java
Thread worker = Thread.ofPlatform()
    .name("report-worker")
    .start(() -> {
        System.out.println(Thread.currentThread().getName());
        generateReport();
    });
```

The name is set before the thread starts running. This ensures the name is already accurate from the very first log lines of the task.

Virtual threads can be named in the same way:

```java
Thread requestThread = Thread.ofVirtual()
    .name("request-handler")
    .start(() -> handleRequest());
```

There is no need to change how names are read: both platform threads and virtual threads can be observed with `Thread.currentThread().getName()`.

## 3. Generating Names with a Prefix and Sequence Number

When an application creates multiple threads with the same role, names should share a common prefix and have distinct sequence numbers. Thread Builder supports this directly with `name(String prefix, long start)`.

```java
Thread worker1 = Thread.ofPlatform()
    .name("image-worker-", 1)
    .start(() -> processImage("a.png"));

Thread worker2 = Thread.ofPlatform()
    .name("image-worker-", 1)
    .start(() -> processImage("b.png"));
```

Two separate builders are created and both start at 1, so this example can produce two threads with the same name. When you want a non-duplicate sequence of names within the same group, create one builder and use it to create multiple threads, or create a factory from that builder.

Example using `ThreadFactory`:

```java
import java.util.concurrent.ThreadFactory;

ThreadFactory imageFactory = Thread.ofPlatform()
    .name("image-worker-", 1)
    .factory();

Thread worker1 = imageFactory.newThread(() -> processImage("a.png"));
Thread worker2 = imageFactory.newThread(() -> processImage("b.png"));

worker1.start();
worker2.start();
```

Threads created from the same factory receive names `image-worker-1`, `image-worker-2`, ... in turn. The factory maintains the numbering rule across thread creations; each call to `newThread` creates a new unstarted thread.

### 3.1. The Sequence Increments Per Created Thread

The sequence number in the name reflects the number of threads the builder/factory has created, not the number of tasks a thread has executed.

For example, a fixed thread pool with four workers can execute thousands of tasks while still only using threads named `api-worker-1` through `api-worker-4`. Workers are reused across many tasks.

If a new thread is created per task, each new thread receives the next sequence number. Therefore, choose the name prefix based on the unit you want to observe: worker group, task type, or thread-per-task.

### 3.2. Avoiding Duplicate Names Across Factories

Each builder/factory has its own name counter. If you create two factories with the same prefix and starting number, they can produce threads with duplicate names:

```java
ThreadFactory first = Thread.ofPlatform().name("worker-", 1).factory();
ThreadFactory second = Thread.ofPlatform().name("worker-", 1).factory();
```

If groups need to be distinguished in logs, use different prefixes (`billing-worker-`, `search-worker-`) or share a single counter when a unified naming sequence is genuinely required. Names do not need to be globally unique across the JVM if they are only for diagnostics; what matters is avoiding confusion within the operational scope.

## 4. What Is ThreadFactory?

`ThreadFactory` is an interface in `java.util.concurrent` with a single method:

```java
Thread newThread(Runnable task);
```

It encapsulates thread creation rules. The component using the factory does not need to know how names are assigned, whether platform or virtual threads are chosen, how daemon status is configured, or whether handlers are attached; it simply asks the factory to create a thread to run a task.

A factory must return a new thread in the unstarted state. The executor manages when `start()` is called and the worker's lifecycle. Do not call `start()` inside `newThread`, as doing so could cause the thread to run before the executor finishes registering and managing it.

Java provides a default factory via `Executors.defaultThreadFactory()`. Executor factory methods that do not take a factory typically use a default factory suitable for that executor. When custom naming rules or custom thread configurations are needed, pass the factory explicitly to the corresponding overload.

## 5. Using ThreadFactory with ExecutorService

`ExecutorService` decouples task submission from how threads are created and managed. Factory methods such as `Executors.newFixedThreadPool` have overloads that accept a `ThreadFactory`.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

ThreadFactory workerFactory = Thread.ofPlatform()
    .name("email-worker-", 1)
    .factory();

try (ExecutorService executor =
         Executors.newFixedThreadPool(3, workerFactory)) {
    for (int i = 1; i <= 6; i++) {
        int emailId = i;
        executor.submit(() -> {
            System.out.printf("%s processing email %d%n",
                Thread.currentThread().getName(), emailId);
            sendEmail(emailId);
        });
    }
}
```

The executor calls the factory when it needs to create a worker. With a fixed thread pool, a worker is typically reused to run multiple tasks. Thus, the name describes the worker thread rather than an individual email or task.

Since Java 19, `ExecutorService` implements `AutoCloseable`; in Java 21, you can use try-with-resources as shown above. When closing the executor, it stops accepting new tasks and waits for submitted tasks to complete per the `close()` contract.

### 5.1. Naming and Configuring Platform Workers

The platform thread builder lets you configure additional properties before creating a factory, such as daemon status or an uncaught exception handler:

```java
ThreadFactory backgroundFactory = Thread.ofPlatform()
    .name("cache-refresh-", 1)
    .daemon(true)
    .uncaughtExceptionHandler((thread, error) ->
        System.err.printf("Unhandled error on %s: %s%n",
            thread.getName(), error))
    .factory();
```

Choose daemon status according to the application's lifecycle. Daemon threads do not keep the JVM alive once non-daemon threads have exited, so do not use daemon threads for tasks that must be guaranteed to finish before the application shuts down.

An uncaught exception handler handles exceptions that escape a thread's `run()` method. For tasks submitted via `submit()`, the executor typically holds exceptions inside the `Future`; the thread's handler is not where all task exceptions are received. Read the `Future` result or use the executor's error-handling mechanism when you need to observe errors from tasks.

## 6. Creating a ThreadFactory with AtomicLong When Custom Rules Are Needed

Thread Builder already supports prefixes and sequence numbers. If naming rules are more complex, you can implement `ThreadFactory` yourself and use `AtomicLong` to safely generate sequence numbers when multiple threads request worker creation concurrently.

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicLong;

static ThreadFactory namedPlatformFactory(String prefix) {
    AtomicLong sequence = new AtomicLong(1);

    return task -> Thread.ofPlatform()
        .name(prefix + sequence.getAndIncrement())
        .unstarted(task);
}
```

Usage:

```java
ThreadFactory factory = namedPlatformFactory("payment-worker-");

Thread first = factory.newThread(() -> processPayment("P-100"));
Thread second = factory.newThread(() -> processPayment("P-101"));

first.start();
second.start();
```

`AtomicLong` ensures incrementing the sequence number is thread-safe when multiple threads call the factory concurrently. `unstarted(task)` creates the thread without running it; the caller is responsible for starting the thread. Within an executor, the executor handles that step.

Only write a custom factory implementation when you have specific needs such as group codes, custom name formatting, or application-dependent configuration. If you only need a prefix and sequence number, `Thread.ofPlatform().name(prefix, start).factory()` is shorter and requires less boilerplate.

## 7. Creating a ThreadFactory for Virtual Threads

Virtual threads also support names and factories:

```java
import java.util.concurrent.ThreadFactory;

ThreadFactory virtualFactory = Thread.ofVirtual()
    .name("request-", 1)
    .factory();
```

This factory creates unstarted virtual threads named `request-1`, `request-2`, ... in sequence. It can be used with an executor that creates one thread per task:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor =
         Executors.newThreadPerTaskExecutor(virtualFactory)) {
    for (int i = 1; i <= 100; i++) {
        int requestId = i;
        executor.submit(() -> handleRequest(requestId));
    }
}
```

Each task runs on a new virtual thread created by the factory. This model is well suited for tasks with significant I/O wait time that benefit from readable sequential code.

If no custom name or special factory configuration is needed, Java 21 provides `Executors.newVirtualThreadPerTaskExecutor()` as a concise option for creating a virtual-thread-per-task executor.

### 7.1. Virtual Threads Have Specific Configuration Limits

Virtual threads are always daemon threads and have a fixed priority. Do not use daemon or priority settings to control virtual thread scheduling. Manage task lifecycles through `ExecutorService`, `Future`, cancellation, and appropriate synchronization mechanisms.

Virtual threads are designed around a one-thread-per-task model; ordinarily, you should not pool virtual threads for reuse. If you need to limit concurrent access to a resource, bound the resource using a semaphore or suitable mechanism rather than fixing the number of virtual threads in a pool.

## 8. Comparing Ways to Create Threads and Factories

| Approach | Result | When to use |
|---|---|---|
| `Thread.ofPlatform().name(...).start(task)` | Creates and runs one platform thread | An independent thread with a clear lifecycle |
| `Thread.ofVirtual().name(...).start(task)` | Creates and runs one virtual thread | An independent task, typically I/O-waiting |
| `Thread.ofPlatform().name(prefix, start).factory()` | Factory creating sequentially named platform threads | Executor using platform workers |
| `Thread.ofVirtual().name(prefix, start).factory()` | Factory creating sequentially named virtual threads | Custom thread-per-task executor |
| `Executors.defaultThreadFactory()` | Default factory for platform workers | No custom naming rules or custom configuration needed |
| `Executors.newVirtualThreadPerTaskExecutor()` | Executor creating a virtual thread for each task | Using JDK 21's default virtual threads |

Do not choose between platform and virtual threads solely based on naming. Base the decision on the type of work, blocking interactions, libraries in use, resource requirements, and the application's concurrency management model.

## 9. Practical Naming Rules

A good naming convention typically follows the structure:

```text
<application-or-subsystem>-<role>-<sequence>
```

Examples:

```text
orders-db-worker-1
orders-db-worker-2
report-export-1
http-request-virtual-15
```

Guidelines to apply:

- Use a short prefix indicating the subsystem or thread role.
- Use the same convention for threads in the same group.
- Use a counter when distinguishing threads created from the same factory.
- Use distinct prefixes for independent factories if their logs may appear concurrently.
- Do not include tokens, passwords, personal data, or sensitive information in thread names.
- Do not use thread names as business keys, request IDs, or synchronization conditions.
- Set the name before starting to avoid initial logs appearing with an incorrect name.
- Remember that workers in a pool are reused; a worker name is not a task name.

If a technical ID is needed for a thread's lifecycle, Java provides `Thread.threadId()`. This ID differs from the thread name: the name is a configurable label, whereas the thread ID is an identifier assigned by the runtime for the thread's lifetime. Do not replace request or task IDs with the thread ID because a thread pool worker can process many different requests.

## 10. Verification and Diagnostics

When thread names do not behave as expected, check in this order:

1. Determine whether the thread was created directly via a builder or by an executor calling a `ThreadFactory`.
2. Check whether the factory was created once and reused, or if a new factory with the same prefix/start is being created each time.
3. Determine whether the counter is counting created threads or submitted tasks.
4. Print `Thread.currentThread().getName()` inside the task to confirm which thread actually executes the task.
5. Check whether the executor uses the overload accepting a factory or is using the default factory.
6. For virtual threads, verify that the executor uses a virtual factory or `newVirtualThreadPerTaskExecutor()`.

Simple verification example:

```java
Runnable task = () -> {
    Thread current = Thread.currentThread();
    System.out.printf("name=%s, id=%d%n",
        current.getName(), current.threadId());
};

Thread.ofPlatform().name("diagnostic-worker").start(task);
Thread.ofVirtual().name("diagnostic-virtual").start(task);
```

The output shows the name and ID of the running thread. Specific ID values are assigned by the runtime and should not be hard-coded in tests.

## 11. Design Principles

- Use Thread Builder to assign names right when creating threads.
- Use `name(prefix, start)` to generate sequential names automatically from a shared builder or factory.
- Use `ThreadFactory` to encapsulate thread creation rules for executors.
- Have the factory return unstarted threads; let the executor or caller manage starting them.
- Use platform factories for worker pools when a bounded number of workers is needed.
- Use virtual-thread-per-task for suitable workloads; do not create pools merely to reuse virtual threads.
- Use `AtomicLong` when implementing custom numbering rules that require thread safety.
- Treat thread names as diagnostic metadata, not business identifiers or program control mechanisms.

Naming threads and using `ThreadFactory` helps standardize how workers are created across an application. Combining Thread Builder with the appropriate executor keeps naming rules clear, aids operational observability, and distinguishes platform threads from virtual threads in Java 21.

## References

- [Java SE 21 API — `Thread`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html): platform/virtual threads, Thread Builder, `threadId()`, and thread names.
- [Java SE 21 API — `Thread.Builder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.html): `name`, `unstarted`, `start`, and `factory`.
- [Java SE 21 API — `ThreadFactory`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadFactory.html): thread creation contract for executors.
- [Java SE 21 API — `Executors`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html): factory methods for executors and virtual-thread-per-task executors.
- [Java SE 21 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): executor lifecycle and `close()`.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual threads finalized in Java 21.
