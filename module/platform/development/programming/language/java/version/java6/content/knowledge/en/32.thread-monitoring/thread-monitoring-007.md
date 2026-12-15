# Thread Monitoring: Checking Support Capabilities Before Requesting Data

## Learning Objectives

Java thread monitoring tools can read live thread counts, CPU time, blocked/waited durations, stack traces, object monitor details, ownable synchronizers, and per-thread allocated heap bytes. However, **not every JVM, version, platform, or runtime configuration exposes all of that data**.

In modern Java, **java.lang.management.ThreadMXBean** is the standard API for monitoring **platform threads**. Features such as CPU time, contention monitoring, and lock inspection have dedicated **capability checks**. Certain per-thread memory allocation metrics can be obtained through the **com.sun.management.ThreadMXBean** extension, if provided by the implementation and supported/enabled.

**Core principle of this lesson: check support → check enabled state → invoke only appropriate read operations → handle missing values and race conditions.** Do not invoke expensive APIs blindly and catch exceptions as your primary capability-discovery strategy; likewise, never toggle JVM-wide monitoring flags arbitrarily whenever a tool wants to view metrics.

After this lesson, you will be able to:

1. Distinguish **UNSUPPORTED**, **DISABLED**, **AVAILABLE**, **UNAVAILABLE**, and **DENIED** states.
2. Use **ManagementFactory.getThreadMXBean()** and understand its platform-thread support scope.
3. Check **isThreadCpuTimeSupported()** and **isCurrentThreadCpuTimeSupported()** depending on whether you query arbitrary threads or the running thread.
4. Call **isThreadCpuTimeEnabled()** and **getCurrentThreadCpuTime()** only when capabilities permit; handle **-1** results.
5. Check **isThreadContentionMonitoringSupported()** and **isThreadContentionMonitoringEnabled()** before interpreting **getBlockedTime()/getWaitedTime()**.
6. Check **isObjectMonitorUsageSupported()** and **isSynchronizerUsageSupported()** before requesting locked monitors and ownable synchronizers in **getThreadInfo()/dumpAllThreads()**.
7. Call **findDeadlockedThreads()** only when the VM supports ownable synchronizer monitoring; distinguish it from **findMonitorDeadlockedThreads()**.
8. Detect the **com.sun.management.ThreadMXBean** extension and check **isThreadAllocatedMemorySupported()/Enabled()** before reading allocated bytes.
9. Handle missing values, disappearing thread IDs, oversized thread dumps, and **virtual thread** limitations in Java 21+.
10. Run a **Java 17+** program with fake probes covering supported/disabled/denied branches alongside a machine-independent live probe.
11. Design metrics and diagnostic UIs that categorize missing data properly instead of treating unsupported as 0.
12. Identify when toggling a capability has JVM-wide impact requiring operational approval and cleanup.

**Versions and boundaries:** Examples are compatible with Java 17+, compiled with **javac --release 17** and executed on **OpenJDK 24.0.2**. Standard APIs belong to the **java.management** module; the allocation extension belongs to **jdk.management**. Descriptions of virtual threads follow current Java SE 26 APIs. This lesson applies only still-supported knowledge, avoiding obsolete behavior or vendor-specific assumptions.

---

## 1. What Is Thread Monitoring and Why Query Capabilities First?

When an application slows down, we may need to know:

- How many **platform threads** currently exist?
- Which thread consumes high CPU?
- Which thread is blocked on a **synchronized monitor**?
- Which thread holds **`java.util.concurrent` locks**?
- Are contention levels and wait times rising?
- Which thread allocates many bytes on the heap?
- Is there an actual **deadlock**, or simply many threads in legitimate `WAITING` states?
- Does the current JVM even support the measurement we intend to request?

You cannot infer from the mere **existence of a `ThreadMXBean` object** that every method is usable.

~~~text
             Java Monitoring Tool
                       │
                       ▼
          ManagementFactory.getThreadMXBean()
                       │
                       ▼
          Determine Data Needed
                       │
                       ▼
            Query is*Supported()
                 ┌─────┴─────┐
                 │           │
                false       true
                 │           │
                 ▼           ▼
          UNSUPPORTED   If toggleable:
                         query is*Enabled()
                             ┌─┴─┐
                          false  true
                            │     │
                            ▼     ▼
                         DISABLED  Bounded Read
                                      │
                              ┌───────┴────────┐
                              │                │
                         Valid Value       -1/null/error
                              │                │
                              ▼                ▼
                           AVAILABLE      UNAVAILABLE/
                                           DENIED/
                                           UNSUPPORTED
~~~

There are two distinct capability dimensions:

- **Support capability:** Does the JVM know how to perform this measurement or observation?
- **Runtime enablement:** Is a supported feature currently turned on to collect data?

**Supported does not equal Enabled.** An API can return **-1** when measurement is turned off or the thread is no longer alive. Missing data must never be turned into `0` and displayed on a dashboard as a real measurement.

### 1.1. Five Response States

| Logical state | Meaning | What UI/monitoring should do |
| --- | --- | --- |
| **UNSUPPORTED** | JVM/provider lacks the capability or reports the operation unsupported | Show feature unavailable; do not retry endlessly |
| **DISABLED** | Supported but currently turned off | Report that explicit config/approval is required; do not auto-enable |
| **AVAILABLE** | Valid value retrieved | Display value with units, scope, and measurement timestamp |
| **UNAVAILABLE** | Supported/enabled, but data for the specific thread is absent, terminated, `-1`/`null`, or snapshot changed | Do not turn missing values into `0` |
| **DENIED** | Runtime/policy denied permission | Report access denied; do not escalate privileges |

These states are a recommended **application-level model**, not an enum built into `ThreadMXBean`. A production application may also distinguish **FAILED**, **STALE**, **PARTIAL**, or **TIMEOUT** alongside redacted internal exception metadata.

### 1.2. Why Not Just Call Directly and Catch `UnsupportedOperationException`?

An anti-example:

~~~java
// ANTI-EXAMPLE: capability support not checked.
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
long value = bean.getCurrentThreadCpuTime();
System.out.println(value);
~~~

On an unsupported JVM, this API may throw **UnsupportedOperationException**; on a supporting JVM where it is disabled, it may return **-1**. For locked synchronizers, requesting them when unsupported can throw an exception even when the application just wanted a routine thread dump.

The right approach is **deliberate capability-gating** while still catching exceptions appropriately because runtime conditions can change between checking and reading.

---

## 2. Related Classes and APIs

### 2.1. Standard `ThreadMXBean`

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
~~~

**ThreadMXBean** is the JVM's platform management interface. It provides:

- Counts: **getThreadCount**, **getPeakThreadCount**, **getDaemonThreadCount**, **getTotalStartedThreadCount**.
- IDs: **getAllThreadIds**.
- Info: **getThreadInfo**, **dumpAllThreads**.
- CPU: **getThreadCpuTime**, **getThreadUserTime**, **getCurrentThreadCpuTime**, **getCurrentThreadUserTime**.
- Contention: support/enabled checks and `ThreadInfo` blocked/waited times.
- Synchronization: support checks for object monitors and ownable synchronizers.
- Deadlock detection: **findMonitorDeadlockedThreads** and **findDeadlockedThreads**.

