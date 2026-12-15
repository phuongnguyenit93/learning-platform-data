# ThreadMXBean and Platform Thread Monitoring in Java

## 1. Objectives and Scope

In long-running Java applications, situations such as rising CPU usage, hanging requests, sudden spikes in thread count, or deadlocks often need to be investigated through **thread observability**. Java provides the standard MXBean `java.lang.management.ThreadMXBean` in the `java.management` module to read **information about the platform threads** managed by the JVM.

**The most important point of this lesson:** since virtual threads became a stable feature in Java 21, the term "Java thread" **is no longer synonymous with "thread visible to ThreadMXBean"**. According to Java SE 26, `ThreadMXBean` supports **platform threads** and does not support monitoring or managing **virtual threads**. Without distinguishing between the two, you will misinterpret thread counts, thread dumps, CPU time, and deadlock detection.

This lesson, **"ThreadMXBean and Platform Thread Monitoring"**, belongs to the **Thread Monitoring** group. Skills gained:

1. Obtain the MXBean via `ManagementFactory.getThreadMXBean()` and understand its `ObjectName` in JMX.
2. Correctly read `getThreadCount`, `getPeakThreadCount`, `getTotalStartedThreadCount`, `getDaemonThreadCount`, and `getAllThreadIds`.
3. Use `ThreadInfo` to inspect state, stack traces, `lockOwnerId`, and locks held by a platform thread.
4. Bound stack depth when calling `getThreadInfo`/`dumpAllThreads` to avoid excessive data collection.
5. Distinguish **CPU time (nanoseconds)** from **contention/waited time (milliseconds)** and wall-clock latency.
6. Check `isThreadCpuTimeSupported`, `isCurrentThreadCpuTimeSupported`, `isThreadContentionMonitoringSupported`, `isObjectMonitorUsageSupported`, and `isSynchronizerUsageSupported` before using optional features.
7. Distinguish `findMonitorDeadlockedThreads` from `findDeadlockedThreads` for `synchronized` and `ReentrantLock`.
8. Understand why `getThreadInfo(virtualThreadId)` returns `null`, CPU time for a virtual thread can return `-1`, and thread counts do not include virtual threads.
9. Use current tools to observe virtual threads: `jcmd Thread.dump_to_file`, JDK Flight Recorder (JFR), and `jdk.management.VirtualThreadSchedulerMXBean` (JDK 24+).
10. Write a basic Java 17 program, a Java 21 fixture testing 79 cases, and a JDK 24 probe reading the scheduler MXBean.
11. Design monitoring without dangerous side effects on production JVMs, thread pools, and private data.

**Official references:** Java SE 26 `ThreadMXBean`/`ThreadInfo`, JDK 26 `jcmd`, and `VirtualThreadSchedulerMXBean`. The programs were verified in practice on **OpenJDK 24**: Java 17 **6/6**, Java 21 **79/79**, Java 24 scheduler probe **4/4**. Do not use deprecated tools or thread manipulation methods such as `Thread.stop`/`Thread.suspend`.

## 2. Platform Threads and Virtual Threads

### 2.1. Platform Thread

A **platform thread** is a `Thread` object typically mapped 1:1 to a kernel thread scheduled by the operating system. Platform threads include many workers in traditional thread pools as well as the thread running `main`.

In Java 21+:

```java
Thread worker = Thread.ofPlatform()
        .name("worker-platform")
        .start(() -> {
            // Handle a bounded task.
        });
worker.join();
```

This is a **snippet**, not a standalone program; this example is valid because `Thread.ofPlatform` is a current API. Use `Thread.currentThread().isVirtual()` to distinguish them inside the JVM.

### 2.2. Virtual Thread

A **virtual thread** is a lightweight Java thread scheduled by the JVM onto carrier platform threads. In Java 21+:

```java
Thread task = Thread.ofVirtual()
        .name("task-virtual")
        .start(() -> {
            // Blocking-style Java task.
        });
task.join();
```

A virtual thread is not a dedicated kernel thread with a 1:1 mapping. **Carrier platform threads** still exist and can be accounted for by `ThreadMXBean`, but **virtual threads mounted on carriers do not appear as separate entries** in the `ThreadMXBean` API.

### 2.3. Exact Monitoring Scope

| `java.lang.management.ThreadMXBean` API | Platform thread | Virtual thread |
| --- | --- | --- |
| `getThreadCount()` | Counted | Not counted |
| `getDaemonThreadCount()` | Counts daemon platform threads | Not counted |
| `getPeakThreadCount()` | Counted | Not counted |
| `getTotalStartedThreadCount()` | Counts started platform threads | Not counted |
| `getAllThreadIds()` | Returns IDs of live platform threads | Does not return IDs |
| `getThreadInfo(id)` | May return `ThreadInfo` if alive | Returns `null` |
| `getThreadCpuTime(id)` | May return ns, requires feature/enabled | Returns `-1` when feature is supported |
| `dumpAllThreads(...)` | Includes platform threads | Excluded |
| `findMonitorDeadlockedThreads()` | Finds monitor deadlock cycles among platform threads | Does not detect cycles involving virtual threads |
| `findDeadlockedThreads()` | Finds monitor/ownable synchronizer deadlocks among platform threads | Does not detect cycles involving virtual threads |

**Do not assume that if an application uses 50,000 virtual threads then `getThreadCount()` must be around 50,000.** This metric measures platform threads. For a virtual-thread-heavy application, it does not reflect the total concurrency of all user tasks.

### 2.4. JDK Version and Modules

- `ThreadMXBean` belongs to the **`java.management`** module, has existed since before Java 17, and remains current in Java SE 26.
- `Thread.ofVirtual()` and virtual threads have been stable since **Java 21**. Code directly using this API **does not compile with `--release 17`**.
- `Thread.threadId()` is the current API choice in Java 21+ to retrieve the thread ID, rather than relying on `Thread.getId()`, which has been marked deprecated in newer JDKs. In the basic Java 17 source of this lesson, we **do not need** to call `getId()`.
- `jdk.management.VirtualThreadSchedulerMXBean`, available since **JDK 24** in the `jdk.management` module, is a **separate API for observing the scheduler**, not a replacement for per-virtual-thread `ThreadInfo`.

## 3. Obtaining ThreadMXBean and Identifying the JMX MBean

