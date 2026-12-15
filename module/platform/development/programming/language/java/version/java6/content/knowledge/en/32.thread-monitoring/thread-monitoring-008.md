# `ThreadMXBean` Limitations for Modern JDK Thread Types

## 1. Why Must You Distinguish Thread Types Before Reading `ThreadMXBean`?

Since Java 21, applications can run both **platform threads** and **virtual threads** using the standard `java.lang.Thread` API. A service using virtual threads can execute thousands of concurrent blocking I/O tasks while needing only a finite pool of platform threads to carry them. If a dashboard simply reads `ThreadMXBean.getThreadCount()` and labels it "total Java threads", operators will see numbers **that do not reflect the actual volume of virtual threads**.

**Foundational conclusion in Java SE 26:** `java.lang.management.ThreadMXBean` **monitors and manages platform threads only**, and does not support monitoring or managing **virtual threads**.

This is not a bug in a specific JVM, nor does it mean virtual threads have not started. It is **the intended design scope stated explicitly in the current API Javadoc**.

This lesson, **"ThreadMXBean Limitations for Modern JDK Thread Types"**, belongs to the **Thread Monitoring** topic. The focus is on understanding what `ThreadMXBean` *cannot* measure, avoiding wrong metric conclusions, and selecting alternative observability paths when applications use virtual threads.

After this lesson, you will be able to:
- Distinguish platform, virtual, and **carrier** threads.
- Identify precisely which `ThreadMXBean` methods exclude virtual threads.
- Know when you will receive `null`, `-1`, or a thread dump omitting virtual tasks.
- Understand why `getThreadCount()` is not the virtual task count, and why `getTotalStartedThreadCount()` is not total started virtual threads.
- Avoid relying on `findDeadlockedThreads()` to prove a program has no deadlocks involving virtual threads.
- Avoid using carrier CPU measurements to directly attribute CPU to a single virtual request.
- Observe virtual threads with **JFR, `jcmd Thread.dump_to_file`, application instrumentation**, and **`VirtualThreadSchedulerMXBean` in JDK 24+**.
- Understand the JDK 24 update on monitor pinning and avoid applying outdated workarounds to modern JDKs.
- Run **three real Java programs**: a Java 17 baseline, a Java 21 test with 64 virtual tasks, and a JDK 24 read-only scheduler MXBean probe.

**Reliability:** Code was compiled and run on OpenJDK 24 with sources matching their exact target versions: `--release 17`, `--release 21`, and `--release 24`. Actual results were **12/12**, **78/78**, and **10/10 assertions PASS**. All experiments ran in isolated test JVMs without remote JMX or Internet connections.

## 2. Three Concepts: Platform, Virtual, and Carrier

### 2.1. Platform Thread

A **platform** `Thread` is typically mapped one-to-one to an OS thread for its entire lifetime. The JVM and OS must allocate stack and OS resources to manage it. Traditional thread pools, background workers, and the `main` thread are typically platform threads.

```java
Thread worker = Thread.ofPlatform()
        .name("platform-worker")
        .start(() -> {
            // Perform short work with a clear lifecycle.
        });
worker.join();
```

This is a **Java 21+ snippet** (using builders and `join()`), not a standalone file. A live platform thread falls within `ThreadMXBean`'s scope as long as the JVM supplies the data at read time.

### 2.2. Virtual Thread

A **virtual** `Thread` is a lightweight thread scheduled by the JVM, not pinned 1:1 to an OS thread. In Java 21+:

```java
Thread worker = Thread.ofVirtual()
        .name("virtual-worker")
        .start(() -> {
            // Execute synchronous blocking-style work.
        });
worker.join();
```

When a virtual thread waits on certain blocking I/O or synchronization operations supporting unmounting, the JVM can **unmount** it from its carrier platform thread. The carrier then serves another virtual thread. Consequently:
- `Thread.currentThread().isVirtual()` returns `true` inside a virtual thread.
- `Thread.currentThread().threadId()` is still a positive Java thread ID.
- A virtual thread still has thread state, stack, exceptions, interruption, and thread-local semantics.
- Yet `ThreadMXBean` **does not observe** the virtual thread as a platform thread.

Never call virtual threads "just futures" or "not real Java Threads": they are genuine instances of `Thread`.

### 2.3. Carrier Platform Thread

A carrier is a **platform thread** carrying and executing a virtual thread at a given moment. One carrier can serve many virtual threads over time.

```text
                     JVM scheduler
                          |
       +------------------+------------------+
       |                  |                  |
       v                  v                  v
 virtual A            virtual B          virtual C
  blocked              runnable           unmounted
       |                  |                  |
       +------------------+------------------+
                          |
                        mount
                          |
                  carrier platform P
                          |
                    OS/kernel thread
```

Carrier platform P may be counted in `getThreadCount` and have CPU time reported by the JVM/OS. However:
- A carrier **is not equivalent** to one virtual request.
- The carrier's CPU time can include many different virtual tasks over time, plus scheduling/runtime work.
- You cannot assign all of the carrier's CPU time to virtual thread A merely because A ran on it at some point.
- `getThreadInfo(P.id)` is not a complete record of every virtual thread that ever ran on P.

## 3. Exact Limitation Matrix per Java SE 26

| `ThreadMXBean` method | Platform thread | Virtual thread |
| --- | --- | --- |
| `getThreadCount()` | Counts live platform threads | **Not counted** |
| `getPeakThreadCount()` | Peak platform count | **Not counted** |
| `getTotalStartedThreadCount()` | Total started platform threads | **Not counted** |
| `getDaemonThreadCount()` | Live daemon platform threads | **Not counted** |
| `getAllThreadIds()` | Contains live platform thread IDs | **Excludes** virtual IDs |
| `getThreadInfo(id)` | May return `ThreadInfo` | **`null`** |
| `getThreadInfo(ids, depth)` | Corresponding slot may have data | **`null` slot** |
| `dumpAllThreads(...)` | Dumps platform threads | **Excludes** virtual threads |
| `getThreadCpuTime(id)` | May return nanoseconds | **`-1`** if feature is supported and enabled |
| `getThreadUserTime(id)` | May return nanoseconds | **`-1`** |
| `getCurrentThreadCpuTime()` called from current thread | May return nanoseconds | **`-1`** when current is virtual and feature supported |
| `getCurrentThreadUserTime()` called from current thread | May return nanoseconds | **`-1`** inside virtual |
| `findMonitorDeadlockedThreads()` | Object monitor cycles on platform threads | Does not find virtual cycles |
| `findDeadlockedThreads()` | Platform-thread cycles on monitors/ownable synchronizers | Does not find virtual cycles |
| `isThreadCpuTimeSupported()` | Checks **platform** CPU measurement capability | Not a feature flag for virtual CPU |
| `isThreadContentionMonitoringSupported()` | Checks platform contention capability | Does not imply virtual support |

**Critical rule:** An API not supporting virtual threads does not mean the virtual thread has failed, died, or "used 0 CPU". Missing numbers must be marked **unsupported/not observed**, never coerced to zero.

## 4. Which JDK Version Applies to What?

| Version | Related API/mechanism | When learning/implementing |
| --- | --- | --- |
| Java 17 | `ThreadMXBean`, `ThreadInfo`, `ManagementFactory` | Useful as a platform-monitoring baseline |
| Java 21 | Stable `Thread.ofVirtual`, `Thread.isVirtual()`, virtual-thread-per-task executor | Direct comparison between platform vs. virtual |
| JDK 24 | `jdk.management.VirtualThreadSchedulerMXBean`; `JEP 491` removes most pinning in `synchronized` | Observe scheduler and avoid outdated workarounds |
| Java SE/JDK 26 | Current Javadoc and CLI/JFR describing full scope | Authoritative reference for this lesson |

**Build notes:**
- `javac --release 17` **does not** support `Thread.ofVirtual()`.
- `javac --release 21` **does not** support `jdk.management.VirtualThreadSchedulerMXBean`, added in 24.
- Separate code by target version as in the three practical files below.
- Do not mistake `java6` in the module path name for a Java 6 runtime target: this lesson teaches modern Java knowledge per the Special Note and runnable requirements.

### 4.1. Labeling Metrics by Thread Kind

If you define a metric:
```text
jvm_threads_live = ThreadMXBean.getThreadCount()
```

That name can mislead in a system with virtual threads. Use clearer names, such as:
```text
jvm_platform_threads_live
jvm_platform_threads_peak
jvm_platform_threads_started_total
app_virtual_tasks_active
app_virtual_tasks_started_total
```

These are **illustrative application-designed metric names**, not standard built-in Java metrics. `app_virtual_tasks_active` requires explicit task-lifecycle instrumentation rather than reading `ThreadMXBean` directly.

## 5. Why `getThreadCount` and `TotalStarted` Do Not Count Virtual Threads

`getThreadCount()` counts live **platform** threads. An application may simultaneously have:
- 20 platform worker/carrier threads.
- 25,000 virtual threads waiting on HTTP/databases.
- 100 application queues.

In that case, `getThreadCount` returning a small number compared to 25,000 virtual tasks **is not a contradiction**. It measures a different entity.

