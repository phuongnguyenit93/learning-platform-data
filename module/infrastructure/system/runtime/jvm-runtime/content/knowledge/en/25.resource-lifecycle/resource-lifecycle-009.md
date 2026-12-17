# Verifying Resource Release with Metrics Across Multiple Operating Cycles

## Lesson Objectives

An application may run fine during the first few minutes while steadily increasing file descriptors, sockets, connections, threads, or native memory after each processing cycle. That is a sign to investigate resource lifecycles. However, a single snapshot is usually insufficient to prove a leak: connection pools may retain idle connections for reuse, allocators may retain arenas, direct buffers may be reclaimed asynchronously, and the operating system may keep sockets in transitional states.

A reliable verification method is to observe multiple operating cycles under identical conditions, measure resources before, during, and after each cycle, wait for the system to complete cleanup, and compare baselines and trends. The goal is to confirm that open resource counts return to a steady level, do not grow without bound, and match the designed pool/cache policies.

This lesson explains how to design experiments, select metrics, instrument lifecycles, run soak tests, and read metrics from both the JVM and the operating system.

After this lesson, you will be able to:

- Distinguish resource leaks, memory leaks, legitimate resource retention, and resources awaiting cleanup.
- Identify the owner, acquisition point, release point, and ownership transfers.
- Measure created, open, in-use, idle, successfully closed, and failed-to-close resource counts.
- Design multi-cycle tests with controlled workloads, warm-up, drain, and cooldown phases.
- Track file descriptors, sockets, connection pools, threads, direct buffers, and native memory.
- Correlate JVM metrics with OS/container metrics.
- Analyze trends, slopes, and tolerance thresholds instead of relying on a single snapshot.
- Verify cleanup across success, exception, timeout, and shutdown paths.
- Write evidence-based reports confirming resources are released according to their lifecycles.

## 1. What Is a Resource and What Does Proper Release Mean?

A resource is anything allocated or opened by the system for application use that requires an explicit termination action. Examples include:

- Files, directory handles, file channels, and file descriptors.
- Sockets, network channels, TLS sessions, and connections.
- Database connections, statements, result sets, and transactions.
- Threads, executors, schedulers, and native workers.
- Direct buffers, mapped memory, FFM segments, and native handles.
- Locks, semaphores, event registrations, and subscriptions.
- GPU contexts, codecs, image handles, or resources provided by native libraries.

A resource is properly released when its owner finishes using it and invokes the proper release operation per the API contract. Afterward, the resource must disappear from the open set or transition into a valid managed state, such as a connection returning to the idle pool.

Not every resource vanishes from the process immediately after close. A connection pool may retain sockets for reuse; an allocator may retain pages; the OS may hold sockets in `TIME_WAIT`. Measure the exact state the application intends to control.

### 1.1. General Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Created: acquire / allocate
    Created --> InUse: ownership assigned
    InUse --> Released: close / release
    Released --> Reusable: pool or allocator retains
    Reusable --> InUse: reuse
    Reusable --> Destroyed: eviction / shutdown
    Released --> Destroyed: direct close
    InUse --> Failed: operation error
    Failed --> Released: cleanup path
    Failed --> InUse: retry if still valid
    Destroyed --> [*]
~~~

The diagram depicts general states. Specific APIs may use different names or combine states. What matters is knowing who owns the resource at each step and what condition ends ownership.

### 1.2. Acquire, Use, Release, and Transfer

- **Acquire:** create a new resource or check one out from a pool.
- **Use:** perform work while ownership remains valid.
- **Release:** end usage rights and return the resource to its owner/pool or the OS.
- **Transfer:** hand off ownership to another component under an explicit contract.

If a method returns a resource to a caller, it must clearly state whether the caller is responsible for closing it. If a method retains the resource internally, callers should not close handles the component still needs.

### 1.3. Resource Leaks and Memory Leaks

A resource leak occurs when a resource is no longer needed yet remains open or unreturned to the pool/OS. A memory leak occurs when data is no longer needed yet stays retained on the heap or in native memory.

The two are related but distinct:

- A forgotten file descriptor is a resource leak even if heap usage barely changes.
- A global JNI reference can keep a Java object graph alive, creating heap retention.
- A direct buffer may be retained by a live reference; this may be legitimate retention or a leak depending on ownership.
- A connection pool keeping 20 idle connections per configuration may be expected behavior, not a leak.

## 2. Ownership Rules and Deterministic Cleanup

Measurement is useful only when lifecycles are clearly designed. Without knowing who is responsible for closing, rising metrics are hard to attribute to a root cause.

### 2.1. Every Resource Has a Clear Owner

A verifiable design answers:

1. Which component creates or acquires the resource?
2. Which component owns the resource after acquisition?
3. Does ownership transfer?
4. Who is responsible for closing on success?
5. Who closes on exceptions or timeouts?
6. Who cleans up during service shutdown?
7. Can close be called multiple times, and how does the API handle it?

Prefer simple ownership models. If multiple components think they own a resource, double closes can occur. If no component claims ownership, leaks can occur.

### 2.2. Use AutoCloseable and try-with-resources

Many Java APIs implement `AutoCloseable` or `Closeable`. Use try-with-resources to close automatically on scope exit, even when the block throws an exception.

~~~java
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class FileReaderService {
    public long readSize(Path path) throws Exception {
        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            return channel.size();
        }
    }
}
~~~

The compiler generates cleanup logic equivalent to a `try/finally` structure. If the block throws an exception and close also throws an exception, the close exception is stored as a suppressed exception per try-with-resources rules.

### 2.3. Multiple Interdependent Resources

Declare multiple resources in try-with-resources:

~~~java
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(
             "select id, name from customer where active = ?")) {
    statement.setBoolean(1, true);

    try (var resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            process(resultSet.getLong("id"), resultSet.getString("name"));
        }
    }
}
~~~

Resources are closed in reverse declaration order: `ResultSet`, `Statement`, then `Connection`. This typically aligns with dependency relationships.

Do not close a pooled connection using an API outside the pool's contract. Calling close on a proxy connection usually returns the connection to the pool rather than necessarily closing the physical socket.

### 2.4. Close Must Have a Clear Contract

A resource wrapper typically needs to:

- Specify whether close is idempotent.
- Reject new operations after close.
- Handle concurrent closes.
- Report errors if used after close.
- Avoid freeing handles while other operations are still using them.
- Preserve the root cause if cleanup fails.

If an API does not guarantee idempotent close, the wrapper may need its own state to prevent double release. However, do not mark the resource closed before knowing how release errors are handled; follow the underlying resource's contract.

### 2.5. Cleaner and Finalization Do Not Replace Close

GC is not a deterministic lifecycle manager for files, sockets, native handles, or connections. When an object becomes unreachable and when cleanup runs have no strict deadline.

`Cleaner` can serve as a fallback to reduce the impact when callers forget to close, but:

- Cleanup runs asynchronously.
- It is not guaranteed to run right when references disappear.
- You should not rely on `Cleaner` to return resources needed on time.
- Cleaning actions must not retain strong references preventing the target object from becoming unreachable.
- Cleaning actions should avoid long blocking work or relying on thread-local state.

Finalization has been deprecated and is being phased out of modern resource management models. Use `AutoCloseable`, explicit ownership, and appropriate shutdown hooks/service lifecycles.

## 3. Identifying Metrics to Measure

Verification should measure counts, states, capacity, and timing. A single total count does not distinguish open, idle, and released resources.

### 3.1. Metric Types

| Type | Example | Meaning |
|---|---|---|
| Counter | `resources_created_total` | Total resources created/acquired |
| Counter | `resources_closed_total` | Total successful closes |
| Counter | `resource_close_failures_total` | Number of failed closes |
| Gauge | `resources_open` | Resources currently open per owner |
| Gauge | `resources_in_use` | Resources currently in use |
| Gauge | `pool_idle` | Idle resources in pool |
| Gauge | `pool_pending` | Requests waiting for a resource |
| Histogram | `resource_lifetime_seconds` | Duration from acquire to release |
| Histogram | `close_duration_seconds` | Duration of cleanup execution |
| Gauge | `native_bytes_in_use` | Native bytes currently tracked by the library |
| Gauge | `file_descriptors_open` | Open file descriptors |
| Gauge | `active_threads` | Live threads |

Counters normally only increase over the process lifetime; gauges reflect current state and can rise or fall. Histograms reveal latency distributions rather than averages alone.

### 3.2. Distinguishing Created, Acquired, Closed, and Returned

A pool illustrates why counting only acquire/close can be misleading:

- `created`: physical resource newly created.
- `acquired`: caller checks out a resource from the pool.
- `returned`: caller returns the resource to the pool.
- `evicted`: pool removes the resource from the pool.
- `destroyed`: physical resource is closed/destroyed.

When a connection returns to the pool, the physical connection count may stay constant. `acquired - returned` measures connections currently held by borrowers; `created - destroyed` measures total physical connections still alive.

Do not conflate all of these concepts into a single metric named `closed`.

### 3.3. Balancing the Resource Ledger

For a single owner without transfers, open resources roughly balance as:

~~~text
open = successful_creates - successful_releases
~~~

When ownership transfers occur between owners, each owner's ledger must include inbound and outbound transfers:

~~~text
open_by_owner =
    created
  + transferred_in
  - released
  - transferred_out
~~~

System-wide, internal transfers cancel out. With pools, distinguish surviving physical resources from active borrower leases.

Concurrently updated counters may drift temporarily between scrapes. Use consistent metric sources, timestamps, and observation windows; do not expect two distributed counters to match to the millisecond.

### 3.4. Avoid Unbounded Metric Cardinality

Do not attach request IDs, user IDs, file paths, or socket addresses as metric labels per resource. That can generate millions of time series and turn the metrics system itself into a memory leak.

Use low-cardinality labels such as resource type, pool name, service, or outcome. Per-resource details belong in logs or traces with appropriate sampling and retention.

## 4. Designing Multi-Cycle Measurements

The objective is to establish repeatable conditions so you can tell whether resources return to baseline or accumulate across cycles.

### 4.1. A Standard Cycle

~~~mermaid
flowchart TD
    A["Start application"] --> B["Warm-up"]
    B --> C["Record baseline"]
    C --> D["Run fixed workload"]
    D --> E["Drain requests and tasks"]
    E --> F["Close scopes / return resources"]
    F --> G["Wait for cleanup and pool stabilization"]
    G --> H["Take snapshot"]
    H --> I{"More cycles?"}
    I -->|"Yes"| D
    I -->|"No"| J["Analyze trends and deviations"]
~~~

Each cycle must use the same request count, concurrency, payload size, and duration for direct comparison. If workload parameters change, record them to explain metric shifts.

### 4.2. Warm-Up Before Baseline

Warm-up exercises JIT compilation, connection pools, class loading, caches, and lazy initialization. If you capture the baseline right at JVM startup, subsequent cycles can look like resource growth even when it is merely startup behavior.

Warm-up must not apply unbounded load or mask a leak. Define the warm-up request count/duration upfront, then record the baseline once the system stabilizes.

### 4.3. Drain and Cooldown

After the workload finishes:

- Wait for running requests to complete.
- Wait for executor queues to drop to 0.
- Wait for transactions to commit or roll back.
- Return connections to pools.
- Close test-owned files, sockets, and streams.
- Wait for callbacks and native workers to stop.
- Allow reasonable time for asynchronous cleanup.
- Take multiple snapshots spaced over time.

Cooldown must be explicitly defined. Waiting only one second when pool eviction runs every minute can lead you to wrongly conclude resources were not released.

### 4.4. Cycle Count and Duration

There is no fixed cycle count for every application. Verification can start with 20–50 cycles to spot clear trends, then extend soak test duration according to the expected leak rate.

If each cycle leaks 1 descriptor, 10 cycles can catch it quickly. If a leak happens once per 100,000 requests, a longer workload is needed. Size test duration to event frequency and metric sensitivity.

### 4.5. Repeat Multiple Runs

Run multiple independent trials to separate noise from OS scheduling, JIT, networking, and background activity. Record:

- JDK configuration and JVM flags.
- OS/container version.
- CPU count/CPU quota and memory limit.
- Workload mix and concurrency.
- Warm-up, cycle, and cooldown durations.
- Native library and driver versions.
- Snapshot timestamps.

## 5. Example of Instrumenting a Resource

A wrapper can record acquisitions, close attempts, close successes, and close failures. The example below illustrates metric structure; in real applications, use an established metrics library rather than building a custom monitoring system.

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.LongAdder;

final class ResourceMetrics {
    final LongAdder created = new LongAdder();
    final LongAdder closeAttempts = new LongAdder();
    final LongAdder closeSuccesses = new LongAdder();
    final LongAdder closeFailures = new LongAdder();

    private volatile int open;

    synchronized void onCreated() {
        created.increment();
        open++;
    }

    synchronized void onCloseSuccess() {
        closeSuccesses.increment();
        open--;
    }

    void onCloseAttempt() {
        closeAttempts.increment();
    }

    void onCloseFailure() {
        closeFailures.increment();
    }

    synchronized int openCount() {
        return open;
    }
}

final class TrackedResource implements AutoCloseable {
    private final AutoCloseable delegate;
    private final ResourceMetrics metrics;
    private final AtomicBoolean closeStarted = new AtomicBoolean();

    TrackedResource(AutoCloseable delegate, ResourceMetrics metrics) {
        this.delegate = delegate;
        this.metrics = metrics;
        metrics.onCreated();
    }

    @Override
    public void close() throws Exception {
        if (!closeStarted.compareAndSet(false, true)) {
            return;
        }

        metrics.onCloseAttempt();
        try {
            delegate.close();
            metrics.onCloseSuccess();
        } catch (Exception failure) {
            metrics.onCloseFailure();
            throw failure;
        }
    }
}
~~~

