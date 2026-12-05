# ThreadMXBean, ThreadInfo, and Thread Inspection

## 1. Role of ThreadMXBean in JVM Monitoring

When a Java application has many threads, knowing only the thread count is not enough to find the cause of slowness, hangs, or lock contention. You need to know what state threads are in, which lock they are waiting on, where the stack trace goes, how CPU time is growing, and whether a deadlock cycle exists.

The Java Management API provides `ThreadMXBean` to observe the JVM's thread system. This object retrieves management information from the JVM, while `ThreadInfo` represents a snapshot of one thread's information at query time.

Both APIs were introduced in Java 5 and remain useful in modern Java. However, on modern JDKs, ThreadMXBean monitors platform threads; it does not monitor virtual threads. This is an important limitation when analyzing applications that use virtual threads.

## 2. Obtaining ThreadMXBean from ManagementFactory

The JVM has one ThreadMXBean representing the thread system. Obtain the instance with `ManagementFactory.getThreadMXBean()`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threadBean =
        ManagementFactory.getThreadMXBean();

System.out.println("Live platform threads: "
        + threadBean.getThreadCount());
System.out.println("Peak platform threads: "
        + threadBean.getPeakThreadCount());
System.out.println("Daemon platform threads: "
        + threadBean.getDaemonThreadCount());
```

Do not create your own ThreadMXBean implementation. This is a management interface provided by the JVM. The same MXBean can be accessed through the platform MBeanServer via JMX if the system needs monitoring from an external management process.

## 3. How Do ThreadMXBean and ThreadInfo Differ?

| Component | Role |
|---|---|
| `ThreadMXBean` | API for querying JVM thread metrics and information |
| `ThreadInfo` | Snapshot of a thread's information, including state, locks, stack trace, and counters |
| `LockInfo` | Describes a lock a thread is waiting on or an owned synchronizer |
| `MonitorInfo` | Describes an object monitor currently held by a thread |
| `ManagementFactory` | Entry point to the JVM's management beans |

ThreadMXBean performs queries. ThreadInfo holds data returned at a point in time; it is not a running Thread object and does not provide control over the thread.

Do not use ThreadInfo to make application synchronization decisions. The information can change immediately after the snapshot is created.

## 4. Overview Thread Metrics

Basic metrics:

| Method | Meaning |
|---|---|
| `getThreadCount()` | Number of currently live platform threads |
| `getPeakThreadCount()` | Highest number of simultaneously live platform threads since JVM startup or peak reset |
| `getTotalStartedThreadCount()` | Total number of platform threads created and started |
| `getDaemonThreadCount()` | Number of currently live daemon platform threads |
| `getAllThreadIds()` | IDs of currently live platform threads |

These metrics are useful for detecting thread leaks, abnormal thread pool growth, or thread counts exceeding expectations. Total started threads is a cumulative counter, whereas thread count is a gauge at the time of the call.

On modern JDKs, the metrics above do not include virtual threads. Do not use them to infer the total number of concurrent tasks when the application runs virtual threads.

## 5. Listing Live Thread IDs

`getAllThreadIds()` returns the IDs of platform threads live at query time:

```java
long[] ids = threadBean.getAllThreadIds();

System.out.println("Platform thread IDs:");
for (long id : ids) {
    System.out.println(id);
}
```

A thread ID is positive and unique during the thread's lifetime. After the thread terminates, the JVM may reuse that ID for another thread. Therefore, do not store thread IDs as permanent identifiers in telemetry systems.

The result is a snapshot; a thread may terminate immediately after the list is returned. When querying ThreadInfo by ID, handle null elements.

## 6. Retrieving ThreadInfo by ID

`getThreadInfo(long id)` returns basic information without capturing a stack trace:

```java
long[] ids = threadBean.getAllThreadIds();

