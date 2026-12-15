# Distinguishing Monitors from Ownable Synchronizers When Monitoring Java Threads

When analyzing a multithreaded Java application, you may encounter two categories of synchronization resources in `ThreadInfo`: **object monitors** and **ownable synchronizers**. Both can guarantee mutually exclusive access, yet they are **two distinct kinds of synchronization objects**; how they are acquired, how threads wait on them, and how the JVM reports lock details all differ.

- An **object monitor** is an intrinsic lock (*intrinsic monitor*) associated with a Java object, typically acquired when entering `synchronized (someObject)` or a `synchronized` method. A thread waiting **to enter** a monitor usually has state **`BLOCKED`**.
- An **ownable synchronizer** is a synchronizer with the concept of **a single exclusive owner thread**. Java provides `java.util.concurrent.locks.AbstractOwnableSynchronizer` as its base; the most familiar example in this lesson is **`ReentrantLock`** (internally backed by `AbstractQueuedSynchronizer`/AQS). A thread contending on `ReentrantLock.lock()` typically **parks** and appears in state **`WAITING`** rather than `BLOCKED`.
- **`ThreadInfo.getLockedMonitors()`** returns `MonitorInfo[]` for object monitors **currently owned by the thread**.
- **`ThreadInfo.getLockedSynchronizers()`** returns `LockInfo[]` for ownable synchronizers **currently owned by the thread**.
- **`ThreadInfo.getLockInfo()`** describes the object the thread **is waiting on**, which may be a monitor, synchronizer/parking blocker, or another wait target. Do not confuse it with **the list of locks the thread owns**.

In particular, `ThreadMXBean` in **Java SE 26 monitors platform threads only**; these APIs **do not support retrieving information about individual virtual threads**. If an application uses virtual threads, use version-appropriate observability tools and APIs such as `jcmd Thread.dump_to_file` and scheduler monitoring—never assume `ThreadMXBean.dumpAllThreads` includes virtual threads.

This lesson belongs to the **Thread Monitoring** group and focuses on **"Distinguishing Monitors from Ownable Synchronizers"**. Only currently valid Java APIs for **Java 17+ / Java SE 26** are used, avoiding obsolete synchronization techniques. The complete Java 17+ example spawns 4 **platform threads**, simulates contention on `synchronized` and `ReentrantLock`, uses `ThreadMXBean` to take detailed snapshots, and verifies **23/23 assertions PASS** on the JDK in the working environment. The program creates no unrecoverable deadlock, opens no network ports, and cleans up in `finally`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain intrinsic monitors and ownable synchronizers according to Java Management concepts.
2. Distinguish `synchronized`/`Object.wait()` from `ReentrantLock`/`Condition.await()`.
3. Use `ManagementFactory.getThreadMXBean()` and check `isObjectMonitorUsageSupported()` and `isSynchronizerUsageSupported()`.
4. Understand how `Thread.State.BLOCKED` (waiting to enter a monitor) differs from `WAITING`/`TIMED_WAITING` (waiting for notification, join, park, or timed waits).
5. Read `getLockedMonitors`/`getLockedSynchronizers` to identify **held locks**.
6. Read `getLockInfo`/`getLockOwnerId`/`getLockOwnerName` to identify **waited-on locks** and **owner threads**, when supplied by the JVM.
7. Understand that `MonitorInfo` is a subclass of `LockInfo` adding `getLockedStackDepth` and `getLockedStackFrame`.
8. Know that `LockInfo.getClassName` and `getIdentityHashCode` describe the lock object, not a business identifier.
9. Explain why `ReentrantLock` has an internal ownable synchronizer, while `Semaphore` and shared read locks do not automatically have a single exclusive owner.
10. Distinguish `findMonitorDeadlockedThreads` from `findDeadlockedThreads`.
11. Recognize that thread contention monitoring is **distinct** from collecting lock ownership.
12. Avoid using `ThreadInfo` snapshots for runtime synchronization decisions (TOCTOU).
13. Evaluate snapshot/dump impact with many threads and the virtual-thread limitations.
14. Run the verified test program, interpret all 23 `PASS` labels, and apply the concepts to troubleshooting.

## 2. What Is a Monitor?

Every Java object can act as an intrinsic lock when entering a `synchronized` block:

```java
private final Object guard = new Object();

void increment() {
    synchronized (guard) {
        count++;
    }
}
```

This is a code snippet requiring a `count` field and enclosing class. When a thread enters `synchronized (guard)`, it owns **the monitor attached to the `guard` object**. Another thread trying to enter the same monitor must wait. If it cannot acquire the monitor immediately, the contending thread is reported by the JVM as **`BLOCKED`**.

Monitors are also acquired for `synchronized` instance methods (using `this`'s monitor) or `static synchronized` methods (using the corresponding `Class` object's monitor).

**A monitor is an object-level concept**—it does not require a programmer-created `Lock` or `ReentrantLock` object. A plain object such as `new Object()` can serve as a monitor lock.

### 2.1. A Monitor Can Be Acquired Reentrantly

`synchronized` is **reentrant**: the same thread can enter multiple `synchronized` blocks on the same monitor without blocking itself. The JVM tracks ownership and entry count. Only when exiting all corresponding blocks/methods is the monitor released for another thread to enter.

This resembles `ReentrantLock` in reentrancy, yet **reentrant behavior does not turn an intrinsic monitor into an AQS synchronizer**.

### 2.2. When a Thread Waits on a Monitor

Example:

```text
Thread A                       Thread B
    |                              |
synchronized (guard) {             |
    ...                            |
    hold guard                    synchronized (guard) {
    ...                            ^ waits to enter monitor -> BLOCKED
}                                  |
    |                            acquired guard
```

The `BLOCKED` state means the thread is waiting on a **monitor lock**, not a generic label for every kind of "not working". A thread waiting on file I/O, `LockSupport.park`, or `ReentrantLock.lock` does not normally enter `BLOCKED` merely because it is waiting.

### 2.3. `Object.wait` vs. Waiting to Enter `synchronized`

When a thread owning monitor `guard` calls `guard.wait()`, it **temporarily releases that monitor** and moves into **`WAITING`** (or `TIMED_WAITING` with a timeout) awaiting notify, interrupt, or spurious wakeup. Once awakened, it must re-acquire the monitor before continuing.

Therefore:

- **Waiting to enter a monitor**: `BLOCKED`.
- **Waiting inside `Object.wait()`**: `WAITING`/`TIMED_WAITING`, and the waited-on monitor has been released.
- **Waiting to re-acquire the monitor after wait**: may transition to `BLOCKED`.

A thread can still own **other monitors** while calling `wait` on a separate monitor; do not infer from `WAITING` that a thread holds no locks at all.

## 3. What Is an Ownable Synchronizer?