Similarly, `getTotalStartedThreadCount` accumulates started platform threads without counting each created/started virtual thread. Starting 1,000 virtual threads may prompt the scheduler to spin up a few extra carrier threads, causing total started platform threads to rise **slightly**; never treat that delta as the number of virtual threads.

### 5.1. Other Sources of Discrepancy Beyond Thread Type

- `getAllThreadIds()` takes a snapshot at `t1`.
- `getThreadCount()` takes a snapshot at `t2`.
- Threads may start or finish between `t1` and `t2`.
- `getPeakThreadCount()` may be reset by another consumer via `resetPeakThreadCount()`.
- `getDaemonThreadCount()` is only a subset of platform threads.
- `Thread.threadId()` is unique only **during the thread's lifetime**; after termination the ID may be reused.

Do not force readings taken at different times to match strictly. And never use thread IDs as long-term business keys.

### 5.2. Measurements You Must Not Make

Do not write:

```java
int estimatedVirtualThreadCount = bean.getThreadCount();
```

This is an **anti-pattern** (illustrative bad code). The variable name mentions virtual, yet the value is the platform count.

Also avoid:

```java
long newVirtualTasks =
        bean.getTotalStartedThreadCount() - beforePlatformStarted;
```

This formula only measures **platform thread starts** over the interval, not virtual task counts. Instrument your application's virtual task lifecycle instead.

## 6. `getAllThreadIds` Does Not Return Virtual Thread IDs

A virtual thread has a valid Java ID:

```java
Thread v = Thread.ofVirtual().unstarted(() -> {
    // Task body.
});
long id = v.threadId();
```

This is a Java 21+ snippet. While `v` is alive:
- `v.threadId()` is positive and distinct.
- `ThreadMXBean.getAllThreadIds()` still omits `id`.
- This is standard behavior, not a JVM bug.

Calling `getAllThreadIds()` and iterating `getThreadInfo` yields only your **platform thread inventory**. It is not a list of every `Thread` instance owned by the application.

### 6.1. Reading Arrays with Proper Alignment

```java
long[] ids = {platformId, virtualId, missingId};
ThreadInfo[] infos = bean.getThreadInfo(ids, 0);
```

Here `platformId` is a live platform thread, `virtualId` is a live virtual thread, and `missingId` is a nonexistent positive ID. Then:
- `infos.length == ids.length`.
- `infos[0]` may be non-null.
- `infos[1] == null`.
- `infos[2] == null`.
- Never filter out `null` elements and continue indexing by the original positions.

If you do not know which thread type an ID represents, a raw `getThreadInfo(id) == null` **is insufficient** to conclude it is virtual; the thread might also be dead or nonexistent. You need application-level identity/lifecycle tracking to classify it.

### 6.2. Other Java APIs Share This Limit

`Thread.getAllStackTraces()` on modern JDKs returns stack traces of live platform threads and **does not provide an inventory of virtual threads**. The lesson's test code directly verifies one live platform thread and 65 live virtual threads: the platform thread appears in the map, while the virtual threads do not.

Never treat `Thread.getAllStackTraces` as a "workaround" to make `ThreadMXBean` virtual-thread-aware.

## 7. `getThreadInfo` Returns `null` for Virtual Threads, Even While Alive

`ThreadInfo` is a **snapshot** of a platform thread and whatever lock/stack details the JVM can gather. The `getThreadInfo` overloads do not convert virtual threads into `ThreadInfo`.

Cases returning `null`:
1. Nonexistent ID.
2. Terminated thread.
3. ID belonging to a virtual thread (even while alive).

These are three distinct situations that can all produce raw `null`.

### 7.1. No Stack in the Single-Argument Overload

```java
ThreadInfo tiny = bean.getThreadInfo(platformId);
```

This overload is equivalent to `getThreadInfo(platformId, 0)`, so `tiny`'s stack trace is empty even for a platform thread.

To obtain a stack:
```java
ThreadInfo shortStack = bean.getThreadInfo(platformId, 5);
```

`maxDepth` caps frame count and reduces overhead. If the result is `null`, do not cast or invoke getters. Negative depth throws `IllegalArgumentException`; non-positive IDs are also invalid.

### 7.2. `ThreadInfo` Is Not a Thread-Control Object

A `ThreadInfo` may carry:
- `getThreadId()`, `getThreadName()`, and `getThreadState()`.
- Bounded `getStackTrace()`.
- `getLockInfo()`, `getLockOwnerId()`, and `getLockOwnerName()`.
- `getLockedMonitors()`/`getLockedSynchronizers()` if requested and supported.
- `getBlockedTime()`/`getWaitedTime()` when contention timing is enabled.

It **is not a handle** for calling `interrupt`, `stop`, or changing priority. A snapshot can be stale immediately upon retrieval; use it strictly for diagnostics.

### 7.3. Raw JMX Has the Same Limit

The platform `MBeanServer` registers the Threading MXBean under:

```text
java.lang:type=Threading
```

Through `MBeanServer.invoke(...)`, `ThreadInfo` is represented as Open Data `CompositeData` when available. For a virtual ID, however, raw invocation still returns **`null`**. A remote JMX client cannot "bypass" this limit simply by calling `MBeanServer` instead of the typed Java interface.

## 8. `dumpAllThreads` Does Not Dump Virtual Threads

`ThreadMXBean.dumpAllThreads(...)` returns snapshots of live platform threads. On modern Java, every overload—including the `maxDepth` overload—**excludes virtual threads**.

```java
ThreadInfo[] platformOnly = bean.dumpAllThreads(
        false, false, 4);
```

This snippet requires `bean`. The two boolean parameters specify whether to collect locked monitors and ownable synchronizers; `4` bounds stack depth. `false, false` is useful when you want a bounded snapshot without paying for lock details.

**Never write a dashboard claiming:** "dumped all threads, saw no virtual tasks ⇒ all virtual tasks finished". That inference is wrong because the data source does not support that thread type.

### 8.1. Why Bound Cost?

- Stack traces can contain many frames.
- Collecting owned locks can incur substantial overhead.
- The number of platform threads may be large.
- Thread dumps can expose class names, file paths, task names, and lock objects.
- A public HTTP health endpoint must never take a full dump on every request.

For continuous monitoring: collect cheap count gauges first, and take bounded dumps only on authenticated, rate-limited triggers.

## 9. CPU Time Is Meaningless Per Virtual Thread in `ThreadMXBean`

`ThreadMXBean.getThreadCpuTime(id)` measures cumulative CPU time of **the platform thread** with that ID when supported by the JVM and enabled. Units are **nanoseconds**, with nanosecond precision but **no nanosecond accuracy guarantee**.

For virtual threads:
- `getThreadCpuTime(virtualId)` returns `-1`.
- `getThreadUserTime(virtualId)` returns `-1`.
- Calling `getCurrentThreadCpuTime()` **from inside a virtual thread** also returns `-1` when the feature is supported.
- Calling `getCurrentThreadUserTime()` from a virtual thread also returns `-1`.

For a live platform thread with measurement enabled, CPU time is typically non-negative. When the JVM **lacks support** for the capability, the method may throw `UnsupportedOperationException` rather than returning the sentinel.

### 9.1. Check Capability First

```java
boolean anyPlatformCpu =
        bean.isThreadCpuTimeSupported();

boolean currentPlatformCpu =
        bean.isCurrentThreadCpuTimeSupported();

if (anyPlatformCpu && bean.isThreadCpuTimeEnabled()) {
    long cpuNanos = bean.getThreadCpuTime(platformId);
    if (cpuNanos >= 0) {
        // Valid observation of this platform thread.
    }
}
```

This snippet requires `bean` and `platformId`. On a production JVM, **do not toggle `setThreadCpuTimeEnabled` per request**; it is a shared measurement setting with overhead.

### 9.2. Never Convert `-1` into `0`

`-1` means unmeasurable, unsupported, disabled, or not applicable. `0` can be a genuinely valid measurement. In telemetry, distinguish:
- `cpu_nanos_valid` vs. missing metric.
- `thread_kind=platform`.
- `capability_supported`.
- `cpu_measurement_enabled`.

Never emit `"virtual_cpu_nanos=0"` just because `ThreadMXBean` returned `-1`.

### 9.3. Carrier CPU Is Not Virtual CPU

Suppose carrier P has executed 100 different virtual requests. `getThreadCpuTime(P.id)` is the CPU consumed by **platform thread P**, not the CPU of one specific request or the CPU consumed by virtual thread A.

Taking a carrier CPU reading and attributing it to request ID virtual A causes severe attribution errors. If you need CPU profiling for virtual workloads:
- Use JFR or a profiler supporting stacks, callsites, and virtual threads on your target JDK.
- Measure latency and request boundaries inside the application.
- Use `OperatingSystemMXBean` or process CPU counters for whole-process CPU.
- Never assume `ThreadMXBean` supplies per-virtual-thread CPU accounting.

## 10. Contention Timing and Lock Information Are Also Platform-Only

`ThreadMXBean.isThreadContentionMonitoringSupported()` refers solely to contention measurement capability for **platform threads**. When enabled, `ThreadInfo.getBlockedTime()` and `getWaitedTime()` return **milliseconds**, not nanoseconds.

