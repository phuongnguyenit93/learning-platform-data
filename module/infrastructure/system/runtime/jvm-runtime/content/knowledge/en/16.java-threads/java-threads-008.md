# Thread Count, Operating System Limits, and Thread Creation Capacity

## 1. Why Can a JVM Not Create Unlimited Threads?

Java allows applications to create many threads, yet each thread consumes JVM, operating system, and process resources. For a platform thread, the JVM typically must create a corresponding native thread managed by the operating system scheduler. A native thread requires kernel structures, CPU state, a stack, and other runtime resources. Therefore, the maximum number of platform threads is always bounded.

When an application creates threads too fast or keeps too many alive simultaneously, creating a new thread can fail. The application may encounter `OutOfMemoryError` with the message `unable to create native thread`, an OS thread-creation error, or insufficient native memory to allocate stacks.

Thread creation capacity depends simultaneously on multiple limits:

- **JVM limits:** stack configuration, native memory, internal threads, and runtime state.
- **Process limits:** resource limits, address space, and quotas applied to the process.
- **Operating system limits:** task/thread counts, PIDs, kernel memory, stacks, and scheduler policies.
- **Container/cgroup limits:** PID/task quotas, memory limits, and CPU limits.
- **Application limits:** required thread counts, thread pools, queues, blocking I/O, and lifecycle management.

There is no single maximum thread count applicable to every Java application. Two processes on the same machine can create vastly different numbers of threads because `Xss`, heap size, native memory, existing threads, user limits, cgroups, and actual load differ.

The operational goal is not to create the maximum possible number of threads. The goal is to maintain enough concurrency to meet throughput and latency targets while staying within CPU, memory, OS task, and downstream dependency budgets.

## 2. What Resources Do Platform Threads Consume?

### 2.1. Native Threads and Runtime State

When `Thread.start()` is called on a platform thread, the JVM asks the runtime and operating system to create a native execution thread. Implementation details differ by JVM and OS, yet typically include:

- Native thread handle and operating system thread management data.
- Stack for Java and native method calls.
- Register/context state that must be saved when the scheduler switches threads.
- Thread-local runtime data, TLS, and JVM bookkeeping data.
- Synchronization structures, signals, and scheduling info.
- Auxiliary resources attached to the thread by native libraries or the application.

A thread in `WAITING` or `BLOCKED` still exists and continues occupying its underlying resources. A thread not using CPU is not free.

### 2.2. Platform Thread Stack

Each platform thread has its own stack to hold frames for method calls, local variables, and execution state. Stack size is primarily controlled via `Xss` or equivalent JVM options.

Example:

```bash
java -Xss1m -jar app.jar
```

`Xss1m` requests a stack size of roughly 1 MiB per Java thread on runtimes supporting this option. Actual size, reserve/commit behavior, and minimum bounds depend on the JVM, OS, and architecture.

A rough estimate for the stack budget is:

```text
stack budget ≈ platform thread count × configured stack size
```

For example, 800 platform threads with a 1 MiB stack size yield a nominal stack budget of about 800 MiB. This is not an exact RSS forecast: some stack regions may only be reserved up front and committed lazily as used; the OS also has guard pages, alignment, and separate overhead. Still, this multiplication helps show why increasing thread count or `Xss` can quickly exhaust native address space or memory budgets.

### 2.3. Stack Reservation Differs from Heap Allocation

The heap holds Java objects managed by the garbage collector. Thread stacks are per-thread resources and are not reclaimed by GC like ordinary heap objects.

Therefore:

- Increasing `Xmx` does not directly increase the stack/native thread budget.
- Free heap space does not guarantee the OS can create additional native threads.
- Process RSS can grow due to stacks and native memory even when heap usage is stable.
- Thread termination releases stacks and related resources according to runtime and OS mechanisms, though it does not necessarily drop RSS immediately.

When investigating thread creation failures, examine heap, native memory, process memory, and OS limits together.

### 2.4. Internal JVM Threads Also Consume Budget

Application threads are not the total threads in the process. The JVM can also create:

