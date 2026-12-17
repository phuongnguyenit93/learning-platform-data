# Measuring Thread Count, Thread States, and Deadlocks

## Why Observe Threads?

Threads are the JVM's execution units. An application can have threads serving HTTP requests, calling databases, processing messages, running schedulers, executing background jobs, and operating the JVM itself. When threads block too long, wait on locks, wait for connections, or are created excessively, request latency climbs even if CPU remains low.

Thread observation helps answer:

- How many platform threads are alive, and is the count growing or stable?
- Which pool's threads are active, waiting, blocked, or terminated?
- Are threads waiting on monitors, locks, conditions, queues, or I/O?
- Is there a true deadlock cycle, or merely pool starvation, overload, or a slow dependency?
- Does the JVM thread count match the native threads managed by the OS/container?

You cannot conclude a system is healthy from a single thread count number. Combine counts, states, stack traces, CPU time, queue/pool metrics, request latency, and container PID limits.

## 1. Types of Threads in the JVM

### 1.1. Platform Threads

A platform thread typically maps to a native OS thread. Threads created by web servers, executors, JDBC drivers, schedulers, and the JVM consume native stack memory, thread-local state, kernel scheduling resources, and PID slots.

Creating too many platform threads can cause:

- Higher native memory consumption from stacks and thread management structures.
- Higher context switching and scheduler overhead.
- Hitting OS or container PID/thread limits.
- Slower startup/shutdown and more threads to inspect during diagnostics.

### 1.2. Virtual Threads

Virtual threads are lightweight threads managed by the JVM and scheduled onto a pool of carrier platform threads. The number of virtual threads can far exceed the number of carrier threads. Virtual threads do not create one dedicated native OS thread per virtual thread.

Therefore, distinguish:

- Platform thread count: live Java platform threads.
- Virtual thread count: live or created virtual threads over an interval.
- Carrier/platform worker count: threads actually running virtual threads at observation time.
- OS thread count: native threads held by the process.

`ThreadMXBean.getThreadCount()` and standard `ThreadMXBean` counters primarily reflect platform threads; do not treat them as the application's total virtual threads. For virtual threads, use JFR events, dump tools that support virtual threads, and framework/runtime-specific metrics appropriate for your JDK.

### 1.3. Daemon vs. Non-Daemon

Daemon threads do not keep the JVM alive once no non-daemon threads remain. Non-daemon threads can delay shutdown if not stopped properly.

Monitoring daemon counts is useful when checking schedulers or library threads, but daemon does not mean safe to leak. Daemon threads still consume native resources and can retain objects, sockets, or classloaders.

### 1.4. Threads Created by the JVM and Libraries

Thread count includes more than application-created threads. The JVM runs GC workers, JIT compilers, service threads, signal dispatchers, and other internal threads. Native libraries, drivers, agents, or frameworks may also spawn threads.

When thread count rises, classify groups by thread name, stack trace, and creation source; do not attribute the entire increase to application executors.

## 2. Measuring Thread Count with ThreadMXBean

`java.lang.management.ThreadMXBean` provides management metrics for platform threads in the current JVM. Retrieve the bean via `ManagementFactory`:

    import java.lang.management.ManagementFactory;
    import java.lang.management.ThreadMXBean;

    ThreadMXBean threads = ManagementFactory.getThreadMXBean();

    int live = threads.getThreadCount();
    int daemon = threads.getDaemonThreadCount();
    int peak = threads.getPeakThreadCount();
    long started = threads.getTotalStartedThreadCount();

Key values:

| API | Meaning | Usage |
|---|---|---|
| `getThreadCount()` | Number of live platform threads | Current gauge |
| `getPeakThreadCount()` | Peak live platform threads since JVM start or peak reset | Detect thread bursts |
| `getTotalStartedThreadCount()` | Total platform threads created since JVM start | Calculate thread creation rate |
| `getDaemonThreadCount()` | Number of live daemon platform threads | Analyze background threads |
| `getAllThreadIds()` | IDs of live platform threads | Capture ID snapshot for investigation |

`getTotalStartedThreadCount()` is a monotonically increasing counter, not the live thread count. If this counter grows continuously while `getThreadCount()` stays flat, the application may be churning threads (creating and destroying them repeatedly).

### 2.1. Calculating Thread Creation Rate

Take two counter samples separated by a time interval:

    startedPerSecond =
            (startedNow - startedBefore) / elapsedSeconds

For example, if total started threads increases by 600 over 60 seconds, the average rate is 10 platform threads/second. If live thread count does not climb, the application may be churning threads rather than leaking live threads.

Do not use this counter alone to declare a leak. Combine live thread count, peak, thread names, and executor lifecycles.

### 2.2. Checking CPU Time Measurement Support

