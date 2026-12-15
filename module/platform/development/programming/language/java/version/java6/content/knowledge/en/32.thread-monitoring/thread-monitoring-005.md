# `findDeadlockedThreads` and Wait-Cycle Detection in Java

## 1. When a Java Application "Freezes": Deadlock or Just Waiting?

An application can stop responding even when CPU usage is low, requests fail to complete, and worker threads remain alive. However, **not every thread in `WAITING` or `BLOCKED` is deadlocked by default**: threads may be waiting on a legitimate lock, waiting for a signal from a queue, waiting on a database, or waiting for other work to finish.

A **deadlock (lock wait cycle)** occurs when threads form a **circular lock-ownership dependency**: A waits for a lock held by B, and B waits for a lock held by A (or a longer cycle). No thread in the cycle can make progress on its own to release the lock it holds.

In Java, the current diagnostic API is:

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
long[] deadlockedIds = bean.findDeadlockedThreads();
~~~

This is a snippet (requiring `import java.lang.management.ThreadMXBean` and `ManagementFactory`). `deadlockedIds` contains the IDs of **platform threads** deadlocked on **object monitors** or **ownable synchronizers**, or **`null`** if no such cycle is detected. It is a **diagnostics** tool—not a deadlock-repair function or a substitute for sound lock design.

This lesson focuses on `ThreadMXBean.findDeadlockedThreads()` within the **Thread Monitoring** topic, covering how to prove a cycle using `ThreadInfo.getLockOwnerId()`, how it differs from `findMonitorDeadlockedThreads()`, its limitations with virtual threads, and runnable Java 21+ examples.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **monitor deadlocks**, **ownable synchronizer deadlocks**, normal contention, and other "hang" symptoms.
2. Call `ManagementFactory.getThreadMXBean()` and properly invoke `findDeadlockedThreads()`.
3. Check `isSynchronizerUsageSupported()` before calling capability-dependent APIs.
4. Interpret `null` when **no cycle is found**, and `UnsupportedOperationException` if synchronizer monitoring is unsupported.
5. Call `getThreadInfo(ids, lockedMonitors, lockedSynchronizers)` to inspect thread names, states, waited-on locks, owner IDs, stacks, and held locks.
6. Draw a **wait-for graph** and prove A → B → A.
7. Avoid jumping to wrong conclusions based solely on `BLOCKED` or `WAITING`.
8. Understand limitations: the API manages platform threads, **does not detect cycles involving virtual threads**, and does not cover all application-layer dependencies.
9. Produce compact diagnostic reports, limit sensitive info, and avoid opening remote JMX ports unnecessarily.
10. Prevent deadlocks through consistent lock ordering, avoiding deep nested locks, and using timeout/cancellation primitives where appropriate.

**Special Note:** Only currently valid knowledge is covered. This lesson uses `Thread.threadId()` and `Thread.ofPlatform()` on **Java 21+** instead of `Thread.getId()` (deprecated since Java 19), although the core `ThreadMXBean` APIs have existed in earlier Java releases and remain supported in Java 17/26.

## 2. Wait-For Graph Model: Which Edges Form a Deadlock?

Treat each **thread** as a vertex. When A is waiting on **a lock owned by B**, draw a directed edge A → B:

~~~text
Thread A --waits for lock held by--> Thread B
Thread B --waits for lock held by--> Thread A

Equivalent wait-for graph:

    A ----> B
    ^       |
    |       v
    +-------+
~~~

When a closed cycle exists, there is an **ownership wait cycle**. In the example:

- A holds lock L1 and requests lock L2.
- B holds lock L2 and requests lock L1.
- A cannot acquire L2 before B releases it; B cannot acquire L1 before A releases it.

With three threads:

~~~text
A owns L1; waits L2 (owned by B)
B owns L2; waits L3 (owned by C)
C owns L3; waits L1 (owned by A)

A -> B -> C -> A
~~~

Deadlocks do not have to involve only 2 threads. `findDeadlockedThreads()` can return IDs of multiple threads belonging to one or more cycles.

### 2.1. Waiting Without a Cycle

~~~text
Thread Owner owns L
Thread Contender wants L

Contender -> Owner
Owner -> (not waiting for a lock held by Contender)
~~~

Here `Contender` may have state `BLOCKED`, yet if `Owner` continues working and releases L, `Contender` proceeds. **There is no cycle**, so there is no deadlock in the lock-ownership graph. The second example in this lesson demonstrates this directly.

### 2.2. Necessary Conditions and Practical Exceptions

Conditions that typically lead to deadlock include mutual exclusion, hold-and-wait, no preemption, and circular wait. In Java, `synchronized` enforces monitor exclusivity; code that holds one lock while acquiring another can create cycles. `ReentrantLock` can suffer the same fate if multiple locks are acquired without a fixed order.

However, **you cannot infer in reverse** that an application unresponsive for 30 seconds must be deadlocked. The cause could be a network timeout, retry storm, thread pool starvation, GC pause, livelock, hung native I/O, a blocking database transaction, or a `CountDownLatch.await()` that is never counted down. `findDeadlockedThreads() == null` only means **no cycle within the API's scope was detected at the moment of inspection**.

## 3. Two Lock Categories Supported by `findDeadlockedThreads`

| Type | Example | Commonly observed thread state | Detectable by `findDeadlockedThreads`? |
| --- | --- | --- | --- |
| **Object monitor** | `synchronized(lock)`, waiting on monitor entry | `BLOCKED` | Yes |
| **Ownable synchronizer** | `ReentrantLock.lock()` | Typically `WAITING` or another state depending on wait point | Yes, when JVM supports ownable synchronizer monitoring |
| `CountDownLatch` | `await()` | `WAITING`/`TIMED_WAITING` | Does not automatically form a detectable ownership edge |
| `Semaphore` | `acquire()` | `WAITING` | Not guaranteed to be detected as an ownable lock |
| `Condition` | `condition.await()` | `WAITING` | Does not automatically create an ownership edge for a cycle |
| `CompletableFuture` | `join()` | `WAITING` | No general JMX lock-owner graph |
| I/O / database / external service | Network/read/transaction wait | Depends on timing/runtime | Outside the monitor/ownable synchronizer cycle guarantee |
| Virtual thread | Can get stuck waiting on locks/resources | Depends on runtime | **Not monitored by this `ThreadMXBean`** |

`java.util.concurrent.locks.AbstractOwnableSynchronizer` is the abstraction that tracks the **exclusive owner** of a synchronizer. `ReentrantLock` is a prime example. Not every synchronization primitive has ownership semantics observable by the JMX detector; in particular, never assume every `LockSupport.park()` call has a clear lock owner.

### 3.1. Monitor Cycle with `synchronized`

~~~java
Object left = new Object();
Object right = new Object();

// Thread A
synchronized (left) {
    synchronized (right) {
        // Work.
    }
}

// Thread B
synchronized (right) {
    synchronized (left) {
        // Work.
    }
}
~~~

This is a **risk-illustration snippet**, not two complete standalone methods. If Thread A already holds `left` and Thread B holds `right` and both request the other lock, cycle A → B → A forms. However, this **does not happen on every run** if the scheduler lets one thread acquire both locks first. The complete runnable example in Section 10 uses `CountDownLatch` to enforce a reliably observable scenario.

### 3.2. `ReentrantLock` Cycle

~~~java
ReentrantLock left = new ReentrantLock();
ReentrantLock right = new ReentrantLock();

// Thread A: left.lock(), then right.lock().
// Thread B: right.lock(), then left.lock().
~~~

This is a conceptual snippet. When A and B hold their first locks and request the second, they can deadlock without any thread having `Thread.State.BLOCKED`. `ReentrantLock.lock()` typically waits by parking and therefore shows `WAITING`. Thus, searching only for `BLOCKED` threads is **insufficient**.

### 3.3. "Ownable Synchronizer" Does Not Mean Every Lock

A thread waiting for a token from a `Semaphore` or a signal from a `CountDownLatch` can block forever, yet there is no **lock-owner thread** represented like `ReentrantLock` for `getLockOwnerId()` to build a wait-for edge. For such liveness failures, inspect application/queue/cancellation logic, thread dumps, dependency graphs, or dedicated observability tools.