- Garbage collector workers and concurrent GC threads.
- JIT compiler threads.
- Service, reference handler, finalizer, or cleaner-related threads depending on the JDK.
- Signal dispatcher and runtime management threads.
- `ForkJoinPool` common workers.
- Threads from frameworks, drivers, logging, monitoring, and native libraries.

A process with 500 application threads can have a noticeably higher total native thread count. Measure total process threads rather than counting only `Thread` objects created by business code.

## 3. Where Do Thread Limits Come From?

### 3.1. Operating System Limits

The operating system manages threads as tasks schedulable by the scheduler. Maximum counts depend on kernel architecture, configuration, memory resources, and system policy.

On Linux, limits that commonly need checking include:

- `RLIMIT_NPROC`: limit on processes/tasks for the corresponding user or privilege group; on Linux, threads also count toward this task quota.
- `kernel.threads-max`: system-wide total task/thread limit.
- `kernel.pid_max`: available PID/TID identifier space.
- Kernel memory and other internal limits.
- Cgroup PID controller if the process runs in a container or systemd slice.

These values can differ across host, container, and user. Do not assume `ulimit -u` is the only limit.

### 3.2. Process and User Limits

A process may face limits on file descriptors, memory maps, address space, user task quotas, or other resources. Not every limit is directly a thread limit, yet they can cause thread creation to fail because threads require stacks, handles, or system resources.

A service running under its own user account may have different quotas from a service running under another user. Check the configuration of the exact user and exact service manager, not just the current shell.

### 3.3. Containers and Cgroups

In container environments, limits are typically enforced via cgroups. Two groups to distinguish:

- **PID controller:** limits how many tasks a cgroup and its descendants can create; threads typically count as tasks.
- **Memory controller:** limits how much memory a cgroup can use; stack/native allocations can contribute to hitting the limit.
- **CPU controller:** limits CPU time; it does not necessarily block thread creation immediately, but can make threads wait longer, grow backlogs, and extend resource lifetimes.

A container can hit `pids.max` even when the host has plenty of RAM and available PIDs. Conversely, PID quota may have headroom while a low memory limit causes stack/native memory allocation to fail.

### 3.4. Windows and Other Platforms

On Windows, thread creation depends on virtual address space, commit limits, memory pressure, process/job-object limits, and kernel resources. Do not apply Linux commands or limits to Windows.

On macOS and other Unix systems, limits on user processes/tasks, stacks, address space, and kernel resources have their own names and configuration mechanisms.

The diagnostic principle is to find the exact limit layer of the running OS, exact process, exact user, and exact container. The JVM cannot bypass an enforced OS quota.

## 4. JVM Limits and Stack Options

### 4.1. `Xss` and Platform Thread Count

Reducing stack size lowers the nominal stack budget per platform thread, potentially increasing how many threads fit within the same memory budget. However, a stack that is too small can cause deep method calls, recursion, or native call chains to trigger `StackOverflowError`.

Increasing stack size helps workloads needing deep stacks succeed, but increases potential per-thread cost. Do not shrink `Xss` just to force a process to create more threads without first checking application and library stack depth.

### 4.2. `ThreadStackSize`

HotSpot provides `XX:ThreadStackSize` to configure stack size in KB in supported environments. `Xss` is the more common way to configure Java thread stacks. How this applies to JVM-created or native-library threads can differ; check the actual flags of the running JDK.

You can inspect flags with:

```bash
java -XX:+PrintFlagsFinal -version
```

Do not assume default stack values are identical across all JDKs, OSes, CPUs, and builds. If changed, record the old value, the new value, test stack depth, and verify thread creation capacity in the deployment environment.

### 4.3. Heap Max Is Not the Native Memory Limit

`Xmx` bounds the Java heap, not the entire process memory. The process also needs metaspace, code cache, thread stacks, direct buffers, JNI allocations, GC structures, and native libraries.

A process budget must consider the whole picture:

```text
process memory ≈ Java heap
                + thread stacks
                + metaspace and code cache
                + direct/native buffers
                + JVM and library native memory
                + other mapped/resident regions
```

This is a high-level model, not an exact additive formula because reserve/commit, shared mappings, and RSS have distinct accounting. In containers, leave headroom for native memory and the OS rather than assigning nearly the entire memory limit to `Xmx`.