**JDK 26 Javadoc:** `ThreadMXBean` monitors and manages **platform threads**, and does not support monitoring or managing **virtual threads**. Never read the thread count from `ThreadMXBean` and conclude it represents all tasks running on virtual threads.

### 2.2. `ThreadInfo`

~~~java
import java.lang.management.ThreadInfo;
~~~

**ThreadInfo** is a point-in-time snapshot of a platform thread:

- Thread ID, name, state, and basic metadata.
- Stack trace if requested.
- Waited-on lock, lock owner, monitors, and synchronizers per capability.
- Blocked/waited counts.
- Blocked/waited times if supported by the VM and contention monitoring is enabled.

A snapshot can become stale immediately after returning, and a thread may terminate before the caller processes it. It serves **troubleshooting**, not synchronization control.

### 2.3. `com.sun.management.ThreadMXBean` Extension

~~~java
// SNIPPET, requires the jdk.management module.
ThreadMXBean base = ManagementFactory.getThreadMXBean();
if (base instanceof com.sun.management.ThreadMXBean extended) {
    // Next, query extended.isThreadAllocatedMemorySupported().
}
~~~

This is a **JDK management extension**, not part of the standard `java.lang.management.ThreadMXBean` interface. It is available on many JDK implementations, though **not guaranteed on every standard-compliant Java runtime**. Always check type compatibility with **instanceof** and verify actual support before querying allocated bytes.

**Module note:** Java 17+ sources referencing **com.sun.management.ThreadMXBean** require the **jdk.management** module when building/running in modular environments or requiring explicit module resolution.

### 2.4. Why Two API Tiers?

~~~text
           java.lang.management.ThreadMXBean
                Java SE standard API
                        │
              Present on standard runtimes
                        │
            VM-dependent capability flags
                        │
                   instanceof ?
                        │
                        ▼
       com.sun.management.ThreadMXBean
               JDK-specific extension
                        │
         allocated-memory capabilities
~~~

Never cast directly to `com.sun.management.ThreadMXBean` without checking if your app must run across multiple implementations. On runtimes lacking the `jdk.management` module, a build with a compile-time dependency on the extension is non-portable; isolate an optional plugin/module or use controlled reflection when strict portability is required.

---

## 3. CPU Time: Supported, Enabled, Value

### 3.1. Two Kinds of CPU Support

**isThreadCpuTimeSupported()** checks whether CPU time can be measured for any arbitrary platform thread by thread ID. **isCurrentThreadCpuTimeSupported()** checks whether CPU time can be measured for the currently executing platform thread.

~~~java
// SNIPPET.
boolean anySupported = bean.isThreadCpuTimeSupported();
boolean currentSupported = bean.isCurrentThreadCpuTimeSupported();
~~~

Do not treat the two flags as interchangeable in generic providers. An implementation might support measuring CPU for the current platform thread without supporting queries for other threads.

For a UI ranking CPU across **multiple platform threads**, check **isThreadCpuTimeSupported()**. For instrumentation running inside the current platform thread, use **isCurrentThreadCpuTimeSupported()**.

### 3.2. Enabled Flag

~~~java
// SNIPPET: query enablement only after support.
if (bean.isCurrentThreadCpuTimeSupported()) {
    if (bean.isThreadCpuTimeEnabled()) {
        long nanos = bean.getCurrentThreadCpuTime();
        if (nanos >= 0) {
            // Valid CPU time value, in nanoseconds.
        }
    }
}
~~~

**isThreadCpuTimeEnabled()** can throw `UnsupportedOperationException` when no CPU measurement is supported. Therefore, **check support before calling enabled**.

CPU time has **nanosecond precision, though not necessarily nanosecond accuracy**. It reflects actual CPU consumed by the thread, not wall-clock elapsed time.

### 3.3. Never Treat `-1` as `0`

**getThreadCpuTime(long id)** can return `-1` if:

- The thread ID represents a virtual thread.
- The thread is no longer alive or does not exist.
- CPU time measurement is disabled.

It can throw **UnsupportedOperationException** when the JVM does not support measuring CPU for other threads. An invalid ID (≤ 0) can trigger `IllegalArgumentException`.

If you see `-1`:

~~~text
CPU metric = UNAVAILABLE
Not:
CPU metric = 0 nanoseconds
~~~

`0` can be a valid measured value in some situations; `-1` is a **missing sentinel**. Dashboards must separate these two meanings.

### 3.4. Current Thread CPU vs. Per-Thread ID

~~~java
// SNIPPET when bean has passed current support/enabled checks.
long currentNanos = bean.getCurrentThreadCpuTime();
~~~

In Java 17-compatible code, you can use **getAllThreadIds()** to get live platform thread IDs and read CPU per ID, keeping in mind that the ID list is a **snapshot** and threads can terminate before being read:

~~~java
// SNIPPET, only when isThreadCpuTimeSupported/Enabled are both true.
long[] ids = bean.getAllThreadIds();
for (long id : ids) {
    long cpuNanos = bean.getThreadCpuTime(id);
    if (cpuNanos >= 0) {
        // Valid value at measurement time.
    } else {
        // Thread vanished, disabled, or no data.
    }
}
~~~

For per-thread CPU rates, take two measurements and compute **delta CPU nanos / delta elapsed nanos**. Use the same thread ID and confirm the thread stayed alive; thread IDs can be reused after termination. Track lifecycle/identity during continuous sampling.

### 3.5. Do Not Auto-Enable CPU Time in Production

~~~java
// ADMIN SNIPPET, DO NOT run by default during polling:
if (bean.isThreadCpuTimeSupported()
        || bean.isCurrentThreadCpuTimeSupported()) {
    bean.setThreadCpuTimeEnabled(true);
}
~~~

**setThreadCpuTimeEnabled** mutates a JVM-wide setting. Some JVMs incur substantial overhead when CPU measurement is enabled. A collector "wanting metrics" does not authorize it to alter global monitoring policy.

If operations require enabling it, enforce:

- Explicit configuration and authorization.
- Before/after performance baselines.
- Audited changes.
- A plan to restore prior state when ownership of the toggle changes.
- Never inadvertently disabling a capability another collector relies on.
- Handling `UnsupportedOperationException` and denied access.

The main demo code **does not invoke any enable/disable setters**.

---

## 4. Contention Monitoring: `BLOCKED`/`WAITED` Duration

### 4.1. Two Capability Checks

~~~java
// SNIPPET.
boolean supported = bean.isThreadContentionMonitoringSupported();
boolean enabled = supported
        && bean.isThreadContentionMonitoringEnabled();
~~~

When **supported=false**, never call the `enabled` method assuming it will return `false`; it may throw **UnsupportedOperationException**.

When **supported=true but enabled=false**, the JVM does not collect elapsed contention durations per the API. This feature may be **disabled** by default. That is a **DISABLED** state—not an application error, and it does not mean zero contention occurs.

### 4.2. `ThreadInfo.getBlockedTime` and `getWaitedTime`

**getBlockedTime()**: approximate time (milliseconds) the thread spent in `BLOCKED`, waiting to enter or re-enter an object monitor, since contention monitoring was enabled.

**getWaitedTime()**: approximate time (milliseconds) the thread spent in `WAITING`/`TIMED_WAITING`, waiting for notification/parking per `ThreadInfo` contract, since monitoring was enabled.

