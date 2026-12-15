# `getLockedMonitors`, `getLockedSynchronizers`, and Corresponding Stacks: Modern Java Thread Lock Analysis

## 1. Objective: Who Holds the Lock, Where Is It Blocked, and What Does the Stack Say?

When investigating a slow, frozen, or potentially deadlocked Java application, the key question is not merely whether a thread is in `RUNNABLE`, `WAITING`, or `BLOCKED`. Operators also need to determine:

- **Which object monitors does the thread own?** For example, the monitor of `synchronized (lock)` or a `synchronized` method.
- **Which ownable synchronizers does the thread own?** For example, a `ReentrantLock` or the write lock of a `ReentrantReadWriteLock`.
- **What is the stack location corresponding to where the monitor was acquired?**
- **Is the thread waiting on another lock or holding a lock?** These two are completely different.
- **Which thread owns the lock causing the bottleneck?** This can be traced via `getLockOwnerId()`, `getLockOwnerName()`, and `getLockInfo()` where applicable.
- **Is the thread dump result a consistent and complete snapshot?** You cannot assume all threads, especially virtual threads, are present in `ThreadMXBean`.

Java SE 17+ continues to support the APIs in `java.lang.management`:

- `ThreadMXBean` captures **snapshots** of platform threads.
- `ThreadInfo.getLockedMonitors()` returns `MonitorInfo[]` for **currently owned** monitors.
- `ThreadInfo.getLockedSynchronizers()` returns `LockInfo[]` for **currently owned ownable synchronizers**.
- `ThreadInfo.getStackTrace()` provides the stack at **capture time**.
- `MonitorInfo.getLockedStackDepth()`/`getLockedStackFrame()` link a **specific monitor** to the stack position where it was acquired.
- `ThreadInfo.getLockInfo()`/`getLockOwnerId()` point to the object the thread is **waiting on** and its owner if identifiable.

**Central distinction of this lesson:** `MonitorInfo` carries **locked stack depth/frame**; `LockInfo` inside `getLockedSynchronizers()` **does not have a field for the lock acquisition stack frame**. You can inspect the thread's stack to infer where `ReentrantLock` is used, but never claim `getLockedSynchronizers()` directly returns the exact `lock()` line.

These classes belong to the **`java.management` module** and remain supported in **Java SE 25**. This lesson uses **Java 21+** code (a modern LTS version) because it chooses `Thread.threadId()` over `Thread.getId()`, which was deprecated in Java 19. `ThreadMXBean`, `ThreadInfo`, `MonitorInfo`, and `LockInfo` also exist in Java 17; specifically using `Thread.ofPlatform`/`threadId` in the example requires Java 21+.

## 2. Drawing the Line Between Monitors, Synchronizers, and Stacks

~~~text
Platform thread "lock-owner-demo"
  |
  +-- EXCLUSIVE.lock()       (ReentrantLock / ownable synchronizer)
  |       |
  |       +-- synchronized (MONITOR)   (object monitor)
  |               |
  |               +-- CountDownLatch.await()
  |                       |
  |                       +-- Thread.State = WAITING
  |
  +-- ThreadMXBean.getThreadInfo(ids, true, true)
            |
            +-- ThreadInfo.getLockedMonitors()
            |      +-- MonitorInfo(identity of MONITOR)
            |             +-- getLockedStackDepth()
            |             +-- getLockedStackFrame() -> holdBoth(...)
            |
            +-- ThreadInfo.getLockedSynchronizers()
            |      +-- LockInfo(ReentrantLock internal synchronizer)
            |             +-- className, identityHashCode
            |             +-- DOES NOT have getLockedStackFrame()
            |
            +-- ThreadInfo.getStackTrace()
                   +-- current stack, including holdBoth(...)
~~~

At the same time, a second platform thread may be trying to enter `synchronized(MONITOR)`:

~~~text
Thread "lock-contender-demo"
    |
    +-- state = BLOCKED
    +-- ThreadInfo.getLockInfo() -> MONITOR it tries to acquire
    +-- ThreadInfo.getLockOwnerId() -> lock-owner-demo threadId
    +-- getLockedMonitors() -> DOES NOT contain MONITOR because it has not acquired it yet
~~~

**A thread in `WAITING` can still hold locks.** In this illustration, the owner is waiting on `CountDownLatch.await()` and **does not release** the enclosing Java monitor; another thread becomes `BLOCKED` when trying to enter that monitor. By contrast, `Object.wait()` on that same monitor releases the monitor while waiting—do not conflate the two scenarios.

### Three Types of Information to Keep Separate

| Question | API | Meaning |
| --- | --- | --- |
| Which monitor is the thread *holding*? | `getLockedMonitors()` | List of monitors locked by the thread |
| Which ownable synchronizer is the thread *holding*? | `getLockedSynchronizers()` | List of ownable synchronizers, not all `java.util.concurrent` structures |
| At which frame was the monitor acquired? | `MonitorInfo.getLockedStackFrame()` and `getLockedStackDepth()` | Position relative to the snapshot stack |
| Which object is the thread *waiting on*? | `ThreadInfo.getLockInfo()` | Lock/blocker of the blocked or waiting state |
| Who owns the lock the thread is waiting on? | `getLockOwnerId()`, `getLockOwnerName()` | May be unknown: `-1`/`null` |
| What is the thread doing? | `getThreadState()` and `getStackTrace()` | State and stack frames at snapshot time |
| Has a deadlock been detected by the JVM? | `ThreadMXBean.findDeadlockedThreads()` | Detects certain platform-thread deadlock cycles |

**`getLockInfo()` differs from `getLockedMonitors()`.** The name `getLockInfo` is **singular** and describes only the object the thread **is waiting on**, not all locks it holds. A thread may hold monitor A and `ReentrantLock` B while `WAITING` on latch C.

## 3. API Classes and Their Contracts