`ThreadMXBean` can report per-thread CPU time if supported by the JVM and enabled:

    if (threads.isThreadCpuTimeSupported()) {
        if (!threads.isThreadCpuTimeEnabled()) {
            threads.setThreadCpuTimeEnabled(true);
        }
        long[] ids = threads.getAllThreadIds();
        for (long id : ids) {
            long cpuNanos = threads.getThreadCpuTime(id);
            // -1 can mean the thread no longer exists or cannot be measured.
        }
    }

CPU time distinguishes CPU-intensive threads from threads that mostly wait. Verify permissions and JVM support; enabling measurement can add overhead. Sample periodically and compare CPU time deltas rather than interpreting cumulative totals as instantaneous CPU utilization.

### 2.3. Setting Limits and Baselines

There is no single standard thread count for all JVMs. Baselines depend on:

- CPU count/container quota and workload type.
- Web server and executor worker counts.
- JDBC/HTTP client pools, schedulers, and message consumers.
- Thread stack size and memory limits.
- Virtual threads, carrier threads, and native libraries.

Set alerts relative to the service's baseline and container PID limits. For instance, alert when platform thread count grows faster than baseline, reaches a high fraction of the thread budget, or rises continuously after each deployment. Specific thresholds must be measured in load tests.

## 3. Reading Thread States

Java defines six states in `Thread.State`. These are logical JVM states, not a direct mirror of OS scheduler states.

| State | Meaning | What to Inspect |
|---|---|---|
| `NEW` | Thread created but not yet started | Typically absent from live-thread snapshots |
| `RUNNABLE` | Executing or ready to run in the JVM | CPU time, stack frames, and OS scheduling |
| `BLOCKED` | Waiting for a monitor lock to enter or re-enter a `synchronized` block/method | Lock name, owner, and stack trace |
| `WAITING` | Waiting indefinitely for another thread/action | `Object.wait`, `Thread.join`, `LockSupport.park`, or lock/condition |
| `TIMED_WAITING` | Waiting with a timeout | `Thread.sleep`, timed wait/join/park |
| `TERMINATED` | Finished execution | No longer a live thread |

### 3.1. RUNNABLE Does Not Mean Using CPU

`RUNNABLE` covers both threads actively executing and threads ready to run while waiting for CPU. Certain native or I/O operations can also appear `RUNNABLE` even when the thread consumes negligible CPU.

To identify CPU-bound threads, collect per-thread CPU time at two timestamps and compute deltas. Correlate with process CPU, container CPU throttling, and stack traces. A `RUNNABLE` thread in a single snapshot does not prove a hot loop.

### 3.2. BLOCKED Usually Involves Monitor Locks

`BLOCKED` means a thread is waiting to enter an intrinsic monitor guarded by `synchronized`. `ThreadInfo` can report the lock name and the thread owning the lock.

If many threads are `BLOCKED` on the same lock, inspect the owner thread and corresponding `synchronized` block. The owner might be running CPU work, waiting on I/O inside the `synchronized` block, or waiting for another resource. Holding a monitor across network/database calls stretches the critical section and amplifies contention.

### 3.3. WAITING Can Be Normal

`ThreadPoolExecutor` workers are normally `WAITING` or `TIMED_WAITING` when the queue is empty and they wait for tasks. Threads awaiting conditions, latches, or `Future`s can also be `WAITING`.

`WAITING` warrants investigation when:

- Requests are holding critical resources while waiting.
- Wait duration exceeds the latency budget.
- Many threads wait on a lock/condition without making progress.
- Threads do not return to `RUNNABLE` even after the wake-up condition occurs.
- Queue or in-flight work rises while workers fail to process tasks.

### 3.4. TIMED_WAITING and Sleep

`TIMED_WAITING` can represent intentional sleep/backoff, timed queue polls, or timed lock acquisition. Many threads sleeping in retry backoff may be expected, though if they hold connections/permits while sleeping, capacity remains tied up.

Do not alert just because `TIMED_WAITING` count is high. Inspect stack traces to see whether threads are sleeping, parked, waiting, or waiting on a specific API timeout.

## 4. Capturing ThreadInfo and Stack Traces

`ThreadMXBean` provides `ThreadInfo` for thread IDs. Take a snapshot of IDs and fetch info:

    long[] ids = threads.getAllThreadIds();
    ThreadInfo[] infos = threads.getThreadInfo(ids, 100);

A stack depth of 100 frames here is just an example. Choose an appropriate `maxDepth` to limit payload size. A thread may terminate between fetching IDs and fetching `ThreadInfo`; the corresponding array element can be `null`.

Useful fields in `ThreadInfo`:

| Field/API | Meaning |
|---|---|
| `getThreadName()` | Thread name |
| `getThreadState()` | State at snapshot time |
| `getBlockedTime()` | Cumulative time spent `BLOCKED` if monitor contention monitoring is supported/enabled |
| `getBlockedCount()` | Number of times the thread entered `BLOCKED` |
| `getWaitedTime()` | Cumulative time spent `WAITING`/`TIMED_WAITING` if wait monitoring is supported/enabled |
| `getWaitedCount()` | Number of wait entries |
| `getLockName()` | Monitor or synchronizer being awaited |
| `getLockOwnerName()`/`getLockOwnerId()` | Thread owning the lock, if any |
| `getStackTrace()` | Stack trace at capture time |

