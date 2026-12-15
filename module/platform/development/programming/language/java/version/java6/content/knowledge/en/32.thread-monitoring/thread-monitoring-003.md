# dumpAllThreads with Monitors and Synchronizers

## 1. Objective: Inspecting Ongoing Lock States in the JVM

When a Java application runs many threads, hangs or slowdowns can involve two common synchronization primitives: **object monitors** from `synchronized` and **ownable synchronizers** such as `ReentrantLock`. Inspecting a stack trace alone is sometimes insufficient: we need to know **which thread holds a lock**, which thread **is waiting on the lock**, what kind of lock it is, and at which stack frame the code acquired the monitor.

The Java Management API provides **`java.lang.management.ThreadMXBean.dumpAllThreads(boolean lockedMonitors, boolean lockedSynchronizers)`** to obtain information about live **platform threads**, including stack traces and synchronization details when supported by the JVM. This overload has existed since **Java 6 (Since 1.6)** and **remains current in Java SE 26**. `ThreadMXBean` itself dates back to Java 5, while the three-parameter overload bounding stack trace depth was added in **Java 10**.

**Crucial limitation in modern Java:** `ThreadMXBean` **does not manage virtual threads**. Since Java 21, running virtual threads **do not appear** in `dumpAllThreads(...)` or `getAllThreadIds()`; `getThreadInfo(virtualThreadId)` returns `null`. This does not mean the virtual thread has terminated or the application has no contention. To collect dumps including virtual threads, use an appropriate JDK tool such as **`jcmd <pid> Thread.dump_to_file ...`**, with controlled access permissions and cost limits.

This lesson focuses on **current API usage** for diagnostics rather than unsafe or obsolete thread control techniques. Never use thread dumps as a synchronization algorithm, and never intentionally hold application locks in production just to capture a snapshot.

### After This Lesson You Will Be Able To

1. Obtain `ThreadMXBean` from `ManagementFactory.getThreadMXBean()`.
2. Distinguish `dumpAllThreads(false, false)`, `dumpAllThreads(true, true)`, and the `dumpAllThreads(..., maxDepth)` variant.
3. Check `isObjectMonitorUsageSupported()` and `isSynchronizerUsageSupported()` **before** requesting lock details.
4. Distinguish **monitors** (`synchronized`) from **ownable synchronizers** (`ReentrantLock`, write lock of `ReentrantReadWriteLock`).
5. Read `ThreadInfo`: `getThreadId`, `getThreadName`, `getThreadState`, `getLockInfo`, `getLockOwnerId`, `getStackTrace`.
6. Read `MonitorInfo`: monitor class/identity, `getLockedStackDepth`, `getLockedStackFrame`.
7. Read `LockInfo[]` from `getLockedSynchronizers()` and understand the limitations of lock ownership info.
8. Identify the difference between **threads holding locks** and threads **waiting on locks**.
9. Compare `getThreadInfo(ids, flags)`, `dumpAllThreads`, `findDeadlockedThreads`, and `jcmd`/JFR tools.
10. Run **two tested runnable programs**: Java 17+ with platform threads and Java 21+ with virtual thread scope.
11. Design safe diagnostics: bounded snapshots, no leaked stack traces/secrets, and no continuous dumping in production.

~~~text
             ThreadMXBean (platform threads)
                         |
            dumpAllThreads(true, true)
                         |
      +------------------+--------------------+
      |                  |                    |
 ThreadInfo owner    ThreadInfo blocked    ThreadInfo waiting
      |                  |                    |
 getLockedMonitors  getLockInfo()          getLockInfo()
      |                  |                    |
 getLockedSynchronizers getLockOwnerId()  getLockOwnerId()
      |                  |                    |
 monitor/sync owner      +---------+----------+
      |                            |
      +----------------------------+
                 lock owner relationship

 Note: virtual threads are NOT included in ThreadMXBean.dumpAllThreads
~~~

## 2. ThreadMXBean and `dumpAllThreads` Overloads

### 2.1. Obtaining `ThreadMXBean`

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean mx = ManagementFactory.getThreadMXBean();
~~~

This is a **snippet**, not a standalone file with `main`. `ManagementFactory.getThreadMXBean()` returns the platform MXBean for the current JVM. Thread management attributes can also be accessed via the **platform `MBeanServer`** under ObjectName `java.lang:type=Threading`, without needing to open a remote JMX connector for local API calls.

### 2.2. Exact Meaning of the Two Booleans

~~~java
ThreadInfo[] infos = mx.dumpAllThreads(
        true,  // lockedMonitors: include object monitors held by threads
        true   // lockedSynchronizers: include held ownable synchronizers
);
~~~

`true` does not mean "list deadlocked threads", "find every type of lock in the system", or "enable thread contention monitoring". It only requests **held monitor and ownable synchronizer information** in the `ThreadInfo` of platform threads.

| Call | Stack trace | Held monitors | Held ownable synchronizers |
| --- | --- | --- | --- |
| `dumpAllThreads(false, false)` | Yes, full stack per 2-arg overload | Omitted from result | Omitted from result |
| `dumpAllThreads(true, false)` | Yes | Included, if JVM supports | No |
| `dumpAllThreads(false, true)` | Yes | No | Included, if JVM supports |
| `dumpAllThreads(true, true)` | Yes | Included, if JVM supports | Included, if JVM supports |
| `dumpAllThreads(m, s, 5)` | Yes, at most 5 frames/thread | Per `m` and JVM capability | Per `s` and JVM capability |
| `dumpAllThreads(false, false, 0)` | No stack frames | No | No |

**Do not conclude there is no contention from empty arrays.** Calling `dumpAllThreads(false, false)` causes `ThreadInfo.getLockedMonitors()` and `getLockedSynchronizers()` to return empty arrays **as requested**, even if threads actively hold locks.

### 2.3. Query Capabilities Before Enabling Flags

~~~java
boolean monitors = mx.isObjectMonitorUsageSupported();
boolean synchronizers = mx.isSynchronizerUsageSupported();

ThreadInfo[] snapshot = mx.dumpAllThreads(
        monitors, synchronizers);
~~~

This is a **snippet**. It selects the detail level actually supported by the JVM. Calling `dumpAllThreads(true, false)` when monitor usage is **not** supported, or `dumpAllThreads(false, true)` when ownable synchronizer usage is unsupported, throws **`UnsupportedOperationException`** per Javadoc.

A diagnostic application can:
- Record **monitorSupported/synchronizerSupported** metadata.
- For an unsupported capability, **avoid claiming "0 locks"** and instead report "observation unsupported".
- If policy strictly requires lock info, **fail explicitly** rather than hiding the error.
- Avoid setting flags blindly and swallowing every exception with `catch(Exception ignored)`, as that masks environment issues.

### 2.4. Difference from Contention Monitoring

`ThreadMXBean.isThreadContentionMonitoringSupported()` and `isThreadContentionMonitoringEnabled()` apply to **blocked/waited durations**. They are **not prerequisites** for collecting `getLockedMonitors()`/`getLockedSynchronizers()` via `dumpAllThreads`.

| Feature group | Related API | Meaning |
| --- | --- | --- |
| Monitor ownership | `isObjectMonitorUsageSupported()` | Can retrieve object monitors held by threads |
| Synchronizer ownership | `isSynchronizerUsageSupported()` | Can retrieve ownable synchronizers held by threads |
| Contention durations | `isThreadContentionMonitoringSupported()` / `isThreadContentionMonitoringEnabled()` | Can measure blocked/waited times |
| CPU accounting | `isThreadCpuTimeSupported()` / `isThreadCpuTimeEnabled()` | CPU time, **not lock ownership** |
| Deadlock cycles | `findMonitorDeadlockedThreads()` / `findDeadlockedThreads()` | Detects platform-thread deadlock cycles by lock kind |