| API | Module | Role |
| --- | --- | --- |
| `ManagementFactory.getThreadMXBean()` | `java.management` | Obtains the singleton `ThreadMXBean` of the current JVM |
| `ThreadMXBean.getThreadInfo(long[], boolean, boolean)` | `java.management` | Snapshot of thread IDs with optional monitors/synchronizers |
| `ThreadMXBean.dumpAllThreads(boolean, boolean)` | `java.management` | Snapshot of all live **platform threads** |
| `ThreadMXBean.getThreadInfo(ids, monitors, synchronizers, maxDepth)` | `java.management` | Bounds stack depth; available since Java 10 |
| `ThreadMXBean.dumpAllThreads(monitors, synchronizers, maxDepth)` | `java.management` | Depth-bounded thread dump; available since Java 10 |
| `ThreadMXBean.isObjectMonitorUsageSupported()` | `java.management` | Whether collecting monitor ownership is supported |
| `ThreadMXBean.isSynchronizerUsageSupported()` | `java.management` | Whether collecting ownable synchronizer ownership is supported |
| `ThreadInfo.getLockedMonitors()` | `java.management` | Array of `MonitorInfo[]` |
| `ThreadInfo.getLockedSynchronizers()` | `java.management` | Array of `LockInfo[]` |
| `ThreadInfo.getStackTrace()` | `java.management` | Array of `StackTraceElement[]` |
| `MonitorInfo.getLockedStackDepth()` | `java.management` | Index into stack trace for monitor acquisition |
| `MonitorInfo.getLockedStackFrame()` | `java.management` | `StackTraceElement` where monitor was acquired, if available |
| `LockInfo.getClassName()`/`getIdentityHashCode()` | `java.management` | Identity of the lock object |
| `ThreadInfo.getLockInfo()`/`getLockOwnerId()` | `java.management` | Object the thread waits on and its owner if known |
| `Thread.threadId()` | `java.base` | Thread ID stable over lifetime; Java 19+ |
| `Thread.ofPlatform()` | `java.base` | Explicitly creates a platform thread; Java 19+ |

**Runtime capability is a prerequisite:** before requesting lock ownership details, check both flags:

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
boolean monitors = bean.isObjectMonitorUsageSupported();
boolean synchronizers = bean.isSynchronizerUsageSupported();
if (!monitors || !synchronizers) {
    System.out.println("Runtime does not support both lock views");
}
~~~

This is a **method snippet**, Java 17+. Requesting `true` for a capability the VM does not support causes `getThreadInfo(..., true, true)` or `dumpAllThreads(true, true)` to potentially throw `UnsupportedOperationException`. Depending on requirements, you can pass `false` for the missing capability to still collect the rest, or skip details instead of crashing the monitoring service.

## 4. `getLockedMonitors`: Currently Owned Monitors

An object monitor is Java's intrinsic synchronization mechanism: when a thread enters `synchronized(object)` or a `synchronized` method, it owns the corresponding monitor until exiting the synchronized region (except when calling `Object.wait` on that exact monitor).

~~~java
Object lock = new Object();
synchronized (lock) {
    // Thread currently owns the monitor of lock.
}
~~~

This is a method snippet, not standalone. A platform thread can hold multiple nested monitors; `getLockedMonitors()` returns `MonitorInfo[]` for those monitors in the snapshot.

`MonitorInfo` **extends `LockInfo`**, so each item provides:

- `getClassName()`: class name of the monitor object;
- `getIdentityHashCode()`: `System.identityHashCode(monitorObject)`;
- `getLockedStackDepth()`: stack index (if known);
- `getLockedStackFrame()`: frame at the acquisition point (if known).

**Identity correlation:**

~~~java
boolean same = monitorInfo.getClassName().equals(lock.getClass().getName())
        && monitorInfo.getIdentityHashCode()
                == System.identityHashCode(lock);
~~~

This is a method snippet given `monitorInfo` and `lock`. Identity hashes can **collide** across different objects; `className` + `identityHashCode` is useful for correlation within a snapshot, **not as a JVM-wide or cross-restart unique object ID**. Never put identity hashes into security authorization logic.

### Stack Depth Is an Index, Not a "Lock Nesting Count"

~~~java
MonitorInfo monitor = ...;
StackTraceElement[] stack = owner.getStackTrace();
int depth = monitor.getLockedStackDepth();
if (depth >= 0 && depth < stack.length) {
    StackTraceElement acquiredAt = monitor.getLockedStackFrame();
    boolean matches = acquiredAt != null
            && acquiredAt.equals(stack[depth]);
}
~~~

This is a method snippet where `owner` is a `ThreadInfo`. Per Javadoc, `getLockedStackDepth()` is an **index into `ThreadInfo.getStackTrace()`**; index `0` is the top frame of the stack snapshot. It is **not** the number of nested monitors held, not the stack size, and **not `ReentrantLock` hold count**.

If the stack location is unavailable, depth is **negative** and `getLockedStackFrame()` may return **`null`**. Never dereference `null` or index `-1`. Using a small `maxDepth` can omit the acquisition frame or yield less detail than a full stack; do not conclude a monitor does not exist just because its frame is missing.

### When Is the Monitor's Stack Captured?

Example:

~~~java
void work() {
    synchronized (monitor) {             // acquisition site
        waitForCondition();              // stack top may be await/park
    }
}
~~~

If the snapshot is taken inside `waitForCondition`, the top of the stack may show `park`/`await`, while `MonitorInfo.getLockedStackFrame()` points to `work` deeper in the stack. Hence **the stack top is not necessarily where the monitor was acquired**. This feature is especially valuable when a thread holds a monitor too long due to blocking I/O or waiting on another resource.

## 5. `getLockedSynchronizers`: Ownable Locks, No Locked Stack Frame

`ThreadInfo.getLockedSynchronizers()` returns `LockInfo[]` of **ownable synchronizers** held by the platform thread. Javadoc defines an ownable synchronizer as one that can be exclusively owned by a single thread and is based on `AbstractOwnableSynchronizer` or a subclass.

JDK examples:
- `ReentrantLock`: the tracked object is typically the lock's **internal synchronizer**, with a class name like `ReentrantLock$NonfairSync` or `FairSync`; do not hardcode internal class names.
- `ReentrantReadWriteLock.WriteLock`: the write lock is an ownable synchronizer.
- The **read lock** of `ReentrantReadWriteLock` is a shared mechanism and is **not** reported as an *exclusively-owned* synchronizer by this API.
- `Semaphore`, `CountDownLatch`, and certain primitives using shared AQS do **not** have exclusive ownership under this contract.
- `StampedLock` is not an ownable `AbstractOwnableSynchronizer` under this contract and typically has no corresponding entry in `getLockedSynchronizers()`.

An empty array **does not mean** the thread uses no synchronization primitives. It may hold a read lock, a semaphore permit, a stamped lock, or a custom mechanism that does not register ownership via AQS.

### `LockInfo` Does Not Carry Acquisition Stack Information

~~~java
for (LockInfo synchronizer : info.getLockedSynchronizers()) {
    String className = synchronizer.getClassName();
    int identity = synchronizer.getIdentityHashCode();
    // There is no synchronizer.getLockedStackFrame().
}
~~~

This is a method snippet given `ThreadInfo info`. `LockInfo` only has class name, identity hash, `toString()`, and creation/conversion methods; it has no `getLockedStackDepth` or `getLockedStackFrame`. **Never cast a `ReentrantLock`'s `LockInfo` to `MonitorInfo`.**