Keep units distinct:
- CPU time: nanoseconds.
- Blocked/waited time: milliseconds (may be `-1` if disabled).
- Wall-clock request latency: measured by application instrumentation.
- Scheduler queued/mounted estimates: not durations.
- Active application virtual tasks: a separate counter, not `ThreadMXBean`.

Never add quantities with mismatched units. A virtual thread waiting on `ReentrantLock` will not appear in `ThreadInfo` because of it.

### 10.1. Necessary Capability Guards

Flags:
- `isObjectMonitorUsageSupported()`.
- `isSynchronizerUsageSupported()`.
- `isThreadContentionMonitoringSupported()`.
- `isThreadCpuTimeSupported()`.
- `isCurrentThreadCpuTimeSupported()`.

Never assume every VM supports every lock/time mode. Requesting monitor/synchronizer details when unsupported can throw `UnsupportedOperationException`. Enable/disable toggles alter JVM-wide observation behavior; change them intentionally via operational configuration, never per HTTP request.

## 11. Deadlock Detection: A Major Blind Spot with Virtual Threads

Two methods:
- `findMonitorDeadlockedThreads()`: finds cycles of **platform** threads waiting on object monitors (`synchronized`).
- `findDeadlockedThreads()`: if the VM supports ownable synchronizers, finds cycles of **platform** threads waiting on monitors or ownable synchronizers such as `ReentrantLock`.

Both are scoped strictly to **platform threads**. Hence `findDeadlockedThreads() == null` **does not prove** an application using virtual threads has no deadlocks.

### 11.1. Virtual-Thread Lock Cycle Example

```text
virtual A:
  owns ReentrantLock L1
  waits for ReentrantLock L2

virtual B:
  owns ReentrantLock L2
  waits for ReentrantLock L1

=> real waiting cycle exists
=> ThreadMXBean.findDeadlockedThreads does NOT list A or B
```

In the Java 21 practical program, we construct **this exact cycle** using `lockInterruptibly()`. While both virtual threads are in `WAITING`, both `getThreadInfo(A.id)` and `getThreadInfo(B.id)` return `null`; `findDeadlockedThreads()` and `findMonitorDeadlockedThreads()` exclude both IDs. After verification, the program interrupts both threads to release the locks.

**This is a local test fixture with cleanup. Never create a similar deadlock in production or using uninterruptible `synchronized` blocks.**

### 11.2. Do Not Confuse Deadlock with Starvation

Beyond deadlocks on object monitors or ownable synchronizers, an application can hang due to:
- Scheduler/task starvation.
- Waiting on a `Future`/`CompletionStage` that makes no progress.
- Exhausted connection pools or queue capacity.
- Remote I/O lacking timeouts.
- Unreleased `Semaphore` permits.
- Virtual threads pinned by native/foreign calls.
- Circular waits across services.
- CPU-bound work starving task execution.

`findDeadlockedThreads` is not meant to catch all of the above. Instrument operations, timeouts, and traces.

## 12. JDK 24 Update: Do Not Apply Old Pinning Workarounds Mechanically

Previously, some virtual-thread guides advised replacing every `synchronized` block with `ReentrantLock` because monitors could cause carrier pinning. **Starting in JDK 24, JEP 491 ("Synchronize Virtual Threads without Pinning") improves this**, allowing a virtual thread blocked inside `synchronized` to yield its carrier in many situations.

On current **JDK 26**:
- Do not claim every `synchronized` block pins virtual threads.
- `synchronized` retains valid synchronization semantics and has not become deprecated.
- Pinning can still happen in cases involving **native methods** or **foreign functions**, per current Virtual Threads docs.
- Use the JFR `jdk.VirtualThreadPinned` event and profile on **your exact deployment JDK** rather than rewriting all locks based on outdated advice.

**Separate two questions:**
1. "Does it pin a carrier?" — depends on JDK implementation and blocking form.
2. "Does `ThreadMXBean` see that virtual thread?" — Java SE 26 answers **no**, even after the pinning improvements.

JDK 24 resolves most `synchronized` pinning, yet **does not turn `ThreadMXBean` into a virtual-thread monitor**.

## 13. Which Tools Should Observe Virtual Threads?

### 13.1. Application Instrumentation: Know the Exact Tasks You Own

If you need to know how many virtual tasks are processing business work:
- Increment an `AtomicInteger` when a task starts.
- Decrement it in `finally` when the task finishes or cancels.
- Track total started tasks with a second counter.
- Pair with queue depth, latency histograms, error rates, timeouts, and downstream saturation.
- Ensure instrumentation covers every entry path of the tasks you want to measure.

Java 21+ snippet:

```java
AtomicInteger active = new AtomicInteger();
LongAdder started = new LongAdder();

try (ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> {
        started.increment();
        active.incrementAndGet();
        try {
            // Work with timeouts and normal cancellation.
        } finally {
            active.decrementAndGet();
        }
    }).get();
}
```

This is a **snippet** requiring `java.util.concurrent.*`, `AtomicInteger`, and `LongAdder`; not a standalone file. `active` counts virtual tasks **managed by this instrumentation**, not every virtual thread created by other libraries in the JVM. `get()` merely makes the snippet finish deterministically; production rarely blocks immediately after each submit.

**Practical application:** In our fixture, **64 virtual tasks** stay alive and raise the gauge to 64 while `getAllThreadIds` includes none of their IDs. This is the right design: separate "virtual task gauge" from "platform thread count".

### 13.2. `jcmd Thread.dump_to_file`: Both Platform and Virtual

Per Oracle JDK 26, current command:

```bash
jcmd <pid> Thread.dump_to_file -format=json thread-dump.json
```

`<pid>` is a placeholder for the **PID of a JVM you are authorized to diagnose**—never copy angle brackets literally into real commands. The command requires attach permissions and can produce large files containing sensitive information.

Properties:
- Includes information on both platform and virtual threads.
- Supports `-format=json` or `-format=plain` per the current `jcmd` man page.
- **Not a globally consistent atomic snapshot** of the entire JVM; the dump does not pause the VM and records per-thread timestamps.
- Contains lock-related data, yet **does not perform deadlock detection**.
- Lacks full JNI/heap/object-address stats seen in some traditional dumps.
- Restrict diagnostic files to authorized personnel with proper retention and redaction.

**Distinction:** `jcmd <pid> Thread.print` displays platform threads and **mounted virtual threads**. It does not list unmounted virtual threads. When investigating thousands of virtual tasks waiting on I/O, `Thread.dump_to_file` is usually more appropriate.

### 13.3. JDK Flight Recorder (JFR)

JFR is an important tool for modern Java applications, providing virtual-thread-related events:

| Event | Purpose | Notes |
| --- | --- | --- |
| `jdk.VirtualThreadStart` | Virtual thread started | Disabled by default; enable intentionally |
| `jdk.VirtualThreadEnd` | Virtual thread ended | Disabled by default |
| `jdk.VirtualThreadPinned` | Pinning exceeding threshold | On JDK 26 has a default threshold (check recording settings) |
| `jdk.VirtualThreadSubmitFailed` | Scheduling/unparking failure | Per JDK guide, enabled by default |
| `jdk.SocketRead`, `jdk.ThreadSleep` | Operations that may run on virtual threads | Depends on config and event thresholds |

Operational example (JDK supporting JFR):

```bash
java -XX:StartFlightRecording:dumponexit=true,filename=application.jfr YourMainClass
jfr print --events jdk.VirtualThreadPinned application.jfr
```

These are **illustrative commands**—replace `YourMainClass` with your real application and use appropriate permissions. To count starts/ends, enable those events in recording settings; do not assume default event coverage is exhaustive. On JDK 24+, monitor pinning behavior improved, so analyze events on the actual target runtime.

### 13.4. `VirtualThreadSchedulerMXBean` from JDK 24

`jdk.management.VirtualThreadSchedulerMXBean` belongs to the `jdk.management` module, available since **JDK 24**, with `ObjectName`:

```text
jdk.management:type=VirtualThreadScheduler
```

It provides:

| Method | Meaning | Limitations |
| --- | --- | --- |
| `getParallelism()` | Scheduler target parallelism | Not virtual thread count |
| `getPoolSize()` | Number of created, non-terminated platform scheduler workers | May be `-1` if unknown |
| `getMountedVirtualThreadCount()` | Estimate of mounted virtual threads | May be `-1`; estimate may be high |
| `getQueuedVirtualThreadCount()` | Estimate of virtual tasks queued to start/resume | May be `-1`; does not measure all live VTs |
| `setParallelism(int)` | Changes target parallelism | **Write operation mutating scheduler**; do not use for observation |

**Key point:** `getPoolSize()` is the **platform worker thread count**, not the virtual thread count. Nor is `mounted + queued` the "total live virtual threads", because virtual threads blocked/unmounted on I/O or synchronization may fall outside both states. Estimates are not an exact census.

For monitoring only, use getters and **never call `setParallelism`**. The Java 24 program below verifies the scheduler MXBean and raw JMX attributes in the JVM without altering the scheduler.

## 14. Designing a Monitoring Dashboard That Does Not Misread Thread Types

A reliable dashboard separates sources and meanings:

| Suggested metric | Source | Meaning | Do NOT infer |
| --- | --- | --- | --- |
| `jvm_platform_threads_live` | `ThreadMXBean.getThreadCount()` | Live platform threads | Not total virtual tasks |
| `jvm_platform_threads_started_total` | `getTotalStartedThreadCount()` | Platform thread starts since JVM start | Not virtual starts |
| `jvm_platform_threads_peak` | `getPeakThreadCount()` | Peak platform count | Not VT peak |
| `app_virtual_tasks_active` | App `AtomicInteger` | App-instrumented tasks running/waiting | Not all VTs outside scope |
| `app_virtual_tasks_started_total` | App counter | App-managed task starts | Not VM-wide |
| `virtual_scheduler_mounted_est` | SchedulerMXBean (24+) | Estimated mounted VTs | Not total live VTs |
| `virtual_scheduler_queued_est` | SchedulerMXBean (24+) | Estimated tasks queued to schedule | Not app queue depth |
| `process_cpu_usage` | OS/process metrics | Whole-process CPU | Not per-virtual-thread CPU |
| `http_request_duration` | HTTP instrumentation | Request latency | Not inferred from thread CPU |
| `executor_queue_depth` | Executor/queue metrics | Work backlog | Not inferred from peak threads |

### 14.1. Alert on Real Symptoms

Examples:
- `app_virtual_tasks_active` rises + downstream wait rises → suspect I/O or resource bottleneck.
- `jvm_platform_threads_live` rises steadily + unbounded thread pool → suspect platform thread leak.
- `virtual_scheduler_queued_est` rises steadily + throughput drops → suspect scheduling pressure, CPU saturation, or pinning/native delay; verify further.
- Carrier `getThreadCpuTime` rises → platform uses CPU; use JFR/profiler to find callsites/virtual workloads, **do not instantly blame one virtual user**.
- No deadlock in `ThreadMXBean` yet requests hang → use dumps/JFR/traces to spot virtual wait cycles.

Alert thresholds must be calibrated to load, core count, JVM version, and service objectives. Never hardcode "if `ThreadMXBean` count is low, the server is healthy".

### 14.2. Version Labels Matter

If one dashboard aggregates services on Java 17, Java 21, and Java 26, remember:
- Java 17 has no stable virtual-thread API.
- Java 21 has virtual threads but no JDK 24 scheduler MXBean.
- Java 24+ scheduler metrics may appear.
- Pinning rules, providers, and JVM diagnostics change across releases.

Attach `runtime_jdk_major` metadata where helpful. If a chart shifts during a JDK upgrade, check observability behavior and config rather than assuming business traffic changed.

## 15. Java 17 Experiment: Still-Valid `ThreadMXBean` Baseline

`PlatformOnly17.java` is a standalone **Java 17** example demonstrating core reads:
- Uses no virtual-thread APIs (absent as stable APIs in Java 17).
- Obtains `ThreadMXBean` from `ManagementFactory`.
- Reads counts, peak, and started totals.
- Reads platform IDs, queries `ThreadInfo` at depth zero, and checks array alignment.
- Captures a dump with depth 2.
- Does not change metric settings, reset peak, or open remote JMX.

### 15.1. Complete `PlatformOnly17.java` File


```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;

public final class PlatformOnly17 {
    private static int passed;
    static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + label);
        System.out.println("PASS " + label);
        passed++;
    }

    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        check("bean-present", bean != null);
        check("thread-count-positive", bean.getThreadCount() > 0);
        check("daemon-count-not-greater-than-total",
                bean.getDaemonThreadCount() <= bean.getThreadCount());
        check("started-count-positive",
                bean.getTotalStartedThreadCount() > 0);
        check("peak-count-at-least-current",
                bean.getPeakThreadCount() >= bean.getThreadCount());
        long[] ids = bean.getAllThreadIds();
        check("thread-ids-present", ids.length > 0);
        ThreadInfo[] infos = bean.getThreadInfo(ids, 0);
        check("batch-length-matches-ids",
                infos.length == ids.length);
        check("at-least-one-live-info",
                Arrays.stream(infos).anyMatch(i -> i != null));
        check("zero-depth-has-no-stack",
                Arrays.stream(infos).allMatch(
                    i -> i == null || i.getStackTrace().length == 0));
        check("bean-has-standard-objectname",
                bean.getObjectName().toString()
                        .equals("java.lang:type=Threading"));
        ThreadInfo[] bounded =
                bean.dumpAllThreads(false, false, 2);
        check("bounded-dump-has-live-threads",
                bounded.length > 0);
        check("dump-respects-max-depth",
                Arrays.stream(bounded).allMatch(
                    i -> i.getStackTrace().length <= 2));
        System.out.println("passed=" + passed);
    }
}
```

### 15.2. Compiling and Running on JDK 17+

```bash
javac --release 17 -encoding UTF-8 PlatformOnly17.java
java PlatformOnly17
```

Stdout verified on OpenJDK 24:

```text
PASS bean-present
PASS thread-count-positive
PASS daemon-count-not-greater-than-total
PASS started-count-positive
PASS peak-count-at-least-current
PASS thread-ids-present
PASS batch-length-matches-ids
PASS at-least-one-live-info
PASS zero-depth-has-no-stack
PASS bean-has-standard-objectname
PASS bounded-dump-has-live-threads
PASS dump-respects-max-depth
passed=12
```

**QA:** `javac --release 17` PASS; OpenJDK 24 execution **12/12 PASS**. Exact live platform thread counts vary by system; the test hardcodes no thread count.

## 16. Java 21 Experiment: Real Boundary with 65 Virtual Threads

`ThreadTypeBoundaryDemo.java` creates:
- **1 live platform thread** `fixture-platform`.
- **1 live virtual thread** `fixture-virtual`.
- **64 more virtual threads**, named `fixture-fleet-0` through `fixture-fleet-63`, tracked with `CountDownLatch` and an application `AtomicInteger`.
- A total of **65 virtual threads** alive simultaneously during observation.

Checks:
1. `trackedVirtualTasks.get() == 64` while none of those 64 IDs appear in `getAllThreadIds()`.
2. `ThreadMXBean.getThreadInfo(virtualId)` returns `null` even while `virtual.isAlive() == true`.
3. `getThreadInfo([platform, virtual, fleet, missing], 0)` returns 4 slots with 3 trailing `null`s.
4. `dumpAllThreads(false, false, 3)` includes the platform worker and excludes virtual workers.
5. `Thread.getAllStackTraces` contains the platform object and excludes virtual workers.
6. `MBeanServer.invoke` returns raw `CompositeData` for platform and `null` for virtual.
7. When CPU capability is supported, `getThreadCpuTime(virtualId)` and `getThreadUserTime(virtualId)` return `-1`.
8. From inside a virtual thread, `getCurrentThreadCpuTime()` and `getCurrentThreadUserTime()` return `-1`.
9. Creates a real wait cycle between two virtual threads with two `ReentrantLock`s; `ThreadMXBean` fails to list either ID.
10. Uses `lockInterruptibly()`, `interrupt()`, and `join()` to clean up the cycle fixture.
11. Restores the CPU measurement flag to its initial value if the test enabled it.
12. After cleanup, all virtual workers stop and `trackedVirtualTasks == 0`.

**Warning:** This is a **test program run in an isolated JVM**. It intentionally creates an interruptible wait cycle (deadlock) to prove `ThreadMXBean`'s visibility boundary. Never run this fixture as a production health check or inside a JVM serving user traffic. The test opens no sockets/remote JMX and touches no private data.

### 16.1. Complete `ThreadTypeBoundaryDemo.java` File


