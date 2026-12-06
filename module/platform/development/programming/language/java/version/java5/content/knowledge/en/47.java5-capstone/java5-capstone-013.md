# Diagnosing Lock Contention with Thread Info and MXBeans

When a Java application slows down, hangs, or leaves many requests unfinished, the cause may be lock contention, legitimate condition waiting, deadlock, or slow I/O performed while holding a lock. To pinpoint the cause accurately, inspect **what each thread is doing, which object it is waiting on, who owns the lock, and which code creates the dependency chain**. CPU metrics or total thread counts alone are insufficient to conclude deadlock.

This lesson belongs to the **Comprehensive Practice** chapter of module `JAVA_VERSION_JAVA5`: organizing foundations introduced in Java 5 that remain useful in modern Java, especially concurrency, `Lock`, atomic variables, and the Java Memory Model. The focus is `ThreadMXBean`, `ThreadInfo`, lock owners, thread dumps, contention counters, deadlock detection, and verifying fixes. Only APIs, tools, and principles applicable today are used; capabilities introduced in Java 6/21 are explicitly noted rather than treated as Java 5 features.

## 1. Incident Scenario: Requests Queue Up While CPU Is Moderate

Suppose an inventory service has an endpoint updating stock quantities. P95 latency spikes from 20 ms to 3 seconds, yet process CPU remains moderate. A thread dump reveals many workers waiting on a lock held by another thread. The lock-holding thread is executing an outbound call to an external service.

Diagnosis must answer:

1. Are workers in `BLOCKED`, `WAITING`, or `TIMED_WAITING`?
2. Which thread owns the lock? Can the owner be identified via MXBean?
3. Which line of code is the owner on, and does it hold a monitor or a `ReentrantLock`?
4. Do the threads form a **deadlock cycle**, or are they merely blocked by an overly long critical section?
5. Does lock waiting occur frequently, or only in a single snapshot?
6. What change shortens lock hold time while still preserving business invariants?

## 2. Distinguishing Contention, Legitimate Waiting, and Deadlock

| Phenomenon | Symptom | Meaning |
| --- | --- | --- |
| Lock contention | Many threads wait on the same monitor or synchronizer | Lock may be released after a while; throughput/latency suffer |
| Condition wait | Thread waits for items in a queue or `Condition.await()` | May be normal behavior, not necessarily a bug |
| Deadlock | Threads form a circular hold/wait dependency on locks | No thread in the cycle can proceed without intervention |
| Starvation | A thread repeatedly fails to acquire a resource despite overall progress | May stem from fairness, scheduling, or contention levels |
| Slow I/O while holding a lock | Owner waits on disk/network while retaining the lock | Other threads block indirectly, not a deadlock |

A thread appearing in `WAITING` does not prove deadlock by itself. Inspect the stack, lock owner, and dependency chain.

## 3. What Does Thread.State Tell You?

`Thread.State` describes a Java thread's state at the moment of sampling:

| State | Example | What to Check |
| --- | --- | --- |
| `NEW` | Thread not started yet | Not yet executing |
| `RUNNABLE` | May be running, waiting for CPU, or in native calls | Does not automatically mean burning CPU |
| `BLOCKED` | Waiting to enter `synchronized` or re-enter monitor | Which monitor lock, and which thread owns it? |
| `WAITING` | `Object.wait()`, `Condition.await()`, `LockSupport.park()`, `Thread.join()` | Waiting on a valid condition with a wake-up mechanism? |
| `TIMED_WAITING` | `sleep()`, `wait(timeout)`, `parkNanos()`, `tryLock(timeout)` | Expected timeout, blocker, and exit condition |
| `TERMINATED` | Thread finished | No longer participates in current contention |

**Common pitfall:** Waiting to acquire a `ReentrantLock` typically uses parking and may appear as `WAITING` or `TIMED_WAITING`, not necessarily `BLOCKED`. `BLOCKED` in `Thread.State` specifically denotes waiting on an **object monitor** to enter/re-enter `synchronized`.

## 4. What Is ThreadMXBean?

`java.lang.management.ThreadMXBean` is the standard MXBean for observing and managing JVM **platform threads**. This API was introduced in Java 5:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads = ManagementFactory.getThreadMXBean();

System.out.println("Live platform threads: "
    + threads.getThreadCount());
System.out.println("Peak platform threads: "
    + threads.getPeakThreadCount());
System.out.println("Total started platform threads: "
    + threads.getTotalStartedThreadCount());
```

This is an observation tool, not a synchronization primitive for application logic. Never use thread states read from an MXBean as exact control flow conditions in concurrent algorithms.

## 5. How to Retrieve ThreadInfo

`ThreadInfo` holds details of a platform thread: ID, name, state, stack trace, awaited lock, lock owner, held monitors/synchronizers, and wait statistics when supported.

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
long[] ids = bean.getAllThreadIds();
ThreadInfo[] infos = bean.getThreadInfo(ids, 32);

for (ThreadInfo info : infos) {
    if (info == null) {
        continue; // Thread có thể đã kết thúc giữa hai lần đọc.
    }
    System.out.println(info.getThreadName()
        + " #" + info.getThreadId()
        + " state=" + info.getThreadState());
}
```