for (long id : ids) {
    ThreadInfo info = threadBean.getThreadInfo(id);

    if (info == null) {
        continue;
    }

    System.out.println(
            info.getThreadName() + " / " + info.getThreadState());
}
```

This overload is equivalent to querying with a stack depth of 0. If the thread has terminated, the ID does not exist, or the ID belongs to a virtual thread on modern JDKs, the method may return null.

To avoid a race between listing IDs and reading information, always check for null before accessing ThreadInfo.

## 7. Retrieving Bounded-Depth Stack Traces

`getThreadInfo(long id, int maxDepth)` lets you limit the number of stack frames:

```java
for (long id : threadBean.getAllThreadIds()) {
    ThreadInfo info = threadBean.getThreadInfo(id, 32);

    if (info == null) {
        continue;
    }

    System.out.println(info.getThreadName());

    for (StackTraceElement frame : info.getStackTrace()) {
        System.out.println("    at " + frame);
    }
}
```

A `maxDepth` of 0 means no stack trace is captured. Use `Integer.MAX_VALUE` to request the full stack, though with many threads this can produce a large volume of data.

Set a depth sufficient for diagnostic purposes. A short stack trace usually already shows which method the thread is in and the main call path.

## 8. Retrieving Multiple ThreadInfo Objects in One Call

If you need a snapshot of multiple threads, use the overload accepting an ID array:

```java
long[] ids = threadBean.getAllThreadIds();

ThreadInfo[] infos = threadBean.getThreadInfo(ids, 64);

for (ThreadInfo info : infos) {
    if (info == null) {
        continue;
    }

    System.out.println(
            info.getThreadId() + " "
            + info.getThreadName() + " "
            + info.getThreadState());
}
```

The result array preserves the order corresponding to the input ID array. A null element means the thread no longer exists or is not supported in that query.

Batch queries keep code cleaner and avoid calling per ID individually. Even so, this is still a snapshot of multiple threads; there is no guarantee that all states are observed at the exact same instant.

## 9. Reading Thread States

`ThreadInfo.getThreadState()` returns `Thread.State`:

| State | Diagnostic meaning |
|---|---|
| `NEW` | Thread has not been started yet |
| `RUNNABLE` | Thread is executing or eligible to be scheduled by the JVM/OS |
| `BLOCKED` | Thread is waiting for a monitor to enter a synchronized block/method |
| `WAITING` | Thread is waiting indefinitely for a condition or signal |
| `TIMED_WAITING` | Thread is waiting with a timeout |
| `TERMINATED` | Thread has terminated |

ThreadMXBean only queries live threads, so it normally does not return ThreadInfo for TERMINATED threads. State is the state observed at snapshot time, not a permanent state.

`RUNNABLE` does not strictly mean the thread is consuming CPU. The thread may be in a native call or waiting on an underlying resource below the JVM. Combine CPU time, stack traces, and OS data when diagnosing.

## 10. Reading the Lock a Thread Is Waiting On

`ThreadInfo.getLockInfo()` reports the lock a thread is waiting on, if any. `getLockOwnerId()` and `getLockOwnerName()` provide information about the thread owning the lock:

```java
ThreadInfo info = threadBean.getThreadInfo(threadId, 32);

if (info != null) {
    System.out.println("Thread: " + info.getThreadName());
    System.out.println("State: " + info.getThreadState());
    System.out.println("Waiting for: " + info.getLockInfo());
    System.out.println("Owner ID: " + info.getLockOwnerId());
    System.out.println("Owner name: " + info.getLockOwnerName());
}
```

Owner ID can be -1 if there is no identifiable owner. LockInfo can also be null when the thread is not waiting on a lock.

This information is essential for tracing chains of threads waiting on one another. However, not every WAITING state represents lock contention; a thread may be waiting on a condition, queue, or another event.

## 11. Distinguishing Monitors and Ownable Synchronizers

Java has multiple synchronization mechanisms:

- Object monitors used by `synchronized`.
- Ownable synchronizers used by some explicit locks such as `ReentrantLock`.
- Some park states may involve `LockSupport` or `Condition`.

ThreadInfo can provide two types of information:

| API | Information |
|---|---|
| `getLockedMonitors()` | Object monitors currently held by the thread |
| `getLockedSynchronizers()` | Ownable synchronizers currently held by the thread |
| `getLockInfo()` | Lock the thread is waiting on |
| `getLockOwnerId()` | ID of the thread owning the waited-on lock |

Monitor and synchronizer information was added in Java 6. Before requesting it, check support via ThreadMXBean.

## 12. Retrieving Stack Traces with Lock Details

You can request stack traces and lock information in the same query:

```java
long[] ids = threadBean.getAllThreadIds();