```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.ReentrantLock;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import javax.management.openmbean.CompositeData;

public final class ThreadTypeBoundaryDemo {
    private static int passed;

    static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + name);
        System.out.println("PASS " + name);
        passed++;
    }

    static boolean contains(long[] ids, long target) {
        for (long id : ids) if (id == target) return true;
        return false;
    }

    static boolean await(CountDownLatch latch) {
        try {
            return latch.await(5, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        }
    }

    static void holdUntil(CountDownLatch release) {
        try {
            if (!release.await(5, TimeUnit.SECONDS))
                throw new IllegalStateException("release timeout");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    static void waitUntilWaiting(Thread first, Thread second)
            throws Exception {
        long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(4);
        while (System.nanoTime() < deadline) {
            if (first.getState() == Thread.State.WAITING
                    && second.getState() == Thread.State.WAITING)
                return;
            Thread.sleep(10);
        }
        throw new AssertionError(
                "virtual pair did not reach WAITING");
    }

    static void joinAll(List<Thread> threads) throws Exception {
        for (Thread t : threads) t.join(3_000);
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean mx = ManagementFactory.getThreadMXBean();
        check("threadmxbean-is-present", mx != null);
        check("threadmxbean-platform-name",
                mx.getObjectName().equals(
                        new ObjectName("java.lang:type=Threading")));
        check("caller-is-platform", !Thread.currentThread().isVirtual());
        check("platform-count-positive", mx.getThreadCount() >= 1);
        check("thread-counts-are-bounded",
                mx.getDaemonThreadCount() <= mx.getThreadCount());
        check("peak-at-least-current",
                mx.getPeakThreadCount() >= mx.getThreadCount());
        check("started-count-positive",
                mx.getTotalStartedThreadCount() > 0);
        check("java-management-module-name",
                ThreadMXBean.class.getModule().getName()
                        .equals("java.management"));

        boolean cpuAny = mx.isThreadCpuTimeSupported();
        boolean cpuCurrent = mx.isCurrentThreadCpuTimeSupported();
        boolean originallyEnabled = false;
        boolean changedCpuSetting = false;
        if (cpuAny || cpuCurrent) {
            originallyEnabled = mx.isThreadCpuTimeEnabled();
            if (!originallyEnabled) {
                mx.setThreadCpuTimeEnabled(true);
                changedCpuSetting = true;
            }
        }
        check("cpu-capability-implication",
                !cpuAny || cpuCurrent);

        CountDownLatch gate = new CountDownLatch(1);
        CountDownLatch platformReady = new CountDownLatch(1);
        CountDownLatch virtualReady = new CountDownLatch(1);
        AtomicBoolean inVirtual = new AtomicBoolean(false);
        AtomicLong virtualSelfCpu = new AtomicLong(Long.MIN_VALUE);
        AtomicLong virtualSelfUserCpu = new AtomicLong(Long.MIN_VALUE);

        Thread platform = Thread.ofPlatform()
                .name("fixture-platform")
                .daemon(true)
                .unstarted(() -> {
                    platformReady.countDown();
                    holdUntil(gate);
                });
        Thread virtual = Thread.ofVirtual()
                .name("fixture-virtual")
                .unstarted(() -> {
                    inVirtual.set(Thread.currentThread().isVirtual());
                    if (cpuCurrent) {
                        virtualSelfCpu.set(mx.getCurrentThreadCpuTime());
                        virtualSelfUserCpu.set(
                                mx.getCurrentThreadUserTime());
                    }
                    virtualReady.countDown();
                    holdUntil(gate);
                });
        List<Thread> fleet = new ArrayList<>();
        CountDownLatch fleetReady = new CountDownLatch(64);
        AtomicInteger trackedVirtualTasks = new AtomicInteger();
        for (int i = 0; i < 64; ++i) {
            Thread t = Thread.ofVirtual()
                    .name("fixture-fleet-" + i)
                    .unstarted(() -> {
                        trackedVirtualTasks.incrementAndGet();
                        try {
                            fleetReady.countDown();
                            holdUntil(gate);
                        } finally {
                            trackedVirtualTasks.decrementAndGet();
                        }
                    });
            fleet.add(t);
        }

        try {
            platform.start();
            virtual.start();
            fleet.forEach(Thread::start);
            check("platform-ready", await(platformReady));
            check("virtual-ready", await(virtualReady));
            check("virtual-fleet-ready", await(fleetReady));
            check("our-virtual-task-gauge-64",
                    trackedVirtualTasks.get() == 64);
            check("platform-worker-alive", platform.isAlive());
            check("virtual-worker-alive", virtual.isAlive());
            check("platform-flag-false", !platform.isVirtual());
            check("virtual-flag-true", virtual.isVirtual());
            check("inside-virtual-thread-flag-true",
                    inVirtual.get());
            check("all-fleet-are-virtual",
                    fleet.stream().allMatch(Thread::isVirtual));
            check("fleet-threads-still-alive",
                    fleet.stream().allMatch(Thread::isAlive));
            check("all-virtual-ids-positive",
                    fleet.stream().allMatch(t -> t.threadId() > 0));
            check("platform-and-virtual-id-distinct",
                    platform.threadId() != virtual.threadId());

            long[] ids = mx.getAllThreadIds();
            check("live-platform-is-enumerated",
                    contains(ids, platform.threadId()));
            check("one-live-virtual-is-absent",
                    !contains(ids, virtual.threadId()));
            check("whole-virtual-fleet-is-absent",
                    fleet.stream().noneMatch(
                            t -> contains(ids, t.threadId())));
            check("application-count-remains-64",
                    trackedVirtualTasks.get() == 64);
            check("mx-live-count-is-only-platform",
                    mx.getThreadCount() >= 1);

            check("platform-threadinfo-exists",
                    mx.getThreadInfo(platform.threadId()) != null);
            check("virtual-threadinfo-is-null",
                    mx.getThreadInfo(virtual.threadId()) == null);
            check("all-virtual-fleet-threadinfos-null",
                    fleet.stream().allMatch(
                            t -> mx.getThreadInfo(t.threadId()) == null));
            check("threadinfo-missing-id-null",
                    mx.getThreadInfo(Long.MAX_VALUE) == null);
            ThreadInfo[] parallel = mx.getThreadInfo(
                    new long[] {
                        platform.threadId(), virtual.threadId(),
                        fleet.get(0).threadId(), Long.MAX_VALUE
                    }, 0);
            check("batch-threadinfo-has-four-slots",
                    parallel.length == 4);
            check("batch-platform-info-nonnull",
                    parallel[0] != null);
            check("batch-virtual-slot-null",
                    parallel[1] == null);
            check("batch-fleet-slot-null",
                    parallel[2] == null);
            check("batch-missing-slot-null",
                    parallel[3] == null);
            check("batch-depth-zero-no-stack",
                    parallel[0].getStackTrace().length == 0);
            check("platform-info-correct-id",
                    parallel[0].getThreadId() == platform.threadId());

            ThreadInfo[] boundedDump =
                    mx.dumpAllThreads(false, false, 3);
            check("platform-in-bounded-dump",
                    Arrays.stream(boundedDump).anyMatch(
                        i -> i.getThreadId() == platform.threadId()));
            check("virtual-excluded-from-dump",
                    Arrays.stream(boundedDump).noneMatch(
                        i -> i.getThreadId() == virtual.threadId()));
            check("fleet-excluded-from-dump",
                    Arrays.stream(boundedDump).noneMatch(
                        i -> fleet.stream().anyMatch(
                            t -> t.threadId() == i.getThreadId())));
            check("all-dump-stacks-limited-to-three",
                    Arrays.stream(boundedDump).allMatch(
                        i -> i.getStackTrace().length <= 3));
            check("no-locked-monitor-collection-requested",
                    Arrays.stream(boundedDump).allMatch(
                        i -> i.getLockedMonitors().length == 0));
            check("no-locked-synchronizer-collection-requested",
                    Arrays.stream(boundedDump).allMatch(
                        i -> i.getLockedSynchronizers().length == 0));

            Map<Thread, StackTraceElement[]> javaStacks =
                    Thread.getAllStackTraces();
            check("ordinary-platform-stack-present",
                    javaStacks.containsKey(platform));
            check("java-stack-map-excludes-virtual",
                    !javaStacks.containsKey(virtual));
            check("java-stack-map-excludes-fleet",
                    fleet.stream().noneMatch(javaStacks::containsKey));

            MBeanServer server =
                    ManagementFactory.getPlatformMBeanServer();
            ObjectName name = new ObjectName("java.lang:type=Threading");
            check("platform-jmx-threading-registered",
                    server.isRegistered(name));
            check("platform-jmx-count-is-integer",
                    server.getAttribute(name, "ThreadCount")
                        instanceof Integer);
            check("platform-jmx-started-count-is-long",
                    server.getAttribute(name, "TotalStartedThreadCount")
                        instanceof Long);
            Object rawPlatform = server.invoke(name, "getThreadInfo",
                    new Object[] {platform.threadId(), 3},
                    new String[] {"long", "int"});
            check("jmx-platform-threadinfo-compositedata",
                    rawPlatform instanceof CompositeData);
            check("compositedata-from-platform-id",
                    ThreadInfo.from((CompositeData) rawPlatform)
                            .getThreadId() == platform.threadId());
            Object rawVirtual = server.invoke(name, "getThreadInfo",
                    new Object[] {virtual.threadId(), 3},
                    new String[] {"long", "int"});
            check("jmx-virtual-threadinfo-null",
                    rawVirtual == null);

            if (cpuAny) {
                check("cpu-monitoring-enabled-in-test",
                        mx.isThreadCpuTimeEnabled());
                check("platform-cpu-time-available",
                        mx.getThreadCpuTime(platform.threadId()) >= 0);
                check("platform-user-cpu-available",
                        mx.getThreadUserTime(platform.threadId()) >= 0);
                check("virtual-cpu-time-not-reported",
                        mx.getThreadCpuTime(virtual.threadId()) == -1);
                check("virtual-user-time-not-reported",
                        mx.getThreadUserTime(virtual.threadId()) == -1);
                check("fleet-cpu-time-not-reported",
                        fleet.stream().allMatch(
                            t -> mx.getThreadCpuTime(t.threadId()) == -1));
                check("cpu-time-for-missing-id-is-minus-one",
                        mx.getThreadCpuTime(Long.MAX_VALUE) == -1);
            }
            if (cpuCurrent) {
                check("virtual-self-cpu-time-minus-one",
                        virtualSelfCpu.get() == -1);
                check("virtual-self-user-cpu-time-minus-one",
                        virtualSelfUserCpu.get() == -1);
                check("current-platform-cpu-time-available",
                        mx.getCurrentThreadCpuTime() >= 0);
            }
            check("invalid-zero-id-rejected",
                    invalidZeroId(mx));
            check("invalid-stack-depth-rejected",
                    invalidDepth(mx, platform.threadId()));

            // A virtual-virtual ReentrantLock wait cycle is invisible
            // to ThreadMXBean, although each virtual thread is alive.
            if (mx.isSynchronizerUsageSupported()) {
                ReentrantLock left = new ReentrantLock();
                ReentrantLock right = new ReentrantLock();
                CountDownLatch leftHeld = new CountDownLatch(1);
                CountDownLatch rightHeld = new CountDownLatch(1);
                Thread first = Thread.ofVirtual()
                        .name("virtual-cycle-a")
                        .unstarted(() -> {
                            left.lock();
                            try {
                                leftHeld.countDown();
                                if (!await(rightHeld)) return;
                                try {
                                    right.lockInterruptibly();
                                    try { } finally { right.unlock(); }
                                } catch (InterruptedException expected) {
                                    Thread.currentThread().interrupt();
                                }
                            } finally {
                                left.unlock();
                            }
                        });
                Thread second = Thread.ofVirtual()
                        .name("virtual-cycle-b")
                        .unstarted(() -> {
                            right.lock();
                            try {
                                rightHeld.countDown();
                                if (!await(leftHeld)) return;
                                try {
                                    left.lockInterruptibly();
                                    try { } finally { left.unlock(); }
                                } catch (InterruptedException expected) {
                                    Thread.currentThread().interrupt();
                                }
                            } finally {
                                right.unlock();
                            }
                        });
                try {
                    first.start();
                    second.start();
                    check("virtual-cycle-left-held",
                            await(leftHeld));
                    check("virtual-cycle-right-held",
                            await(rightHeld));
                    waitUntilWaiting(first, second);
                    check("both-virtual-deadlock-threads-waiting",
                            first.getState() == Thread.State.WAITING
                            && second.getState() == Thread.State.WAITING);
                    check("virtual-cycle-threadinfos-null",
                            mx.getThreadInfo(first.threadId()) == null
                            && mx.getThreadInfo(second.threadId()) == null);
                    long[] deadlocked = mx.findDeadlockedThreads();
                    check("mxbean-deadlock-detector-excludes-virtual-pair",
                            deadlocked == null
                            || (!contains(deadlocked, first.threadId())
                               && !contains(deadlocked, second.threadId())));
                    long[] monitorOnly =
                            mx.findMonitorDeadlockedThreads();
                    check("monitor-only-also-excludes-virtual-pair",
                            monitorOnly == null
                            || (!contains(monitorOnly, first.threadId())
                               && !contains(monitorOnly, second.threadId())));
                } finally {
                    first.interrupt();
                    second.interrupt();
                    first.join(3_000);
                    second.join(3_000);
                }
                check("virtual-deadlock-fixture-cleaned",
                        !first.isAlive() && !second.isAlive());
            }
        } finally {
            gate.countDown();
            platform.join(3_000);
            virtual.join(3_000);
            joinAll(fleet);
            if (changedCpuSetting) {
                mx.setThreadCpuTimeEnabled(originallyEnabled);
            }
        }
        check("platform-worker-terminated", !platform.isAlive());
        check("virtual-worker-terminated", !virtual.isAlive());
        check("virtual-fleet-terminated",
                fleet.stream().noneMatch(Thread::isAlive));
        check("application-gauge-zero-after-cleanup",
                trackedVirtualTasks.get() == 0);
        check("platform-info-absent-after-termination",
                mx.getThreadInfo(platform.threadId()) == null);
        check("same-threadmxbean-instance",
                ManagementFactory.getThreadMXBean() == mx);
        System.out.println("passed=" + passed);
    }

    static boolean invalidZeroId(ThreadMXBean mx) {
        try {
            mx.getThreadInfo(0);
            return false;
        } catch (IllegalArgumentException expected) {
            return true;
        }
    }

    static boolean invalidDepth(ThreadMXBean mx, long id) {
        try {
            mx.getThreadInfo(id, -1);
            return false;
        } catch (IllegalArgumentException expected) {
            return true;
        }
    }
}
```