You can examine `info.getStackTrace()` to see which methods the application is currently executing after passing through `lock.lock()`, though often the thread has moved past the acquisition call and is doing other work. You cannot reliably assert that an arbitrary stack frame was the original `lock()` call site. To pinpoint exact lock acquisition sites:
- Instrument lock wrappers or business critical sections;
- Use JFR/metrics/profiling and correlation IDs where appropriate;
- Add bounded logging with thread/operation/lock identity without logging secrets;
- Inspect the **current stack** while understanding it is correlative evidence, not an acquisition stack preserved inside `LockInfo`.

## 6. `ThreadInfo.getLockInfo` Is the Lock *Being Waited On*, Not *Held*

Suppose a thread is blocked trying to enter:

~~~java
synchronized (monitor) {
    // If monitor is held by another thread,
    // this thread is in BLOCKED state before entering the block.
}
~~~

A `ThreadInfo` for a `BLOCKED` thread provides:

~~~java
ThreadInfo blocked = ...;
LockInfo waitingFor = blocked.getLockInfo();
long ownerId = blocked.getLockOwnerId();
String ownerName = blocked.getLockOwnerName();
~~~

This is a method snippet requiring a valid snapshot. `getLockInfo()` returns **the lock object the thread is attempting to acquire or waiting/parked on**; `getLockOwnerId()` returns the owner's ID or **-1** if unknown. `getLockOwnerName()` can be `null`.

In the runnable program:
- `lock-owner-demo` holds `MONITOR` and `EXCLUSIVE`.
- `lock-contender-demo` tries to enter `synchronized(MONITOR)` and is `BLOCKED`.
- `waiting.getLockInfo()` holds the identity of `MONITOR`, yet `waiting.getLockedMonitors()` **does not** include `MONITOR` because it has **not** acquired it.
- `waiting.getLockOwnerId()` points to `holder.threadId()` at snapshot time.

**`WAITING` is not `BLOCKED`.** `Thread.State.BLOCKED` in Java relates to waiting on monitor entry. A thread calling `ReentrantLock.lock()` typically waits via `LockSupport.park`, resulting in `WAITING`/`TIMED_WAITING`; `getLockInfo` may point to the blocker/AQS synchronizer. A thread is not necessarily `BLOCKED` just because it is "waiting on a lock".

## 7. Capturing Snapshots Correctly with Proper Parameters

Example:

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
ThreadInfo[] snapshots = bean.getThreadInfo(
        new long[]{worker.threadId(), contender.threadId()},
        true, true);
~~~

This is a Java 21+ snippet due to `threadId()`; assume `worker` and `contender` have started. The two booleans are **lockedMonitors** and **lockedSynchronizers**, respectively—not "include stack" or "include blocked threads".

Overloads:

| Call | Contents |
| --- | --- |
| `getThreadInfo(long id)` | Basic snapshot; **omits** stack and locked arrays |
| `getThreadInfo(long id, int maxDepth)` | Includes stack up to `maxDepth`; **omits** locked arrays |
| `getThreadInfo(long[] ids)` | Multi-ID snapshot; omits stack and locked arrays |
| `getThreadInfo(long[] ids, int maxDepth)` | Stack included, **omits** monitors/synchronizers |
| `getThreadInfo(ids, true, true)` | Full stack and both lock inventories if VM supports |
| `getThreadInfo(ids, true, true, maxDepth)` | Both lock inventories + bounded stack depth |
| `dumpAllThreads(true, true)` | All live **platform threads** with full stack and locks |
| `dumpAllThreads(true, true, maxDepth)` | Platform threads with bounded stack depth |

**When an overload does not request lock arrays, both arrays are empty** even if the thread owns locks. This is a very common diagnostic error: calling `bean.getThreadInfo(threadId)`, seeing `getLockedMonitors().length == 0`, and concluding the thread holds no monitor. That conclusion is wrong because **ownership data was never requested**.

### Thread IDs, Nulls, and Array Order

- `getThreadInfo(long[] ids, ...)` returns an array matching the **positions of the input IDs**.
- If a thread is dead, nonexistent, or a **virtual thread**, the corresponding slot may be **`null`** per current JDK behavior.
- `threadId()` returns a positive ID stable over the `Thread`'s lifetime; it is not a business/user identifier and not an OS thread ID.
- On JDK 21+, prefer `Thread.threadId()` (`final`, current). `Thread.getId()` was marked deprecated in Java 19, though legacy Java 17 code still compiles and runs.
- When querying multiple thread IDs, use a single batch snapshot call instead of querying one thread at a time to reduce time skew, while **never assuming all threads are snapshotted atomically**.

### `maxDepth` and `-1` Values

`getThreadInfo(ids, true, true, maxDepth)` requests at most `maxDepth` stack elements. `maxDepth=0` omits the Java stack; negative values are invalid. If you need exact acquisition frame correlation, you generally need a sufficiently deep or full stack. `MonitorInfo.getLockedStackDepth()` may be negative if the JVM lacks the corresponding frame. Never treat a negative depth as an array index or throw an unchecked error because of it.

`dumpAllThreads(true, true)` can be **expensive** in systems with very large numbers of platform threads; prefer selecting suspicious IDs, taking rate/cadence-bounded snapshots, and using specialized diagnostics when a full-JVM dump is needed.

## 8. Complete Java 21+ Program: One Thread Holding Both a Monitor and a `ReentrantLock`

The program **`ThreadLocksSnapshotDemo.java`** operates **strictly inside the JVM**, opening no sockets, accessing no internet, and needing no external libraries. It creates two **platform threads**:

1. `holder` locks a `ReentrantLock`, then enters `synchronized(MONITOR)`.
2. Inside the `synchronized` block, `holder` signals `ready` and waits on `CountDownLatch.await()`, still holding both the monitor and `ReentrantLock`.
3. `contender` tries to acquire the same monitor and becomes `BLOCKED`.
4. The `main` thread checks whether the JVM supports monitor/synchronizer tracking and takes **one snapshot** containing both threads.
5. Finds the exact `MonitorInfo` for `MONITOR` by class/identity hash and verifies `getLockedStackDepth`/`getLockedStackFrame` match `ThreadInfo.getStackTrace()`.
6. Verifies `LockInfo[]` of `holder` contains the `ReentrantLock` synchronizer.
7. Verifies `contender` is `BLOCKED`, waiting on `MONITOR`, with owner ID equal to `holder`.
8. Verifies the basic overload `getThreadInfo(id)` **lacks lock arrays**.
9. Verifies `dumpAllThreads(true, true, maxDepth)` includes the platform `holder`.
10. Cleans up threads in `finally`, without creating intentional deadlocks or calling `Thread.stop()`.

**Because the code uses `Thread.threadId()` and `Thread.ofPlatform()`, it requires JDK 21+**. This is a modern example, compiled on JDK 24 with `--release 21`. The `ThreadMXBean`/`ThreadInfo` APIs discussed above still apply starting from Java 17.

~~~java
import java.lang.management.LockInfo;
import java.lang.management.ManagementFactory;
import java.lang.management.MonitorInfo;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