## 4. Core API: `ThreadMXBean.findDeadlockedThreads()`

JDK signature:

~~~java
long[] findDeadlockedThreads()
~~~

Current Javadoc specifies that this method finds **cycles of platform threads** waiting to acquire an `object monitor` or `ownable synchronizer`.

**Return value:**

- `long[]`: IDs of platform threads participating in detected cycles.
- `null`: **no** deadlocked platform threads per the detector at call time.
- `UnsupportedOperationException`: the JVM **does not support monitoring of ownable synchronizer usage**.
- This is a **potentially expensive diagnostic operation**; do not invoke it unboundedly on every request.

### 4.1. Safe Invocation with Fallback

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

long[] ids;
if (bean.isSynchronizerUsageSupported()) {
    ids = bean.findDeadlockedThreads();
} else {
    ids = bean.findMonitorDeadlockedThreads();
}
~~~

This is a method snippet in code with access to JVM metrics. When ownable synchronizer usage is unsupported, the fallback detects **monitor cycles only**; do not report "there are no deadlocks at all" if the fallback returns `null`.

### 4.2. Do Not Confuse `null` with an Empty Array

~~~java
if (ids == null || ids.length == 0) {
    System.out.println("No supported lock cycle detected");
}
~~~

Standard Javadoc specifies `null` when no deadlocked threads exist. Also accepting an empty array makes adapter/tooling code more defensive. **Never** access `ids.length` before null-checking.

Do not rely on **ID ordering** in the returned array to infer edge order; inspect `ThreadInfo.getLockOwnerId()` to determine ownership edges. A single detector call can return multiple cycles; group them if you want per-cycle reporting.

### 4.3. Why Doesn't the Detector Fix Deadlocks?

A deadlock on monitors or standard `ReentrantLock.lock()` **has no safe external JMX "unlock" call**. The JVM is only reporting platform thread IDs and the lock graph.

Do not use `Thread.stop()`, `Thread.suspend()`, or forced release/`Unsafe` tricks to "rescue" a program: forced termination/legacy methods can break invariants and leave data inconsistent. Operational actions should focus on gathering evidence, shedding traffic, controlled restarts, or recovering state via system-defined transaction/idempotency mechanisms.

## 5. Comparing `findDeadlockedThreads` and `findMonitorDeadlockedThreads`

| Criterion | `findDeadlockedThreads()` | `findMonitorDeadlockedThreads()` |
| --- | --- | --- |
| Object monitors (`synchronized`) | Yes | Yes |
| Ownable synchronizers (`ReentrantLock`) | Yes, if supported | **No** |
| Virtual thread visibility | No | No |
| Return value | IDs or `null` | IDs or `null` |
| Requires `isSynchronizerUsageSupported()` | Yes, to know whether callable | Not needed for monitor-only detection |
| When synchronizer monitoring is unsupported | May throw `UnsupportedOperationException` | Still usable for finding monitor cycles |
| Purpose | Broader lock-owner cycle detection | Monitor-only cycle detection |
| Automatic lock repair | No | No |

`findMonitorDeadlockedThreads` is **not deprecated** and remains current; it is useful when the runtime lacks ownable synchronizer monitoring or when you explicitly want to classify monitor-only cycles. In the demo, the monitor detector returns the IDs of the two `synchronized` threads while **omitting** the `ReentrantLock` pair, whereas the general detector catches both pairs.

### 5.1. Check JVM Capabilities Before Requesting Lock Details

~~~java
boolean monitorDetails = bean.isObjectMonitorUsageSupported();
boolean synchronizerDetails = bean.isSynchronizerUsageSupported();

ThreadInfo[] details = bean.getThreadInfo(
        ids, monitorDetails, synchronizerDetails);
~~~

These two flags control whether `getThreadInfo` collects **lists of owned locks**. Passing `true` for an unsupported kind can throw `UnsupportedOperationException`. Do not confuse `isObjectMonitorUsageSupported()` with answering "is there a deadlock?"; it only indicates whether the runtime can supply monitor-usage ownership details.

## 6. `ThreadInfo`: From IDs to Cycle Proof

`ThreadMXBean` returns IDs, which alone do not explain why the app froze. `ThreadInfo` describes states and locks at snapshot time.

~~~java
ThreadInfo[] infos =
        bean.getThreadInfo(ids, true, true);
~~~

This snippet is only safe if the JVM supports **both** object monitor and ownable synchronizer usage; otherwise use flags from `isObjectMonitorUsageSupported()` and `isSynchronizerUsageSupported()` as shown above.

| `ThreadInfo` method | Return type | Usage |
| --- | --- | --- |
| `getThreadId()` | `long` | Thread identifier in the snapshot |
| `getThreadName()` | `String` | Thread name for reporting |
| `getThreadState()` | `Thread.State` | `BLOCKED`, `WAITING`, ... |
| `getLockInfo()` | `LockInfo` or `null` | Lock the thread is waiting on |
| `getLockName()` | String representation of lock if any | Diagnostic display |
| `getLockOwnerId()` | Owner ID or `-1` | **Edge A → B** in the wait-for graph |
| `getLockOwnerName()` | Owner name if any | More readable than raw ID |
| `getStackTrace()` | `StackTraceElement[]` | Code location where waiting |
| `getLockedMonitors()` | `MonitorInfo[]` | Owned object monitors, when requested |
| `getLockedSynchronizers()` | `LockInfo[]` | Owned ownable synchronizers, when requested |

**Important:** `getLockOwnerId() == -1` means the owner of the waited-on lock is unknown or none exists; never invent an edge A → B from the lock name or stack trace. `getLockInfo()` may be `null` if the thread is not waiting on a relevant lock. `ThreadInfo` is a snapshot: a thread can terminate or change state between detection and `getThreadInfo`; for dead IDs, the entry can be `null`.

### 6.1. Proving a Cycle from Edges

For a deadlocked pair:

~~~text
ThreadInfo A: threadId=101, lockOwnerId=102, waitingFor=L2
ThreadInfo B: threadId=102, lockOwnerId=101, waitingFor=L1
~~~

These are **illustrative IDs**, not fixed output. From this:

~~~text
101 -> 102 -> 101
~~~

forms a cycle. State info such as `BLOCKED`/`WAITING` helps identify the lock type, but the decisive proof is the **ownership edges**.

### 6.2. Distinguish Owned Locks from Waited-On Locks

A thread can:

- **Own** multiple monitors/synchronizers, recorded in `getLockedMonitors()`/`getLockedSynchronizers()`.
- **Wait** to acquire another lock, recorded in `getLockInfo()`.
- Have `getLockOwnerId()` pointing to the thread that **owns** the waited-on lock.

Never build a graph from one thread's `lockedMonitors` and assume every thread referencing that monitor object is waiting on each other. Always connect **waiter → owner**.

### 6.3. Bounded Stack Traces and Data Protection

To view stack frames:

~~~java
StackTraceElement[] frames = info.getStackTrace();
for (int n = 0; n < Math.min(frames.length, 5); n++) {
    System.out.println("  at " + frames[n]);
}
~~~

`info` is an obtained `ThreadInfo`. In production, thread names and stacks can contain tenant names, internal paths, code structure, or business data. Output only to authorized logging/monitoring systems, and limit frame count and retention.

### 6.4. `ThreadInfo.getThreadId()` vs. `Thread.getId()`

`ThreadInfo.getThreadId()` remains the **supported API** for snapshot IDs. By contrast, `Thread.getId()` was **deprecated in Java 19**; Java 21+ examples use `Thread.threadId()` (`final`, since Java 19). That keeps the sample code free of deprecated APIs.

## 7. Critical Limitation in Java 21–26: Virtual Threads

Java 21 made virtual threads an official feature. **`ThreadMXBean` does not support managing or monitoring virtual threads** per Java SE 26 Javadoc; `findDeadlockedThreads()` and `findMonitorDeadlockedThreads()` only detect cycles **entirely within platform threads**. **Cycles containing a virtual thread are not found by these methods.**

