# Stack cost, thread objects, and number of live tasks

Virtual threads are lighter than platform threads because they do not hold a dedicated OS thread together with a fixed native stack throughout their lifetime. Even so, virtual threads are not free: each task still has a **Thread** object, scheduler/continuation state, an active stack, and objects referenced by the task.

When evaluating capacity to serve many concurrent requests, calculate based on the number of live tasks and the data each task retains, not merely by counting carrier threads. One million virtual threads may be feasible for I/O tasks that are waiting and hold little data; the same number can exceed heap capacity if each request holds large payloads, private caches, or many buffers.

## 1. Virtual threads and platform threads consume resources differently

Both platform threads and virtual threads are instances of **java.lang.Thread**, but how they associate with OS threads differs.

| Characteristic | Platform thread | Virtual thread |
|---|---|---|
| Unit scheduled directly by OS | Corresponding OS thread | Carrier is a platform thread |
| Binding to OS thread | Holds an OS thread throughout its lifetime | Can mount/unmount across carriers |
| Stack | Native stack managed by runtime/OS, typically large and allocated per thread configuration | Stack frames are stored as heap stack chunks when the virtual thread unmounts; capacity grows/shrinks as needed |
| Java Thread object | Yes | Yes |
| Concurrent count | Typically limited by OS thread and native stack cost | Can be very large, even hundreds of thousands or millions in suitable workloads |
| Suitable tasks | CPU-bound or tasks needing worker count control | Many independent tasks, mostly waiting on I/O |

A virtual thread still runs Java code on a platform thread called a *carrier*. When a virtual thread performs a blocking operation for which the JDK supports unmounting, the runtime can suspend it and release the carrier to run another virtual thread. The waiting virtual thread remains a thread and its task remains live.

This increases the number of tasks that can wait concurrently without creating an OS thread for each task.

## 2. Stack cost: heap stack chunks instead of a fixed native stack

### Platform thread stack

A platform thread runs directly on its OS thread. A native stack is reserved for that thread and typically has a relatively large size according to runtime or operating system configuration. Consequently, concurrent platform threads are limited by total native memory resources and OS limits.

### Virtual thread stack

In the Java 21 implementation, a virtual thread's stack is represented by stack chunk objects on the Java heap when the thread unmounts from its carrier. Chunks can grow or shrink according to actual call depth, rather than each virtual thread holding a large fixed native stack like a platform thread.

When a virtual thread is mounted to run, the runtime uses the carrier for execution. When it unmounts, the stack frames that need to be preserved are stored in heap stack chunks so execution can resume later. Thus:

- A task with a shallow call stack typically needs very little stack storage.
- A task calling many layers of methods or keeping a deep call stack needs more stack storage.
- Many virtual threads waiting on I/O still keep the stack needed to resume the task.
- Stack chunks reside on the heap, so they still contribute to heap occupancy and garbage collector activity.

There is no fixed byte count applicable to every virtual thread. Cost depends on the call stack at the time of measurement, data held in frames, how the runtime allocates chunks, and the actual workload.

Do not estimate memory by multiplying the virtual thread count by Xss as though each virtual thread held a fixed-size native stack. `Thread.Builder.OfVirtual` in Java 21 also does not provide a `stackSize()` method; the `stackSize()` option belongs to the builder for platform threads.

## 3. Each virtual thread is still a Thread object

A virtual thread is an instance of `Thread`, with an identity, state, name (if set), stack trace, and lifecycle management information. The runtime also needs continuation/scheduler state to be able to suspend and resume the task.

Therefore, creating many virtual threads still creates many objects. For example, one million concurrent tasks will require one million virtual thread objects, in addition to the objects belonging to the tasks themselves.

A task typically also holds other objects:

- `Runnable` or `Callable` and wrapper objects around the task.
- `Future` if the task is submitted and a result is awaited.
- Request, response, DTOs, buffers, strings, and parsed data.
- Transaction context, user information, and tracing data.
- Objects still referenced by local variables or `ThreadLocal`.

Thus, the cost of a task is not just the `Thread` object. Application data retained throughout the wait time can often consume more memory than thread metadata.

## 4. Live task count differs from running carrier count

Suppose a server has 8 carrier threads and is receiving 50,000 requests. Each request is handled by a virtual thread:

- Some virtual threads are running on carriers.
- Many other virtual threads are waiting on sockets, a database, a semaphore, or another blocking operation.
- Waiting virtual threads remain alive, still retaining the state and data needed for their requests.

The carrier count indicates Java code execution capacity at a moment in time. The live virtual thread count reflects the number of tasks being managed concurrently. These two numbers are not equal.

