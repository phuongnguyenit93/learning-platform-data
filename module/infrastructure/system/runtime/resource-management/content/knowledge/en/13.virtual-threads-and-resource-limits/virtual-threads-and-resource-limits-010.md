# Observing Virtual Threads with JDK-Compatible Tools

## 1. Why Does Observing Virtual Threads Need Dedicated Approaches?

Virtual threads enable Java applications to create many logical threads with lower overhead than platform threads. A virtual thread is generally not permanently bound to a single native OS thread across its lifecycle. When executing, it is mounted onto a platform thread called a carrier; when performing runtime-supported blocking operations, it can unmount so the carrier can run another virtual thread.

This model changes how thread dumps and metrics are interpreted. Platform thread counts no longer represent concurrent task counts. A process may have only a few dozen carrier threads while handling tens of thousands of virtual threads. Relying solely on legacy tools to count threads or view platform thread states can cause operators to miss the majority of waiting work.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, virtual threads are a concurrency structuring mechanism. They do not create extra CPU, database connections, sockets, file descriptors, or memory budgets. Effective observability combines virtual-thread-aware tooling with application, executor, dependency, and resource-limit metrics.

## 2. Virtual Threads, Carriers, and the Scheduler

A virtual thread is a `Thread` object managed by the JVM. When running, it executes on a platform thread serving as a carrier. The scheduler dispatches runnable virtual threads onto available carriers.

~~~mermaid
flowchart TD
    A[New request or task] --> B[Create virtual thread]
    B --> C[Virtual thread scheduler]
    C --> D[Carrier platform thread]
    D --> E[Execute task code]
    E --> F{Encounter unmount-capable blocking operation?}
    F -->|Yes| G[Virtual thread unmounts and waits]
    G --> C
    F -->|No or pinned| H[Carrier stays occupied]
    H --> I[Task continues or finishes]
    I --> C
~~~

Key points:

- Many virtual threads can take turns running on the same carrier.
- A virtual thread does not own a dedicated native thread across its entire lifecycle.
- When a virtual thread unmounts, the carrier can run another virtual thread.
- When a virtual thread is pinned, the carrier cannot be freed normally during the pin interval.
- Virtual thread counts can far exceed carrier counts, yet heap, CPU, dependencies, and resource limits remain finite.

On HotSpot, the virtual thread scheduler is currently implemented using a work-stealing mechanism based on `ForkJoinPool`. This is an implementation detail subject to change across JDKs; do not treat carrier counts or scheduling behavior as a fixed contract across all JVMs.

## 3. Which Tools See Virtual Threads?

Not all thread inspection tools share the same visibility scope. Know whether a tool counts platform threads, virtual threads, or both.

| Tool | Primary Visibility | Limitations to Remember |
|---|---|---|
| `ThreadMXBean` | Metrics and info about platform threads | Not a complete inventory of virtual threads |
| `Thread.getAllStackTraces()` and traditional dumps | Primarily targets platform thread inspection | Does not replace the new virtual-thread dump format |
| `jcmd Thread.dump_to_file` | New dump format, can include virtual threads | Files can grow huge when many virtual threads exist |
| Java Flight Recorder (JFR) | Events for virtual threads, pinning, CPU, blocking, and runtime | Requires suitable events/settings; recording carries overhead |
| Application metrics | In-flight requests, tasks, semaphore waits, and dependency pools | Must be instrumented in the application |
| Executor/pool metrics | Executor workers, queues, active tasks, and rejections | Virtual-thread-per-task executors are not fixed worker pools |

### 3.1. ThreadMXBean Is Not a Virtual Thread Counter

`ThreadMXBean` can monitor the JVM's platform threads:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();

System.out.printf(
    "platform-current=%d platform-peak=%d started=%d%n",
    bean.getThreadCount(),
    bean.getPeakThreadCount(),
    bean.getTotalStartedThreadCount());
~~~

These figures help monitor carriers and other platform threads, yet cannot tell you the total live virtual threads. When an application switches from platform threads to virtual threads, `ThreadMXBean` metrics may barely rise relative to concurrent request counts.

You can check the current thread at execution time using the `Thread` API:

~~~java
if (Thread.currentThread().isVirtual()) {
    // Running on a virtual thread.
} else {
    // Running on a platform thread.
}
~~~

