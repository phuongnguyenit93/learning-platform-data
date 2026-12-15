# Integrating Libraries Requiring Thread Affinity and Identifying Limitations

Some Java or native libraries require operations on the same resource to be executed by the same thread. This requirement is commonly called *thread affinity*. Examples appear in UI libraries, event loops, native drivers, graphics contexts, cryptographic libraries, or frameworks that store transaction context per thread.

Java 21 supports virtual threads for organizing many blocking tasks at low cost. However, a virtual thread is not synonymous with a fixed OS thread: over its lifetime, it can be mounted onto different carrier threads. Therefore, you must determine whether a library requires the same Java `Thread` object, the same `ThreadLocal` storage, or the same OS thread. These three requirements are not identical and dictate how integration must be designed.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish thread affinity, thread confinement, thread safety, and context propagation.
- Explain the relationship between virtual threads, carrier threads, and `ThreadLocal` in Java 21.
- Identify libraries that require the same Java thread or the same OS thread.
- Choose virtual threads, a single-thread executor, or a dedicated platform thread based on the library's contract.
- Manage thread-bound context and clean up `ThreadLocal` at the right time.
- Verify library constraints using vendor documentation, testing, and diagnostic tools.

## 1. Four Concepts Not to Confuse

### 1.1. Thread Affinity

Thread affinity is the requirement that an operation or resource must be accessed from a specific thread or from the exact thread that created it. A library may check the current thread, store per-thread state, or depend on OS thread state.

For example, a native context created on an OS thread may be allowed to be used and freed only on that exact OS thread. Another library might only require Java calls to run on the same `Thread` object.

### 1.2. Thread Confinement

Thread confinement is a design pattern in which mutable state is accessed by only one thread. Because multiple threads never operate concurrently on that state, synchronization needs can be reduced. Thread confinement often accompanies thread affinity, though its focus is state ownership.

### 1.3. Thread Safety

Thread safety indicates whether an object can be used concurrently by multiple threads while upholding its contract. A thread-safe library does not necessarily have affinity; conversely, a library with affinity may prohibit concurrent access.

### 1.4. Context Propagation

Context propagation is carrying request- or task-scoped data across execution boundaries, such as a request ID, security principal, tracing context, or transaction metadata. `ThreadLocal` only binds data to a single Java thread; it does not automatically ensure context appears on every thread a task might move to.

| Concept | Question to Answer |
|---|---|
| Thread affinity | Must operations run on the same thread? |
| Thread confinement | Is mutable state owned by only one thread? |
| Thread safety | Can multiple threads access it concurrently and safely? |
| Context propagation | Does task data travel across thread/executor boundaries? |

Before integrating a library, read its contract carefully. Phrases like "thread-safe", "single-threaded", "thread-local", and "must be called from the creating thread" describe distinct constraints.

## 2. Virtual Threads and Carrier Threads in Java 21

A virtual thread is a Java `Thread` object, but it does not own a fixed OS thread throughout its lifetime. The JVM schedules virtual threads onto platform threads called *carrier threads*. When a virtual thread executes a supported blocking operation that can unmount, the JVM suspends the virtual thread and frees the carrier to run other work. Upon resuming, the virtual thread may be mounted onto a different carrier.

```mermaid
flowchart TD
    V[Virtual thread: a Java Thread] --> M1[Mounted on carrier A]
    M1 --> U[Unmounted on unmount-capable blocking]
    U --> M2[Resumed on carrier B]
    M2 --> D[Virtual thread completes]
```

Key facts:

- The Java identity of a virtual thread stays constant over its lifetime.
- `Thread.currentThread()` inside a task returns the executing virtual thread.
- `ThreadLocal` attaches to the virtual thread, not the current carrier.
- The carrier OS thread may change between execution segments of the same virtual thread.
- Never assume a virtual thread's `Thread.currentThread().threadId()` is an OS thread ID.

Accordingly, a library relying on Java `ThreadLocal` can work properly inside a virtual thread if all context-dependent operations occur on that same virtual thread. By contrast, a native library requiring the same OS thread may be incompatible with a model where carriers can change.

## 3. `ThreadLocal` Is Not OS Thread-Local Storage

`ThreadLocal<T>` stores a separate value per Java `Thread` object. When a virtual thread calls `set()`, that value belongs to the virtual thread, even if the virtual thread is mounted successively onto different carriers.

```java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

static void handleRequest(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        callLibrary();
    } finally {
        REQUEST_ID.remove();
    }
}
```

If `handleRequest` runs in a virtual thread and `callLibrary()` runs synchronously in that same virtual thread, the library can read the same `REQUEST_ID` value via `ThreadLocal`.