~~~text
50,000 requests currently in progress
              |
              v
      50,000 virtual threads
              |
       +------+------+
       |             |
       v             v
   Runnable or    Waiting on I/O,
   running on     semaphore, DB...
   carrier        (unmounted if possible)
       |             |
       +------+------+
              |
              v
       A pool of carrier
       platform threads
       executing Java code
~~~

When a request waits on a database for a few hundred milliseconds, the carrier can run another request. However, the waiting request's virtual thread does not vanish: it must still retain its state to resume when the database returns a result.

Therefore, the ability to create millions of virtual threads does not mean an application can hold millions of requests with arbitrary payloads in the heap.

## 5. Factors that increase per-task memory

### Deep call stacks and live local variables

Stack frames can hold references to request objects, parsed data, or buffers. While a task is waiting, references that are still needed can keep those objects retained in memory.

For example, if a request reads an entire file into a `byte[]` and then waits on a network service, the byte array may remain retained by the local variable until the task finishes or that variable is no longer needed.

Avoid holding large data across a wait period if it can be processed or released before waiting. Retain only the state actually needed to resume the task.

### ThreadLocal and InheritableThreadLocal

Virtual threads support `ThreadLocal` and `InheritableThreadLocal`, but each virtual thread is a distinct thread. If `ThreadLocal` is used to cache an expensive object, each task may create its own cache entry instead of reusing a cache across a reused group of workers.

For example, caching a stateful formatter using `ThreadLocal` used to suit some thread pools:

~~~java
static final ThreadLocal<SimpleDateFormat> FORMATTER =
    ThreadLocal.withInitial(
        () -> new SimpleDateFormat("yyyy-MM-dd")
    );
~~~

If each request runs on a new virtual thread, many requests can create very many separate formatters. This increases object count and retained memory, whereas the original caching goal was to reuse a small number of formatters across worker threads.

For date/time formatters, use immutable `DateTimeFormatter` to share a single instance:

~~~java
static final DateTimeFormatter FORMATTER =
    DateTimeFormatter.ISO_LOCAL_DATE;
~~~

`ThreadLocal` can still be useful for context attached to a request or transaction. Evaluate object size, lifetime, and value inheritance from the thread creating the virtual thread; avoid using it as a cache store for large objects meant to be reused across many tasks.

### Buffers and I/O resources

A virtual thread can hold sockets, streams, JDBC connections, buffers, or handles to other resources while waiting. These resources have their own limits and can consume heap, native memory, or file descriptors.

For example, 100,000 virtual threads do not mean a database can serve 100,000 concurrent connections. Connection pools, file descriptor limits, and downstream service capacity remain real-world limits.

## 6. Representing each task with one virtual thread

Virtual threads are designed to represent a single task, not a shared worker for multiple tasks like a platform thread pool.

Java 21 provides `Executors.newVirtualThreadPerTaskExecutor()`. This executor creates a new virtual thread for each submitted task; it is not a thread pool with a fixed number of workers.

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> profile = executor.submit(
        () -> loadProfile(userId)
    );

    Future<List<Order>> orders = executor.submit(
        () -> loadOrders(userId)
    );

    String userProfile = profile.get();
    List<Order> userOrders = orders.get();

    render(userProfile, userOrders);
}
~~~

`ExecutorService.close()` is called automatically upon exiting `try` and waits for submitted tasks to complete. Therefore, ensure tasks have timeouts and proper termination capabilities; if a task gets stuck indefinitely, closing the executor can also wait indefinitely.

Do not create pools to reuse virtual threads. Pooling undermines the one-task/one-thread model and is unnecessary for reducing OS thread overhead, since virtual threads are already managed more lightly by the runtime than platform threads.

## 7. Limiting resources with backpressure and Semaphore

Virtual threads make it easy to represent many concurrent tasks, but they do not increase the capacity of a database, external API, or connection-limited service.

If a downstream service allows at most 20 concurrent requests, limit that resource separately using a `Semaphore`:

~~~java
private static final Semaphore API_PERMITS = new Semaphore(20);

static Result callExternalApi(Request request)
        throws InterruptedException {
    API_PERMITS.acquire();
    try {
        return invokeApi(request);
    } finally {
        API_PERMITS.release();
    }
}
~~~

Virtual threads beyond the 20 permits can wait on the semaphore. If the wait operation supports unmounting, the carrier is freed for other tasks. However, those waiting virtual threads remain alive and still hold the request's data.

Therefore, distinguish two limits:

- **Limiting downstream resources:** use semaphores, connection pools, or appropriate rate limiters.
- **Limiting tasks admitted into the system:** use admission control, bounded queues, request rejection, or backpressure at the intake layer.

