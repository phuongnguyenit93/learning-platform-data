# Platform Thread Lifecycle and OS Thread Mapping

A platform thread is a Java thread implementation backed by a thread provided by the operating system. In common JVMs such as HotSpot, one Java platform thread typically maps one-to-one to one native OS thread. Therefore, when an application creates a platform thread, it does not merely allocate a Java object on the heap; it also requests the runtime and operating system to allocate native resources, set up a stack, register the thread for scheduler management, and maintain execution state.

Understanding this lifecycle helps control thread counts, lifetimes, memory overhead, and process/container limits. A thread that is created without terminating can continue holding a stack, `ThreadLocal`, context classloader, and other objects. If an application creates threads without bounds or fails to shut down workers properly, the number of native threads can grow until the operating system refuses to create more.

This lesson focuses on the platform thread lifecycle from creation, start, execution, waiting, and interruption through termination; how the JVM represents states; the relationship between Java threads and OS threads; the native resources each thread consumes; and how to manage and observe threads in JVM/container environments.

## Learning Objectives

After this lesson, learners can:

- Distinguish between a Java `Thread` object, a platform thread, and a native OS thread.
- Describe the lifecycle states of a platform thread and common state transitions.
- Explain the roles of `start()`, `run()`, `interrupt()`, `join()`, and `daemon`.
- Describe the mapping from platform threads to OS threads in common JVMs and the limitations of inferring behavior from `Thread.State`.
- Identify stack, native memory, kernel task, and scheduler costs.
- Design a thread lifecycle with a clear owner, start point, stop point, and cleanup.
- Use `ExecutorService`/`ThreadFactory` instead of unbounded thread creation.
- Diagnose native thread creation failures using JVM, OS, and container metrics.
- Monitor thread count, state, CPU time, and shutdown duration.

## 1. Distinguishing Thread Object, Platform Thread, and OS Thread

In Java, `java.lang.Thread` is the object representing an execution thread. For a platform thread, the `Thread` object is bound to a thread implemented by the runtime using an operating system thread. On HotSpot and many common JVMs, the relationship is usually one Java platform thread corresponding to one native OS thread for the duration of the thread's activity.

Three concepts must be distinguished:

- **Thread object:** a Java object on the heap containing the thread's name, state, priority, daemon flag, handler, and control information.
- **Platform thread:** a Java execution thread backed by an operating system thread; this thread can be scheduled onto a CPU by the OS scheduler.
- **Native OS thread:** a thread entity managed by the kernel, with its own OS thread ID, native stack, and scheduling state.

When a platform thread runs, the CPU executes Java or native code on the corresponding OS thread. When the thread blocks or parks, the OS thread may transition to a waiting state. When the condition is satisfied, it returns to runnable and competes for CPU.

Do not confuse Java `Thread.getId()`/`threadId()` with a Linux TID. Those are Java-layer identifiers; the OS thread ID is a kernel identifier. Tools such as `jcmd`, thread dumps, `jstack`, or profilers can correlate Java information with native threads in ways supported by the JVM.

### Platform Threads vs. Virtual Threads

Platform threads have costs tied to native OS threads. A virtual thread (officially supported since JDK 21) is a lighter-weight Java thread mapped by the JVM scheduler onto a set of carrier platform threads. When a virtual thread performs a runtime-supported blocking operation, it can yield its carrier so another virtual thread can run.

Both thread types can represent concurrent Java tasks, but their resource models differ:

| Characteristic | Platform thread | Virtual thread |
|---|---|---|
| Execution foundation | Bound to a native OS thread | Runs on carrier platform threads managed by the JVM |
| Stack | Native stack of the OS thread | Stack managed by the virtual thread mechanism, resizable on demand |
| Cost of creating many tasks | Higher; constrained by native threads and memory | Lower for many blocking tasks |
| Scheduler | Primarily scheduled by the OS | JVM scheduler maps onto carriers; OS schedules carriers |
| Well suited for | Bounded worker pools, CPU-bound tasks, native/thread-affine integration | Many blocking I/O tasks, thread-per-task model |
| Downstream limits | CPU, sockets, connections, memory | Still subject to the same CPU, socket, connection, and dependency limits |