However, Java's `ThreadLocal` does not place data into the thread-local storage of the OS thread acting as carrier. If a native library calls `pthread_getspecific`, uses C/C++ TLS, or inspects the OS thread ID, it is using a different mechanism.

Do not treat `ThreadLocal` as proof that a native library's thread affinity is compatible with virtual threads. Check the native API documentation or ask the vendor whether their constraint applies at the Java thread level or the OS thread level.

## 4. Identifying Library Types and Their Constraints

Common cases:

| Library Type | Potential Constraint | Integration Approach to Consider |
|---|---|---|
| Library using Java `ThreadLocal` | Context resides on the Java `Thread` | Keep the operation sequence on the same Java thread; verify context propagation |
| Imperative transaction framework | Transaction/context bound to thread during call scope | Keep transaction on one execution flow; avoid splitting arbitrarily across executors |
| UI toolkit | Only the UI thread may manipulate components | Dispatch to the UI thread using the toolkit's API |
| Event-loop framework | Channel or event-loop state belongs to one event loop | Submit operations to the owning event loop; avoid blocking the event loop |
| Native library using OS TLS or OS thread ID | Resource bound to a specific OS thread | Dedicated platform thread if required by the vendor |
| Graphics or device context | Context must be made current on the appropriate thread | Create, use, and release on the designated thread/context |

These are examples of constraint patterns, not claims that every library in a category shares the same contract. Verify the documentation for the exact library and version you are deploying.

### 4.1. Questions to Look Up in Library Documentation

- Can an object be created on one thread and used on another?
- Can it be used concurrently from multiple threads?
- Must closing or releasing the resource happen on the thread that created it?
- Does the library store state via Java `ThreadLocal`, native TLS, or its own event loop?
- Does the library support virtual threads in JDK 21?
- Do blocking APIs allow virtual threads to unmount, or do native calls/synchronization pin the virtual thread?
- Is there a dedicated dispatch, scheduler, or executor API to route work onto the owning thread?

Never infer from the fact that a library compiles or passes a simple test that it supports every concurrency model.

## 5. When a Library Binds Context to a Java Thread

If a library only requires related calls to execute on the same Java thread and its context resides in `ThreadLocal`, virtual threads can be a good fit. Keep the entire sequence of operations within one synchronous task and clean up context upon completion.

```java
static final ThreadLocal<ClientContext> CLIENT_CONTEXT = new ThreadLocal<>();

static Result executeWithContext(ClientContext context, Request request) {
    CLIENT_CONTEXT.set(context);
    try {
        return libraryClient.execute(request);
    } finally {
        CLIENT_CONTEXT.remove();
    }
}
```

You can invoke that method from a virtual thread:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    var result = executor.submit(() ->
        executeWithContext(context, request));
    return result.get();
}
```

`ThreadLocal` belongs to the virtual thread executing the task. If the library depends only on Java `ThreadLocal` and does not require a fixed OS thread, carrier switching by the virtual thread does not alter that value.

### 5.1. Do Not Let Context Leak Across the Thread Lifecycle

With platform thread pools, workers are reused for many tasks. Without calling `remove()`, a value from an earlier task can remain and be misread by the next task. Therefore, set and delete context in `try/finally`.

Virtual threads normally finish after one task, yet you should still bound context lifetimes and call `remove()` in `finally` when using `ThreadLocal` for temporary state. This keeps the cleanup contract explicit and avoids holding references longer than needed.

Do not use `ThreadLocal` to hold a large copy or expensive resource for every virtual thread. Applications can create huge numbers of virtual threads; each thread can carry its own set of thread-local values, inflating memory or created resource counts. In particular, do not use `ThreadLocal` to simulate a per-virtual-thread connection pool. Acquire connections from a `DataSource`/pool per task and return them according to their lifecycle.

## 6. `InheritableThreadLocal` and Context Inheritance Limits

`InheritableThreadLocal` passes values from parent thread to child thread when the child thread is created. This mechanism is not equivalent to propagating context to every task submitted to an executor.

Key points to note:

- Inheritance happens at thread creation time, not on each task submission.
- The default `childValue()` returns the same object reference; it does not deep-copy mutable objects.
- Thread pools may create workers before a request context is set, so workers do not automatically receive contexts of requests submitted later.
- New virtual threads typically inherit inheritable thread-locals under default builder settings; this can be disabled via `inheritInheritableThreadLocals(false)`.

Example creating a virtual thread without inheriting inheritable thread-locals:

```java
Thread thread = Thread.ofVirtual()
    .inheritInheritableThreadLocals(false)
    .name("isolated-task")
    .start(this::runTask);