This is a conceptual example, not a universal wrapper for all resources. When close fails, the example leaves `openCount` un-decremented to reflect an unconfirmed release. For APIs where close can partially release and then throw, add a distinct state like `release_unknown` and consult the specific API to determine actual state.

In production, distinguish `created` from `acquired_from_pool`, and `close` from `return_to_pool`. Do not force a single generic wrapper if it distorts resource semantics.

### 5.1. Why Track Both Attempts and Successes?

If you count only close calls, a failed close can still look released in metrics. Two separate counters expose cleanup failures.

Similarly, if you track only an open gauge, a resource whose reference is lost without decrementing the gauge will cause the gauge to climb; that is useful, though it does not tell you which API failed to be called. Combine counters, gauges, logs, and ownership traces to pinpoint root causes.

### 5.2. Idempotency and Concurrent Close

`AtomicBoolean` in the example prevents two threads from calling `delegate.close()` concurrently. However, if the first thread fails, `closeStarted` remains `true` and subsequent calls do not retry. That may be right if release cannot safely be retried, or wrong if the API supports retry contracts.

Explicitly pick one contract:

- Close is idempotent and repeatable.
- Close may be called only once.
- Close can be retried after certain failures.
- Close failure leaves resource state indeterminate and requires escalation.

Metrics must reflect that contract rather than hiding errors behind a simple boolean flag.

## 6. Verifying with Java APIs and JMX

### 6.1. ThreadMXBean

Thread counts rising after each cycle can indicate an unshut-down executor or non-terminating native worker.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads = ManagementFactory.getThreadMXBean();

int live = threads.getThreadCount();
int peak = threads.getPeakThreadCount();
int daemon = threads.getDaemonThreadCount();

System.out.printf("live=%d peak=%d daemon=%d%n",
        live, peak, daemon);
~~~

Peak thread count is the maximum since JVM startup, not the current thread count. Use `getThreadCount()` to track the current gauge and thread dumps to locate live threads.

### 6.2. MemoryMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage heap =
        ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

System.out.printf(
        "heap used=%d committed=%d max=%d%n",
        heap.getUsed(), heap.getCommitted(), heap.getMax());
~~~

Post-GC heap used helps detect object retention, yet does not verify that all native resources were released. Never call `System.gc()` in production just to force metrics back to baseline.

### 6.3. BufferPoolMXBean

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
            "%s count=%d used=%d capacity=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getMemoryUsed(),
            pool.getTotalCapacity());
}
~~~

These pools generally track direct and mapped buffers. Pool names and details depend on the JVM. `BufferPoolMXBean` does not measure all native allocations made by JNI or third-party libraries.

### 6.4. MemoryPoolMXBean

Use `MemoryPoolMXBean` to inspect heap and non-heap pools such as Metaspace or Code Cache depending on the runtime. It helps separate class metadata or code cache growth from file/socket resource leaks.

### 6.5. MBeans and Metrics Frameworks

Applications can expose metrics via JMX or a metrics framework. Each resource pool should expose:

- Total physical resources.
- Active/in-use resources.
- Idle resources.
- Pending acquisition requests.
- Acquire timeout count.
- Creation/destruction counts.
- Validation failure count.
- Lifetime and wait-time histograms.

For pools, active/idle/pending metrics are usually more informative than total connection count alone. Total connections can sit steadily at max pool size even with zero borrowers.

## 7. Measuring Resources at the Operating System Level

JVM metrics cannot observe every file descriptor, native handle, or allocator allocation. OS cross-checking is essential.

### 7.1. Linux: File Descriptors

Count process descriptors:

~~~bash
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
~~~

List targets:

~~~bash
ls -l /proc/<pid>/fd
~~~

You can also use:

~~~bash
lsof -p <pid>
~~~

Group counts by file, socket, pipe, or file path to see which category grows. Access to `/proc` and `lsof` depends on user and namespace permissions.

Do not conclude a leak merely because FDs do not return to 0. The JVM and libraries maintain background descriptors such as log files, selectors, epoll instances, JARs, DNS, and monitoring agents. Compare against the same process's baseline.

### 7.2. Linux: Sockets

~~~bash
ss -tanp
ss -uanp
~~~

When inspecting sockets, distinguish:

- `ESTABLISHED`: open connection.
- `LISTEN`: listening server socket.
- `CLOSE_WAIT`: peer closed, yet local application has not closed the socket; may indicate missed cleanup.
- `TIME_WAIT`: kernel-managed TCP state after closing; does not mean a Java socket object is still open.
- `SYN_SENT`/`SYN_RECV`: connection in handshake.