This means:

- `findDeadlockedThreads() == null` **cannot** prove an application using virtual threads has no deadlock.
- `ThreadMXBean`'s `getAllThreadIds()`/`getThreadInfo(id)` exclude virtual threads.
- A virtual thread waiting on a lock held by a platform thread, while the platform thread waits on a condition controlled by the virtual thread, can cause a liveness failure **beyond this API's automatic detection**.
- Use other thread dump and observability tools to investigate, especially for virtual-thread-heavy workloads.

### 7.1. `jcmd Thread.dump_to_file` Helps Inspect Virtual Threads

Oracle Java SE 26 documentation describes `jcmd` thread dump files containing **both platform and virtual threads**. Against an authorized PID:

~~~sh
jcmd <pid> Thread.dump_to_file -format=json <secure-diagnostic-file>
~~~

This is **illustrative syntax**; `<pid>` and `<secure-diagnostic-file>` are operator-supplied placeholders. It requires the JDK tool, appropriate process permissions, and a protected destination path.

**Do not confuse:** a `Thread.dump_to_file` dump **does not run a deadlock detection algorithm**, even though it includes thread and lock information for analysis. Nor is it **a strictly consistent global snapshot**: threads can change state during the dump. Never claim a single dump file suffices to prove every liveness issue.

### 7.2. How Does `jcmd Thread.print -l` Differ?

The JDK provides:

~~~sh
jcmd <pid> Thread.print -l
~~~

This command reports platform threads and mounted virtual threads along with synchronization details depending on options/JDK. For virtual threads, Oracle guidance recommends `Thread.dump_to_file` for broader coverage. Do not invoke `jcmd` automatically in demos since it is an out-of-process operation and can access sensitive system information; this lesson only documents the syntax for authorized environments.

## 8. What `findDeadlockedThreads` Cannot Conclude

| Symptom | Can detector return `null`? | Alternative investigation path |
| --- | --- | --- |
| Platform-thread deadlock on intrinsic monitors | Usually detected if cycle exists and VM supports | `ThreadInfo` owner graph |
| Platform-thread deadlock on `ReentrantLock` | Detected when ownable monitoring is supported | `ThreadInfo`/`getLockedSynchronizers` |
| A thread `BLOCKED` waiting on a lock that will be released | Yes, because there is no cycle | Check owner graph and forward progress |
| Threads `WAITING` on a `CountDownLatch` that never counts down | Yes | Latch lifecycle, thread dump, app-level dependencies |
| Thread pool starvation due to tasks awaiting other tasks in the same pool | Yes | Executor queue, active counts, task graph |
| Futures waiting cyclically at the application layer | Yes | `CompletableFuture`/task orchestration dependency graph |
| Leaked `Semaphore` permits | Yes | Semaphore/queue instrumentation |
| Remote DB transaction deadlock | Yes | DB deadlock reports, transaction/lock views |
| I/O waiting indefinitely without timeout | Yes | Network/file timeouts and thread traces |
| Livelock, consuming CPU without progressing | Yes | CPU profiling, progress counters |
| Cycle involving a virtual thread | **Not detected** by `ThreadMXBean` | Virtual-thread dump, application-level analysis |
| App crashed / JVM unreachable | Cannot be invoked | Crash logs / OS / JVM tools |

Other primitives also produce `WAITING` or `TIMED_WAITING` without a corresponding owner edge. This API targets **lock ownership cycles**, not every possible cause of stalled progress.

## 9. Choosing Java 21+ for the Runnable Example

Two APIs used in the complete source:

- `Thread.threadId()` — introduced in Java 19, replacing deprecated `Thread.getId()`.
- `Thread.ofPlatform().daemon().name(...).unstarted(...)` — current builder for **platform threads**, clearly distinguished from virtual threads, usable on Java 21+.

`ThreadMXBean.findDeadlockedThreads()` has existed since Java 6 and remains supported; the examples target Java 21+ **to avoid deprecated APIs** and accurately reflect modern platform thread semantics. If you must maintain Java 17 source compatibility, adjust thread creation and ID reading to Java 17 APIs; do not copy `Thread.threadId()` into `javac --release 17`, as Java 17 lacks that method.

Compile commands used here:

~~~sh
javac --release 21 DeadlockCycleDemo.java
java DeadlockCycleDemo
~~~

This is an **intentional deadlock exercise**; run only in an isolated test JVM. The source uses **daemon platform threads** so the process still exits after printing results. Never put deadlock-creation code into a real service.

## 10. Program #1: Reproducing Monitor and `ReentrantLock` Cycles

### 10.1. Deterministic Test Design Without Relying on Scheduler Luck

`DeadlockCycleDemo.java` performs the following:

1. Creates `monitor-A` and `monitor-B`: each thread acquires a different monitor first.
2. Uses `CountDownLatch monitorHeld` to ensure **both hold their first lock**.
3. Only then releases `monitorGo` so both request the second monitor → cycle.
4. Polls `findMonitorDeadlockedThreads()` with a finite deadline, verifying the **exact pair of IDs** rather than relying on total JVM thread count.
5. Checks `isSynchronizerUsageSupported()`; if `false`, explains ownable-synchronizer detection cannot be tested.
6. Creates `reentrant-A` and `reentrant-B` with two `ReentrantLock` instances and similar latches.
7. Polls `findDeadlockedThreads()`, confirming all **four IDs** from both cycles appear.
8. Verifies `findMonitorDeadlockedThreads()` excludes the `ReentrantLock`-only pair.
9. Calls `getThreadInfo(ids, monitorSupported, synchronizerSupported)` and verifies `getLockOwnerId()` forms **two 2-cycles**.
10. Verifies the monitor pair is `BLOCKED` and the lock pair is `WAITING` on the test JVM.
11. Inspects locked monitors/synchronizers when supported by the JVM.
12. Creates only **daemon platform threads**, allowing the test app to exit even though they are deadlocked.

**Stability note:** The `BLOCKED`/`WAITING` thread states were observed on HotSpot/JDK 24 during testing; when building production monitoring, rely on `getLockOwnerId` and the detector rather than trusting state names alone. Polling uses timeouts so the program never hangs forever if the JVM fails to finish setup.

### 10.2. Full Code: `DeadlockCycleDemo.java`

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

public final class DeadlockCycleDemo {
    private static void check(boolean ok, String detail) {
        if (!ok) throw new AssertionError(detail);
    }

    private static void await(CountDownLatch latch) {
        try {
            if (!latch.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Timed out at setup gate");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted setup", ex);
        }
    }

    private static Thread monitorWorker(
            String name, Object first, Object second,
            CountDownLatch held, CountDownLatch go) {
        Thread thread = Thread.ofPlatform().daemon().name(name)
                .unstarted(() -> {
                    synchronized (first) {
                        held.countDown();
                        await(go);
                        synchronized (second) {
                            throw new AssertionError("unreachable");
                        }
                    }
                });
        thread.start();
        return thread;
    }

    private static Thread lockWorker(
            String name, ReentrantLock first, ReentrantLock second,
            CountDownLatch held, CountDownLatch go) {
        Thread thread = Thread.ofPlatform().daemon().name(name)
                .unstarted(() -> {
                    first.lock();
                    try {
                        held.countDown();
                        await(go);
                        second.lock();
                        try {
                            throw new AssertionError("unreachable");
                        } finally {
                            second.unlock();
                        }
                    } finally {
                        first.unlock();
                    }
                });
        thread.start();
        return thread;
    }

    private static boolean containsAll(long[] ids, long... targets) {
        if (ids == null) return false;
        for (long target : targets) {
            if (Arrays.stream(ids).noneMatch(id -> id == target)) {
                return false;
            }
        }
        return true;
    }

    private static long[] awaitDetected(
            ThreadMXBean bean, boolean onlyMonitors, long... targets)
            throws Exception {
        long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(5);
        do {
            long[] found = onlyMonitors
                    ? bean.findMonitorDeadlockedThreads()
                    : bean.findDeadlockedThreads();
            if (containsAll(found, targets)) {
                return found;
            }
            Thread.sleep(15);
        } while (System.nanoTime() < deadline);
        throw new AssertionError("Expected cycle not detected");
    }