For threads that already terminated or no longer exist at sampling time, the corresponding element may be `null`. Never assume every ID returned by `getAllThreadIds()` is still alive on the next call.

## 6. ThreadInfo: Most Important Fields

| Method | What It Shows |
| --- | --- |
| `getThreadName()`, `getThreadId()` | Name and ID of the thread in the snapshot |
| `getThreadState()` | Java thread state at sampling time |
| `getStackTrace()` | Execution point / call stack |
| `getLockInfo()` | Lock or blocker the thread is waiting on, if known |
| `getLockOwnerId()`, `getLockOwnerName()` | Owner thread if identified by the JVM |
| `getLockedMonitors()` | Object monitors currently held when capture was requested |
| `getLockedSynchronizers()` | Ownable synchronizers currently held when capture was requested |
| `getBlockedCount()`, `getBlockedTime()` | Count and duration waiting to enter/re-enter monitors |
| `getWaitedCount()`, `getWaitedTime()` | Count and duration spent waiting for notifications/parking |

`getLockOwnerId() == -1` means no owner could be identified. Never use `getLockOwnerName()` as a unique identifier because thread names can duplicate or change.

## 7. Monitors and Ownable Synchronizers Are Two Different Categories

- **Object monitors** belong to `synchronized` and `Object.wait()`.
- **Ownable synchronizers** are synchronization objects with a thread-ownership concept, typically including `ReentrantLock` and `ReentrantReadWriteLock` via `AbstractOwnableSynchronizer`.
- `Semaphore`, `CountDownLatch`, and other waiting mechanisms do not necessarily have a single owner thread under the same model.

`ThreadInfo.getLockedMonitors()` reports held monitors; `getLockedSynchronizers()` reports held ownable synchronizers. Do not conflate the two sets; a single thread can hold both kinds.

## 8. Check Capabilities Before Capturing Lock Details

Collecting owner/monitor/synchronizer details may not be supported on every JVM. Check capabilities first:

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

boolean monitors = bean.isObjectMonitorUsageSupported();
boolean synchronizers = bean.isSynchronizerUsageSupported();

ThreadInfo[] dump = bean.dumpAllThreads(
    monitors, synchronizers
);
```

Passing `true` for an unsupported capability can throw `UnsupportedOperationException`. `dumpAllThreads` and overloads collecting lock details were introduced in Java 6; basic `ThreadMXBean` dates back to Java 5.

## 9. Printing Snapshots with Owners and Stacks

Reusable diagnostic example:

```java
import java.lang.management.*;

public final class ThreadSnapshot {
    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        boolean monitors = bean.isObjectMonitorUsageSupported();
        boolean synchronizers = bean.isSynchronizerUsageSupported();

        for (ThreadInfo info :
                bean.dumpAllThreads(monitors, synchronizers)) {
            if (info == null) {
                continue;
            }

            System.out.println("Thread " + info.getThreadName()
                + " #" + info.getThreadId()
                + " state=" + info.getThreadState());

            System.out.println("Waiting on: " + info.getLockInfo());
            System.out.println("Owner ID: " + info.getLockOwnerId());
            System.out.println("Owner name: "
                + info.getLockOwnerName());

            for (StackTraceElement frame : info.getStackTrace()) {
                System.out.println("    at " + frame);
            }
            for (MonitorInfo monitor : info.getLockedMonitors()) {
                System.out.println("  owns monitor: " + monitor);
            }
            for (LockInfo lock : info.getLockedSynchronizers()) {
                System.out.println("  owns synchronizer: " + lock);
            }
            System.out.println();
        }
    }
}
```

This is a standalone program using standard APIs; it can be compiled/run with modern JDKs. Its output is a point-in-time snapshot of platform threads, not a log of entire lock wait history.

## 10. Reading the Lock Wait Path

Suppose a snapshot shows:

```text
"worker-7" state=BLOCKED
    waiting to lock <0x...>  (a java.lang.Object)
    owned by "inventory-worker" #31

"inventory-worker" state=WAITING
    at java.util.concurrent.locks.LockSupport.park(...)
    at ...
    - locked <0x...> (a java.lang.Object)