Virtual threads do not increase CPU count and do not eliminate database, socket, or file descriptor limits. This lesson focuses on platform threads because each one is bound to a native execution resource.

## 2. Platform Thread Lifecycle in Java

A `Thread` object transitions through lifecycle states defined by the Java API:

| Java Thread.State | Meaning | Example |
|---|---|---|
| NEW | Thread object has been created but not yet started | `new Thread(task)` |
| RUNNABLE | Thread is running or ready to run on CPU | Computing or waiting for the scheduler to grant CPU |
| BLOCKED | Waiting to acquire an intrinsic monitor | Waiting to enter a `synchronized` block |
| WAITING | Waiting indefinitely for another thread/event without a timeout | `Object.wait()`, `Thread.join()`, `LockSupport.park()` |
| TIMED_WAITING | Waiting for a bounded period | `sleep()`, `wait(timeout)`, `join(timeout)` |
| TERMINATED | `run()` has finished or exited due to an exception | Task completed |

Simplified state diagram:

~~~mermaid
stateDiagram-v2
    [*] --> NEW: new Thread
    NEW --> RUNNABLE: start
    RUNNABLE --> BLOCKED: waiting for intrinsic monitor
    BLOCKED --> RUNNABLE: monitor acquired
    RUNNABLE --> WAITING: wait/join/park
    WAITING --> RUNNABLE: notify/unpark/completed
    RUNNABLE --> TIMED_WAITING: sleep/wait timeout/join timeout
    TIMED_WAITING --> RUNNABLE: timed out or woken up
    RUNNABLE --> TERMINATED: run ended
    TERMINATED --> [*]
~~~

The diagram only illustrates common state transitions. A thread can move back and forth many times between `RUNNABLE`, `BLOCKED`, `WAITING`, and `TIMED_WAITING` before becoming `TERMINATED`.

Java `Thread.State` is a JVM-layer state, not a direct mirror of kernel state. In particular, `RUNNABLE` includes both threads actively executing and threads ready to run while waiting for CPU. Therefore, a `RUNNABLE` thread in a thread dump is not necessarily consuming CPU at the exact moment of capture.

## 3. Creating a Thread: `new` vs. `start`

Creating a `Thread` object does not mean an OS thread is already running. For example:

~~~java
Thread worker = new Thread(() -> generateReport(), "report-worker");
~~~

After this statement, the `Thread` object is in the `NEW` state. Work only begins when `start()` is called:

~~~java
worker.start();
~~~

`start()` asks the runtime to launch a separate execution thread. The runtime sets up the platform thread and binds it to a native thread according to its implementation. Once the scheduler grants the thread CPU time, the JVM invokes the task's `run()` method.

Do not call `run()` to create concurrency. Calling `run()` directly is just a normal method call on the current thread:

~~~java
Thread worker = new Thread(() -> generateReport(), "report-worker");

worker.run();   // Runs on the current thread, does not create a new thread.
worker.start(); // Starts a separate execution thread.
~~~

A `Thread` object can only be started once. Calling `start()` a second time throws `IllegalThreadStateException`. If you need to run the work again, create a new `Thread` object or submit a new task to an executor.

### Configuring Properties Before `start`

Properties such as name, daemon flag, and uncaught exception handler should be configured before `start` to avoid racing with running code:

~~~java
Thread worker = new Thread(
    () -> generateReport(),
    "report-worker"
);

worker.setDaemon(false);
worker.setUncaughtExceptionHandler((thread, error) -> {
    logFailure(thread.getName(), error);
});

worker.start();
~~~