    private static void checkOwnerPair(
            Map<Long, ThreadInfo> info, Thread left, Thread right) {
        ThreadInfo a = info.get(left.threadId());
        ThreadInfo b = info.get(right.threadId());
        check(a != null && b != null, "Missing ThreadInfo");
        check(a.getLockOwnerId() == right.threadId()
                && b.getLockOwnerId() == left.threadId(),
                "No two-way owner cycle");
        check(a.getLockInfo() != null && b.getLockInfo() != null,
                "Missing waited-on LockInfo");
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        System.out.println("ThreadMXBean acquired: true");

        Object monitorA = new Object();
        Object monitorB = new Object();
        CountDownLatch monitorHeld = new CountDownLatch(2);
        CountDownLatch monitorGo = new CountDownLatch(1);
        Thread ma = monitorWorker(
                "monitor-A", monitorA, monitorB, monitorHeld, monitorGo);
        Thread mb = monitorWorker(
                "monitor-B", monitorB, monitorA, monitorHeld, monitorGo);
        await(monitorHeld);
        System.out.println(
                "Both monitor threads hold first lock: true");
        monitorGo.countDown();
        awaitDetected(bean, true, ma.threadId(), mb.threadId());
        System.out.println("Monitor-only cycle detected: true");

        if (!bean.isSynchronizerUsageSupported()) {
            System.out.println(
                    "Ownable synchronizer monitoring unavailable: true");
            System.out.println(
                    "Monitor deadlock remains observable: true");
            return;
        }
        System.out.println(
                "Ownable synchronizer monitoring supported: true");
        awaitDetected(bean, false, ma.threadId(), mb.threadId());
        System.out.println(
                "General detector includes monitor cycle: true");

        ReentrantLock lockA = new ReentrantLock();
        ReentrantLock lockB = new ReentrantLock();
        CountDownLatch locksHeld = new CountDownLatch(2);
        CountDownLatch lockGo = new CountDownLatch(1);
        Thread la = lockWorker(
                "reentrant-A", lockA, lockB, locksHeld, lockGo);
        Thread lb = lockWorker(
                "reentrant-B", lockB, lockA, locksHeld, lockGo);
        await(locksHeld);
        System.out.println(
                "Both ReentrantLock threads hold first lock: true");
        lockGo.countDown();
        long[] all = awaitDetected(bean, false,
                ma.threadId(), mb.threadId(),
                la.threadId(), lb.threadId());
        System.out.println(
                "General detector finds both cycles: true");

        long[] monitorsOnly = bean.findMonitorDeadlockedThreads();
        check(containsAll(
                monitorsOnly, ma.threadId(), mb.threadId())
                && Arrays.stream(monitorsOnly)
                        .noneMatch(id ->
                                id == la.threadId()
                                || id == lb.threadId()),
                "Monitor-only detector included ReentrantLock pair");
        System.out.println(
                "Monitor-only detector excludes ReentrantLock cycle: true");

        long[] ids = {
                ma.threadId(), mb.threadId(),
                la.threadId(), lb.threadId()
        };
        boolean withMonitors =
                bean.isObjectMonitorUsageSupported();
        ThreadInfo[] infos = bean.getThreadInfo(
                ids, withMonitors, true);
        Map<Long, ThreadInfo> byId = new HashMap<>();
        for (ThreadInfo info : infos) {
            check(info != null, "Deadlocked thread vanished");
            byId.put(info.getThreadId(), info);
        }
        checkOwnerPair(byId, ma, mb);
        checkOwnerPair(byId, la, lb);
        System.out.println(
                "ThreadInfo owner edges form two 2-cycles: true");

        check(byId.get(ma.threadId()).getThreadState()
                        == Thread.State.BLOCKED
                && byId.get(mb.threadId()).getThreadState()
                        == Thread.State.BLOCKED,
                "Unexpected monitor state");
        System.out.println(
                "Monitor pair state is BLOCKED: true");

        check(byId.get(la.threadId()).getThreadState()
                        == Thread.State.WAITING
                && byId.get(lb.threadId()).getThreadState()
                        == Thread.State.WAITING,
                "Unexpected ReentrantLock state");
        System.out.println(
                "ReentrantLock pair state is WAITING: true");

        check(byId.get(la.threadId())
                        .getLockedSynchronizers().length > 0
                && byId.get(lb.threadId())
                        .getLockedSynchronizers().length > 0,
                "Owned synchronizers not captured");
        System.out.println(
                "Owned synchronizers captured: true");

        if (withMonitors) {
            check(byId.get(ma.threadId())
                            .getLockedMonitors().length > 0
                    && byId.get(mb.threadId())
                            .getLockedMonitors().length > 0,
                    "Owned monitors not captured");
            System.out.println(
                    "Owned object monitors captured: true");
        } else {
            System.out.println(
                    "Object monitor lock inventory unavailable: true");
        }

        check(all.length >= 4, "Too few deadlocked threads");
        check(ma.isDaemon() && mb.isDaemon()
                && la.isDaemon() && lb.isDaemon(),
                "Demo deadlocked non-daemon threads");
        System.out.println(
                "Deadlock demo threads are daemon: true");
        System.out.println(
                "No force-stop or unsafe unlock attempted: true");
    }
}
~~~

### 10.3. Compiling and Tested Output

Save as `DeadlockCycleDemo.java`:

~~~sh
javac --release 21 DeadlockCycleDemo.java
java DeadlockCycleDemo
~~~

**Compiled and executed in practice on JDK 24, on a JVM supporting ownable synchronizer + object monitor usage. Exact 15-line stdout:**

~~~text
ThreadMXBean acquired: true
Both monitor threads hold first lock: true
Monitor-only cycle detected: true
Ownable synchronizer monitoring supported: true
General detector includes monitor cycle: true
Both ReentrantLock threads hold first lock: true
General detector finds both cycles: true
Monitor-only detector excludes ReentrantLock cycle: true
ThreadInfo owner edges form two 2-cycles: true
Monitor pair state is BLOCKED: true
ReentrantLock pair state is WAITING: true
Owned synchronizers captured: true
Owned object monitors captured: true
Deadlock demo threads are daemon: true
No force-stop or unsafe unlock attempted: true
~~~

If the JVM does not support ownable synchronizer monitoring, the demo **stops early after the monitor cycle** with two fallback lines instead. Do not require this exact 15-line output across every JVM; the monitor/`ReentrantLock` state assertions were tested against the JDK/VM noted above.

### 10.4. Stage-by-Stage Analysis

**Monitor stage:** Both `monitor-A` and `monitor-B` must acquire their first lock before `monitorGo.countDown()`. Once the gate opens, each tries to enter the monitor held by the other. `findMonitorDeadlockedThreads()` finds the cycle without depending on scheduler luck.

**Ownable synchronizer stage:** `ReentrantLock.lock()` records an exclusive owner and waits via the synchronizer mechanism. `findDeadlockedThreads()` detects both the two monitor-deadlocked threads and the two `ReentrantLock`-deadlocked threads. The monitor-only detector ignores the `ReentrantLock` pair.

**Owner graph:** `getThreadInfo` returns snapshots; `checkOwnerPair` checks `A.getLockOwnerId() == B.threadId()` and vice versa for both pairs. That is stronger evidence than merely saying "two threads are `WAITING`".

**Locked inventories:** `getLockedMonitors()`/`getLockedSynchronizers()` show which locks threads own; this differs from `getLockInfo()`, which is the lock being waited on.

**Daemon setup:** The intentionally deadlocked threads are daemon platform threads so the learning program **does not keep the process alive forever**. A daemon thread can still hold locks while the JVM is running; this is not a deadlock-handling technique for real apps. Never put this logic in a server.

**No force-unlock:** `synchronized` monitors are only released when exiting the block, while `ReentrantLock` must be unlocked by its owner per semantics. A deadlock cannot simply be "rescued" from the `main` thread; the lesson emphasizes prevention and diagnosis.