```

These lines illustrate thread dump formatting, not a fixed output of `ThreadSnapshot`. Analysis steps:

1. Thread `worker-7` is waiting to enter a monitor.
2. The current owner is reported as `inventory-worker`.
3. Read the owner's stack to see why it still holds the monitor.
4. If the owner is parked or awaiting I/O inside a critical section, consider moving waiting outside the locked region.
5. Check whether the owner is waiting in reverse on a lock held by `worker-7`.

Only when a circular dependency chain is observed is there evidence of deadlock; if the owner can still progress, it may just be contention.

## 11. MonitorInfo Reveals Where Monitors Were Acquired

`MonitorInfo` extends `LockInfo` and adds `getLockedStackDepth()` and `getLockedStackFrame()` to pinpoint the stack frame where the monitor was acquired when the JVM can collect it.

```java
for (MonitorInfo monitor : info.getLockedMonitors()) {
    System.out.println("monitor=" + monitor);
    System.out.println("locked at depth="
        + monitor.getLockedStackDepth());
    System.out.println("locked at frame="
        + monitor.getLockedStackFrame());
}
```

Knowing where a monitor was acquired is more valuable than knowing only where the thread is currently executing: it locates where the lock was taken and which code needs a shorter critical section.

## 12. LockInfo and Object Identity

`LockInfo` describes the lock's class and an identity hash code of the object. It is not a globally unique ID over time or a stable memory address. Two snapshots may not allow exact object matching solely from the lock name string.

When analyzing, combine **thread ID + lock owner + stack trace + sample timestamp**. Avoid logging object identities or stack traces containing sensitive data to public logs.

## 13. Monitor Wait Statistics

`ThreadInfo` provides four counters with distinct meanings:

| Counter | Interpretation |
| --- | --- |
| `getBlockedCount()` | Number of times the thread waited to enter/re-enter an **object monitor** |
| `getBlockedTime()` | Cumulative time in `BLOCKED`, in milliseconds |
| `getWaitedCount()` | Number of times the thread waited for notification/parking |
| `getWaitedTime()` | Cumulative time in `WAITING`/`TIMED_WAITING`, in milliseconds |

**Do not use `getBlockedTime()` as a measure of total wait time across all lock types.** This counter applies to monitors (`synchronized`), and does not cover time parked in `ReentrantLock.lock()`, `Condition.await()`, or other waits. `getWaitedTime()` also does not separate `ReentrantLock` waits from queue or timer waits.

These counters are per-thread cumulative statistics, not single-request latencies. To measure specific lock latencies, combine JFR events, profiling, or application-level instrumentation.

## 14. Enabling Thread Contention Monitoring Safely

Wait-time measurement may be unsupported or disabled by default. Enable it only when permitted because it can add overhead:

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

if (bean.isThreadContentionMonitoringSupported()) {
    if (!bean.isThreadContentionMonitoringEnabled()) {
        bean.setThreadContentionMonitoringEnabled(true);
    }
}
```

`setThreadContentionMonitoringEnabled(true)` is a JVM-wide setting, not scoped to one thread or application class. In production, enforce governance, monitor overhead, and restore configuration per the diagnostic component's ownership. Avoid toggling it repeatedly just to reset metrics.

When disabled, `getBlockedTime()` and `getWaitedTime()` may return `-1`. When re-enabled, timing statistics reset per the API contract; therefore never compare counters before and after mode changes as a continuous series.

## 15. Computing Deltas Properly

When sampling the same **live platform thread** at two points in time, deltas provide useful insight:

```java
long blockedMs0 = first.getBlockedTime();
long blockedMs1 = second.getBlockedTime();

if (blockedMs0 >= 0 && blockedMs1 >= blockedMs0) {
    long deltaMs = blockedMs1 - blockedMs0;
    System.out.println("Extra monitor wait: " + deltaMs + " ms");
}
```

The variables `first` and `second` are two `ThreadInfo` snapshots of the same thread at two timestamps, fetched via `ThreadMXBean.getThreadInfo(...)`. Only compute deltas when monitoring remained enabled, the thread has not terminated, and no reset occurred. Thread IDs may not be permanent identifiers across a process lifetime; attach timestamps and instance IDs when exporting metrics.

Do not label this delta as "`ReentrantLock` wait time" because it only reflects monitor waiting. For other waits, use appropriate events and stacks.

## 16. Detecting Deadlocks with ThreadMXBean

Since Java 6, `findDeadlockedThreads()` finds deadlock cycles among **platform threads** waiting on object monitors or ownable synchronizers. `findMonitorDeadlockedThreads()` only detects cycles on object monitors (available since Java 5).

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

long[] deadlocked = bean.isSynchronizerUsageSupported()
    ? bean.findDeadlockedThreads()
    : bean.findMonitorDeadlockedThreads();