Blocked/waited times are cumulative per-thread metrics and may return `-1` if unavailable. Enabling contention monitoring can add overhead; enable only when needed and check JVM support.

You can check and enable contention monitoring when measuring blocked/waited times:

    if (threads.isThreadContentionMonitoringSupported()
            && !threads.isThreadContentionMonitoringEnabled()) {
        threads.setThreadContentionMonitoringEnabled(true);
    }

This is a diagnostic configuration step and should not be toggled repeatedly on every request or metric scrape. Record when it was enabled to interpret when counters start accumulating.

### 4.1. Structured Thread Naming

Name workers by service and pool, for example:

    orders-http-1
    orders-db-3
    report-export-2
    cache-refresh-1

Stable names help group thread dumps and distinguish pools. Avoid embedding request IDs, user IDs, or dynamic values in thread names, which hampers readability and can inflate dashboard cardinality.

### 4.2. Counting States by Group

You can group `ThreadInfo` by `Thread.State`:

    Map<Thread.State, Long> counts = Arrays.stream(infos)
            .filter(Objects::nonNull)
            .collect(Collectors.groupingBy(
                    ThreadInfo::getThreadState,
                    Collectors.counting()));

This is a point-in-time snapshot. Threads can change state immediately after sampling; do not sum state counts across multiple snapshots as if they represented unique threads.

### 4.3. Do Not Capture Stack Traces on Every Metric Scrape

`ThreadInfo` and stack traces are heavier than reading a gauge. Metric scrapes should collect sampled aggregate counts/states at a reasonable interval. Capture full stack dumps only upon alerts or investigations; bound frequency and retention because dumps can be large.

### 4.4. Thread Names Are Not Permanent Identifiers

Thread IDs are unique within a JVM lifetime per current contract, though they may be reused after a thread terminates. Do not use thread IDs as cross-restart identities. Attach timestamps, process start times, and instance IDs to diagnostic artifacts.

## 5. Detecting Deadlocks with ThreadMXBean

A deadlock is a resource-wait cycle in which each thread in the cycle holds a lock/resource and waits for a resource held by another thread in the cycle. No thread in the cycle can progress without external intervention.

### 5.1. Monitor Deadlocks vs. Ownable Synchronizer Deadlocks

Two commonly used APIs:

- `findMonitorDeadlockedThreads()`: finds deadlock cycles involving intrinsic object monitors, typically `synchronized`.
- `findDeadlockedThreads()`: finds deadlocks involving both monitors and ownable synchronizers such as `ReentrantLock`.

If the JVM does not support the required usage tracking, these APIs can throw `UnsupportedOperationException`. Check `isObjectMonitorUsageSupported()` and `isSynchronizerUsageSupported()` before relying on monitor/synchronizer details.

### 5.2. Example: Detecting and Logging Thread Details

    long[] deadlockedIds = threads.findDeadlockedThreads();
    if (deadlockedIds != null && deadlockedIds.length > 0) {
        ThreadInfo[] deadlocked =
                threads.getThreadInfo(deadlockedIds, true, true);
        for (ThreadInfo info : deadlocked) {
            if (info == null) {
                continue;
            }
            log.error("Deadlocked thread: name={}, id={}, state={}, lock={}, owner={}",
                    info.getThreadName(),
                    info.getThreadId(),
                    info.getThreadState(),
                    info.getLockName(),
                    info.getLockOwnerName());
            for (StackTraceElement frame : info.getStackTrace()) {
                log.error("  at {}", frame);
            }
        }
    }

`findDeadlockedThreads()` returns `null` when no deadlock is found; when one exists, it returns the thread IDs in the cycle. Record a snapshot and alert once per incident—avoid repeatedly logging stack traces on every poll.

### 5.3. When to Use findMonitorDeadlockedThreads?

The monitor-only API is useful when focusing on `synchronized` monitors or when environments/tooling only support monitor usage. To detect `ReentrantLock` and ownable synchronizer cycles as well, prefer `findDeadlockedThreads()` if supported by the JVM.

### 5.4. Deadlock Detectors Do Not Catch Every Stall

`ThreadMXBean` detects deadlock cycles over JVM-recognized monitors and ownable synchronizers. It does not automatically detect:

- Thread-starvation deadlocks where every executor worker awaits subtasks submitted to the same pool.
- Pool exhaustion where all connections are leased without a lock cycle.
- Held or unreleased semaphore permits that do not form a detector-visible lock cycle.
- Distributed deadlocks across multiple processes/services.
- Livelocks, retry storms, or scheduler-induced thread starvation.

Therefore, "no deadlock detected" does not prove the application is unstuck. Check queues, permits, connection pools, `Future` dependencies, and request progress.

## 6. Collecting Thread Dumps and JFR