public final class ThreadLocksSnapshotDemo {
    private static final Object MONITOR = new Object();
    private static final ReentrantLock EXCLUSIVE = new ReentrantLock();

    private static void holdBoth(CountDownLatch ready, CountDownLatch release) {
        EXCLUSIVE.lock();
        try {
            synchronized (MONITOR) {
                ready.countDown();
                release.await();
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            EXCLUSIVE.unlock();
        }
    }

    private static boolean waitUntilBlocked(Thread thread)
            throws InterruptedException {
        for (int i = 0; i < 300; i++) {
            if (thread.getState() == Thread.State.BLOCKED) return true;
            Thread.sleep(10);
        }
        return false;
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        boolean monitorsSupported = bean.isObjectMonitorUsageSupported();
        boolean synchronizersSupported = bean.isSynchronizerUsageSupported();
        System.out.println("monitor usage supported: " + monitorsSupported);
        System.out.println("synchronizer usage supported: " + synchronizersSupported);
        if (!monitorsSupported || !synchronizersSupported) {
            System.out.println("detail unsupported: true");
            return;
        }

        CountDownLatch ready = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        CountDownLatch contenderReady = new CountDownLatch(1);
        Thread holder = Thread.ofPlatform().name("lock-owner-demo")
                .unstarted(() -> holdBoth(ready, release));
        Thread contender = Thread.ofPlatform().name("lock-contender-demo")
                .unstarted(() -> {
                    contenderReady.countDown();
                    synchronized (MONITOR) {
                        // Acquires the monitor only after holder releases it.
                    }
                });

        try {
            holder.start();
            if (!ready.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Holder did not acquire locks");
            }
            contender.start();
            if (!contenderReady.await(5, TimeUnit.SECONDS)
                    || !waitUntilBlocked(contender)) {
                throw new IllegalStateException("Contender was not BLOCKED");
            }

            long ownerId = holder.threadId();
            long contenderId = contender.threadId();
            ThreadInfo[] snapshots = bean.getThreadInfo(
                    new long[]{ownerId, contenderId}, true, true);
            ThreadInfo owning = snapshots[0];
            ThreadInfo waiting = snapshots[1];
            if (owning == null || waiting == null) {
                throw new IllegalStateException("Missing thread snapshot");
            }

            MonitorInfo[] monitors = owning.getLockedMonitors();
            LockInfo[] synchronizers = owning.getLockedSynchronizers();
            MonitorInfo acquired = Arrays.stream(monitors)
                    .filter(m -> m.getIdentityHashCode()
                            == System.identityHashCode(MONITOR)
                            && m.getClassName().equals(MONITOR.getClass().getName()))
                    .findFirst().orElseThrow();
            int depth = acquired.getLockedStackDepth();
            StackTraceElement[] stack = owning.getStackTrace();

            System.out.println("holder waiting on latch: "
                    + (owning.getThreadState() == Thread.State.WAITING));
            System.out.println("owner holds object monitor: "
                    + (monitors.length >= 1));
            System.out.println("monitor stack depth available: " + (depth >= 0));
            System.out.println("monitor depth equals frame index: "
                    + (depth < stack.length && depth >= 0
                    && acquired.getLockedStackFrame().equals(stack[depth])));
            System.out.println("monitor acquired in holdBoth: "
                    + "holdBoth".equals(acquired.getLockedStackFrame().getMethodName()));
            System.out.println("owner holds ReentrantLock synchronizer: "
                    + Arrays.stream(synchronizers).anyMatch(s ->
                    s.getClassName().contains("ReentrantLock")));
            System.out.println("contender BLOCKED: "
                    + (waiting.getThreadState() == Thread.State.BLOCKED));
            System.out.println("contender waits for owner id: "
                    + (waiting.getLockOwnerId() == ownerId));
            System.out.println("contender lock identity matches monitor: "
                    + (waiting.getLockInfo() != null
                    && waiting.getLockInfo().getIdentityHashCode()
                            == System.identityHashCode(MONITOR)));
            System.out.println("contender owns no target monitor: "
                    + Arrays.stream(waiting.getLockedMonitors()).noneMatch(m ->
                    m.getIdentityHashCode() == System.identityHashCode(MONITOR)));

            ThreadInfo shallow = bean.getThreadInfo(ownerId);
            System.out.println("basic snapshot lacks owned-lock arrays: "
                    + (shallow != null
                    && shallow.getLockedMonitors().length == 0
                    && shallow.getLockedSynchronizers().length == 0));
            ThreadInfo[] all = bean.dumpAllThreads(true, true, 12);
            System.out.println("dumpAllThreads includes holder: "
                    + Arrays.stream(all).anyMatch(i -> i.getThreadId() == ownerId));
        } finally {
            release.countDown();
            holder.join(5000);
            contender.join(5000);
            if (holder.isAlive() || contender.isAlive()) {
                holder.interrupt();
                contender.interrupt();
                throw new IllegalStateException("Test threads did not stop");
            }
        }
        System.out.println("threads terminated: true");
    }
}
~~~

Compiling and running:

~~~bash
javac --release 21 ThreadLocksSnapshotDemo.java
java ThreadLocksSnapshotDemo
~~~

**Exact stdout** observed on **OpenJDK 24.0.2** (Java 21 bytecode/API target):

~~~text
monitor usage supported: true
synchronizer usage supported: true
holder waiting on latch: true
owner holds object monitor: true
monitor stack depth available: true
monitor depth equals frame index: true
monitor acquired in holdBoth: true
owner holds ReentrantLock synchronizer: true
contender BLOCKED: true
contender waits for owner id: true
contender lock identity matches monitor: true
contender owns no target monitor: true
basic snapshot lacks owned-lock arrays: true
dumpAllThreads includes holder: true
threads terminated: true
~~~

### Interpreting Results per Contract

**The two `usage supported` lines:** the runtime can retrieve object monitors and ownable synchronizers. On a different JVM/provider lacking support, the program prints `detail unsupported: true` and exits before starting threads. Do not treat OpenJDK output as a guarantee that every VM supports them.

**`holder waiting on latch: true`:** the holder is `WAITING`, yet still **holds both the object monitor and `ReentrantLock`**. This concretely proves `WAITING` does not mean "holding no locks".

**`monitor stack depth available`, `monitor depth equals frame index`, and `monitor acquired in holdBoth`:** `MonitorInfo` holds the acquisition frame, with `depth` pointing into `owning.getStackTrace()` from the same snapshot. The stack top at that moment may be `CountDownLatch.await`/`LockSupport.park`, not `holdBoth`.

**`owner holds ReentrantLock synchronizer`:** `LockInfo[]` identifies the `ReentrantLock` synchronizer. The program checks that the class name contains `ReentrantLock` rather than hardcoding `$NonfairSync` because the implementation class can change. `LockInfo` **provides no acquisition stack frame**, so the output makes no claim to have one.

**`contender BLOCKED`, `waits for owner id`, and `lock identity matches monitor`:** the other thread is waiting to acquire the monitor whose owner is `holder`. Meanwhile, `contender owns no target monitor` ensures we do not confuse the lock being waited on with a lock already owned.

**`basic snapshot lacks owned-lock arrays: true`:** `bean.getThreadInfo(ownerId)` is the basic snapshot overload that **does not** request locked monitors/synchronizers. Both arrays are empty because the API call did not ask for the data, not because `holder` released the locks.

**`dumpAllThreads includes holder`:** the live platform thread appears in the dump snapshot. We avoid printing the entire JVM dump because it contains stacks/IDs of other library threads and varies across environments.

**`threads terminated`:** the test releases the latch, waits for threads to finish, and cleans up resources. It never tries to force a deadlock that hangs the process.

## 9. Virtual Threads in Modern Java: A Very Important Limitation

Since Java 21, **virtual threads** have become commonplace. However, Java SE 25 Javadoc specifies that `java.lang.management.ThreadMXBean` manages **platform threads** only, **not** virtual threads.

Consequences:
- `dumpAllThreads(true, true)` **does not list virtual threads**.
- `getThreadInfo(new long[]{virtual.threadId()}, ..., ...)` returns **`null`** for the virtual thread ID element.
- A `null` does not automatically prove a thread died; it could be a virtual thread.
- `getAllThreadIds()` and related `ThreadMXBean` counts reflect platform threads per contract.
- `getLockedMonitors()`/`getLockedSynchronizers()` do not provide a table of "every lock of every virtual thread" via this management API.

**This is an API scope limitation**, not a bug to work around by enabling a deprecated flag. To investigate virtual threads on modern HotSpot JDKs, look at virtual-thread-aware `jcmd` thread dumps, Java Flight Recorder/JFR events, and runtime observability tools. A `jcmd Thread.dump_to_file` can include virtual threads, yet its format and scope **differ** from traditional `ThreadMXBean`/JMX thread dumps. Do not use it as proof that all monitors and reentrant locks are captured uniformly.

### Java 21+ Example #2: `ThreadMXBean` Does Not List Virtual Threads

The file **`VirtualThreadVisibilityDemo.java`** spawns a real running virtual thread, waits on a latch so `main` can inspect the snapshot, and then cleans it up. It opens no network connections and does not spawn thousands of virtual threads.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class VirtualThreadVisibilityDemo {
    public static void main(String[] args) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        CountDownLatch ready = new CountDownLatch(1);
        CountDownLatch finish = new CountDownLatch(1);
        Thread virtual = Thread.ofVirtual().name("virtual-observation-demo")
                .unstarted(() -> {
                    ready.countDown();
                    try {
                        finish.await();
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                    }
                });
        try {
            virtual.start();
            if (!ready.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Virtual worker did not start");
            }
            long id = virtual.threadId();
            ThreadInfo[] selected = bean.getThreadInfo(new long[]{id}, false, false);
            boolean listed = Arrays.stream(bean.dumpAllThreads(false, false, 8))
                    .anyMatch(info -> info.getThreadId() == id);
            System.out.println("virtual thread running: " + virtual.isAlive());
            System.out.println("ThreadMXBean getThreadInfo is null: "
                    + (selected.length == 1 && selected[0] == null));
            System.out.println("dumpAllThreads excludes virtual: " + !listed);
        } finally {
            finish.countDown();
            virtual.join(5000);
            if (virtual.isAlive()) {
                virtual.interrupt();
                throw new IllegalStateException("Virtual worker did not stop");
            }
        }
        System.out.println("virtual thread terminated: true");
    }
}
~~~