if (deadlocked == null) {
    System.out.println("No supported deadlock cycle detected");
} else {
    boolean monitors = bean.isObjectMonitorUsageSupported();
    boolean synchronizers = bean.isSynchronizerUsageSupported();

    ThreadInfo[] details = bean.getThreadInfo(
        deadlocked, monitors, synchronizers
    );
    for (ThreadInfo info : details) {
        if (info != null) {
            System.out.println(info.getThreadName()
                + " waits for " + info.getLockInfo()
                + "; owner #" + info.getLockOwnerId());
        }
    }
}
```

A `null` result only means **no cycle was detected within API-supported scope at check time**. It does not prove the entire system is deadlock-free. Never use this method for synchronization control flow or invoke it at high frequency.

## 17. Deadlock from Reversed Lock Acquisition Order

Suppose two threads both need monitors A and B:

```text
Thread 1: lock(A) -> lock(B)
Thread 2: lock(B) -> lock(A)

Thread 1 giữ A, đang chờ B.
Thread 2 giữ B, đang chờ A.

          +---------------------+
          |                     v
 Thread 1 ----waits for B----> Thread 2
 Thread 1 <---waits for A----- Thread 2
```

This is a dependency cycle: each thread holds a resource the other needs, so neither can exit its locked region through normal progress. When a thread dump shows this cycle, inspect lock acquisition paths and lock-ordering rules.

The typical fix is enforcing a global acquisition order—e.g., always locking by ascending resource ID—while handling exception/timeout branches so partial locks are never held too long.

## 18. Why Not Conclude Deadlock Just Because Many Threads Are BLOCKED?

A lock held for 2 seconds can put 100 workers into `BLOCKED` simultaneously. If the owner is actively executing and will unlock, that is heavy contention rather than deadlock.

To distinguish them:

1. Capture multiple snapshots spaced at controlled intervals.
2. Compare stacks and lock owners of waiting workers.
3. Check whether the owner changes or makes progress.
4. Use `findDeadlockedThreads()` for locks within supported scope.
5. Cross-reference JFR and latency/throughput metrics.

**Seeing no deadlock cycle** does not mean **there is no problem**. Prolonged lock contention still causes service timeouts and throughput degradation.

## 19. What the Lock Owner Is Doing Is the Crucial Question

When many threads wait on one object, inspecting every waiter usually matters less than inspecting the owner. Use `getLockOwnerId()` to look up the owner's `ThreadInfo`, then read its stack to see which code holds the lock:

| What Owner Is Doing | Likely Root Cause | Remediation Direction |
| --- | --- | --- |
| Database read/write | Critical section contains slow I/O | Move I/O outside lock or revise transaction boundaries |
| HTTP client call | Lock held while awaiting network | Isolate remote calls, add timeouts, design state machine |
| Waiting on `Condition` or latch | Coordinating conditions while holding another resource | Review lock order, wake-up conditions, and dependencies |
| Heavy CPU computation | Overly broad critical section | Narrow scope, immutable snapshots, partition locks |
| Waiting on a second lock | Possible lock chain or cycle | Inspect entire lock-owner graph and acquisition order |

Merely swapping `synchronized` for `ReentrantLock` without reducing lock hold duration rarely resolves the bottleneck.

## 20. ReentrantLock May Not Appear Under BLOCKED

`ReentrantLock` uses synchronization built on `AbstractQueuedSynchronizer`. Waiting threads can be parked and appear as `WAITING`/`TIMED_WAITING`; stacks typically show frames related to `LockSupport.park`, `AbstractQueuedSynchronizer.acquire`, or equivalent methods depending on JDK version.

When `isSynchronizerUsageSupported()` is `true`, held-synchronizer info helps correlate owner relationships. However, not all concurrent primitives represent an owner thread. For instance, waiting in `Semaphore.acquire()` typically reflects permit exhaustion rather than a single "owner".

Never classify all `WAITING` threads as "broken lock waits"; many threads legitimately wait on queues or timers.

## 21. Controlled Monitor Contention Demo

The following example intentionally holds a monitor long enough to observe a waiting worker. The demo uses **platform threads**, two latches to control start and release, and cleans up in `finally`:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.concurrent.CountDownLatch;

public final class MonitorWaitDemo {
    public static void main(String[] args) throws Exception {
        Object guard = new Object();
        CountDownLatch acquired = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        Thread owner = new Thread(() -> {
            synchronized (guard) {
                acquired.countDown();
                try {
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, "demo-owner");

        Thread waiter = new Thread(() -> {
            synchronized (guard) {
                System.out.println("Waiter acquired guard");
            }
        }, "demo-waiter");

        owner.start();
        acquired.await();
        waiter.start();

        try {
            ThreadMXBean bean = ManagementFactory.getThreadMXBean();
            for (int attempt = 0; attempt < 100; attempt++) {
                // Demo dùng threadId() của Java 19+.
                ThreadInfo info = bean.getThreadInfo(waiter.threadId(), 16);
                if (info != null
                        && info.getThreadState() == Thread.State.BLOCKED) {
                    System.out.println("WAITING ON: " + info.getLockInfo());
                    System.out.println("OWNER: " + info.getLockOwnerName());
                    break;
                }
                Thread.sleep(10);
            }
        } finally {
            release.countDown();
            owner.join();
            waiter.join();
        }
    }
}
```