boolean monitorDetails =
        threadBean.isObjectMonitorUsageSupported();
boolean synchronizerDetails =
        threadBean.isSynchronizerUsageSupported();

ThreadInfo[] infos = threadBean.getThreadInfo(
        ids,
        monitorDetails,
        synchronizerDetails);

for (ThreadInfo info : infos) {
    if (info == null) {
        continue;
    }

    System.out.println(info);
}
```

The overload retrieving monitors and synchronizers was added in Java 6. If the JVM does not support a requested monitoring type, the method may throw UnsupportedOperationException.

Check `isObjectMonitorUsageSupported()` and `isSynchronizerUsageSupported()` before enabling the corresponding flags. Do not assume all JVMs or providers have the same capabilities.

## 13. Checking Monitor and Synchronizer Capabilities

`ThreadMXBean` provides capability methods:

```java
boolean monitorSupported =
        threadBean.isObjectMonitorUsageSupported();

boolean synchronizerSupported =
        threadBean.isSynchronizerUsageSupported();

System.out.println("Monitor monitoring: " + monitorSupported);
System.out.println("Synchronizer monitoring: " + synchronizerSupported);
```

If monitor monitoring is unsupported, do not call the overload requesting lockedMonitors=true. Similarly, only request lockedSynchronizers=true when ownable synchronizer monitoring is supported.

Capabilities depend on the JVM implementation. Portable monitoring code should check capabilities and degrade the level of detail deliberately rather than assuming every feature exists.

## 14. Dumping All Platform Threads

`dumpAllThreads` retrieves ThreadInfo for all live platform threads, including stack traces and synchronization information according to the passed flags:

```java
ThreadInfo[] infos = threadBean.dumpAllThreads(
        false,  // Không lấy locked monitors.
        false); // Không lấy locked synchronizers.

for (ThreadInfo info : infos) {
    System.out.println(info);
}
```

The basic overload has existed since Java 6. On modern JDKs there is an overload allowing you to limit stack depth. Dumping all threads can be resource-intensive and produce large amounts of data, so call it only on a reasonable diagnostic schedule or when anomalies appear.

`dumpAllThreads` in modern JDKs only dumps platform threads; virtual threads are not included in the result.

## 15. Limiting Depth When Dumping All Threads

On modern JDKs, the overload with maxDepth lets you bound stack traces:

```java
ThreadInfo[] infos = threadBean.dumpAllThreads(
        false,
        false,
        24);

for (ThreadInfo info : infos) {
    System.out.println(
            info.getThreadName() + " " + info.getThreadState());

    for (StackTraceElement frame : info.getStackTrace()) {
        System.out.println("    at " + frame);
    }
}
```

The three-parameter overload is an API added in Java 10. If code must run on Java 5 or Java 8, use the overload compatible with the target runtime and limit stack depth yourself using appropriate getThreadInfo methods.

Do not confuse `maxDepth` with a limit on the number of threads. It only limits the number of stack frames retrieved per ThreadInfo.

## 16. ThreadInfo Is a Snapshot, Not a Live Object

ThreadInfo represents the state observed at query time. Immediately after the method returns, the thread may:

- Transition from RUNNABLE to WAITING.
- Acquire a lock and continue running.
- Terminate.
- Move to a different stack trace.
- Release a lock or move to another lock.

Therefore, do not use a snapshot to make synchronization decisions such as "this thread definitely holds the lock". Use lock/condition/concurrent primitives in application logic; ThreadInfo is for monitoring and troubleshooting.

When you need to understand trends, take multiple snapshots over time and compare changes, while avoiding overly aggressive polling.

## 17. Finding Deadlocks Involving Object Monitors Only

`findMonitorDeadlockedThreads()` finds deadlock cycles caused by platform threads waiting on object monitors held by other threads in the cycle:

```java
long[] deadlockedIds =
        threadBean.findMonitorDeadlockedThreads();

