# Detecting Thread Leaks and Native Thread Creation Failures

A platform thread in Java is bound to a real operating system thread. When an application creates too many platform threads, each thread can consume stack memory, native bookkeeping, kernel task resources, and management objects on the heap. Uncontrolled thread growth increases context switching, CPU contention, and memory usage, and can eventually prevent the JVM from creating additional threads.

A common error is `java.lang.OutOfMemoryError: unable to create native thread`. This message does not necessarily mean the Java heap is full. The JVM may fail to create a native thread because the process/container hit an OS PID or task limit, ran out of native memory/stack capacity, lacked virtual address space, or hit another system resource limit.

To remediate properly, distinguish thread leaks from thread pools intentionally holding idle workers, thread starvation, and deadlocks. Then combine `ThreadMXBean` metrics, thread dumps, JFR, NMT, process/thread counts, container PID limits, and native memory measurements to pinpoint both the thread creation source and why new threads cannot be created.

This lesson sits within **RUNTIME_RESOURCE_MANAGEMENT**: managing CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; controlling allocation/reclamation lifecycles, timeouts, and load limits; and monitoring JVM/container metrics to resolve bottlenecks or leaks. The focus here is managing platform thread lifecycles, budgeting threads, and investigating native thread creation errors.

## 1. What Resources Do Platform Threads Consume?

A platform thread is a Java thread mapped to an operating system thread. On modern systems, creating a platform thread usually requires a corresponding kernel task/thread and accompanying runtime/native structures.

Each platform thread can consume:

- **Stack:** memory serving call frames, local variables, and function calls. Default size depends on JVM, OS, and options like `-Xss`.
- **Native thread resources:** thread management structures, scheduler state, thread-local storage, and runtime/OS-allocated resources.
- **Heap objects:** the `Thread` object, tasks, contexts, `ThreadLocal`, queue entries, and application objects referenced by the thread.
- **Kernel resources:** task/PID slots, kernel stack/bookkeeping, scheduling metadata, and OS resources.
- **Indirect resources:** sockets, connections, buffers, request payloads, or locks held while running/waiting.

Not all of the stack is committed into RAM upon thread creation. Part may be reserved upfront and become resident only as used. Thus, multiplying thread count by `-Xss` is only a stack/capacity budget estimate, not an exact RSS measurement.

A thread waiting on I/O still consumes its stack and attached resources. If an application spawns tens of thousands of platform threads waiting on a slow service, CPU may still look low while native memory and OS task counts climb sharply.

## 2. What Is a Thread Leak?

A thread leak occurs when an application creates new threads without terminating them or releasing thread lifecycles after the work or owning component finishes. Live thread count grows with requests, component initializations, reloads, or uptime without settling at a reasonable steady state.

Common examples:

- Spawning `new Thread(...)` per request where threads wait indefinitely or loop without a stop condition.
- Creating an `ExecutorService` or scheduler per request/component without calling shutdown when the component ends.
- Spawning a new background thread on every reconnect or retry.
- Consumer threads getting stuck waiting on queues, sockets, or dependencies with no timeout.
- Threads stuck in polling or retry loops without backoff or cancellation mechanisms.
- A library creating background threads while the application neglects to invoke its close/stop API.

A thread leak does not always spike thread counts immediately. One thread created per reload can make thread count climb slowly yet continuously. What matters is comparing thread counts against expected components/workloads and observing whether counts drop or plateau after load subsides.

### 2.1. Thread Leaks vs. Idle Thread Pools

Thread pools are designed to keep a set of workers long-lived and reuse them. Workers in `WAITING` or `TIMED_WAITING` waiting for new tasks are not automatically a leak.

A healthy pool typically shows:

- Worker count not exceeding the configured maximum.
- Thread count stabilizing after warm-up.
- Bounded queue capacity and an explicit full-queue policy.
- Tasks finishing or cancelling on timeout.
- Pool shutting down when its owning component terminates.

A clearer sign of a leak is when each creation of a client, scheduler, or component spawns a new group of threads, yet after closing the component the thread count never drops or none of those groups terminate.