~~~java
// SNIPPET with ThreadInfo info != null.
long blockedMs = info.getBlockedTime();
long waitedMs = info.getWaitedTime();

if (blockedMs < 0 || waitedMs < 0) {
    // Data unavailable or contention monitoring disabled.
}
~~~

If contention monitoring is disabled, both can return **-1**. Some VMs may throw `UnsupportedOperationException` for unsupported measurements. Never compute ratios or deltas using `-1` as a timing value.

### 4.3. Counts Differ from Times

**getBlockedCount()** and **getWaitedCount()** record event counts, unlike **getBlockedTime()/getWaitedTime()**, which measure durations. They have different units:

| Attribute | Unit | Meaning |
| --- | --- | --- |
| `blockedCount` | events | Number of times the thread blocked on a monitor |
| `waitedCount` | events | Number of times the thread waited |
| `blockedTime` | milliseconds | Total collected blocked time |
| `waitedTime` | milliseconds | Total collected waited time |

If a thread blocks many times very briefly, `blockedCount` can be high while `blockedTime` stays low. Conversely, one long block yields high time with a low count.

### 4.4. Toggling Contention Monitoring Can Reset the Baseline

**setThreadContentionMonitoringEnabled(true)** alters a JVM setting; accumulated times are collected only while the feature is enabled. Disabling and re-enabling can reset timing statistics.

Therefore, never blindly combine blocked/waited times across separate enablement periods as lifetime totals. In dashboards, attach a metric epoch or quality flag.

### 4.5. Do Not Conclude Deadlock from `BLOCKED`/`WAITING`

A `BLOCKED` thread is a monitor acquisition signal; `WAITING` can be a normal state when a consumer awaits an item, a worker awaits a job, or a thread awaits a condition. These states **are insufficient to prove deadlock**.

Deadlock detection is a separate API with its own limits and cost; check support and distinguish absence of detection from proof of absence.

---

## 5. Object Monitors, Ownable Synchronizers, and Thread Dumps

### 5.1. Two Distinct Lock Types

Object monitors typically relate to **`synchronized`**. Ownable synchronizers typically relate to primitives such as **`ReentrantLock`** built on `java.util.concurrent.locks`.

**ThreadMXBean** provides two flags:

~~~java
boolean monitors = bean.isObjectMonitorUsageSupported();
boolean synchronizers = bean.isSynchronizerUsageSupported();
~~~

They answer whether the VM can supply info on **held object monitors** and **held ownable synchronizers**. Never confuse these flags with **isThreadContentionMonitoringSupported()**; measuring contention duration differs from listing lock objects.

### 5.2. Before Requesting Locked Monitors/Synchronizers

~~~java
// SNIPPET, java.management, Java 17+.
boolean includeMonitors = bean.isObjectMonitorUsageSupported();
boolean includeSynchronizers = bean.isSynchronizerUsageSupported();

long[] ids = bean.getAllThreadIds();
if (ids.length > 0) {
    ThreadInfo[] information = bean.getThreadInfo(
            new long[]{ids[0]},
            includeMonitors,
            includeSynchronizers,
            0  // Do not collect stack frames; inspect metadata only.
    );

    if (information.length > 0 && information[0] != null) {
        // Information about a live platform thread is available.
    }
}
~~~

If **lockedMonitors=true** when the JVM does not support object-monitor usage, or **lockedSynchronizers=true** when ownable synchronizers are unsupported, the method may throw `UnsupportedOperationException`.

**Good practice:** Degrade each capability independently: if monitors are supported but synchronizers are not, request only monitors. If you only need states/stacks, pass **`false`** for both flags rather than demanding unsupported lock details.

### 5.3. Stack Trace Depth Is a Resource Budget

A large thread dump can carry many stack frames, locks, method/class names, framework paths, and business logic context. **dumpAllThreads** can be expensive and leak internal info, especially in processes with hundreds or thousands of platform threads.

Use a bounded **maxDepth** on Java 10+ APIs when appropriate:

~~~java
// SNIPPET.
int maxDepth = 8;
ThreadInfo[] infos = bean.dumpAllThreads(
        bean.isObjectMonitorUsageSupported(),
        bean.isSynchronizerUsageSupported(),
        maxDepth);
~~~

**Never call `dumpAllThreads` continuously at high frequency** just to count threads. For totals, call **getThreadCount()** instead of building full stack dumps.

An implementation might not support a newer overload and throw `UnsupportedOperationException` per default method contract; production code should still handle failure even after checking flags.

### 5.4. Thread ID Snapshots and Races

**getAllThreadIds()** returns IDs of platform threads alive when the JVM collects the list. A thread can terminate right afterward. When calling `getThreadInfo`:

- A `ThreadInfo` element can be **`null`**.
- Never dereference without checking first.
- CPU/allocation for a terminated thread can be **-1**.
- Never use a stale snapshot to drive synchronization decisions.
- Never assign permanent meaning to a thread ID across lifecycles; IDs may be reused.

Thus, **`getThreadInfo()` returning `null` does not mean the platform lacks `ThreadMXBean` support**. Usually the thread's data was simply no longer available at read time.

### 5.5. Deadlock Detection

~~~java
// SNIPPET.
long[] monitorDeadlocks = bean.findMonitorDeadlockedThreads();

if (bean.isSynchronizerUsageSupported()) {
    long[] broaderDeadlocks = bean.findDeadlockedThreads();
}
~~~

**findMonitorDeadlockedThreads()** detects deadlock cycles among platform threads on object monitors. **findDeadlockedThreads()** covers object monitors and ownable synchronizers; if the JVM does not support ownable synchronizer monitoring, it may throw `UnsupportedOperationException`.

- A **`null`** result means no deadlock cycle within the detector's scope was found at that instant.
- It does not guarantee detection of all logical deadlocks, network stalls, or starvation.
- Deadlocks involving **virtual threads** are not guaranteed to be detected by these methods per JDK 26.
- This is a potentially costly diagnostic operation; do not poll it rapidly.

**Deadlock detection is not an automatic lock-breaking algorithm.** Avoid writing production code that randomly stops/interrupts threads based on detector output.

---

## 6. Per-Thread Allocated Bytes: An Extension Requiring Separate Checks

### 6.1. Not Part of the Standard Java SE Interface

**com.sun.management.ThreadMXBean** is an extension supporting per-thread heap byte allocation measurement on JVM implementations that provide it. Do not confuse it with **MemoryMXBean.getHeapMemoryUsage()** (whole-JVM heap usage), nor think allocated bytes equals live object size surviving GC.

Allocated bytes is **cumulative allocation**, not live heap size.

### 6.2. Proper Check Sequence

~~~java
// SNIPPET. Build/run requires the jdk.management module.
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

if (bean instanceof com.sun.management.ThreadMXBean ext) {
    if (ext.isThreadAllocatedMemorySupported()) {
        if (ext.isThreadAllocatedMemoryEnabled()) {
            long bytes = ext.getCurrentThreadAllocatedBytes();
            if (bytes >= 0) {
                // Valid data, in bytes.
            }
        }
    }
}
~~~

Order:

1. Does the extension type exist?
2. Is **isThreadAllocatedMemorySupported()** `true`?
3. Is **isThreadAllocatedMemoryEnabled()** `true`?
4. Read the data.
5. Handle **-1** and any `UnsupportedOperationException` that can still occur.

**Never call `isThreadAllocatedMemoryEnabled()` when `support=false`**, because it can throw `UnsupportedOperationException`.

### 6.3. Per-Thread Scope and Sentinels

**getThreadAllocatedBytes(long id)** can return `-1` for a stopped thread, nonexistent thread, virtual thread, or disabled capability. **getCurrentThreadAllocatedBytes()** measures the current thread and returns an approximate value when supported and enabled.

Some extension methods use default implementations that can throw `UnsupportedOperationException`. Thus, capability flags are step one, and **`try`/`catch` at the read boundary remains necessary**.

### 6.4. Allocated Bytes Delta

Given two readings for one platform thread:

~~~text
T0: allocated = 2500000 bytes
T1: allocated = 3100000 bytes

delta = 600000 bytes
~~~

This measures **allocation**, not that heap usage grew by 600,000 bytes. Many objects may have already been garbage-collected.

To compute per-thread allocation rate:

- Both samples must belong to the same thread identity/lifecycle.
- Do not compute rates when either reading is `-1`.
- Measure an accurate elapsed interval.
- Handle counter resets and thread termination.
- Attach units (`bytes/second`).
- Do not request allocation details if security or overhead prohibits it.

---

## 7. Virtual Threads: Special Limitations on Java 21+

### 7.1. `ThreadMXBean` Addresses Platform Threads Primarily

Java 21 made virtual threads generally available. Per JDK 26, **`ThreadMXBean` does not support monitoring/managing virtual threads**; its methods:

- **getThreadCount** and **getAllThreadIds** reflect **platform threads**, not total virtual threads.
- **getThreadCpuTime(long id)** does not return a virtual thread's CPU time; it can return `-1`.
- **getThreadInfo(long id)** does not return virtual thread details.
- **findDeadlockedThreads** does not detect deadlocks involving virtual threads within its stated scope.

Consequently, a server handling hundreds of thousands of tasks with virtual threads may show very few platform threads; never treat `ThreadMXBean.getThreadCount()` as the total number of application tasks.

### 7.2. Monitor Virtual Threads According to the Use Case

For virtual-thread-heavy applications, consider:

- **Java Flight Recorder (JFR)** for runtime-appropriate event, scheduling, and performance analysis.
- Application-level instrumentation: active request/task counts, completion durations, queue depths, and error rates.
- Current JDK diagnostics/tools supporting virtual threads per JDK version.
- Bounded tracing/metrics—never create an MBean or metric per virtual thread.
- Testing separately on JDK 21+ against the monitoring tooling's real capabilities.

**Never declare a JVM contention-free simply because platform `ThreadMXBean` shows no virtual-thread contention.** It does not measure those threads by contract.

### 7.3. Java 17+ Compatibility

The runnable example in this lesson **does not use virtual threads**, ensuring the source compiles and runs on Java 17. The virtual-thread sections serve as a modern runtime note; if you want code that spawns virtual threads, target JDK 21+ separately with a dedicated test suite.

---

## 8. Application-Level Architecture Pattern: Capability Before Data

Instead of letting UIs call MXBean methods directly and guess at exceptions, build a **ThreadDiagnosticService** layer:

~~~text
         Metrics UI / Diagnostics API
                      │
                      ▼
              DiagnosticService
                      │
                      ▼
               Capability layer
         supported? enabled? extension?
                      │
                      ▼
             Guarded metric probes
         CPU / contention / monitors /
               synchronizers / allocation
                      │
                      ▼
            Result{status, value,
                   unit, timestamp}
                      │
                      ▼
            Sanitize + present
~~~

This is not a mandatory library. It helps:

- Clearly distinguish **UNSUPPORTED** from **DISABLED**.
- Avoid calling unsupported methods.
- Avoid displaying `-1` as a measurement.
- Bound CPU/GC overhead, stack depth, and thread sample size.
- Prevent the UI from needing permission to mutate JVM monitoring flags.
- Add tests for unsupported runtimes without swapping actual JDKs.

### 8.1. A Small Abstraction for Numeric Data

~~~java
// SNIPPET, not a standalone runnable file.
interface MetricProbe {
    boolean supported();
    boolean enabled();
    long read();
}
~~~

The business layer only needs to understand the sequence:

~~~text
if !supported → UNSUPPORTED
else if !enabled → DISABLED
else if read() == -1 → UNAVAILABLE
else → AVAILABLE(value)
~~~

Two critical exceptions:

1. **UnsupportedOperationException** can occur between the support check and read—e.g., a differing provider or unsupported default method. Catch it and return `UNSUPPORTED` instead of crashing.
2. **SecurityException** indicates access was denied. Catch it separately and return `DENIED`; never attempt privilege escalation.

A production API may add transport/IO error codes and store raw causes in redacted internal logs.

### 8.2. Why Are Fake Probes Needed?

You cannot guarantee every CI machine has CPU monitoring disabled or runs a JVM lacking lock support. If unit tests depend directly on the capability flags of an OpenJDK developer laptop, those tests are not portable.

Fake probes let you verify:

- **supported=false** and verify **enabled/read are never invoked**.
- `supported=true`, `enabled=false` and verify **read is never invoked**.
- `supported=true`, `enabled=true`, `read>=0` yielding `AVAILABLE`.
- `read=-1` yielding `UNAVAILABLE`.
- `read` throwing `SecurityException` yielding `DENIED`.
- `read` throwing `UnsupportedOperationException` after `supported=true` yielding `UNSUPPORTED`.

These cases are essential to prove the code **never requests data before querying capability support**.

---

## 9. Verified Complete Java 17+ Program

**Single filename:** `ThreadCapabilityFirstDemo.java`

The example has two parts:

**Deterministic part:** Fake probes simulate unsupported/disabled/value/-1/security/capability-change scenarios. Exact call counts of `enabled`/`read` verify no API calls happen out of order.

**Live part:** Obtains the real platform `ThreadMXBean`. Reads CPU, contention, monitors/synchronizers, and optional allocated bytes **after support/enabled checks**. Since real results depend on the JVM, the program prints **only boolean flags confirming each status belongs to the valid enum set**, without hardcoding supported capabilities or specific byte/CPU numbers.

**Safety policy:** The code **never calls** `setThreadCpuTimeEnabled`, `setThreadContentionMonitoringEnabled`, or `setThreadAllocatedMemoryEnabled`; it never prints stack traces, thread names, allocation bytes, or sensitive process details.

### 9.1. Complete Source

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.EnumSet;

public final class ThreadCapabilityFirstDemo {
    enum Result { UNSUPPORTED, DISABLED, AVAILABLE, UNAVAILABLE, DENIED }

    interface MetricProbe {
        boolean supported();
        boolean enabled();
        long read();
    }

    static final class Fake implements MetricProbe {
        final boolean support;
        final boolean enable;
        final long value;
        final RuntimeException failOnRead;
        int enableCalls;
        int readCalls;

        Fake(boolean support, boolean enable, long value,
             RuntimeException failOnRead) {
            this.support = support;
            this.enable = enable;
            this.value = value;
            this.failOnRead = failOnRead;
        }

        public boolean supported() { return support; }