if (deadlockedIds != null) {
    ThreadInfo[] infos;
    if (threadBean.isObjectMonitorUsageSupported()) {
        infos = threadBean.getThreadInfo(deadlockedIds, true, false);
    } else {
        infos = threadBean.getThreadInfo(deadlockedIds, 64);
    }

    for (ThreadInfo info : infos) {
        if (info != null) {
            System.out.println(info);
        }
    }
} else {
    System.out.println("No monitor deadlock detected");
}
```

This method is useful for deadlocks involving synchronized monitors. It does not detect every type of deadlock that can occur in an application.

To find deadlocks that also include ownable synchronizers such as ReentrantLock, use `findDeadlockedThreads()` when supported by the JVM.

## 18. Finding Deadlocks Including Monitors and Ownable Synchronizers

`findDeadlockedThreads()` finds deadlock cycles involving object monitors or ownable synchronizers:

```java
if (threadBean.isSynchronizerUsageSupported()) {
    long[] deadlockedIds =
            threadBean.findDeadlockedThreads();

    if (deadlockedIds != null) {
        boolean monitorDetails =
                threadBean.isObjectMonitorUsageSupported();
        boolean synchronizerDetails =
                threadBean.isSynchronizerUsageSupported();

        ThreadInfo[] infos = threadBean.getThreadInfo(
                deadlockedIds,
                monitorDetails,
                synchronizerDetails);

        for (ThreadInfo info : infos) {
            if (info != null) {
                System.out.println(info);
            }
        }
    }
}
```

This method was added in Java 6. It can throw UnsupportedOperationException if the JVM does not support ownable synchronizer monitoring.

In modern JDKs, ThreadMXBean deadlock detection only inspects platform threads; cycles involving virtual threads are not detected by these methods. This is why additional thread dumps and appropriate diagnostic tools are needed when an application uses virtual threads.

## 19. Deadlock Detection Is Not a Synchronization Mechanism

Deadlock-finding methods are designed for troubleshooting, not as a mechanism to control synchronization. The check can be expensive and the result only reflects the state at query time.

Do not build logic such as:

1. Call findDeadlockedThreads.
2. If there is a result, automatically unlock or fix the lock.
3. Continue accessing shared data.

ThreadMXBean does not provide an operation to release another thread's lock. The fix must lie in lock design, lock ordering, timeouts, cancellation, and application recovery logic.

## 20. Counting Blocked and Waited Events

ThreadInfo has counters:

| Method | Meaning |
|---|---|
| `getBlockedCount()` | Number of times the thread entered the BLOCKED state to enter/re-enter a monitor |
| `getWaitedCount()` | Number of times the thread entered WAITING or TIMED_WAITING |
| `getBlockedTime()` | Cumulative time in the BLOCKED state, in milliseconds |
| `getWaitedTime()` | Cumulative time in WAITING/TIMED_WAITING, in milliseconds |

Blocked/waited counts are useful for finding threads that frequently contend for monitors or wait on conditions. Time metrics require thread contention monitoring to be supported and enabled; if disabled, getBlockedTime/getWaitedTime may return -1.

These are cumulative figures since thread contention monitoring was enabled or most recently re-enabled, not times for the current request alone.

## 21. Enabling Thread Contention Monitoring

Before enabling, check capability:

```java
if (threadBean.isThreadContentionMonitoringSupported()) {
    if (!threadBean.isThreadContentionMonitoringEnabled()) {
        threadBean.setThreadContentionMonitoringEnabled(true);
    }
}
```

Contention monitoring can create overhead depending on the JVM. Do not enable it by default in every application just to collect a rarely used metric; measure overhead on real workloads and have a clear enable/disable policy.

When disabled and re-enabled, the related time counters start counting again from the time it was enabled. If storing long-term data, record configuration change timestamps so deltas are not misinterpreted.

## 22. Reading Blocked/Waited Time Properly

Example of reading cumulative times:

```java
if (threadBean.isThreadContentionMonitoringSupported()
        && threadBean.isThreadContentionMonitoringEnabled()) {

    ThreadInfo info = threadBean.getThreadInfo(threadId);

    if (info != null) {
        long blockedMillis = info.getBlockedTime();
        long waitedMillis = info.getWaitedTime();

        System.out.println("blocked ms=" + blockedMillis);
        System.out.println("waited ms=" + waitedMillis);
    }
}
```

In real examples, retrieve ThreadInfo with stack depth or lock details if further investigation is needed. Time values are in milliseconds and approximate; do not interpret them as exact timers for individual operations.

If the metric returns -1, check contention monitoring status and support capability rather than treating it as an actual negative time.

## 23. Measuring a Thread's CPU Time

ThreadMXBean can measure CPU time for platform threads if supported by the JVM:

```java
if (threadBean.isThreadCpuTimeSupported()) {
    if (!threadBean.isThreadCpuTimeEnabled()) {
        threadBean.setThreadCpuTimeEnabled(true);
    }

    long cpuNanos = threadBean.getThreadCpuTime(threadId);
    long userNanos = threadBean.getThreadUserTime(threadId);

    System.out.println("CPU ns=" + cpuNanos);
    System.out.println("User ns=" + userNanos);
}
```

CPU time is the total CPU time used by the thread, in nanoseconds; user time is the portion spent in user mode. Resolution is expressed in nanoseconds, but actual nanosecond precision is not guaranteed.

The method may return -1 if unsupported, disabled, or the thread ID is no longer valid. Do not confuse CPU time with elapsed/wall-clock time.

## 24. Comparing CPU Time Between Two Samples

To observe trends, read CPU time at two points and compute the delta:

```java
long before = threadBean.getThreadCpuTime(threadId);