```

Disable inheritance only when the application already passes context explicitly. If a library needs context, use immutable parameters, task wrappers, or a framework-supported context-propagation mechanism.

Avoid putting shared mutable objects into `InheritableThreadLocal` and letting multiple child threads mutate them. Inheriting a reference does not create a safe copy.

## 7. When a Library Requires the Same OS Thread: Use a Dedicated Platform Thread

If a vendor confirms a native resource must be created, used, and freed on the same OS thread, do not run those operations on virtual threads assuming the carrier will stay fixed. Use a dedicated platform thread as the owner and dispatch commands to it via a queue.

This pattern is commonly called an actor or thread-affine worker:

```mermaid
flowchart LR
    A[Request threads] --> Q[BlockingQueue commands]
    Q --> T[Dedicated platform thread]
    T --> N[Create / use / close native context]
```

Example illustrating resource lifecycle on a single thread:

```java
interface NativeCommand {
    void execute(NativeSession session) throws Exception;
}

BlockingQueue<NativeCommand> commands = new LinkedBlockingQueue<>();

Thread owner = Thread.ofPlatform()
    .name("native-session-owner")
    .start(() -> {
        try (NativeSession session = NativeSession.open()) {
            while (!Thread.currentThread().isInterrupted()) {
                NativeCommand command = commands.take();
                command.execute(session);
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } catch (Exception failure) {
            reportNativeFailure(failure);
        }
    });
```

Request threads enqueue commands into `commands`; only `owner` calls methods on `NativeSession`. This snippet shows the core of the pattern, so a production application must add controlled shutdown, a poison command or shutdown signal, result delivery back to callers, and a policy when the owner thread fails.

Because `NativeSession.open()`, `execute()` calls, and `close()` all run in the body of the same platform thread, the library can satisfy its same-OS-thread requirement when platform threads map one-to-one with OS threads as in Java's model. Do not let request threads invoke `NativeSession` directly.

### 7.1. Using a Single-Thread Executor When the Contract Fits

An `Executors.newSingleThreadExecutor(threadFactory)` can serialize tasks onto a single worker thread. This is a convenient choice when a library merely needs tasks to run sequentially on the same worker.

However, the executor may replace the worker if the current worker terminates abnormally. If a native resource is strictly tied to the thread that created it, do not initialize the resource in one task and assume future tasks always run on that exact same thread after failures. Manage the resource and worker lifecycle as a single unit, or use a long-lived owner loop as in the earlier example.

Ensure creation, usage, and closing of the resource occur on the same worker. During shutdown, send a stop signal and wait for the owner to finish before the application releases dependencies needed by the owner.

## 8. Do Not Use Pinning as an Affinity Guarantee

In Java 21, a virtual thread can become pinned to its carrier when blocking in certain situations, such as holding an intrinsic monitor (`synchronized`) or executing a native/foreign call. While pinned, the virtual thread cannot unmount from its carrier during that interval.

Pinning is not a contract keeping the same carrier for the virtual thread's entire lifetime. After exiting the pinned region, the virtual thread can still unmount and resume on another carrier. Therefore, never deliberately add `synchronized` or native calls to "hold" a virtual thread onto an OS thread.

Diagnostics can be enabled in JDK 21:

```bash
java -Djdk.tracePinnedThreads=full -jar application.jar
```

Java Flight Recorder also emits the `jdk.VirtualThreadPinned` event. Use these tools to find pinning hotspots during load tests. They help uncover overhead or compatibility issues; they do not prove that a library satisfies thread affinity.

## 9. Event Loops and UI Threads Have Dedicated Owners

Some frameworks do not require a fixed OS thread per resource, but require operations to execute on a specific event loop or UI thread.

For example, in Swing, component updates must be dispatched to the Event Dispatch Thread (EDT):

```java
SwingUtilities.invokeLater(() -> {
    statusLabel.setText("Completed");
});
```

Virtual threads can run background work, but they do not replace the EDT. Upon completion, post results back to the UI thread using the framework's dispatch API.

With event-loop frameworks such as Netty, use the event loop or executor bound to the channel for operations requiring that specific event loop. Do not block the event loop with long JDBC queries; offload blocking work to an appropriate executor and return to the event loop to update state.

Always use the framework's official dispatch API. Manually creating your own platform thread does not make it equivalent to the UI thread or event loop managed by the framework.

## 10. Transaction, Logging, and Tracing Context Across Thread Boundaries

Many imperative frameworks store transaction, logging MDC, or tracing context in `ThreadLocal`. When the entire call sequence runs synchronously on the same Java thread, context is usually read consistently. When offloading part of the work to another executor, context may not carry over.

For instance, do not assume the following snippet always carries the request's MDC to the worker:

```java
executor.submit(() -> {
    logger.info("Processing background task");
});
```

If the executor uses an existing worker, `ThreadLocal` on the request thread does not appear automatically on the worker. Use the logging/tracing framework's context propagation mechanism or pass context explicitly.

Imperative transactions are also often bound to the thread for the duration of the transaction. Do not split statements of the same transaction across independent virtual threads unless the framework provides a supported transaction-context propagation mechanism. Keep transactions on one synchronous execution flow or use official transaction/context propagation APIs.

For request context, a simple and controllable approach is passing an immutable value object as a parameter:

```java
record RequestContext(String requestId, String tenantId) {}

executor.submit(() -> processOrder(context, order));
```

Explicit context passing makes method dependencies clear, independent of the current thread or when a worker was created.

## 11. Verifying Library Compatibility

Before running a library on virtual threads or adopting a new concurrency model, verify:

1. **Read documentation:** look for thread-safe, thread-confined, thread-affine, event-loop, or OS-thread affinity requirements.
2. **Identify context type:** does the library use Java `ThreadLocal`, `InheritableThreadLocal`, native TLS, thread IDs, or a custom scheduler?
3. **Check lifecycle:** must creation, usage, reset, and closing all happen on the same thread?
4. **Test concurrency:** run many concurrent calls and verify whether the library supports concurrency or requires serialization.
5. **Test thread switching:** create the resource on one thread and attempt to use/close it on another in a dedicated test environment.
6. **Test virtual threads:** run a representative workload on JDK 21 and observe results, errors, latency, and pinning.
7. **Check versions:** confirm the exact library, native dependency, and framework versions support JDK 21 and your intended threading model.

Never test breaking thread affinity against production data. Thread-switching experiments belong in isolated environments with disposable resources.

### 11.1. Recording Java Thread Identity

In Java code, you can record the thread object or `threadId()` to detect when processing moves to a different Java thread:

```java
Thread owner = Thread.currentThread();
long ownerId = owner.threadId();

void verifyJavaThread() {
    if (Thread.currentThread() != owner) {
        throw new IllegalStateException("Wrong Java thread owns the resource");
    }
}
```

This checks only Java thread identity. `threadId()` is not an OS thread ID, so it is insufficient to verify native thread affinity requirements. If a library requires OS thread identity, use vendor-supported checks or diagnostics.

## 12. Decision Matrix

| Library Contract | Model to Consider | What to Verify |
|---|---|---|
| Thread-safe, no affinity | Virtual threads or suitable executor | Resource bounds and concurrency limits |
| Uses Java `ThreadLocal`, call chain stays in one task | Virtual threads can fit | Whether context is cleaned up and crosses async boundaries |
| Requires same Java Thread across multiple calls | Keep all operations on the same virtual or platform thread | Do not split the sequence across other executors |
| Requires same OS thread | Dedicated platform thread | Create, use, and close native resource on the owner thread |
| Allows operations only on event loop/UI thread | Dispatch to official event loop/UI thread | Never block event loop or substitute framework threads |
| Not thread-safe, no affinity | Serialize access with locks or a single-thread executor | Lock scope, ordering, and throughput |

Do not pick a model solely because virtual threads can run many tasks. The library's contract and the resources it manages are the deciding factors.

## 13. Design Principles

- Determine whether the library needs the same Java Thread or the same OS thread before choosing an executor.
- Remember that virtual threads preserve Java identity and `ThreadLocal`, but can switch carriers.
- Do not treat `ThreadLocal` as OS TLS or as automatic context propagation across all executors.
- Use `try/finally` to clear temporary context and prevent leaks across reused workers.
- Use a dedicated platform thread for native resources with confirmed OS-thread affinity.
- Manage creation, usage, and closing of resources on the same owner thread.
- Use the UI/event-loop framework's dispatch API instead of creating substitute threads.
- Never rely on pinning to pin down a carrier; pinning is a limited execution condition.
- Pass immutable context explicitly or use framework-supported propagation mechanisms.
- Read documentation and test the exact library version on JDK 21 before deploying.

Java 21 lets you combine virtual threads with many blocking libraries, but it does not eliminate inherent thread affinity contracts. Once you distinguish Java thread identity, OS thread identity, and context propagation, you can select the right executor, protect resource lifecycles, and avoid bugs that surface only under high concurrency.

## References

- [Java SE 21 API — `Thread`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html): Java threads, platform threads, virtual threads, and `threadId()`.
- [Java SE 21 API — `ThreadLocal`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ThreadLocal.html): values bound to individual Java threads.
- [Java SE 21 API — `InheritableThreadLocal`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/InheritableThreadLocal.html): thread-local inheritance mechanism on child thread creation.
- [Java SE 21 API — `Thread.Builder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.html): configuring inheritable thread-local inheritance.
- [Java SE 21 API — `Executors`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html): single-thread executor and virtual-thread-per-task executor.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual threads, carrier threads, thread-local support, and pinning in Java 21.