Do not call `setThreadContentionMonitoringEnabled(true)` merely to dump locks. Enabling contention timing can introduce overhead and should be decided based on system observability needs.

### 2.5. The Java 10 `maxDepth` Overload

~~~java
ThreadInfo[] bounded = mx.dumpAllThreads(
        monitors, synchronizers, 8);
~~~

`maxDepth` is the maximum number of **stack trace elements per thread**, not the maximum number of threads. `maxDepth=0` yields an empty stack; a negative value throws `IllegalArgumentException`. This overload still returns monitor/synchronizer info according to the flags, though a monitor's corresponding stack frame might fall outside the truncated stack so its exact acquisition location cannot always be resolved.

When building tools on Java 17+, use `maxDepth` to bound output and memory when full stacks are unnecessary. If you need to pinpoint the exact code holding a monitor, request sufficient stack depth and remember that a snapshot is not a complete event log.

## 3. Object Monitor: The `synchronized` Lock

### 3.1. Monitor Mechanism

Every Java object can serve as an **intrinsic monitor** for `synchronized`:

~~~java
Object monitor = new Object();

synchronized (monitor) {
    // Current thread holds the object's intrinsic monitor.
    doWork();
}
~~~

This is a snippet; `doWork()` is an application-defined method. If thread A holds the monitor and thread B tries to enter the same `synchronized` block, B can enter **`Thread.State.BLOCKED`** until A releases the monitor.

### 3.2. `MonitorInfo` Describes a Held Lock

`ThreadInfo.getLockedMonitors()` returns `MonitorInfo[]`. Each element provides:
- `getClassName()`: Java class name of the monitor object;
- `getIdentityHashCode()`: `System.identityHashCode` of the object;
- `getLockedStackDepth()`: index into `ThreadInfo.getStackTrace()` where the monitor was acquired, or negative if unknown;
- `getLockedStackFrame()`: `StackTraceElement` at the monitor acquisition site, or `null` if unknown.

~~~java
for (MonitorInfo monitorInfo : threadInfo.getLockedMonitors()) {
    System.out.println(monitorInfo.getClassName());
    System.out.println(monitorInfo.getIdentityHashCode());
    System.out.println(monitorInfo.getLockedStackDepth());
    System.out.println(monitorInfo.getLockedStackFrame());
}
~~~

**Snippet**, where `threadInfo` comes from a snapshot that requested `lockedMonitors=true`. A valid `getLockedStackDepth()` is a (0-based) **index** into the returned stack trace; **not the Java `synchronized` nesting depth** or reentrant acquisition count. If depth is negative or the frame is `null`, frame information is unavailable.

### 3.3. Tracking a Thread Blocked on a Monitor

A thread **waiting to acquire** a monitor is described by:
- `getThreadState() == Thread.State.BLOCKED` when waiting to enter a `synchronized` block;
- `getLockInfo()` / `getLockName()`: the lock object the thread is waiting on;
- `getLockOwnerId()` and `getLockOwnerName()` if the JVM knows which thread holds the monitor.

**Important distinction:**
- `ownerInfo.getLockedMonitors()`: monitors the **owner currently holds**.
- `blockedInfo.getLockInfo()`: the monitor the **blocked thread is waiting for**, not a monitor it already owns.

Do not inspect `blockedInfo.getLockedMonitors()` and assume a blocked thread is not blocked on a monitor; it may be waiting on a monitor held by another thread.

### 3.4. `BLOCKED` vs. `WAITING`

- `BLOCKED`: typically **waiting to enter or re-enter an intrinsic monitor**.
- `WAITING` or `TIMED_WAITING`: may be caused by `Object.wait`, `Thread.join`, `LockSupport.park`, `Condition.await`, or waiting inside concurrency utilities.
- A thread calling `Object.wait()` **releases that monitor while waiting**, then must re-acquire it before continuing.
- Waiting on `ReentrantLock.lock()` usually involves `LockSupport.park` and typically shows `WAITING` rather than `BLOCKED`.

Therefore, not every thread in `WAITING` is deadlocked, and not every prolonged `BLOCKED` state is a deadlock. Inspect lock owners, stacks, durations, progress, and multiple snapshots.

## 4. Ownable Synchronizer: Locks Managed by `java.util.concurrent`

### 4.1. Concept of an Ownable Synchronizer

An **ownable synchronizer** is defined based on `AbstractOwnableSynchronizer` (or a subclass), capable of recording **a single owner thread** when exclusively locked. Common examples:
- `ReentrantLock`;
- the **write lock** of `ReentrantReadWriteLock`.

Not all `java.util.concurrent` locks and synchronization objects have observable ownership under this API. The **read lock of `ReentrantReadWriteLock`** is not treated as an ownable synchronizer under this contract. `Semaphore`/`CountDownLatch` are not "a single-owner lock" in the same sense; do not expect `getLockedSynchronizers()` to list every resource a thread is waiting on.

### 4.2. `ReentrantLock` Example

~~~java
ReentrantLock lock = new ReentrantLock();

lock.lock();
try {
    // This thread holds the exclusive lock.
    process();
} finally {
    lock.unlock();
}
~~~

**Snippet**, requiring `import java.util.concurrent.locks.ReentrantLock` and an application-defined `process()`. `finally` is critical: forgetting to unlock after an exception can leave other threads waiting forever.

### 4.3. `LockInfo` for Ownable Synchronizers

`ThreadInfo.getLockedSynchronizers()` returns **`LockInfo[]`**: the synchronizers the thread **is holding** at snapshot time. `LockInfo` provides:
- `getClassName()`;
- `getIdentityHashCode()`;
- `toString()` typically formatted as `className@hexIdentity`.

For `ReentrantLock`, the reported class may be an internal implementation such as `java.util.concurrent.locks.ReentrantLock$NonfairSync` or `FairSync`—**not necessarily `java.util.concurrent.locks.ReentrantLock`**. Never hardcode internal class names as a stable API contract across JDKs or vendors.

~~~java
for (LockInfo locked : info.getLockedSynchronizers()) {
    System.out.println(locked.getClassName());
    System.out.println(locked.getIdentityHashCode());
}
~~~

**Snippet**, where `info` is a `ThreadInfo` with `lockedSynchronizers=true` on a supporting JVM. `getIdentityHashCode()` **is not a memory address** and can collide across objects; it helps correlate snapshots alongside class name/owner/state, but **must not** be used as a security token or globally unique ID.

### 4.4. Ownable Synchronizer Being Waited On

A thread attempting `lock.lock()` while another holds the `ReentrantLock` may:
- be in `WAITING`;
- have `getLockInfo()` pointing to the synchronizer object it awaits;
- have `getLockOwnerId()` pointing to the owner (if determinable).

At the same time, the **owner** will have that synchronizer in `getLockedSynchronizers()`. During analysis, match **waiting lock identity/owner** against the **owner's held lock info**, rather than examining a single thread in isolation.

### 4.5. Lock Info Does Not Cover All Synchronization State

The API does not provide a complete graph for:
- all read locks;
- all `StampedLock` ownership/stamps;
- condition predicates;
- application-level semaphores/queues;
- database locks;
- filesystem/distributed locks.