// Chờ hoặc thực hiện khoảng quan sát được quản lý bởi ứng dụng.

long after = threadBean.getThreadCpuTime(threadId);

if (before >= 0 && after >= before) {
    long consumedNanos = after - before;
    System.out.println("CPU consumed ns=" + consumedNanos);
}
```

The delta is only meaningful when both reads represent the same live thread and the same ID has not been reused. For monitoring systems, attach timestamps and handle cases where the thread terminates between samples.

CPU time rising rapidly while wall-clock time rises little may suggest a CPU-bound thread. Low CPU time yet rising blocked/waited time may suggest a thread waiting on locks or resources.

## 25. Measuring CPU Time of the Current Thread

You can measure the CPU time of the currently executing thread with `getCurrentThreadCpuTime()`:

```java
if (threadBean.isCurrentThreadCpuTimeSupported()) {
    long start = threadBean.getCurrentThreadCpuTime();

    performOperation();

    long elapsedCpuNanos =
            threadBean.getCurrentThreadCpuTime() - start;

    System.out.println("Current thread CPU ns="
            + elapsedCpuNanos);
}
```

This is the CPU time of the current thread, not the wall-clock duration of the operation. If the operation waits on I/O, sleep, or a lock, wall-clock time can increase while CPU time barely changes.

Do not use CPU time as the sole benchmark; end-to-end performance requires measuring latency, throughput, allocations, GC, and I/O activity as well.

## 26. Monitoring Thread Pools with ThreadMXBean

ThreadMXBean observes threads of the entire JVM and does not directly know which thread belongs to which executor. You can combine thread naming conventions and executor metrics to analyze:

- Number of live platform threads.
- Worker thread names.
- BLOCKED/WAITING/RUNNABLE states.
- Stack traces running which tasks.
- CPU time by thread ID.
- Blocked/waited counters.

Do not infer queue length or task backlog solely from ThreadMXBean. Fetch separate metrics from ThreadPoolExecutor such as active count, pool size, queue size, and completed task count when the application uses that executor.

Using a naming convention for thread names helps group threads when reading ThreadInfo, though names are not unique identifiers.

## 27. Analyzing Stack Traces by Pattern

A stack trace can indicate what a thread is doing:

| Stack symptom | Investigation direction |
|---|---|
| Multiple threads at the same synchronized method | Possible monitor contention |
| Thread in LockSupport.park | May be waiting on a lock/condition or queue |
| Thread in socket read | May be waiting on I/O |
| Thread looping in the same processing code | Possible busy loop or CPU-bound work |
| Multiple workers waiting on a queue | Check producers, backlog, and executor |
| One thread holds a lock while many wait on it | Inspect critical section and lock owner |

A stack trace is a clue, not a conclusion. For example, LockSupport.park is used by many concurrency primitives; you must combine LockInfo, owner, and stack traces of related threads.

## 28. Periodic Snapshots and Trend Analysis

A single snapshot can miss short-lived issues. Monitoring systems usually sample at a moderate interval and compare:

- Thread count and peak thread count.
- Thread ID/name/state.
- BlockedCount and waitedCount deltas.
- CPU time deltas.
- Lock owners and stack traces when anomalies occur.
- Deadlock detection per operational needs.

Do not dump stack traces of all threads at overly high frequencies. Query cost, log volume, and overhead can themselves alter the system being measured.

For continuous monitoring needing detailed timelines and profiling, consider Java Flight Recorder instead of polling all details via ThreadMXBean.

## 29. ThreadMXBean and Virtual Threads

Virtual threads were introduced in modern Java to support many concurrent tasks at lower cost than platform threads. However, ThreadMXBean currently does not manage or monitor virtual threads.

That means:

- getThreadCount/getPeakThreadCount do not include virtual threads.
- getAllThreadIds returns only platform thread IDs.
- getThreadInfo with a virtual thread ID does not return that thread's info.
- dumpAllThreads does not include virtual threads.
- findDeadlockedThreads does not detect cycles involving virtual threads.

Do not use ThreadMXBean as the sole source for observing applications that use virtual threads. Combine JFR, thread dumps via JDK tools, and metrics at the executor/request layer.

## 30. Modern Tools for Observing Virtual Threads

On JDKs supporting virtual threads, you can use thread dumps and JFR:

```text
# Thread dump dạng text
jcmd <pid> Thread.dump_to_file -format=text threads.txt

