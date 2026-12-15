# Thread.ofPlatform When Configuring Platform Threads

Java 21 provides `Thread.ofPlatform()` to create platform threads using a builder. The builder allows setting the thread name, daemon status, priority, thread group, stack size, `InheritableThreadLocal` inheritance policy, and uncaught exception handler. From the same builder, you can create and run a thread immediately, create an unstarted thread, or create a `ThreadFactory` to integrate with an executor.

Platform threads remain necessary when an application needs a thread tied to operating system resources or behavior, needs to configure platform-thread-specific attributes, or needs a worker group with a controlled count. This builder API is a standard API in Java 21, not a preview feature.

## 1. What Is a Platform Thread and When Should You Use One?

A platform thread is a thread mapped directly by the JVM to an operating system thread in mainstream JVM implementations. The operating system is responsible for scheduling platform thread execution. Each platform thread typically requires native resources such as a stack and thread management structures, so creating a very large number of them can consume substantial memory and system resources.

Cases well suited for platform threads:

- A finite, controlled number of workers, such as a pool handling CPU-bound tasks.
- Tasks that need to interact with native APIs or libraries dependent on OS thread characteristics.
- Tasks requiring configuration of platform thread priority, daemon status, thread group, or stack size.
- Long-lived background threads with clear names for tracking in logs, debuggers, and monitoring tools.
- Integration with existing APIs that accept a `ThreadFactory` and require a factory creating platform threads with specific settings.

If an application needs to run tens of thousands of concurrent I/O-waiting tasks, virtual threads are usually a better choice because the per-thread overhead is lower. For CPU-bound tasks, virtual threads do not increase the number of processing cores; an appropriately sized platform thread pool is usually easier to control. Choosing the thread type should be based on workload characteristics and integration requirements, not solely on the desired thread count.

## 2. Creating Platform Threads with Thread.ofPlatform

`Thread.ofPlatform()` returns a `Thread.Builder.OfPlatform`. You can configure the builder and then call `start(task)` to create and start the thread:

```java
Thread worker = Thread.ofPlatform()
        .name("report-worker")
        .start(() -> {
            System.out.println("Running on " + Thread.currentThread());
            generateReport();
        });
```

`start(Runnable)` creates a new thread and schedules it to execute the task. The method returns the started `Thread` object itself; you can use it to call `join()`, `interrupt()`, inspect state, or read the thread name.

If you want to create the thread first and decide when to run it yourself, use `unstarted(task)`:

```java
Thread worker = Thread.ofPlatform()
        .name("delayed-worker")
        .unstarted(() -> processBatch());

prepareResources();
worker.start();
```

`unstarted` only creates the thread in an unstarted state. The task begins after calling `start()` on the returned object. A `Thread` object can only be started once; if you need to run the task again, create a new thread from the builder or use an executor.

## 3. Configuring Platform Thread Properties

`Thread.Builder.OfPlatform` extends `Thread.Builder` and provides configuration options specific to platform threads. Configuration calls return the builder so they can be chained.

### Naming Threads

You can set a fixed name:

```java
Thread worker = Thread.ofPlatform()
        .name("image-processor")
        .start(() -> processImage());
```

When creating multiple threads for the same role, use a name with a prefix and counter:

```java
Thread.Builder.OfPlatform builder = Thread.ofPlatform()
        .name("image-worker-", 1);

Thread first = builder.start(() -> processImage("one.png"));
Thread second = builder.start(() -> processImage("two.png"));
```

Names are formed by appending the counter value to the prefix. The counter increments each time the builder creates a thread, making workers easy to distinguish in logs. For a `ThreadFactory` created from this builder, the factory has its own copy of the counter starting from the current value at the time the factory is created.

### Configuring Daemon Status

By default, a platform thread inherits its daemon status from the thread that creates it. You can set the status explicitly:

```java
Thread background = Thread.ofPlatform()
        .name("metrics-reporter")
        .daemon(true)
        .start(() -> reportMetrics());
```

Daemon threads do not keep the JVM running once all non-daemon threads have terminated. Therefore, only use daemon threads for background work that can safely stop when the process exits, such as auxiliary monitoring tasks. For work that must complete or close resources cleanly, use non-daemon threads and an explicit shutdown/join mechanism.

The no-argument `daemon()` is shorthand for `daemon(true)`. You can use `daemon(false)` to request a non-daemon thread. Daemon status must be configured before the thread starts running.

### Configuring Priority

`priority(int)` sets priority in the range from `Thread.MIN_PRIORITY` to `Thread.MAX_PRIORITY`:

```java
Thread worker = Thread.ofPlatform()
        .name("maintenance-worker")
        .priority(Thread.NORM_PRIORITY)
        .start(() -> performMaintenance());
```

The default priority is inherited from the creating thread. Priority values can influence how the JVM and operating system schedule threads, though the degree of impact depends on the platform and runtime environment. Do not use priority to guarantee execution order, fairness, or data synchronization. Passing a value outside the valid range causes the builder to throw `IllegalArgumentException`.