`Thread.sleep(10)` here only spaces **polling observations**, not business synchronization or proving execution order. Snapshots still vary across environments; thread dumps are point-in-time measurements. This demo intentionally blocks while holding a monitor to illustrate the issue—it is **not** a production design pattern.

## 22. From Thread Info to Corrective Action

Once the owner stack is found, fix the root cause:

- **Overly wide critical section:** keep only shared-state mutations inside the lock.
- **I/O inside lock:** perform I/O outside if invariants and business ordering permit.
- **Independent keys:** partition locks per key or use an appropriate concurrent collection.
- **Deadlock:** redesign lock acquisition order, reduce nested locking.
- **Condition wait missing signals:** verify `while` loops, state updates, and `signal`/`signalAll`.
- **Overloaded executor:** evaluate queues, thread pools, and backpressure before blaming monitors.
- **Read-only data:** consider immutable snapshots and safe publication to reduce read locking.

Never remove a lock just to boost throughput if it guards an essential invariant. Fixes must remain correct under contention.

## 23. Multi-Snapshot Workflow

A single thread dump captures one instant; multiple snapshots reveal whether threads are progressing:

```text
t0:  worker-1 BLOCKED -> monitor M, owner thread-9
     thread-9 WAITING -> external response

t1:  worker-1 BLOCKED -> monitor M, owner thread-9
     thread-9 WAITING -> external response

t2:  worker-1 RUNNABLE, monitor M no longer owned by thread-9
```

The case above matches contention caused by an owner holding the lock briefly too long, not deadlock. If the owner still makes no progress across multiple snapshots, widen investigation to I/O timeouts, lock chains, thread starvation, and external JVM resources.

Record timestamps, build versions, JVM uptime, request load, and GC/CPU metrics alongside snapshots to align with the incident window.

## 24. Tooling: jcmd, JMX, and JFR

On modern HotSpot/JDKs, these channels are available:

| Tool | Use When | Notes |
| --- | --- | --- |
| `ThreadMXBean` in-app or via JMX | Need thread state, owner, deadlock detection via standard API | Scoped to **platform threads**, capabilities vary by JVM |
| `jcmd <pid> Thread.print -l` | Need to capture a thread dump while troubleshooting | Commands/tools depend on HotSpot/JDK and attach permissions |
| `jcmd <pid> Thread.dump_to_file ...` | Need dumps including virtual threads on supporting JDKs | Text/JSON formats; does not replace deadlock detectors |
| Java Flight Recorder (JFR) | Need time-series data on contention/park/monitors | Events and thresholds depend on config; carries overhead |
| JDK Mission Control or profiler | Analyze event durations, stacks, lock hot spots | Check version and collection overhead |

Do not enable every profiler continuously in production automatically. Start with lightweight metrics and increase detail under controlled procedures.

## 25. Thread Dump Commands

Example commands on supporting HotSpot/JDKs:

```text
jcmd <pid> Thread.print -l
jcmd <pid> Thread.dump_to_file -format=text threads.txt
jcmd <pid> Thread.dump_to_file -format=json threads.json
```

`Thread.dump_to_file` exists in modern JDKs supporting virtual threads (Java 21+). It reports both platform and virtual threads; format and fields may differ from traditional `Thread.print`. Do not assume `Thread.dump_to_file` output contains the exact same object addresses, monitor details, or deadlock detection as every other dump type.

When processes run inside containers, ensure proper PID/namespace access and attach permissions. Capturing dumps can consume resources or impact performance; perform only under approved operational procedures.

## 26. JFR for Lock Contention

JFR adds a time dimension to thread dumps:

- `jdk.JavaMonitorEnter`: monitor entry contention events (per recording config).
- `jdk.JavaMonitorWait`: wait duration in `Object.wait()`; **distinct** from `BLOCKED` time acquiring a monitor.
- `jdk.ThreadPark`: park events, potentially tied to AQS/`ReentrantLock` or other waits.
- I/O, GC, and CPU events help distinguish lock waits from other slowdowns.

```text
java -XX:StartFlightRecording=filename=lock-wait.jfr,settings=profile -jar app.jar
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark lock-wait.jfr
```

Events may be filtered by duration thresholds and recording settings; seeing zero events does **not** prove zero contention. Use JFR to pinpoint lock hot spots, durations, and stacks over time; use MXBeans to inspect live states and owners. These two views complement each other.

## 27. Important Limitation: Virtual Threads

Virtual threads became a standard feature in Java 21 and remain used in modern Java. Per the `ThreadMXBean` contract, methods like `getAllThreadIds()`, `dumpAllThreads(...)`, and `findDeadlockedThreads()` only observe **platform threads**, not virtual threads. Never infer that no virtual threads are stuck merely because `ThreadMXBean` returns few threads or detects no deadlocks.