### 6.1. Thread Dumps via jcmd

When investigating a running process, run `jcmd` against the JVM PID:

    jcmd <pid> Thread.print -l

Depending on the JDK and environment, `jstack -l <pid>` can also produce a thread dump. Run against the exact process/container and save with timestamp, hostname/instance, PID, JVM version, deployment version, and observed symptoms.

Thread dumps typically show:

- Thread name, ID, priority, and state.
- Stack trace at dump time.
- Awaited monitor/synchronizer and lock owner when provided by JVM/tooling.
- Which threads are `BLOCKED` or `WAITING`.
- Deadlock cycles recognized by the JVM.

Do not send thread dumps to public logging systems if stack traces could expose internal class names, SQL, internal URLs, or sensitive data. Restrict access and retention.

### 6.2. Comparing Multiple Thread Dumps

One snapshot only shows where threads are at a single instant. Taking additional snapshots a few seconds apart helps distinguish:

- Threads advancing through stack frames.
- Threads stuck repeatedly on the same lock or call.
- Workers rotating through normal tasks.
- A group of threads stalled on the same dependency.

If consecutive dumps show the same thread ID, identical stack, and identical lock owner, that is strong evidence of prolonged waiting. Still, a repeated stack can also be polling or intentional waiting; cross-reference request deadlines and pool metrics.

### 6.3. Reading a Lock Cycle in a Dump

When a deadlock is found, map each thread in the cycle:

| Thread | Holding | Waiting For | Owner |
|---|---|---|---|
| `orders-1` | lock A | lock B | `orders-2` |
| `orders-2` | lock B | lock A | `orders-1` |

Locate the two code paths acquiring locks in opposite orders. Inspect `synchronized` blocks, `ReentrantLock` usage, callbacks, and code calling dependencies while holding locks. Fix acquisition ordering or shorten critical sections; restarting only clears the current state without fixing the root cause.

### 6.4. Using Java Flight Recorder

JFR provides timestamped runtime events with durations to investigate thread lifecycles, monitor contention, thread parking, CPU samples, and virtual thread events depending on the JDK. Example recording via `jcmd`:

    jcmd <pid> JFR.start name=thread-investigation settings=profile duration=120s filename=thread-investigation.jfr

Exact commands, events, and virtual-thread support depend on the JDK release. Check `jcmd <pid> JFR.check` and the event metadata/list of the running JDK. Use short, targeted recordings and bound file sizes.

### 6.5. Notable Events to Inspect

- `ThreadStart` and `ThreadEnd` to observe thread churn.
- `JavaMonitorEnter` to inspect monitor contention.
- `JavaMonitorWait` to inspect wait durations.
- `ThreadPark` to see threads parked on synchronizers/conditions.
- Execution samples to inspect CPU stacks.
- `VirtualThreadStart`, `VirtualThreadEnd`, and `VirtualThreadPinned` when provided by the JDK.

JFR gives time-ordered history, answering what happened before threads stalled. Thread dumps give point-in-time snapshots, useful for seeing where threads sit right now. The two sources complement each other.

## 7. Reconciling JVM Threads with OS and Container Metrics

### 7.1. Why Can the Two Thread Counts Differ?

`ThreadMXBean` reflects Java platform threads managed by the JVM. OS process thread count reflects native threads in the process, including internal JVM threads and native library threads. Virtual threads do not map one-to-one to native threads.

Consequently:

- An OS thread count higher than `ThreadMXBean` count can come from JVM/native threads not represented as Java platform threads.
- A high virtual thread count does not necessarily raise OS thread count proportionally.
- A stable thread count does not rule out approaching the container PID limit due to other processes or non-JVM threads sharing the cgroup.

### 7.2. Checking Linux Process Thread Count

On Linux, check a process's thread count:

    grep '^Threads:' /proc/<pid>/status
    ps -L -p <pid>

Count tasks in cgroup v2 via the pids controller:

    cat /sys/fs/cgroup/pids.current
    cat /sys/fs/cgroup/pids.max

Exact cgroup paths depend on the container runtime and mount layout. `pids.current` is the current number of tasks in the cgroup; `pids.max` is the limit. Near the limit, creating new native threads can fail even if heap is plentiful.

### 7.3. Symptoms of Hitting PID/Thread Limits

The application may encounter thread creation errors such as `OutOfMemoryError: unable to create native thread`. Investigate together:

- `ThreadMXBean` live/peak/total-started counts.
- OS process thread count and cgroup `pids.current`/`pids.max`.
- Number of replicas/processes/jobs sharing the PID cgroup.
- Thread stack size and native memory headroom.
- Thread leaks, unclosed executors, or thread-per-request patterns.

Do not simply raise the PID limit. If the application creates threads without bound, raising the limit only postpones the next exhaustion.

### 7.4. Windows and Other Environments

On Windows or environments without procfs/cgroup v2, use Process Explorer, Performance Monitor, container runtime metrics, or equivalent tools to obtain native thread counts and process limits. Always clarify whether a metric comes from the JVM, OS process, or container.