# Thread dump dạng JSON
jcmd <pid> Thread.dump_to_file -format=json threads.json

# Xem các virtual-thread events trong JFR recording
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed recording.jfr
```

Thread dumps via jcmd on modern JDKs can include both platform and virtual threads. JFR provides events on virtual thread lifecycle, pinning, and submit failures when those events are enabled in the corresponding configuration.

Virtual threads were standardized in JDK 21; the dump commands and JFR events in the example are for JDKs supporting virtual threads. When operating on other JDK versions, check command help and the actual runtime's event list.

Do not confuse thread dumps with ThreadMXBean snapshots: they are tools with different scopes and formats. Check the JDK version and tool documentation before automating operational commands.

## 31. Security When Exposing ThreadInfo and Thread Dumps

Thread names, stack traces, class/method names, locks, and request states can reveal internal information. Do not expose full thread dumps to public endpoints or uncontrolled logs by default.

Some principles:

- Only allow operator/diagnostic roles to access thread data.
- Protect JMX remote endpoints with authentication, authorization, and TLS.
- Limit dump frequency and output size.
- Do not put credentials, tokens, or sensitive data into thread names.
- Store thread dumps according to retention and access policies.
- Avoid sending detailed stack traces to end users.

Monitoring is an administrative surface. Apply access controls appropriate to the sensitivity of runtime data.

## 32. Example Report of Abnormal Threads

The example below prints threads in the BLOCKED state and where they are waiting on locks:

```java
ThreadInfo[] infos = threadBean.dumpAllThreads(false, false);