### 4.4. Native Memory Tracking

On HotSpot, Native Memory Tracking (NMT) can be enabled at JVM startup:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Then view a summary:

```bash
jcmd <pid> VM.native_memory summary
```

NMT helps categorize certain JVM native memory groups such as Thread, Class, Code, GC, and Compiler. NMT has overhead and does not fully track every allocation by third-party native libraries. Correlate results with RSS and cgroup/OS metrics.

## 5. Why Does Thread Creation Fail?

### 5.1. Exhausting Task/PID Quota

If a user or cgroup hits its task quota, the OS can refuse to create new threads even with free Java heap. On Linux, errors typically relate to `EAGAIN` from `pthread` creation, though the specific cause can be a quota or system resource.

Signs:

- Process thread count or `pids.current` approaches `pids.max`.
- Other processes under the same user/cgroup also hit task creation failures.
- JVM reports `unable to create native thread`.
- After-GC heap may remain stable.

### 5.2. Exhausting Memory or Native Address Space

New threads require stacks and management structures. If memory, commit limit, or address space is insufficient, the OS can refuse allocation.

Signs:

- RSS or cgroup memory approaches the limit.
- Native memory grows with thread count.
- Heap usage is not necessarily high.
- `VM.native_memory summary` shows the `Thread` category growing if NMT is enabled.
- OS/container logs may record OOM or memory pressure.

### 5.3. Thread Leaks or Uncontrolled Thread Creation

A thread leak happens when threads fail to terminate or lack lifecycle management, causing live thread count to grow over time.

Common causes:

- Creating a new thread per request without concurrency limits.
- Creating a new executor per request or per task.
- Threads stuck on I/O, locks, or indefinite waits.
- Scheduled tasks or workers never shut down.
- Libraries spawning background threads while the app fails to close resources.
- Unbounded task queues where workers cannot keep up.
- Retry storms spawning extra concurrent workers or tasks.

Continuously rising thread counts warrant investigation, yet you must identify which threads, which states, and who creates them before concluding a leak.

### 5.4. Distinguishing Thread Creation Failures from `StackOverflowError`

These failures have different causes:

| Symptom | Meaning |
|---|---|
| `OutOfMemoryError: unable to create native thread` | JVM cannot create more native threads due to resource limits or quotas |
| `StackOverflowError` | A single thread exhausted its own stack, usually due to recursion or excessive call depth |
| `OutOfMemoryError: Java heap space` | Cannot allocate objects in the Java heap |
| Container OOM-killed | Cgroup/host can terminate the process for exceeding memory limits; JVM may not have time to throw a Java exception |

Lowering `Xss` can raise the theoretical thread limit under a memory budget, yet increases `StackOverflowError` risk. Raising `Xss` reduces stack overflow risk while lowering capacity for many platform threads. Address the actual root cause.

## 6. Thread Count, Active Threads, and Concurrency Are Not the Same

A process having 1,000 threads does not mean 1,000 threads are doing useful work. Distinguish:

- **Thread count:** number of threads existing in the process/JVM at a snapshot.
- **Active/runnable threads:** threads currently running or ready to run per JVM/OS representation.
- **Blocked threads:** threads waiting on monitors or synchronization resources.
- **Waiting/parked threads:** threads waiting on conditions, queues, timers, or signals.
- **Concurrent task count:** number of application tasks actively in flight.
- **CPU parallelism:** number of threads that can genuinely execute simultaneously on granted cores.

Many threads waiting on I/O can produce high thread count with low CPU. Many runnable threads on few cores can cause context switches, CPU contention, and rising latency.

`Thread.State.RUNNABLE` does not reliably distinguish a thread running on a core from one waiting for the scheduler. Check CPU time, OS thread states, and profilers to see actual activity.

## 7. Thread Pools to Control Platform Thread Counts

### 7.1. Why Not Create a Thread per Request?

Simple yet dangerous approach:

```java
void handle(Request request) {
    new Thread(() -> process(request)).start();
}
```

If traffic spikes, every request creates a native thread. Thread count, stack memory, and context switching can surge unchecked. Once the OS refuses thread creation, requests fail en masse.