## 11. Program #2: A `BLOCKED` Thread That Is **Not Deadlocked**

The example `ContentionIsNotDeadlockDemo.java` creates a very common scenario: an `owner` thread enters `synchronized(lock)`, and a `contender` thread tries to enter the same monitor and becomes `BLOCKED`.

Main thread:

1. Uses `CountDownLatch ownerEntered` to ensure `owner` holds the monitor.
2. Starts `contender` and waits for it to begin.
3. Polls `ThreadMXBean.getThreadInfo(contender.threadId(), 10)` until `BLOCKED` is confirmed.
4. Verifies `getLockOwnerId() == owner.threadId()`.
5. Calls both the monitor-only detector and general detector (if supported): **no cycle contains both IDs**.
6. `finally` opens `permitRelease`: `owner` exits `synchronized`, `contender` acquires the monitor and exits.
7. Joins with a timeout and confirms both threads terminate.

Diagram:

~~~text
Contender --waits for L--> Owner
Owner --waiting for release signal from main--> Main
Main --does not hold L--> releases signal

No owner-lock cycle; Contender eventually proceeds.
~~~

**Do not misinterpret:** `owner` is `WAITING` on a latch controlled by `main`, yet it is not waiting on a lock owned by `contender`. The condition for a deadlock **in the lock-owner graph** does not occur.