### 16.2. Compiling and Running

```bash
javac --release 21 -encoding UTF-8 ThreadTypeBoundaryDemo.java
java ThreadTypeBoundaryDemo
```

Use JDK 21+ for `Thread.ofVirtual`/`threadId`. The program uses the standard `java.management` module via `ManagementFactory`. It was compiled targeting Java 21 and executed on OpenJDK 24.

### 16.3. Verified Exact Stdout

```text
PASS threadmxbean-is-present
PASS threadmxbean-platform-name
PASS caller-is-platform
PASS platform-count-positive
PASS thread-counts-are-bounded
PASS peak-at-least-current
PASS started-count-positive
PASS java-management-module-name
PASS cpu-capability-implication
PASS platform-ready
PASS virtual-ready
PASS virtual-fleet-ready
PASS our-virtual-task-gauge-64
PASS platform-worker-alive
PASS virtual-worker-alive
PASS platform-flag-false
PASS virtual-flag-true
PASS inside-virtual-thread-flag-true
PASS all-fleet-are-virtual
PASS fleet-threads-still-alive
PASS all-virtual-ids-positive
PASS platform-and-virtual-id-distinct
PASS live-platform-is-enumerated
PASS one-live-virtual-is-absent
PASS whole-virtual-fleet-is-absent
PASS application-count-remains-64
PASS mx-live-count-is-only-platform
PASS platform-threadinfo-exists
PASS virtual-threadinfo-is-null
PASS all-virtual-fleet-threadinfos-null
PASS threadinfo-missing-id-null
PASS batch-threadinfo-has-four-slots
PASS batch-platform-info-nonnull
PASS batch-virtual-slot-null
PASS batch-fleet-slot-null
PASS batch-missing-slot-null
PASS batch-depth-zero-no-stack
PASS platform-info-correct-id
PASS platform-in-bounded-dump
PASS virtual-excluded-from-dump
PASS fleet-excluded-from-dump
PASS all-dump-stacks-limited-to-three
PASS no-locked-monitor-collection-requested
PASS no-locked-synchronizer-collection-requested
PASS ordinary-platform-stack-present
PASS java-stack-map-excludes-virtual
PASS java-stack-map-excludes-fleet
PASS platform-jmx-threading-registered
PASS platform-jmx-count-is-integer
PASS platform-jmx-started-count-is-long
PASS jmx-platform-threadinfo-compositedata
PASS compositedata-from-platform-id
PASS jmx-virtual-threadinfo-null
PASS cpu-monitoring-enabled-in-test
PASS platform-cpu-time-available
PASS platform-user-cpu-available
PASS virtual-cpu-time-not-reported
PASS virtual-user-time-not-reported
PASS fleet-cpu-time-not-reported
PASS cpu-time-for-missing-id-is-minus-one
PASS virtual-self-cpu-time-minus-one
PASS virtual-self-user-cpu-time-minus-one
PASS current-platform-cpu-time-available
PASS invalid-zero-id-rejected
PASS invalid-stack-depth-rejected
PASS virtual-cycle-left-held
PASS virtual-cycle-right-held
PASS both-virtual-deadlock-threads-waiting
PASS virtual-cycle-threadinfos-null
PASS mxbean-deadlock-detector-excludes-virtual-pair
PASS monitor-only-also-excludes-virtual-pair
PASS virtual-deadlock-fixture-cleaned
PASS platform-worker-terminated
PASS virtual-worker-terminated
PASS virtual-fleet-terminated
PASS application-gauge-zero-after-cleanup
PASS platform-info-absent-after-termination
PASS same-threadmxbean-instance
passed=78
```

**QA:** **78/78 assertions PASS** on OpenJDK 24. On the tested JVM, CPU time measurement and ownable synchronizer monitoring were both supported. On a provider/runtime lacking support, guarded branches skip those checks and **the PASS count may differ**. Never assert hardcoded thread counts, stack traces, CPU nanoseconds, or internal JVM ordering.

### 16.4. Explaining Key Assertions

| Assertion | Meaning |
| --- | --- |
| `virtual-fleet-ready` | 64 virtual tasks entered their waiting state |
| `our-virtual-task-gauge-64` | Application instrumentation sees all tasks it created |
| `whole-virtual-fleet-is-absent` | `ThreadMXBean` omits all 64 virtual IDs |
| `all-virtual-fleet-threadinfos-null` | `ThreadInfo` does not apply to virtual threads |
| `batch-virtual-slot-null` | Result array preserves index alignment and `null`s |
| `fleet-excluded-from-dump` | `dumpAllThreads` excludes virtual tasks |
| `java-stack-map-excludes-virtual` | `Thread.getAllStackTraces` is not a substitute |
| `jmx-virtual-threadinfo-null` | Raw JMX does not widen MXBean scope |
| `virtual-cpu-time-not-reported` | CPU reading for virtual ID is `-1` |
| `virtual-self-cpu-time-minus-one` | Calling current CPU time inside virtual also returns `-1` |
| `virtual-cycle-threadinfos-null` | Virtual wait cycle does not appear in `ThreadInfo` |
| `mxbean-deadlock-detector-excludes-virtual-pair` | Deadlocks involving virtual threads go undetected |
| `virtual-deadlock-fixture-cleaned` | Interruptible locks release after the test |
| `application-gauge-zero-after-cleanup` | No metric or task leaks remain after the test |