`TIME_WAIT` socket counts can grow due to connection churn without any Java resource leak. Inspect PID/process ownership and TCP states.

### 7.3. Windows

On Windows, you can use:

- Process Explorer to inspect handles and threads.
- Resource Monitor to observe socket/network activity.
- Performance Monitor to track Process Handle Count, Thread Count, Private Bytes, and Working Set.
- `Get-Process` or appropriate Sysinternals utilities for snapshots.

Handle count covers many kernel object types, not just files and sockets. Document the exact counter used and compare across the same process instance.

### 7.4. Containers

Inside containers, also check resource limits:

- Memory limit and memory usage.
- PID limit and current PID/thread count.
- Process/user file descriptor limits.
- Network namespace and socket count.
- OOM/kill events.

An application may have zero leaks yet hit container limits because workload/concurrency exceeds capacity. Conversely, a slow resource leak may only surface after many cycles.

## 8. Native Memory Tracking and Process Memory

### 8.1. Enabling NMT

HotSpot Native Memory Tracking must be enabled at JVM startup:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Capture a summary:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

Capture a baseline and diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT helps observe several HotSpot native memory categories such as Thread, Class, Code, GC, Compiler, Internal, and Other.

NMT does not track every `malloc` in the process. Third-party native libraries may not appear fully. NMT is also not identical to RSS or cgroup memory.

### 8.2. Correlating with RSS

On Linux:

~~~bash
grep -E 'VmRSS|VmSize|Threads|FDSize' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
~~~

On Windows, monitor Private Bytes and Working Set. Compare at matching timestamps against NMT, heap metrics, and resource counters.

If NMT stays stable while RSS grows, investigate native libraries, allocators, memory mappings, and file caches. If NMT Thread grows alongside thread count, inspect thread stacks and native thread lifecycles.

### 8.3. Do Not Add Overlapping Metrics Together

Several metrics describe the same memory regions from different perspectives. Heap committed, NMT committed, RSS, and container memory are not disjoint parts to be summed.

Create a metric table with clear sources, units, scopes, and semantics. When two metrics measure overlapping regions, cross-reference them rather than adding them.

## 9. JFR, Thread Dumps, and Heap Dumps

### 9.1. Java Flight Recorder

JFR helps correlate resource activity over time:

~~~bash
jcmd <pid> JFR.start name=resource-cycle settings=profile duration=180s filename=resource-cycle.jfr
~~~

After recording:

~~~bash
jfr summary resource-cycle.jfr
jfr metadata resource-cycle.jfr
~~~

Depending on the JDK and recording profile, JFR can capture GC events, allocations, thread start/end, socket/file I/O, or native method sampling. Not every library's close/acquire has a built-in JFR event; custom JFR events or application metrics may be necessary.

### 9.2. Thread Dumps

~~~bash
jcmd <pid> Thread.print -l
~~~

Thread dumps reveal which threads remain alive, their states, stack traces, and locks held or awaited. Capture multiple dumps spaced a few seconds apart to distinguish active threads from hung ones.

A daemon thread can still hold native resources. Being a daemon only affects JVM shutdown conditions; it does not automatically close sockets, files, or native handles.

### 9.3. Heap Dumps

~~~bash
jcmd <pid> GC.heap_dump /path/to/heap.hprof
~~~

Heap dumps are useful when wrappers, references, caches, or registries retain resource objects. Trace paths to GC roots, inspect the dominator tree, and check growing collections.

Heap dumps do not list all native memory, file descriptors, or OS handles. Combine them with OS metrics and native allocator stats.

### 9.4. Correlate Along a Single Timeline

Record synchronized timestamps for:

- Start/end of each cycle.
- Resource created/acquired/returned/destroyed counts.
- JVM heap, thread, and buffer pool metrics.
- NMT snapshots.
- RSS/container memory.
- FD/socket/handle counts.
- JFR recording windows.

If sources are sampled at misaligned times, transient spikes can be mistaken for leaks.

## 10. Reading Trends Across Multiple Cycles

### 10.1. Baseline and Post-Cycle

For each cycle, record at minimum:

| Point in Time | Meaning |
|---|---|
| Post-warm-up baseline | Steady state before workload |
| Peak during workload | Highest usage while active |
| Immediately after drain | After requests/tasks finish |
| After cleanup wait | After closes, pool returns, and async cleanup have time to finish |
| Before next cycle | Resources retained for reuse |

Comparing post-cleanup values across cycles is more important than comparing peaks. Peaks can vary with load; steady growth in post-cleanup values is the red flag.

### 10.2. Linear Trends

Example post-cooldown file descriptor counts:

~~~text
Cycle:          1    2    3    4    5    6
Open FD:       42   42   43   42   42   42
~~~