Compiling and running:

~~~bash
javac --release 21 VirtualThreadVisibilityDemo.java
java VirtualThreadVisibilityDemo
~~~

**Exact stdout** on OpenJDK 24.0.2:

~~~text
virtual thread running: true
ThreadMXBean getThreadInfo is null: true
dumpAllThreads excludes virtual: true
virtual thread terminated: true
~~~

The program proves thread management via `ThreadMXBean` **does not cover virtual threads**. It does not prove virtual threads cannot use `synchronized` or locks—only that **this snapshot API does not report those threads**.

### JFR and `jcmd` for Virtual Threads

In HotSpot JDK 25, diagnostic commands:

~~~bash
jcmd <pid> Thread.dump_to_file -format=plain thread-dump.txt
jcmd <pid> Thread.dump_to_file -format=json thread-dump.json
~~~

These are **illustrative commands**: replace `<pid>` with an observable process ID you are permitted to inspect, and write to a permitted file path. `jcmd` supports `Thread.dump_to_file`; plain/JSON outputs can include virtual threads depending on runtime and version. Do not pass `-format=text` on JDK 25, as the man page specifies **`plain`** or **`json`**.

**Note:** thread dumps contain sensitive internal data; stacks can reveal class names, paths, queries, lock contention, and sometimes user information. Run only by authorized personnel, store files with proper ACLs, and delete according to retention policy.

## 10. Stack Relationships: Current Stack, Acquisition Stack, Blocked Stack

Three types of "stack" are often conflated:

| Stack | Available in which API? | Interpretation |
| --- | --- | --- |
| **Current call stack** | `ThreadInfo.getStackTrace()` | What the thread is calling at snapshot time |
| **Monitor acquisition frame** | `MonitorInfo.getLockedStackFrame()`/`getLockedStackDepth()` | The frame that acquired the monitor, if JVM provides data |
| **Ownable synchronizer acquisition frame** | **Absent** from `LockInfo` | Cannot be obtained directly from `getLockedSynchronizers()` |

When a contender is `BLOCKED`:
- Its current stack typically shows a frame trying to enter a `synchronized` block.
- `getLockInfo` gives the identity of the contested monitor.
- `getLockOwnerId` can locate the thread holding the monitor.
- The owner's `getLockedMonitors` and acquisition frame reveal the code path where the owner acquired the lock.

When a contender is `WAITING` on a `ReentrantLock`:
- Thread state may be `WAITING` via `LockSupport.park`, not necessarily `BLOCKED`.
- `getLockInfo` may describe the AQS synchronizer being awaited.
- The owner's `getLockedSynchronizers` describes the ownable lock, yet **there is no acquisition stack frame for `ReentrantLock`**.
- Combine current stack, lock ownership, contention metrics/JFR, and business traces.

**Avoid pointing at a single stack frame and declaring "this line caused the deadlock".** A stack is only a snapshot, and multiple lock orders and other threads are involved. Analyze the full wait cycle, especially when a thread holds lock A while waiting on lock B.

## 11. Deadlocks: Monitor-Only vs. Including Ownable Synchronizers