### 2.2. Thread Leaks vs. Thread Starvation

Thread starvation occurs when workers are alive yet unable to make useful progress because they wait on a condition, lock, or another task. For example, all workers in a pool call `Future.get()` waiting on subtasks submitted to the very same pool; subtasks sit in the queue with no idle worker left to run them.

Thread starvation can halt processing even when thread count is flat. Thread leaks are primarily a lifecycle/thread-count issue; starvation is a capacity and task-dependency issue. Both can happen together.

### 2.3. Thread Leaks vs. Deadlocks

A deadlock is a resource-wait cycle where threads in the cycle cannot make progress. A thread leak needs no lock cycle; threads can simply be forgotten, wait forever on sockets, or loop infinitely.

Thread dumps and `ThreadMXBean.findDeadlockedThreads()` help detect certain deadlocks. Finding no deadlocks does not prove there is no thread leak or starvation.

## 3. Common Causes by Thread Creation Source

| Thread creation source | Common mistake | How to control |
|---|---|---|
| `new Thread()` | Spawned per request without stopping | Use bounded executors, manage lifecycles |
| `newCachedThreadPool()` | Can expand workers enormously when tasks arrive fast or block | Use pools with explicit maximums and bounded queues |
| `newFixedThreadPool()` | Fixed worker count, yet unbounded default queue | Configure `ThreadPoolExecutor` with bounded queue |
| `newSingleThreadExecutor()` | Single worker, yet unbounded default queue | Bound backlog and handle overload |
| `newScheduledThreadPool()` | Repeatedly creating schedulers or keeping unneeded scheduled tasks | Use a single clearly owned scheduler, cancel tasks, and shut down |
| HTTP/database clients | Creating clients/pools per request or failing to close clients | Reuse clients, close on component stop |
| Message consumers | Consumer threads held during shutdown or reconnect | Use timeouts, interrupt/cancel, and lifecycle hooks |
| Retry/polling loops | Infinite loops with no backoff or stop condition | Use schedulers/queues, deadlines, and cancellation |
| Frameworks/agents | Background threads spawned on every initialization | Check close APIs and thread counts by name |

`Executors.newFixedThreadPool(n)` caps worker count but uses an unbounded queue by default. Thus it avoids spawning unbounded workers yet can still inflate heap as queued tasks accumulate. `newCachedThreadPool()` uses a mechanism that can spawn additional workers on demand without a small application-specified cap; if tasks block for long periods, thread counts can grow very high.

Not every thread created by a library is a leak. Identify the owning component, expected count, idle timeout policy, and shutdown behavior.

## 4. Managing `ExecutorService` Lifecycle

The executor owns its worker threads. The component creating an executor must close it when no longer needed.

Example creating a pool with bounded workers and queue:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

final class WorkerPool implements AutoCloseable {
    private final ThreadPoolExecutor executor;

    WorkerPool(int workers, int queueCapacity) {
        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory factory = task -> {
            Thread thread = new Thread(
                    task, "report-worker-" + sequence.incrementAndGet());
            thread.setDaemon(false);
            return thread;
        };

        this.executor = new ThreadPoolExecutor(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                factory,
                new ThreadPoolExecutor.AbortPolicy()
        );
    }

    void submit(Runnable task) {
        executor.execute(task);
    }