This snippet assumes `generateReport` and `logFailure` are already defined. The thread name is helpful for thread dumps and metrics. The handler processes uncaught exceptions escaping from `run()`; exceptions held inside an `ExecutorService` `Future` are typically observed via `Future.get()` or task monitoring rather than the worker's uncaught handler.

## 4. How Are Platform Threads Mapped to OS Threads?

On HotSpot, a platform thread is typically backed by one native thread. The runtime asks the operating system to create the thread, set up the stack, and allocate the required native structures. After the thread is created, the OS scheduler decides when and on which CPU the thread runs.

This can be visualized as:

~~~mermaid
flowchart TD
    A[Java Thread object] --> B[JVM runtime]
    B --> C[Native OS thread]
    C --> D[OS scheduler]
    D --> E[CPU core]
    D --> F[Runnable queue]
    C --> G[Native stack and kernel metadata]
~~~

General steps:

1. The application creates a `Thread` object in the `NEW` state.
2. `start()` asks the JVM to launch the platform thread.
3. The JVM invokes native mechanisms to create an OS thread.
4. The OS allocates or initializes necessary resources such as the stack, kernel thread metadata, and scheduling state.
5. The JVM binds the Java thread's execution state to the native thread.
6. The OS scheduler places the thread in a runnable state and grants CPU when appropriate.
7. When `run()` ends, the native thread terminates; the runtime updates the Java state to `TERMINATED` and releases thread-associated resources according to its implementation.

Internal details depend on the JVM, OS, and version. The one-to-one relationship is the common model for platform threads and should not be used to infer exact allocation or scheduling details across every runtime.

### Thread ID and OS-Level Observation

On Linux, each native thread has a TID and appears as a task in `/proc`. You can check a process's thread count:

~~~bash
grep '^Threads:' /proc/<PID>/status
~~~

List the process's tasks:

~~~bash
ls /proc/<PID>/task
~~~

Or view threads by process:

~~~bash
ps -L -p <PID> -o pid,tid,psr,stat,comm
~~~

These commands are Linux examples. Column names and access permissions depend on the OS and container environment. Not all tools display the Java thread name; a JVM thread dump usually provides names and Java-layer stack traces.

## 5. Native Resources Consumed by a Platform Thread

A platform thread does not merely occupy an entry in `Thread.getAllStackTraces()`. It typically requires multiple resources:

- **Java Thread object:** object metadata and fields on the heap.
- **Native stack:** memory region used for call frames, local native state, and parts of Java/native execution.
- **Kernel thread metadata:** OS structures used by the scheduler to track the thread.
- **Thread-local/native runtime state:** TLS data, synchronization structures, and runtime information.
- **Scheduling capacity:** runnable threads compete for CPU time and can increase context switching.
- **ThreadLocal values:** Java objects retained per thread, which can increase heap retention.
- **Context classloader:** can retain a classloader and object graph if the thread outlives an application/module.

Total cost depends on the JVM, OS, architecture, stack configuration, and workload behavior. Do not assume every thread always consumes an identical fixed amount of RAM.

### Native Stack and `-Xss`

The `-Xss` option configures the stack size for Java threads in common JVMs:

~~~bash
java -Xss1m -jar application.jar
~~~

The example value `1 MiB` only illustrates how to configure it; the appropriate size depends on workload, JDK, OS, and thread count. Stacks may be reserved in virtual address space and committed/made resident differently depending on the platform. Therefore, thread count multiplied by `Xss` is a useful budget estimate, not an exact RSS calculation.

Reducing `Xss` can reduce the per-thread stack budget and allow a process to have more threads, but too small a stack increases the risk of `StackOverflowError` when call depth is large or native code needs substantial stack space. Measure and test before changing it.

### Estimating Stack Budget

If an application has `N` platform threads and each thread is configured with stack size `S`, you can use:

**Nominal stack budget ≈ N × S**