**Limitations:** What is verified here are **specific behaviors** of the API and OpenJDK 24. A single run does not guarantee identical timing across all custom JVM providers, applications, or synchronization primitives. Platform-only scope is a constraint in Java SE 26 Javadoc, while CPU/ownable sync support depends on the implementation.

## 17. JDK 24+: Dedicated MXBean Experiment for Virtual Thread Scheduler

`SchedulerReadOnly24.java` uses **`jdk.management.VirtualThreadSchedulerMXBean`**. Unlike `ThreadMXBean`, it supplies scheduler-level metrics (parallelism, pool, mounted/queued estimates).

Checks:
- Reads `ManagementFactory.getPlatformMXBean(VirtualThreadSchedulerMXBean.class)`.
- Verifies `ObjectName` `jdk.management:type=VirtualThreadScheduler`.
- Reads `getParallelism() > 0`.
- Verifies `getPoolSize() >= -1`, mounted estimate `>= -1`, queued estimate `>= -1`.
- Confirms the MBean is registered on the platform JMX server and attributes use the expected boxed types.
- **Does not call `setParallelism`** because that mutates the scheduler.
- Does not infer `mounted + queued` equals total live virtual threads.

### 17.1. `SchedulerReadOnly24.java` File


```java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import jdk.management.VirtualThreadSchedulerMXBean;

public final class SchedulerReadOnly24 {
    private static int passed;
    static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + label);
        System.out.println("PASS " + label);
        passed++;
    }

    public static void main(String[] args) throws Exception {
        VirtualThreadSchedulerMXBean bean =
                ManagementFactory.getPlatformMXBean(
                        VirtualThreadSchedulerMXBean.class);
        check("scheduler-bean-present", bean != null);
        check("jdk-management-module",
                bean.getClass().getModule().isNamed());
        check("scheduler-objectname",
                bean.getObjectName().toString()
                        .equals("jdk.management:type=VirtualThreadScheduler"));
        check("scheduler-parallelism-positive",
                bean.getParallelism() > 0);
        check("scheduler-platform-pool-optional",
                bean.getPoolSize() >= -1);
        check("mounted-virtual-estimate-optional",
                bean.getMountedVirtualThreadCount() >= -1);
        check("queued-virtual-estimate-optional",
                bean.getQueuedVirtualThreadCount() >= -1);
        MBeanServer server =
                ManagementFactory.getPlatformMBeanServer();
        ObjectName on = bean.getObjectName();
        check("scheduler-platform-jmx-registered",
                server.isRegistered(on));
        check("parallelism-jmx-attribute-is-integer",
                server.getAttribute(on, "Parallelism")
                        instanceof Integer);
        check("queued-estimate-jmx-attribute-is-long",
                server.getAttribute(on, "QueuedVirtualThreadCount")
                        instanceof Long);
        System.out.println("passed=" + passed);
    }
}
```

### 17.2. Compiling and Running on JDK 24+

```bash
javac --release 24 --add-modules jdk.management -encoding UTF-8 SchedulerReadOnly24.java
java --add-modules jdk.management SchedulerReadOnly24
```

Actual stdout on OpenJDK 24:

```text
PASS scheduler-bean-present
PASS jdk-management-module
PASS scheduler-objectname
PASS scheduler-parallelism-positive
PASS scheduler-platform-pool-optional
PASS mounted-virtual-estimate-optional
PASS queued-virtual-estimate-optional
PASS scheduler-platform-jmx-registered
PASS parallelism-jmx-attribute-is-integer
PASS queued-estimate-jmx-attribute-is-long
passed=10
```

**QA:** 10/10 PASS. `getPoolSize()` and the estimates may return `-1` if unknown; the code properly checks sentinel-based optionality rather than forcing positive numbers. The `jdk.management` module appears only in JDK 24+ code, not in Java 17/21 sources.

## 18. How to Inspect a Real Service When MXBean Data Is Sparse

### 18.1. Scenario A — "Low `ThreadCount` Yet Requests Hang"

Symptom: dashboard reports 30 platform threads, while the service has 10,000 virtual tasks awaiting downstream responses and latency spikes.

**Do not conclude:** only 30 requests are being handled.

Action plan:
1. Check `app_virtual_tasks_active` from application instrumentation.
2. Check HTTP/DB pool metrics, queue depths, and timeouts.
3. On JDK 24+, inspect scheduler mounted/queued estimates.
4. Capture `jcmd Thread.dump_to_file -format=json` when authorized, and parse virtual thread states/stack traces.
5. Use JFR events to find long blocking callsites.
6. Tune downstream pools, timeouts, retries, and rate limits based on root cause rather than platform thread count.

### 18.2. Scenario B — "`findDeadlockedThreads` Is `null` Yet App Makes No Progress"

**Do not conclude:** there is no deadlock.

Action plan:
1. Check whether the waiting tasks are platform or virtual.
2. If virtual, `ThreadMXBean` cannot detect their cycles.
3. Use a full virtual thread dump, call graph/correlation IDs, and JFR to examine waits.
4. Review `ReentrantLock`, semaphores, futures, queues, and remote calls.
5. Fix lock ordering, cancellation, and timeouts; never "fix" by resetting metrics or killing random threads.

### 18.3. Scenario C — "High Carrier CPU"

**Do not conclude:** one specific virtual request is consuming all CPU.

Action plan:
1. Verify process-level CPU, core count, and sampling interval.
2. Treat platform/carrier CPU as a symptom, not per-request attribution.
3. Capture JFR or a virtual-thread-aware profiler to find hot stacks/callsites.
4. Check whether CPU-bound work is being dispatched onto virtual threads.
5. Bound CPU-heavy work with bounded executors and appropriate concurrency policies.

### 18.4. Scenario D — "More Pinning After a JDK Upgrade?"

Never cite old docs to claim `synchronized` always pins. JDK 24 JEP 491 changed monitor pinning behavior. Verify:
1. Runtime JDK version.
2. `jdk.VirtualThreadPinned` events and recording thresholds/config.
3. Actual native/foreign calls, I/O, and synchronization patterns.
4. Current CPU, throughput, and latency.
5. Compare before-and-after metrics cleanly; never rewrite all locks without evidence.

## 19. Common Mistakes and Fixes

**1. Calling `getThreadCount()` the total of all Java threads.**  
Wrong for virtual-thread apps. Name it `platform_count`.

**2. Using `getTotalStartedThreadCount` to count started virtual threads.**  
Wrong; it counts platform thread starts only.

**3. Thinking a virtual ID absent from `getAllThreadIds` has not started.**  
Wrong: the API intentionally omits virtual IDs.

**4. Seeing `getThreadInfo(virtualId) == null` and concluding the virtual thread died.**  
Wrong: it may be alive, just excluded by the API.

**5. Using `Thread.getAllStackTraces` as a list of virtual threads.**  
Wrong: this API does not list virtual threads in current JDKs.

**6. Dumping all threads via `ThreadMXBean.dumpAllThreads` and concluding no virtual tasks exist.**  
Wrong: that is a platform-only dump.

**7. Treating `getThreadCpuTime(virtualId) == -1` as 0 CPU.**  
Wrong: `-1` means unmeasurable/not applicable.

**8. Calling `getCurrentThreadCpuTime` inside a virtual thread expecting data.**  
Per Javadoc, per-virtual CPU is not reported; returns `-1` if supported.

**9. Attributing carrier CPU time to a virtual request.**  
A carrier runs many virtual tasks over time without direct attribution.

**10. Treating `findDeadlockedThreads() == null` as a guarantee of zero deadlocks.**  
Wrong: omits virtual cycles and other application wait forms.

**11. Treating `findMonitorDeadlockedThreads` as equivalent to `findDeadlockedThreads`.**  
One covers object monitors only while the other also covers ownable synchronizers; both are platform-only.

**12. Creating a `synchronized` deadlock in tests and trying `interrupt` expecting exit.**  
Unsafe; test fixtures use `ReentrantLock.lockInterruptibly`.

**13. Failing to guard CPU/lock capability flags.**  
Can throw `UnsupportedOperationException`.

**14. Calling `setThreadCpuTimeEnabled` and `setThreadContentionMonitoringEnabled` per request.**  
JVM-wide mutations incur overhead and skew other monitoring consumers.

**15. Resetting `getPeakThreadCount` via `resetPeakThreadCount` on every scrape.**  
Erases process-wide peak metrics.

**16. Assuming `RUNNABLE` always means CPU-bound.**  
Java thread state does not equal actual CPU %.

**17. Omitting `maxDepth`/size limits when fetching `ThreadInfo`.**  
Slows down the JVM and risks exposing internal stacks.

**18. Logging full thread dumps on public endpoints.**  
Exposes topology, class names, file paths, and lock details.

**19. Treating `jcmd Thread.print` as a complete virtual thread inventory.**  
It includes only platform and mounted virtual threads.

**20. Treating `Thread.dump_to_file` as an atomic snapshot.**  
JDK 26 docs state it does not pause the VM and records per-thread timestamps.