This classifies the thread at an execution point, rather than counting all virtual threads in the process.

## 4. Virtual-Thread-Compatible Thread Dumps

Since JDK 21, `jcmd` provides a thread dump command using a new format designed to support virtual threads:

~~~text
jcmd <pid> Thread.dump_to_file -format=json /tmp/virtual-threads.json
~~~

You can use plain format for direct reading:

~~~text
jcmd <pid> Thread.dump_to_file -format=plain /tmp/virtual-threads.txt
~~~

The new dump format is built to observe virtual threads at scale. It helps identify which virtual threads are running, waiting, or stuck at specific stack traces. Traditional dumps such as `jstack` or `Thread.print` do not provide a complete inventory of virtual threads; choose the command matching your running JDK.

### 4.1. When Should Thread Dumps Be Captured?

Capture dumps when investigating symptoms such as:

- Pending requests climb without throughput rising.
- Many virtual threads wait on the same dependency.
- Carrier threads are pinned or no runnable carriers remain.
- Latency rises while CPU usage stays low.
- Signs of deadlocks, lock contention, or non-completing tasks appear.
- In-flight virtual threads climb continuously and fail to drop after load subsides.

A dump can contain vast numbers of threads and stack traces. If a process has hundreds of thousands or millions of virtual threads, dump files can grow huge and cost substantial I/O/CPU to generate, store, and parse. Do not capture dumps continuously at short intervals in production without evaluating overhead and disk space.

### 4.2. How to Read Dumps

When reading dumps, group virtual threads by:

- Common stack traces and wait points.
- Task types or thread name prefixes.
- Running, parked, or I/O-waiting states.
- Wait durations if tools or traces provide them.
- Dependencies invoked on the stack, such as JDBC, HTTP clients, or file I/O.

Look for repeating patterns. If thousands of virtual threads are waiting to acquire connections, the problem may lie in the database pool rather than the scheduler. If many threads stop at the same monitor or native call, inspect lock contention and pinning. If threads wait on application queues, check producer/consumer rates and admission policies.

Never infer root causes from a single stack frame alone. Combine dumps with timestamps, request traces, queue depths, and dependency metrics over the same interval.

## 5. Using Java Flight Recorder to Observe Virtual Threads

JFR includes dedicated virtual-thread events alongside general runtime events. Particularly helpful events include:

| Event | Observed Information |
|---|---|
| `jdk.VirtualThreadStart` | Virtual thread started |
| `jdk.VirtualThreadEnd` | Virtual thread terminated |
| `jdk.VirtualThreadPinned` | Virtual thread pinned while executing on a carrier |
| `jdk.VirtualThreadSubmitFailed` | Situations where the scheduler failed to submit a virtual thread |
| `jdk.ThreadPark` | Thread parked/waiting under corresponding mechanisms |
| `jdk.JavaMonitorEnter` | Waiting on a monitor/lock in recorded situations |
| `jdk.ExecutionSample` | Stack samples while threads are executing |

Event names and capabilities can vary across JDKs/vendors. Check event metadata and recording configurations on the target runtime. Start/end events can generate massive data volumes in workloads with high virtual thread creation rates; enable them only as needed over bounded intervals.

### 5.1. Starting a Recording

Start a short recording via `jcmd`:

~~~text
jcmd <pid> JFR.start name=virtual-thread-observation settings=profile duration=60s filename=/tmp/virtual-thread-observation.jfr
~~~

After the recording completes, inspect relevant events:

~~~text
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned /tmp/virtual-thread-observation.jfr
~~~

For continuous monitoring, start a recording and dump/stop according to operational runbooks. The `profile` configuration can capture more events than needed for a focused question; verify settings and recording size limits.

### 5.2. Observing Pinning

The `jdk.VirtualThreadPinned` event detects when a virtual thread cannot unmount from its carrier during execution. Events generally capture duration and stack traces to pinpoint the relevant code.

In JDK 21–23, certain blocking operations inside `synchronized` methods/blocks can pin virtual threads onto carriers. Starting in JDK 24, JEP 491 changes monitor handling to avoid monitor-induced pinning in most cases. Even so, calling native methods or foreign functions can still pin in certain situations. Always verify the exact JDK version and actual stack traces before drawing conclusions.