A dump cannot tell you "this thread is definitely waiting on DB transaction X" without supplemental application traces. Java lock ownership info is **a point-in-time slice**, not an event stream.

## 5. ThreadInfo: Structure of a Snapshot

`java.lang.management.ThreadInfo` contains common fields:

| Method | Interpretation |
| --- | --- |
| `getThreadId()` | JVM thread ID of the platform thread at snapshot time |
| `getThreadName()` | Thread name; avoid putting PII in it |
| `getThreadState()` | `RUNNABLE`/`BLOCKED`/`WAITING`/`TIMED_WAITING`/... |
| `getStackTrace()` | Stack trace at collection time |
| `getLockInfo()` | Lock being waited on if known |
| `getLockName()` | String representation of the lock being waited on |
| `getLockOwnerId()` | Owner ID, `-1` if unknown |
| `getLockOwnerName()` | Owner name if known |
| `getLockedMonitors()` | `MonitorInfo[]` of requested monitors |
| `getLockedSynchronizers()` | `LockInfo[]` of requested ownable synchronizers |
| `getBlockedCount()` | Number of times blocked entering/re-entering a monitor |
| `getBlockedTime()` | Blocked duration if contention monitoring is supported and enabled |
| `getWaitedCount()` | Number of waits |
| `getWaitedTime()` | Waited duration per contention monitoring |

### 5.1. Snapshots Are Not Immutable Truth

While the JVM constructs `ThreadInfo[]`, threads can still:
- exit a `synchronized` block;
- be woken up;
- acquire/release a `ReentrantLock`;
- terminate;
- change state.

Therefore, **do not treat the entire array as a consistent transaction frozen at a single nanosecond**. `ThreadInfo` represents a snapshot for diagnosis. Never use `getLockOwnerId()` to automatically interrupt/kill a thread or drive program synchronization from potentially stale snapshot data.

### 5.2. Avoid Misinterpreting Blocked/Waited Time

`getBlockedTime()` and `getWaitedTime()` can return **`-1`** if contention monitoring is disabled/unsupported or timing is unavailable. Do not render `-1` as "-1 ms" on dashboards or conclude there is zero contention. These are separate metrics from `dumpAllThreads(true, true)`.

### 5.3. Nulls and Missing Results

- `getThreadInfo(id)` returns `null` when the thread does not exist, is dead, or is a virtual thread.
- `getThreadInfo(long[] ids, ...)` preserves array positions, though individual slots may be `null`.
- `dumpAllThreads(...)` includes only observed **live platform threads**; a just-terminated thread may be absent.
- Missing `ThreadInfo` does not prove a task never ran.
- `getLockOwnerId() == -1` means the owner is unknown, not that no owner definitely exists.

### 5.4. Thread IDs Are Not Permanent

A thread ID is meaningful only within the lifetime of a thread/JVM, not as a system-wide stable business identifier. For log correlation, combine thread name, process identity, snapshot timestamp, and safe application task correlation context; never rely on the ID alone across multiple JVMs.

## 6. Controlled Thread Dump Procedure

### 6.1. Collect Only What Is Needed

~~~java
ThreadMXBean mx = ManagementFactory.getThreadMXBean();
boolean monitors = mx.isObjectMonitorUsageSupported();
boolean synchronizers = mx.isSynchronizerUsageSupported();

ThreadInfo[] snapshot = mx.dumpAllThreads(
        monitors, synchronizers, 16);

for (ThreadInfo info : snapshot) {
    if (info == null) continue;
    System.out.printf(
        "name=%s state=%s blockedOn=%s owner=%d monitors=%d syncs=%d%n",
        info.getThreadName(), info.getThreadState(),
        info.getLockInfo(), info.getLockOwnerId(),
        info.getLockedMonitors().length,
        info.getLockedSynchronizers().length);
}
~~~

This is a **snippet**, Java 17+, not a complete runnable program. Bound `maxDepth` and pick an appropriate timing/cadence. Even without printing full stacks, requesting lock details across many threads still carries cost.

### 6.2. Monitoring Only a Subset of Threads

If you know the IDs of the platform threads under investigation, you can select them:

~~~java
long[] ids = {threadA.getId(), threadB.getId()};
ThreadInfo[] selected = mx.getThreadInfo(
        ids, monitors, synchronizers);
~~~

**Snippet**, requires Java 6+; `threadA`/`threadB` are threads you identified. Handle `null` at each index. Overloads accepting `maxDepth` for thread IDs exist since Java 10+; use them when stack bounding is needed.

### 6.3. Are `getAllThreadIds` + `getThreadInfo` Atomic?

No. When you call:

~~~java
long[] ids = mx.getAllThreadIds();
ThreadInfo[] selected = mx.getThreadInfo(ids, monitors, synchronizers);
~~~

**Snippet**. Threads can terminate between the two calls; results by ID may contain `null`. `dumpAllThreads` is more convenient when you want **a single call** to retrieve all live platform threads with lock details. There is no need to fetch IDs and look up threads individually when `dumpAllThreads` is available.

### 6.4. Choosing Depth and Frequency

- Periodic health checks: prefer cheap counters/metrics; do not dump stacks of every thread every second.
- When prolonged blocking/waiting occurs: capture 1–3 spaced snapshots with safe correlation context.
- In production with thousands of threads, plan `maxDepth`, output quotas, and rate limiting.
- Full dumps can incur allocation or stop-the-world-like overhead depending on implementation; never claim "cost is always negligible".
- Only authorized administrators should trigger, view, and store diagnostics.

## 7. Runnable Java 17+: Monitor and ReentrantLock in One Snapshot

The program `ThreadDumpLocksDemo.java` creates **three platform threads** with reproducible states:

1. `demo-owner` enters `synchronized (MONITOR)`, then acquires `ReentrantLock` and waits on a `CountDownLatch`.
2. `demo-monitor-waiter` tries to enter the same monitor: becomes **BLOCKED**.
3. `demo-synchronizer-waiter` tries to acquire the owner's `ReentrantLock`: waits via the synchronizer, typically in **WAITING**.
4. `main` waits for both waiters to reach their expected states (up to 5 seconds).
5. `dumpAllThreads(monitorSupported, synchronizerSupported)` captures snapshots.
6. Uses `MonitorInfo` and `System.identityHashCode(MONITOR)` to confirm the owner holds the monitor.
7. Uses `LockInfo` and a class name containing `ReentrantLock` to identify the owner's ownable synchronizer.
8. Uses `getLockOwnerId()` on both waiters to verify both wait on the same owner thread.
9. Calls `dumpAllThreads(false, false)` to confirm locked arrays are **empty when flags are disabled**.
10. Calls `dumpAllThreads(false, false, 5)` to verify stack depth bounding.
11. Calls `getThreadInfo(ids, flags)` for targeted `ThreadInfo` retrieval.
12. `finally` releases the latch, joins all three threads, and verifies no workers remain.

This is a safe lab **that creates no permanent deadlock**: the owner is released in `finally`. On another JVM, capability flags may be `false`; the program still captures snapshots according to reported capabilities, **never reporting zero locks when a feature is unsupported**. Seeing `monitor-supported=true` and `synchronizer-supported=true` is the result **specific to the tested OpenJDK 24**, not a promise across every provider/JVM.

### 7.1. `ThreadDumpLocksDemo.java` File

~~~java
import java.lang.management.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.locks.ReentrantLock;