Small fluctuations around the baseline may reflect noise or background activity.

Another example:

~~~text
Cycle:          1    2    3    4    5    6
Open FD:       42   47   52   57   62   67
~~~

With identical workloads and cooldowns, a steady climb of 5 FDs per cycle warrants investigation. Identify which FDs are newly appearing and which component owns them.

### 10.3. Slope and Growth Rate

You can compute a simple slope:

~~~text
slope = (post_value_last - post_value_first)
        / (cycle_last - cycle_first)
~~~

A consistently positive slope across many cycles suggests accumulation. Still, rule out warm-up, cache growth, pool ramp-up, and workload drift.

For noisy metrics, use medians/percentiles or regression across many points. Never judge from just two snapshots.

### 10.4. Plateaus Are a Key Signal

A pool may grow over the first few cycles until reaching max size, then hold steady. This is a legitimate plateau if:

- Total pool size does not exceed configuration.
- Active/borrowed drops to 0 after drain.
- Idle count stays within bounds.
- Pending acquisitions return to 0.
- Acquire timeouts do not rise.
- Resource lifetimes and wait times remain healthy.

A resource count holding at a plateau does not indicate a leak. Conversely, a count continuing to climb past pool limits demands investigation.

### 10.5. Acceptance Criteria

Define acceptance criteria before running tests:

- `open_after_cleanup` returns to baseline ± tolerance.
- `active_after_drain` equals 0 or an explained background level.
- `pending_after_drain` equals 0.
- `close_failures_total` does not increase.
- FD/socket/thread counts do not grow linearly.
- Native bytes/live allocations do not grow without bound.
- Pool idle count does not exceed max size.
- RSS may plateau without an uncontrolled upward slope.

Set tolerances realistic for the application. Do not demand RSS return exactly to baseline if allocators or pools are designed to retain memory for reuse.

## 11. Distinguishing Leaks from Legitimate Retention

### 11.1. Connection Pools

Pools retain idle connections to avoid the cost of creating new ones. Track total, active, idle, pending, max, and acquire timeouts.

A pool sitting steadily at max size with low active and high idle counts can be completely valid. If active does not drop after requests finish, check for borrowers retaining connections or unclosed transactions.

### 11.2. Thread Pools

Worker threads typically outlive individual tasks for reuse. Thread count not dropping to 0 after each cycle is normal while the pool stays running.

Compare against the configured maximum, active workers, queue size, and thread states. Thread counts climbing cycle over cycle may indicate new executors being created without shutdown.

### 11.3. Direct Buffers and Native Allocators

Native memory may be retained for reuse. After wrappers become unreachable, cleanup can happen asynchronously. Allocators can keep arenas even after blocks are freed.

Measure live allocations or buffer pool usage alongside RSS. Never use RSS alone to conclude direct memory was not released.

### 11.4. Background File Descriptors

The JVM and frameworks hold descriptors for logs, JARs, selectors, DNS, monitoring agents, and native runtimes. Record the baseline after startup and warm-up.

Inspect new descriptors by target/path/type to find which category grows. Counting total FDs alone does not show who opened them.

### 11.5. TCP TIME_WAIT

`TIME_WAIT` is a kernel-managed TCP state after closing connections. It can persist after the Java socket has closed. Do not treat all `TIME_WAIT` sockets as application socket leaks.

Inspect which process owns the sockets, their states, local/remote endpoints, and lifetimes.

## 12. Testing All Exit Paths

Resources are often closed on the happy path while missed on error paths. Testing must cover:

- Normal completion.
- Exceptions during processing.
- Timeouts or cancellation.
- Partial initialization.
- Acquire errors after creating part of a resource.
- Retries.
- Concurrent closes.
- Shutdown while operations are running.
- In-flight native callbacks.
- Pool eviction or validation failures.

### 12.1. Partial Initialization

If a constructor creates multiple resources and a later step fails, previously created resources must be cleaned up. A factory method can use `try/finally` or ownership helpers to avoid leaks on partial initialization.

### 12.2. Exception Suppression

Try-with-resources handles close exceptions using suppressed exceptions. When logging, preserve both the primary exception and suppressed exceptions so cleanup failures are never lost.

### 12.3. Cancellation and Timeouts

Cancelling a task does not automatically close every resource. Test interruption, cancellation callbacks, and resource ownership. Socket reads may require closing the socket or setting timeouts to unblock stuck threads.

### 12.4. Shutdown

Shutdown must be ordered:

1. Stop accepting new work.
2. Stop or drain queues per policy.
3. Wait for running tasks within a defined deadline.
4. Cancel/interrupt overdue tasks if permitted by contract.
5. Close connections, channels, executors, and native resources.
6. Verify active, pending, and resource counts.
7. Log any still-open resources before process exit.