## 8. Metrics for Executors and Thread Pools

### 8.1. Measure Each Pool Instead of Just Total Threads

For `ThreadPoolExecutor`, useful metrics include:

| API | Meaning |
|---|---|
| `getPoolSize()` | Current worker count |
| `getActiveCount()` | Approximate workers actively executing tasks |
| `getLargestPoolSize()` | Highest worker count ever reached |
| `getTaskCount()` | Approximate total tasks submitted |
| `getCompletedTaskCount()` | Total completed tasks |
| `getQueue().size()` | Number of queued tasks |
| `getQueue().remainingCapacity()` | Remaining queue slots |

These APIs are typically snapshots/estimates, not atomic state reads. Use them to track trends alongside latency and rejections.

### 8.2. Distinguishing Active Workers from RUNNABLE Threads

`getActiveCount()` reflects workers executing tasks per executor state. Thread state `RUNNABLE` is a JVM snapshot state. An active worker may be running code while waiting on native I/O; a `RUNNABLE` thread may also belong to the JVM or a library rather than that pool.

Use thread naming conventions to map pools in thread dumps, while reading queue depth, active workers, and completed tasks directly from each executor to measure capacity.

### 8.3. ForkJoinPool and Schedulers

For `ForkJoinPool`, track parallelism, pool size, active thread count, queued task/submission counts, and steal count. For `ScheduledThreadPoolExecutor`, track scheduled task count, long-running tasks, and queue delays.

A scheduler with too few workers can delay timeouts, heartbeats, and health checks. If a scheduler is shared with blocking work, failure detection itself can stall.

### 8.4. Metric Naming and Cardinality

Define stable metric names per pool/dependency, for example:

    jvm_threads_live
    jvm_threads_peak
    jvm_threads_started_total
    jvm_threads_state{state="blocked"}
    executor_active_workers{pool="orders-db"}
    executor_queue_depth{pool="orders-db"}
    executor_rejected_total{pool="orders-db"}
    executor_completed_total{pool="orders-db"}

These names are illustrative schema examples, not mandatory names across all exporters. Avoid labels with thread IDs, request IDs, or dynamic class names.

## 9. Designing Thread and Deadlock Alerts

### 9.1. Alerting by Impact and Duration

Signals suitable for alerts:

| Signal | Suggested Severity | Action |
|---|---|---|
| `findDeadlockedThreads()` returns at least one thread | Critical | Capture `ThreadInfo`/dump, identify lock cycle and owner |
| Platform thread count near budget or PID limit | Warning/Critical by headroom | Check thread growth, executors, and cgroup |
| Sudden spike in total-started thread rate | Warning | Look for thread churn or thread-per-task |
| Pool active near max, queue growing, rejections appearing | Warning/Critical by SLO | Check dependency latency and queue wait |
| Sustained increase in `BLOCKED` count or blocked time | Warning | Identify monitor owner and critical section |
| Queue wait or request latency exceeds SLO | Critical by service | Correlate workers, locks, connections, and downstream |
| Native thread creation failure | Critical | Check PID limit, stack memory, and thread leaks |

A detected deadlock cycle should trigger an immediate alert. Thread counts or `BLOCKED` counts need evaluation windows/baselines to avoid paging on startup bursts or normal load increases.

### 9.2. Do Not Alert Only on High WAITING Count

Idle executor workers are normally `WAITING`; schedulers and consumer threads park when idle. Alerting purely on `WAITING` counts creates false positives.

Treat `WAITING` as suspicious only when paired with:

- Requests or tasks waiting past deadlines.
- Rising queue depth while completed tasks stall.
- Thread stacks repeating at the same location across multiple snapshots.
- Threads holding connections, permits, or locks while waiting.
- Saturation in the corresponding dependency/pool.

### 9.3. Using Deadlock Gauges and Incident Events

Run deadlock checks on a reasonable cadence and export a gauge of threads in a deadlock. When the gauge transitions from zero to greater than zero, capture diagnostic info once and fire an alert. Retain thread IDs, names, states, lock names, owners, and stack traces in an incident record.

Do not log full stack traces on every scrape. Use alert transitions or deduplication keys by instance and deadlock signature to avoid log storms.

### 9.4. Distinguishing Warnings from Pages

High thread count with normal latency and queues may just reflect higher workload. A few brief `BLOCKED` threads do not necessarily mean an incident. Page on confirmed deadlock cycles, native thread creation failures, nearly exhausted PID headroom, or pool saturation causing SLO violations.

Warnings should fire early when thread growth, queue waits, or blocked durations exceed baseline so operators can investigate before requests fail.

## 10. Distinguishing Deadlock, Starvation, and Pool Exhaustion

These conditions can all hang requests, yet have different causes and fixes:

| Phenomenon | Thread Symptoms | Additional Signals | Detector |
|---|---|---|---|
| Monitor/lock deadlock | A group of threads waiting on locks in a cycle | `ThreadInfo` shows owners and lock cycle | `findDeadlockedThreads()` usually detects |
| Thread starvation | Workers all busy or waiting on subtasks; new tasks have no worker | Queue grows, completed tasks stall | `ThreadMXBean` deadlock detector usually misses |
| Connection pool exhaustion | Workers waiting on `getConnection` or pool acquire | Active connections hit max, pending rises | Correlate pool metrics |
| Semaphore saturation | Threads parked/waiting for permits | Available permits at zero, wait rises | Correlate permit metrics |
| CPU saturation | Many `RUNNABLE` threads, rising CPU time | High CPU quota/throttling, rising latency | CPU metrics and JFR samples |
| Thread leak | Live thread count climbs and does not drop | Thread names repeat per request/job or executor | Count trends, dumps, and lifecycle |
| Thread churn | Total-started grows rapidly, live count may stay flat | High thread creation rate | Counter deltas |
| Livelock | Threads keep running without making progress | CPU may be high, work/requests do not finish | JFR/stacks and business progress |

### 10.1. Signs of Pool Starvation

Suppose an executor has 8 workers. Each worker submits a subtask to the same executor and calls `Future.get()`. All 8 workers are held by parent tasks; 8 subtasks sit in the queue with no free worker to run them. The queue does not even have to be full, yet the system makes no progress.

Thread dumps show workers waiting on `Future`/`CompletableFuture` completion; executor metrics show active count at max, completed tasks frozen, and tasks sitting in the queue. The deadlock detector may return `null` because there is no monitor/synchronizer cycle.

### 10.2. Signs of Connection Pool Exhaustion

If thread stacks pause at `DataSource.getConnection` or pool acquire, inspect active/idle/pending connections and usage duration. Look for long-running transactions, slow queries, or connection leaks. Do not declare a deadlock simply because many threads are `WAITING` on a pool.

### 10.3. Signs of Monitor Contention Without Deadlock

Many `BLOCKED` threads waiting on one monitor indicate contention. If the owner still advances and releases the lock, it is not yet a deadlock. If the owner blocks on I/O inside a `synchronized` block, contention can stretch and cause indirect starvation.

### 10.4. Signs of Thread Leaks and Churn

Thread leaks typically show live count or threads sharing a prefix rising across load cycles and failing to drop after load subsides. Thread churn shows a high total-started rate despite stable live counts. Check executors created per request, unclosed schedulers, thread factories, and application context lifecycles.

## 11. Preventing Deadlocks and Thread Starvation

### 11.1. Enforce Consistent Lock Acquisition Ordering

If an operation requires multiple locks, establish a global ordering—for example, always acquire the account lock before the inventory lock. Every code path must follow the exact same order. If one path acquires them in reverse order, two threads can each hold one lock and wait on the other.

### 11.2. Do Not Hold Locks Across I/O

Avoid HTTP calls, JDBC queries, file I/O, or queue waits while holding a `synchronized` monitor or `ReentrantLock`. Copy required state inside a short critical section, release the lock, and then perform I/O. If state validation and updates are needed, use versioning/compare-and-set or revalidate after external calls.

### 11.3. Use Timed Locks and Deadlines

When requests carry deadlines, use `tryLock(timeout, unit)` with the remaining budget instead of an unbounded `lock()`. Timeouts allow callers to abandon waiting, though they do not automatically fix lock-order inversions or guarantee an operation has stopped.

### 11.4. Do Not Block Waiting on Subtasks in the Same Bounded Pool

Prefer asynchronous composition instead of submitting subtasks and calling `Future.get()` inside workers of the same executor. If blocking is required, use a separate executor whose capacity fits inside the global thread budget and forms no dependency cycles across pools.

### 11.5. Use Conditions Correctly

When waiting on a condition, always check the predicate in a loop because threads can wake spuriously or another thread may alter the condition before the lock is reacquired:

    lock.lock();
    try {
        while (!conditionIsMet()) {
            condition.await();
        }
        consumeAvailableResource();
    } finally {
        lock.unlock();
    }

Ensure every predicate update path sends the appropriate `signal`/`signalAll`. Missing signals can cause indefinite waits that look like hangs without any deadlock cycle.

### 11.6. Keep Executor Lifecycles Explicit

Create executors at application lifecycle boundaries, reuse them, and shut them down cleanly. Do not create a new fixed thread pool or scheduler per request. On shutdown, stop accepting new tasks, wait for active tasks within a deadline, and cancel/interrupt per contract.

### 11.7. Keep Monitoring Paths Independent

Health checks, deadlock detectors, and telemetry exporters must not depend on the very executor they monitor if that executor could suffer starvation. Use a dedicated scheduler/management path with bounded capacity, keeping thread counts and timeouts capped so monitoring never becomes a new leak source.

## 12. Observing Virtual Threads and Securing Management Endpoints

### 12.1. ThreadMXBean Is Not a Virtual-Thread Inventory