Placing a semaphore inside tasks alone does not limit the number of virtual threads already created. If the system keeps accepting requests without bound and creates virtual threads for all of them, the queue of waiting threads can still fill up the heap.

If a JDBC connection pool already limits the number of connections, that pool usually already throttles database access; do not add a duplicate semaphore unless there is another limit to protect.

## 8. Separating I/O-bound and CPU-bound tasks

Virtual threads are well suited for many I/O-waiting tasks such as HTTP calls, socket reads, or database queries. They do not make the CPU run faster and do not add processing cores.

For prolonged CPU-bound work such as data compression, encryption, or heavy computation:

- Concurrent executing tasks remain limited by available CPUs.
- Creating too many CPU-bound tasks can increase CPU contention, memory usage, and scheduling overhead.
- Use an executor with parallelism bounded by CPU resources if you need to control the number of active computations.

You can use a virtual thread to orchestrate a request composed of multiple I/O steps and a computation step, but control the heavy compute portion separately. Do not expect increasing virtual thread count to scale CPU-bound throughput linearly.

## 9. Measuring memory and task counts in realistic environments

There is no universal formula to derive the exact maximum number of virtual threads from heap size alone. Measure with a representative workload, including wait times, request sizes, call stack depth, and objects retained while waiting.

Items to observe:

- Heap used, allocation rate, GC frequency, and GC pause times.
- Active requests, waiting requests, and average task lifetime.
- Database connections, sockets, file descriptors, and retained buffer volume.
- `ThreadLocal` or context objects created per virtual thread.
- Virtual thread start/end events and submit/unpark failures.

Java Flight Recorder in Java 21 includes related events:

| Event | Meaning |
|---|---|
| jdk.VirtualThreadStart | Virtual thread started |
| jdk.VirtualThreadEnd | Virtual thread ended |
| jdk.VirtualThreadPinned | Virtual thread pinned longer than the event threshold |
| jdk.VirtualThreadSubmitFailed | Failed to submit or unpark a virtual thread, typically due to resource exhaustion |

`jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd` are disabled by default. `jdk.VirtualThreadPinned` is enabled by default with a 20 ms threshold in Java 21's standard JFR configuration.

You can generate a thread dump containing virtual threads with:

~~~bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
~~~

Use thread dumps to find waiting tasks, deep call stacks, or many threads stuck at the same point. Combine JFR and heap/GC metrics to tell whether memory growth comes from stacks, task contexts, buffers, or object caches.

When estimating capacity, test across incrementally increasing load levels and record steady-state heap usage. Do not treat a "million virtual threads" figure as a capacity guarantee for every application.

## 10. Runtime version notes

Certain scheduling limitations depend on the running JDK version. On Java 21 through Java 23, a virtual thread performing a blocking operation inside a `synchronized` block or method can be pinned to its carrier, preventing the carrier from being released while waiting. This can reduce the ability to serve many concurrent tasks if it happens frequently and lasts long.

Starting in Java 24, JEP 491 changes monitor management so virtual threads can unmount when blocking inside `synchronized`. Thus, the warning about pinning due to `synchronized` is specific to Java 21–23 runtimes, not a universal rule for newer JDKs. Native methods and foreign functions can still keep a virtual thread on its carrier.

If the application runs specifically on Java 21, measure pinning with JFR and evaluate `synchronized` regions that have prolonged blocking. If running a newer JDK, apply guidance from the documentation for that exact runtime version.

## 11. Checklist for designing high-virtual-thread systems

- [ ] Treat each virtual thread as an individual task and account for live tasks, including waiting tasks.
- [ ] Do not multiply virtual thread count by platform thread native stack size to estimate heap.
- [ ] Inspect call stack depth and data retained by local variables while tasks wait.
- [ ] Avoid caching large or expensive objects in `ThreadLocal` when each task creates a new virtual thread.
- [ ] Do not create virtual thread pools; use a one-virtual-thread-per-task executor.
- [ ] Limit downstream resources with semaphores, connection pools, or rate limiters.
- [ ] Put admission control/backpressure in place to avoid creating more waiting tasks than memory can hold.
- [ ] Use appropriate parallelism limits for CPU-bound work.
- [ ] Measure heap, GC, task lifetime, JFR, and thread dumps under realistic load.
- [ ] Check pinning behavior according to the exact JDK version deployed.

## Official references

- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444)
- [Java SE 21 API — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
- [Java SE 21 API — Thread.Builder.OfVirtual](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.OfVirtual.html)
- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 21 API — Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html)
- [Oracle Java 21 Core Libraries — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