Per Java SE 26, `AbstractOwnableSynchronizer` is the base class for synchronizers that can be **exclusively owned** by a single thread. It provides owner tracking for subclasses and management/diagnostic tools. **`AbstractOwnableSynchronizer` itself does not manage locking or enforce mutual exclusion**; subclasses must update owner state appropriately.

`AbstractQueuedSynchronizer` (AQS) and `AbstractQueuedLongSynchronizer` extend this base. A `ReentrantLock` uses an internal synchronizer extending AQS; when a thread acquires the lock exclusively, monitoring can report **that internal synchronizer object** as what the thread owns.

```java
ReentrantLock lock = new ReentrantLock();

lock.lock();
try {
    // Critical section.
} finally {
    lock.unlock();
}
```

This is a syntactically complete snippet when placed inside a method with `import java.util.concurrent.locks.ReentrantLock`. The `lock()/try/finally/unlock()` pattern is standard current practice; never allow `unlock()` to be skipped on an exception.

### 3.1. Ownable Is Not Simply "Any Lock Object"

Any Java object can be used in `synchronized (object)`, **including a `ReentrantLock` instance**. However, that uses **the `ReentrantLock` object's intrinsic monitor**, not `lock.lock()` acquisition on the internal synchronizer.

These two blocks **do not lock against each other under the same mechanism**:

```java
ReentrantLock lock = new ReentrantLock();

// Acquires the intrinsic monitor of the Java object "lock".
synchronized (lock) {
    // Contends only with code using synchronized (lock).
}

// Acquires the exclusive lock of the AQS synchronizer inside ReentrantLock.
lock.lock();
try {
    // Contends only with lock()/tryLock()/lockInterruptibly().
} finally {
    lock.unlock();
}
```

This is an illustrative snippet; never mix the two mechanisms to guard the same shared state. If thread A runs `synchronized(lock)`, thread B can still call `lock.lock()`; they do not mutually protect the critical section.

### 3.2. Related `java.util.concurrent` Mechanisms

| Mechanism | Concept of exclusive owner? | What JVM `ThreadMXBean` may report |
| --- | --- | --- |
| `synchronized (obj)` | Has an intrinsic object monitor owner. | `MonitorInfo` in `getLockedMonitors()`. |
| `ReentrantLock.lock()` | Has a single exclusive owner thread. | `LockInfo` for the internal AQS synchronizer in `getLockedSynchronizers()`. |
| `ReentrantReadWriteLock.WriteLock` | Exclusive writer has an owner. | Can appear as an ownable synchronizer while the write lock is held. |
| `ReentrantReadWriteLock.ReadLock` | Multiple readers may hold concurrently; no single exclusive owner in the same model. | Do not assume each reader appears as an ownable lock. |
| `Semaphore` | Manages permits; typically not tied to one exclusive owner thread. | Do not equate held permits with ownable synchronizer ownership. |
| `CountDownLatch` | Waits for count to reach 0; not an exclusive-owner model. | Waiters may park on an internal synchronizer; that does not mean the latch is "owned" like `ReentrantLock`. |
| `Condition.await()` | Waiter normally releases its associated lock while waiting. | May be `WAITING` with a parking blocker; does not hold the ownable lock while awaiting. |
| `LockSupport.park()` | Pure park/unpark primitive. | `WAITING`/`TIMED_WAITING`; has no automatic exclusive owner. |

**Not every AQS subclass or `Lock` implementation is automatically an ownable synchronizer reportable by `ThreadMXBean`.** Owner reporting depends on the design and whether the synchronizer updates its owner state.

### 3.3. Why Are `ReentrantLock` Waiters Usually `WAITING`?

`ReentrantLock` queues and parks threads that fail to acquire the lock. When a thread is parked, its `Thread.State` is typically **`WAITING`** (or `TIMED_WAITING` for timed waits) rather than `BLOCKED`, because `BLOCKED` is reserved for **monitor acquisition**.

This difference is helpful when reading thread dumps:

```text
synchronized (monitor) contention
    -> Thread.State.BLOCKED
    -> waiting for object monitor
    -> owner holds object monitor

ReentrantLock.lock() contention
    -> usually Thread.State.WAITING
    -> parking on AQS sync
    -> owner holds ownable synchronizer
```

Do not turn "WAITING means ReentrantLock" into an absolute rule: `Object.wait()`, `Thread.join()`, and `LockSupport.park()` also put threads into `WAITING`.

## 4. `ThreadMXBean`: Observing Both Lock Types