    @Override
    public void close() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    System.err.println("Worker pool did not stop completely");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

This pool has fixed workers, a bounded queue, and thread names easy to spot in thread dumps. When the queue fills, `AbortPolicy` rejects tasks with `RejectedExecutionException`; callers must handle it per business logic, such as returning an overload error or applying backpressure.

`shutdown()` stops accepting new tasks while letting already-submitted tasks finish. `shutdownNow()` attempts to interrupt running workers and returns unstarted tasks; it cannot force tasks that ignore interrupts to stop. Therefore, tasks need timeouts and must cooperate with interruption/cancellation.

This example implements `AutoCloseable` so the owning component can manage it via `try-with-resources` or a lifecycle framework. In long-lived servers, invoke `close()` in the component/application shutdown hook rather than closing the pool after each request.

### 4.1. Do Not Create Executors per Request

Dangerous pattern:

~~~java
void handleRequest(Request request) {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    executor.submit(() -> process(request));
    // Executor never shut down.
}
~~~

Every request creates a new executor and worker thread. Without shutdown, workers outlive requests; thread count and native resources grow with traffic.

Create executors at application/component scope with explicit names and limits, then reuse them. If isolation by tenant or task type is needed, use pools/permits with appropriate quotas rather than spawning unbounded per-tenant pools.

### 4.2. `ThreadFactory` and Traceability

A custom `ThreadFactory` names threads by component and sequence. Names like `http-client-3`, `report-worker-2`, and `scheduler-cleanup-1` make it easy to group threads in dumps and recognize which pool created them.

Never put user IDs, request IDs, or sensitive data in thread names. Thread names should stay stable and low-cardinality to support operations.

Daemon threads are not a fix for thread leaks. The JVM can exit when only daemon threads remain, yet daemons still consume resources while the JVM runs and can be terminated on process exit without completing cleanup.

## 5. Managing `ScheduledExecutorService`

Schedulers typically live long to run periodic tasks. Never create a new scheduler every time a job is registered or a request arrives.

~~~java
ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);
scheduler.setRemoveOnCancelPolicy(true);
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
~~~

`setRemoveOnCancelPolicy(true)` removes cancelled tasks from the delayed-work queue instead of retaining them until their deadline. Shutdown policies must match business needs so periodic tasks do not keep running beyond the component lifecycle.

When closing the scheduler, call `shutdown()` and wait with a deadline; if tasks do not finish, interrupt via `shutdownNow()` and handle cancelled tasks. Periodic tasks need timeouts, exception handling, and must never create new schedulers inside each execution.

## 6. Patterns That Retain Threads Unintentionally

### 6.1. Unbounded I/O Waits Without Timeouts

Threads can stay alive indefinitely waiting on sockets, HTTP responses, or database connections. Thread counts rise when dependencies slow down and incoming requests keep creating workers.

Configure timeouts at appropriate layers:

- Connect timeout when establishing connections.
- Read/response timeout when waiting for data.
- Connection/request acquire timeout when waiting for pool slots.
- Overall deadline for the entire operation.
- Shutdown timeout so workers do not hang application termination indefinitely.

Timeouts must apply to both clients and work-management layers. Setting only socket timeouts while letting tasks wait indefinitely in queues can still grow backlog and heap.

### 6.2. Loops Without Stop Conditions

Threads running polling or consumer loops require a shutdown signal:

~~~java
final class Poller implements Runnable {
    private volatile boolean running = true;

    @Override
    public void run() {
        while (running && !Thread.currentThread().isInterrupted()) {
            pollOnce();
        }
    }

    void stop() {
        running = false;
    }
}
~~~

If `pollOnce()` can wait long, it needs a timeout or an interruptible API. Flipping `running` alone will not wake a thread blocked indefinitely. When stopping the component, call `stop()`, send an interrupt if appropriate, and wait for termination within a bounded time.

### 6.3. `ThreadLocal` on Shared Workers

`ThreadLocal` attaches values to threads. In pools, workers are reused so values can persist across tasks. If values retain large objects, request contexts, or classloaders, heap grows and resources stay pinned longer than expected.

Place cleanup in `finally`:

~~~java
try {
    requestContext.set(context);
    processRequest();
} finally {
    requestContext.remove();
}
~~~

This is primarily a heap/object retention and classloader retention risk rather than directly increasing thread counts. Still, long-lived thread pools paired with unremoved `ThreadLocal`s can look like memory leaks or leak stale request contexts.

## 7. Platform Thread Budgeting

Do not choose thread counts solely from CPU core counts. Platform threads are also constrained by native memory, OS task limits, cgroup PID limits, connection counts, and pending work.

A budget should account for:

1. JVM background threads: GC, JIT, signal, service, and other internal threads.
2. Framework/agent threads: HTTP server, telemetry, logging, metrics, and libraries.
3. Application worker pools: requests, consumers, schedulers, batch, and background jobs.
4. Client threads: HTTP, database, broker, DNS, or networking libraries.
5. Headroom for bursts, shutdown, and operational tasks.