Not every blocked virtual thread is pinned. Runtime-supported blocking I/O generally unmounts; a waiting virtual thread does not necessarily hold a carrier. Distinguish normal waiting, monitor contention, and pinning.

## 6. Distinguishing Waiting Virtual Threads from Saturated Carriers

A key benefit of virtual threads is keeping many tasks waiting on I/O without dedicating a platform thread per task. Yet if carriers get pinned or all carriers execute CPU-bound code, runnable virtual threads lose forward progress.

Signals to compare:

| Observation | May Indicate | Metrics to Cross-Check |
|---|---|---|
| Many virtual threads parked on sockets | Slow I/O or slow downstream | Socket latency, request latency, active connections |
| Many virtual threads waiting on semaphores | Resource limits actively throttling | Available permits, acquire waits, timeouts |
| Carriers busy long and pinned events rising | Pinning or native blocking | JFR `VirtualThreadPinned` and stack traces |
| CPU near quota, many runnable carriers | CPU-bound workload or scheduler contention | CPU usage, throttling, execution samples |
| Virtual thread count climbs continuously | Unbounded admission or non-completing tasks | In-flight tasks, task age, queues/backlogs |
| DB pending rises while carriers remain spare | Database pool is the bottleneck | Active/idle/pending connections, acquire latency |

Never raise scheduler parallelism reflexively when requests slow down. First verify whether carriers are pinned, CPU is saturated, dependencies are bounded, or tasks are waiting on resource permits. Adding carriers only helps in specific scenarios and can worsen CPU contention.

## 7. Observing via Application Metrics

JVM tools supply the runtime view, while the application knows precisely which task is doing what. Instrument metrics by service/component and work type rather than by individual thread IDs.

Useful metrics:

| Metric | Meaning |
|---|---|
| `virtual_tasks_started_total` | Total tasks/virtual threads started |
| `virtual_tasks_completed_total` | Total tasks completed |
| `virtual_tasks_in_flight` | Tasks currently live within business scope |
| `virtual_task_duration` | Task execution duration |
| `virtual_task_age` | Age of currently live tasks |
| `resource_acquire_wait` | Wait duration for connections/permits/sockets |
| `resource_in_use` | Resources currently held |
| `resource_rejections_total` | Requests rejected due to limits |
| `request_timeout_total` | Timed-out requests |
| `downstream_latency` | Latency of databases, HTTP, or storage |

You do not necessarily need to count every raw virtual thread in the JVM directly. Increment a counter on task submission and decrement in `finally` when the task ends. This reflects live business work and maps cleanly to owners.

### 7.1. Avoid High-Cardinality Metrics

Never use thread names, thread IDs, request IDs, or user IDs as metric labels. Virtual threads can be spawned in massive numbers; creating a time series per thread overwhelms monitoring memory and CPU.

Use bounded labels such as service, component, operation, or dependency. When investigating a specific request, use sampled traces/logs or correlation IDs instead of metric labels.

### 7.2. Recording Task Failures

Virtual-thread-per-task executors usually return a `Future` on submission. Task exceptions are captured inside the `Future` rather than reaching a carrier's uncaught exception handler. Callers must inspect the `Future` or wrap tasks to record errors at the task boundary.

Example metric and exception wrapper:

~~~java
Runnable observed(Runnable task, TaskMetrics metrics) {
    return () -> {
        metrics.started();
        long start = System.nanoTime();
        try {
            task.run();
            metrics.completed();
        } catch (RuntimeException | Error failure) {
            metrics.failed(failure);
            throw failure;
        } finally {
            metrics.duration(System.nanoTime() - start);
            metrics.finished();
        }
    };
}
~~~

`TaskMetrics` is an application-provided abstraction. When reusing a wrapper across task categories, avoid unbounded labels and ensure `finished()` always fires regardless of success, failure, or interruption.

## 8. Virtual Threads Do Not Replace Resource Limits

Virtual threads lower concurrency orchestration costs for blocking tasks without raising dependency capacity. For instance, an application can spawn tens of thousands of virtual threads while a database allows only a small connection count.

If all virtual threads hit the database at once, they pile up waiting for connections, retaining request contexts and payloads on the heap and raising latency and memory pressure. The solution is enforcing limits at resource boundaries.