public final class ThreadDumpLocksDemo {
    private static final Object MONITOR = new Object();
    private static final ReentrantLock EXCLUSIVE_LOCK = new ReentrantLock();
    private static final CountDownLatch OWNER_READY = new CountDownLatch(1);
    private static final CountDownLatch RELEASE_OWNER = new CountDownLatch(1);
    private static final AtomicReference<Throwable> WORKER_FAILURE = new AtomicReference<>();

    static void check(boolean okay, String message) {
        if (!okay) throw new AssertionError(message);
    }

    static void waitForState(Thread thread, Set<Thread.State> expected) throws Exception {
        long end = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
        while (System.nanoTime() < end && !expected.contains(thread.getState())) {
            Thread.sleep(10);
        }
        check(expected.contains(thread.getState()),
                thread.getName() + " was " + thread.getState());
    }

    static ThreadInfo find(ThreadInfo[] infos, long threadId) {
        for (ThreadInfo info : infos) {
            if (info != null && info.getThreadId() == threadId) return info;
        }
        return null;
    }

    static boolean containsMonitor(ThreadInfo info) {
        return Arrays.stream(info.getLockedMonitors())
                .anyMatch(m -> m.getClassName().equals(Object.class.getName())
                        && m.getIdentityHashCode() == System.identityHashCode(MONITOR)
                        && m.getLockedStackDepth() >= 0
                        && m.getLockedStackFrame() != null);
    }

    static boolean containsSynchronizer(ThreadInfo info) {
        return Arrays.stream(info.getLockedSynchronizers())
                .anyMatch(s -> s.getClassName().contains("ReentrantLock"));
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean mx = ManagementFactory.getThreadMXBean();
        boolean monitors = mx.isObjectMonitorUsageSupported();
        boolean synchronizers = mx.isSynchronizerUsageSupported();

        Thread owner = new Thread(() -> {
            try {
                synchronized (MONITOR) {
                    EXCLUSIVE_LOCK.lock();
                    try {
                        OWNER_READY.countDown();
                        RELEASE_OWNER.await();
                    } finally {
                        EXCLUSIVE_LOCK.unlock();
                    }
                }
            } catch (Throwable error) {
                WORKER_FAILURE.compareAndSet(null, error);
            }
        }, "demo-owner");

        Thread monitorWaiter = new Thread(() -> {
            try {
                synchronized (MONITOR) { /* Acquired after owner releases */ }
            } catch (Throwable error) {
                WORKER_FAILURE.compareAndSet(null, error);
            }
        }, "demo-monitor-waiter");

        Thread synchronizerWaiter = new Thread(() -> {
            try {
                EXCLUSIVE_LOCK.lock();
                try { /* Acquired after owner releases */ }
                finally { EXCLUSIVE_LOCK.unlock(); }
            } catch (Throwable error) {
                WORKER_FAILURE.compareAndSet(null, error);
            }
        }, "demo-synchronizer-waiter");

        owner.start();
        try {
            check(OWNER_READY.await(5, TimeUnit.SECONDS), "owner was not ready");
            monitorWaiter.start();
            synchronizerWaiter.start();
            waitForState(monitorWaiter, Set.of(Thread.State.BLOCKED));
            waitForState(synchronizerWaiter, Set.of(
                    Thread.State.WAITING, Thread.State.TIMED_WAITING));

            ThreadInfo[] full = mx.dumpAllThreads(monitors, synchronizers);
            ThreadInfo owned = find(full, owner.getId());
            ThreadInfo blocked = find(full, monitorWaiter.getId());
            ThreadInfo queued = find(full, synchronizerWaiter.getId());
            check(owned != null && blocked != null && queued != null,
                    "platform threads absent");
            check(blocked.getThreadState() == Thread.State.BLOCKED,
                    "monitor waiter not BLOCKED");
            check(blocked.getLockInfo() != null
                            && blocked.getLockInfo().getIdentityHashCode()
                                == System.identityHashCode(MONITOR),
                    "monitor wait target identity");
            check(blocked.getLockOwnerId() == owner.getId(),
                    "monitor owning thread id");
            check(queued.getLockOwnerId() == owner.getId(),
                    "synchronizer owning thread id");

            boolean lockedMonitorFound = monitors && containsMonitor(owned);
            boolean lockedSyncFound = synchronizers && containsSynchronizer(owned);
            if (monitors) check(lockedMonitorFound, "monitor not found");
            if (synchronizers) check(lockedSyncFound, "synchronizer not found");

            ThreadInfo basic = find(mx.dumpAllThreads(false, false), owner.getId());
            check(basic != null && basic.getLockedMonitors().length == 0
                    && basic.getLockedSynchronizers().length == 0,
                    "disabled flags must omit owned locks");

            ThreadInfo bounded = find(
                    mx.dumpAllThreads(false, false, 5), owner.getId());
            check(bounded != null && bounded.getStackTrace().length <= 5,
                    "bounded depth");
            ThreadInfo byId = mx.getThreadInfo(
                    new long[] {owner.getId()}, monitors, synchronizers)[0];
            check(byId != null && byId.getThreadId() == owner.getId(),
                    "targeted lookup");

            System.out.println("monitor-supported=" + monitors);
            System.out.println("synchronizer-supported=" + synchronizers);
            System.out.println("owner-in-dump=true");
            System.out.println("monitor-owner-id-matches=true");
            System.out.println("monitor-waiter-state=BLOCKED");
            System.out.println("synchronizer-owner-id-matches=true");
            System.out.println("owned-monitor-reported=" + lockedMonitorFound);
            System.out.println("owned-synchronizer-reported=" + lockedSyncFound);
            System.out.println("disabled-flags-empty=true");
            System.out.println("bounded-stack-depth=true");
            System.out.println("targeted-thread-lookup=true");
        } finally {
            RELEASE_OWNER.countDown();
            owner.join(5000);
            if (monitorWaiter.isAlive()) monitorWaiter.join(5000);
            if (synchronizerWaiter.isAlive()) synchronizerWaiter.join(5000);
            check(!owner.isAlive() && !monitorWaiter.isAlive()
                    && !synchronizerWaiter.isAlive(), "worker threads still alive");
        }
        check(WORKER_FAILURE.get() == null, "worker error: " + WORKER_FAILURE.get());
        System.out.println("workers-finished=true");
        System.out.println("tests=PASS");
    }
}
~~~

### 7.2. Compiling and Running

~~~bash
javac -encoding UTF-8 --release 17 ThreadDumpLocksDemo.java
java ThreadDumpLocksDemo
~~~

**Actual stdout** verified when running on OpenJDK 24 targeting Java 17:

~~~text
monitor-supported=true
synchronizer-supported=true
owner-in-dump=true
monitor-owner-id-matches=true
monitor-waiter-state=BLOCKED
synchronizer-owner-id-matches=true
owned-monitor-reported=true
owned-synchronizer-reported=true
disabled-flags-empty=true
bounded-stack-depth=true
targeted-thread-lookup=true
workers-finished=true
tests=PASS
~~~

### 7.3. Analyzing the Results