The total cap can be modeled by constraints:

\[
\text{Platform thread cap}
\le
\min(
\text{OS/cgroup task capacity},
\text{native memory capacity},
\text{application concurrency budget}
)
\]

This is a planning model, not a formula predicting an exact maximum thread count. OS/cgroup capacity is shared with other processes and threads; per-thread memory varies by stack usage, native allocators, and workload.

### 7.1. Estimating Stack Budget

A rough estimate:

\[
\text{Stack reservation budget}
\approx
\text{Platform thread count}
\times
\text{Configured stack size}
\]

For example, 300 platform threads with a 1 MiB stack size yield roughly 300 MiB of nominal stack reservation. Actual resident/committed amounts can be lower or vary with stack usage and OS.

`-Xss` configures stack size for platform threads on HotSpot:

~~~bash
java -Xss1m -jar service.jar
~~~

Lowering `-Xss` reduces per-thread stack reservation while increasing the risk of `StackOverflowError`. Never use this to hide thread leaks or bypass OS task limits. First bound thread counts and locate thread creation sources.

### 7.2. Reserving Threads for Essential Operations

Do not allow consumers or background jobs to consume the entire platform thread budget. Reserve capacity for:

- Critical requests and health/management endpoints.
- GC/JVM service threads and runtime operations.
- Shutdown hooks, telemetry, and recovery tasks.
- Connections/workers needed for the system to shed load or recover from congestion.

Not all internal JVM threads live inside application-managed pools. Therefore, the application budget must remain well below OS/container limits with headroom.

## 8. The `unable to create native thread` Error

Common message:

~~~text
java.lang.OutOfMemoryError: unable to create native thread:
possibly out of memory or process/resource limits reached
~~~

This message indicates the JVM could not create a new native thread. Causes can include:

- Insufficient native memory to allocate stacks or thread structures.
- Container hitting `pids.max` or task limits.
- User/process hitting `RLIMIT_NPROC` on Linux.
- System hitting `kernel.threads-max` or related PID/task limits.
- Constrained virtual address space or memory commit limits.
- Too many existing threads, including threads created by other processes under the same user/container.
- Stack configuration too large relative to the memory budget.

The heap may still have plenty of free space when this error happens. Raising `Xmx` when native memory or PID limits are exhausted can worsen the situation by shrinking memory left for threads and native resources.

### 8.1. Container PID/Task Limits

On Linux, the cgroup PID controller bounds tasks inside a cgroup. `pids.max` is the task ceiling; `pids.current` shows active tasks. Threads count as tasks in the cgroup, so a container can hit the PID limit even with a single Java process if that process spawns too many threads.

Example cgroup v2 check:

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
~~~

Actual paths may differ if the process sits inside a child cgroup or different cgroup mount layout. Locate the container's cgroup rather than assuming root paths always apply.

If `pids.current` nears `pids.max`, inspect JVM thread counts and other processes in the same cgroup. `pids.events` may record PID-limit rejections depending on kernel/cgroup version.

### 8.2. User and Kernel Process/Thread Limits

On Linux, inspect limits of the user running the JVM:

~~~bash
ulimit -u
cat /proc/<pid>/limits
~~~

`ulimit -u` reflects the user's `RLIMIT_NPROC` process/task limit in the current shell; actual limits of a running process may need reading from `/proc/<pid>/limits`. Enforcement can have exceptions depending on user privileges/capabilities and system configuration.

Check host-wide limits:

~~~bash
cat /proc/sys/kernel/threads-max
cat /proc/sys/kernel/pid_max
~~~

`threads-max` relates to maximum system threads; `pid_max` is the allocatable PID space. These are host-level limits and do not replace cgroup limits. Never raise these sysctls in production without understanding host scope and impact.

### 8.3. Memory and Stacks

Creating threads requires native resources and stacks. If container memory nears its limit, the JVM may fail to allocate stacks even while PID slots remain. Conversely, the system can reject threads due to PID limits even with memory available.