### 8.1. Using Semaphores to Bound Downstream Concurrency

Example capping concurrent database operations at 32:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class DatabaseGate {
    private final Semaphore permits = new Semaphore(32);

    String query() throws InterruptedException {
        boolean acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);
        if (!acquired) {
            throw new IllegalStateException("Database capacity exhausted");
        }

        try {
            return executeQuery();
        } finally {
            permits.release();
        }
    }

    private String executeQuery() {
        // Call database via client/connection pool.
        return "result";
    }
}
~~~

The semaphore bounds concurrent tasks entering the database region. Permit wait is bounded; on timeout, the application can return an overload error or apply controlled retry policies.

In production code, permit counts must align with the connection pool, database limits, and other components sharing the pool. If the pool allocates only 20 connections to this service, setting 32 permits still leaves queueing at the connection pool. Establish a clear admission point and measure acquire waits.

### 8.2. Limits That Remain Necessary

Even when using virtual threads, continue bounding:

- Connection pool sizes and connection hold durations.
- Sockets/file descriptors and concurrent connections.
- External API rate limits.
- Queues/backlogs and in-flight request counts.
- Heap consumed by task contexts, payloads, and waiting objects.
- CPU concurrency for computational tasks.
- Timeouts, cancellation, and overall request deadlines.

Never spawn a virtual thread for every item of an unbounded backlog. Use bounded queues, admission control, semaphores, or batch caps to prevent task accumulation.

## 9. CPU-Bound Workloads and Virtual Threads

Virtual threads do not increase core counts. CPU-bound computations still require CPU time while running; spawning huge numbers of CPU-bound virtual threads causes contention across finite carriers/cores.

For CPU-bound workloads:

- Limit runnable tasks to match CPU capacity.
- Use an executor with suitable parallelism or an explicit admission gate.
- Measure throughput, CPU time/op, context switching, and throttling.
- Never assume adding virtual threads raises compute throughput.

For I/O-bound workloads, virtual threads let many waiting tasks coexist without raising platform thread counts proportionally. Still measure dependency latency, socket/connection counts, heap of waiting tasks, and resource acquire waits.

## 10. Context, ThreadLocal, and Observability

Virtual threads have private `ThreadLocal` storage like other threads. However, spawning one virtual thread per task multiplies context copies by active task counts.

Considerations:

- Store only the minimal required context.
- Never hold large payloads in `ThreadLocal` past request scope.
- Clear `ThreadLocal` if threads may persist or code runs across wrappers/context scopes.
- Never use `InheritableThreadLocal` to copy large data unintentionally.
- Propagate tracing context across task boundaries.
- Avoid embedding request-specific data into thread names or metric labels.

A virtual thread waiting on I/O still keeps local variables, stack frames, request contexts, and payloads alive on the heap. Consequently, large virtual thread counts can drive heap growth even while platform thread counts remain nearly constant.

## 11. JDK Versions and Tool Compatibility

Virtual thread features and observability tools evolve across JDK releases. Record exact vendor/version details in diagnostic reports.

| JDK | Capabilities to Note |
|---|---|
| JDK 19–20 | Virtual threads in preview; do not assume modern production APIs without checking flags |
| JDK 21–23 | Virtual threads standardized; new dump format and JFR virtual-thread events; some synchronized/native blocking can pin carriers |
| JDK 24 and later | JEP 491 changes `synchronized` handling to avoid monitor pinning; native/foreign calls still require scrutiny |
| Newer JDKs | Check release notes and event metadata because tooling, events, and runtime behavior continue evolving |

Do not assume every JDK 21+ build offers identical observability. Cross-check JFR events, `jcmd` commands, dump formats, and pinning semantics against your exact runtime version.

## 12. Investigation Example: Slow Requests with Low Platform Thread Count

A service migrates to a virtual-thread-per-task executor. After deployment, `ThreadMXBean` still reports roughly 40 platform threads, yet in-flight requests climb to 15,000 and p99 latency jumps from 300 ms to 2 seconds.

You cannot conclude the system has only 40 active tasks. `ThreadMXBean` primarily reflects platform threads. Investigation workflow:

1. Collect application metrics for in-flight virtual tasks, completed counts, ages, and timeouts.
2. Capture a dump with `jcmd Thread.dump_to_file` in JSON format on a supporting JDK.
3. Inspect `VirtualThreadPinned`, thread parks, execution samples, and CPU via JFR.
4. Check connection pool active/pending/idle counts and connection acquisition waits.
5. Check semaphore permits, queue depths, and resource rejections.
6. Correlate request traces to pinpoint whether time goes to databases, HTTP dependencies, locks, or CPU.
7. Check container CPU throttling and memory working set.
8. Fix admission/concurrency bounds at the saturated dependency, then re-run representative load.

Suppose dumps reveal most virtual threads waiting for database connections while the pool holds only 30 connections. Adding carriers or spawning more virtual threads will not raise database throughput. Limit tasks entering the database, shorten connection hold times, or optimize queries; remaining requests must either wait within bounds or reject early.

## 13. Common Pitfalls

- **Using `ThreadMXBean` to count all virtual threads:** this metric is not a full inventory of virtual threads.
- **Relying solely on legacy `jstack`/`Thread.print`:** can omit most virtual threads; use the JDK-compatible dump format.
- **Treating every waiting virtual thread as a stuck carrier:** supported blocking unmounts and yields carriers.
- **Assuming every blocking operation unmounts:** native/foreign calls and certain pinning cases still require investigation.
- **Assuming `synchronized` always pins on all JDKs:** behavior changed in JDK 24 via JEP 491.
- **Increasing scheduler parallelism whenever latency climbs:** can worsen CPU contention without fixing the bottleneck.
- **Creating unbounded virtual threads:** heap, request contexts, connections, and downstreams remain bounded.
- **Using per-thread IDs as metric labels:** causes massive cardinality explosions.
- **Not measuring task age and in-flight counts:** hides accumulating tasks.
- **Ignoring `Future` exceptions:** task failures stay inside `Future` rather than firing carrier uncaught handlers.
- **Substituting virtual threads for semaphore/connection pool limits:** dependencies still have finite capacity.
- **Watching only carrier count:** obscures how many logical tasks exist and wait.

## 14. Virtual Thread Observability Checklist

- [ ] Recorded exact JDK vendor and version when diagnosing.
- [ ] Used `jcmd Thread.dump_to_file` in JSON/plain format on supporting JDKs.
- [ ] Avoided treating `ThreadMXBean` as a total virtual thread counter.
- [ ] Used JFR to inspect start/end, pinned, and appropriate runtime events.
- [ ] Checked event settings and overhead before long-running recordings.
- [ ] Cross-referenced in-flight virtual tasks, task age, and completion rates.
- [ ] Monitored carrier/platform threads, CPU, and throttling.
- [ ] Monitored connection pools, semaphores, sockets, file descriptors, and queues.
- [ ] Evaluated pinning against exact JDK version and actual stack traces.
- [ ] Never used per-thread IDs/names as metric labels.
- [ ] Bounded downstream resources and admission even when using virtual threads.
- [ ] Monitored heap/contexts at high virtual thread counts.
- [ ] Captured dumps/JFR selectively to avoid oversized files or unnecessary overhead.

## 15. Operational Principles

- Virtual threads are JVM-managed logical threads; carrier platform threads execute them over time slices.
- Platform thread counts do not reflect virtual thread counts or live request counts.
- Use new thread dump formats and JDK-compatible JFR events to investigate virtual threads.
- `ThreadMXBean` stays useful for platform threads without replacing application metrics.
- Distinguish unmount-capable blocking from pinning and CPU-bound execution.
- Interpret pinning by JDK version; JDK 24 alters `synchronized` behavior under JEP 491.
- Track in-flight tasks, ages, queues, semaphore waits, dependency latency, and resource pools.
- Virtual threads do not expand CPU, connections, sockets, file descriptors, or memory budgets.
- Use admission control, semaphores, timeouts, and bounded backlogs to protect dependencies.
- Document JDK, workload, and tools in reports so findings remain reproducible.

Observing virtual threads requires pairing modern JVM tooling with application- and dependency-level metrics. By cleanly separating virtual threads, carriers, pinning, and resource waits, operators can locate true bottlenecks and harness high concurrency without exceeding CPU, heap, connection, or OS resource budgets.