Direct approach:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
```

This is a snippet that must be placed inside a class/method. `ManagementFactory.getThreadMXBean()` retrieves the JVM's thread management instance; the JVM has **one** `ThreadMXBean` in this standard model.

In the platform `MBeanServer`, the fixed name is:

```text
java.lang:type=Threading
```

Reading via JMX:

```java
MBeanServer mbs = ManagementFactory.getPlatformMBeanServer();
ObjectName threading = new ObjectName("java.lang:type=Threading");
int count = (Integer) mbs.getAttribute(threading, "ThreadCount");
```

This is a snippet requiring `MBeanServer` and `ObjectName` imports and handling checked JMX exceptions.

**Enabling remote JMX is not required** to use these methods. When using `ManagementFactory.getThreadMXBean()` or the platform server within the same JVM, data retrieval happens over the local management interface.

### 3.1. Meaning of "MXBean"

`ThreadMXBean` is a platform MXBean. When a client reads it through the raw JMX interface, `ThreadInfo` is mapped to a **`CompositeData`** according to Open Types. It can be reconstructed via:

```java
ThreadInfo info = ThreadInfo.from((CompositeData) raw);
```

Here `raw` is the Open Data result from a JMX operation; the cast is only valid if the method returns non-null data that is a `CompositeData`. When calling typed `ThreadMXBean.getThreadInfo(...)` directly, you **already have `ThreadInfo`**, so `from` is not needed.

## 4. Platform Thread Count Metrics

| Method | Return type | Correct interpretation |
| --- | --- | --- |
| `getThreadCount()` | `int` | Number of **live platform threads** at the time of measurement |
| `getDaemonThreadCount()` | `int` | Number of live daemon platform threads |
| `getPeakThreadCount()` | `int` | Peak platform threads since JVM start or the most recent peak reset |
| `getTotalStartedThreadCount()` | `long` | Total platform threads created and started since JVM start |
| `getAllThreadIds()` | `long[]` | IDs of live platform threads at the snapshot; no virtual IDs |
| `resetPeakThreadCount()` | `void` | **Mutates shared metrics state**: resets peak to the current live count |

### 4.1. Non-Equivalent Metrics

`getTotalStartedThreadCount()` is cumulative and is not the "current worker count"; it can be much larger than `getThreadCount()` in a JVM with thread churn. `getPeakThreadCount()` reflects the peak, not the average. `getDaemonThreadCount()` is only a subset of live platform threads, excluding virtual threads.

`getAllThreadIds().length` and `getThreadCount()` are not guaranteed to be equal when read consecutively, because threads may start or terminate between the two calls. Do not raise a critical alert simply because one snapshot differs by a few IDs.

### 4.2. Thread IDs Are Not Permanent Identifiers

`Thread.threadId()` (Java 19+) returns a positive `long`, unique **during the lifetime of the thread**. After the thread terminates, the ID **may be reused**. Therefore:
- Do not use thread IDs as long-term business IDs.
- Do not store thread IDs in a database as a unique identity across restarts.
- Do not drive synchronization solely based on a `ThreadInfo` snapshot and ID.
- If an ID does not exist at query time, `getThreadInfo(id)` returns `null`.

JDK 26 explicitly documents that `getThreadInfo(id <= 0)` throws `IllegalArgumentException`. An ID such as `Long.MAX_VALUE` is positive and valid, yet almost certainly does not belong to a live thread in the fixture; `getThreadInfo` returns `null`.

### 4.3. Do Not Reset Peak in Shared Monitoring

`resetPeakThreadCount()` **is not a read operation**. It alters the global peak statistic for the JVM and can affect other dashboards or alerting systems. If you want to know the peak since your *own* monitoring app's measurement point, compute a rolling maximum in an external metrics system rather than resetting system-wide numbers without coordination.

## 5. ThreadInfo Is a Snapshot, Not a Thread Object

`java.lang.management.ThreadInfo` is a **point-in-time information snapshot** about a platform thread. It is not a handle that lets you stop, prioritize, or alter the thread's execution. Useful fields/methods:

| Field/method | Meaning |
| --- | --- |
| `getThreadId()` | ID of the platform thread |
| `getThreadName()` | Thread name at snapshot time |
| `getThreadState()` | `Thread.State` at snapshot time |
| `isDaemon()` | Whether the thread is a daemon |
| `getPriority()` | Thread priority |
| `getStackTrace()` | Requested stack trace, subject to depth limit |
| `getLockName()` / `getLockInfo()` | Lock the thread is waiting on |
| `getLockOwnerId()` / `getLockOwnerName()` | Owner of the lock if known |
| `getLockedMonitors()` | Monitors held by the thread, if requested and supported |
| `getLockedSynchronizers()` | Ownable synchronizers held by the thread, if requested and supported |
| `getBlockedCount()` / `getWaitedCount()` | Observed number of times blocked/waited |
| `getBlockedTime()` / `getWaitedTime()` | Corresponding accumulated time, in **milliseconds**, requiring contention monitoring |
| `isInNative()` | Whether the thread is executing native code as defined by the JDK |

A snapshot is not atomic across the entire JVM: between fetching IDs and querying `ThreadInfo`, threads can terminate. Rapidly changing states are not always reproducible.

### 5.1. Thread.State and Diagnostic Meaning

| State | Possible cause | What NOT to infer |
| --- | --- | --- |
| `NEW` | Thread not yet started | Typically does not appear in live `ThreadMXBean` |
| `RUNNABLE` | Running or ready to run in the JVM | Does not guarantee 100% actual CPU usage; may be waiting on native I/O |
| `BLOCKED` | Waiting to enter a `synchronized` monitor | Not synonymous with deadlock |
| `WAITING` | Waiting indefinitely due to `Object.wait`, `join`, parking, or similar | Not necessarily an error |
| `TIMED_WAITING` | Waiting with a timeout such as `sleep`/timed wait/park | Not necessarily poor performance |
| `TERMINATED` | Thread has finished | `ThreadMXBean.getThreadInfo` for a dead ID returns `null` |

A platform thread in `BLOCKED` can be completely normal if a short critical section is currently held by another thread. A deadlock only forms when there is a **wait-for lock cycle**, not merely one thread waiting on a lock.

### 5.2. Fetching ThreadInfo by ID and Depth

```java
ThreadInfo noStack = bean.getThreadInfo(id);     // depth = 0
ThreadInfo fiveFrames = bean.getThreadInfo(id, 5);
ThreadInfo[] many = bean.getThreadInfo(new long[]{id1, id2}, 8);
```

This is a snippet requiring `bean` and already-created thread IDs. `getThreadInfo(id)` is equivalent to `getThreadInfo(id, 0)`; it **returns no stack**. `maxDepth == 0` means return no stack, while a negative value throws `IllegalArgumentException`. `Integer.MAX_VALUE` can request the full stack, but it is expensive and can expose sensitive information.

With an array of IDs:
- `result.length == ids.length`.
- `result[i]` corresponds to `ids[i]`.
- If that thread is virtual, terminated, or nonexistent, the corresponding element is **`null`**.
- Do not strip nulls and lose index alignment, especially when the same ID array drives a dashboard.

### 5.3. Fetching Monitors and Synchronizers with Guards

```java
boolean monitors = bean.isObjectMonitorUsageSupported();
boolean syncs = bean.isSynchronizerUsageSupported();

ThreadInfo[] details = bean.getThreadInfo(
        selectedIds, monitors, syncs, 8);
```

This is a snippet (`selectedIds` is chosen by the application). When `lockedMonitors` or `lockedSynchronizers` are requested but not supported by the VM, the method may throw `UnsupportedOperationException`. Some overloads or default implementations may also not be supported by every provider and must be handled accordingly.

- `getLockedMonitors()` is empty if not requested or if the thread holds no monitor.
- `getLockedSynchronizers()` is empty if not requested or if the thread holds no synchronizer.
- Do not treat an "empty array" as proof that the thread uses no locks if you did **not** enable the corresponding collection flag beforehand.

### 5.4. Do Not Use Snapshots to Control Synchronization

Do not write logic such as "if `ThreadInfo` reports `RUNNABLE`, send interrupt" or "if `lockOwnerId` stays fixed, kill the thread". Snapshots are for **observation/troubleshooting**; lock ownership and thread state can change immediately after measurement. Thread lifecycle management must rely on structured concurrency, cancellation, futures, executor shutdown, and synchronization contracts—not stale monitoring reads.

## 6. Thread Dumps and Cost Limits

```java
ThreadInfo[] dump =
        bean.dumpAllThreads(false, false, 8);