For example, 300 threads with a 1 MiB stack produce a nominal budget of roughly 300 MiB. This is not a guarantee that RSS increases by exactly 300 MiB; part of the stack may not be resident yet, and other overhead also exists.

When building a memory budget, you must also add heap, metaspace, code cache, direct memory, native library allocations, GC structures, and container headroom.

## 6. `start`, `run`, and When a Thread Terminates

Once `start()` succeeds, the thread begins executing `run()`. A thread terminates when:

- `run()` executes to the end.
- `run()` throws an unhandled exception and exits.
- Work finishes due to a cooperative stop signal designed by the application.
- Certain special runtime/OS conditions prevent the thread from continuing.

There is no safe API to forcibly stop an arbitrary Java thread mid-operation. `Thread.stop()` has long been deprecated because it can release monitors while objects are in an inconsistent state. Do not use `stop()` for lifecycle management.

A terminated thread cannot be restarted. If work needs to repeat, use a worker loop with a stop condition or an `ExecutorService`.

## 7. Interrupt as a Cooperative Stop Request Mechanism

`interrupt()` sets a thread's interrupt status or wakes up a thread in certain interruption-supporting wait operations. It does not force the thread to stop immediately.

Example worker processing a queue:

~~~java
final class Worker implements Runnable {
    private final BlockingQueue<Task> queue;

    Worker(BlockingQueue<Task> queue) {
        this.queue = queue;
    }

    @Override
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                Task task = queue.take();
                process(task);
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            releaseWorkerResources();
        }
    }
}
~~~

When `queue.take()` is interrupted, the method throws `InterruptedException` and typically clears the interrupt status. The example restores the status via `Thread.currentThread().interrupt()` and exits the loop. `finally` ensures cleanup runs when the worker stops.

### Interruption Handling Rules

- If a method can declare `InterruptedException`, usually propagate the exception to the caller so the caller can decide.
- If it cannot propagate further, restore the interrupt status after handling cleanup.
- Do not catch `InterruptedException` and ignore it if the operation needs to be stoppable.
- Do not rely on `interrupt` as the sole signal if the task invokes native APIs or libraries that do not respond to interrupts; use an appropriate cancellation contract.
- Clean up resources in `finally` or `try-with-resources`.
- Do not release connections/buffers while another operation is still using them.

A long loop that only checks interrupt at the top while executing a very long computation inside will respond slowly. Place checkpoints at safe work boundaries or split tasks into smaller chunks.

## 8. `join` and Termination Coordination

`join()` allows one thread to wait for another thread to finish:

~~~java
Thread worker = new Thread(() -> generateReport(), "report-worker");
worker.start();

worker.join();
consumeReport();
~~~

In this example, the current thread only calls `consumeReport` after `worker` finishes.

You can use `join(timeout)` for a bounded wait:

~~~java
worker.join(5_000);

if (worker.isAlive()) {
    worker.interrupt();
    worker.join(1_000);
}

if (worker.isAlive()) {
    logWarning("Worker did not stop within the deadline");
}
~~~

`join(timeout)` expiring does not stop the worker by itself. It only returns control to the caller when the wait time expires. If the worker does not respond to interruption, it can keep running and holding native resources. The application needs an explicit policy for uncooperative tasks, such as closing cancellable dependencies, marking the instance unhealthy, or letting a supervisor handle it.

`Thread.join()` can also throw `InterruptedException` if the waiting thread is interrupted. The caller must preserve or propagate interruption according to its contract.

## 9. Daemon and Non-Daemon Threads

A platform thread can be marked daemon or non-daemon.

- Non-daemon threads keep the JVM process alive; the JVM does not exit normally while non-daemon threads remain active.
- Daemon threads do not keep the JVM process alive. The JVM can exit when only daemon threads remain.
- The daemon flag should be set before `start()`.
- Daemon threads are not a deterministic cleanup mechanism.

Example:

~~~java
Thread background = new Thread(
    () -> refreshMetrics(),
    "metrics-refresh"
);
background.setDaemon(true);
background.start();
~~~