- `monitor-supported=true` and `synchronizer-supported=true`: the test JVM supports observing both.
- `owner-in-dump=true`: platform thread `demo-owner` appears in the snapshot.
- `monitor-owner-id-matches=true`: the thread waiting on the monitor identifies the thread ID holding the monitor.
- `monitor-waiter-state=BLOCKED`: the thread is waiting to enter `synchronized`.
- `synchronizer-owner-id-matches=true`: the thread waiting on `ReentrantLock` also identifies the same owner.
- `owned-monitor-reported=true`: `MonitorInfo[]` on the owner contains the object monitor with matching class/`identityHashCode` and stack frame when available.
- `owned-synchronizer-reported=true`: `LockInfo[]` on the owner contains the `ReentrantLock`'s ownable synchronizer.
- `disabled-flags-empty=true`: when `false, false` is requested, both ownership arrays are empty **as requested**, even though locks are still held.
- `bounded-stack-depth=true`: the three-parameter overload caps frames at 5 per thread.
- `targeted-thread-lookup=true`: `getThreadInfo(ids, flags)` fetches the right platform thread by ID.
- `workers-finished=true`: latch released and joined; the test leaves no hanging threads.
- `tests=PASS`: all assertions in the fixture succeeded.

**What NOT to conclude:** A single `tests=PASS` run does not prove every provider returns identical details, does not prove every app lock is observable by `ThreadMXBean`, and does not prove another system is free of deadlocks. This program specifically verifies **platform-thread locks**.

### 7.4. Why Use Latches to Keep State Stable?

If threads ran freely and we took a dump randomly, the owner might release the locks before the snapshot. Therefore, the test uses:
- `OWNER_READY` to know the owner holds both the monitor and `ReentrantLock`;
- `RELEASE_OWNER` to keep the owner inside the locked region until `main` finishes assertions;
- `waitForState` to wait for the monitor waiter to reach `BLOCKED` and the synchronizer waiter to reach `WAITING`;
- `finally` to release and clean up even if an assertion fails.

This is a **deterministic test fixture** design; do not bring intentional long lock holds like this into request-serving production code.

## 8. Virtual Threads: Limitations of `ThreadMXBean` on Java 21+

### 8.1. What the API Does Not Show

Since Java 21, virtual threads are an official feature. Although they are also `java.lang.Thread` instances and have `threadId()`, Java SE 26 Javadoc specifies that `ThreadMXBean` **manages platform threads only**. Specifically:

- `dumpAllThreads(false, false)`/`dumpAllThreads(true, true)` **do not include virtual-thread IDs in `ThreadInfo[]`**.
- `getAllThreadIds()` returns platform threads only.
- `getThreadInfo(virtualThread.threadId())` returns `null` even while the virtual thread is alive.
- `getThreadCount()` measures live platform threads; it **does not reflect the total number of running virtual threads**.
- `findMonitorDeadlockedThreads()` and `findDeadlockedThreads()` do not detect cycles involving virtual threads.

**Note:** Not seeing a virtual thread in a dump **does not mean virtual threads cannot use `synchronized` or `ReentrantLock`**. That is a limitation of the **management API**, not a limitation of Java's synchronization features.

### 8.2. Runnable Java 21+: One Platform and One Virtual Thread Alive Together

The program `VirtualThreadScopeDemo.java` starts:
- One platform thread;
- One virtual thread;
- Both wait on the same `CountDownLatch` to ensure **neither has finished** during the snapshot.

It then verifies `dumpAllThreads(false, false, 5)` finds the platform thread but **not** the virtual thread; `getThreadInfo(virtual.threadId())` is `null`. Finally, it releases the latch and joins both.

**Do not compile this program with `--release 17`**, because `Thread.ofVirtual`/virtual threads became standard APIs in **Java 21**. The program in Section 7 uses `--release 17` independently.

### 8.3. `VirtualThreadScopeDemo.java` File

~~~java
import java.lang.management.*;
import java.util.*;
import java.util.concurrent.*;

public final class VirtualThreadScopeDemo {
    static void check(boolean okay, String message) {
        if (!okay) throw new AssertionError(message);
    }

    static boolean contains(ThreadInfo[] infos, long id) {
        return Arrays.stream(infos)
                .anyMatch(info -> info != null && info.getThreadId() == id);
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean mx = ManagementFactory.getThreadMXBean();
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);
        Runnable task = () -> {
            ready.countDown();
            try {
                release.await();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        };
        Thread platform = Thread.ofPlatform().name("test-platform").start(task);
        Thread virtual = Thread.ofVirtual().name("test-virtual").start(task);
        try {
            check(ready.await(5, TimeUnit.SECONDS), "threads not ready");
            check(platform.isAlive() && virtual.isAlive(), "threads not alive");
            ThreadInfo[] dump = mx.dumpAllThreads(false, false, 5);
            boolean platformVisible = contains(dump, platform.threadId());
            boolean virtualVisible = contains(dump, virtual.threadId());
            ThreadInfo virtualInfo = mx.getThreadInfo(virtual.threadId());
            boolean bounded = Arrays.stream(dump)
                    .allMatch(info -> info == null || info.getStackTrace().length <= 5);
            check(platformVisible, "missing platform thread");
            check(!virtualVisible, "virtual thread unexpectedly reported");
            check(virtualInfo == null, "getThreadInfo should omit virtual");
            check(bounded, "max depth exceeded");
            System.out.println("platform-visible=" + platformVisible);
            System.out.println("virtual-visible=" + virtualVisible);
            System.out.println("virtual-getThreadInfo-null=" + (virtualInfo == null));
            System.out.println("bounded-depth-at-most-5=" + bounded);
        } finally {
            release.countDown();
            platform.join(5000);
            virtual.join(5000);
            check(!platform.isAlive() && !virtual.isAlive(), "threads still alive");
        }
        System.out.println("workers-finished=true");
        System.out.println("tests=PASS");
    }
}
~~~

### 8.4. Compiling and Running

~~~bash
javac -encoding UTF-8 --release 21 VirtualThreadScopeDemo.java
java VirtualThreadScopeDemo
~~~

**Actual stdout** on OpenJDK 24 targeting Java 21:

~~~text
platform-visible=true
virtual-visible=false
virtual-getThreadInfo-null=true
bounded-depth-at-most-5=true
workers-finished=true
tests=PASS
~~~

### 8.5. Meaning of Output

- `platform-visible=true`: the platform thread is in the dump.
- `virtual-visible=false`: the virtual thread is still alive yet excluded from the `ThreadMXBean` dump.
- `virtual-getThreadInfo-null=true`: Javadoc specifies `ThreadMXBean` provides no info for a virtual thread ID.
- `bounded-depth-at-most-5=true`: `maxDepth=5` applies to the `ThreadInfo[]` returned for platform threads.
- `workers-finished=true`: both had their latch released and joined cleanly.
- `tests=PASS`: confirms API boundaries rather than detecting a terminated thread.

This is a critical example for Java 21+ applications using `Executors.newVirtualThreadPerTaskExecutor()` or structured concurrency. Never display `ThreadMXBean.getThreadCount()` with the label "total app threads including virtual threads"; that metric would be misleading.

## 9. Appropriate JDK Tools for Observing Virtual Threads

### 9.1. `jcmd Thread.dump_to_file` (Modern JDKs)

For a running runtime with a PID and proper diagnostic permissions:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json thread-dump.json
~~~

~~~bash
jcmd <pid> Thread.dump_to_file -format=plain thread-dump.txt
~~~

These are **illustrative commands**—replace `<pid>` with the real PID and run only on processes you are authorized to manage. Per Java SE 26 documentation, this command writes a plain-text or JSON dump file **containing both platform and virtual threads**. The JSON file is meant for analysis tools; do not assume every field in the format remains immutable across JDK versions without parser tests.