Standard `ThreadMXBean` APIs manage platform threads. Do not infer total virtual threads from `getThreadCount()`, `getAllThreadIds()`, or platform thread state counts. An application can have tens of thousands of virtual threads while using only a small number of carrier threads.

To observe virtual threads:

- Use JFR virtual-thread events if provided by the running JDK.
- Use thread dump/diagnostic tooling supporting virtual threads for that exact JDK release.
- Track in-flight tasks, queues/admission, and concurrency limits at the application layer.
- Track carrier threads and pinning events when the application executes blocking operations.

### 12.2. Virtual Thread Pinning

A virtual thread becomes pinned when it cannot unmount from its carrier in specific runtime/native situations. When a pinned thread blocks, the carrier platform thread remains held, reducing capacity to run other virtual threads.

The JFR `VirtualThreadPinned` event, when available in the JDK, helps identify the stack and duration of pinning. Pinning behavior varies across JDK releases; do not carry assumptions from one version to every runtime. Inspect event metadata and guidance for your exact JDK.

### 12.3. Virtual Thread Dumps Depend on the JDK

Newer JDKs provide dedicated virtual-thread dump commands or JSON formats. Check supported commands with `jcmd <pid> help` and the help text for the `Thread` command on the target runtime. Do not assume `Thread.print` lists all virtual threads on every JDK.

### 12.4. Securing JMX and Diagnostic Endpoints

Thread dumps, JMX, and JFR can expose internal packages, SQL, URLs, tenant names, stack frames, and operational details. Grant access only to authorized operators/service accounts; enforce TLS/authentication when enabling remote JMX, restrict network exposure, and audit dump/recording actions.

Never expose management ports directly to the internet. Apply short retention and incident-scoped access controls to dump/JFR artifacts.

## 13. Thread Incident Investigation Runbook

When request latency climbs, thread count looks abnormal, or a deadlock alert fires, proceed in order:

1. Record start time, instance/PID, deployment version, request rate, error rate, and affected SLOs.
2. Capture metrics: live/peak/total-started platform threads, daemon count, state counts, process CPU, OS thread count, and cgroup PID headroom.
3. Capture per-executor metrics: active/max workers, queue depth, completed task rate, and rejected count.
4. Capture connection pool, semaphore/permit, queue wait, and downstream latency metrics to see what threads are waiting on.
5. Run a deadlock check via `ThreadMXBean`; if a cycle exists, save `ThreadInfo`, lock owners, and stacks.
6. If the cause remains unclear, capture at least two thread dumps separated by a short interval and compare thread IDs, states, stack frames, and lock owners.
7. If contention history or thread churn is needed, capture a short JFR recording and analyze relevant events.
8. Classify the issue as deadlock, monitor contention, thread starvation, pool exhaustion, CPU saturation, thread leak/churn, or native PID exhaustion.
9. Reduce admission or pause offending workloads to preserve capacity for critical requests. Restart only when needed to restore service and after capturing sufficient evidence.
10. After mitigation, confirm queues/pending drain, workers finish tasks, thread count stabilizes, request latency recovers, and breakers/dependencies return to normal.

### 13.1. When a True Deadlock Is Found

- Identify all threads in the cycle and resource/lock owners.
- Locate code paths acquiring locks in differing orders or holding locks across I/O.
- Assess which requests and transactions are impacted.
- If immediate recovery is required, perform a controlled instance restart after saving dumps; avoid restarting all replicas simultaneously.
- Fix the root cause and add regression tests for lock ordering/lifecycle.

### 13.2. When No Deadlock Exists but Requests Hang

Check active workers, queues, `Future` dependencies, JDBC/HTTP pool pending counts, semaphore permits, and downstream latencies. A system can have zero deadlock cycles while every worker waits on an exhausted resource.

### 13.3. When Thread Count Climbs Continuously

Compare live count against total-started rate and peak. Group threads by prefix/stack. Check for repeatedly created executors or schedulers, non-terminating tasks, thread factories, and shutdown hooks. If OS thread count climbs faster than JVM platform count, inspect native libraries and cgroup PIDs.

## 14. Testing Thread Monitoring and Deadlock Detection

Test or staging suites should cover:

1. Creating platform threads with clear lifecycles; verifying live, peak, daemon, and total-started counters behave as expected.
2. Inducing controlled thread churn; verifying total-started rate climbs while live count stays stable.
3. Inducing brief `synchronized` contention; verifying `BLOCKED` counts/stacks are observable and owners are identified.
4. Creating a monitor deadlock in an isolated test process; verifying `findMonitorDeadlockedThreads()` and `findDeadlockedThreads()` return the cycle.
5. Creating a `ReentrantLock` deadlock in an isolated test process; verifying `findDeadlockedThreads()` detects the ownable synchronizer cycle.
6. Inducing a thread-starvation deadlock in an executor test; verifying the deadlock detector may report nothing while queue/active/completed metrics reveal stalled progress.
7. Exhausting a connection pool; verifying thread dumps show acquire waits and pool metrics show pending borrowers.
8. Running CPU-bound tasks; verifying CPU time deltas and JFR execution samples pinpoint the CPU-consuming stacks.
9. Having idle `WAITING` workers on an empty queue; verifying alerts do not fire merely for high `WAITING` counts.
10. Simulating thread leaks/churn; verifying alerts trigger on live-count trends and total-started rates.
11. Checking cgroup PID headroom in container staging; verifying native thread pressure alerts before hitting the hard limit.
12. With virtual threads, verifying dashboards do not treat `ThreadMXBean` as total virtual threads and JDK-appropriate JFR/tooling observes needed events.