For applications using virtual threads:

- Use `jcmd <pid> Thread.dump_to_file -format=text ...` or JSON on supporting JDKs to inspect both platform and virtual threads.
- Use JFR and virtual-thread/park events when supported by the runtime.
- Monitor active requests, deadlines, queues, and resources each virtual thread waits on.
- Check tool specs: virtual-thread dumps do not necessarily carry identical lock metadata and **do not perform automatic deadlock detection**.

Do not treat `ThreadMXBean.getThreadCount()` as the service's total virtual thread count. Do not rely on `findDeadlockedThreads() == null` to rule out all wait cycles involving virtual threads.

## 28. Issues Not Detected by ThreadMXBean

Several stalls/slowdowns fall outside the deadlock detector's scope:

| Scenario | Why It May Go Undetected | Further Investigation Needed |
| --- | --- | --- |
| Thread waiting on a `CountDownLatch` that never reaches zero | Not an object monitor/ownable synchronizer cycle | Stack, state, where `countDown()` is called |
| Thread awaiting network timeout | Waiting on external service, not a lock cycle | Client timeouts, socket metrics, request traces |
| Thread waiting on an exhausted `Semaphore` | No single owner in the `ThreadMXBean` model | Who acquires/releases permits, permit leaks |
| Producer/consumer waiting on a queue | May be valid waiting or lack of progress | Queue depth, consumer health, backpressure |
| Virtual thread waiting/stalled | Outside ThreadMXBean scope | JFR, virtual-thread-capable dumps |
| Starvation without a cycle | Other threads may still progress | Fairness, scheduling, queue latency |

Therefore, deadlock detection is a **single check**, not a complete diagnostic suite for every wait phenomenon.

## 29. Using ThreadMXBean over JMX

`ThreadMXBean` belongs to the platform MBeanServer under the standard ObjectName:

```text
java.lang:type=Threading
```

A monitoring tool can query thread info remotely via JMX if configured and authorized. However:

- Remote JMX must be protected with authentication, TLS, and network policies.
- Thread names, stack traces, and lock owners can expose class names, application structure, and business logic.
- Avoid exposing unauthenticated public JMX ports.
- Operations changing monitoring settings are administrative privileges, not read-only.
- Evaluate effects when multiple systems toggle contention monitoring simultaneously.

Never publish full thread dumps on public dashboards. Retain data for appropriate durations, restrict access, and purge expired data per organizational policy.

## 30. Lock Contention Dashboard Model

A practical dashboard combines aggregate metrics and incident details:

| Metric | Meaning | Notes |
| --- | --- | --- |
| Platform threads by state | Distribution of `RUNNABLE`, `BLOCKED`, `WAITING` | Snapshot, not an exact continuous real-time metric |
| Thread blocked count/time delta | Monitor entry waiting level | Does not cover all lock waits |
| Deadlock detection rate | Any cycles within API scope | Does not cover virtual threads or condition liveness |
| P95/P99 request latency | Business impact | Correlate with spike timestamps |
| Executor active/queue depth | Pool saturation or consumer shortage | Not synonymous with deadlock |
| JFR monitor enter/park duration | Contention hot spots over time | Depends on threshold config |
| CPU, GC, I/O time | Noise or co-occurring causes | Do not blame all latency on locks |

Metrics must carry timestamps and JVM/process instance identifiers. Never sum `getBlockedTime()` across all threads and call it "total request delay": threads can wait concurrently, and the counter accumulates per-thread time.

## 31. Limiting Overhead When Taking Snapshots

Capturing stacks and all lock owners can consume CPU, memory, and internal pauses/synchronization depending on implementation:

- Rate-limit captures; never call `dumpAllThreads(true, true)` per request.
- When only state is needed, use `getThreadInfo(ids, maxDepth)` or lighter calls.
- Only request locked monitors/synchronizers when capabilities support it and diagnostics need it.
- With thousands of threads, avoid streaming huge stack traces into logging pipelines.
- Measure the cost of enabling contention monitoring before keeping it on continuously.
- Use short JFR recordings and proper event thresholds for deep analysis.

In apps with huge virtual thread counts, saving full dumps can generate massive output. Cap retention, size, and collection frequency.

## 32. Scenario A: Overly Broad Monitor

**Symptom:** 50 workers `BLOCKED` at `InventoryService.updateStock`; owner is one thread executing an HTTP call while holding `synchronized (inventory)`.

**Interpretation:** The critical section includes network I/O; one slow call blocks many unrelated requests.

**Fix direction:**

1. Identify which invariants require locking.
2. Move I/O outside the lock if invariants and business order allow.
3. If prior read data is needed, take an immutable snapshot or define explicit state transitions.
4. Set timeouts on external calls.
5. Re-measure latency, contention, and correctness under concurrent load.