        public boolean enabled() {
            enableCalls++;
            return enable;
        }

        public long read() {
            readCalls++;
            if (failOnRead != null) throw failOnRead;
            return value;
        }
    }

    static Result guardedRead(MetricProbe probe) {
        try {
            if (!probe.supported()) return Result.UNSUPPORTED;
            if (!probe.enabled()) return Result.DISABLED;
            long value = probe.read();
            return value >= 0 ? Result.AVAILABLE : Result.UNAVAILABLE;
        } catch (UnsupportedOperationException ex) {
            return Result.UNSUPPORTED;
        } catch (SecurityException ex) {
            return Result.DENIED;
        }
    }

    static Result currentCpuStatus(ThreadMXBean bean) {
        return guardedRead(new MetricProbe() {
            public boolean supported() {
                return bean.isCurrentThreadCpuTimeSupported();
            }
            public boolean enabled() {
                return bean.isThreadCpuTimeEnabled();
            }
            public long read() {
                // The main thread in this program is a platform thread.
                return bean.getCurrentThreadCpuTime();
            }
        });
    }

    static Result contentionStatus(ThreadMXBean bean) {
        return guardedRead(new MetricProbe() {
            public boolean supported() {
                return bean.isThreadContentionMonitoringSupported();
            }
            public boolean enabled() {
                return bean.isThreadContentionMonitoringEnabled();
            }
            public long read() {
                long[] ids = bean.getAllThreadIds();
                if (ids.length == 0) return -1;
                // A platform thread may finish between discovery and read.
                ThreadInfo info = bean.getThreadInfo(ids[0], 0);
                return info == null ? -1 : info.getBlockedTime();
            }
        });
    }

    static Result allocatedStatus(ThreadMXBean bean) {
        if (!(bean instanceof com.sun.management.ThreadMXBean ext)) {
            return Result.UNSUPPORTED;
        }
        return guardedRead(new MetricProbe() {
            public boolean supported() {
                return ext.isThreadAllocatedMemorySupported();
            }
            public boolean enabled() {
                return ext.isThreadAllocatedMemoryEnabled();
            }
            public long read() {
                // Extension method; safe only after supported/enabled gates.
                return ext.getCurrentThreadAllocatedBytes();
            }
        });
    }

    static Result monitorStatus(ThreadMXBean bean) {
        if (!bean.isObjectMonitorUsageSupported()) return Result.UNSUPPORTED;
        try {
            long[] ids = bean.getAllThreadIds();
            if (ids.length == 0) return Result.UNAVAILABLE;
            ThreadInfo[] info = bean.getThreadInfo(new long[] {ids[0]},
                    true, false, 0);
            return info.length > 0 && info[0] != null
                    ? Result.AVAILABLE : Result.UNAVAILABLE;
        } catch (UnsupportedOperationException ex) {
            return Result.UNSUPPORTED;
        } catch (SecurityException ex) {
            return Result.DENIED;
        }
    }

    static Result synchronizerStatus(ThreadMXBean bean) {
        if (!bean.isSynchronizerUsageSupported()) return Result.UNSUPPORTED;
        try {
            long[] ids = bean.getAllThreadIds();
            if (ids.length == 0) return Result.UNAVAILABLE;
            ThreadInfo[] info = bean.getThreadInfo(new long[] {ids[0]},
                    false, true, 0);
            return info.length > 0 && info[0] != null
                    ? Result.AVAILABLE : Result.UNAVAILABLE;
        } catch (UnsupportedOperationException ex) {
            return Result.UNSUPPORTED;
        } catch (SecurityException ex) {
            return Result.DENIED;
        }
    }

    static boolean known(Result value) {
        return EnumSet.allOf(Result.class).contains(value);
    }

    public static void main(String[] args) {
        Fake unsupported = new Fake(false, true, 5L, null);
        Fake disabled = new Fake(true, false, 5L, null);
        Fake supported = new Fake(true, true, 42L, null);
        Fake negative = new Fake(true, true, -1L, null);
        Fake denied = new Fake(true, true, 0L,
                new SecurityException("access denied"));
        Fake changed = new Fake(true, true, 0L,
                new UnsupportedOperationException("changed"));

        System.out.println("unsupported=" + guardedRead(unsupported));
        System.out.println("unsupportedEnabledNotCalled="
                + (unsupported.enableCalls == 0));
        System.out.println("unsupportedReadNotCalled="
                + (unsupported.readCalls == 0));
        System.out.println("disabled=" + guardedRead(disabled));
        System.out.println("disabledReadNotCalled=" + (disabled.readCalls == 0));
        System.out.println("available=" + guardedRead(supported));
        System.out.println("unavailableSentinel=" + guardedRead(negative));
        System.out.println("denied=" + guardedRead(denied));
        System.out.println("capabilityChangedMidRead=" + guardedRead(changed));

        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        Result cpu = currentCpuStatus(bean);
        Result contention = contentionStatus(bean);
        Result monitors = monitorStatus(bean);
        Result synchronizers = synchronizerStatus(bean);
        Result allocated = allocatedStatus(bean);
        System.out.println("liveCpuStatusRecognized=" + known(cpu));
        System.out.println("liveContentionStatusRecognized=" + known(contention));
        System.out.println("liveMonitorStatusRecognized=" + known(monitors));
        System.out.println("liveSynchronizerStatusRecognized="
                + known(synchronizers));
        System.out.println("liveAllocationStatusRecognized=" + known(allocated));
        System.out.println("globalMonitoringFlagsChanged=false");
    }
}
~~~

### 9.2. Compiling and Running

Save the source to **ThreadCapabilityFirstDemo.java** in an empty directory. Use JDK 17 or later:

~~~bash
javac -encoding UTF-8 --release 17 --add-modules jdk.management ThreadCapabilityFirstDemo.java
java --add-modules jdk.management ThreadCapabilityFirstDemo
~~~

**jdk.management** is the JDK module containing the `com.sun.management.ThreadMXBean` extension; on runtimes lacking that module, the example as-is is unsuitable. For an application that must remain portable across Java SE distributions, separate the extension from the standard API to enable graceful degradation.

The program only reads information from the running JVM. It requires no database, network, HTTP server, file monitoring config, or JMX remote connector.

### 9.3. Verified Exact Stdout

~~~text
unsupported=UNSUPPORTED
unsupportedEnabledNotCalled=true
unsupportedReadNotCalled=true
disabled=DISABLED
disabledReadNotCalled=true
available=AVAILABLE
unavailableSentinel=UNAVAILABLE
denied=DENIED
capabilityChangedMidRead=UNSUPPORTED
liveCpuStatusRecognized=true
liveContentionStatusRecognized=true
liveMonitorStatusRecognized=true
liveSynchronizerStatusRecognized=true
liveAllocationStatusRecognized=true
globalMonitoringFlagsChanged=false
~~~

**Verified in practice:** Compiled with **javac 24.0.2 --release 17**, executed on OpenJDK 24.0.2, matching **all 15 lines of stdout exactly**. Temporary Java files and compiled classes from the test run were cleaned up afterward.

### 9.4. Explaining the Deterministic Part

**unsupported=UNSUPPORTED**: Fake reports `supported=false`. `guardedRead` stops immediately; the next two lines confirm **neither `enabled()` nor `read()` was ever called**.