### 11.1. Full Code: `ContentionIsNotDeadlockDemo.java`

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class ContentionIsNotDeadlockDemo {
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static void await(CountDownLatch latch) {
        try {
            if (!latch.await(4, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Latch deadline");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(ex);
        }
    }

    private static boolean includes(long[] ids, long target) {
        return ids != null &&
                Arrays.stream(ids).anyMatch(id -> id == target);
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        Object lock = new Object();
        CountDownLatch ownerEntered = new CountDownLatch(1);
        CountDownLatch permitRelease = new CountDownLatch(1);
        CountDownLatch contenderStarted = new CountDownLatch(1);

        Thread owner = Thread.ofPlatform().name("one-lock-owner")
                .unstarted(() -> {
                    synchronized (lock) {
                        ownerEntered.countDown();
                        await(permitRelease);
                    }
                });
        Thread contender = Thread.ofPlatform()
                .name("one-lock-contender")
                .unstarted(() -> {
                    contenderStarted.countDown();
                    synchronized (lock) {
                        // This succeeds when owner releases it.
                    }
                });

        owner.start();
        await(ownerEntered);
        contender.start();
        await(contenderStarted);

        try {
            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(4);
            ThreadInfo waitingInfo;
            do {
                waitingInfo = bean.getThreadInfo(
                        contender.threadId(), 10);
                if (waitingInfo != null
                        && waitingInfo.getThreadState()
                                == Thread.State.BLOCKED) {
                    break;
                }
                Thread.sleep(10);
            } while (System.nanoTime() < deadline);

            check(waitingInfo != null
                    && waitingInfo.getThreadState()
                            == Thread.State.BLOCKED,
                    "Contender not observed BLOCKED");
            System.out.println("Contender is BLOCKED: true");

            check(waitingInfo.getLockOwnerId()
                            == owner.threadId(),
                    "Incorrect monitor owner");
            System.out.println(
                    "Owner edge contender -> owner: true");

            long[] monitorCycles =
                    bean.findMonitorDeadlockedThreads();
            check(!includes(
                        monitorCycles, owner.threadId())
                    && !includes(
                        monitorCycles, contender.threadId()),
                    "False positive monitor deadlock");
            System.out.println(
                    "No monitor deadlock in the pair: true");

            if (bean.isSynchronizerUsageSupported()) {
                long[] allCycles =
                        bean.findDeadlockedThreads();
                check(!includes(
                            allCycles, owner.threadId())
                        && !includes(
                            allCycles, contender.threadId()),
                        "False positive generalized deadlock");
                System.out.println(
                    "No general deadlock in the pair: true");
            } else {
                System.out.println(
                    "General detector unavailable: true");
            }
        } finally {
            permitRelease.countDown();
        }

        owner.join(4000);
        contender.join(4000);
        check(!owner.isAlive() && !contender.isAlive(),
                "Threads did not finish after lock release");
        System.out.println(
                "Both threads terminate after release: true");
        System.out.println(
                "No deadlock was intentionally created: true");
    }
}
~~~

### 11.2. Running and Stdout

~~~sh
javac --release 21 ContentionIsNotDeadlockDemo.java
java ContentionIsNotDeadlockDemo
~~~

**Compiled and executed on JDK 24. 6-line stdout:**

~~~text
Contender is BLOCKED: true
Owner edge contender -> owner: true
No monitor deadlock in the pair: true
No general deadlock in the pair: true
Both threads terminate after release: true
No deadlock was intentionally created: true
~~~

On a JVM without ownable synchronizer monitoring, the fourth line becomes `General detector unavailable: true` instead of checking `findDeadlockedThreads()`. Both threads are still released via `finally`.

### 11.3. Key Takeaway

This is an example of **valid contention**:

- `BLOCKED` simply indicates a thread has not yet entered the monitor.
- `getLockOwnerId()` identifies the thread holding the monitor.
- There is no ownership edge returning from `Owner` to `Contender`.
- Once `Owner` releases the monitor, `Contender` finishes normally.
- The detector does not classify the pair as deadlocked.

Do not raise **deadlock** alerts for every thread in `BLOCKED`. In monitoring systems, alert on **long contention** or high latency as a distinct problem category; accurate alert naming prevents misdirected investigations.

## 12. Program #3: A Deadlock Reporting Tool That Creates No Locks

The previous two examples constructed lock scenarios for learning. When deploying inside an application/service, **never intentionally create deadlocks**. The small program `ThreadDeadlockReport.java` only reads `ThreadMXBean` of the running JVM.

It:

1. Determines ownable synchronizer monitoring support.
2. Calls `findDeadlockedThreads()` or falls back to `findMonitorDeadlockedThreads()`.
3. If no cycle is found, prints the result and detection coverage.
4. If cycles exist, sorts the IDs for stable output and fetches `ThreadInfo` with lock inventory when supported.
5. Prints `threadId`, thread name, state, `ownerId`, waited-on lock, and counts of held monitors/synchronizers.
6. If `--stacks` is passed, prints up to **5 stack frames/thread**.
7. Does not mutate threads, unlock anything, or open a remote JMX connector.

**Limitation:** It inspects **the current JVM**. Running it as a new standalone process will not observe deadlocks in another JVM. To diagnose another JVM, run diagnostics inside that process, use **secured** remote JMX, or use authorized JVM tools.

### 12.1. Source: `ThreadDeadlockReport.java`

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;

public final class ThreadDeadlockReport {
    public static void main(String[] args) {
        if (args.length > 1
                || (args.length == 1
                && !"--stacks".equals(args[0]))) {
            System.err.println(
                    "Usage: java ThreadDeadlockReport [--stacks]");
            System.exit(2);
        }

        ThreadMXBean bean =
                ManagementFactory.getThreadMXBean();
        boolean synchronizers =
                bean.isSynchronizerUsageSupported();
        boolean monitors =
                bean.isObjectMonitorUsageSupported();

        long[] deadlocked = synchronizers
                ? bean.findDeadlockedThreads()
                : bean.findMonitorDeadlockedThreads();

        if (deadlocked == null || deadlocked.length == 0) {
            System.out.println(
                    "No platform-thread lock cycle detected.");
            System.out.println("Coverage: monitor"
                    + (synchronizers
                            ? " + ownable synchronizers"
                            : " only"));
            return;
        }

        Arrays.sort(deadlocked);
        ThreadInfo[] infos = bean.getThreadInfo(
                deadlocked, monitors, synchronizers);
        System.out.println(
                "Platform threads in lock cycles: "
                + deadlocked.length);

        for (int i = 0; i < deadlocked.length; i++) {
            ThreadInfo info = infos[i];
            if (info == null) {
                System.out.println(
                        "id=" + deadlocked[i]
                        + " vanished before details read");
                continue;
            }
            System.out.println(
                    "id=" + info.getThreadId()
                    + " name=" + info.getThreadName()
                    + " state=" + info.getThreadState()
                    + " ownerId=" + info.getLockOwnerId()
                    + " waitingFor=" + info.getLockInfo()
                    + " ownedMonitors="
                    + info.getLockedMonitors().length
                    + " ownedSynchronizers="
                    + info.getLockedSynchronizers().length);

            if (args.length == 1) {
                StackTraceElement[] frames =
                        info.getStackTrace();
                for (int n = 0;
                        n < Math.min(5, frames.length); n++) {
                    System.out.println("  at " + frames[n]);
                }
            }
        }
        System.out.println(
                "This is a diagnostic snapshot, not a recovery action.");
    }
}
~~~

### 12.2. Compiling and Output in a Normal JVM

~~~sh
javac --release 21 ThreadDeadlockReport.java
java ThreadDeadlockReport
~~~

In a clean test JVM with no lock deadlock, **verified exact stdout**:

~~~text
No platform-thread lock cycle detected.
Coverage: monitor + ownable synchronizers
~~~

If the JVM does not support ownable synchronizers, the second line becomes `Coverage: monitor only`.

In a deadlocked JVM, the output is **non-deterministic**: it depends on actual IDs, thread names, locks, and call stacks. The program may print:

~~~text
Platform threads in lock cycles: <number>
id=<thread-id> name=<thread-name> state=<state> ownerId=<owner-id> waitingFor=<lock-info> ownedMonitors=<count> ownedSynchronizers=<count>
This is a diagnostic snapshot, not a recovery action.
~~~

This is a **placeholder template**, not stdout copied from a user's machine. IDs, lock info, and call stacks cannot be predicted. Run with `--stacks` when code locations are needed, and avoid emitting stack traces publicly at all times.

### 12.3. Separate Diagnosis from Remediation

A report showing a wait cycle is evidence to identify code acquiring locks out of order, not a trigger to forcibly release every lock. Production apps should collect **a few** snapshots with timestamps and revision metadata, then fix the program and deploy a patch—never invoke a hidden external force-unlock API.

## 13. Designing Production Monitoring Tools

### 13.1. Purpose-Driven Polling

`ThreadMXBean.findDeadlockedThreads()` is a **potentially expensive diagnostic operation**. Never call it after every HTTP request or every log statement. If an app needs a watchdog, pick a reasonable interval per SLO—for example, triggered when lack of progress is detected, with backoff and rate limiting; never declare a single fixed frequency right for every JVM.

Policy suggestions:

- Normal operation: monitor request latency, queue depth, thread count, and stuck request count.
- On hang alerts or rising wait times: trigger a bounded deadlock scan.
- If IDs are found: persist timestamp, thread IDs/names, owner edges, top stack frames, and redacted lock details.
- If `null`: check timeouts, contention, starvation, remote dependencies, GC, and virtual threads rather than declaring the system healthy.
- Avoid frequent scans when thousands of threads exist; specialized tools, JFR, and profiling can assist root-cause analysis.

### 13.2. Do Not Rely on Thread Contention Timing to Enable Deadlock Detection

`isThreadContentionMonitoringSupported()`/`setThreadContentionMonitoringEnabled(true)` govern **blocked/waited duration statistics**. They are not prerequisites for `findDeadlockedThreads()` to detect ownership cycles. Rather than enabling costly timing metrics indiscriminately, check `isSynchronizerUsageSupported()` for general detector capability and enable specific stats only when needed.

### 13.3. Snapshots Are Not Atomic Across Calls

After `findDeadlockedThreads()`, the thread list may change before `getThreadInfo(ids, ...)` runs; `ThreadInfo[]` may contain `null`. Even IDs returned by the detector may no longer be alive in edge cases. Reporter code must handle `null` entries and avoid treating all stacks/owner lines in a report as a single atomic transaction.

### 13.4. IDs Array Order Does Not Define Owner Graph Order

If the detector returns `long[]{idA, idB, idC}`, do not conclude `idA → idB → idC → idA` from array order; the array guarantees no cycle ordering. Always map each `ThreadInfo.getThreadId()` to its `getLockOwnerId()` to construct edges, then group cycles.

### 13.5. Do Not "Rescue" a Live Deadlock with Blind Interrupts

`Thread.interrupt()` cannot break `synchronized` monitor entry or uninterruptible `ReentrantLock.lock()`. `ReentrantLock.lockInterruptibly()`/`tryLock(timeout)` let you design protocols that avoid waiting forever **if the application uses them from the start**, but they cannot magically recover code already deadlocked in monitor entry.

When a real deadlock occurs in production:

1. Preserve evidence (thread dumps, logs, revision, and input context if safe under security policy).
2. Identify thread ownership edges and the code sites holding/acquiring locks.
3. Shed or throttle incoming load if necessary.
4. Perform a controlled restart/rollback according to runbook and transaction semantics.
5. Fix the root cause (lock ordering, nested calls, lock scope, timeouts).
6. Write a regression test using latches to reproduce deterministically, without relying on random sleeps.

## 14. Preventing Deadlocks Through Code Structure

### 14.1. Enforce Consistent Lock Ordering

Instead of A acquiring L1 then L2 while B acquires L2 then L1, enforce **one shared order** everywhere:

~~~java
synchronized (lockA) {
    synchronized (lockB) {
        updateSharedState();
    }
}
~~~

This is a snippet (`lockA`/`lockB` and `updateSharedState()` are provided by the application). If all threads always acquire `lockA` before `lockB`, an inverted wait cycle on those two locks cannot happen. When multiple dynamic objects require ordering, use a stable identifier/ordering and handle tie cases safely.

Do not synchronize on arbitrary input objects such as interned `String` instances or public class literals; use private lock objects so external code cannot accidentally synchronize on the same lock.

### 14.2. Minimize Lock Holding Scope

Wrong:

~~~java
synchronized (stateLock) {
    sendHttpRequest();
    writeToDatabase();
    updateState();
}
~~~

This is an **anti-pattern**: holding a monitor during potentially slow I/O, DB calls, or external service calls. If requests enter code using the same lock, starvation risk and dependency cycles increase.

Better: read/update a local snapshot under a short lock, perform I/O outside the lock if invariants and consistency models allow, then commit with validation or clear transaction boundaries.

### 14.3. Use `tryLock` for Bounded Waiting

~~~java
boolean acquired = lock.tryLock(200, TimeUnit.MILLISECONDS);
if (!acquired) {
    throw new IllegalStateException("Lock acquisition timed out");
}
try {
    updateState();
} finally {
    lock.unlock();
}
~~~

This snippet uses an application-defined `ReentrantLock lock` and `updateState()`; the enclosing method must handle `InterruptedException`. It prevents indefinite waiting **at that lock acquisition point**, though it does not eliminate all deadlocks—for example, if the code already holds another lock and mishandles timeouts.

### 14.4. Lock Interruptibly

~~~java
lock.lockInterruptibly();
try {
    updateState();
} finally {
    lock.unlock();
}
~~~

This is a snippet. When policy allows cancellation, a thread waiting on a lock can be interrupted. **Honor interrupts properly** and preserve state consistency—never catch and continue as if nothing was canceled.

### 14.5. Do Not Invoke External Callbacks While Holding an Internal Lock

For example, logging callbacks, plugin event handlers, or user-supplied listeners might suddenly acquire another lock. Calling callbacks inside `synchronized` forfeits control of lock ordering. Snapshot data and invoke callbacks outside the critical section whenever business logic permits.

### 14.6. Application-Level Dependency Cycles Need Their Own Graph

`CompletableFuture` tasks awaiting each other, interdependent job queues, DB transactions, or cross-service calls can create logical deadlocks invisible to `ThreadMXBean`. Track task IDs/dependency edges, DB lock reports, request traces, and bounded timeouts—do not force every issue into intrinsic monitor terms.

## 15. Monitoring via JMX and Operational Tools

`ManagementFactory.getThreadMXBean()` is suited for diagnosing the **current JVM**. The platform `MBeanServer` typically registers the Threading MXBean under ObjectName:

~~~text
java.lang:type=Threading
~~~

Authorized JMX tools can invoke Threading MXBean operations via `MBeanServerConnection`. On a machine running Java/JConsole/JMC, diagnostic tools can inspect threads and deadlocks. However, if connecting **remotely**, secure remote JMX with authentication, authorization, TLS, firewalls/ACLs, and timeouts; never expose an unprotected management port to the Internet.

### 15.1. Thread Dumps from a Target JVM

For another process you are authorized to administer, collecting a thread dump per runbook is safer than writing arbitrary remote-method calls. On Java 26:

~~~sh
jcmd <pid> Thread.print -l
jcmd <pid> Thread.dump_to_file -format=json <secure-file>
~~~

- `Thread.print -l`: info on platform threads/mounted virtual threads and synchronization details per tool/JDK.
- `Thread.dump_to_file`: thread dump file including virtual threads, useful when `ThreadMXBean` omits them, though it **does not perform deadlock analysis**.
- These dumps can expose thread names, file paths, stack traces, and business internals. Protect file access, retention, and sharing.

Do not embed these commands into test programs, because tests must **not affect other JVMs** or require extra OS privileges.

### 15.2. JFR and Java Mission Control

Java Flight Recorder (JFR) and Java Mission Control are current tools for event-based performance, thread, and lock analysis. They help observe blocking and lock contention depending on runtime/JDK; event types, thresholds, and retention must be verified on the specific JVM. **Never claim JFR automatically detects every virtual-thread deadlock.** Event data helps reconstruct causes, yet does not replace `ThreadMXBean` or application-level graphs when concluding cycles.

## 16. Operational Scenario: Unresponsive API Yet Detector Returns `null`

Symptom: HTTP requests time out, thread pool is full, `findDeadlockedThreads() == null`. Diagnosis must not conclude "no concurrency problem".

Categorize carefully:

| Observation | Next hypothesis |
| --- | --- |
| Many `BLOCKED` on the same monitor while owner still progresses | Lock contention / hot lock |
| Many `WAITING` on queue/condition | Idle workers, missing tasks, or lost signal |
| Many tasks waiting on `CompletableFuture.join()` | Task-layer dependency cycle / starvation |
| Blocking DB calls | Connection pool / SQL locks / transaction timeouts |
| Network read/connect waiting very long | Missing deadline/timeout/remote service issue |
| High CPU, repeating stack | Livelock/spin or slow algorithm |
| Stable thread counts yet request timeouts | Saturation in queue/pool/IO, not necessarily deadlock |
| Virtual threads used, absent from `ThreadMXBean` IDs | Virtual-thread diagnostics / `jcmd` dump |
| JVM paused by long GC | GC logs / JFR / heap pressure |

The validity of a conclusion rests on a **chain of evidence**, not a single `null` return value.

## 17. Common Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Treating `Thread.State.BLOCKED` as deadlock | Contention need not involve a cycle | Check lock owner graph and forward progress |
| Treating `WAITING` as deadlock | Queues/latches/futures can wait normally | Analyze resource dependencies |
| Calling `findMonitorDeadlockedThreads` to find `ReentrantLock` deadlocks | API covers monitors only | Call `findDeadlockedThreads` when supported |
| Calling `findDeadlockedThreads` without ownable synchronizer support | May throw `UnsupportedOperationException` | Check `isSynchronizerUsageSupported()`, fall back to monitor |
| Expecting contention monitoring to be required for the detector | Two distinct capabilities | No need to enable blocked/waited time |
| Reading `ids.length` when detector returns `null` | `NullPointerException` | Null-check first |
| Treating returned ID array order as cycle order | Ordering is not guaranteed | Build edges from `getLockOwnerId()` |
| Using `Thread.getId()` in new Java 21+ demos | Method deprecated since Java 19 | Use `Thread.threadId()` |
| Using `Thread.ofVirtual()` expecting `ThreadMXBean` to see the cycle | API does not monitor virtual threads | Use platform threads for detector tests; other tools for virtual |
| Treating `findDeadlockedThreads() == null` as "zero deadlocks anywhere" | Limited to platform/ownable/monitor and snapshot | State detection scope clearly |
| Relying on one scan as immutable state | Threads change between calls | Handle `null` `ThreadInfo`, collect sensible snapshots |
| Calling `getThreadInfo` with both flags `true` on unsupported VM | `UnsupportedOperationException` | Use capability flags |
| Writing full thread dumps to public logs | Exposes paths/internals/data | Redact, bound frames, protected storage |
| Building deadlock demos with non-daemon threads | Test JVM fails to exit | Isolated demo JVM + daemon threads only |
| Trying to interrupt a thread entering `synchronized` to "break" deadlock | Intrinsic monitor entry is uninterruptible | Prevention, controlled restart/rollback |
| Force-stopping or suspending threads | Breaks invariants; deprecated/unsafe | Never use |
| Sleeping arbitrarily then asserting deadlock in tests | Timing flaky | Use `CountDownLatch` to confirm first locks |
| Polling the detector on every request | Diagnostic can incur CPU/safepoint cost | Controlled scan / trigger-on-symptom |
| Calling `jcmd dump_to_file` automatic deadlock analysis | It writes a dump, not cycle analysis | Use `ThreadMXBean`/JConsole/appropriate analysis |
| Failing to define a lock order | Easy to form A→B→A | Global order, narrow scope |
| Performing I/O inside a lock | Increases hold time and dependency cycles | Separate I/O from critical sections |
| Forgetting `finally` with `ReentrantLock` | Lock leak on exceptions | `try`/`finally` `unlock` |
| Seeing 2 waiting threads and concluding they wait on each other | Owner edges unverified | Read `ThreadInfo.getLockOwnerId` |
| Focusing only on Java monitors while ignoring DB/remote locks | External liveness failures | Check observability of relevant layers |
| "Solving deadlock" by randomly retrying all requests | Can cause side effects and overload | Idempotency + recovery runbook |

## 18. Practical Test Matrix

| Test | Setup | Expectation |
| --- | --- | --- |
| Monitor A ↔ B | Two threads hold different monitors, wait crosswise | `findMonitorDeadlockedThreads` finds exact IDs |
| Same monitor cycle | Call `findDeadlockedThreads` | Includes monitor IDs if supported |
| `ReentrantLock` A ↔ B | Two ownable synchronizers, acquired crosswise | General detector finds exact pair |
| `ReentrantLock`-only with monitor detector | Call monitor-only | Excludes `ReentrantLock` IDs |
| Two independent cycles | Monitor pair + Reentrant pair | General detector finds ≥ 4 IDs |
| No deadlock | Clean JVM | `null` (reporter prints "No ...") |
| Single `BLOCKED` contender | Owner holds monitor but will release | No cycle for the pair |
| Releasable contention | `CountDownLatch` lets owner exit | Both threads complete |
| Owner graph | `getLockOwnerId()` | A→B and B→A |
| Monitor state | Monitor deadlock pair | `BLOCKED` on test JVM |
| `ReentrantLock` state | Ownable deadlock pair | `WAITING` on test JVM |
| Locked monitor details | VM supports monitor usage | `getLockedMonitors()` has entries |
| Locked synchronizer details | VM supports ownable usage | `getLockedSynchronizers()` has entries |
| No ownable usage support | Limited mock/runtime support | Monitor-only fallback |
| `ThreadInfo` vanishes | Thread finishes between scan and read | Null-check, no NPE |
| With virtual threads | Java 21+ | Do not expect `ThreadMXBean` to detect virtual-thread cycles |
| `CountDownLatch` waits forever | No lock-owner cycle | Detector may return `null` |
| JSON thread dump | Authorized JVM | Includes virtual threads, no auto deadlock analysis |
| Java 21 compatibility | `javac --release 21` | All three demos compile |
| No deprecated `Thread.getId` | Use `threadId()` | No reliance on deprecated API |
| Test threads do not hang process | Deadlocked daemons | Demo JVM exits after stdout |
| Reporter creates no deadlocks | Clean process | Verified two-line stdout |
| Reporting privacy | Bounded stack output | Never log full sensitive content |
| Monitoring overhead | Trigger-on-symptom / rate limit | Avoid overly frequent scans |

## 19. Self-Check Questions

**1. How do `findDeadlockedThreads()` and `findMonitorDeadlockedThreads()` differ?**

The first detects cycles involving **object monitors and ownable synchronizers** (when supported by the JVM); the second detects **object monitor** deadlocks only.

**2. What does `findDeadlockedThreads()` return if no cycle is detected?**

`null`, not a boolean or `0`.

**3. When can `findDeadlockedThreads()` throw `UnsupportedOperationException`?**

When the JVM does not support monitoring of ownable synchronizer usage. Check `isSynchronizerUsageSupported()` and fall back appropriately.

**4. Is a `BLOCKED` thread always deadlocked?**

No. It may simply face contention; there must be a cycle in the wait-for owner graph.

**5. Must a `ReentrantLock` deadlock be `BLOCKED`?**

No. In HotSpot tests, it appears as `WAITING`. Use the general detector and owner edges.

**6. Is A → B sufficient to prove a deadlock?**

No. There must be a closed cycle, such as A → B → A or A → B → C → A.

**7. What is `getLockOwnerId()` used for?**

To identify the thread holding the lock the current thread is waiting on; used to form the edge waiter → owner.

**8. What does `getLockOwnerId() == -1` mean?**

The owner is unknown or there is no owner for the waited-on lock; do not infer an edge.

**9. How do `getLockedSynchronizers()` and `getLockInfo()` differ?**

The first describes ownable synchronizers the thread **is holding**; the second describes the lock the thread **is waiting on**.

**10. Why check `isObjectMonitorUsageSupported()` before requesting `getThreadInfo(..., true, ...)`?**

If the JVM lacks details for owned monitors, requesting `true` can throw `UnsupportedOperationException`.

**11. Does `findDeadlockedThreads()` fix locks or interrupt threads?**

No. It only detects cycles for diagnosis.

**12. Should `Thread.stop()` be used to break a deadlock?**

No. It is a dangerous/obsolete API that can corrupt shared state and invariants. Prefer prevention, triage, and controlled recovery.

**13. Why does the deadlock example create daemon platform threads?**

So the test JVM can exit despite intentionally creating a cycle. This is not a pattern for production.

**14. Why does the demo use `CountDownLatch` instead of just `Thread.sleep(100)`?**

Latches guarantee both threads **already hold their first locks** before requesting the second lock; `sleep` gives no synchronization guarantee.

**15. Should `Thread.getId()` be used in new Java 21+ code?**

No; it has been deprecated since Java 19. Use `Thread.threadId()`.

**16. Why does the lesson code compile with `--release 21` even though `ThreadMXBean` dates back to Java 6?**

To use current `threadId` and platform thread builders while avoiding deprecated APIs. The detector API still exists on Java 17 and Java 26.

**17. Are virtual-thread deadlocks detected by `findDeadlockedThreads`?**

No. Current Javadoc states cycles containing virtual threads are not found by `ThreadMXBean`.

**18. Does `jcmd Thread.dump_to_file` include virtual threads?**

Yes on current JDKs, but it **does not run deadlock detection** and the snapshot is not strictly simultaneous.

**19. If the detector returns `null` yet the JVM remains hung, what should you check?**

Check contention, pool starvation, futures/latches, DB, I/O, GC, CPU, virtual threads, and external dependencies.

**20. Does `getAllThreadIds()` include virtual threads?**

No per current `ThreadMXBean`; it describes live platform threads.

**21. Should `ThreadInfo` snapshots be used for application synchronization?**

No. They are for diagnostics and can become stale immediately; lock/cancellation logic belongs in application code.

**22. Why shouldn't cycle order be inferred from the returned ID array order?**

There is no ordering guarantee; inspect each `ThreadInfo`'s owner ID.

**23. If two independent cycles exist, what does `findDeadlockedThreads` return?**

It can return IDs of platform threads from both cycles; use `getThreadInfo`/owner edges to separate cycles if needed.

**24. Must `isThreadContentionMonitoringEnabled()` be on to detect deadlocks?**

No. Contention timing metrics and deadlock detection are separate capabilities.

**25. What is the simplest and strongest prevention technique with multiple locks?**

Define and follow a **consistent lock acquisition order**, shorten critical sections, avoid I/O under locks, and use bounded waits/cancellation where appropriate.

**26. Can `tryLock` timeouts automatically break every deadlock?**

No. They prevent indefinite waiting at `tryLock` sites, but you still need proper rollback/release of already-held locks and consistency handling.

**27. If you run `ThreadDeadlockReport` in a clean JVM, can it see a deadlock in another JVM on a different port?**

No. `ManagementFactory.getThreadMXBean()` applies to **the current JVM**; authorized JMX/attach tooling is needed to diagnose another process.

**28. Can stack traces contain sensitive data?**

Yes; avoid printing full stacks into public logs, bound output, and control storage.

**29. Should `findDeadlockedThreads` be invoked on every request?**

No; it can be expensive, so reserve it for diagnostics or bounded monitoring.

**30. What is the most important takeaway when reading a deadlock report?**

Do not stop at thread states. Connect **waiter → lock owner**, find the **cycle**, and inspect the lock-holding code to find the root cause.

## 20. Knowledge Summary

- **`ThreadMXBean.findDeadlockedThreads()`** finds cycles of **platform threads** waiting on **object monitors** or **ownable synchronizers**; returns IDs or `null`.
- **`findMonitorDeadlockedThreads()`** finds monitor cycles only; useful when ownable monitoring is unsupported.
- **`ThreadInfo.getLockOwnerId()`** is the key to building the wait-for graph; `getLockedMonitors`/`getLockedSynchronizers` reveal locks currently held by a thread.
- A thread in `BLOCKED` or `WAITING` **does not prove** a deadlock by itself.
- Java 21+ supports `Thread.threadId()` and `Thread.ofPlatform()`, avoiding deprecated `Thread.getId()`; the examples compiled and ran.
- **Virtual threads lie outside `ThreadMXBean` deadlock detection scope**; `jcmd Thread.dump_to_file` aids investigation but does not auto-detect wait cycles.
- The detector is for **diagnosis**, not forced unlocking. Prevent deadlocks with lock ordering, bounded hold times, bounded waits, and clear task dependency design.

### Official Documentation, Still Applicable

- [Oracle Java SE 26 — ThreadMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html): platform-thread scope, `findDeadlockedThreads`, `findMonitorDeadlockedThreads`, capability flags, and `getThreadInfo`.
- [Oracle Java SE 17 — ThreadMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadMXBean.html): comparing core APIs with Java 17.
- [Oracle Java SE 26 — ThreadInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadInfo.html): thread states, `lockOwnerId`, `LockInfo`, locked monitors and synchronizers.
- [Oracle Java SE 26 — LockInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/LockInfo.html): lock details at wait/ownership points.
- [Oracle Java SE 26 — MonitorInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MonitorInfo.html): stack depth of owned monitors.
- [Oracle Java SE 26 — ManagementFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ManagementFactory.html): obtaining `ThreadMXBean` and platform management.
- [Oracle Java SE 26 — Thread](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html): `threadId()` replacing deprecated `getId()`; platform and virtual threads.
- [Oracle Java SE 26 — ReentrantLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): ownable synchronizer and `lock`/`unlock`/`tryLock`/`lockInterruptibly`.
- [Oracle Java SE 26 — CountDownLatch](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html): coordinating test setup with latches.
- [Oracle Java SE 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html): virtual thread diagnostics and thread dump file limitations.
- [Oracle Java SE 26 — jcmd](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html): `Thread.print` and `Thread.dump_to_file` diagnostics.
- [Oracle Java SE 26 — Monitoring and Management Guide](https://docs.oracle.com/en/java/javase/26/management/java-se-monitoring-and-management-guide.pdf): JConsole Detect Deadlock and JVM monitoring.