A thread pool reuses a bounded group of workers. Tasks are placed in a queue and workers process them according to configured capacity.

### 7.2. Fixed Thread Pools and Queue Limits

`Executors.newFixedThreadPool(n)` bounds worker count, yet uses an unbounded queue. If producers consistently outpace consumers, the queue can grow without bound and retain many request/task objects in the heap.

Thus, bounding threads without bounding the queue can still cause memory pressure and rising latency.

### 7.3. Using `ThreadPoolExecutor` with a Bounded Queue

Example:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedWorkerPool {
    private final ThreadPoolExecutor executor =
        new ThreadPoolExecutor(
            8,
            16,
            30,
            TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(200),
            new ThreadPoolExecutor.AbortPolicy()
        );

    public void submit(Runnable task) {
        executor.execute(task);
    }

    public void shutdown() {
        executor.shutdown();
    }
}
```

The example configures core size 8, max size 16, and a queue holding up to 200 tasks. These are illustrative values, not universal recommendations.

When both workers and the queue are full, `AbortPolicy` throws `RejectedExecutionException`. The application must handle rejection per contract: return an appropriate error, perform bounded retries, shed load, or apply backpressure.

Other rejection policies have distinct semantics. `CallerRunsPolicy` can create backpressure by making the submitting thread run the task, yet can spike caller latency and cause deadlocks if misused in a call chain.

### 7.4. Pool Sizing Depends on Workload Type

For CPU-bound workloads, useful worker counts are typically near granted CPUs, though measurements must account for GC, JIT, runtime threads, and other work. For I/O-bound workloads, more concurrent tasks than cores may be needed because most time is spent waiting, yet limits must reflect latency, connection pools, remote service quotas, and memory budgets.

Do not use one universal formula for every system. Measure throughput, queue wait, service time, CPU utilization, context switches, timeouts, and rejection rates to tune.

### 7.5. Executors Need Lifecycle Management

Executors should be created at service/application scope and closed when the component shuts down, rather than creating a new pool per request.

Example of shutting down with a wait:

```java
executor.shutdown();
if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
```

After `shutdownNow()`, running tasks must respond to interruption to exit. Not all tasks stop instantaneously; I/O handlers and long loops need explicit cancellation design.

## 8. How Do Virtual Threads Change the Thread Capacity Problem?

### 8.1. Virtual Threads Are Not Equivalent to Platform Threads

Since Java 21, virtual threads are a standard feature. A virtual thread is a lightweight Java thread managed by the JVM that can be mounted onto a carrier platform thread to run. Many virtual threads can share a smaller pool of carrier threads.

When a virtual thread performs a blocking operation supported by the JVM for unmounting, the carrier thread can be freed for another virtual thread. This allows handling workloads with many I/O-waiting tasks without creating one native thread per task.

Virtual threads still have their own logical stack/state, yet do not hold an OS thread for their entire lifetime. How stacks are stored and mounted/unmounted is a JDK implementation detail.

### 8.2. Virtual Threads Do Not Make System Resources Infinite

Virtual threads reduce platform thread overhead for many workloads, yet do not eliminate limits on:

- CPU cores and CPU quotas.
- Heap holding objects/task state.
- Sockets, file descriptors, and connection pools.
- Remote service concurrency limits.
- Database connections and transaction capacity.
- Native calls or blocking operations that cannot unmount in certain cases.
- Memory and scheduling overhead of very large virtual thread counts.

Creating millions of virtual threads can be feasible in some workloads, yet that does not mean opening millions of database connections or running millions of parallel CPU computations is sensible.

### 8.3. Limit Concurrency at the Dependency, Not via a Platform Thread Pool

With virtual threads, the typical model is creating one virtual thread per independently-scoped task, then bounding scarce resources using semaphores, connection pools, or bulkheads.

Example:

```java
import java.util.concurrent.Semaphore;

public final class RemoteService {
    private final Semaphore permits = new Semaphore(40);

    public String call(String request) throws InterruptedException {
        permits.acquire();
        try {
            return invokeRemote(request);
        } finally {
            permits.release();
        }
    }