Do not fix by deleting `synchronized` hastily: if multi-field invariants lose protection, race bugs can be far harder to diagnose than the original slowdown.

## 33. Scenario B: Two ReentrantLocks Forming a Cycle

**Symptom:** Thread A holds lock on account X and waits for Y; thread B holds lock on Y and waits for X. No requests finish.

**Interpretation:** Circular ownable-synchronizer dependency. On supporting JVMs, `findDeadlockedThreads()` can detect this when both are platform threads.

**Fix direction:** Enforce lock ordering by account key, acquire in ascending order, release in reverse order, and wrap every branch in `try/finally`. If using timeouts on the second lock, release the first lock whenever acquisition fails.

Never resolve this by calling `Thread.stop()` or arbitrarily killing a thread holding shared state; doing so can leave data corrupted.

## 34. Scenario C: Normal WAITING in a Queue

**Symptom:** Hundreds of threads have stacks showing `LinkedBlockingQueue.take()` or `ThreadPoolExecutor.getTask()` in state `WAITING`.

**Interpretation:** Workers may simply be idle awaiting new tasks. That is not deadlock if the service still accepts, enqueues, and processes requests normally.

**Verification:** Check completed task counts, queue depth, active workers, task wait times, and throughput. If the task queue is full while workers stay waiting, investigate enqueue/consumer coordination; an empty queue is completely normal behavior.

## 35. Scenario D: Monitor Wait with Broken Signaling

**Symptom:** A consumer calls `Object.wait()` or `Condition.await()`, yet even after the producer adds data the consumer never wakes up.

**Checks:**

- Did the producer modify the state the consumer checks?
- Was `notify`/`signal` invoked under the right monitor/lock?
- Does the consumer check the condition inside a `while` loop?
- Was a signal missed due to checking the condition outside the lock?
- Did an interrupt/cancellation cause a thread to drop out of the coordination protocol?

Never assume every `WAITING` is a deadlock: this can be a liveness bug in condition signaling rather than a lock-ownership cycle.

## 36. Ordered Troubleshooting Checklist

1. **Record scope:** service, JVM vendor/version, JDK flags, timestamp, request load.
2. **Confirm symptoms:** latency, throughput, timeouts, CPU, GC, I/O, queues.
3. **Take 2–3 thread snapshots:** record timestamps, avoid flooding an overloaded process.
4. **Classify states:** separate monitor `BLOCKED` from legitimate `WAITING`.
5. **Group waiters:** by lock info, owner ID, and top stack frames.
6. **Follow the owner:** inspect what the owner holds, what it is doing, and whether it awaits another lock.
7. **Check deadlocks:** run `findDeadlockedThreads` or fallback per capabilities.
8. **Correlate timeline:** JFR/events, monitor wait deltas, request traces.
9. **Design fix:** shrink critical sections, order locks, fix condition signals, add backpressure.
10. **Verify:** run concurrency tests, benchmark same workload, and re-observe on staging.

Only conclude root cause when stack/owner, timeline, and symptoms consistently explain one another.

## 37. Testing Diagnostics and Fixes

A good test does not create a permanent deadlock that hangs the test suite. Construct controlled contention via `CountDownLatch`, eventually release the lock, and assert business invariants.

Tests to include:

- Two threads concurrently update locked state with zero lost updates.
- One thread holds a lock while another waits; snapshots capture the waiter under controlled timing.
- Exceptions inside critical sections still release locks via `finally`.
- Timeouts/interrupts while awaiting `ReentrantLock` are handled properly.
- Two resources are locked in consistent order across all code paths.
- Producers/consumers miss no signals thanks to `while` condition loops.
- Throughput and P99 after fixes do not regress beyond defined thresholds.

Never use `Thread.sleep()` as proof of concurrent protocol correctness; rely on latches/barriers and verifiable invariants. For hard-to-reproduce races, combine long stress runs, tracing, and suitable race-analysis tools.

## 38. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Equating `WAITING` with deadlock | False alarms on idle queue workers | Inspect stack, blocker, owner, and progress |
| Treating `BLOCKED` as always deadlock | Confuses long contention with cycles | Trace lock-owner graph, run deadlock detector |
| Using `getBlockedTime()` for all lock types | Underestimates `ReentrantLock` wait time | Use JFR `ThreadPark` and proper instrumentation |
| Skipping capability checks | `UnsupportedOperationException` on other JVMs | Check monitor/synchronizer support |
| Ignoring `null` from `getThreadInfo` | Null error when threads terminate | Handle snapshot races |
| Treating `-1` as 0 when monitoring is off | Skewed metrics | Distinguish unavailable from zero |
| Capturing one dump and declaring owner hung | Guesswork without time progression | Capture multiple samples, cross-check JFR |
| Looking only at waiters, not owners | Misses slow critical section | Follow owner ID to owner stack |
| Removing locks to end contention | Introduces data races and broken invariants | Keep proper synchronization boundaries |
| Relying on ThreadMXBean to count virtual threads | Misses virtual-thread workload | Use suitable tools/JFR |
| Calling `Thread.stop()` to break deadlock | Can corrupt shared state | Fix lock ordering and cancellation mechanics |
| Capturing monitoring/dumps too often | High overhead and sensitive data exposure | Limit frequency, permissions, retention |