`ThreadMXBean` has two methods:

| API | Detection scope |
| --- | --- |
| `findMonitorDeadlockedThreads()` | Deadlock cycles involving **object monitors only** |
| `findDeadlockedThreads()` | Deadlock cycles involving **object monitors or ownable synchronizers**, if VM supports |

Usage on a supporting JVM:

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
long[] deadlocked = bean.findDeadlockedThreads();
if (deadlocked != null && deadlocked.length > 0) {
    // Capture detailed snapshots of these platform threads;
    // do not intentionally create deadlocks in production to test.
    ThreadInfo[] details = bean.getThreadInfo(deadlocked, true, true);
}
~~~

This is a method snippet; before passing `true, true`, check capability flags, and note that depending on provider some deadlock operations may be unsupported. `findDeadlockedThreads` may return **`null`** if no cycle is found, and it does not report every system deadlock such as I/O, database transactions, network, semaphore permits, custom non-ownable synchronizers, or virtual-thread-specific conditions.

**Do not treat "no deadlock found" as "no liveness issue".** Starvation, long-held locks, missed signals, livelock, and deadlocks outside the API model can still exist. JDK thread dumps + metrics + application traces serve as complementary sources.

### Wait-Cycle Diagnostic Pattern

~~~text
Thread A
  owns: MONITOR_A / ReentrantLock X
  waits: MONITOR_B (owner = Thread B)

Thread B
  owns: MONITOR_B / ReentrantLock Y
  waits: MONITOR_A (owner = Thread A)

=> Wait cycle A -> B -> A involving object monitors,
   detectable by findMonitorDeadlockedThreads.
~~~

This is a **diagram**, not runnable code. Avoid writing lessons that leave two threads deadlocked indefinitely without shutdown mechanisms; the main demo intentionally creates **releasable contention** with no cycle.

## 12. Snapshot Conditions That Can Mislead

### 12.1. Thread Terminates Between Two Reads

`ThreadInfo[]` may contain `null` for a thread that terminated between fetching IDs and capturing the snapshot. `dumpAllThreads` may also return a record for a thread that has already finished by the time the caller processes the result. Handle `null` so your monitoring tool never raises a `NullPointerException`.

### 12.2. Current Stack and Lock Arrays Are Not History

`getLockedMonitors`/`getLockedSynchronizers` report **locks held at snapshot time**, not a history of every lock ever held. If a lock was released right before the snapshot or acquired right after, it is absent. Never use this info to compute exact acquisition counts or application-wide fairness.

### 12.3. `getLockedSynchronizers` Does Not Cover Every Locking Mechanism

Ownable `ReentrantLock` is reported; shared read locks, semaphore permits, countdown latches, stamped locks, and custom synchronization not built on `AbstractOwnableSynchronizer` may not be represented as owned locks. Never assume a thread is safe to interrupt/stop merely because the array is empty.

### 12.4. Thread State and Blocked-Owner Info Are Sometimes Insufficient

- `BLOCKED` typically relates to monitor entry.
- `WAITING`/`TIMED_WAITING` can be `Object.wait`, `LockSupport.park`, `Condition.await`, latch `await`, etc.
- `RUNNABLE` can be CPU work or native I/O depending on runtime, not automatically CPU saturation.
- `getLockOwnerId() == -1` may occur because there is no corresponding owner, the owner is unknown, or the thread is not waiting on a single-owner lock.

### 12.5. Snapshots Carry Sensitive Information

A full JVM thread dump can reveal method names, package names, tenant identifiers, class loader paths, or operational details. In multi-tenant applications, restrict JMX/memory dump access, never emit full stacks to public endpoints, and never attach dump files to uncontrolled tickets.

### 12.6. Capture Has Overhead

Collecting full stacks and object monitor/synchronizer usage on a JVM with thousands of platform threads can induce latency/safepoint pressure depending on the provider. `ThreadMXBean.getThreadInfo(ids, true, true)` is documented as intended for **troubleshooting**, not a very-high-rate polling loop on the hot path. Capture only during incidents or within clear cadence/budget limits, typically paired with JFR.

## 13. From `StackTraceElement` to Where the Monitor Was Acquired

Upon receiving a `MonitorInfo`:

~~~java
for (MonitorInfo m : info.getLockedMonitors()) {
    int depth = m.getLockedStackDepth();
    StackTraceElement frame = m.getLockedStackFrame();
    if (depth >= 0 && depth < info.getStackTrace().length && frame != null) {
        System.out.println(m.getClassName() + " acquired at "
                + frame.getClassName() + "." + frame.getMethodName());
    }
}
~~~

This is a method snippet given `ThreadInfo info`. Do not assume `frame.getLineNumber()` is always positive: line numbers can be `-1` if the class was compiled without full debug line data, for native code, synthetic frames, or VM-elided frames. `getClassName`/`getMethodName` aid diagnosis but are not a security boundary.

### More Accurate Mapping with Versioned Source

If production runs a different release than the source open in your IDE, stack line numbers may point to unrelated code. Always retain:
- Build ID/revision of the running artifact;
- JDK version/provider;
- Class/method names and frame line numbers;
- Thread name/id and snapshot timestamp;
- State, source monitor/synchronizer identity;
- Application-side trace/correlation ID if present.

Never match a stack dump against source code from an arbitrary branch and jump to wrong conclusions about a critical section.

## 14. Limitations of `identityHashCode` and Lock Comparison

`LockInfo.getClassName()` and `getIdentityHashCode()` derive from the class name and `System.identityHashCode(Object)`. `LockInfo.toString()` typically looks like:

~~~text
java.lang.Object@6a7b8c9d
java.util.concurrent.locks.ReentrantLock$NonfairSync@4b5c6d7e
~~~

These are display examples, **not program output**; actual hashes and internal synchronizer types can vary. Identity hashes:
- Are not `equals()`-based hashes;
- Can collide, and are not cryptographic security IDs;
- Are not stable across processes or restarts;
- Do not expose real object references via standard APIs;
- Do not indicate when the lock was acquired.

In our demo, we compare `System.identityHashCode(MONITOR)` and class name `java.lang.Object`. That is a useful assertion within a specific process/instance. In production, if multiple objects share a class or collide on identity hash, add code context, traces, and internal object mappings.

## 15. Safe Observation Practices on Real JVMs

### Step 1. Identify the Platform and Thread Groups

Use `ManagementFactory.getThreadMXBean()` to collect `getThreadCount()`, `getPeakThreadCount()`, or `getAllThreadIds()` for **platform threads**. For virtual threads, use appropriate diagnostics such as JFR or HotSpot thread dumps; never think a low platform thread count implies low total concurrent tasks.