```

In JDK 10+, the three-parameter overload accepts `maxDepth`, suitable for bounded diagnostics. The `false` flags request not to collect owned locks; if lock details are needed, check capabilities and enable only during diagnosis.

`dumpAllThreads` returns **platform threads**, excluding virtual threads, even when the JVM has many virtual tasks. `dumpAllThreads(true, true)` can be more expensive; do not place it in an HTTP health handler running every second or expose it to arbitrary users.

Production guidelines:
1. Collect lightweight counts more frequently.
2. Fetch `ThreadInfo` only for selected IDs (high CPU, suspected blocked).
3. Limit `maxDepth`, thread count, and snapshot frequency.
4. Use deep thread dumps only when on-call engineers investigate real incidents.
5. Enforce read permissions, retention, and redaction for stack traces, lock names, and paths.
6. Apply sampling/backoff and avoid dumping excessive data into error logs.

## 7. Thread CPU Time — Nanoseconds, Not Wall Time

### 7.1. Capability Flags

`ThreadMXBean` provides:
- `isThreadCpuTimeSupported()`: Does the JVM support CPU time **for any platform thread**?
- `isCurrentThreadCpuTimeSupported()`: Does the JVM support CPU/user time for the current platform thread?
- `isThreadCpuTimeEnabled()`: Is CPU-time measurement currently enabled?
- `setThreadCpuTimeEnabled(boolean)`: Enables/disables an optional capability, which can be **expensive**.

Do not assume every JVM enables CPU measurement by default. Before calling a method that may throw `UnsupportedOperationException`, check the appropriate support flag.

### 7.2. Measurements

```java
long cpuNanos = bean.getThreadCpuTime(platformThreadId);
long userNanos = bean.getThreadUserTime(platformThreadId);
```

These are **nanoseconds** of CPU consumed; the values have nanosecond precision, **not guaranteed nanosecond accuracy**. User time is the portion of CPU time spent in user mode if the provider distinguishes user/system; total CPU includes user + system.

**Do not confuse**:
- 10 ms of CPU time with 10 ms of request latency.
- `ThreadInfo.getBlockedTime` in **milliseconds** with `getThreadCpuTime` in **nanoseconds**.
- CPU time of a carrier platform thread with CPU time accurately attributed to each virtual task.

CPU time is cumulative per thread; to estimate CPU utilization over an interval:
```text
cpuDeltaNanos = cpuNanos(t2) - cpuNanos(t1)
wallDeltaNanos = t2 - t1
cpuRatio = cpuDeltaNanos / wallDeltaNanos
```

This is an **estimation formula**, not a guarantee of a direct "system %" figure. If the thread terminates, its ID is reused, or CPU measurement is reset/toggled between the two readings, the delta may be invalid. Multiple CPU cores, scheduling, sample interval, and permissions/capabilities affect interpretation. For process-level percentages, use appropriate CPU/process metrics instead.

### 7.3. `-1` Return Value and Errors

`getThreadCpuTime(id)` / `getThreadUserTime(id)` returns `-1` when:
- The ID belongs to a virtual thread.
- The thread does not exist or has terminated.
- CPU measurement is disabled.
- Certain capabilities are unavailable or restricted by contract.

If the JVM **does not support** the feature for the requested thread, the method may throw `UnsupportedOperationException` instead of returning `-1`. **Never convert `-1` into `CPU = 0`**; `0` is a valid measurement, while `-1` means **no data available**.

### 7.4. Avoid Changing Global Settings in Production

`setThreadCpuTimeEnabled(true)` changes `ThreadMXBean` behavior across the entire JVM. It should not be toggled per dashboard request or whenever an alert fires; changing it can affect overhead and other consumers.

If you need to test it in a standalone program, save the initial value, enable only when supported, and **restore it in `finally`**. Note that restoring does not "undo" metrics already accumulated during the test window.

## 8. Thread Contention Monitoring — Blocked/Waited Time

`isThreadContentionMonitoringSupported()` indicates whether the VM supports contention measurement. When enabled:
- `getBlockedCount()`: number of times the thread blocked entering or re-entering an object monitor.
- `getWaitedCount()`: number of times the thread waited for notification/timing across JVM-tracked cases.
- `getBlockedTime()`: total **milliseconds** the thread waited for an object monitor since contention measurement was enabled.
- `getWaitedTime()`: total **milliseconds** waited under the mechanisms defined by the JDK.

`getBlockedTime()` and `getWaitedTime()` return **`-1` when contention monitoring is disabled**. Do not interpret `-1` as "never blocked". When re-enabling monitoring, accumulated times may be reset per contract; certain counts continue to be cumulative totals.

### 8.1. Guard Pattern

```java
if (bean.isThreadContentionMonitoringSupported()) {
    boolean enabled = bean.isThreadContentionMonitoringEnabled();
    if (enabled) {
        ThreadInfo info = bean.getThreadInfo(id, 0);
        if (info != null && info.getBlockedTime() >= 0) {
            // Time in milliseconds; this is an observation.
        }
    }
}
```

This is a snippet; do not toggle it on production JVMs ad hoc. If you decide to enable it for real, control it via configuration/startup and measure overhead.

### 8.2. Contention Time Is Not Total Latency

A thread may sleep, wait on socket I/O, wait on a database, wait on a condition, wait on a queue, or be preempted by the OS. `getBlockedTime()` only measures **object monitor contention** within the API's scope, not total request delay or all synchronization primitives.

Do not blame "lock contention" just because a request is slow without corresponding `blockedCount`/`blockedTime` data.

## 9. Object Monitors and Ownable Synchronizers

### 9.1. Object Monitor — `synchronized`

```java
synchronized (lock) {
    // Own the monitor for lock.
}
```

A platform thread waiting to enter a `synchronized` region has `Thread.State.BLOCKED`. `ThreadInfo` can provide `getLockInfo()`, `getLockOwnerId()`, `getLockOwnerName()`, and the list of `MonitorInfo` instances held by the owner.

Fetching monitor details requires `isObjectMonitorUsageSupported()` and requesting `lockedMonitors=true`. Use these details to identify **contention hotspots** and critical sections, not to interfere directly with monitors.

### 9.2. Ownable Synchronizer — `ReentrantLock`

`java.util.concurrent.locks.ReentrantLock` is backed by an `AbstractOwnableSynchronizer` that tracks an owner thread. It is not a Java object monitor from `synchronized`, so:
- `findMonitorDeadlockedThreads()` finds deadlocks involving **object monitors only**.
- `findDeadlockedThreads()` can find both monitors **and ownable synchronizers**, if the JVM supports `isSynchronizerUsageSupported()`.
- When capturing lock details, pass `lockedSynchronizers=true` to retrieve the corresponding `LockInfo` entries.

Many other synchronization mechanisms do not fall into these two monitorable categories. Do not infer from `findDeadlockedThreads() == null` that the entire program cannot hang.

## 10. Deadlock Detection and Limits

### 10.1. Choosing Between the Two APIs

| Method | Deadlock scope | Virtual threads |
| --- | --- | --- |
| `findMonitorDeadlockedThreads()` | Cycles of platform threads waiting on **object monitors** | Does not detect cycles involving virtual threads |
| `findDeadlockedThreads()` | Cycles of platform threads waiting on monitors or **ownable synchronizers** | Does not detect cycles involving virtual threads |

`findDeadlockedThreads()` may throw `UnsupportedOperationException` if the JVM does not support ownable synchronizer monitoring. The method is meant strictly for **troubleshooting** and can carry significant cost.

### 10.2. Scenario Example

```text
Platform A owns ReentrantLock L1, waits for L2
Platform B owns ReentrantLock L2, waits for L1
              |
              v
findDeadlockedThreads(): returns both IDs
findMonitorDeadlockedThreads(): does not return this cycle
```

The Java 21 program in this lesson builds this exact scenario using `lockInterruptibly()`, detects both IDs, and then calls `interrupt()` on both and `join()` to release the locks.

**Special note:** The deadlock-creating code is a **bounded fixture in an isolated test JVM**, not for production use. Do not create deadlocks using two uninterruptible `synchronized` blocks and leave the process hanging. `ReentrantLock.lockInterruptibly` allows terminating the test wait cycle cleanly.

### 10.3. Detecting Deadlocks Does Not Fix Deadlocks

`findDeadlockedThreads` only returns IDs. It does not:
- Automatically release locks.
- Prioritize a thread or cancel requests.
- Resolve all application-level waits.
- See deadlocks that include virtual threads in the cycle.
- Prove safety when no cycle is found in a single snapshot.

Real fixes require correcting lock ordering, reducing nested locks, using timeouts/cancellation, designing clear state ownership, and concurrency testing.

## 11. Using JMX to Monitor ThreadMXBean

Platform JMX allows raw clients to read:
```java
MBeanServer server = ManagementFactory.getPlatformMBeanServer();
ObjectName on = new ObjectName("java.lang:type=Threading");

Integer count = (Integer) server.getAttribute(on, "ThreadCount");
```

For the `getThreadInfo` operation, `ThreadInfo` is mapped via Open Types:

```java
Object raw = server.invoke(
        on, "getThreadInfo",
        new Object[]{platformId, 5},
        new String[]{"long", "int"});

ThreadInfo converted =
        ThreadInfo.from((CompositeData) raw);