Do not rely on shutdown hooks as the sole lifecycle manager. Components should expose close/stop APIs invoked in the application lifecycle, using hooks only as a final safeguard where appropriate.

## 13. Exercise: Confirming Resources Return to Baseline

### 13.1. Experimental Setup

Build a service that opens a file or socket per request using try-with-resources to guarantee close. Each cycle processes the same number of requests, followed by drain and cooldown.

Record these columns:

~~~text
cycle
requests_started
requests_completed
resources_created_total
resources_close_attempts_total
resources_closed_total
resources_open_after_drain
fd_count_after_drain
thread_count_after_drain
heap_used_after_drain
direct_buffer_used_after_drain
rss_after_drain
~~~

### 13.2. Execution Steps

1. Start the JVM with a fixed configuration.
2. Wait for warm-up to finish.
3. Capture baseline JVM and OS metrics.
4. Run 100 requests at the defined concurrency.
5. Wait for requests to finish and queues to drain.
6. Close scoped resources.
7. Wait for the defined cooldown.
8. Take post-cycle snapshots.
9. Repeat at least 20 times or for the planned test duration.
10. Plot post-cycle values by cycle index and inspect slope and plateaus.

### 13.3. Expected Results

When resources are properly closed:

- `resources_open_after_drain` returns to 0 or an explained background level.
- `resources_closed_total` increases by the number of closes required by acquisitions.
- `close_failures_total` does not increase.
- FD count fluctuates steadily around the baseline.
- Thread count stays within pool bounds.
- Direct/native metrics stabilize after the cleanup window.
- RSS may plateau due to allocator/OS behavior without unbounded growth.

If any metric climbs, pinpoint the resource type and owner before applying a fix. Never raise memory limits or force GC to hide a trend.

## 14. Exercise: Verifying a Connection Pool

For a connection pool, record:

- Total physical connections.
- Active/borrowed connections.
- Idle connections.
- Pending acquisition requests.
- Acquire timeout count.
- Connection creation/destruction counts.
- Max/min pool size.
- Connection lifetime and usage duration.

Run 20–50 cycles with identical request counts:

1. Wait for pool initialization/warm-up.
2. Record baseline.
3. Apply steady load.
4. Wait for requests and transactions to finish.
5. Confirm active count returns to 0.
6. Wait for idle eviction if testing eviction.
7. Take snapshots.
8. Repeat.

A pool configured with min size 5 may keep 5 idle connections after a cycle. That is valid if active returns to 0, total remains within min/max, and pending does not grow.

## 15. Exercise: File Descriptors and Native Resources

On Linux staging:

1. Obtain the JVM PID.
2. Count `/proc/<pid>/fd`.
3. Record each descriptor's target or run `lsof -p`.
4. Run a repeated workload opening and closing files/sockets.
5. Drain and take an FD snapshot after each cycle.
6. Group descriptors by file, socket, pipe, `eventfd`, or other type.
7. Check socket states with `ss`.
8. Compare against application resource counters.

If total FDs grow, identify which cycle introduced the new descriptors. Use thread dumps, JFR, or logs to find the opening call path. On Windows, use Process Explorer or Performance Monitor to compare handle counts and handle types where supported.

## 16. Exercise: Verifying Direct and Native Memory

1. Enable NMT summary at startup if needed.
2. Record heap used/committed and `BufferPoolMXBean`.
3. Run a workload allocating direct buffers or native resources.
4. Close/clear owners per the proper API.
5. Wait for the cleanup window.
6. Capture NMT diff, buffer pool metrics, and RSS.
7. Repeat across multiple cycles.
8. Distinguish live bytes, committed/retained memory, and RSS.

Do not call `System.gc()` between cycles as a cleanup mechanism. If running a dedicated test to observe `Cleaner`/GC behavior, label it explicitly as a diagnostic test and never use it as evidence of production lifecycle correctness.

## 17. Interpreting Results and Identifying Root Causes

| Post-Cooldown Symptom | Investigation Direction |
|---|---|
| Open resources climb steadily per cycle | Missing close, untracked ownership transfer, or cleanup failures |
| `created` grows, `destroyed` stays flat, pool total stable | Likely pool reuse; check active/idle |
| Active connections do not return to 0 | Borrowers retaining connections, open transactions, or unclosed result sets |
| FDs climb while app open gauge stays flat | Descriptors opened outside instrumentation or missing metric scope |
| Thread count rises every cycle | Unshut-down executors/workers or native thread leaks |
| Heap stable, RSS climbs, NMT stable | Native libraries, allocators, or mappings outside NMT |
| Direct buffer usage climbs | Buffer wrappers/references or pools retaining buffers |
| Native live bytes drop, RSS holds plateau | Allocator retention, fragmentation, or OS working set |
| Close failures increase | Buggy cleanup path; check exceptions and resource-specific semantics |
| `TIME_WAIT` grows while process FDs drop | Kernel TCP lifecycle / connection churn; not necessarily a Java leak |
| Pool pending grows and acquire timeouts appear | Pool capacity, slow operations, or unreturned connections |