**Difference from `ThreadMXBean`:** this dedicated collection command can observe virtual threads, but it has distinct properties. Oracle documentation notes the dump **is not a stop-the-world globally consistent snapshot**; it collects threads without pausing the whole JVM, includes per-thread timestamps and formatted lock information, and **does not perform deadlock detection**. Thus, it is not "just `ThreadMXBean.dumpAllThreads` with identical semantics plus virtual threads".

### 9.2. `jcmd Thread.print`

~~~bash
jcmd <pid> Thread.print -l
~~~

In Java SE 26, `Thread.print` displays platform threads and **mounted virtual threads**, with `-l` adding `java.util.concurrent` lock details. Do not equate this command with `Thread.dump_to_file` when you need "all virtual threads", because `Thread.print` has different virtual-thread coverage. `Thread.dump_to_file` is documented as exporting all threads to a file.

### 9.3. Java Flight Recorder

**JFR (Java Flight Recorder)** helps investigate time-based events such as monitor enter, thread park, lock contention, and virtual thread events depending on JDK/configuration. It is useful when a snapshot cannot answer **when the issue happened, how long it lasted, and how often it recurred**.

Do not blindly enable every high-frequency event in production; choose recording settings, sampling/thresholds, retention, redaction, and access controls per security and operations policy.

### 9.4. Thread Dumps Can Contain Sensitive Data

Stack traces and thread names can expose:
- internal class/package/module names;
- business logic;
- usernames/tenant IDs in thread names;
- secrets if applications put them in thread-local names or unsafe diagnostic messages;
- system structure and libraries.

Never send raw dumps to public logs, unsecured tickets, or user-facing HTTP endpoints. Enforce admin privileges, retention periods, file permissions, encryption at rest when required, and proper deletion policies.

## 10. Deadlock Detection vs. Dumping Lock Ownership

`ThreadMXBean` provides two deadlock-checking paths for **platform threads**:

~~~java
long[] monitorCycles = mx.findMonitorDeadlockedThreads();
long[] monitorOrSynchronizerCycles =
        mx.isSynchronizerUsageSupported()
        ? mx.findDeadlockedThreads()
        : null;
~~~

This is a **snippet**, not a standalone program. Both APIs return an **array of thread IDs** if a deadlock is found, or **`null`** if none is detected (distinguish `null` from an empty array when designing reporting). `findDeadlockedThreads()` may throw `UnsupportedOperationException` if the JVM does not support synchronizer usage; check support as shown above. A `null` in the unsupported branch of this snippet **must not be interpreted as "no deadlock"**; record an `unsupported` status separately.

### 10.1. Monitor-Only Deadlock

Thread A holds monitor X and waits for monitor Y; thread B holds Y and waits for X. `findMonitorDeadlockedThreads()` finds cycles involving object monitors. It **does not** detect `ReentrantLock`-only deadlocks or cycles involving virtual threads.

### 10.2. Mixed Monitor and Ownable Synchronizer Deadlock

If thread A holds monitor M and waits on `ReentrantLock` R, while B holds R and waits on M, `findDeadlockedThreads()` can detect cycles mixing monitors and ownable synchronizers, provided the JVM supports it. `findMonitorDeadlockedThreads()` is insufficient for this case.

### 10.3. Not Every "Hang" Is Detected as a Deadlock

A request can hang due to:
- waiting on a database query or network I/O;
- waiting on a `CountDownLatch` with no owning thread;
- waiting for `Semaphore` permits;
- thread pool starvation;
- lock convoy or long critical sections;
- infinite loops or CPU starvation;
- a virtual thread or structured task waiting on a resource.

These cases may not form a deadlock cycle within `ThreadMXBean`'s scope. **`findDeadlockedThreads() == null` does not prove the application is healthy.** Combine latency metrics, tracing, application logs, and appropriate diagnostics.

### 10.4. Do Not Create Real Deadlocks in Default Tests

Intentionally creating two deadlocked non-daemon threads can prevent the JVM from exiting and disrupt build agents. The demo in this lesson uses **latches with cleanup** to clearly produce `BLOCKED`/`WAITING` states without causing a real deadlock. If you need a hands-on deadlock detection exercise, put it in a separate test process with a timeout, isolated, and keep it out of production.

## 11. Designing a Safe Diagnostic Endpoint

A "dump threads" feature in an application admin tool needs clear policies:

1. **Admin-only access**; authentication, authorization, and auditing must happen before invoking the API.
2. Limit **rate** and concurrency, e.g., at most one snapshot running at a time.
3. Bound **`maxDepth`**, line count, serialized byte size, and dump retention time.
4. **Do not log full `ThreadInfo.toString()`** directly on every periodic request.
5. Redact/control **thread names**, class paths, and sensitive data.
6. Clearly tag **capability flags**, JDK version, timestamp, and PID/JVM identity.
7. Note that `ThreadMXBean` sees only **platform threads** on Java 21+.
8. Run diagnostics on a deadline-bounded worker/background thread without creating tight polling loops.
9. Emit metrics for dump duration and thread count, and prevent dump files from growing unbounded.
10. If virtual threads are needed, follow ops procedures using `jcmd Thread.dump_to_file`/JFR rather than making false promises from the MXBean.
11. Never use a snapshot to trigger `Thread.stop()` or manually "unlock" another thread's monitor; those actions are unsafe.
12. Distinguish **security** concerns (who can view dumps) from **correctness** concerns (bounded dump coverage).

### 11.1. Compact Report Schema Example

~~~text
timestampUtc=...
jvmId=...
source=ThreadMXBean.dumpAllThreads
scope=platform-threads-only
monitorUsageSupported=true/false
synchronizerUsageSupported=true/false
requestedMaxDepth=16
capturedPlatformThreads=N
redactedSensitiveNames=true
snapshotConsistency=best-effort
~~~

This is only an **illustrative schema template**, not stdout from a runnable program. `N` comes from `snapshot.length` at that moment; do not treat it as the count of all Java virtual threads.

### 11.2. Do Not Use `identityHashCode` as an External JVM Identity

`MonitorInfo`/`LockInfo.getIdentityHashCode()` helps correlate lock objects **within a process at snapshot time**, not as a stable ID across restarts or a guaranteed unique identifier. Combine class name, owner, stack, and correlation context to avoid wrong conclusions.

### 11.3. Guarding When the JVM Lacks Support

A diagnostic endpoint can report:

~~~java
boolean haveMonitors = mx.isObjectMonitorUsageSupported();
boolean haveSynchronizers = mx.isSynchronizerUsageSupported();

ThreadInfo[] infos = mx.dumpAllThreads(haveMonitors, haveSynchronizers);

String monitorStatus = haveMonitors ? "collected" : "unsupported";
String syncStatus = haveSynchronizers ? "collected" : "unsupported";
~~~

**Snippet**. A common bug is printing `getLockedMonitors().length == 0` when the capability is `false` and reporting "no monitor locks": that report is **semantically wrong**. Always surface unavailable/unsupported status explicitly.