```

Both snippets require imports and a live `platformId` variable. Parameter signatures use `"long"`/`"int"` matching the raw method signature. If the ID is dead or virtual, the result can be `null`—check before casting.

This allows JMX tools unaware of application-specific classes to read thread state and metadata. However, a **JMX remote connector** is its own attack surface: require auth/TLS/authorization/firewalling and protect diagnostic data.

## 12. Observing Virtual Threads with the Right Tools

Since Java 21, the JDK provides dedicated tools for virtual threads. **Do not replace `ThreadMXBean` by mixing virtual threads into `getAllThreadIds`** or treat carrier count as virtual thread count.

### 12.1. `jcmd Thread.dump_to_file`

According to Oracle JDK 26 documentation, you can dump **platform and virtual threads** using:

```bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
```

`<pid>` is the actual PID of the JVM being diagnosed (replace with the real number when running); this is an **operational command**, not a command used directly inside the fixture. On a supported JVM/OS, appropriate attach permissions and a writable output path are required. JSON is convenient for tooling; `-format=plain` is also documented in JDK 26 `jcmd`.

Important distinctions:
- `jcmd <pid> Thread.print` mainly lists platform threads and **mounted virtual threads**, not all unmounted virtual tasks.
- `Thread.dump_to_file` lists **both platform and virtual threads**, but it is an observation rather than **a globally consistent snapshot**, and it does not perform deadlock detection.
- Collected dumps can be large and contain thread names, stacks, paths, or sensitive information. Restrict access to authorized on-call/operations staff and enforce retention limits.

### 12.2. `VirtualThreadSchedulerMXBean` — JDK 24+

This is the **`jdk.management.VirtualThreadSchedulerMXBean`** API, introduced in **JDK 24**, not `java.lang.management.ThreadMXBean`. It is registered under:

```text
jdk.management:type=VirtualThreadScheduler
```

Available metrics:
- `getParallelism()`: target parallelism of the scheduler.
- `getPoolSize()`: number of platform workers the scheduler has created that have not terminated; may return `-1` if unknown.
- `getMountedVirtualThreadCount()`: estimate of mounted virtual threads; may return `-1`.
- `getQueuedVirtualThreadCount()`: estimate of queued virtual threads; may return `-1`.
- `setParallelism(int)`: **mutates the scheduler**; do not call when only observing.

**Do not infer from `getPoolSize()` exactly how many virtual threads exist**; this is the count of scheduler platform threads, not virtual tasks. Queued/mounted counts are estimates per the API. This lesson includes a small JDK 24 program to test the scheduler API in **read-only** mode.

### 12.3. JDK Flight Recorder (JFR)

JFR provides useful events depending on configuration and runtime, for example:
- `jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd`.
- `jdk.VirtualThreadPinned`.
- `jdk.VirtualThreadSubmitFailed`.

Do not assume every event is enabled or shares the same threshold across all JFR configurations. Verify the JDK 26 runtime, recording settings, event settings, and retention. JFR is helpful when you need to measure **virtual thread lifecycle/events** instead of using `ThreadMXBean.getThreadCount` as a proxy.

## 13. Sampling Principles and Overhead

### 13.1. Lightweight Tier — Periodic

For each lightweight scrape:
- `getThreadCount()`.
- `getDaemonThreadCount()`.
- `getPeakThreadCount()`, **without resetting** it arbitrarily.
- `getTotalStartedThreadCount()`.
- Appropriate JVM/OS CPU metrics if overall process tracking is needed.

Set the sampling interval according to load and observability goals. If a thread pool hits its limit, compare alongside queue size, request rate, blocked tasks, and response times before concluding there is a leak.

### 13.2. Diagnostic Tier — On Signal

When anomalies occur:
1. Fetch `getAllThreadIds()` and take a bounded subset of IDs.
2. Fetch `getThreadInfo(ids, 8)` to inspect states and short stacks.
3. Collect monitor/synchronizer details only when capabilities are supported and investigation warrants it.
4. If a deadlock is suspected, invoke the appropriate API with timeouts and safe logging.
5. For virtual workloads, use `jcmd Thread.dump_to_file` or JFR instead of `ThreadMXBean`.
6. Record timestamp, JDK build, process identity, deployment version, and sampling context.

### 13.3. Do Not Treat Stack Traces as Public Metrics

Stack traces can expose:
- Internal method/class names.
- File paths and package names.
- Data embedded in class/task names and messages.
- Lock identities/owners and timing information.

Never expose raw thread dumps on public `/health` endpoints or uncontrolled logs. When exporting is necessary, define retention, masking, compressed storage, and auditing. Every probe must bound total thread count and output size.

## 14. Java 17-Compatible Basic Program

The file `PlatformThreadBasic17.java` tests the **platform thread** portion without requiring virtual thread APIs. It:
- Obtains `ThreadMXBean`.
- Verifies positive platform thread count and valid IDs.
- Verifies index alignment of `getThreadInfo(ids, 0)`.
- Confirms depth 0 yields zero stack frames.
- Does not call `Thread.getId()`, which is deprecated on newer JDKs.
- Does not mutate global CPU/contention state and does not open remote JMX.

### 14.1. Complete `PlatformThreadBasic17.java` File


```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;

public final class PlatformThreadBasic17 {
    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        if (bean == null) throw new AssertionError("missing ThreadMXBean");
        System.out.println("PASS bean-present");

        if (bean.getThreadCount() < 1)
            throw new AssertionError("no live platform thread");
        System.out.println("PASS platform-count-positive");

        long[] ids = bean.getAllThreadIds();
        if (ids.length == 0)
            throw new AssertionError("no platform thread IDs");
        System.out.println("PASS platform-ids-present");

        ThreadInfo[] infos = bean.getThreadInfo(ids, 0);
        if (infos.length != ids.length)
            throw new AssertionError("index alignment");
        System.out.println("PASS threadinfo-aligned");

        if (Arrays.stream(infos).noneMatch(info -> info != null))
            throw new AssertionError("missing live platform ThreadInfo");
        System.out.println("PASS one-live-platform-snapshot");

        if (Arrays.stream(infos).anyMatch(info ->
                info != null && info.getStackTrace().length != 0))
            throw new AssertionError("unexpected stack with depth zero");
        System.out.println("PASS zero-stack-depth");
        System.out.println("passed=6");
    }
}
```

### 14.2. Running on JDK 17 and Above

```bash
javac --release 17 -encoding UTF-8 PlatformThreadBasic17.java
java PlatformThreadBasic17
```

Stdout verified on OpenJDK 24:

```text
PASS bean-present
PASS platform-count-positive
PASS platform-ids-present
PASS threadinfo-aligned
PASS one-live-platform-snapshot
PASS zero-stack-depth
passed=6
```

This test suite makes no assumptions about specific thread names, total thread counts, CPU times, or OS monitors. Because threads can terminate between reads, the code only requires **at least one live `ThreadInfo`** rather than demanding every ID in the snapshot remain alive.

## 15. Java 21 Program: 79 Checks on Platform vs. Virtual, CPU, and Deadlocks

Because it uses current APIs `Thread.ofVirtual` and `Thread.threadId`, the file `PlatformThreadMXBeanDemo.java` sets a **Java 21** baseline (incompatible with `--release 17`). Inside an isolated test JVM, the program:

1. Obtains standard `ThreadMXBean` and verifies `java.lang:type=Threading`.
2. Launches one platform thread and one virtual thread, keeping both alive with a `CountDownLatch`.
3. Verifies the platform ID is in `getAllThreadIds` and the virtual ID is **excluded**.
4. Checks `getThreadInfo` returns data for the platform thread and `null` for the virtual thread.
5. Verifies array alignment with platform/virtual/missing IDs.
6. Verifies stack depths `0`/`5` and bounded `dumpAllThreads(..., 4)`.
7. Reads raw `ThreadCount` and `ThreadInfo` as `CompositeData` from the platform `MBeanServer`, reconstructing with `ThreadInfo.from`.
8. Measures CPU time only if supported by the JVM, restoring the initial enabled state.
9. Enables contention timing inside the test JVM only if supported; restores it in `finally`.
10. Creates a thread holding an object monitor and another platform thread in `BLOCKED`; verifies owner ID/name and `MonitorInfo` if supported.
11. Creates an **interruptible deadlock** with two `ReentrantLock` instances, lets `findDeadlockedThreads` detect it, and verifies `findMonitorDeadlockedThreads` does not confuse lock types.
12. Releases the monitor, interrupts/joins the deadlock fixture, and cleans up both platform and virtual workers.
13. Verifies `ThreadInfo` of the terminated platform worker is `null`.
14. Prints **79/79 assertions PASS** on OpenJDK 24.

### 15.1. For Isolated Test JVMs Only

The fixture intentionally enables optional CPU/contention measurement if supported to verify behavior, and intentionally creates a temporary deadlock to test detection. This **is not production monitoring code to copy into every request**. The test:
- Does not use networking, remote JMX, or OS process attach.
- Does not call `Thread.stop()`/`Thread.suspend()`.
- Uses `lockInterruptibly()` to terminate the deadlock fixture, avoiding unrecoverable hung threads.
- Sets bounded timeouts when waiting on latches/states/deadlocks.
- Restores CPU/contention flags if it modified them.
- Prints only check names, never stack traces or unrelated system thread names.

### 15.2. Complete `PlatformThreadMXBeanDemo.java` File


```java
import java.lang.management.ManagementFactory;
import java.lang.management.MonitorInfo;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import javax.management.openmbean.CompositeData;

public final class PlatformThreadMXBeanDemo {
    private static int passed;

    static void check(String name, boolean condition) {
        if (!condition) throw new AssertionError("FAIL " + name);
        System.out.println("PASS " + name);
        passed++;
    }

    static boolean contains(long[] ids, long id) {
        for (long found : ids) if (found == id) return true;
        return false;
    }

    static boolean await(CountDownLatch latch) {
        try {
            return latch.await(5, TimeUnit.SECONDS);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return false;
        }
    }

    static void requireWait(CountDownLatch latch) {
        if (!await(latch)) throw new IllegalStateException("latch timeout");
    }

    static ThreadInfo waitForState(ThreadMXBean bean, Thread thread,
                                   Thread.State state) throws Exception {
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(4);
        while (System.nanoTime() < deadline) {
            ThreadInfo info = bean.getThreadInfo(thread.threadId(), 8);
            if (info != null && info.getThreadState() == state) {
                return info;
            }
            Thread.sleep(5);
        }
        throw new AssertionError("Expected state not reached: " + state);
    }