Daemon is suitable for certain background tasks that can be abandoned when the JVM exits, such as auxiliary work not required to complete. Do not use daemon threads for operations that must guarantee data writes, transaction commits, file flushes, or timely resource release.

During JVM shutdown, daemon threads can terminate without completing cleanup. If graceful shutdown is required, use a lifecycle manager, bounded shutdown hook, or explicit close mechanism; do not rely on the daemon flag.

## 10. Uncaught Exceptions and Thread Failure Monitoring

If `run()` exits due to an uncaught exception, the thread terminates and the JVM invokes the appropriate `UncaughtExceptionHandler`. You can configure a custom handler:

~~~java
Thread worker = new Thread(task, "image-worker");

worker.setUncaughtExceptionHandler((thread, error) -> {
    logger.error("Uncaught failure in " + thread.getName(), error);
});

worker.start();
~~~

The handler is useful for recording failures that unexpectedly terminate a thread. It does not automatically restart the thread or recover business state. If the thread is a pool worker, the executor may replace the worker depending on implementation and pool state.

With `ExecutorService.submit()`, exceptions from tasks are normally captured in the `Future`. Call `Future.get()` or use completion observation so failures are not missed.

## 11. Ownership and Platform Thread Lifecycle

Every thread or worker needs a clear owner. The owner is responsible for:

- Creating or receiving the thread/executor.
- Configuring name, daemon flag, handler, and required context.
- Starting or submitting tasks at the right time.
- Monitoring running tasks and errors.
- Requesting stop during component shutdown.
- Waiting for threads to terminate within a time bound.
- Cleaning up `ThreadLocal`, context, sockets, files, or connections owned by the worker.
- Preventing threads from holding references to stopped components.

If a service creates its own threads, the service usually owns them and is responsible for stopping them. If a service receives an `ExecutorService` from outside, it typically only borrows the executor and must not shut down the owner's executor. It only cancels the tasks it submitted according to its contract.

A thread can retain an object graph through:

- Stack frames and local references while a task is running.
- `ThreadLocal` values.
- Context classloader.
- `Runnable`/`Callable` or queued tasks.
- Uncaught exception handlers, thread factories, or callbacks.
- Resources held by the task such as connections and buffers.

For long-lived workers, clean up `ThreadLocal` after each task and avoid storing request context in worker fields.

## 12. Why Unbounded Platform Thread Creation Is Dangerous

If every request creates a new platform thread, thread count can grow nearly equal to the number of concurrent requests. During traffic spikes, the application must allocate native threads, stacks, and kernel metadata for huge numbers of requests.

Consequences can include:

- Increased native memory from stacks and runtime structures.
- The operating system refusing to create new threads.
- The thread scheduler having to manage many runnable threads.
- Increased context switching and run queues when many threads contend for CPU.
- Many threads waiting simultaneously on databases/sockets, increasing held resources.
- Large thread dumps that are hard to analyze.
- Slow shutdown due to waiting on many threads.
- Uncleaned `ThreadLocal` or context retaining object graphs.

A common error when thread creation fails is `OutOfMemoryError` with a message like "unable to create native thread". This does not necessarily mean the heap is full. The cause may be OS/container task/thread limits, insufficient native memory for stacks, or exhausted kernel resources.

### Using Pools and Limiting Concurrency

Thread pools reuse a bounded number of workers. Bounded queues help control the number of waiting tasks. When the pool and queue are full, the application must reject, apply backpressure, or fall back per contract.

~~~java
int workers = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    workers,
    workers,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    Executors.defaultThreadFactory(),
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

This example uses a worker count near effective CPU count as a baseline for CPU-bound tasks. Queue capacity 200 is illustrative only; benchmark and size it according to deadlines, arrival rate, and processing time. For I/O-bound work, worker count can exceed CPU count, but must be bounded by connection pools and dependency capacity.