Cross-check:

- RSS and container memory current/limit.
- NMT `Thread` category.
- Platform thread count and `-Xss` setting.
- Native memory, direct buffers, metaspace, and code cache.
- OS/cgroup PID counters and process limits.

Do not inspect heap used alone. Heap can look flat while stack/native memory climbs with thread count.

## 9. Diagnosing with `ThreadMXBean`

`ThreadMXBean` provides current thread count, peak thread count, total threads started, and daemon thread count. These counters reveal growth trends over time.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();

System.out.println("live=" + bean.getThreadCount());
System.out.println("peak=" + bean.getPeakThreadCount());
System.out.println("startedTotal=" + bean.getTotalStartedThreadCount());
System.out.println("daemon=" + bean.getDaemonThreadCount());
~~~

Meaning:

- `getThreadCount()`: live threads at sampling time.
- `getPeakThreadCount()`: highest live thread count since JVM startup or last peak reset.
- `getTotalStartedThreadCount()`: total threads created since JVM startup.
- `getDaemonThreadCount()`: live daemon threads.

If `startedTotal` climbs quickly while `live` stays steady, the application may be creating and terminating threads frequently; this is not necessarily a leak yet causes overhead. If both `live` and `peak` climb across comparable load intervals, locate threads failing to terminate.

`ThreadMXBean` is a JVM platform-thread management API. For applications using virtual threads, do not treat these numbers as total virtual threads; virtual threads do not correspond one-to-one with native threads. Use JFR/virtual-thread inspection tools and scheduler metrics matching your running JDK.

You can reset the peak to measure a specific window:

~~~java
bean.resetPeakThreadCount();
~~~

Reset only with a clear operational reason because it alters the peak watermark other monitoring tools may rely on.

## 10. Reading Thread Dumps and Grouping by Name

Capture a thread dump with:

~~~bash
jcmd <pid> Thread.print -l
~~~

Or:

~~~bash
jstack -l <pid>
~~~

In the dump, group threads by:

- Thread name prefixes set by `ThreadFactory` or frameworks.
- Thread groups, if used.
- Stack traces and libraries being called.
- `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING` states.
- Lock owners and synchronizers when provided by the tool.

A single thread dump is a snapshot and does not tell how long threads have existed or whether they get recreated per request. Capture multiple snapshots spaced reasonably apart, comparing names, IDs, stacks, and states.

Common patterns:

| Pattern in dump | Likely issue to check |
|---|---|
| Many threads sharing a prefix, growing in number | Pools/schedulers/clients created repeatedly |
| Many threads with identical stacks waiting on socket reads | Slow dependency or missing timeouts |
| Pool has full workers yet all wait on `Future`s | Starvation or nested task dependencies |
| `RUNNABLE` threads repeating inside application loops | Polling/busy loops or non-terminating tasks |
| Many threads waiting on the same monitor | Lock contention; identify owner |
| Threads from old libraries surviving after reload | Components/classloaders not closed per lifecycle |

Do not conclude a leak solely from `WAITING` thread counts. Idle pool workers routinely wait on queues. Cross-check thread counts against pool configuration, queue depth, active workers, and component lifecycles.

## 11. Observing Threads at the OS Level

On Linux, a process's thread count can be inspected via:

~~~bash
grep Threads /proc/<pid>/status
ls /proc/<pid>/task
ps -o pid,nlwp,comm -p <pid>
ps -eLf
~~~

`NLWP` typically denotes the number of lightweight processes/threads of a process. `/proc/<pid>/task` lists tasks/threads belonging to the process. `ps -eLf` displays threads system-wide and helps spot other processes consuming tasks.

In containers, PIDs visible inside a namespace can differ from host PIDs. When comparing host and container tools, verify you are inspecting the exact process and namespace.

On Windows, use Process Explorer or Performance Monitor to inspect process thread counts and memory/handle usage. Measurement and limits differ from Linux; do not apply `ulimit`, `/proc`, or cgroup commands directly on Windows.

## 12. Using JFR to Find Thread Creation Sources