    private String invokeRemote(String request) {
        // Replace with actual HTTP/database call.
        return "response";
    }
}
```

The semaphore caps concurrent calls to the dependency at 40 in this example. Real limits should be based on the dependency's quota, latency, and throughput. With virtual threads, tasks exceeding the cap can wait for a permit without occupying a platform thread during the wait.

### 8.4. CPU-Bound Tasks Remain Core-Limited

Virtual threads best suit many blocking/I/O-bound tasks. For CPU-bound tasks, adding virtual threads creates no extra compute capacity. Thousands of CPU tasks competing over a few cores can increase scheduling overhead and latency.

Use an executor with appropriate parallelism for CPU work; use virtual threads to represent many independent waiting tasks when the architecture fits.

### 8.5. Pinning and Native/Blocking Operations

Some situations can keep a virtual thread attached to its carrier while blocking, depending on the JDK version and operation type. `synchronized`/native interactions have changed across JDK releases; do not apply one old JDK's pinning rule to every newer JDK.

When using virtual threads, check version-specific documentation, JFR, and virtual-thread-aware thread dumps for pinning or carrier starvation. Do not casually use `synchronized` or native calls around long blocking sections without measuring impact.

## 9. Measuring Thread Count with the Java Management API

### 9.1. `ThreadMXBean`

Java provides `ThreadMXBean` to observe JVM thread counts:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

public final class ThreadMetrics {
    public static void print() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        System.out.printf(
            "live=%d, peak=%d, totalStarted=%d, daemon=%d%n",
            bean.getThreadCount(),
            bean.getPeakThreadCount(),
            bean.getTotalStartedThreadCount(),
            bean.getDaemonThreadCount()
        );
    }
}
```

Metrics:

- `getThreadCount()`: number of live threads in the JVM at the time of reading.
- `getPeakThreadCount()`: highest live thread count since JVM startup or last peak reset.
- `getTotalStartedThreadCount()`: total number of threads started in the JVM.
- `getDaemonThreadCount()`: number of live daemon threads.

These figures are snapshots and can change immediately after reading. `ThreadMXBean` does not necessarily include every native thread created by native libraries that the JVM does not manage as a Java thread. On JDKs with virtual threads, this API primarily monitors platform threads and is not a complete inventory of all virtual threads; use virtual-thread-aware tools, JFR, or application metrics for virtual thread counts.

### 9.2. Comparing Thread Counts Over Time

A single snapshot is not enough to identify a thread leak. Collect periodically:

- Live thread count.
- Peak thread count.
- Total started thread count.
- Thread count by name or group.
- Thread state distribution.
- CPU time and stack traces when needed.

If total started grows rapidly while live count is stable, the application may be creating and terminating threads continuously. If live count climbs steadily, look for groups of threads that never terminate or executors created repeatedly.

### 9.3. Thread Names Aid Investigation

Use a `ThreadFactory` to assign structured names:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class NamedThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger();
    private final String prefix;

    public NamedThreadFactory(String prefix) {
        this.prefix = prefix;
    }

    @Override
    public Thread newThread(Runnable task) {
        return new Thread(task, prefix + "-" + sequence.incrementAndGet());
    }
}
```

Names like `payment-worker-1` or `report-scheduler-2` help pinpoint thread creation sources in thread dumps and monitoring. Do not put sensitive data or request payloads in thread names.

## 10. Diagnosing Thread Capacity with Runtime and OS Tools

### 10.1. Taking a Thread Dump

On HotSpot:

```bash
jcmd <pid> Thread.print -l
```

Or:

```bash
jstack -l <pid>
```

Thread dumps show:

- Thread names and IDs.
- Java states.
- Stack traces and call paths.
- Monitors awaited or held.
- Certain native thread and lock details depending on the runtime.

Count threads by name and state. If many threads wait on one dependency or one lock, the cause may be a downstream bottleneck rather than solely an OS limit.

### 10.2. Checking Linux

Common commands:

```bash
# Number of threads/tasks belonging to the process
ps -o nlwp= -p <pid>

# Total threads in the process and state
grep -E 'Threads|VmRSS|VmSize' /proc/<pid>/status

# cgroup v2 PIDs
cat /proc/<pid>/cgroup
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max

# Current user limit in shell
ulimit -u