## 12. Common Mistakes and Fixes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Calling `dumpAllThreads(true, true)` without checking the JVM | May throw `UnsupportedOperationException` | Query both capability flags |
| Seeing empty arrays from `dumpAllThreads(false, false)` and concluding no locks exist | Flags disabled ownership collection | Enable flags when supported |
| Treating monitors and synchronizers as identical | Intrinsic monitors and AQS ownership differ | Analyze `MonitorInfo` vs. `LockInfo` |
| Using `getLockedSynchronizers()` to find all Java locks | Covers ownable synchronizers only | Combine with application diagnostics |
| Concluding `WAITING` = deadlock | `WAITING` has many normal causes | Check lock owner, frames, deadlines, progress |
| Concluding `BLOCKED` = deadlock | May just be temporary lock contention | Compare multiple snapshots |
| Confusing `getLockInfo` with `getLockedMonitors` | Waiting lock differs from held locks | Correlate waiter and owner info |
| Reading `getLockOwnerId() == -1` as "no owner" | Owner may simply be unknown | Report owner unknown |
| Treating `MonitorInfo` stack depth as nesting level | It is an index into the stack trace | Read `getLockedStackFrame` properly |
| Hardcoding internal `ReentrantLock$NonfairSync` | Provider/JDK implementation detail | Rely on API fields and multiple signals |
| Using `identityHashCode` as a global lock ID | Not globally unique or stable | Combine with per-process context |
| Treating a snapshot as strictly atomic | Thread states change during collection | Record timestamp, repeat safely |
| Calling `dumpAllThreads(..., maxDepth)` in Java 6 source | Three-arg overload added in Java 10 | Compile targeting Java 10+ |
| Using virtual thread APIs with `--release 17` | Virtual threads arrived in Java 21 | Separate Java 21+ source files |
| Treating MXBean thread count as all threads on Java 21+ | Platform threads only | Use virtual-aware diagnostics |
| Assuming `getThreadInfo(vtId) == null` means thread died | Virtual threads are not tracked | Use `jcmd`/JFR when needed |
| Treating `findDeadlockedThreads() == null` as no hangs | Detects only specific lock-cycle types | Investigate locks, I/O, resource starvation |
| Leaving deliberate deadlocks in unit tests | JVM/build may hang forever | Isolated process with timeout or latch fixture |
| Taking snapshots every 10ms in production | High overhead and huge data volume | Rate limits, trigger-based captures |
| Dumping stacks to public APIs/logs | May leak internals/PII | Admin-only, redaction, retention |
| Enabling contention monitoring just to view locks | Unnecessary and adds overhead | Use separate ownership capabilities |
| Using `Thread.stop()`/`suspend()` to fix hangs | Unsafe/legacy | Fix lock ordering, timeouts, cancellation |
| Sending thread dumps without JDK/scope metadata | Easy to misread virtual/platform coverage | Include JDK, flags, timestamp |
| Treating `Thread.print` as identical to `dump_to_file` | Virtual-thread coverage differs | Pick the tool matching your need |
| Confusing `maxDepth` with max thread count | Bounds frames per thread only | Enforce a separate output quota |

## 13. Testing and Deployment Checklist

| Test | Expectation |
| --- | --- |
| `ManagementFactory.getThreadMXBean` | Returns the process's `ThreadMXBean` |
| `isObjectMonitorUsageSupported` | Explicitly logs capability |
| `isSynchronizerUsageSupported` | Explicitly logs capability |
| `dumpAllThreads(true, true)` on supporting VM | Includes `MonitorInfo`/`LockInfo` when locks are actually held |
| `dumpAllThreads(false, false)` | Owned lock arrays are empty due to flags |
| `dumpAllThreads(false, false, 5)` | Each stack has ≤ 5 frames |
| `dumpAllThreads(..., -1)` | `IllegalArgumentException` |
| Monitor owner holds `synchronized` | `LockedMonitors` contains matching object |
| Monitor waiter waits on `synchronized` | `ThreadState` is `BLOCKED` |
| Monitor waiter `getLockOwnerId` | Points to owner if identified by JVM |
| `MonitorInfo` `identityHash` | Matches the fixture monitor |
| `MonitorInfo` `lockedStackDepth` | Valid index when frame is available |
| `ReentrantLock` owner | `LockedSynchronizers` contains ownable lock |
| `ReentrantLock` waiter | Matching owner ID/lock target |
| Owner releases latch | Both waiters finish |
| `getThreadInfo(ids, flags)` | Fetches targeted platform thread, `null` when gone |
| Platform and virtual alive together | Only platform thread appears in `ThreadMXBean` dump |
| `getThreadInfo(virtualId)` | `null` |
| `maxDepth=0` | No stack frames |
| Virtual-aware `jcmd` dump | Includes virtual threads per tool and JDK |
| `findMonitorDeadlockedThreads` | Monitor cycles only (if present) |
| `findDeadlockedThreads` | Monitor + ownable cycles, no virtual threads |
| Contention monitoring disabled | Lock info can still be collected independently |
| JVM capability `false` | Reports unsupported, not zero locks |
| No deadlock in fixture | Tests finish with no leaked workers |
| Apps with many threads | Diagnostics have rate/output limits |
| JDK 17/21/26 upgrades | Regression tests and appropriate semantics |
| Remote JMX access | No unauthenticated diagnostic exposure |
| Log output | Contains no sensitive names/stack data |
| Cleanup | Releases, joins, no latches/locks held forever |

### 13.1. Difficult Cases Requiring Additional Evidence

- A thread in `WAITING` via `LockSupport.park` without a `LockInfo` identifying a clear owner.
- A thread in `RUNNABLE` with low CPU usage due to native syscalls or I/O; Java `Thread.State` is not an absolute OS scheduler state.
- A Java 21+ app with hundreds of thousands of virtual threads while `ThreadMXBean` reports only a few dozen platform threads.
- Contention on a `StampedLock` or read lock, where `getLockedSynchronizers()` does not list an owner like `ReentrantLock`.
- A slow request caused by a DB row lock or remote service; JVM `findDeadlockedThreads` cannot detect it.
- A deadlock involving only virtual threads; `ThreadMXBean` does not recognize it.
- A thread terminating during a dump, causing `null` results in `getThreadInfo(ids)`.

These scenarios are not automatic bugs in the API. They require traces/metrics, different tools, or a broader diagnostic model.

## 14. Self-Assessment Questions

**1.** How does `dumpAllThreads(true, true)` differ from `dumpAllThreads(false, false)`?

**Answer:** Both collect stack traces of live platform threads; `true, true` also includes **held** monitors and ownable synchronizers if supported by the JVM.

**2.** What happens if `isSynchronizerUsageSupported() == false` and you still call `dumpAllThreads(false, true)`?

**Answer:** It may throw `UnsupportedOperationException`; always check capabilities first.

**3.** Do you need to call `setThreadContentionMonitoringEnabled(true)` to obtain `MonitorInfo`?

**Answer:** No, that is a separate contention-duration feature.

**4.** Does `getLockedMonitors()` return locks a thread is waiting on or holding?

**Answer:** Currently **held** at snapshot time.

**5.** What does `getLockInfo()` in `ThreadInfo` report?

**Answer:** The lock the thread is blocked/waiting on, if any and known to the JVM.

**6.** What is `MonitorInfo.getLockedStackDepth()`?

**Answer:** The index of the stack frame where the monitor was acquired, or negative if unknown; not the nested-lock count.

**7.** Is `MonitorInfo.getLockedStackFrame()` always non-null?

**Answer:** No, it is `null` when frame information is unavailable.

**8.** Does `ReentrantLock` always appear under the exact class name `ReentrantLock`?

**Answer:** No, `LockInfo` may report an internal implementation such as `ReentrantLock$...Sync`.

**9.** Is `ReentrantReadWriteLock.ReadLock` guaranteed to be listed as an ownable synchronizer?

**Answer:** No. Documentation cites the **write lock**, not the read lock, as an example ownable synchronizer.