### Selecting a ThreadGroup

`group(ThreadGroup)` specifies a group for the platform thread:

```java
ThreadGroup group = new ThreadGroup("batch-workers");

Thread worker = Thread.ofPlatform()
        .group(group)
        .name("batch-worker")
        .start(() -> runBatch());
```

If unspecified, the thread normally inherits the group from its creating thread. `ThreadGroup` is primarily useful when integrating with legacy systems or thread management tools that use groups; most modern applications can manage workers with executors and `ThreadFactory` instead of building a group hierarchy manually.

### Adjusting Stack Size

`stackSize(long)` passes a desired stack size hint to the JVM when creating the platform thread:

```java
Thread worker = Thread.ofPlatform()
        .name("deep-parser")
        .stackSize(2L * 1024 * 1024)
        .start(() -> parseDeepStructure());
```

The unit is bytes. A value of `0` is ignored; negative values throw `IllegalArgumentException`. This is only a hint to the JVM: its effect is platform-dependent, and the JVM may enforce minimum/maximum limits or not use the exact requested value. Do not adjust stack size by guesswork; only consider it after profiling the workload, understanding recursion requirements, and testing on the deployment environment.

### Controlling InheritableThreadLocal Inheritance

By default, a new thread inherits the initial values of `InheritableThreadLocal` variables from the creating thread. This inheritance can be disabled:

```java
Thread isolatedWorker = Thread.ofPlatform()
        .name("isolated-worker")
        .inheritInheritableThreadLocals(false)
        .start(() -> performIsolatedWork());
```

This option only affects `InheritableThreadLocal`; it does not automatically copy or clear ordinary `ThreadLocal` variables, nor is it a general context propagation mechanism. By default, the JDK inherits initial values, including the context class loader per thread inheritance rules. Disabling inheritance may affect libraries expecting context to be propagated to child threads, so only do so when you clearly understand what context is required.

### Handling Uncaught Exceptions

`uncaughtExceptionHandler` sets the handler invoked when a task terminates due to an exception escaping `run()` without being caught:

```java
Thread worker = Thread.ofPlatform()
        .name("import-worker")
        .uncaughtExceptionHandler((thread, error) -> {
            System.err.println("Thread failed: " + thread.getName());
            error.printStackTrace();
        })
        .start(() -> importData());
```

This handler helps log or emit monitoring signals for unhandled errors. It does not replace `try/catch` inside the task, does not handle exceptions already caught by the task, and does not automatically restart failed work. If retries or task result management are needed, use an application-layer mechanism or `Future`/executor.

## 4. Configuration Summary Table

| Builder Method | Purpose | Notes |
|---|---|---|
| `name(String)` | Set thread name | Useful for logs and monitoring |
| `name(String, long)` | Set name prefix and counter | Counter starts from a non-negative number |
| `daemon(boolean)` / `daemon()` | Set daemon status | Defaults to inheriting from creating thread |
| `priority(int)` | Set priority | Does not guarantee ordering or fairness |
| `group(ThreadGroup)` | Choose thread group | Usually only needed when integrating with group-based systems |
| `stackSize(long)` | Provide stack size hint | JVM and OS dependent |
| `inheritInheritableThreadLocals(boolean)` | Enable/disable `InheritableThreadLocal` inheritance | Defaults to `true` |
| `uncaughtExceptionHandler(handler)` | Handle exceptions escaping a task | Does not replace business error handling |

Properties not set explicitly generally inherit defaults or values from the creating thread according to the `Thread` contract. If consistent behavior across environments is required, set application-relevant properties explicitly rather than relying on the thread creation context.

## 5. Creating a ThreadFactory from the Builder

When you need to create multiple platform threads with the same configuration, call `factory()`:

```java
import java.util.concurrent.ThreadFactory;

ThreadFactory factory = Thread.ofPlatform()
        .name("api-worker-", 1)
        .daemon(false)
        .uncaughtExceptionHandler((thread, error) ->
                System.err.println(thread.getName() + ": " + error))
        .factory();

Thread first = factory.newThread(() -> handleRequest("A"));
Thread second = factory.newThread(() -> handleRequest("B"));

first.start();
second.start();
```

`factory()` creates a `ThreadFactory` that applies the builder's state at the time the factory is created. The returned factory is designed to be safe for concurrent calls from multiple threads. Each `newThread(task)` call creates a new unstarted thread; the caller or executor is responsible for calling `start()`.

### Combining with ExecutorService

Many executor APIs accept a `ThreadFactory`, allowing platform thread settings to be configured in one place and reused:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

ThreadFactory factory = Thread.ofPlatform()
        .name("report-pool-", 1)
        .daemon(false)
        .factory();