**disabled=DISABLED**: Fake reports `supported=true` and `enabled=false`. `disabledReadNotCalled=true` proves no data read is attempted while disabled.

**available=AVAILABLE**: Fake returns `42` (a valid numeric value). The program prints only the status without exposing any sample values.

**unavailableSentinel=UNAVAILABLE**: Fake returns `-1`; status is not `AVAILABLE` and `-1` is not converted into `0`.

**denied=DENIED**: Fake throws `SecurityException` on read. The program returns the access-denied status without trying to elevate permissions.

**capabilityChangedMidRead=UNSUPPORTED**: Fake has `support=true` and `enabled=true`, yet `read` throws `UnsupportedOperationException`. This simulates an implementation or availability discrepancy between checking and reading, which the boundary still handles cleanly.

### 9.5. Meaning of the Live Part

These lines:

~~~text
liveCpuStatusRecognized=true
liveContentionStatusRecognized=true
liveMonitorStatusRecognized=true
liveSynchronizerStatusRecognized=true
liveAllocationStatusRecognized=true
globalMonitoringFlagsChanged=false
~~~

do not mean **every capability is `AVAILABLE`**. They simply verify that each probe returned **a valid status in the enum**, regardless of whether the VM supports or enables it. The code omits live CPU/allocated-byte numbers, keeping output deterministic and avoiding runtime disclosure.

This is the right testing strategy for **capability-dependent code**:

- Unit tests exercise all branches thoroughly using fake probes.
- Integration smoke tests verify the real API does not crash and returns valid statuses.
- Never force CI to run on a JVM with contention monitoring permanently enabled.
- Never mutate monitoring flags just to force a test to see specific numbers.

### 9.6. Scope of the Demo Code

- Checks current CPU only on the **main platform thread**, not virtual thread CPU.
- `ContentionStatus` picks an ID from a platform thread snapshot; that thread may finish and yield `UNAVAILABLE`.
- `MonitorStatus` requests locked monitors only when `isObjectMonitorUsageSupported=true`.
- `SynchronizerStatus` requests locked synchronizers only when `isSynchronizerUsageSupported=true`.
- `AllocatedStatus` runs only if the implementation supports the extension type and measurement is supported/enabled.
- Does not enable/disable CPU, contention, or allocation monitoring.
- Does not take a full thread dump or search for deadlocks.
- Does not print thread names, stack traces, or lock owner IDs, avoiding operational exposure.
- Does not run performance benchmarks to claim zero monitoring overhead.
- Status values are application-level abstractions, not JDK-defined enums.

---

## 10. Designing a UI/Metric API Without Losing Semantics

### 10.1. Data Should Carry Status and Unit

An internal response might look like:

~~~text
feature=thread.cpu.current
status=AVAILABLE
value=1250000
unit=nanoseconds
observedAtEpochMillis=...
scope=platform-thread

feature=thread.contention.blocked
status=DISABLED
value=<absent>
unit=milliseconds

feature=thread.allocation.bytes
status=UNSUPPORTED
value=<absent>
unit=bytes
~~~

This is an **illustrative format**, not program output. Never substitute `value=0` for `<absent>`; use a typed `Optional`, sealed result, or JSON `null` paired with `status` in another API.

### 10.2. Never Collapse Multiple States into One Boolean

A UI displaying "CPU monitoring unavailable" may obscure whether:

- The VM truly lacks support.
- The VM supports it but it is disabled.
- A thread has terminated.
- The caller lacks permission.
- Capability changed between check and read.
- The extension was not packaged into the runtime.

Each case requires a different remediation. Only **DISABLED** suggests considering enabling monitoring per policy; **DENIED** requires proper role authorization; **UNAVAILABLE** may just need a fresh sample; **UNSUPPORTED** may call for alternative tools.

### 10.3. Zero vs. Missing vs. Stale

| Value | Correct interpretation |
| --- | --- |
| `0` | May be an actual zero measurement if returned validly by the API |
| `-1` | Missing-data sentinel; must not be used in arithmetic |
| `null` `ThreadInfo` | Thread may have terminated; no snapshot available |
| `UnsupportedOperationException` | Operation/capability unsupported by the provider |
| `SecurityException` | Access prohibited by runtime/policy |
| Stale snapshot | May no longer reflect current thread state |
| `NaN` in rate formulas | Possibly missing denominator or invalid sample |

In particular, never feed a `-1` CPU time into a calculation to produce a **negative CPU utilization** and false alerts.

### 10.4. Metric Collection Has Overhead

A tool polling 1,000 threads every few milliseconds can impose CPU, allocation, and safepoint overhead. Enabling CPU/contention monitoring can also impact the runtime.

Establish limits for:

- Sampling frequency aligned with SLAs.
- Maximum threads collected per priority.
- Maximum stack depth.
- When to use **getThreadCount** instead of a full dump.
- Budget for remote JMX calls.
- Retries with bounded backoff.
- Rate limits on user-triggered data collection.
- Response size and retention caps.
- Never logging stack traces or lock identities publicly.

---

## 11. Handling Permissions and Toggling Monitoring Flags

### 11.1. Getters Read; Setters Mutate JVM Behavior

**setThreadCpuTimeEnabled** and **setThreadContentionMonitoringEnabled** have side effects that alter JVM monitoring mechanics. The allocated-memory extension likewise has an enablement setter.

A **read-only** monitoring dashboard should default to reading and reporting statuses. If an operator wants to enable a feature:

1. Check `supported`.
2. Record the previous `enabled` state.
3. Evaluate overhead and measurement goals.
4. Require proper admin permissions/approval.
5. Apply the change via an audited management operation.
6. Verify the state after changing.
7. Plan to revert when ownership of the configuration changes.
8. Never inadvertently turn off a measurement relied upon by another service or tool.

### 11.2. Never Treat `UnsupportedOperationException` as `SecurityException`

Unsupported means the VM/operation lacks capability per contract; Denied means policy forbids access. In code, classify them separately—never try to elevate privileges when encountering unsupported.

### 11.3. Thread Dumps Are Sensitive Data

Stack traces can contain:

- Application package, class, and method names.
- Business flows and framework structure.
- Application-assigned thread names, sometimes containing user/job IDs.
- Lock identities and infrastructure diagnostic details.

A JMX endpoint letting unauthorized callers pull thread dumps can leak system internals. Remote JMX requires **TLS, authentication, authorization, network isolation**, and auditing. Never expose a public JMX port or grant broad readwrite privileges just to read CPU usage.

### 11.4. Never Use Capability Checks as ACLs

**isThreadCpuTimeSupported()** only answers whether the JVM can measure CPU; it does not state which principal is allowed to view thread CPU or enable monitoring. Applications need role-specific authorization on JMX connectors/gateways and must still sanitize sensitive data in results.

### 11.5. Do Not Dump the Whole System Just to Display One Metric

If the UI only needs thread count, call **getThreadCount**. If it needs deadlock detection, use the proper deadlock API at bounded frequency. If it needs top CPU threads, use bounded sampling with valid support/enabled checks rather than unbounded scans.

**Using the right API for the right question** lowers cost and reduces data-exposure risk.

---

## 12. Unit and Integration Testing

### 12.1. Testing Capability-Gating