Java Flight Recorder (JFR) can record thread start/end events alongside other runtime details. When locating which component spawns threads, record for a controlled window:

~~~bash
jcmd <pid> JFR.start name=thread-investigation settings=profile duration=2m filename=/tmp/thread-investigation.jfr
~~~

Once recording finishes, inspect relevant events if enabled by the recording settings:

~~~bash
jfr print --events jdk.ThreadStart,jdk.ThreadEnd /tmp/thread-investigation.jfr
~~~

Event names, detail levels, and configuration depend on JDK/JFR settings. Verify the actual recording contains the desired events; do not assume every profile records every event with full stack traces.

JFR correlates thread creation/termination timestamps with stack traces or components when events include that detail. If threads existed before recording started, the recording cannot reconstruct their earlier creation history.

## 13. Native Memory Tracking and Thread Budgets

HotSpot NMT includes a `Thread` category, useful for checking reserved/committed native memory related to threads. Enable it at JVM startup:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Then:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
~~~

After a period:

~~~bash
jcmd <pid> VM.native_memory summary.diff
~~~

If the `Thread` category grows alongside thread count, it supports the thread-growth hypothesis. NMT incurs overhead and does not measure all OS or third-party library memory. Cross-check with RSS, cgroup memory, and actual task counts.

## 14. Setting Limits and Overload Policies

A useful thread budget must be enforced where work enters:

- Bounded executors with explicit maximum workers.
- Bounded queues with item limits and, if needed, total byte limits.
- Semaphores capping concurrent calls to dependencies.
- Rate limiting/admission control at ingress.
- Timeouts and cancellation for I/O and tasks.
- Rejection or backpressure when capacity is full.
- Single clear ownership managing shutdown of executors/clients/schedulers.

Do not apply `CallerRunsPolicy` mechanically. It can create backpressure by running tasks on the submitting thread, yet if the caller is an event loop or latency-sensitive request thread, it can stall that path. Pick rejection policies matching the architecture.

When capacity is exhausted, rejecting early or slowing producers is better than spawning unbounded platform threads. Retries must include backoff and limits; unbounded retries can pile on more tasks/threads while dependencies are already overloaded.

## 15. Troubleshooting `unable to create native thread`

When the error occurs, protect the process and gather evidence before changing configuration:

1. **Record scope:** timestamp, PID/container, JDK, JVM flags, memory limit, and replica count.
2. **Collect thread counts:** `ThreadMXBean`, `/proc/<pid>/status`, Process Explorer, or matching metrics.
3. **Check PID/task limits:** `pids.current`, `pids.max`, `pids.events`, `RLIMIT_NPROC`, `threads-max`, and applicable host limits.
4. **Check memory:** RSS, cgroup memory, NMT `Thread`, metaspace, direct buffers, and native usage.
5. **Take thread dumps:** group by name, stack, state, and identify components spawning many threads.
6. **Check executor/client lifecycles:** where pools are created, who owns them, whether they shut down, and whether workers wait indefinitely on I/O.
7. **Check tasks and queues:** active count, queue depth, rejected count, task duration, and dependency latency.
8. **Shed load safely:** pause low-priority background work, cap concurrency, or reduce replica load per operational policy.
9. **Fix root cause:** reuse executors, close components, configure timeouts, bound queues, cap threads, and handle interrupts.
10. **Verify post-fix:** replay equivalent workload and confirm thread count plateaus, alongside task throughput, RSS, and PID usage.

Do not just raise `pids.max`, `ulimit -u`, or memory limits to make the error disappear. If code still creates unbounded threads, raising ceilings merely delays recurrence and can impact other workloads on the host.

## 16. Case Study Analysis

An import service receives requests. Each request creates a `newCachedThreadPool()` and submits multiple external HTTP call tasks. The target service slows down, causing calls to hold threads for long periods. Within minutes, thread count climbs steadily, RSS climbs, post-GC heap used changes only slightly, and the container nears its PID limit.

Evidence:

- `ThreadMXBean.getThreadCount()` scales with request rate.
- Thread dumps show many threads sharing a prefix and stacks waiting on HTTP responses.
- `pids.current` approaches `pids.max`.
- Live heap set does not grow proportionally; NMT `Thread` grows.
- Queue/task counts and HTTP response times increase.

The primary root cause is creating per-request executors capable of large thread expansion without appropriate bounds; slow dependencies prevent workers from terminating in time.

Remediation:

- Create an application-scoped executor with maximum workers and a bounded queue.
- Use a reusable HTTP client/pool with connect/read/request timeouts.
- Cap concurrent imports using a semaphore/admission control.
- Reject or bound queueing when capacity is full.
- Shut down executors/clients within the application lifecycle.
- Monitor per-pool thread counts, queue depth, timeouts, and PID usage.

After the fix, thread counts should plateau near configured caps plus JVM/framework background threads; as load drops, queues and active workers drop. Thread counts do not need to drop to zero since pools may retain idle workers by design.

## 17. Recommended Metrics and Alerts

| Group | Metrics |
|---|---|
| JVM threads | Live count, peak count, total started, daemon count |
| Executor | Pool size, active count, largest pool size, queue depth, completed tasks, rejected tasks |
| Task | Duration, timeouts, cancellations, retries, and running tasks |
| OS/process | NLWP/thread count, process limits, native thread creation failures |
| Container | `pids.current`, `pids.max`, `pids.events`, memory current/limit |
| Memory | RSS, NMT `Thread`, stack budget, direct buffers, metaspace |
| Dependency | Connection pool active/pending, acquire wait, HTTP/database latency |

Alert when thread count climbs continuously across comparable load windows, pool size stays pinned near maximum, queue age rises, rejections/timeouts climb, or `pids.current` nears `pids.max`.

Tag metrics with stable pool/component names. Never use thread IDs or thread names containing request IDs as metric labels because cardinality explodes. Use thread dumps/JFR when per-thread details are needed.

## 18. Common Mistakes

1. **Treating `unable to create native thread` as heap OOM:** the cause may be PID limits or native memory.
2. **Simply raising `Xmx`:** can shrink memory remaining for stacks/native threads.
3. **Creating executors per request:** scales workers and resources with traffic.
4. **Using unbounded cached thread pools:** blocked tasks can spike thread count dramatically.
5. **Using fixed pools with unbounded queues:** workers stay bounded while backlog inflates heap.
6. **Forgetting to shut down schedulers/clients:** background threads survive after components are unused.
7. **Treating daemon threads as cleanup:** daemons still consume resources while the JVM runs.
8. **Omitting I/O timeouts:** threads can wait forever while retaining stacks/contexts.
9. **Shrinking `Xss` to fix leaks:** only alters per-thread stack cost without fixing thread creation sources.
10. **Concluding a leak from `WAITING` workers:** idle pools are normal behavior.
11. **Taking only one thread dump:** misses thread creation history and trends.
12. **Raising OS/cgroup limits without finding root cause:** delays and amplifies incidents.

## 19. Investigation Completion Checklist

- Identified JDK, OS, container/cgroup version, and JVM flags.
- Distinguished thread leaks, idle pools, starvation, and deadlocks.
- Measured live/peak/total-started threads across multiple timestamps.
- Grouped thread dumps by name, stack, and owning component.
- Identified executors, schedulers, clients, or libraries creating threads.
- Verified lifecycles, shutdown, timeouts, cancellation, and interrupt handling.
- Checked queue capacity, active workers, task duration, and dependency latency.
- Cross-checked `pids.current`/max/events, process limits, and system task limits.
- Cross-checked RSS, NMT `Thread`, `Xss`, and native memory.
- Fixed thread creation sources or applied appropriate bounds/backpressure.
- Replayed equivalent load and verified thread counts plateau.
- Added metrics/alerts to detect thread growth and PID pressure.

Thread leaks and native thread creation failures are lifecycle and resource-budgeting problems spanning both the JVM and OS. When every executor/client has a clear owner and shutdown, workers and queues are bounded, I/O has timeouts, and thread counts are tracked against PID limits and native memory, applications avoid uncontrolled thread growth and detect resource exhaustion risks early.