try (ExecutorService executor = Executors.newFixedThreadPool(4, factory)) {
    executor.submit(() -> generateReport("daily"));
    executor.submit(() -> generateReport("monthly"));
}
```

The executor manages worker reuse, queuing, and execution lifecycle; `ThreadFactory` only determines how threads are created. `newFixedThreadPool` bounds the number of platform worker threads to the configured level. If you also need to bound the number of queued tasks, you must choose an appropriate executor or backpressure mechanism; a fixed pool size does not automatically bound the default queue size.

`ExecutorService` in Java 21 supports `AutoCloseable`, so you can use try-with-resources to close the executor and wait for submitted tasks to finish according to the `close()` contract.

## 6. Choosing Platform Threads vs. Virtual Threads

Java 21 provides both `Thread.ofPlatform()` and `Thread.ofVirtual()`. The two builders share some common settings such as name, `ThreadFactory`, uncaught exception handler, and `InheritableThreadLocal` inheritance, but platform-thread-specific settings do not apply to virtual threads.

| Requirement | Typically Appropriate Choice |
|---|---|
| Need a thread tied to an OS thread or native interaction | Platform thread |
| Need to configure daemon, priority, thread group, or stack size | Platform thread |
| Need a finite number of workers for CPU-bound workloads | Platform thread with a bounded executor |
| Need very high concurrency for primarily I/O-waiting tasks | Virtual thread |
| Need to integrate with an API accepting `ThreadFactory` while creating platform workers | `Thread.ofPlatform().factory()` |

Do not create a new platform thread per request if request volume can grow unbounded. When high concurrency for blocking tasks is needed, virtual threads typically reduce thread management overhead; when resource bounding or CPU-bound execution is needed, a bounded-worker executor helps control load.

## 7. Lifecycle, Interrupts, and Coordinating Termination

A platform thread is launched with `start()` and terminates when the task finishes or the thread exits `run()`. To wait for the thread to finish, use `join()`:

```java
Thread worker = Thread.ofPlatform()
        .name("file-writer")
        .start(() -> writeFile());

try {
    worker.join();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Propagate the cancellation or termination request to the caller.
}
```

If you need to ask a task to stop, use `interrupt()` and design the task to check/propagate interrupt status at appropriate points. Interrupts are a cooperative signal, not a command forcing a thread to stop immediately. Operations such as `Thread.stop`, `suspend`, and `resume` are not modern thread lifecycle management practices and should not be used.

For tasks managed by an executor, prefer `Future`, `ExecutorService.shutdown()`/`shutdownNow()`, and proper executor shutdown procedures rather than controlling individual worker threads directly.

## 8. Common Configuration Mistakes

| Issue | Cause | Remedy |
|---|---|---|
| JVM exits before background task completes | Thread was marked daemon while work needed to finish | Use a non-daemon thread and controlled shutdown/join |
| Logs make it hard to identify which worker failed | Unnamed or indistinguishable thread names | Use `name(prefix, start)` |
| Expecting priority to dictate ordering | Priority depends on scheduler and platform | Use queues, locks, semaphores, or executors to express ordering/synchronization |
| Stack overflow still occurs despite setting stack size | JVM/OS may ignore or adjust the stack hint | Profile and test on target JVM/OS; reduce recursion when possible |
| Context missing in the new thread | `InheritableThreadLocal` inheritance disabled or context uses another mechanism | Identify context type and propagate explicitly if needed |
| Task exception not logged as expected | Exception was caught in task or handler wasn't attached to thread | Handle errors inside task or attach uncaught handler in the right place |
| Creating too many native threads | Unbounded platform thread creation for high-concurrency workloads | Use a bounded pool or evaluate virtual threads |

## 9. Platform Thread Configuration Checklist

- [ ] Confirmed that the requirement genuinely calls for a platform thread rather than a virtual thread.
- [ ] Used `Thread.ofPlatform()` to obtain the builder.
- [ ] Assigned clear thread names, especially for multiple workers sharing a role.
- [ ] Selected daemon/non-daemon according to task lifecycle requirements.
- [ ] Avoided relying on priority to guarantee ordering or synchronization.
- [ ] Adjusted stack size only after measuring and testing on the target platform.
- [ ] Understood the impact of `InheritableThreadLocal` inheritance.
- [ ] Configured an uncaught exception handler if monitoring exceptions escaping tasks is needed.
- [ ] Used `ThreadFactory` and executors when reusing configuration or managing multiple workers.
- [ ] Established interrupt, join, or shutdown procedures for orderly task termination.

## References

- [Thread — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html): `Thread.ofPlatform()`, thread lifecycle, platform threads, and virtual threads.
- [Thread.Builder — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.html): configuring name, `InheritableThreadLocal` inheritance, uncaught exception handler, `start`, `unstarted`, and `factory`.
- [Thread.Builder.OfPlatform — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.OfPlatform.html): configuring daemon, priority, group, and stack size.
- [ThreadFactory — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadFactory.html): thread creation contract for executors and concurrency APIs.
- [ExecutorService — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): managing executor lifecycle, submitting tasks, and closing executors.
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444): context on choosing virtual threads and their relationship with platform threads in Java 21.