# System-wide task limits
cat /proc/sys/kernel/threads-max
cat /proc/sys/kernel/pid_max
```

In cgroup v1, PID controller paths differ; with systemd/container runtimes, the cgroup may reside in a subdirectory. Identify the process's actual cgroup before reading quota files. `ulimit -u` in a shell does not necessarily reflect service limits enforced by systemd.

### 10.3. Checking Windows

Process thread counts can be viewed in PowerShell:

```powershell
$process = Get-Process -Id <pid>
[pscustomobject]@{
    Id = $process.Id
    ProcessName = $process.ProcessName
    ThreadCount = $process.Threads.Count
    Handles = $process.Handles
    WorkingSet64 = $process.WorkingSet64
}
```

The `Threads` property is a snapshot collection of the process's threads; count its elements for the thread count. Combine with Event Viewer, Performance Monitor, and Job Object/service configuration details if quotas apply to the process.

### 10.4. Correlating with Native Memory

If thread count and RSS increase, use NMT when enabled from JVM startup:

```bash
jcmd <pid> VM.native_memory summary
```

Monitor the `Thread` category and other categories. NMT does not replace OS memory metrics; correlate with RSS, cgroup memory, and process limits.

### 10.5. JFR

JFR can record events for thread lifecycle, parking, monitor contention, CPU load, and execution samples depending on JDK/configuration.

Start a recording:

```bash
jcmd <pid> JFR.start name=thread-capacity settings=profile duration=60s filename=thread-capacity.jfr
```

View summary:

```bash
jfr summary thread-capacity.jfr
```

Print events if present in the recording:

```bash
jfr print --events jdk.ThreadStart,jdk.ThreadEnd,jdk.ThreadPark,jdk.JavaMonitorEnter thread-capacity.jfr
```

Event names and default settings can differ across JDKs. JFR helps detect frequent thread starts/ends, parks, and contention; thread dumps and OS metrics are still needed to understand quotas or native resources.

## 11. System Design to Avoid Thread Exhaustion

### 11.1. Bound Concurrency and Queues

Bounding worker count is insufficient if queues are unbounded. A resilient system should consider:

- Maximum worker count.
- Queue capacity.
- Queue wait time and task deadlines.
- Rejection policy.
- Backpressure to producers.
- Timeouts and cancellation.
- Concurrency limits for databases, HTTP clients, and remote services.

Larger queues hold more tasks and request objects longer, increasing heap live set and latency. Queues should be sized for processing capacity and SLAs, not merely to avoid rejections.

### 11.2. Bulkheads for Dependencies

Each dependency can have its own limit. Use separate semaphores or pools to prevent one slow service from consuming all application workers.

For example, database requests can be bounded by a connection pool; calls to another HTTP service can use a separate semaphore. Avoid creating many threads waiting for permits without timeouts or cancellation.

### 11.3. Timeouts and Cancellation

A thread stuck indefinitely still occupies a stack and other resources. Every operation that can wait should have an appropriate timeout:

- Socket connect/read timeouts.
- Database query timeouts.
- Queue poll/take with deadlines where suitable.
- Lock acquisition timeouts if semantics permit.
- Task deadlines and cancellation propagation.

Interrupt is a cooperative signal. Code must handle `InterruptedException` properly, typically restoring interrupt status if the exception cannot be propagated to the caller.

### 11.4. Avoid Creating Executors per Request

Executors and schedulers should have clear lifecycles. Creating pools per request or per temporary object can grow thread counts faster than tasks finish.

Create them at application/service scope, name workers, configure queues/limits, export metrics, and shut down when the component terminates.

### 11.5. `ThreadLocal` and Thread Lifecycles

`ThreadLocal` can retain objects for the lifetime of a worker thread. With long-lived pool threads, `ThreadLocal` values can persist across many tasks unless cleared at the right time.

Call `remove()` in `finally` when values belong to a single task:

```java
try {
    requestContext.set(context);
    processRequest();
} finally {
    requestContext.remove();
}
```

`ThreadLocal` retention is typically a heap/live-set issue, yet can also increase memory pressure in high-thread-count processes. Virtual threads have different lifecycles from platform workers, though you should still avoid retaining large data longer than needed.

## 12. Workflow for Investigating Thread Creation Failures

When the JVM reports it cannot create native threads, proceed in order:

1. **Record the exact error:** exception, timestamp, JVM version, PID, and OS/container logs near the failure time.
2. **Measure JVM thread counts:** use `ThreadMXBean`, thread dumps, and existing metrics.
3. **Group threads:** by name, state, and stack; find executors, schedulers, or libraries creating threads.
4. **Check creation/termination rates:** compare live count, peak count, and total started.
5. **Check stack budget:** record `Xss`, `ThreadStackSize`, and estimate total platform threads.
6. **Check OS quotas:** Linux `RLIMIT_NPROC`, `threads-max`, `pid_max`, cgroup `pids.current`/`pids.max`; or equivalent limits on other OSes.
7. **Check memory:** heap, RSS, cgroup memory, NMT `Thread`/native categories, address space, and commit limits.
8. **Inspect thread behavior:** are threads blocked, parked, deadlocked, or waiting indefinitely on I/O?
9. **Inspect queues and dependencies:** are producers faster than consumers? Are remote services or connection pools congested?
10. **Fix root cause and verify:** bound concurrency, queues, timeouts, lifecycles, or stack settings; rerun the same workload and monitor.

Do not merely raise `Xmx` or lower `Xss` to make the error disappear. Identify which limit was hit and why the application needs that many threads.

## 13. Choosing a Concurrency Model

| Workload type | Typically suitable model | Limits to manage |
|---|---|---|
| CPU-bound, short tasks | Platform thread pool with bounded parallelism | CPU cores/quota, queue |
| Blocking I/O, many independent tasks | Virtual threads or async I/O | Connections, remote quotas, heap/task state |
| Periodic background tasks | Appropriately sized scheduled executor | Scheduler count, execution time, overlap |
| Batch processing | Bounded worker pool and bounded queue | Queue capacity, batch size, backpressure |
| Tasks requiring sequential order | Single-thread executor or serial executor | Queue size, task deadlines |
| Non-thread-safe native library | Bounded pool or serialization per API | Library limits and locks |

This is a starting point, not a rigid formula. Choose models based on semantics, blocking behavior, CPU budget, memory, dependency capacity, and latency requirements.

## 14. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| Free heap means you can always create more threads | Threads need stacks and native/OS resources; quotas may already be exhausted |
| A `WAITING` thread consumes no resources | It still holds a stack, native thread, and related references |
| `Xmx` determines the maximum thread count | Thread count also depends on stacks, native memory, and OS limits |
| Lowering `Xss` is always a good way to raise thread count | Small stacks increase the risk of `StackOverflowError` |
| Fixed thread pools protect all memory | `newFixedThreadPool` uses an unbounded queue; the queue can retain many objects |
| Virtual threads make concurrency infinite | CPU, heap, sockets, databases, and remote quotas remain finite |
| `RUNNABLE` means the thread is using CPU | The thread may be waiting for the scheduler; measure CPU time/OS state |
| Java thread count equals OS thread count | Virtual threads can mount/unmount on carrier platform threads |
| Raising thread pool size always boosts throughput | Too many workers can increase context switches, contention, and downstream overload |
| Stable thread count proves there is no issue | Thread churn can be high even when live count is flat; check total started and start/end rate |

## 15. Takeaways

The number of platform threads a JVM can create depends simultaneously on stack size, native memory, process/user quotas, OS task limits, cgroup PID/memory limits, and existing runtime threads. Free heap does not guarantee more native threads can be created. Waiting threads still hold resources; a process also contains many internal threads beyond application-created workers.

Control concurrency with bounded executors, bounded queues, rejection/backpressure, timeouts, and clear lifecycles. For blocking workloads with many independent tasks, virtual threads can cut platform thread costs, yet you must still bound CPU, connections, file descriptors, and remote dependencies.

When investigating, combine `ThreadMXBean`, thread dumps, JFR, NMT, and OS/container metrics. Distinguish native thread creation failures from `StackOverflowError`, heap exhaustion, and container OOM-kills. Change `Xss`, pool sizes, or quotas only after pinpointing the exact limit and re-measuring under representative load.