`ThreadMXBean` is the management interface from the `java.management` module. Obtain the platform MXBean via:

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
```

Both classes are in `java.lang.management`. In the JMX platform `MBeanServer`, the standard `ObjectName` for the threading bean is `java.lang:type=Threading`.

**Check capabilities before requesting detailed snapshots**:

```java
boolean monitors = bean.isObjectMonitorUsageSupported();
boolean synchronizers = bean.isSynchronizerUsageSupported();
```

If unsupported and you still call `getThreadInfo(ids, true, true)`, Javadoc permits throwing `UnsupportedOperationException`. Never hardcode that every JVM/provider supports them. The runnable example in Section 9 has an explicit `SKIPPED` branch when capabilities are absent instead of reporting misleading lock data.

### 4.1. Capturing a Detailed Snapshot

```java
long[] threadIds = {ownerId, waiterId};
ThreadInfo[] infos = bean.getThreadInfo(threadIds, true, true);
```

In this overload:

- First `true`: requests the list of held **monitors**.
- Second `true`: requests the list of held **ownable synchronizers**.
- Results align with the **input ID order**, though any slot may be `null` if the thread terminated, does not exist, or is unsupported.
- This call captures stack traces and synchronization info; it can be costly when many threads exist.
- The `getThreadInfo(ids, true, true, maxDepth)` overload on Java 17+ bounds stack depth, though it still requires capability support.

If you call `getThreadInfo(id)` or `getThreadInfo(ids, false, false)`, both locked monitor and synchronizer arrays **are empty**, **even when the thread holds locks**. That does not prove the app uses no locks—you simply **did not request** ownership metadata.

### 4.2. API Reference Table for Accurate Reading

| API | Return type | Question answered |
| --- | --- | --- |
| `ThreadInfo.getThreadState()` | `Thread.State` | What JVM state is the thread in? |
| `ThreadInfo.getLockedMonitors()` | `MonitorInfo[]` | Which object monitors does the thread **own**? |
| `ThreadInfo.getLockedSynchronizers()` | `LockInfo[]` | Which ownable synchronizers does the thread **own**? |
| `ThreadInfo.getLockInfo()` | `LockInfo` or `null` | Which lock/blocker is the thread **waiting on**? |
| `ThreadInfo.getLockOwnerId()` | ID or `-1` | Owner of the object the thread waits on, if known? |
| `ThreadInfo.getLockOwnerName()` | Name or `null` | Owner name, if known? |
| `ThreadInfo.getStackTrace()` | `StackTraceElement[]` | Which call is the thread executing or waiting in? |
| `MonitorInfo.getLockedStackDepth()` | `int` | Frame index where the monitor was acquired, if available. |
| `MonitorInfo.getLockedStackFrame()` | `StackTraceElement` or `null` | Frame where the monitor was acquired. |
| `LockInfo.getClassName()` | `String` | Runtime class of the reported lock/blocker. |
| `LockInfo.getIdentityHashCode()` | `int` | `System.identityHashCode` of the lock/blocker. |

**Be careful with `getLockInfo`:** it describes the object **being waited on**, not "the only lock the thread owns". An owner thread can hold a `ReentrantLock` while simultaneously `WAITING` on a `CountDownLatch`; in that case `getLockInfo()` may point to the internal latch synchronizer while `getLockedSynchronizers()` shows the held lock.

### 4.3. `MonitorInfo` Extends `LockInfo`

`MonitorInfo extends LockInfo`, so it includes `className` and `identityHashCode` plus its own metadata:

- `getLockedStackDepth()`: frame index in `ThreadInfo.getStackTrace()` where the monitor was acquired.
- `getLockedStackFrame()`: the corresponding acquisition frame if available.

An ownable synchronizer's `LockInfo` provides only **class name and identity hash** under the general contract, with no `getLockedStackFrame()` like `MonitorInfo`. Do not assume both arrays share the same structure.

### 4.4. `ReentrantLock` Name and Internal AQS Object

For `ReentrantLock`, `getLockedSynchronizers()` typically contains a `LockInfo` whose class name relates to **`ReentrantLock$NonfairSync`/`ReentrantLock$FairSync`** or a corresponding AQS subclass—**not necessarily the exact class name `java.util.concurrent.locks.ReentrantLock`**.

That is the **internal synchronizer owner**, not a public API to cast to `ReentrantLock`. Never hardcode exact private nested class names in application logic: implementation details can change across JDK versions.

The test example only verifies that the class name contains `ReentrantLock` and that the owner's `LockInfo` identity matches the waiter's `getLockInfo()` within the **same snapshot**.

## 5. Thread States: Read Accurately Without Over-Inferring

Per `Thread.State`:

| State | When common | Corresponding lock in this lesson |
| --- | --- | --- |
| `NEW` | Thread has not started. | No contention yet. |
| `RUNNABLE` | Runnable in the JVM; not necessarily burning CPU continuously. | May still hold a monitor or ownable lock. |
| `BLOCKED` | Waiting to acquire or re-acquire an **object monitor**. | `synchronized`; not every kind of wait. |
| `WAITING` | Waiting indefinitely due to `Object.wait`, `Thread.join`, `LockSupport.park`, etc. | Contended `ReentrantLock.lock()` is typically `WAITING`. |
| `TIMED_WAITING` | Bounded wait due to `sleep`, timed `wait`/`join`/`park`. | `tryLock(timeout)`/`Condition.await(timeout)` may appear here. |
| `TERMINATED` | Thread has finished. | `ThreadInfo` may no longer exist in snapshots. |

**Thread state is instantaneous**, not proof of contention severity over time. A thread might be `BLOCKED` and immediately become `RUNNABLE` once the owner releases the lock. Combine snapshots, timing, stack traces, owner chains, metrics, and repeated observations.

### 5.1. `BLOCKED` Is Not Synonymous with Deadlock

If thread A holds a monitor for 20 ms of work while B is `BLOCKED` waiting, that is normal contention. Deadlock requires a **mutual wait cycle** unable to progress under the lock model involved.

A thread `WAITING` on `ReentrantLock` also does not imply deadlock by itself. It can acquire the lock once the owner finishes.

### 5.2. One Thread Can Hold Both Lock Types

`ThreadInfo.getLockedMonitors()` and `getLockedSynchronizers()` do not partition threads into two disjoint sets. The same thread can do:

```java
synchronized (guard) {
    reentrant.lock();
    try {
        // Thread holds both an object monitor and an ownable synchronizer.
    } finally {
        reentrant.unlock();
    }
}
```

This is a snippet requiring `guard`/`reentrant`, imports, and object lifecycle. In that case **both arrays can be non-empty**. If a thread then waits on a condition/latch while holding another lock, carefully analyze full lock ordering to prevent deadlocks.

## 6. `ThreadMXBean` Does Not Replace Synchronization Tools

`ThreadInfo` data is a snapshot for **diagnostics**, not a primitive for making runtime decisions:

```text
if (threadInfo.getLockedMonitors().length == 0) {
    // Wrong: concluding it is safe to access shared data unlocked.
}
```

A snapshot can be stale the moment it returns. Even if no locks appear, another thread can acquire one immediately afterward. Concurrency correctness must use primitives like `synchronized`, `Lock`, concurrent collections, atomics, semaphores, and conditions—never management metadata.

**Especially important:** `ThreadMXBean.getThreadInfo` and `ThreadInfo.getLockOwnerId` are not access control mechanisms. Never use them to identify users/tenants or authorize business operations.

### 6.1. Thread Contention Monitoring Is a Separate Feature

`ThreadMXBean.isThreadContentionMonitoringSupported()` reports whether contention timing/counters can be measured. When supported, `setThreadContentionMonitoringEnabled(true)` enables statistics that may incur overhead.

- `ThreadInfo.getBlockedCount()`/`getBlockedTime()` primarily measure waiting on **monitor acquisition/re-entry**.
- `ThreadInfo.getWaitedCount()`/`getWaitedTime()` cover time spent in **`WAITING`/`TIMED_WAITING`** per the API.
- `getBlockedTime()`/`getWaitedTime()` may return `-1` when monitoring is disabled or unsupported.
- Never use `blockedTime` as the sole gauge for `ReentrantLock` contention; `ReentrantLock` typically parks in `WAITING` rather than monitor `BLOCKED`.
- Keep CPU time monitoring (`isThreadCpuTimeSupported`) separate from lock ownership; a CPU clock does not tell you which lock a thread awaits.

In the demo, **contention monitoring is not enabled** to avoid mutating global JVM configuration; it captures states/lock ownership and checks those facts directly.

## 7. Detecting Deadlocks: Monitor-Only vs. Including Ownable Synchronizers

`ThreadMXBean` provides two **non-equivalent** methods:

| Method | Detection scope | What is NOT guaranteed |
| --- | --- | --- |
| `findMonitorDeadlockedThreads()` | Cycles waiting on **object monitors** among platform threads. | Does not detect cycles using ownable synchronizers. |
| `findDeadlockedThreads()` | Cycles waiting on **object monitors or ownable synchronizers** among platform threads. | Does not detect every kind of resource deadlock; does not detect cycles involving virtual threads per Java SE 26 API. |

If the JVM does not support ownable synchronizer monitoring, `findDeadlockedThreads()` may throw `UnsupportedOperationException`. Both APIs are designed for troubleshooting and can be expensive.

### 7.1. Theoretical Example of a Monitor Deadlock

```text
Platform Thread A
  owns monitor X
  waits to acquire monitor Y