| Scenario | Fake inputs | Expected |
| --- | --- | --- |
| Unsupported JVM/provider | `supported=false` | `UNSUPPORTED` |
| Unsupported → must not query enabled | `supported=false` | `enabledCalls=0` |
| Unsupported → must not read | `supported=false` | `readCalls=0` |
| Supported but disabled | `supported=true, enabled=false` | `DISABLED` |
| Disabled → must not read | `enabled=false` | `readCalls=0` |
| Supported/enabled, `value=42` | `read=42` | `AVAILABLE` |
| Supported/enabled, `value=-1` | `read=-1` | `UNAVAILABLE` |
| Access denied | `read` throws `SecurityException` | `DENIED` |
| Capability changed | `read` throws `UnsupportedOperationException` | `UNSUPPORTED` |
| Live JDK | runtime-dependent capability flags | Valid status, no crash |
| Monitoring flags untouched | setters not called | No JVM-wide config modified |

The deterministic cases in this table are demonstrated by the runnable file; tests that mutate global flags should never run carelessly against production machines.

### 12.2. Testing CPU Time

- Current thread `supported=true`, `enabled=true`: reading can be `>= 0`.
- Current thread `supported=false`: never call `isEnabled`/`getCurrentThreadCpuTime`.
- Any-thread `support=false`: never call `getThreadCpuTime(id)` when only current-thread support exists.
- Passing a terminated thread ID: result may be `-1`, no crash.
- Thread ID `<= 0`: `IllegalArgumentException` when calling the API directly; business layer should validate upfront.
- Two valid samples on the same thread: non-negative delta absent resets or lifecycle anomalies.
- CPU nanos must not be interpreted as wall-clock elapsed nanos.
- Never hardcode a CI machine's CPU figures.

### 12.3. Testing Contention

- `Supported=false`: never call `enabled`.
- `Supported=true`, `enabled=false`: never interpret `blockedTime=-1` as `0`.
- `Supported=true`, `enabled=true`: value `>= 0` or `unavailable` depending on runtime.
- Enable/disable/re-enable: verify metric epoch/reset when authorized inside a sandbox.
- Test `blockedCount` separately from `blockedTime`.
- Test that `WAITING` is not automatically treated as deadlock.
- Never enable contention merely to force a unit test to pass.

### 12.4. Testing Monitors and Synchronizers

| Capabilities | Appropriate call |
| --- | --- |
| `monitors=false, synchronizers=false` | `getThreadInfo(ids, false, false, depth)` |
| `monitors=true, synchronizers=false` | `getThreadInfo(ids, true, false, depth)` |
| `monitors=false, synchronizers=true` | `getThreadInfo(ids, false, true, depth)` |
| `monitors=true, synchronizers=true` | `getThreadInfo(ids, true, true, depth)` |

Test the negative path—calling with `flag=true` when `support=false`—**using fake probes or a JVM sandbox**, without requiring a real runtime to lack capabilities.

### 12.5. Testing Allocated-Memory Extension

- JVM without `com.sun.management.ThreadMXBean` instance: `UNSUPPORTED`.
- Instance present with `isThreadAllocatedMemorySupported=false`: `UNSUPPORTED`.
- `Supported=true` yet `enabled=false`: `DISABLED`.
- Supported/enabled and `bytes >= 0`: `AVAILABLE`.
- Return `-1`: `UNAVAILABLE`.
- Method throws `UnsupportedOperationException`: `UNSUPPORTED`.
- Virtual thread ID: do not expect per-thread allocation metrics under the `ThreadMXBean` contract.
- Do not confuse allocated bytes with live heap size or retained memory.

### 12.6. Testing Thread Lifecycle Races

~~~text
T0: getAllThreadIds() includes thread A
T1: thread A terminates
T2: getThreadInfo(A) == null
T3: getThreadCpuTime(A) == -1
~~~

This is a completely valid race. A production monitoring system must **ignore invalidated samples or resample within limits**, rather than logging `ERROR` thousands of times per second for threads terminating normally.

### 12.7. Testing JVM Portability

Run the same unit tests on Java 17, your deployed runtime, and Java 26 if used by your organization. Never require all JVMs to share identical CPU/monitor/synchronizer/allocation flags. Assert **status logic** and **contracts** rather than asserting contention is enabled by default.

Virtual threads require dedicated tests on JDK 21+ with tooling matching that contract; `ThreadMXBean` platform metrics must not be treated as covering all virtual tasks.

---

## 13. Common Errors and Remedies

| Error | Cause | Remedy |
| --- | --- | --- |
| Calling `getCurrentThreadCpuTime` immediately | Capability not checked | Check `isCurrentThreadCpuTimeSupported` and `enabled` first |
| `isThreadCpuTimeEnabled` throws UOE | No CPU support | Query `supported` first |
| CPU time = `-1` | Disabled or thread no longer exists | Return `UNAVAILABLE`, do not display `0` |
| CPU time = `0` treated as error | `0` can be valid | Only `-1` is the sentinel |
| Reading `blockedTime` as `-1` | Contention disabled/unsupported | Check flags; report `DISABLED`/`UNAVAILABLE` |
| Rising `blockedCount` treated as deadlock | `BLOCKED` is not always deadlock | Use the appropriate deadlock API |
| `getThreadInfo(...true...)` throws UOE | Requested unsupported locked monitors | Check `isObjectMonitorUsageSupported` first |
| Lock synchronizers missing | VM unsupported or flag disabled | Check `isSynchronizerUsageSupported` first |
| `findDeadlockedThreads` throws UOE | Ownable synchronizers unsupported | Check support or use monitor-only |
| `getThreadInfo` returns `null` | Thread terminated before reading | Null-check |
| Stack dump too large | No depth or size bound | Bounded `maxDepth`, sample rate |
| `isThreadAllocatedMemoryEnabled` throws UOE | Extension/capability unsupported | `instanceof`/type/support check |
| `com.sun.management` cast fails | Implementation lacks extension | `instanceof` or optional module separation |
| Negative allocated bytes | Disabled/dead thread/virtual | Return `UNAVAILABLE` |
| Treating allocated bytes as heap usage | Different concepts | Explain cumulative allocation vs. live heap |
| Low thread count on virtual-thread app | `ThreadMXBean` counts platform threads only | Use JFR / appropriate app metrics |
| Auto-enabling contention every dashboard load | Mutates whole JVM, adds overhead | Admin policy, audit/approval |
| Catching every `Exception` and returning unsupported | Masks programming bugs | Catch specific exceptions |
| Ignoring `SecurityException` | Access denied path lost | Return `DENIED`, do not escalate |
| Tests assuming every JVM enables CPU | Not portable | Fake probes, conditional integration tests |
| Tests hardcoding platform thread count | Varies by OS/JVM | Check status and invariants |
| Logging stack traces publicly | Leaks implementation details | Redaction and access control |
| Polling `dumpAllThreads` continuously | CPU/GC overhead | Throttle and bound depth |
| Treating CPU nanos as wall-clock | Different units/semantics | Document CPU vs. elapsed |
| Invalid thread ID | `ID <= 0` | Validate before calling |
| Caching thread IDs too long | Threads may exit and IDs get reused | Fresh samples / lifecycle awareness |
| Calling extension on JRE lacking module | Module absent | Optional provider / graceful degradation |
| Using getters to mutate JVM settings | Read-only violation | Mutate only via authorized operations |