    static long[] waitForDeadlock(ThreadMXBean bean, long idA,
                                  long idB) throws Exception {
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
        while (System.nanoTime() < deadline) {
            long[] ids = bean.findDeadlockedThreads();
            if (ids != null && contains(ids, idA) && contains(ids, idB)) {
                return ids;
            }
            Thread.sleep(10);
        }
        throw new AssertionError("Expected ownable synchronizer deadlock");
    }

    static boolean rejectsInvalidThreadId(ThreadMXBean bean) {
        try {
            bean.getThreadInfo(0);
            return false;
        } catch (IllegalArgumentException expected) {
            return true;
        }
    }

    static boolean rejectsNegativeDepth(ThreadMXBean bean, long id) {
        try {
            bean.getThreadInfo(id, -1);
            return false;
        } catch (IllegalArgumentException expected) {
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        check("thread-mxbean-present", bean != null);
        check("thread-mxbean-in-java-management",
                bean.getClass().getModule().isNamed());
        check("standard-threading-objectname",
                bean.getObjectName().equals(
                        new ObjectName("java.lang:type=Threading")));
        check("current-thread-is-platform",
                !Thread.currentThread().isVirtual());
        check("current-thread-id-positive",
                Thread.currentThread().threadId() > 0);

        CountDownLatch platformExit = new CountDownLatch(1);
        CountDownLatch platformReady = new CountDownLatch(1);
        Thread platform = Thread.ofPlatform().name("demo-platform")
                .daemon(true).unstarted(() -> {
                    platformReady.countDown();
                    requireWait(platformExit);
                });
        CountDownLatch virtualExit = new CountDownLatch(1);
        CountDownLatch virtualReady = new CountDownLatch(1);
        Thread virtual = Thread.ofVirtual().name("demo-virtual")
                .unstarted(() -> {
                    virtualReady.countDown();
                    requireWait(virtualExit);
                });
        platform.start();
        virtual.start();

        boolean originalCpu = false;
        boolean cpuSupported =
                bean.isThreadCpuTimeSupported();
        boolean currentCpuSupported =
                bean.isCurrentThreadCpuTimeSupported();
        boolean changedCpu = false;
        boolean contentionSupported =
                bean.isThreadContentionMonitoringSupported();
        boolean originalContention = false;
        boolean changedContention = false;
        try {
            check("platform-worker-ready", await(platformReady));
            check("virtual-worker-ready", await(virtualReady));
            check("platform-is-alive", platform.isAlive());
            check("virtual-is-alive", virtual.isAlive());
            check("platform-flag-not-virtual", !platform.isVirtual());
            check("virtual-flag-is-virtual", virtual.isVirtual());
            check("distinct-thread-ids",
                    platform.threadId() != virtual.threadId());
            long[] ids = bean.getAllThreadIds();
            check("platform-in-all-thread-ids",
                    contains(ids, platform.threadId()));
            check("virtual-excluded-from-all-thread-ids",
                    !contains(ids, virtual.threadId()));
            check("thread-count-positive", bean.getThreadCount() > 0);
            check("peak-at-least-current-count",
                    bean.getPeakThreadCount() >= bean.getThreadCount());
            check("started-count-at-least-one",
                    bean.getTotalStartedThreadCount() >= 1);
            check("daemon-count-within-total",
                    bean.getDaemonThreadCount() <= bean.getThreadCount());
            check("threadinfo-virtual-null",
                    bean.getThreadInfo(virtual.threadId()) == null);

            ThreadInfo info = bean.getThreadInfo(platform.threadId());
            check("threadinfo-platform-not-null", info != null);
            check("threadinfo-matching-id",
                    info.getThreadId() == platform.threadId());
            check("threadinfo-matching-name",
                    info.getThreadName().equals("demo-platform"));
            check("threadinfo-platform-daemon", info.isDaemon());
            check("threadinfo-state-waiting",
                    info.getThreadState() == Thread.State.WAITING
                            || info.getThreadState()
                                    == Thread.State.TIMED_WAITING);
            check("threadinfo-no-stack-by-default",
                    info.getStackTrace().length == 0);
            check("threadinfo-unavailable-lock-data",
                    info.getLockedMonitors().length == 0
                            && info.getLockedSynchronizers().length == 0);
            ThreadInfo limited = bean.getThreadInfo(
                    platform.threadId(), 5);
            check("bounded-stack-depth",
                    limited.getStackTrace().length <= 5);
            check("bounded-stack-nonempty-for-wait",
                    limited.getStackTrace().length > 0);
            ThreadInfo[] aligned = bean.getThreadInfo(
                    new long[] {platform.threadId(), virtual.threadId(),
                            Long.MAX_VALUE}, 0);
            check("batch-snapshot-alignment", aligned.length == 3);
            check("batch-first-is-platform", aligned[0] != null);
            check("batch-virtual-is-null", aligned[1] == null);
            check("batch-missing-is-null", aligned[2] == null);
            check("single-nonexistent-is-null",
                    bean.getThreadInfo(Long.MAX_VALUE) == null);
            check("zero-id-rejected", rejectsInvalidThreadId(bean));
            check("negative-stack-depth-rejected",
                    rejectsNegativeDepth(bean, platform.threadId()));

            ThreadInfo[] dump = bean.dumpAllThreads(false, false, 4);
            check("bounded-dump-has-platform",
                    Arrays.stream(dump).anyMatch(
                            t -> t.getThreadId() == platform.threadId()));
            check("bounded-dump-excludes-virtual",
                    Arrays.stream(dump).noneMatch(
                            t -> t.getThreadId() == virtual.threadId()));
            check("all-dump-stacks-bounded",
                    Arrays.stream(dump).allMatch(
                            t -> t.getStackTrace().length <= 4));
            check("dump-no-lock-collections",
                    Arrays.stream(dump).allMatch(
                            t -> t.getLockedMonitors().length == 0
                                    && t.getLockedSynchronizers().length == 0));

            MBeanServer jmx = ManagementFactory.getPlatformMBeanServer();
            ObjectName name = new ObjectName("java.lang:type=Threading");
            check("jmx-platform-mbean-registered",
                    jmx.isRegistered(name));
            check("jmx-thread-count-attribute-integer",
                    jmx.getAttribute(name, "ThreadCount") instanceof Integer);
            check("jmx-daemon-thread-count-attribute-integer",
                    jmx.getAttribute(name, "DaemonThreadCount")
                            instanceof Integer);
            Object raw = jmx.invoke(name, "getThreadInfo",
                    new Object[]{platform.threadId(), 5},
                    new String[]{"long", "int"});
            check("jmx-threadinfo-is-composite",
                    raw instanceof CompositeData);
            ThreadInfo converted = ThreadInfo.from((CompositeData) raw);
            check("compositedata-restores-threadinfo",
                    converted.getThreadId() == platform.threadId());
            check("compositedata-stack-depth-bounded",
                    converted.getStackTrace().length <= 5);

            check("cpu-support-capability-consistent",
                    !cpuSupported || currentCpuSupported);
            if (cpuSupported || currentCpuSupported) {
                originalCpu = bean.isThreadCpuTimeEnabled();
                if (!originalCpu) {
                    bean.setThreadCpuTimeEnabled(true);
                    changedCpu = true;
                }
                check("cpu-measurement-enabled",
                        bean.isThreadCpuTimeEnabled());
                if (cpuSupported) {
                    check("platform-cpu-nanos-nonnegative",
                            bean.getThreadCpuTime(platform.threadId()) >= 0);
                    check("virtual-cpu-not-reported",
                            bean.getThreadCpuTime(virtual.threadId()) == -1);
                    check("terminated-or-unknown-cpu-negative-one",
                            bean.getThreadCpuTime(Long.MAX_VALUE) == -1);
                    check("platform-user-cpu-nanos-nonnegative",
                            bean.getThreadUserTime(platform.threadId()) >= 0);
                }
                if (currentCpuSupported) {
                    check("current-thread-cpu-nonnegative",
                            bean.getCurrentThreadCpuTime() >= 0);
                    check("current-thread-user-cpu-nonnegative",
                            bean.getCurrentThreadUserTime() >= 0);
                }
            }
            check("current-platform-threadinfo-present",
                    bean.getThreadInfo(Thread.currentThread().threadId())
                            != null);
            if (contentionSupported) {
                originalContention =
                        bean.isThreadContentionMonitoringEnabled();
                if (!originalContention) {
                    bean.setThreadContentionMonitoringEnabled(true);
                    changedContention = true;
                }
                check("contention-enabled-in-fixture",
                        bean.isThreadContentionMonitoringEnabled());
                ThreadInfo measured =
                        bean.getThreadInfo(platform.threadId(), 0);
                check("blocked-count-nonnegative",
                        measured.getBlockedCount() >= 0);
                check("waited-count-nonnegative",
                        measured.getWaitedCount() >= 0);
                check("blocked-millis-nonnegative",
                        measured.getBlockedTime() >= 0);
                check("waited-millis-nonnegative",
                        measured.getWaitedTime() >= 0);
            }

            Object monitor = new Object();
            CountDownLatch monitorHeld = new CountDownLatch(1);
            CountDownLatch releaseMonitor = new CountDownLatch(1);
            Thread holder = Thread.ofPlatform().name("demo-holder")
                    .daemon(true).unstarted(() -> {
                        synchronized (monitor) {
                            monitorHeld.countDown();
                            requireWait(releaseMonitor);
                        }
                    });
            Thread blocked = Thread.ofPlatform().name("demo-blocked")
                    .daemon(true).unstarted(() -> {
                        synchronized (monitor) {
                            // Only proceeds after holder is released.
                        }
                    });
            try {
                holder.start();
                check("monitor-holder-ready", await(monitorHeld));
                blocked.start();
                ThreadInfo blockedInfo = waitForState(
                        bean, blocked, Thread.State.BLOCKED);
                check("blocked-platform-thread-state",
                        blockedInfo.getThreadState()
                                == Thread.State.BLOCKED);
                check("blocked-lock-owner-platform-id",
                        blockedInfo.getLockOwnerId()
                                == holder.threadId());
                check("blocked-thread-has-lock-info",
                        blockedInfo.getLockInfo() != null);
                check("blocked-thread-lock-owner-name",
                        blockedInfo.getLockOwnerName().equals("demo-holder"));
                if (bean.isObjectMonitorUsageSupported()) {
                    ThreadInfo[] withMonitors =
                            bean.getThreadInfo(new long[] {
                                    holder.threadId(), blocked.threadId()
                            }, true, false, 8);
                    check("locked-monitor-held-by-owner",
                            withMonitors[0].getLockedMonitors().length >= 1);
                    check("blocked-thread-does-not-own-target-monitor",
                            Arrays.stream(
                                    withMonitors[1].getLockedMonitors())
                                    .noneMatch(m -> m.getIdentityHashCode()
                                            == System.identityHashCode(monitor)));
                }
            } finally {
                releaseMonitor.countDown();
                holder.join(3000);
                blocked.join(3000);
            }
            check("blocked-pair-cleaned-up",
                    !holder.isAlive() && !blocked.isAlive());

            boolean syncSupported = bean.isSynchronizerUsageSupported();
            check("synchronizer-capability-repeatable-read",
                    bean.isSynchronizerUsageSupported() == syncSupported);
            if (syncSupported) {
                ReentrantLock left = new ReentrantLock();
                ReentrantLock right = new ReentrantLock();
                CountDownLatch leftHeld = new CountDownLatch(1);
                CountDownLatch rightHeld = new CountDownLatch(1);
                Thread a = Thread.ofPlatform().name("demo-deadlock-a")
                        .daemon(true).unstarted(() -> {
                            left.lock();
                            try {
                                leftHeld.countDown();
                                requireWait(rightHeld);
                                right.lockInterruptibly();
                                try { /* unreachable before cancellation */ }
                                finally { right.unlock(); }
                            } catch (InterruptedException e) {
                                Thread.currentThread().interrupt();
                            } finally { left.unlock(); }
                        });
                Thread b = Thread.ofPlatform().name("demo-deadlock-b")
                        .daemon(true).unstarted(() -> {
                            right.lock();
                            try {
                                rightHeld.countDown();
                                requireWait(leftHeld);
                                left.lockInterruptibly();
                                try { /* unreachable before cancellation */ }
                                finally { left.unlock(); }
                            } catch (InterruptedException e) {
                                Thread.currentThread().interrupt();
                            } finally { right.unlock(); }
                        });
                try {
                    a.start();
                    b.start();
                    check("deadlock-first-lock-held", await(leftHeld));
                    check("deadlock-second-lock-held", await(rightHeld));
                    long[] deadlocked = waitForDeadlock(
                            bean, a.threadId(), b.threadId());
                    check("ownable-synchronizer-deadlock-detected",
                            contains(deadlocked, a.threadId())
                                    && contains(deadlocked, b.threadId()));
                    long[] monitorOnly =
                            bean.findMonitorDeadlockedThreads();
                    check("monitor-only-excludes-reentrantlock-cycle",
                            monitorOnly == null
                            || !(contains(monitorOnly, a.threadId())
                                    && contains(monitorOnly, b.threadId())));
                    ThreadInfo[] withSynchronizers =
                            bean.getThreadInfo(new long[]{
                                    a.threadId(), b.threadId()
                            }, false, true, 8);
                    check("ownable-synchronizer-owner-present",
                            withSynchronizers[0].getLockedSynchronizers()
                                    .length > 0
                            && withSynchronizers[1].getLockedSynchronizers()
                                    .length > 0);
                } finally {
                    a.interrupt();
                    b.interrupt();
                    a.join(3000);
                    b.join(3000);
                }
                check("deadlock-fixture-interruptibly-cleaned",
                        !a.isAlive() && !b.isAlive());
            }
            check("positive-platform-id-while-alive",
                    platform.threadId() > 0);
        } finally {
            platformExit.countDown();
            virtualExit.countDown();
            platform.join(3000);
            virtual.join(3000);
            if (changedContention) {
                bean.setThreadContentionMonitoringEnabled(
                        originalContention);
            }
            if (changedCpu) bean.setThreadCpuTimeEnabled(originalCpu);
        }
        check("platform-worker-terminated", !platform.isAlive());
        check("virtual-worker-terminated", !virtual.isAlive());
        check("post-termination-threadinfo-null",
                bean.getThreadInfo(platform.threadId()) == null);
        check("thread-management-bean-still-available",
                ManagementFactory.getThreadMXBean() == bean);
        System.out.println("passed=" + passed);
    }
}
```

### 15.3. Compiling and Running

```bash
javac --release 21 -encoding UTF-8 PlatformThreadMXBeanDemo.java
java PlatformThreadMXBeanDemo
```

Run with JDK 21 or later supporting virtual threads, on a JVM with `java.management`. The fixture was compiled with `--release 21` and executed on **OpenJDK 24**.

### 15.4. Verified Actual Stdout

```text
PASS thread-mxbean-present
PASS thread-mxbean-in-java-management
PASS standard-threading-objectname
PASS current-thread-is-platform
PASS current-thread-id-positive
PASS platform-worker-ready
PASS virtual-worker-ready
PASS platform-is-alive
PASS virtual-is-alive
PASS platform-flag-not-virtual
PASS virtual-flag-is-virtual
PASS distinct-thread-ids
PASS platform-in-all-thread-ids
PASS virtual-excluded-from-all-thread-ids
PASS thread-count-positive
PASS peak-at-least-current-count
PASS started-count-at-least-one
PASS daemon-count-within-total
PASS threadinfo-virtual-null
PASS threadinfo-platform-not-null
PASS threadinfo-matching-id
PASS threadinfo-matching-name
PASS threadinfo-platform-daemon
PASS threadinfo-state-waiting
PASS threadinfo-no-stack-by-default
PASS threadinfo-unavailable-lock-data
PASS bounded-stack-depth
PASS bounded-stack-nonempty-for-wait
PASS batch-snapshot-alignment
PASS batch-first-is-platform
PASS batch-virtual-is-null
PASS batch-missing-is-null
PASS single-nonexistent-is-null
PASS zero-id-rejected
PASS negative-stack-depth-rejected
PASS bounded-dump-has-platform
PASS bounded-dump-excludes-virtual
PASS all-dump-stacks-bounded
PASS dump-no-lock-collections
PASS jmx-platform-mbean-registered
PASS jmx-thread-count-attribute-integer
PASS jmx-daemon-thread-count-attribute-integer
PASS jmx-threadinfo-is-composite
PASS compositedata-restores-threadinfo
PASS compositedata-stack-depth-bounded
PASS cpu-support-capability-consistent
PASS cpu-measurement-enabled
PASS platform-cpu-nanos-nonnegative
PASS virtual-cpu-not-reported
PASS terminated-or-unknown-cpu-negative-one
PASS platform-user-cpu-nanos-nonnegative
PASS current-thread-cpu-nonnegative
PASS current-thread-user-cpu-nonnegative
PASS current-platform-threadinfo-present
PASS contention-enabled-in-fixture
PASS blocked-count-nonnegative
PASS waited-count-nonnegative
PASS blocked-millis-nonnegative
PASS waited-millis-nonnegative
PASS monitor-holder-ready
PASS blocked-platform-thread-state
PASS blocked-lock-owner-platform-id
PASS blocked-thread-has-lock-info
PASS blocked-thread-lock-owner-name
PASS locked-monitor-held-by-owner
PASS blocked-thread-does-not-own-target-monitor
PASS blocked-pair-cleaned-up
PASS synchronizer-capability-repeatable-read
PASS deadlock-first-lock-held
PASS deadlock-second-lock-held
PASS ownable-synchronizer-deadlock-detected
PASS monitor-only-excludes-reentrantlock-cycle
PASS ownable-synchronizer-owner-present
PASS deadlock-fixture-interruptibly-cleaned
PASS positive-platform-id-while-alive
PASS platform-worker-terminated
PASS virtual-worker-terminated
PASS post-termination-threadinfo-null
PASS thread-management-bean-still-available
passed=79
```

**Result:** 79/79 PASS. All race-sensitive details in the fixture use latches and bounded retries to avoid relying on a fixed sleep. Support for metrics and lock capabilities **depends on the JVM**; on the OpenJDK 24 runtime used for testing, the corresponding features are available so all 79 checks executed. When run on another provider, some branches may be skipped and the PASS count may be lower—this is not a data error if a feature is genuinely unsupported.

### 15.5. Key Sections to Review in the Code

| Test group | Representative assertions | Meaning |
| --- | --- | --- |
| Identity | `standard-threading-objectname` | MXBean matches standard platform name |
| Dual thread kinds | `platform-in-all-thread-ids`, `virtual-excluded-from-all-thread-ids` | Do not confuse platform/virtual |
| Snapshot | `threadinfo-virtual-null`, `threadinfo-platform-not-null` | `ThreadInfo` supports platform threads only |
| Depth | `bounded-stack-depth`, `dump-no-lock-collections` | Controls cost and returned fields |
| Batch IDs | `batch-snapshot-alignment`, `batch-virtual-is-null` | Preserves index alignment/nulls |
| Invalid inputs | `zero-id-rejected`, `negative-stack-depth-rejected` | API validation |
| Raw JMX | `jmx-threadinfo-is-composite` | Open Data served through `MBeanServer` |
| CPU | `platform-cpu-nanos-nonnegative`, `virtual-cpu-not-reported` | CPU time does not apply to virtual threads |
| Contention | `blocked-millis-nonnegative` | Guarded by capability and enabled checks |
| Object monitor | `blocked-lock-owner-platform-id`, `locked-monitor-held-by-owner` | `synchronized` lock analysis |
| Ownable deadlock | `ownable-synchronizer-deadlock-detected` | `ReentrantLock` cycle |
| Monitor-only check | `monitor-only-excludes-reentrantlock-cycle` | The two deadlock APIs are not equivalent |
| Cleanup | `deadlock-fixture-interruptibly-cleaned`, `post-termination-threadinfo-null` | Does not leave the test JVM hanging |

## 16. JDK 24+ Probe: Virtual-Thread Scheduler MXBean

This is an **additional JDK 24 API** and does not make `ThreadMXBean` observe virtual threads. The probe only **reads** the scheduler without calling `setParallelism()`. Running the source requires JDK 24+ and the `jdk.management` module.

### 16.1. `VirtualScheduler24Probe.java` File


```java
import java.lang.management.ManagementFactory;
import jdk.management.VirtualThreadSchedulerMXBean;

public final class VirtualScheduler24Probe {
    public static void main(String[] args) {
        VirtualThreadSchedulerMXBean bean =
                ManagementFactory.getPlatformMXBean(
                        VirtualThreadSchedulerMXBean.class);
        if (bean == null) throw new AssertionError("unavailable");
        System.out.println("PASS scheduler-mxbean-present");
        if (bean.getParallelism() < 1)
            throw new AssertionError("invalid target parallelism");
        System.out.println("PASS scheduler-parallelism-positive");
        if (!bean.getObjectName().toString().equals(
                "jdk.management:type=VirtualThreadScheduler"))
            throw new AssertionError("unexpected ObjectName");
        System.out.println("PASS scheduler-objectname");
        if (bean.getPoolSize() < -1)
            throw new AssertionError("invalid pool size");
        System.out.println("PASS pool-size-optional");
        System.out.println("passed=4");
    }
}
```

### 16.2. Compiling and Running with JDK 24+

```bash
javac --release 24 --add-modules jdk.management -encoding UTF-8 VirtualScheduler24Probe.java
java --add-modules jdk.management VirtualScheduler24Probe
```

OpenJDK 24 stdout:

```text
PASS scheduler-mxbean-present
PASS scheduler-parallelism-positive
PASS scheduler-objectname
PASS pool-size-optional
passed=4
```

This consists of only **4 assertions** covering availability, `ObjectName`, target parallelism, and the fact that `getPoolSize()` returns a count or the `-1` sentinel. It does not prove how many virtual threads are alive and must not be used as an exact virtual-thread count.

## 17. Production Troubleshooting Workflow

### 17.1. High Process CPU Usage

1. Verify that high CPU is process/host CPU rather than just request latency.
2. Inspect `getThreadCount`, `getTotalStartedThreadCount`, and peak to distinguish thread churn from a thread leak.
3. If `isThreadCpuTimeSupported()` and enabled, collect CPU counters for platform IDs that live long enough.
4. Compare **deltas over an interval**; do not compare cumulative totals across threads of different lifetimes.
5. For virtual workloads, do not attribute carrier CPU directly to a single virtual user task.
6. Use JFR/profilers/appropriate JDK diagnostics to inspect hotspots, and check pool/queue/application metrics.

### 17.2. Hanging Requests

1. Identify whether requests are waiting on HTTP, database, locks, queues, I/O, or thread starvation.
2. Collect bounded `ThreadInfo` for suspected platform threads.
3. Check `BLOCKED` state, lock owner, and stack; do not conclude deadlock solely from `BLOCKED`.
4. When a lock cycle is suspected, call `findDeadlockedThreads` if supported.
5. If the workload relies primarily on virtual threads, use `jcmd Thread.dump_to_file` to inspect virtual tasks.
6. On supported versions, combine JFR events / `VirtualThreadSchedulerMXBean` for scheduler pressure.

### 17.3. Abnormal Thread Count Growth

- Increasing `getThreadCount` can result from pool growth, unbounded cached thread pools, thread leaks, or carrier workers. It does **not** directly prove virtual task count is growing.
- Rising `getTotalStartedThreadCount` while live count stays flat indicates thread churn.
- A `getPeakThreadCount` reset by another component can cause the peak chart to drop suddenly; avoid calling reset when multiple monitoring clients share the JVM.
- Check thread pool-specific metrics (active/queue/completed/rejected) and executor configurations rather than relying solely on the MXBean.

### 17.4. Undetected Deadlock

A `null` return from `findDeadlockedThreads` **does not rule out**:
- Virtual-thread deadlocks (out of scope).
- Application-level circular waits across futures/queues/network.
- Starvation without an ownable monitor/lock cycle.
- Cycles involving synchronization mechanisms unsupported by the JVM.
- A race between the diagnostic check and the actual deadlock.

Combine timeouts, diagnostic logs/JFR/dumps, and targeted code review.

## 18. Common Mistakes

**1. Treating `ThreadMXBean` as a virtual-thread counter.**  
Incorrect. `ThreadMXBean` monitors platform threads only.

**2. Confusing a carrier platform thread with a virtual thread.**  
A carrier is counted as a platform thread and does not uniquely represent a single virtual request.

**3. Assuming `getAllThreadIds()` contains every `Thread` object.**  
It omits virtual IDs and captures only live platform IDs at snapshot time.

**4. Expecting `getThreadInfo(virtualId)` to return details.**  
Per Java SE 26, it returns `null`, even while the virtual thread is alive.

**5. Calling `getThreadInfo(id)` and expecting a stack trace.**  
The single-argument overload uses depth 0.

**6. Forgetting to null-check `ThreadInfo`.**  
An ID may have died, be virtual, or not exist; do not dereference immediately.

**7. Using thread IDs as permanent user IDs.**  
IDs may be reused after termination.

**8. Comparing counts from two timestamps as an atomic snapshot.**  
Threads change concurrently, so counts may differ.

**9. Forgetting to bound `maxDepth`.**  
Huge stack dumps are costly and leak internal data.

**10. Calling `dumpAllThreads(true, true)` continuously every second.**  
Risks production JVM overhead; use only when investigating.

**11. Assuming `RUNNABLE` means 100% CPU.**  
False; `Thread.State` and CPU usage measure different things.

**12. Assuming `BLOCKED` means deadlock.**  
A thread waiting normally on a monitor is not deadlocked.

**13. Confusing `getBlockedTime` milliseconds with `getThreadCpuTime` nanoseconds.**  
Produces charts with wrong units.

**14. Treating CPU `-1` as 0.**  
`-1` means unmeasurable/not applicable, not zero CPU usage.

**15. Calling CPU measurement without checking support flags.**  
May throw `UnsupportedOperationException`.

**16. Calling `setThreadCpuTimeEnabled(true)` on every HTTP request.**  
An uncontrolled global change and overhead risk.

**17. Forgetting contention monitoring may be disabled.**  
`getBlockedTime`/`getWaitedTime` return `-1` when disabled.

**18. Calling `setThreadContentionMonitoringEnabled` arbitrarily in production.**  
Can reset timing stats and disrupt other consumers.

**19. Requesting `lockedMonitors` when unsupported by the JVM.**  
Must check capabilities and handle `UnsupportedOperationException`.

**20. Treating empty `lockedMonitors` as "no locks used" when the request flag was false.**  
The data was simply not collected, not proof of no locks.

**21. Using `findMonitorDeadlockedThreads` to find `ReentrantLock`-only cycles.**  
Requires `findDeadlockedThreads` when ownable synchronizers are supported.

**22. Thinking `findDeadlockedThreads` detects virtual cycles.**  
It does not, per Java SE 26 `ThreadMXBean`.

**23. Creating a deadlock with `synchronized` and trying to interrupt to exit.**  
Interrupts do not break monitor entry acquisition; the fixture uses `ReentrantLock.lockInterruptibly`.

**24. Resetting the peak on every scrape.**  
Wipes shared peak metrics and hides incidents.

**25. Failing to lock down remote JMX permissions.**  
An unprotected JMX endpoint can expose data and allow operations.

**26. Printing full stack traces to public `/health`.**  
Leaks internal metadata and adds overhead.

**27. Treating `jcmd Thread.print` as equivalent to `Thread.dump_to_file`.**  
They cover different sets of virtual threads; choose the right one for your goal.

**28. Using `VirtualThreadSchedulerMXBean` `poolSize` as the virtual-thread count.**  
Pool size is the number of platform workers, not virtual instances.

**29. Using JDK 24+ APIs in a project built with `--release 17`.**  
Will not compile; separate Java 17/21/24 fixtures by target version.

**30. Assuming demo stdout reflects universal behavior across every JVM.**  
Capabilities, CPU time, and daemon counts vary by provider and runtime; production code needs guards.

## 19. Thread Observability Implementation Checklist

- [ ] Distinguish platform vs. virtual threads right in the dashboard schema.
- [ ] Verify the service's JDK/runtime version.
- [ ] Monitor platform counts from `ThreadMXBean` with accurate semantics.
- [ ] Never use platform count to infer virtual thread count.
- [ ] Bound IDs and `maxDepth` when calling `getThreadInfo`.
- [ ] Check for `null`/missing `ThreadInfo`.
- [ ] Never use thread IDs as long-lived business identities.
- [ ] Use consistent units: CPU in nanoseconds, contention in milliseconds.
- [ ] Check capability and enabled flags before reading CPU/time/lock details.
- [ ] Enable measurements via controlled configuration, never per request.
- [ ] Do not reset peak when multiple monitoring components share the JVM.
- [ ] Choose the right deadlock method for monitors vs. ownable synchronizers.
- [ ] Note that `findDeadlockedThreads` does not see virtual cycles.
- [ ] When virtual threads are used, utilize JFR and `jcmd Thread.dump_to_file`.
- [ ] On JDK 24+, consider the scheduler-level MXBean without calling `setParallelism` during observation.
- [ ] Separate worker pool active/queue metrics from platform `ThreadMXBean` counts.
- [ ] Enforce retention and redaction for stack traces, paths, and lock names.
- [ ] Protect JMX connectors with auth, TLS, network boundaries, and permissions.
- [ ] Test on the exact deployment JDK/provider; unsupported branches must degrade safely.
- [ ] Collect metrics infrequently enough to avoid slowing down a struggling JVM.

## 20. Self-Check Questions

**1. Which thread type does `ThreadMXBean` monitor in Java SE 26?**  
Platform threads; it does **not** monitor virtual threads.

**2. How do you obtain the `ThreadMXBean` instance?**  
`ManagementFactory.getThreadMXBean()`.

**3. What is the standard MBean `ObjectName`?**  
`java.lang:type=Threading`.

**4. Does `getThreadCount` count 100,000 running virtual threads?**  
No. It counts platform threads only.

**5. Does `getAllThreadIds` include virtual thread IDs?**  
No.

**6. What does `getThreadInfo(virtualId)` return?**  
`null`.

**7. Does `getThreadInfo(id)` return a stack trace by default?**  
No; it is equivalent to depth 0.

**8. What can `ThreadInfo` for a dead ID be?**  
`null`.

**9. Are thread IDs guaranteed unique forever?**  
No; only unique during a thread's lifetime, and they may be reused after termination.

**10. What does `getPeakThreadCount` mean?**  
The peak number of live platform threads since startup or the last peak reset.

**11. Is `resetPeakThreadCount` read-only?**  
No; it mutates a global metric.

**12. What units do CPU time and blocked time use?**  
CPU uses **nanoseconds**; blocked/waited use **milliseconds**.

**13. Does CPU time = -1 mean 0% CPU?**  
No. Unmeasurable/not applicable.

**14. Can CPU time be called on every JVM?**  
No. You must check capabilities and enabled status.

**15. When does `blockedTime` equal -1?**  
When contention monitoring is disabled.

**16. Is a thread in `BLOCKED` always deadlocked?**  
Not necessarily.

**17. How do `findMonitorDeadlockedThreads` and `findDeadlockedThreads` differ?**  
The second can include ownable synchronizers in addition to object monitors.

**18. Does `findDeadlockedThreads` detect cycles involving virtual threads?**  
No, per Java SE 26 `ThreadMXBean`.

**19. How do you dump both platform and virtual threads?**  
Use `jcmd <pid> Thread.dump_to_file -format=json <file>` on a supported JDK.

**20. Which JDK introduced `VirtualThreadSchedulerMXBean`?**  
JDK 24.

**21. Is scheduler `poolSize` equal to the virtual thread count?**  
No; it is the number of platform scheduler workers.

**22. Should `ThreadMXBean` be used to decide which thread to interrupt?**  
No; snapshots are not synchronization controllers.

**23. Does the fixture JVM open a remote JMX port?**  
No. It uses only the local platform `MBeanServer`.

**24. Why does the deadlock fixture use `ReentrantLock.lockInterruptibly`?**  
It allows detecting the deadlock and then releasing it via interrupt, preventing the test program from hanging.

**25. Why are 79 checks run on one JVM while another JDK may run fewer?**  
Optional CPU/contention/lock monitoring depends on support flags.

**26. Why are there three source files for Java 17/21/24?**  
Each API has a different minimum Java version; separating them keeps each compilation target valid.

## 21. Current Official References

- [Oracle Java SE 26 — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html): platform-only scope, thread counts/IDs, CPU time, contention, stack snapshots, deadlock detection, capabilities.
- [Oracle Java SE 26 — `ThreadInfo`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadInfo.html): ID/name/state, lock owner, blocked/waited metrics, stacks, `from(CompositeData)`.
- [Oracle Java SE 26 — `ManagementFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ManagementFactory.html): accessing platform MXBeans and `MBeanServer`.
- [Oracle Java SE 26 — `LockInfo`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/LockInfo.html): lock identity information.
- [Oracle Java SE 26 — `MonitorInfo`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MonitorInfo.html): owned object monitor details.
- [Oracle Java SE 26 — `Thread`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html): platform/virtual, `isVirtual()`, and `threadId()`.
- [Oracle JDK 26 — Virtual Threads Guide](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html): thread dumps, JFR, and virtual-thread operations.
- [Oracle JDK 26 — `jcmd` command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html): `Thread.dump_to_file` options and `Thread.print`.
- [Oracle Java SE 26 — `VirtualThreadSchedulerMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html): JDK 24+ scheduler-level monitoring, queued/mounted estimates.
- [Oracle Java SE 26 — `com.sun.management.ThreadMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.management/com/sun/management/ThreadMXBean.html): JDK-specific extension for allocated bytes and batch CPU metrics when available.
- [Oracle Java SE 26 — `MBeanServer`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServer.html): raw JMX operations/attributes.
- [Oracle Java SE 26 — `CompositeData`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/CompositeData.html): Open Data mapping of `ThreadInfo`.

**Conclusion:** `ThreadMXBean` is the standard tool for **monitoring platform threads**, not all virtual threads. For platform threads, use counts, bounded `ThreadInfo` snapshots, CPU/contention capabilities, and lock-appropriate deadlock methods. For virtual workloads, add JFR, `jcmd Thread.dump_to_file`, and the JDK 24+ scheduler MXBean. Do not turn monitoring data into a synchronization control mechanism, do not judge "application/Internet health" solely from thread counts, and do not modify global measurement settings on the request path.