Platform Thread B
  owns monitor Y
  waits to acquire monitor X

=> findMonitorDeadlockedThreads can detect the cycle.
=> findDeadlockedThreads can also detect it.
```

### 7.2. Example of a `ReentrantLock` Deadlock

```text
Platform Thread A
  owns ReentrantLock L1 (ownable)
  waits to acquire ReentrantLock L2

Platform Thread B
  owns ReentrantLock L2 (ownable)
  waits to acquire ReentrantLock L1

=> findMonitorDeadlockedThreads lacks sufficient scope.
=> findDeadlockedThreads can detect the cycle.
```

These are **diagrams**, not executable code. The demo program below **intentionally avoids creating a real deadlock** to prevent hanging the JVM or leaving unrecoverable threads; it verifies ownership/waiting using bounded latches and `finally` release.

### 7.3. Prevent Deadlocks Instead of Only Detecting Them

Measures:

- Establish a **consistent lock ordering** across all code paths.
- Minimize the number of locks held simultaneously and shorten critical sections.
- Avoid slow I/O inside `synchronized` or `ReentrantLock` whenever possible.
- Use `tryLock(timeout)`/`lockInterruptibly` when design requires cancellation or giving up on waits.
- Ensure every `lock()` has a matching `unlock()` in `finally`.
- Never use `Thread.stop`, `Thread.suspend`, or deprecated/unsafe techniques to "solve" deadlocks.
- Review mixed monitor + ownable lock ordering in code reviews.
- Collect thread dumps and metrics during incidents.

## 8. Practical Diagnostic Tools

**In code**: use `ManagementFactory.getThreadMXBean()`, check support flags, and snapshot targeted thread IDs rather than continuously dumping every thread.

**On the system**: the JDK's `jcmd` provides commands for thread dumps, though command names and capabilities depend on JVM version; verify with:

```bash
jcmd -l
jcmd <pid> help
jcmd <pid> Thread.print -l
```

`<pid>` above is a placeholder in sample commands, not a literal README command. `Thread.print -l` is documented in Java SE 26 as printing **platform threads and mounted virtual threads** along with `java.util.concurrent` locks. On current JDKs, `Thread.dump_to_file` supports exporting all threads to a file in plain or JSON format, useful for analyzing virtual threads at scale:

```bash
jcmd <pid> Thread.dump_to_file -format=json /tmp/threads.json
```

**Paths and PIDs in these commands must be adapted to your machine, OS, and permissions.** Never run commands where you lack authorization, and never expose thread dumps that may contain sensitive data (class names, stack frames, arguments, and references). On Windows, use a valid Windows file path; `/tmp` is only a Linux example.

### 8.1. Important Limitations with Virtual Threads

Java 21+ provides virtual threads. Java SE 26 `ThreadMXBean` documentation emphasizes that it **does not support monitoring/management of virtual threads**; `getAllThreadIds()` includes only platform thread IDs, and `getThreadInfo(virtualThreadId)` returns `null`. `dumpAllThreads(...)` and `findDeadlockedThreads()` in the MXBean do not fully capture virtual threads.

Therefore:

- The demo uses platform-style `new Thread(...)` compatible with Java 17.
- Do not treat `ThreadMXBean.getThreadCount()` as the total of **platform + virtual** threads on modern JDKs.
- When investigating virtual thread contention, use supported tools such as `jcmd Thread.dump_to_file`, JFR events, and suitable observability.
- Do not repeat outdated claims that **every `synchronized` block causes virtual-thread pinning**; behavior has changed across recent JVM versions, so check your target JDK. This lesson does not use pinning as the criterion to distinguish monitors from ownable synchronizers.

## 9. Complete Example: `MonitorVsOwnableDemo.java`

The program sets up two contention scenarios:

**Scenario A — monitor:**

- `monOwner` enters `synchronized (monitor)` and holds the object monitor.
- `monWaiter` tries to enter the same block and becomes `BLOCKED`.
- Snapshot: `monOwner.getLockedMonitors` contains the exact identity hash of `monitor`; `monWaiter.getLockInfo` points to that monitor and `getLockOwnerId` points to `monOwner`.
- `MonitorInfo` carries the acquisition stack frame and depth.

**Scenario B — ownable synchronizer:**

- `synOwner` acquires `ReentrantLock` and holds it.
- `synWaiter` calls `lock()` and parks because the lock is held; its state is `WAITING`/`TIMED_WAITING` depending on timing.
- Snapshot: `synOwner.getLockedSynchronizers` contains the AQS `LockInfo`; `synWaiter.getLockInfo` matches its class/identity and `getLockOwnerId` points to `synOwner`.
- Do not confuse the internal AQS sync with an intrinsic monitor; `synOwner.getLockedMonitors()` is empty in this test case.

`CountDownLatch` holds the owners inside their critical sections for a controlled duration. `main` waits for both waiters to reach contention states (5-second deadline) before taking the snapshot. Finally `release.countDown()` wakes the owners, the threads exit, and they are joined.

**Requires no dependencies outside the JDK. Opens no network connections. Leaves no permanent locks or unrecoverable deadlocks.**

### 9.1. Complete Source

Save as **`MonitorVsOwnableDemo.java`**, UTF-8 encoded:

```java
import java.lang.management.LockInfo;
import java.lang.management.ManagementFactory;
import java.lang.management.MonitorInfo;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

public final class MonitorVsOwnableDemo {
    private static int passed;

    private static void check(String name, boolean condition) {
        if (!condition) throw new AssertionError(name);
        passed++;
        System.out.println(name + "=PASS");
    }