### Step 2. Check Capabilities and Enable Only When Needed

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
boolean monitors = bean.isObjectMonitorUsageSupported();
boolean synchronizers = bean.isSynchronizerUsageSupported();
ThreadInfo[] view = bean.dumpAllThreads(monitors, synchronizers, 40);
~~~

This is a method snippet. It avoids passing `true` for unsupported capabilities while capping stack depth at 40 to reduce cost. It is not a pattern meant for dumping every thread inside a hot loop.

### Step 3. Group Ownership and Waiting

Rather than merely counting all `BLOCKED` threads:
1. Find threads `BLOCKED` on a monitor.
2. Group them by `getLockInfo()` `className` + `identityHashCode`.
3. For each lock, find the owner via `getLockOwnerId()`, then check the owner's `getLockedMonitors()`.
4. Use `MonitorInfo.getLockedStackFrame()` to find the acquisition site.
5. Check what the owner is doing on its current stack: I/O, latch, logging, DB call?
6. Check any ownable synchronizers the owner also holds.
7. Capture another snapshot after a bounded interval to distinguish prolonged contention from transient blips.

This is a **diagnostic workflow**, not a guarantee to uncover every deadlock. A monitor-owner ID may vanish when a thread changes state between snapshots.

### Step 4. Combine Other Observations

- **JFR**: profile lock contention, blocked events, thread states, and durations when needed; configure recording policies carefully.
- **`jcmd`**: collect thread dumps for manual or JSON-tooled analysis.
- **Application**: timers around critical sections, long-held lock metrics, secret-free structured logs.
- **Database/network tracing**: distinguish a thread holding a monitor while stuck in I/O, DB queries, RPCs, or external APIs.
- **CI stress tests**: test lock ordering and concurrency logic in isolated environments.

## 16. Test Matrix and Required Scenarios

| Scenario | Expectation |
| --- | --- |
| JVM supports object monitor monitoring | `isObjectMonitorUsageSupported() == true` |
| JVM supports ownable synchronizer monitoring | `isSynchronizerUsageSupported() == true` |
| JVM lacks one capability | Avoid calling overloads requesting unsupported details |
| Holder enters `synchronized(MONITOR)` | `MonitorInfo` for `MONITOR` appears |
| Holder owns `ReentrantLock` | `LockInfo` for internal ownable sync appears |
| Holder awaits latch | May be `WAITING` while still holding locks |
| Monitor `getLockedStackDepth` | Valid index or negative if unavailable |
| Monitor `getLockedStackFrame` | When present, matches `stack[depth]` |
| Monitor acquisition method | With sufficient stack, frame leads to `synchronized` block |
| Synchronizer `LockInfo` | Has `className`/`identityHashCode`, no acquisition frame |
| Contender waiting on monitor | `Thread.State.BLOCKED` |
| `Contender.getLockInfo` | Describes the `MONITOR` it is trying to acquire |
| `Contender.getLockOwnerId` | Equals holder ID in snapshot |
| `Contender.getLockedMonitors` | Does not include the unacquired monitor |
| `getThreadInfo(threadId)` overload | Empty lock arrays even while holding locks |
| `dumpAllThreads(true, true)` | Contains live platform threads |
| Thread ID on Java 21+ | Current `threadId()`, not deprecated `getId` |
| Recently terminated thread | Element in `ThreadInfo[]` may be `null` |
| Querying virtual thread ID | `ThreadMXBean` returns `null` |
| `dumpAllThreads` with virtual threads | Excludes virtual threads |
| Thread holds `ReentrantReadWriteLock` read lock | Not an exclusive ownable `LockInfo` per contract |
| Thread holds `ReentrantReadWriteLock` write lock | May appear as ownable synchronizer |
| Thread waiting on `ReentrantLock` | May be `WAITING`/`TIMED_WAITING`, not necessarily `BLOCKED` |
| Depth-limited stack | Do not assume acquisition frame is always present |
| `ThreadMXBean.getLockOwnerId() == -1` | Accept unknown owner; do not guess |
| Behavior when capability unsupported | Must not crash monitoring process |
| Monitor-only deadlock | `findMonitorDeadlockedThreads` can detect |
| Deadlock with ownable synchronizers | `findDeadlockedThreads` can detect when supported |
| Application I/O hangs | Lock dump alone may be inconclusive |
| No deadlock | Does not rule out starvation/livelock |
| High-frequency full dumps | Must bound overhead/cadence |
| Monitoring security | JMX/stack dumps not public, no sensitive data leaked |
| Test cleanup | Release latches/join, no leaked threads |

### Do Not Turn Tests into Real Deadlocks

A lesson on locks does not need to intentionally create two threads acquiring two monitors in reverse order and hanging forever. Such a test can keep the JVM from exiting, hang CI, and be hard to clean up safely. The main example creates latch-releasable contention only. If deadlock testing is needed, run it in a **child process with a timeout/kill and collect a thread dump**, then tear down the process cleanly.

## 17. Very Common Mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Seeing empty `getLockedMonitors()` and saying the thread holds no locks | Snapshot called an overload without lock collection | Use `getThreadInfo(ids, true, true)` |
| Confusing `getLockInfo()` with held locks | `getLockInfo` is the lock being waited on | Use `getLockedMonitors`/`getLockedSynchronizers` |
| Assuming every `WAITING` holds no monitors | Could be awaiting a latch inside `synchronized` | Check ownership and stack |
| Assuming every `BLOCKED` is `ReentrantLock` | `BLOCKED` usually means monitor entry | Distinguish monitor vs. AQS park |
| Assuming every `ReentrantLock` has an acquisition stack frame | `LockInfo` lacks `lockedStackFrame` | Instrument/JFR if needed |
| Casting synchronizer `LockInfo` to `MonitorInfo` | Two distinct information types | Only `MonitorInfo` has locked frame |
| Hardcoding `ReentrantLock$NonfairSync` | Internal/provider/fairness details vary | Use `className`/identity per contract |
| Treating identity hash as a JVM-wide unique object ID | Hashes can collide | Add context and process identity |
| Assuming small `maxDepth` always suffices to trace monitors | Acquisition frame may be truncated | Use full/sufficient depth and handle `-1`/`null` |
| Reading `getLockedStackDepth` as held-lock count | It is a stack index | Index into `getStackTrace()[depth]` |
| Skipping `isObjectMonitorUsageSupported` check | May throw `UnsupportedOperationException` | Capability detection |
| Skipping `isSynchronizerUsageSupported` check | May throw `UnsupportedOperationException` | Capability detection |
| Failing to null-check `ThreadInfo` | Thread terminated/virtual/nonexistent | Skip or re-snapshot |
| Assuming `dumpAllThreads` includes virtual threads | `ThreadMXBean` covers platform threads only | Use `jcmd`/JFR virtual diagnostics |
| Treating snapshot reading as synchronization control | Races and stale information | Never drive lock logic from snapshots |
| Using `Thread.getId()` in new Java 21+ code | Deprecated since Java 19 | Use `final` `threadId()` |
| Enabling thread contention monitoring permanently | Carries overhead | Enable only when appropriate and supported |
| Treating `findDeadlockedThreads() == null` as no issues | Misses non-ownable/I/O/virtual hangs | JFR/stacks/DB logs |
| Assuming `Thread.State.RUNNABLE` means active CPU | May be native/I/O | Combine CPU/JFR/tracing |
| Returning dumps over public APIs | Leaks stacks/internals | AuthN/AuthZ, encryption, retention |
| Continuously logging thousands of lock identities | High-cardinality logs | Sampling/aggregation/incident capture |
| Forgetting to release latches in tests | Hangs JVM | `finally` + `countDown` + `join` |
| Calling `Thread.stop()` to break a deadlock | Deprecated/unsafe | Design cancellation/interruptible locks |