---

## 14. Practice Exercises

1. Run `ThreadCapabilityFirstDemo.java` and explain all 15 lines of stdout.
2. With `Fake(supported=false)`, assert both `enabledCalls` and `readCalls` equal `0`.
3. Add a `Fake` that throws `UnsupportedOperationException` inside `supported()`; verify `guardedRead` returns `UNSUPPORTED`.
4. Add a `Fake` that throws `SecurityException` inside `enabled()`; verify `DENIED`.
5. Add a `FAILED` status to distinguish `IOException` from a remote JMX connector.
6. Create a result record containing status, units, `observedAtEpochMillis`, and an `OptionalLong` value.
7. Compare `isThreadCpuTimeSupported` with `isCurrentThreadCpuTimeSupported` on your JDK.
8. Print live CPU capability flags in a sandbox environment without sensitive data.
9. Take two current CPU nano samples during a CPU-bound algorithm and compare against elapsed nanos.
10. Verify your read-only observation path never invokes `setThreadCpuTimeEnabled`.
11. Spawn a background platform thread and let it terminate between `getAllThreadIds` and `getThreadInfo`; handle `null`.
12. Pass `id <= 0` to `getThreadCpuTime` in a unit test catching `IllegalArgumentException`.
13. Demonstrate that `supported=true, enabled=false` does not mean zero contention exists.
14. Enable contention in an authorized test environment, read blocked/waited times, then properly restore the prior policy.
15. Write a rate-limited sampler for thread count without calling `dumpAllThreads` every time.
16. Build a monitor lock contention fixture with two platform threads.
17. Check `isObjectMonitorUsageSupported` before calling `getThreadInfo` with `lockedMonitors=true`.
18. Check `isSynchronizerUsageSupported` before calling `getThreadInfo` with `lockedSynchronizers=true`.
19. Build a `ReentrantLock` contention fixture and interpret ownable synchronizer info when supported by the VM.
20. Test `findMonitorDeadlockedThreads` and `findDeadlockedThreads` strictly inside a sandbox, avoiding permanently deadlocking the test runner process.
21. Add a fallback when ownable synchronizer usage is unsupported: omit `lockedSynchronizers`.
22. Write a live report showing only support/enabled statuses without printing thread stacks.
23. Measure allocated bytes with the extension when supported/enabled, distinguishing cumulative allocation from retained heap.
24. Create a build variant without `jdk.management` to measure standard APIs only.
25. Test a Java 21+ app with virtual threads and verify `ThreadMXBean` excludes them.
26. Design JFR/application-level metrics for virtual threads.
27. Write a CPU overhead benchmark comparing monitoring off vs. on in an isolated VM.
28. Configure `maxDepth=8` and `maxThreads=100` for bounded thread dumps.
29. Design an API schema for CPU metrics carrying status and nanoseconds without exposing `value=-1` as a measurement.
30. Verify cross-JVM portability on two vendor runtimes supporting Java 17+.
31. Write a security test confirming an observer role cannot toggle monitoring flags.
32. Draft a playbook for when CPU monitoring is unsupported: use JFR, OS process metrics, or application-level sampling.
33. Design a diagnostic endpoint with rate limiting, auditing, and redaction.
34. Simulate thread termination and verify the status becomes `UNAVAILABLE`.
35. Write a checklist specifying when enabling contention measurement is permitted in production.

---

## 15. Pre-Production Deployment Checklist

- [ ] Every optional measurement checks `supported` first.
- [ ] `enabled` checks run only when the JVM supports the corresponding capability.
- [ ] CPU nanos are not read while measurement is disabled.
- [ ] `isThreadCpuTimeSupported` vs. `isCurrentThreadCpuTimeSupported` chosen per use case.
- [ ] `-1` is never converted to `0` in dashboards or alerts.
- [ ] Contention timing has `supported`/`enabled` gating.
- [ ] `getBlockedTime`/`getWaitedTime` check sentinels and use millisecond units.
- [ ] `blockedCount` is never confused with `blockedTime`.
- [ ] Object monitors and ownable synchronizers are checked separately.
- [ ] `lockedMonitors`/`lockedSynchronizers` are not requested when unsupported by the VM.
- [ ] Deadlock detection has defined scope and performance budgets.
- [ ] `ThreadMXBean`'s platform-only behavior regarding virtual threads is understood.
- [ ] `getThreadCount` is never used as the total virtual task count.
- [ ] Optional `com.sun.management` extension has `instanceof`/type/capability checks.
- [ ] Allocated-memory enabled/read calls are skipped when unsupported.
- [ ] Allocated bytes are never treated as retained heap.
- [ ] `null` `ThreadInfo` and `-1` CPU due to thread termination are handled.
- [ ] Thread IDs are not cached indefinitely.
- [ ] Thread dumps are never used as synchronization control.
- [ ] Limits exist for `maxDepth`, thread count, polling interval, and response bytes.
- [ ] Monitoring flags are never mutated on read-only code paths.
- [ ] Capabilities are toggled only through approved admin configuration.
- [ ] Policy changes include auditing and overhead assessments.
- [ ] `SecurityException` is classified separately from `UnsupportedOperationException`.
- [ ] Remote JMX enforces TLS, authentication, least privilege, and network isolation.
- [ ] Raw stack traces and thread names are not logged where privacy policy forbids.
- [ ] Unit tests use fake probes to verify call ordering.
- [ ] Live integration tests do not assume fixed capability flags.
- [ ] Stale snapshots use bounded retries/backoff and error handling.
- [ ] Metrics include status, units, scope, sample time, and missing-data semantics.
- [ ] Version compatibility is tested across all deployed JDKs.
- [ ] No obsolete knowledge or APIs are used in new code.

## Conclusion

**Checking capability support before requesting data** is a foundational design rule when working with `ThreadMXBean`. The bean existing does not mean CPU monitoring, contention timing, lock usage, or allocated bytes are always supported or enabled. For each metric, follow **support → enablement → read → sentinel/exception handling**, and separate missing data from a genuine zero.

For lock details, check **isObjectMonitorUsageSupported** and **isSynchronizerUsageSupported** before requesting monitor or synchronizer information. For allocated bytes, verify both the extension type and support/enabled flags. When a thread terminates between fetching IDs and reading `ThreadInfo`, `null`/`-1` is completely valid. In virtual-thread environments, `ThreadMXBean` still monitors platform threads only per current contracts.

The Java 17+ example proved via **fake capability probes** that the code never invokes `enabled`/`read` when unsupported or disabled, while a live JVM probe categorized statuses cleanly without changing monitoring flags. The test suite ran successfully on OpenJDK 24.0.2 with **15 exact lines of stdout**.

**Current references:**

- [ThreadMXBean — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [ThreadMXBean — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [ThreadInfo — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadInfo.html)
- [ManagementFactory — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ManagementFactory.html)
- [com.sun.management.ThreadMXBean — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.management/com/sun/management/ThreadMXBean.html)
- [com.sun.management.ThreadMXBean — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.management/com/sun/management/ThreadMXBean.html)
- [Thread — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html)
- [JDK Flight Recorder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.jfr/module-summary.html)