    private static void await(CountDownLatch latch) {
        try {
            if (!latch.await(10, TimeUnit.SECONDS)) {
                throw new AssertionError("Latch deadline exceeded");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }

    private static void untilBlocked(Thread monitorWaiter,
                                     Thread synchronizerWaiter)
            throws InterruptedException {
        long end = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
        while (System.nanoTime() < end) {
            Thread.State monitorState = monitorWaiter.getState();
            Thread.State syncState = synchronizerWaiter.getState();
            if (monitorState == Thread.State.BLOCKED
                    && (syncState == Thread.State.WAITING
                    || syncState == Thread.State.TIMED_WAITING)) {
                return;
            }
            Thread.sleep(5);
        }
        throw new AssertionError("Contending threads did not park/block");
    }

    private static ThreadInfo[] snapshot(
            ThreadMXBean bean, Thread... threads) {
        long[] ids = new long[threads.length];
        for (int i = 0; i < threads.length; i++) {
            ids[i] = threads[i].getId(); // Compatible with Java 17
        }
        return bean.getThreadInfo(ids, true, true);
    }

    private static boolean matches(LockInfo info, LockInfo target) {
        return info != null && target != null
                && info.getClassName().equals(target.getClassName())
                && info.getIdentityHashCode()
                       == target.getIdentityHashCode();
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        boolean monitors = bean.isObjectMonitorUsageSupported();
        boolean synchronizers = bean.isSynchronizerUsageSupported();
        if (!monitors || !synchronizers) {
            System.out.println(
                    "SKIPPED: JVM lacks detailed lock monitoring");
            return;
        }

        Object monitor = new Object();
        ReentrantLock explicit = new ReentrantLock();
        CountDownLatch monitorHeld = new CountDownLatch(1);
        CountDownLatch explicitHeld = new CountDownLatch(1);
        CountDownLatch monitorAttempt = new CountDownLatch(1);
        CountDownLatch explicitAttempt = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        Thread monOwner = new Thread(() -> {
            synchronized (monitor) {
                monitorHeld.countDown();
                await(release);
            }
        }, "demo-monitor-owner");

        Thread synOwner = new Thread(() -> {
            explicit.lock();
            try {
                explicitHeld.countDown();
                await(release);
            } finally {
                explicit.unlock();
            }
        }, "demo-ownable-owner");

        Thread monWaiter = new Thread(() -> {
            monitorAttempt.countDown();
            synchronized (monitor) {
                // Monitor is acquired after the owner releases it.
            }
        }, "demo-monitor-waiter");

        Thread synWaiter = new Thread(() -> {
            explicitAttempt.countDown();
            explicit.lock();
            try {
                // Ownable synchronizer is acquired after the owner releases it.
            } finally {
                explicit.unlock();
            }
        }, "demo-ownable-waiter");

        try {
            monOwner.start();
            synOwner.start();
            await(monitorHeld);
            await(explicitHeld);

            monWaiter.start();
            synWaiter.start();
            await(monitorAttempt);
            await(explicitAttempt);
            untilBlocked(monWaiter, synWaiter);

            ThreadInfo[] infos = snapshot(bean,
                    monOwner, monWaiter, synOwner, synWaiter);
            ThreadInfo mi = infos[0], mw = infos[1],
                    si = infos[2], sw = infos[3];

            check("platformThreadsVisible",
                    mi != null && mw != null
                    && si != null && sw != null);
            check("monitorsSupported", monitors);
            check("ownableSynchronizersSupported", synchronizers);
            check("monitorWaiterBlocked",
                    mw.getThreadState() == Thread.State.BLOCKED);
            check("monitorOwnerId",
                    mw.getLockOwnerId() == monOwner.getId());
            check("monitorOwnerName", "demo-monitor-owner".equals(
                    mw.getLockOwnerName()));

            MonitorInfo ownedMonitor = null;
            for (MonitorInfo item : mi.getLockedMonitors()) {
                if (item.getClassName().equals(Object.class.getName())
                        && item.getIdentityHashCode()
                        == System.identityHashCode(monitor)) {
                    ownedMonitor = item;
                }
            }
            check("monitorOwnerHasMonitor", ownedMonitor != null);
            check("monitorHasAcquisitionFrame", ownedMonitor != null
                    && ownedMonitor.getLockedStackDepth() >= 0
                    && ownedMonitor.getLockedStackFrame() != null);
            check("monitorWaiterTargetSameObject",
                    matches(mw.getLockInfo(), ownedMonitor));
            check("monitorOwnerHasNoExclusiveAQS",
                    mi.getLockedSynchronizers().length == 0);
            check("monitorWaiterOwnsNoMonitors",
                    mw.getLockedMonitors().length == 0);

            check("ownableWaiterParked",
                    sw.getThreadState() == Thread.State.WAITING
                    || sw.getThreadState() == Thread.State.TIMED_WAITING);
            check("ownableOwnerId",
                    sw.getLockOwnerId() == synOwner.getId());
            check("ownableOwnerName", "demo-ownable-owner".equals(
                    sw.getLockOwnerName()));
            check("ownableOwnerHasNoMonitors",
                    si.getLockedMonitors().length == 0);

            LockInfo[] ownedSyncs = si.getLockedSynchronizers();
            check("ownableOwnerHasSynchronizer",
                    ownedSyncs.length >= 1);
            check("ownableLockIsAQS", ownedSyncs.length >= 1
                    && ownedSyncs[0].getClassName()
                    .contains("ReentrantLock"));
            boolean same = false;
            for (LockInfo lock : ownedSyncs) {
                if (matches(sw.getLockInfo(), lock)) same = true;
            }
            check("ownableWaiterTargetSameSynchronizer", same);
            check("ownableWaiterOwnsNoSynchronizers",
                    sw.getLockedSynchronizers().length == 0);
            check("ownableWaiterNotMonitorBlocked",
                    sw.getThreadState() != Thread.State.BLOCKED);
            check("twoLockClassesDiffer",
                    !mw.getLockInfo().getClassName().equals(
                            sw.getLockInfo().getClassName()));
            check("lockedMonitorsSubclassLockInfo",
                    ownedMonitor instanceof LockInfo);

            ThreadInfo[] lightweight = bean.getThreadInfo(
                    new long[]{
                        monOwner.getId(), synOwner.getId()
                    }, false, false);
            check("lightweightSnapshotNoOwnedLocks",
                    lightweight[0] != null && lightweight[1] != null
                    && lightweight[0].getLockedMonitors().length == 0
                    && lightweight[1].getLockedSynchronizers().length == 0);

            final int expected = 23;
            if (passed != expected) {
                throw new AssertionError("Expected " + expected
                        + " assertions, got " + passed);
            }
            System.out.println("checks=" + passed + "/" + expected);
        } finally {
            release.countDown();
            for (Thread t : new Thread[]{
                    monOwner, monWaiter, synOwner, synWaiter}) {
                if (t.isAlive()) {
                    t.join(3000);
                    if (t.isAlive()) t.interrupt();
                }
            }
        }
    }
}
```

### 9.2. Compiling and Running

```bash
javac --release 17 -encoding UTF-8 MonitorVsOwnableDemo.java
java MonitorVsOwnableDemo
```

No Maven, Gradle, or external libraries are needed. `ThreadMXBean` and `ThreadInfo` belong to the standard `java.management` module; `ReentrantLock` and `CountDownLatch` belong to `java.base`. If using a named module, declare `requires java.management;`. Java 17 lacks stable virtual thread APIs, so the code uses platform threads only.

**Capability condition:** on a JVM that does not support monitor/synchronizer ownership introspection, the program prints a single line:

```text
SKIPPED: JVM lacks detailed lock monitoring
```

and skips the assertions to avoid misleading results. On the tested JDK, both capability flags were `true` and all 23 assertions ran.

### 9.3. Verified Exact Stdout on the Test JDK

```text
platformThreadsVisible=PASS
monitorsSupported=PASS
ownableSynchronizersSupported=PASS
monitorWaiterBlocked=PASS
monitorOwnerId=PASS
monitorOwnerName=PASS
monitorOwnerHasMonitor=PASS
monitorHasAcquisitionFrame=PASS
monitorWaiterTargetSameObject=PASS
monitorOwnerHasNoExclusiveAQS=PASS
monitorWaiterOwnsNoMonitors=PASS
ownableWaiterParked=PASS
ownableOwnerId=PASS
ownableOwnerName=PASS
ownableOwnerHasNoMonitors=PASS
ownableOwnerHasSynchronizer=PASS
ownableLockIsAQS=PASS
ownableWaiterTargetSameSynchronizer=PASS
ownableWaiterOwnsNoSynchronizers=PASS
ownableWaiterNotMonitorBlocked=PASS
twoLockClassesDiffer=PASS
lockedMonitorsSubclassLockInfo=PASS
lightweightSnapshotNoOwnedLocks=PASS
checks=23/23
```

**23 `PASS` lines and one summary line.** The program prints no thread IDs, identity hashes, or timestamps, so the output matches deterministically on supporting JVMs. Because schedulers/runtimes differ, overloaded CI machines might require a longer test deadline; never treat test timing as a throughput benchmark.

## 10. Explaining the Program Output

### 10.1. Thread Setup Phase

The two owners start first and `CountDownLatch` confirms each holds its respective lock. Only then are the two waiters started. `untilBlocked(...)` waits until one waiter enters `BLOCKED` and the other enters `WAITING`/`TIMED_WAITING`.

Thus the snapshot has deterministic preconditions rather than relying on `Thread.sleep(100)` happening to schedule threads right. A 5-second deadline ensures it fails instead of hanging forever.

### 10.2. Monitor Checks

- `monitorWaiterBlocked`: `monWaiter` is waiting on an intrinsic monitor.
- `monitorOwnerId` and `monitorOwnerName`: JMX identifies the exact thread owning the monitor.
- `monitorOwnerHasMonitor`: the owner's `getLockedMonitors()` holds a `java.lang.Object` lock with `System.identityHashCode(monitor)`.
- `monitorHasAcquisitionFrame`: `MonitorInfo` carries the frame where the monitor was acquired.
- `monitorWaiterTargetSameObject`: the waiter's `getLockInfo()` matches the owner's `MonitorInfo` in class and identity.
- `monitorOwnerHasNoExclusiveAQS`: the monitor owner in this scenario owns no ownable synchronizers.
- `monitorWaiterOwnsNoMonitors`: the waiter has not acquired the contested monitor.

**Never apply `getLockedMonitors().length == 0` to a thread without having requested monitor metadata**, because `getThreadInfo(..., false, false)` always leaves ownership arrays empty.

### 10.3. Ownable Synchronizer Checks

- `ownableWaiterParked`: `synWaiter` waits on `ReentrantLock`, typically `WAITING`/`TIMED_WAITING`.
- `ownableOwnerId`/`ownableOwnerName`: the synchronizer's owner is `synOwner`.
- `ownableOwnerHasNoMonitors`: this thread acquired no intrinsic monitors in the test.
- `ownableOwnerHasSynchronizer`: `getLockedSynchronizers()` contains a `LockInfo` representing AQS state.
- `ownableLockIsAQS`: the synchronizer's class name relates to `ReentrantLock`, not an `Object` intrinsic monitor.
- `ownableWaiterTargetSameSynchronizer`: the waiter's `getLockInfo` matches the class/identity of the synchronizer held by the owner.
- `ownableWaiterOwnsNoSynchronizers`: the waiter does not yet have exclusive ownership.
- `ownableWaiterNotMonitorBlocked`: not in `BLOCKED` merely because it could not acquire `ReentrantLock`.
- `twoLockClassesDiffer`: the monitor object and the `ReentrantLock` internal synchronizer are two distinct lock types.
- `lockedMonitorsSubclassLockInfo`: `MonitorInfo` inherits from `LockInfo`.

### 10.4. What Does a Lightweight Snapshot Not Tell You?

`lightweightSnapshotNoOwnedLocks` calls `getThreadInfo(ids, false, false)`. Both ownership arrays are empty **even though the owners still hold the monitor and `ReentrantLock`**. This proves **"empty array" is not enough to conclude no locks exist**: check capabilities, overload flags, thread lifecycle, and snapshot timing.

### 10.5. Cleanup

`finally` calls `release.countDown()` so both owners proceed and unlock; afterward it joins live threads and interrupts if needed. There is no unrecoverable deadlock. This cleanup is suited to a learning environment, not an engine guaranteed to stop arbitrary user-supplied blocking operations in production.

## 11. Direct Comparison of the Two Mechanisms

| Question | Object monitor | Ownable synchronizer |
| --- | --- | --- |
| Created by? | Any object used in `synchronized`. | Exclusive synchronizer, e.g., AQS inside `ReentrantLock`. |
| Acquired by? | `monitorenter` / entering `synchronized`. | `lock()`/`tryLock()`/`lockInterruptibly()` on `Lock` API. |
| Released by? | Exiting `synchronized`; JVM exits monitor automatically. | `unlock()` in `finally`; must be the owning thread. |
| Typical state of contending waiter? | `BLOCKED`. | `WAITING` or `TIMED_WAITING` due to parking. |
| Where is owner recorded? | JVM monitor ownership. | AQS/`AbstractOwnableSynchronizer` owner state. |
| JMX locked array | `getLockedMonitors()`. | `getLockedSynchronizers()`. |
| Item type | `MonitorInfo`. | `LockInfo`. |
| Stack frame acquisition? | `MonitorInfo.getLockedStackFrame()` if available. | No equivalent `MonitorInfo` acquisition-frame API. |
| Waiting target | `ThreadInfo.getLockInfo()`. | `ThreadInfo.getLockInfo()` may be AQS sync/parking blocker. |
| Monitor-only deadlock API | `findMonitorDeadlockedThreads`. | Insufficient scope when ownable locks are involved. |
| Broader deadlock API | `findDeadlockedThreads`. | `findDeadlockedThreads` on platform threads. |
| Timed lock acquisition? | No built-in acquisition timeout on `synchronized`. | `tryLock(timeout, unit)` on `ReentrantLock`. |
| Interruptible acquisition? | No `synchronized.lockInterruptibly`. | Supported via `lockInterruptibly()`. |
| Wait conditions? | `Object.wait`/`notify`/`notifyAll`. | `Condition.await`/`signal`/`signalAll`. |
| Automatically resolves deadlocks? | No. | No. |

Do not call monitors "obsolete" simply because `ReentrantLock` exists. Both `synchronized` and `ReentrantLock` are current tools; choosing between them depends on needs for interruptibility, timed acquisition, conditions, readability, and measured contention/performance.

## 12. Common Mistakes When Reading Thread Dumps

| Mistake | Consequence | Correct understanding |
| --- | --- | --- |
| "Any thread that has to wait is `BLOCKED`." | Misses `ReentrantLock`/park waits. | `BLOCKED` is mainly monitor waiting; `WAITING` can also be lock contention. |
| "`WAITING` means holding no locks." | Overlooks owners holding locks while awaiting a latch/condition. | Check both `lockedMonitors` and `lockedSynchronizers`. |
| "`getLockInfo` is the lock the thread holds." | Confuses waiting target with ownership. | `getLockInfo` gives the object being waited on. |
| "Empty `getLockedMonitors` means no locks." | Misses ownable synchronizers or `flags=false` snapshots. | Check both arrays and request flags. |
| "`ReentrantLock` appears under class `ReentrantLock`." | Fails to find the matching lock. | May appear as an internal AQS sync `LockInfo`. |
| "Every AQS has a single owner." | Misreads `Semaphore`/`ReadLock`/latch. | Ownable means exclusive ownership per contract. |
| "`MonitorInfo` and `LockInfo` share the same stack-frame API." | Cannot read an ownable acquisition stack like a monitor. | `MonitorInfo` adds frame/depth. |
| "`ThreadInfo` is a permanently consistent snapshot." | Decisions rely on stale data. | Use for diagnostics, never synchronization control. |
| "`findMonitorDeadlockedThreads` finds every deadlock." | Misses `ReentrantLock` cycles. | Use `findDeadlockedThreads` when supported. |
| "`findDeadlockedThreads` finds virtual-thread deadlocks." | Misses issues on Java 21+. | `ThreadMXBean` is platform-threads-only; use virtual-aware tools. |
| "`ThreadMXBean.getThreadCount` is total platform + virtual." | Misleading metrics with many virtual threads. | Per Java SE 26, counts platform threads only. |
| "`BlockedTime` measures all `ReentrantLock` waits." | Inaccurate contention metrics. | `BlockedTime` is mainly monitors; add JFR/lock metrics. |
| "A `WAITING` thread means deadlock." | False alarms on latches/queues/sleeps. | Trace owner chains and cycles. |
| "`synchronized` on a `ReentrantLock` object == calling `lock.lock`." | Critical sections do not protect each other. | Intrinsic monitor and AQS lock are separate. |
| "Use `Thread.stop`/`suspend` to resolve deadlocks." | Highly dangerous, deprecated. | Fix lock ordering, controlled cancellation/restart. |
| "Dumping all threads every second costs nothing." | Can impact latency and overhead. | Use controlled sampling and narrow scope. |
| "Thread names and stack traces are public data." | Can leak internal information. | Restrict access and protect dumps. |

## 13. Guide to Diagnosing a Slow Application

**Step 1 — Identify the symptom.** High latency, stalled thread pool, hanging requests, or high CPU? Do not assume the monitor is at fault.

**Step 2 — Take a properly scoped snapshot.** For platform threads, check `ThreadMXBean` support flags and call `getThreadInfo(ids, true, true)` for suspicious threads. If many virtual threads exist, choose a virtual-thread-aware tool.

**Step 3 — Classify states.** `BLOCKED` is monitor entry, `WAITING` is park/join/condition, `TIMED_WAITING` has a deadline, and `RUNNABLE` could be waiting on native I/O. Read stack traces alongside states.

**Step 4 — Inspect the waiting target.** Check `getLockInfo()` and `getLockOwnerId()` if available, rather than relying solely on method names. For parked AQS threads, verify the internal synchronizer and owner.

**Step 5 — Inspect held locks.** Check the owner's `getLockedMonitors()` and `getLockedSynchronizers()`. If a thread holds a monitor and then waits on an ownable lock, map out the dependency chain.

**Step 6 — Search for cycles.** If a platform-thread deadlock is suspected, call `findDeadlockedThreads()` when supported; the monitor-only API is insufficient for mixed locks.

**Step 7 — Find why locks are held too long.** I/O inside critical sections, heavy work in `synchronized`, missed unlocks, broken `await`/`notify`, inverted lock orders, excessive contention, or thread starvation.

**Step 8 — Fix and verify.** Shrink lock scope, standardize lock ordering, add bounded waits, use `try`/`finally`, run load tests and regression tests. Use snapshots to verify the fix without putting management API code on the critical path.

## 14. Current Practical Checklist

- [ ] Determined whether threads are platform or virtual?
- [ ] Checked `isObjectMonitorUsageSupported` and `isSynchronizerUsageSupported`?
- [ ] Used `getThreadInfo(ids, true, true)` when ownership info is needed?
- [ ] Checked for `null` entries when a thread vanishes?
- [ ] Distinguished `getLockInfo` (waiting on) from `getLockedMonitors`/`getLockedSynchronizers` (holding)?
- [ ] Interpreted `Thread.State.BLOCKED` specifically as monitor entry?
- [ ] Inspected `WAITING`/parked states and call stacks instead of assuming "idle thread"?
- [ ] Checked `MonitorInfo.getLockedStackFrame` when supported by the JVM?
- [ ] Read `LockInfo` class/identity without depending on hardcoded private AQS class names?
- [ ] Checked waiting owner ID/name in the snapshot?
- [ ] Remembered a thread can hold a monitor and an ownable synchronizer simultaneously?
- [ ] Distinguished `Object.wait`, `Condition.await`, and `ReentrantLock.lock`?
- [ ] Remembered shared read locks/semaphores need not have an exclusive owner?
- [ ] Used `findDeadlockedThreads` when mixed lock cycles are suspected?
- [ ] Avoided using `ThreadMXBean` to make runtime synchronization decisions?
- [ ] Protected thread dumps/logs and throttled heavy snapshots?
- [ ] Checked contention counters only when contention monitoring is supported/enabled?
- [ ] Used virtual-aware tools since `ThreadMXBean` excludes virtual threads?
- [ ] Reviewed lock ordering and `try`/`finally`/`unlock`?
- [ ] Added test timeouts/cleanup so CI never ends up with unrecoverable deadlocks?

## 15. Practice Exercises

**A — Monitor contention.** Run `MonitorVsOwnableDemo`, locate `monitorWaiterBlocked=PASS`, and explain why thread A holds the monitor while B is `BLOCKED`.

**B — `ReentrantLock` contention.** Locate `ownableWaiterParked=PASS`; why is the contending thread not `BLOCKED` even though it lacks the lock?

**C — Both arrays.** Print the counts of `getLockedMonitors`/`getLockedSynchronizers` for both owners in the lab without printing sensitive data. Explain the difference.

**D — Waiting target.** Compare `mw.getLockInfo()` with the owner's `MonitorInfo`, and `sw.getLockInfo()` with the owner's ownable `LockInfo`.

**E — Thread IDs.** Compare `getLockOwnerId()` with `Thread.getId()` in Java 17; why shouldn't thread IDs be hardcoded in expected stdout?

**F — Stack acquisition.** Print `MonitorInfo.getLockedStackDepth()`/`getLockedStackFrame()`. When stack metadata is unavailable, what should you do?

**G — Lightweight snapshot.** Call `getThreadInfo(ids, false, false)` and explain why the ownership arrays are empty even while threads still hold locks.

**H — Mixed locks.** Write an example holding monitor A and then `ReentrantLock` B. Run only with timeouts/cleanup; predict both locked arrays for the owner.

**I — `Object.wait`.** Have a thread hold a monitor and call `wait`, while another calls `notify`. Distinguish `WAITING`, `BLOCKED` on re-entry, and monitor ownership.

**J — `Condition.await`.** Create a `Condition` from `ReentrantLock` and have a thread `await`. Verify the lock is released while waiting and re-acquired before continuing.

**K — `Semaphore`.** Use a `Semaphore` with 3 workers. Why can't 3 held permits be treated as 3 exclusive ownable synchronizers?

**L — `ReadWriteLock`.** Compare a writer's owner with multiple read lock holders, distinguishing exclusive vs. shared mode.

**M — Theoretical deadlock.** Draw a cycle where A holds monitor X waiting on `ReentrantLock` Y, and B holds Y waiting on X; pick the right diagnostic API and lock-order fix.

**N — Instrumentation.** On a supporting JVM, enable contention monitoring in a test environment and compare `blockedTime` vs. `waitedTime`. Never toggle casually in production.

**O — Virtual threads.** On JDK 21+, spawn a virtual thread and query `ThreadMXBean.getThreadInfo`; compare with a virtual-aware tool without putting unavailable APIs into this lesson's Java 17 source.

**P — Operations.** Take a thread dump on demand and review access control, sensitive data, snapshot overhead, and retention policy.

## 16. Self-Check Questions

**1. How is an object monitor acquired?** — A `synchronized` statement or method on an object.

**2. What does ownable synchronizer mean?** — A synchronizer that can be exclusively owned by a single thread; e.g., AQS inside `ReentrantLock`.

**3. Does `AbstractOwnableSynchronizer` implement mutual exclusion itself?** — No; it provides the owner concept for subclasses and tools.

**4. When does `Thread.State.BLOCKED` typically occur?** — Waiting on a monitor lock to enter or re-enter `synchronized`.

**5. Which state does contention on `ReentrantLock` usually put a waiter into?** — `WAITING` via parking, or `TIMED_WAITING` for timed operations.

**6. What does `getLockedMonitors()` return?** — `MonitorInfo[]` of monitors the thread owns, when requested and supported.

**7. What does `getLockedSynchronizers()` return?** — `LockInfo[]` of ownable synchronizers the thread owns, when requested and supported.

**8. Is `getLockInfo()` an ownership array?** — No; it describes the object the thread is waiting on.

**9. What extra metadata does `MonitorInfo` have over `LockInfo`?** — `getLockedStackDepth`/`getLockedStackFrame` indicating where the monitor was acquired.

**10. Must the `LockInfo` class name of `ReentrantLock` be literally `ReentrantLock`?** — No; it is usually the internal AQS sync class.

**11. Can a `WAITING` thread still hold other locks?** — Yes.

**12. Why does `getThreadInfo(ids, false, false)` return empty ownership arrays?** — Because the caller did not request locked monitor/synchronizer metadata.

**13. Does `findMonitorDeadlockedThreads` detect `ReentrantLock` deadlocks?** — Its scope is insufficient; `findDeadlockedThreads` extends to ownable synchronizers.

**14. Does Java SE 26 `ThreadMXBean` monitor virtual threads?** — No; platform threads only.

**15. Is `CountDownLatch` an exclusive ownable lock?** — No; even though its implementation uses AQS internally for waiting.

**16. Is `synchronized` on a `ReentrantLock` object equivalent to `lock.lock`?** — No, they are two separate locks.

**17. Can an ownership snapshot replace locks for synchronization?** — No, it is for diagnostics only.

**18. Does the example Java code need to open remote JMX?** — No. `ManagementFactory.getThreadMXBean()` uses the local platform MXBean.

**19. Why check support flags before introspection?** — Monitor/synchronizer usage tracking may not be supported by every JVM.

**20. How many assertions did the demo verify?** — 23/23 on a supporting JDK, compiled with `--release 17`.

## 17. Current, Applicable Official Sources

- [Oracle Java SE 26 — ThreadMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html): monitoring platform threads, support flags, `getThreadInfo`, `dumpAllThreads`, `findMonitorDeadlockedThreads`, and `findDeadlockedThreads`, virtual thread limitations.
- [Oracle Java SE 26 — ThreadInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadInfo.html): state, waiting `LockInfo`, owner ID/name, `lockedMonitors`, `lockedSynchronizers`, contention counts/times.
- [Oracle Java SE 26 — MonitorInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MonitorInfo.html): intrinsic object monitor, acquisition frame/depth, subclass of `LockInfo`.
- [Oracle Java SE 26 — LockInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/LockInfo.html): class name and identity hash of a lock object.
- [Oracle Java SE 26 — AbstractOwnableSynchronizer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/AbstractOwnableSynchronizer.html): single-thread exclusive ownership model, base for AQS/`AbstractQueuedLongSynchronizer`.
- [Oracle Java SE 26 — AbstractQueuedSynchronizer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/AbstractQueuedSynchronizer.html): queuing/synchronization mechanism supporting exclusive and shared modes.
- [Oracle Java SE 26 — ReentrantLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): mutual exclusion, ownership, `lock`/`unlock`/`tryLock`/`lockInterruptibly`, and metrics.
- [Oracle Java SE 26 — Thread.State](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.State.html): meanings of `BLOCKED`, `WAITING`, `TIMED_WAITING`.
- [Oracle Java SE 26 — LockSupport](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): `park`/`unpark` and blocker instrumentation.
- [Oracle Java SE 26 — The jcmd Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html): `Thread.print -l`, `Thread.dump_to_file`, and diagnostics.
- [Oracle Java SE 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html): virtual thread monitoring and scheduler.
- [Oracle Java SE 17 — ThreadMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadMXBean.html): verifying Java 17 API compatibility.
- [Oracle Java SE 17 — MonitorInfo](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/MonitorInfo.html): monitor metadata in Java 17.

**Conclusion:** Intrinsic **monitors** and **ownable synchronizers** both provide exclusive synchronization, yet they are not the same object or primitive. **`BLOCKED` typically indicates waiting for a monitor**, whereas `ReentrantLock` contention usually **parks in `WAITING`**. Read **`getLockedMonitors()`** for held monitors and **`getLockedSynchronizers()`** for held ownable synchronizers, combining `getLockInfo()`/`getLockOwnerId()` to trace the waited-on object. Always check JVM support flags, snapshot flags, thread lifecycles, and the platform-vs-virtual thread boundary of current `ThreadMXBean`.