Deadlock tests can leave threads permanently stuck. Run them in a forked JVM/process with a timeout and terminate the process once assertions finish; do not hang the main test suite or leave deadlocked non-daemon threads behind.

### 14.1. Pass Criteria

- Thread count and state metrics accurately reflect platform thread scope.
- Deadlock detectors catch monitor and ownable synchronizer cycles supported by the JVM.
- Thread starvation and pool exhaustion are visible via executor/pool metrics even when the deadlock detector reports nothing.
- Thread dumps include names, states, stacks, and lock owners sufficient for tracing.
- Alerts do not fire simply because workers sit idle in `WAITING`.
- Diagnostic collection enforces limits on frequency, size, and access control.
- Workloads return to normal after load/wait tests end without leaking threads or executors.

## 15. Common Observation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `ThreadMXBean` count as total virtual threads | Underestimates virtual threads | Use JFR and virtual-thread-aware tooling |
| Treating `RUNNABLE` as active CPU usage | Misdiagnoses CPU saturation | Compare per-thread CPU time deltas and process CPU |
| Alerting on all `WAITING` threads | False positives when workers are idle | Combine stacks, queues, deadlines, and resource ownership |
| Counting `BLOCKED` without inspecting owners | Fails to locate bottleneck critical section | Capture `ThreadInfo`, lock names, owners, and stacks |
| Capturing only one thread dump | Cannot tell whether threads are progressing | Compare multiple snapshots over time |
| Assuming no deadlock means no stall | Misses starvation and pool exhaustion | Check executor, connection, and permit metrics |
| Measuring only JVM thread count | Misses native thread/PID pressure | Correlate OS and cgroup PID metrics |
| Capturing full stacks on every scrape | Increases overhead and log volume | Aggregate metrics; dump on incidents |
| Leaving contention monitoring on unchecked | Adds runtime overhead | Enable only when needed and measure impact |
| Merging all pools into one thread gauge | Hides which workload is stalled | Track metrics per stable pool/dependency |
| Logging dumps without instance/time/version | Hard to correlate with incidents and deployments | Attach metadata to diagnostic artifacts |
| Exposing JMX/diagnostic ports publicly | Leaks runtime info and stack details | Auth, TLS, network restrictions, and auditing |

## 16. Production Review Checklist

Before deploying thread observability to production, confirm:

1. Are live, peak, total-started, and daemon platform-thread metrics collected?
2. Are state counts and per-service/workload baselines defined?
3. Are platform threads, virtual threads, carrier threads, and OS threads distinguished?
4. Is CPU time sampling or JFR available when analyzing CPU-bound threads?
5. Is there a stable per-pool thread naming convention?
6. Are `ThreadInfo`/stack traces, lock owners, and deadlock detection available?
7. Are monitor deadlocks distinguished from ownable synchronizer deadlocks?
8. Are executor active/max, queue depth, completed, and rejection metrics collected?
9. Are connection pool/permit metrics available to identify resource waits?
10. Are OS thread counts and cgroup PID headroom cross-checked?
11. Do alerts avoid firing solely on `WAITING` or normal high thread counts?
12. Are thread dump/JFR runbooks, retention, and secure access controls in place?
13. Have monitor deadlocks, `ReentrantLock` deadlocks, starvation, pool exhaustion, and thread churn been tested?
14. Does the monitoring path have independent capacity to operate even when the main executor is starved?

## Conclusion

Measuring thread count is only the first step; you need to know whether threads are platform threads, virtual threads, or native OS threads, and whether the count is growing, stable, or churning. `ThreadMXBean` provides live/peak/total-started/daemon counts, `ThreadInfo`, and deadlock detection for monitors and ownable synchronizers. Thread states must be read alongside stack traces, CPU time, lock owners, and executor or resource pool metrics.

Deadlock detectors do not catch every form of stall. Thread starvation, connection pool exhaustion, semaphore saturation, CPU saturation, and thread leaks must be differentiated using multiple data sources. Combine `ThreadMXBean`, thread dumps, JFR, executor/pool metrics, and OS/container PID metrics to isolate root causes. Alert on cycles, sustained saturation, and SLOs rather than normal `WAITING` workers. Secure diagnostic endpoints and test deadlocks in isolated processes so observability tooling never introduces new incidents.