## 18. Self-Check Questions

1. **What type does `getLockedMonitors()` return?** `MonitorInfo[]`.
2. **What type does `getLockedSynchronizers()` return?** `LockInfo[]`.
3. **Which class defines both methods?** `java.lang.management.ThreadInfo`.
4. **How do you get `ThreadInfo` with both arrays populated?** `ThreadMXBean.getThreadInfo(ids, true, true)` after checking support.
5. **How do you obtain `ThreadMXBean`?** `ManagementFactory.getThreadMXBean()`.
6. **Which class does `MonitorInfo` extend?** `LockInfo`.
7. **What does `MonitorInfo` add?** `getLockedStackDepth` and `getLockedStackFrame`.
8. **What is `LockedStackDepth`?** The index of the acquisition frame in `getStackTrace()`.
9. **What does a negative depth mean?** The acquisition frame is unavailable.
10. **Can you call `getLockedStackFrame` on a `ReentrantLock` `LockInfo`?** No.
11. **What are the primary fields of `LockInfo`?** `className` and `identityHashCode`.
12. **Does the synchronizer list include every semaphore permit?** No.
13. **Is a `ReentrantReadWriteLock` read lock exclusively ownable?** No.
14. **Can a thread in `WAITING` hold a monitor?** Yes.
15. **Which monitor does `Object.wait` release?** The monitor on the exact object on which `wait` was called.
16. **Does `CountDownLatch.await` inside `synchronized` automatically release the enclosing monitor?** No.
17. **What does `BLOCKED` typically represent?** Waiting on monitor entry.
18. **Does `ReentrantLock.lock` always produce `Thread.State.BLOCKED`?** No, it usually parks.
19. **Does `getLockInfo` describe ownership or waiting?** The lock/blocker the thread is waiting on.
20. **What is `getLockOwnerId` when the owner is unknown?** `-1`.
21. **When can a snapshot be `null`?** Dead/nonexistent/virtual thread.
22. **Does `getThreadInfo(id)` automatically fetch owned-lock arrays?** No.
23. **Does `dumpAllThreads(true, true)` include virtual threads?** No.
24. **How do you explicitly create a platform thread in Java 21+?** `Thread.ofPlatform()`.
25. **What is the current thread ID method in Java 21+?** `threadId()`.
26. **Is `getId()` recommended for new code?** No, deprecated since Java 19.
27. **How do `findMonitorDeadlockedThreads` and `findDeadlockedThreads` differ?** Monitor-only vs. monitors + ownable synchronizers.
28. **Will `ThreadMXBean` always detect a database lock deadlock?** No.
29. **Can stack snapshots serve as a complete audit log?** No.
30. **Can a monitor's acquisition stack differ from the current stack?** Yes.
31. **If a thread released a monitor before the snapshot, is it still in `getLockedMonitors`?** No.
32. **Can you infer an owner ID from lock identity when `getLockOwnerId` is unavailable?** Do not guess.
33. **Why are capability flags necessary?** Some VMs do not support ownership tracking.
34. **Why should full thread dumps be limited?** Overhead and sensitive data.
35. **What should be used to investigate virtual threads?** HotSpot `jcmd` thread dumps/JFR and appropriate tools.
36. **Is `identityHashCode` a unique key?** No, collisions are possible.
37. **What should be saved alongside a dump to correlate with source?** Artifact build ID, JDK version, timestamp, and context.
38. **Can a monitor held while the owner is `WAITING` on a latch block other threads?** Yes.
39. **Should `ThreadMXBean` decide when a thread is allowed to acquire a monitor?** No, it is an observation API.
40. **When seeing many `BLOCKED` threads, what is the next step?** Find lock info, owner, owners' locked monitors and acquisition stacks, then correlate with metrics/traces.

## 19. Still-Applicable Official Documentation

- [Java SE 25 — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): platform-thread snapshots, flags for locked monitors/synchronizers, capability checks, `maxDepth`, deadlock detection, and virtual-thread exclusion.
- [Java SE 25 — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html): `getLockedMonitors`/`getLockedSynchronizers`/`getLockInfo`/`getLockOwnerId`/`getStackTrace`.
- [Java SE 25 — MonitorInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MonitorInfo.html): `getLockedStackDepth` and `getLockedStackFrame` linking monitor acquisition to stack.
- [Java SE 25 — LockInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/LockInfo.html): class name, identity hash, and ownable synchronizers.
- [Java SE 25 — ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html): JVM's `getThreadMXBean()`.
- [Java SE 25 — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): current `threadId()`, `Thread.ofPlatform()`, and virtual threads.
- [Java SE 25 — AbstractOwnableSynchronizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/AbstractOwnableSynchronizer.html): contract for exclusively owned synchronizers.
- [Java SE 25 — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): lock/unlock and ownership conditions.
- [Java SE 25 — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): read/write locking model.
- [Java SE 25 — jcmd command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `Thread.dump_to_file` with `plain` or `json` format.
- [Oracle Java SE 25 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/25/jfapi/): API/JFR overview for thread/lock telemetry.
- [Oracle Java SE 25 — Virtual Threads](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html): virtual-thread diagnostics, JFR, and thread dumps.

**Conclusion:** `ThreadInfo.getLockedMonitors()` reveals **held monitors** and, via `MonitorInfo`, the **stack frame where the monitor was acquired**. `getLockedSynchronizers()` reveals **held ownable synchronizers**, though `LockInfo` **does not store an acquisition stack**—only class and identity. `getLockInfo`/`getLockOwnerId` describe what is **being waited on**, not what is being held. Collect snapshots using `getThreadInfo(ids, true, true)` after capability checks, inspect both owner and contender, handle `null`/`-1`, remember the current stack differs from the acquisition frame, and never use snapshots as synchronization control. Especially in Java 21+, **`ThreadMXBean` excludes virtual threads**, so modern concurrency observability requires combining JFR/`jcmd` with application traces.