## 39. Self-Check Practical Exercises

### Exercise 1: BLOCKED State

**Question:** A thread is reported as `BLOCKED`. Is it waiting on `Semaphore.acquire()` or likely waiting to enter `synchronized`?

**Answer:** `BLOCKED` reflects waiting on an object monitor to enter/re-enter `synchronized`. Waiting on a `Semaphore` does not typically appear under the same state mechanism.

### Exercise 2: Finding the Owner

**Question:** A snapshot shows `worker-5` waiting on lock L, owner ID 42. What next?

**Answer:** Locate `ThreadInfo` for ID 42 in the same or nearby snapshot, read its stack and held locks, and follow the owner chain if thread 42 is waiting on another resource.

### Exercise 3: Legitimate WAITING

**Question:** All consumers are `WAITING` on `BlockingQueue.take()`, the queue is empty, and there are no requests. Is this deadlock?

**Answer:** No. This is normally valid waiting for new tasks, provided the system has a working producer mechanism and progresses when data arrives.

### Exercise 4: getBlockedTime Equals -1

**Question:** `getBlockedTime()` returns `-1`. Should dashboards display zero?

**Answer:** No. Contention monitoring may be disabled; display unavailable and check capabilities/monitoring settings.

### Exercise 5: findMonitorDeadlockedThreads

**Question:** Why is `findMonitorDeadlockedThreads()` insufficient when deadlock involves `ReentrantLock`?

**Answer:** It only detects monitor deadlocks. If the JVM supports ownable synchronizers, use `findDeadlockedThreads()` to broaden scope.

### Exercise 6: Virtual Threads

**Question:** A Java 21+ service uses virtual threads; `getAllThreadIds()` returns very few IDs. Can we conclude only a few requests are running?

**Answer:** No. `ThreadMXBean` does not monitor virtual threads. Use virtual-thread-capable dumps, JFR, and request/queue metrics.

### Exercise 7: I/O Holding a Lock

**Question:** The owner thread is waiting on HTTP while holding a monitor, leaving other workers `BLOCKED`. What is a reasonable fix?

**Answer:** Shrink the critical section, move I/O out of the lock where invariants permit, set HTTP timeouts, and re-test correctness/latency.

### Exercise 8: Wait Counters

**Question:** `getBlockedCount()` is high while `getBlockedTime()` is low. Does that mean locks have no impact?

**Answer:** Not necessarily. There may be many very brief waits; compare against P99 latency, throughput, and JFR. Also confirm wait-time monitoring was enabled throughout the analysis window.

## 40. Principles for Modern Java

1. Identify **invariants**, critical sections, and synchronization types the application uses.
2. Use `ThreadMXBean` and `ThreadInfo` to inspect states, stacks, waiters, and owners of platform threads.
3. Distinguish `BLOCKED` on monitors from `WAITING`/`TIMED_WAITING` when parking or awaiting conditions.
4. Read `getLockOwnerId()`, `getLockedMonitors()`, and `getLockedSynchronizers()` when capabilities support them.
5. Enable contention monitoring deliberately; never treat `-1` as zero.
6. Do not use `getBlockedTime()` as general wait time for `ReentrantLock`.
7. Use `findDeadlockedThreads()` to find deadlock cycles within API scope; never treat null as a proof against all deadlocks.
8. Take multiple snapshots and correlate with JFR, request latency, CPU, I/O, and queue metrics.
9. Use `jcmd Thread.dump_to_file` and JFR for virtual threads; do not expect `ThreadMXBean` to list them.
10. Fix the real cause: lock order, critical section scope, I/O, condition signaling, or backpressure.
11. Test races/invariants after fixes and run performance tests under identical workloads.
12. Limit overhead and protect stacks/thread dumps as sensitive operational data.

`ThreadMXBean` pinpoints **who is waiting, what they wait on, and who owns the lock** within platform threads; thread dumps and JFR add time progression and virtual-thread visibility. Diagnostics work best by combining three sources of evidence: **thread state, lock ownership relationships, and business impact**. That distinguishes contention, deadlock, and legitimate waiting before changing code.

## References

- [ThreadMXBean — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [ThreadInfo — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html)
- [MonitorInfo — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MonitorInfo.html)
- [LockInfo — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/LockInfo.html)
- [Java Thread.State — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.State.html)
- [Virtual Threads — Java SE 25 Core Libraries](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html)
- [Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html)
- [jcmd — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