**10.** Does `Thread.State.BLOCKED` mean deadlock?

**Answer:** No. It only indicates waiting on a monitor; deadlock requires an ownership/waiting cycle.

**11.** Does `Thread.State.WAITING` occur only when waiting on `ReentrantLock`?

**Answer:** No, many mechanisms wait this way, such as `CountDownLatch`, `Object.wait`, `join`, and `park`.

**12.** Does `ThreadMXBean` list Java 21+ virtual threads?

**Answer:** No, platform threads only.

**13.** What does `getThreadInfo(virtualThread.threadId())` return while the virtual thread is alive?

**Answer:** `null` per the current contract.

**14.** Which JDK tool can dump both platform and virtual threads?

**Answer:** `jcmd <pid> Thread.dump_to_file -format=json|plain <file>` on supported JDKs.

**15.** Does `jcmd Thread.dump_to_file` automatically detect deadlocks?

**Answer:** No; it generates a thread dump that requires analysis or separate deadlock tools/APIs.

**16.** How do `findMonitorDeadlockedThreads` and `findDeadlockedThreads` differ?

**Answer:** The first checks object monitors; the second checks monitors and ownable synchronizers if supported by the JVM; neither detects cycles involving virtual threads.

**17.** Does `dumpAllThreads(..., 8)` mean collect only eight threads?

**Answer:** No, it limits stack traces to at most eight frames **per thread**.

**18.** When `getLockOwnerId() == -1`, can you conclude nobody holds the lock?

**Answer:** No. It means the owner could not be determined through the API at snapshot time.

**19.** Should you expose a public HTTP endpoint allowing anyone to download thread dumps?

**Answer:** No; stacks and thread names can be sensitive, and collection incurs cost. Restrict to authorized admins with quotas/auditing/redaction.

**20.** Should you call `Thread.stop()` to terminate a thread holding a monitor seen in a dump?

**Answer:** No. That is unsafe; fix concurrency design, lock ordering, bounded waits/cancellation, and monitoring.

### Hands-On Exercises

1. Run `ThreadDumpLocksDemo.java` and verify all 12 stdout lines on a JDK supporting monitor/synchronizer usage.
2. Change `dumpAllThreads(monitors, synchronizers)` to `dumpAllThreads(false, false)` and observe why ownership arrays become empty.
3. Call `dumpAllThreads(monitors, synchronizers, 3)` and check the stack frame count; discuss the effect on `MonitorInfo.getLockedStackFrame`.
4. Add redacted logging for `info.getThreadName()`/`getThreadState()`, avoiding hardcoding object names from production.
5. Print `getLockInfo()` of the monitor waiter and verify `identityHashCode` matches `MONITOR`.
6. Print `getLockedSynchronizers()` of the owner and explain why `ReentrantLock$NonfairSync` is an implementation detail.
7. Swap `ReentrantLock` for `ReentrantReadWriteLock.WriteLock` and test ownable synchronizer capture.
8. Use `ReentrantReadWriteLock.ReadLock` and observe the limits of the ownership model.
9. Test `getThreadInfo(new long[]{id}, true, true)` against a simulated unsupported policy fallback, ensuring unsupported is never reported as 0.
10. Call `dumpAllThreads(false, false, 0)` and verify stack trace arrays are empty.
11. Call `dumpAllThreads(false, false, -1)` and assert `IllegalArgumentException` (in an isolated unit test).
12. Run `VirtualThreadScopeDemo.java` with `--release 21`, confirming the virtual thread stays alive yet lacks `ThreadInfo`.
13. Compare `ThreadMXBean.getThreadCount()` with the number of running virtual tasks on Java 21+, explaining the scope difference.
14. Use `jcmd <pid> Thread.dump_to_file -format=json <file>` in an authorized test and compare virtual-thread coverage.
15. Try `jcmd <pid> Thread.print -l` and explain why its coverage differs from `dump_to_file`.
16. Use JFR to observe a long monitor enter event with an appropriate threshold and configuration.
17. Design a diagnostic MXBean or admin command exposing only **aggregated** thread counts/lock symptoms without leaking full stacks.
18. Write a `ThreadInfo` parser that summarizes `BLOCKED` thread counts by class name without putting PII into logs.
19. Take two snapshots a few seconds apart to check whether an owner truly holds a lock for an extended duration.
20. Build an incident response runbook: authorized capture → redact → correlate traces → fix root cause → cleanup.
21. Test a lock ordering issue in a **separate test process with a timeout**, avoiding deadlocked threads inside the main build process.
22. Test worker cleanup when an assertion intentionally fails, ensuring latch release and joins do not hang the JVM.

## 15. Still-Applicable Official References

- [Oracle Java SE 26 — ThreadMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html): two- and three-parameter `dumpAllThreads`, capabilities, deadlocks, and virtual-thread exclusion.
- [Oracle Java SE 26 — ThreadInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadInfo.html): thread state, lock owner, `lockedMonitors`/`lockedSynchronizers`, and MXBean mapping.
- [Oracle Java SE 26 — MonitorInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MonitorInfo.html): monitor identity, `lockedStackDepth`/`lockedStackFrame`.
- [Oracle Java SE 26 — LockInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/LockInfo.html): ownable synchronizer identity.
- [Oracle Java SE 26 — ManagementFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ManagementFactory.html): `getThreadMXBean` and platform management access.
- [Oracle Java SE 26 — Thread](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html): platform/virtual threads, states, IDs.
- [Oracle Java SE 26 — ReentrantLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): ownable exclusive locks.
- [Oracle Java SE 26 — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): write lock vs. read lock.
- [Oracle Java SE 26 — AbstractOwnableSynchronizer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/AbstractOwnableSynchronizer.html): ownable synchronizers contract.
- [Oracle Java SE 26 — CountDownLatch](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html): synchronization fixture without permanent deadlock.
- [Oracle Java SE 26 — Thread.State](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.State.html): `BLOCKED`/`WAITING`/`TIMED_WAITING`.
- [Oracle Java SE 26 — MBeanServer](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MBeanServer.html): Threading MXBean access via JMX.
- [Oracle Java SE 26 — jcmd tool](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html): `Thread.dump_to_file` and `Thread.print`.
- [Oracle Java SE 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html): virtual-thread-aware dumps, JFR/observability.
- [Oracle Java SE 26 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/26/jfapi/): recording and diagnostics.
- [Oracle Java SE 21 — ThreadMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html): virtual threads excluded since Java 21.
- [Oracle Java SE 17 — ThreadMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadMXBean.html): Java 17 target and method availability.
- [Oracle Java SE 17 — ThreadInfo](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadInfo.html): lock type/info for the Java 17 demo.

**Key takeaways:** `ThreadMXBean.dumpAllThreads(lockedMonitors, lockedSynchronizers)` remains a **current** API for capturing **platform-thread** stacks plus held monitor/ownable synchronizer information. **Both flags must be paired with capability checks**; `false, false` returns empty lock arrays because data was not requested, not as proof of zero contention. `MonitorInfo` shows the held monitor and frame when available; `LockInfo` shows the held ownable synchronizer, while `getLockInfo()`/`getLockOwnerId()` help analyze the waiting thread. **Java 21+ virtual threads do not appear in `ThreadMXBean`**; to inspect both thread kinds, use `jcmd Thread.dump_to_file` or JFR per operational procedures. Never use snapshots to control synchronization, never capture high-frequency dumps, and never expose management data publicly.