This table provides initial hypotheses. Confirm using resource identities, owners, timestamps, and appropriate tooling.

## 18. Verification Report

A solid report is reproducible and auditable. Document:

### 18.1. Environment

- JDK vendor/version and JVM flags.
- OS/container version.
- CPU quota, memory limit, PID/FD limits.
- Framework, driver, and native library versions.
- Thread/connection/resource pool configurations.

### 18.2. Workload

- Number of cycles.
- Request count per cycle.
- Concurrency and payload.
- Warm-up duration.
- Drain/cooldown duration.
- Retries, timeouts, and error rates.

### 18.3. Results

- Baseline, peak, and post-cleanup values for each metric.
- Min/median/p95/max where metrics have distributions.
- Slope across cycles.
- Close successes/failures.
- Pool active/idle/pending.
- FDs/sockets/threads/native memory.
- JFR, thread dumps, or heap dumps if collected.

### 18.4. Conclusion

Conclude that a resource lifecycle is verified only when:

- All critical resource types have direct metrics or equivalent evidence.
- Cleanup is verified across the main exit paths.
- Post-cycle values return to baseline or an explained plateau.
- No uncontrolled upward trend appears over the test duration.
- Pool/cache and OS limits are respected.
- Resources that could not be observed directly are explicitly noted.

If a resource lacks direct metrics, state the limitation and the indirect evidence used. Never claim absolute "zero leaks" after a single short run or single workload.

## 19. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| If an object has no references, the resource is closed | GC reachability does not replace deterministic close |
| Calling close means release succeeded | Measure close successes/failures and post-close state |
| A connection pool holding sockets is a leak | Idle resources within pool limits can be valid behavior |
| A thread pool must drop to 0 after every request | Worker threads stay alive for reuse |
| RSS not dropping means cleanup failed | Allocators/OS can retain memory after release |
| `TIME_WAIT` is a leaked Java socket | `TIME_WAIT` is managed by the TCP kernel after close |
| One snapshot is enough to conclude | Multiple cycles with identical workloads and cooldowns are needed |
| `close` counter matching `create` counter is enough | You need open gauges, active/idle counts, and transfer/eviction semantics |
| `System.gc()` is how you release resources | GC does not replace close and gives no timing guarantee |
| `Cleaner` guarantees immediate closing | `Cleaner` is asynchronous and should only be a fallback |
| Heap dumps contain all native resources | You need OS/native metrics for FDs, handles, and native allocations |
| Metric growth during warm-up is a leak | It can be lazy initialization or pool ramp-up |

## 20. Checklist Before Confirming a Resource Lifecycle

- Does each resource type have a clear owner?
- Do acquire, use, transfer, and release have explicit contracts?
- Do both the happy path and all error paths perform cleanup?
- Are close attempts, close successes, and close failures tracked as separate metrics?
- Does the resource pool distinguish physical total, active, and idle?
- Was the baseline captured after warm-up?
- Are workload and concurrency identical across cycles?
- Are drain and cooldown longer than cleanup/eviction intervals?
- Are there enough post-cycle snapshots to evaluate slope?
- Were FD/socket/handle/thread counts cross-checked at the OS level?
- Are NMT, heap, direct buffer, and RSS scopes understood accurately?
- Are `TIME_WAIT`, idle pools, or allocator retention being confused with leaks?
- Were exceptions, timeouts, cancellation, partial init, and shutdown tested?
- Were acceptance criteria and tolerances defined before testing?
- Does the report state observation scope and conclusion limits?

## Key Takeaways

To prove resources are properly released, measure across lifecycles and repeat identical workloads over multiple cycles. Distinguish created/destroyed physical resources from acquired/returned leases, active resources from idle pooled resources, and live native memory from memory retained by allocators for reuse. Use try-with-resources and clear ownership for deterministic cleanup; `Cleaner` is only a fallback. Combine application counters/gauges, JMX, `BufferPoolMXBean`, NMT, JFR, thread dumps, and OS metrics such as FDs, sockets, handles, RSS, or cgroup memory. After drain and cooldown, post-cycle values should return to baseline or a justified plateau without unbounded growth. A single snapshot or RSS number alone is never enough to prove a leak or verify release.