Do not use an unbounded cached thread pool or thread-per-request for workloads whose concurrency can grow without limit without admission control.

## 13. Managing `ExecutorService` as a Lifecycle Resource

An `ExecutorService` has its own lifecycle. The component that owns the executor must stop it when the component shuts down:

~~~java
executor.shutdown();

try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
} catch (InterruptedException interrupted) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

`shutdown()` stops accepting new tasks while allowing already-submitted tasks to finish. `shutdownNow()` attempts to interrupt running tasks and returns waiting tasks that had not started; it does not guarantee every task terminates immediately.

A typical shutdown sequence includes:

1. Transition the component to `CLOSING` state.
2. Stop accepting new requests/tasks.
3. Call `shutdown()` on executors owned by the component.
4. Wait for running tasks to complete within a deadline.
5. If the deadline expires, call `shutdownNow()` and handle remaining tasks.
6. Wait an additional bounded period if needed.
7. Clean up dependent resources after workers are no longer using them.
8. Log workers that failed to stop on time.

If an executor is injected from another component, the borrower does not shut it down. The executor's owner decides when workers terminate.

### `ThreadFactory`

`ThreadFactory` standardizes the names and attributes of platform threads created by an executor:

~~~java
AtomicInteger sequence = new AtomicInteger();

ThreadFactory factory = task -> {
    Thread thread = new Thread(
        task,
        "report-worker-" + sequence.incrementAndGet()
    );
    thread.setDaemon(false);
    thread.setUncaughtExceptionHandler((t, error) ->
        logger.error("Worker failed: " + t.getName(), error)
    );
    return thread;
};
~~~

Thread names prefixed by component make thread dumps easier to read. Avoid creating high-cardinality thread names inside metrics; names can be used in logs/diagnostics, while metrics should be labeled by pool or component.

## 14. Thread Limits in the Operating System and Containers

The maximum number of platform threads is not determined by the JVM alone. It depends on multiple limits simultaneously:

- Remaining memory for native stacks and thread structures.
- OS process/user limits.
- Container cgroup pids limit.
- Kernel limits on threads/tasks.
- CPU and memory quotas.
- Background threads created by the JVM, GC, compiler, frameworks, and libraries.

On Linux, you can inspect:

~~~bash
ulimit -u
cat /proc/sys/kernel/threads-max
cat /proc/sys/kernel/pid_max
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Cgroup paths depend on the cgroup version and how the container mounts filesystems. In cgroup v2, `pids.current` shows active tasks and `pids.max` is the limit. In cgroup v1, paths and filenames may differ.

A process can hit the pids limit even when memory remains. Conversely, it can hit the memory limit due to stack/native allocations even when the pids limit still has room. Check both.

### Thread Count in `/proc`

On Linux:

~~~bash
grep '^Threads:' /proc/<PID>/status
find /proc/<PID>/task -mindepth 1 -maxdepth 1 -type d | wc -l
~~~

A process's task count generally reflects native threads and can include runtime, GC, JIT, signal handling, and worker threads. Do not expect this number to equal the exact number of business threads your application explicitly created.

## 15. Diagnosing `unable to create native thread`

When the JVM reports it cannot create a native thread, investigate in order:

1. **Thread count:** check `ThreadMXBean`, thread dumps, and `/proc/PID/status`.
2. **Pids limit:** check container `pids.current`/`pids.max`.
3. **User/process limit:** check `ulimit -u` and service manager limits.
4. **Native memory:** inspect process RSS, container memory, NMT, and stack budget.
5. **Stack size:** check `-Xss` and platform thread count; do not arbitrarily shrink stack size.
6. **Thread leak:** look for thread counts growing over time, un-shutdown executors, or stuck tasks.
7. **Thread creation burst:** look for code paths creating threads per request or retry.
8. **Dependency wait:** many workers may be waiting on databases, networks, or locks without finishing.
9. **Runtime overhead:** account for internal JVM and library threads.
10. **After fixing:** re-run peak load and confirm thread count reaches a plateau.