for (ThreadInfo info : infos) {
    if (info == null
            || info.getThreadState() != Thread.State.BLOCKED) {
        continue;
    }

    System.out.println("Blocked thread: "
            + info.getThreadName()
            + " id=" + info.getThreadId()
            + " lock=" + info.getLockInfo()
            + " owner=" + info.getLockOwnerName());

    for (StackTraceElement frame : info.getStackTrace()) {
        System.out.println("    at " + frame);
    }
}
```

This is a troubleshooting example, not an algorithm that fixes deadlocks automatically. If lock details for ownable synchronizers or held monitors are needed, use the overload with flags after checking capabilities.

Do not run heavy reporting on every request. Place it behind an authenticated diagnostic endpoint or an event-triggered collection mechanism.

## 33. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating ThreadInfo as a live Thread | Using a snapshot to control threads | Use only for monitoring |
| Not checking ThreadInfo for null | NullPointerException when a thread terminates | Check for null after every query |
| Using thread ID as a permanent identifier | Confusing threads after ID reuse | Attach timestamps and handle lifecycle |
| Confusing RUNNABLE with actively using CPU | Misdiagnosing CPU saturation | Combine CPU time and stack traces |
| Reading time without enabling contention monitoring | getBlockedTime/getWaitedTime may be -1 | Check support/enabled |
| Enabling contention monitoring without measuring overhead | Increases runtime cost | Enable only as needed and benchmark |
| Using only findMonitorDeadlockedThreads | Missing deadlocks via ReentrantLock | Use findDeadlockedThreads when supported |
| Not checking synchronizer support | UnsupportedOperationException | Check capability first |
| Dumping all stacks too frequently | Excessive overhead and log volume | Limit depth/frequency |
| Treating thread count as all threads | Missing virtual threads | Use JFR/jcmd for virtual threads |
| Using ThreadMXBean to fix deadlocks | No permission/ability to release locks | Fix synchronization design |
| Exposing JMX/thread dumps publicly | Runtime information leak | Protect endpoints and access controls |

## 34. Practice Exercises

**Scenario:** A Java service has an executor handling requests. Some requests are unusually slow and occasionally workers become BLOCKED.

### Exercise A — Collecting Thread Snapshots

1. Obtain ThreadMXBean from ManagementFactory.
2. Read thread count, peak count, and total started count.
3. Retrieve all thread IDs.
4. Retrieve ThreadInfo with bounded stack depth.
5. Skip null elements and print name/state.

### Exercise B — Analyzing Lock Contention

1. Check monitor/synchronizer support.
2. Retrieve ThreadInfo along with lock details.
3. Group threads by BLOCKED state.
4. Read lock owners and stack traces.
5. Identify the critical section causing contention.

### Exercise C — CPU Time and Contention Metrics

1. Check CPU time support/enabled status.
2. Measure CPU time twice and compute the delta.
3. Enable contention monitoring in a test environment.
4. Compare blocked/waited count/time.
5. Measure overhead with monitoring enabled vs. disabled.

### Exercise D — Deadlock Diagnostics

1. Reproduce a monitor deadlock scenario in a test environment.
2. Call findMonitorDeadlockedThreads.
3. Reproduce a deadlock scenario with ownable synchronizers if supported by the provider.
4. Call findDeadlockedThreads.
5. Print stack traces and lock owners to trace the cycle.

### Exercise E — Virtual Threads and Modern Tools

1. Create a workload using virtual threads on a supporting JDK.
2. Compare ThreadMXBean thread count against the number of virtual thread tasks.
3. Generate a thread dump using jcmd.
4. Collect JFR events related to virtual threads.
5. Determine which data should come from MXBeans, JFR, and external tools.

**Completion criteria:** capture ThreadInfo snapshots, read state/stack/locks, understand CPU and contention metrics, detect deadlocks within supported limits, and understand that ThreadMXBean excludes virtual threads on modern JDKs.

## 35. Key Takeaways

- `ManagementFactory.getThreadMXBean()` returns the management bean for the JVM thread system.
- `ThreadMXBean` provides thread counts, thread IDs, CPU time, contention monitoring, and deadlock detection.
- `ThreadInfo` is a snapshot containing name, ID, state, stack trace, lock owner, and synchronization statistics.
- Thread IDs are unique during a thread's lifetime but may be reused after the thread terminates.
- getThreadInfo may return null if the thread is no longer live or the ID is unsupported.
- maxDepth helps limit stack traces and diagnostic data volume.
- getLockedMonitors/getLockedSynchronizers require JVM support; these APIs were added in Java 6.
- findMonitorDeadlockedThreads checks only object monitors; findDeadlockedThreads also checks ownable synchronizers and has existed since Java 6.
- Contention time requires monitoring to be supported and enabled; blocked/waited time may return -1 when disabled.
- CPU time has nanosecond resolution but does not guarantee nanosecond accuracy.
- Deadlock detection and thread dumps serve troubleshooting, not synchronization control.
- ThreadMXBean currently manages only platform threads; virtual threads require JFR and appropriate jcmd/thread dumps.
- Protect JMX and thread dumps because stack traces can reveal internal information.
- ThreadMXBean and ThreadInfo are Java 5 APIs that remain useful in modern Java when their scope and limits are clearly understood.

### Standard References

- [Java SE API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Java SE API — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html)
- [Java SE API — ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html)
- [Java SE API — LockInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/LockInfo.html)
- [Java SE API — MonitorInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MonitorInfo.html)
- [Java SE API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html)
- [Java Platform — Virtual Threads](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html)