**21. Thinking `Thread.dump_to_file` also runs automatic deadlock detection.**  
No; the dump contains lock data but performs no deadlock detection.

**22. Using scheduler `poolSize` as the virtual thread count.**  
`poolSize` is the count of platform scheduler workers.

**23. Summing `mounted + queued` to estimate all live virtual threads.**  
Blocked/unmounted virtual tasks can lie outside both estimates.

**24. Expecting `VirtualThreadSchedulerMXBean` to exist in Java 21.**  
It arrived in JDK 24; test against the target version.

**25. Calling `setParallelism` just to "read the scheduler".**  
That mutates scheduler configuration.

**26. Using `Thread.ofVirtual` examples with `--release 17`.**  
Will not compile; target Java 21+.

**27. Continuing to claim all `synchronized` blocks pin carriers on JDK 26.**  
JDK 24 JEP 491 resolved most monitor pinning cases.

**28. Assuming JFR `Start`/`End` events are enabled by default.**  
No; enable them via recording settings if event counts are needed.

**29. Believing all JFR/`ThreadMXBean` metrics are 100% atomic.**  
Sampling, asynchronous events, and snapshot races all occur.

**30. Forgetting `ThreadMXBean` is a JMX management interface accessible remotely.**  
If remote JMX is enabled, enforce auth/TLS/permissions.

**31. Treating one instrumentation's active virtual task count as JVM-wide.**  
The counter sees only tasks passing through that specific instrumentation scope.

**32. Failing to clean up virtual tasks/locks after tests.**  
Background tasks/leaks can prevent tests from exiting or generate unintended load.

## 20. Operations & Code Review Checklist

- [ ] Identified JDK version, VM provider, and whether virtual threads are used.
- [ ] Read current Javadoc: `ThreadMXBean` is platform-only.
- [ ] Named metrics clearly with `platform`/`virtual`.
- [ ] Never inferred total virtual tasks from `getThreadCount`/`getTotalStartedThreadCount`.
- [ ] Instrumented dedicated lifecycle counters for virtual workflows.
- [ ] Used `Thread.currentThread().isVirtual()` for Java 21+ classification.
- [ ] Handled `null` (virtual/missing/terminated) when fetching `ThreadInfo`.
- [ ] Preserved batch `getThreadInfo(ids, ...)` index alignment.
- [ ] Bounded `maxDepth` and rate-limited thread dumps.
- [ ] Never treated `Thread.getAllStackTraces` as a virtual-thread list.
- [ ] Never treated `ThreadMXBean.dumpAllThreads` as an all-thread-kinds dump.
- [ ] Checked `isThreadCpuTimeSupported`/`isCurrentThreadCpuTimeSupported` and `enabled`.
- [ ] Kept `-1` distinct from `0` in CPU metrics.
- [ ] Never attributed carrier CPU directly to a single virtual request.
- [ ] For deadlocks involving virtual threads, never relied on `findDeadlockedThreads() == null`.
- [ ] Used JFR/`jcmd Thread.dump_to_file` when virtual thread diagnostics are needed.
- [ ] Distinguished `jcmd Thread.print` from `Thread.dump_to_file`.
- [ ] On JDK 24+, treated scheduler MXBean metrics as estimates, not an exact census.
- [ ] Never called `setParallelism` during observation.
- [ ] Accounted for JDK 24 JEP 491 when evaluating `synchronized` pinning.
- [ ] Avoided frequent full stack dumps or exposing them in public health handlers.
- [ ] Restricted JFR/diagnostic data retention and access permissions.
- [ ] Monitored queues, downstream pools, request latency, and errors.
- [ ] Enforced timeouts, cancellation, and cleanup in virtual task lifecycles.
- [ ] Tested with the matching `javac --release 17/21/24` for each example.
- [ ] Followed Special Note: only use currently applicable knowledge.

## 21. Review Questions

**1. Which thread type does `ThreadMXBean` observe on Java SE 26?**  
Platform threads only.

**2. Is a virtual thread a Java `Thread`?**  
Yes, it is an instance of `Thread`, though the JVM schedules it onto carrier platform threads.

**3. Why is `getThreadCount()` small despite having many virtual tasks?**  
It counts live platform threads only.

**4. Does `getTotalStartedThreadCount` count virtual thread starts?**  
No.

**5. Does `getAllThreadIds` contain virtual IDs?**  
No.

**6. Is a virtual ID valid and positive even though `ThreadMXBean` omits it?**  
Yes.

**7. What does `getThreadInfo(virtualId)` return?**  
`null`, even while the virtual thread is alive.

**8. Can you distinguish virtual/missing/dead solely from `ThreadInfo == null`?**  
No.

**9. Does `dumpAllThreads` include virtual threads?**  
No, it is a platform-only API.

**10. Is `Thread.getAllStackTraces` an inventory of virtual threads?**  
No.

**11. Does `getThreadCpuTime(virtualId) == -1` mean 0?**  
No, `-1` means unmeasurable/not applicable.

**12. Does `getCurrentThreadCpuTime` inside a virtual thread return virtual CPU nanos?**  
No, it returns `-1` if the capability is supported.

**13. Why does carrier CPU not equal virtual task CPU?**  
A single carrier can run many virtual tasks, and there is no per-task accounting via `ThreadMXBean`.

**14. Does `findDeadlockedThreads` detect a virtual-virtual `ReentrantLock` cycle?**  
No, per `ThreadMXBean`.

**15. How do `findMonitorDeadlockedThreads` and `findDeadlockedThreads` differ?**  
The first checks object monitors; the second also checks ownable synchronizers; both are platform-only.

**16. Which command dumps both platform and virtual threads?**  
`jcmd <pid> Thread.dump_to_file -format=json filename.json`.

**17. Does `jcmd Thread.print` display all virtual threads?**  
No, only mounted virtual threads and platform threads.

**18. Does `Thread.dump_to_file` provide an atomic snapshot or deadlock detection?**  
No.

**19. Which JFR event helps observe pinning?**  
`jdk.VirtualThreadPinned`.

**20. Are JFR `VirtualThreadStart`/`End` events enabled by default?**  
No; enable them via recording settings.

**21. Which JDK introduced `VirtualThreadSchedulerMXBean`?**  
JDK 24.

**22. Does scheduler `getPoolSize()` equal live virtual threads?**  
No; it measures the platform worker pool.

**23. Are scheduler mounted/queued counts exact totals of all virtual threads?**  
No, they are estimates and exclude certain blocking states.

**24. What does JDK 24's JEP 491 affect?**  
Reduces/eliminates most virtual thread pinning when blocked inside `synchronized`.

**25. Should you convert every `synchronized` to `ReentrantLock` on JDK 26 just to avoid pinning?**  
No; verify with JFR/profiling first, as JEP 491 changed that behavior.

**26. In the Java 21 fixture, how many virtual fleet tasks did the app track?**  
64; that was a custom application gauge, not `ThreadMXBean`.

**27. Why does this lesson have 3 separate Java 17/21/24 files?**  
To match exact API availability and compiler targets.

**28. Does 78/78 PASS prove every JVM provider supports CPU measurement?**  
No. CPU branches use capability guards; other JVMs may skip them.

## 22. Official and Still-Applicable References

- [Oracle Java SE 26 — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html): platform-only boundary, counts, IDs, CPU, dumps, deadlocks, capability flags.
- [Oracle Java SE 26 — `ThreadInfo`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadInfo.html): platform snapshots, nullability, lock and stack fields.
- [Oracle Java SE 26 — `ManagementFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ManagementFactory.html): local JMX platform MXBeans.
- [Oracle Java SE 26 — `Thread`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html): platform/virtual thread API, `threadId`, `isVirtual`, lifecycle.
- [Oracle Java SE 26 — `Executors`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Executors.html): `newVirtualThreadPerTaskExecutor`.
- [Oracle Java SE 26 — `VirtualThreadSchedulerMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html): JDK 24+ scheduler metrics and estimates.
- [Oracle JDK 26 — `jcmd` tool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html): `Thread.dump_to_file`, `Thread.print`, and related commands.
- [Oracle JDK 26 — Virtual Threads Guide](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html): carrier scheduling, thread dumps, JFR events, pinning.
- [Oracle JDK 24 — Significant Changes / JEP 491](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): monitor synchronization without pinning, current on newer JDKs.
- [Oracle Java SE 26 — `java.lang.management` package](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/package-summary.html): standard JVM management APIs.
- [Oracle Java SE 26 — `java.util.concurrent.locks.ReentrantLock`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): interruptible locking used by test fixture.
- [Oracle Java SE 26 — `javax.management.openmbean.CompositeData`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/CompositeData.html): raw JMX representations.

**Key takeaway:** The fundamental limit of `ThreadMXBean` is not "too many virtual threads", but rather that **it is specified to manage platform threads only**. Therefore `ThreadMXBean` counts, IDs, `ThreadInfo`, CPU, thread dumps, and deadlock detection cannot serve as a virtual-thread monitor. Build dashboards that separate thread kinds clearly; measure application virtual task lifecycles with instrumentation, use `jcmd`/JFR when details are needed, and treat the JDK 24+ scheduler MXBean as a **scheduler** metric rather than a complete census of virtual threads.