Do not simply raise `pids.max` or shrink `Xss` to mask a thread leak. First identify who creates threads, which threads fail to terminate, and why concurrency increases.

## 16. Observing Platform Threads with JVM Tools

### `ThreadMXBean`

`ThreadMXBean` provides current thread count, peak thread count, and total started threads in the JVM:

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

int current = bean.getThreadCount();
int peak = bean.getPeakThreadCount();
long totalStarted = bean.getTotalStartedThreadCount();

System.out.printf(
    "current=%d, peak=%d, totalStarted=%d%n",
    current, peak, totalStarted
);
~~~

These metrics are useful for detecting rising thread counts or high thread churn. Peak is the highest count since JVM startup or the last peak reset; `totalStarted` is the cumulative number of threads started in the JVM, not the number of live threads.

If the JVM supports per-thread CPU time and permissions allow, you can enable and read CPU time to distinguish CPU-consuming threads from threads mostly waiting.

### Thread Dump

Capture a thread dump using `jcmd`:

~~~bash
jcmd <PID> Thread.print -l
~~~

A thread dump shows thread names, Java states, stack traces, and some lock details. Take multiple dumps a few seconds apart to see whether threads are making progress or stuck. A single snapshot is insufficient to distinguish a thread running a long task from a hung thread.

### Java Flight Recorder

JFR can provide events for thread start/end, parking, monitor contention, CPU samples, and scheduling depending on version/configuration. It helps identify which threads are created frequently, which wait for long periods, and which stack traces consume CPU.

Combine `ThreadMXBean`, thread dumps, JFR, and OS-level metrics to understand both JVM state and native resources.

## 17. `ThreadLocal`, Context Classloaders, and Long Lifetimes

Platform threads can outlive a single request. When a worker pool reuses threads, `ThreadLocal` values can persist across tasks unless removed.

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
    new ThreadLocal<>();

void handle(Request request) {
    CURRENT.set(new RequestContext(request));
    try {
        process(request);
    } finally {
        CURRENT.remove();
    }
}
~~~

`remove()` in `finally` prevents worker threads from retaining `RequestContext` after the request finishes.

A thread's context classloader can also retain an application/plugin classloader. If a module-created thread continues running after module undeploy, the classloader and associated object graph may not be collected. On module shutdown, stop threads, cancel tasks, unregister listeners, and restore the context classloader if code modified it.

Do not let self-created threads live indefinitely just because they are waiting on a queue. Workers must have an owner, a stop condition, and a shutdown procedure.

## 18. Platform Thread Lifecycle Failure Patterns

| Failure pattern | Symptom | Cause | Mitigation |
|---|---|---|---|
| Thread leak | Thread count grows over time | Threads created without terminating or executors not shut down | Identify owner, stop workers, and bound creation |
| Thread-per-request | Thread count scales with concurrency | Each request creates a native thread | Use a bounded executor or virtual threads with downstream limits |
| Worker ignores interrupt | Shutdown waits forever | Task ignores interruption or uninterruptible native call | Design cancellation, timeouts, and dependency closing |
| ThreadLocal retention | Heap retains request/session after request ends | Missing `ThreadLocal` removal | `try`/`finally` and `remove` |
| Classloader leak | Old classloader stays alive after redeploy | Thread or context classloader retains module | Stop threads and clear references |
| Thread creation failure | `unable to create native thread` | pids/memory/user limit or too many threads | Measure OS/container limits and reduce concurrency |
| Shutdown race | Task accesses closed resources | Pool/sockets closed before workers stop | Stop accepting work, drain/cancel, then clean up |
| Abandoned daemon cleanup | Data unflushed on JVM exit | Relying on daemon threads for mandatory work | Use graceful shutdown and deadlines |

## 19. Comprehensive Example: Platform Thread Worker with Clear Lifecycle

A simple worker can use a `BlockingQueue`, interruption to stop, and `finally` for cleanup:

~~~java
public final class QueueWorker implements AutoCloseable {
    private final BlockingQueue<Task> queue;
    private final Thread thread;
    private volatile boolean closing;

    public QueueWorker(BlockingQueue<Task> queue) {
        this.queue = queue;
        this.thread = new Thread(this::runLoop, "queue-worker");
        this.thread.setDaemon(false);
        this.thread.start();
    }

    private void runLoop() {
        try {
            while (!closing && !Thread.currentThread().isInterrupted()) {
                Task task = queue.take();
                process(task);
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            releaseWorkerResources();
        }
    }

    public void submit(Task task) {
        if (closing) {
            throw new RejectedExecutionException("Worker is closing");
        }
        if (!queue.offer(task)) {
            throw new RejectedExecutionException("Worker queue is full");
        }
    }

    @Override
    public void close() {
        closing = true;
        thread.interrupt();

        try {
            thread.join(5_000);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }

        if (thread.isAlive()) {
            logWarning("Worker did not stop before deadline");
        }
    }
}
~~~

This example illustrates several principles but must be adapted for real systems:

- The constructor starts the thread immediately; for stricter lifecycle control, separate factory/start from the constructor to avoid publishing the object before full initialization.
- `submit()` and `close()` can race; production code must synchronize admission and shutdown so tasks are not accepted after closing.
- `close()` interrupts a worker waiting on the queue. If `process(task)` does not respond to interruption, the worker may remain alive past the `join` timeout.
- Define how remaining queued tasks are handled on shutdown: drain, return to caller, persist, or cancel.
- `releaseWorkerResources()` must close exactly the resources owned by the worker.
- If the worker is just part of a service, `ExecutorService` may be more appropriate than managing raw `Thread`s manually.

## 20. Platform Thread Management Checklist

- [ ] Every thread/worker has a clear owner and purpose.
- [ ] Never use `run()` instead of `start()` when concurrency is needed.
- [ ] A `Thread` object is started only once.
- [ ] Threads have recognizable names and uncaught exceptions are observed.
- [ ] Interruption is handled cooperatively; `InterruptedException` is never swallowed.
- [ ] `join` or `awaitTermination` has an appropriate deadline.
- [ ] Daemon is used only for work that can be abandoned on JVM exit.
- [ ] `ThreadLocal` is removed after each task.
- [ ] Context classloaders and listeners are cleaned up when a module stops.
- [ ] Thread pools have bounded worker counts and bounded queues.
- [ ] Total thread count includes JVM, framework, and native library threads.
- [ ] `-Xss` is accounted for in the memory budget and tested before reducing.
- [ ] Container pids limit, memory limit, and OS process limit are monitored.
- [ ] `ThreadMXBean`, thread dumps, or JFR are available for investigation.
- [ ] Shutdown stops accepting tasks, drains/cancels workers, and only then closes dependencies.
- [ ] Behavior is tested under peak load and slow dependencies.

## Conclusion

A platform thread is a Java execution thread backed by an operating-system-provided native thread. On common JVMs, this relationship is usually one-to-one, so every platform thread consumes native resources such as stack, kernel metadata, and scheduling capacity. The `Thread` object on the heap is only part of the cost.

The lifecycle must be managed from `NEW` through `start`, execution, waiting, receiving interrupts, and `TERMINATED`. Owners must have a cooperative way to stop workers, wait for termination, and clean up `ThreadLocal`, context, and held resources. Unbounded thread creation can exhaust native memory or pids limits even when the heap is not full.

Use `ThreadFactory` and bounded `ExecutorService` pools, set shutdown deadlines, monitor `ThreadMXBean` alongside OS/container metrics, and inspect thread dumps/JFR when anomalies appear. Understanding Java-to-OS mapping enables accurate thread budgeting and prevents native thread creation failures in production.
