# Diagnosing Blocked States Instead of Inferring from a Single Snapshot

## 1. The Practical Problem: One `BLOCKED` Line Is Not Enough to Conclude Deadlock

When a Java application slows down, many tools can show a thread in `BLOCKED`, `WAITING`, or `TIMED_WAITING`. A hasty reaction is to conclude "the thread is hung", "there is a deadlock", or "the JVM froze". In reality, **a thread's state at a single point in time is only one slice**. A `BLOCKED` thread may be waiting on a monitor legitimately held for a few milliseconds; a `WAITING` thread may be waiting for a job from a queue or a latch by design; another thread in `RUNNABLE` may be accomplishing no useful work even without being blocked on a Java monitor.

Java provides `java.lang.management.ThreadMXBean` and `java.lang.management.ThreadInfo` to observe **platform threads**: thread state, stack trace, waited-on lock, owner, counters, and contention durations when supported by the JVM. These core APIs date back to Java 5, while the `getThreadInfo(ids, lockedMonitors, lockedSynchronizers)` and `dumpAllThreads(lockedMonitors, lockedSynchronizers)` overloads for retrieving monitor/ownable synchronizer details were added in **Java 6**. They **remain present in Java SE 26**, though their **platform-thread-only** scope must be properly understood in Java 21+ applications using **virtual threads**.

**Core rule of this lesson:**

> Thread state is an **opening signal**. Accurate diagnosis requires combining multiple timestamped snapshots, lock owners, stack traces, wait durations, application progress, external dependencies, and deadlock checks within the API's supported scope.

Not every `BLOCKED` is a deadlock, not every `WAITING` is an error, and a single thread dump proves neither that the system is healthy nor that it is permanently hung.

### Lesson Objectives

1. Distinguish `Thread.State.BLOCKED`, `WAITING`, `TIMED_WAITING`, `RUNNABLE`, and `TERMINATED` according to exact Java contracts.
2. Use `ManagementFactory.getThreadMXBean()`, `ThreadMXBean.getThreadInfo(...)`, and `dumpAllThreads(...)` to observe platform threads.
3. Compare multiple timestamped snapshots, preserve thread IDs, and interpret changes rather than guessing from one image.
4. Read `getLockInfo()`, `getLockOwnerId()`, `getLockedMonitors()`, and `getLockedSynchronizers()` to build evidence of lock contention.
5. Distinguish `synchronized` monitors from ownable synchronizers like `ReentrantLock`, latch/queue waits, and I/O waits.
6. Understand `getBlockedCount()`, `getBlockedTime()`, `getWaitedCount()`, `getWaitedTime()`, and how to check/toggle **contention monitoring** safely.
7. Use `findMonitorDeadlockedThreads()` and `findDeadlockedThreads()` to search for **deadlock cycles**, without treating `null` as proof of application health.
8. Combine progress metrics, latency, traces, lock wait graphs, and changes over time.
9. Understand why `ThreadMXBean` **excludes virtual threads**; use `jcmd Thread.dump_to_file` and JFR when appropriate.
10. Run two verified Java 17+ programs demonstrating the difference between **temporary `BLOCKED`** and **deadlock**, as well as **counter** vs. **duration monitoring**.
11. Design a safe diagnostic collection workflow with authorization, quotas, and protection of sensitive data.

~~~text
        Alert: request latency spike / timeout
                       |
                       v
         Snapshot #1: thread state = BLOCKED
                       |
              DO NOT conclude immediately
                       |
         +-------------+---------------+
         |                             |
         v                             v
   Lock owner?                  Work progress?
   LockInfo?                    Throughput / queue?
   Stack trace?                 External dependency?
         |                             |
         +-------------+---------------+
                       |
                       v
         Snapshots #2, #3 with timestamps
                       |
        +--------------+----------------+
        |              |                |
        v              v                v
   Owner released  Owner still holds  Owner/wait cycle
   and task        yet app still      confirmed?
   progresses?     makes progress?
        |              |                |
        v              v                v
   Temporary       Slow lock /        Serious deadlock
   contention      convoy             within detector scope
                       |
                       v
       Confirm root cause via traces/JFR/metrics
~~~

## 2. `Thread.State`: A Java-Level State, Not a Final Diagnosis

`java.lang.Thread.State` defines six states: `NEW`, `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, and `TERMINATED`. They describe the Java-layer view and **are not strictly synonymous with kernel scheduler state or CPU utilization**.

| Java state | Primary meaning | Common misconception |
| --- | --- | --- |
| `NEW` | Thread object has not been started yet | "No error" — the app might have forgotten to call `start` |
| `RUNNABLE` | Executing or ready to execute per the JVM | "Burning 100% CPU" — may be blocked in I/O or native code |
| `BLOCKED` | Waiting to acquire or re-enter a `synchronized` **intrinsic monitor** | "Definitely deadlocked" — may only wait a few ms |
| `WAITING` | Waiting indefinitely until notified or a condition occurs | "Definitely hung" — legitimate queue, latch, park, or join |
| `TIMED_WAITING` | Bounded wait such as `sleep`, timed wait, or park | "Timeout failing" — may be normal backoff |
| `TERMINATED` | Thread has finished executing | "Thread killed abnormally" — may have completed normally |

### 2.1. Why Does `BLOCKED` Correspond to `synchronized`?

~~~java
private final Object monitor = new Object();

void update() {
    synchronized (monitor) {
        performCriticalWork();
    }
}
~~~

This is an **illustrative snippet**; `performCriticalWork()` is application-defined. If A holds the monitor and B tries to enter the same `synchronized` block, the JVM may report B as `BLOCKED`. Yet B can run right after A exits the block. **A single snapshot showing B `BLOCKED` does not prove deadlock.**

### 2.2. Why Does `ReentrantLock` Usually Show `WAITING`?

~~~java
ReentrantLock lock = new ReentrantLock();
lock.lock();
try {
    performCriticalWork();
} finally {
    lock.unlock();
}
~~~

This is a snippet requiring `import java.util.concurrent.locks.ReentrantLock`. When B calls `lock.lock()` while A holds the lock, B typically parks via `LockSupport.park` and appears in `WAITING`, even though it is **genuine lock contention**. Hence "no `BLOCKED` threads" **does not** mean "no locking issues".

### 2.3. A Valid `WAITING` State

~~~java
CountDownLatch ready = new CountDownLatch(1);
ready.await(); // Waits for another thread to call ready.countDown().
~~~

Snippet requiring `import java.util.concurrent.CountDownLatch`. A thread awaiting a latch by design can be in `WAITING` with no owner in the monitor/ownable synchronizer sense. You cannot infer a deadlock from `WAITING + lockOwnerId=-1`, nor can you infer there are no dependencies from `lockOwnerId=-1`.

### 2.4. `RUNNABLE` Still Requires Proof of Progress

A thread can be `RUNNABLE` in a busy loop, in blocking native I/O, or waiting in the OS scheduler for CPU. Per `Thread.State` documentation, state does not reflect OS thread scheduling details. To tell whether work is actually progressing, use request completion counters, queue depth, log timestamps, tracing span durations, Java Flight Recorder, or appropriate CPU profiling; never treat `RUNNABLE` as "running fine".

## 3. Why a Single Snapshot Easily Misleads

Suppose at 10:00:00.100 the system shows:

~~~text
thread=checkout-worker-7
state=BLOCKED
lock=java.lang.Object@1a2b3c
owner=pricing-worker-2
stack=CheckoutService.applyDiscount(...)
~~~

This is a **data illustration**, not program stdout. This information **does not yet tell you**:
- When did the owner start holding the monitor?
- Is the owner doing useful work or waiting on another resource?
- Will the `BLOCKED` thread proceed after 1 ms or after 30 s?
- How many requests are experiencing contention simultaneously?
- Is the owner part of a deadlock cycle?
- Is there a database/network issue, or simply an oversized critical section?
- Does a second snapshot show the same lock/owner or a different one?
- How many tasks completed during that same window?

### 3.1. Three Scenarios That Can All Produce One `BLOCKED` Snapshot

| Scenario | What one snapshot sees | Additional evidence to distinguish |
| --- | --- | --- |
| Brief contention | B waiting on A holding monitor | Later snapshot shows B finished; throughput keeps rising |
| Lock convoy / long critical section | Many threads `BLOCKED` on the same owner | Multiple snapshots show same owner, long wait durations, owner in I/O or long work |
| Deadlock | A and B waiting on locks held by each other | Owner-wait **cycle** or `findDeadlockedThreads`, zero progress until intervention |

You cannot distinguish these three causes from a single identical observed state. The sound process is **gather evidence, then form hypotheses**.

### 3.2. Taking Multiple Timestamped Snapshots

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
for (int i = 0; i < 3; i++) {
    long captureNano = System.nanoTime();
    ThreadInfo[] infos = bean.dumpAllThreads(false, false, 12);
    // Analyze only needed threads; do not print full dumps periodically.
    inspect(captureNano, infos);
    Thread.sleep(100);
}
~~~

**Snippet**, where `inspect` is application-defined. `System.nanoTime()` is useful for measuring **relative intervals** within one process, not as a substitute for UTC timestamps when correlating across services. Three snapshots at 100 ms is not a fixed "rule": choose frequency according to SLA, latency, incident severity, and overhead. Never take dozens of thread dumps per second in production.

### 3.3. Even Multiple Snapshots Do Not Automatically Prove Deadlock

If A holds a monitor for 2 seconds because of a slow query, B may appear `BLOCKED` in all three snapshots spaced 100 ms apart. Yet once the query finishes, A releases the monitor and B proceeds. **Even "repeated `BLOCKED`" only proves contention persisted across observations**, not a permanent deadlock. Check for cycles, owner progress, and dependencies.

### 3.4. Snapshots Are Not JVM-Wide Transactions

Threads can change state **while the JVM is capturing the dump**. Do not treat `ThreadInfo[]` as an atomic snapshot of every thread at one exact nanosecond; consecutive snapshots are near-point-in-time evidence subject to scheduling. An owner ID or stack frame disappearing between two calls may result from thread termination or races rather than a buggy diagnostic API.

## 4. Evidence-Based Collection with `ThreadMXBean`

### 4.1. Obtaining the Platform `ThreadMXBean`

~~~java
import java.lang.management.*;

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
~~~

This is a **snippet**. `ThreadMXBean` is the JVM's MXBean queryable via the platform `MBeanServer` if the application uses JMX infrastructure. Remote JMX does not need to be enabled to diagnose a local process.

### 4.2. `getThreadInfo` by ID for Specific Threads

~~~java
long threadId = worker.getId();
ThreadInfo thread = bean.getThreadInfo(threadId, 20);
if (thread == null) {
    // Worker has terminated, does not exist, or is a virtual thread.
}
~~~

Snippet where `worker` is a platform `Thread` object to inspect. The `getThreadInfo(long, int)` overload bounds stack depth, but **does not retrieve owned-monitor and synchronizer arrays**. To get ownership, use an overload accepting boolean flags.

### 4.3. Fetching Stack + Monitors + Ownable Synchronizers

~~~java
boolean monitors = bean.isObjectMonitorUsageSupported();
boolean synchronizers = bean.isSynchronizerUsageSupported();

ThreadInfo[] selected = bean.getThreadInfo(
        new long[]{threadId}, monitors, synchronizers, 20);
~~~

This is a **Java 17+ snippet**. Check both capability flags before requesting. If you need to observe all live platform threads:

~~~java
ThreadInfo[] all = bean.dumpAllThreads(
        monitors, synchronizers, 20);
~~~

**Distinction:** `getThreadInfo(ids, flags, maxDepth)` queries only the requested IDs, whereas `dumpAllThreads(flags, maxDepth)` captures all JVM-managed live platform threads. The three- and four-parameter overloads with `maxDepth` were added after Java 6 and work on Java 17/26. `maxDepth` is the maximum stack frames **per thread**, not a limit on thread count.

### 4.4. Why Query JVM Capabilities?

If `isObjectMonitorUsageSupported() == false` and you call `dumpAllThreads(true, false)`, or `isSynchronizerUsageSupported() == false` and you call `dumpAllThreads(false, true)`, the API may throw `UnsupportedOperationException`. Record capabilities in your report:
- `monitorsCollected=true/false`;
- `synchronizersCollected=true/false`;
- `unsupported` **differs from** `zero locks`.

When flags are `false`, `getLockedMonitors()`/`getLockedSynchronizers()` return empty arrays as requested even if threads still hold locks.

### 4.5. Never Use `getAllThreadIds` to Infer All App Threads

`getAllThreadIds()` returns IDs of live **platform threads** only, excluding Java 21+ virtual threads. When you fetch IDs and then call `getThreadInfo(ids, ...)`, threads can finish between the two steps, leaving some entries `null`. Handle `null` instead of assuming the API failed.

## 5. `ThreadInfo`: Combining Owner, Lock, and Stack

`ThreadInfo` offers far more signals than just state:

| Method | Interpretation | Limitation |
| --- | --- | --- |
| `getThreadId()` | Platform thread ID | Process/lifecycle-scoped only; not a business ID |
| `getThreadName()` | Thread name | May contain sensitive data |
| `getThreadState()` | Java state at snapshot | Not a final verdict |
| `getStackTrace()` | Stack slice at read time | May be truncated |
| `getLockInfo()` | Lock object the thread is waiting/parked on | May be `null` or have unknown owner |
| `getLockOwnerId()` | Owner ID per JVM | `-1` if unknown |
| `getLockOwnerName()` | Owner name if known | May be `null` |
| `getLockedMonitors()` | Monitors **held by the thread** | Requires flag & capability |
| `getLockedSynchronizers()` | Ownable synchronizers **held by the thread** | Requires flag & capability |
| `getBlockedCount()` | Total times thread became `BLOCKED` entering a monitor | Does not measure duration |
| `getBlockedTime()` | Approximate cumulative `BLOCKED` time (ms) when enabled | `-1` when monitoring is disabled |
| `getWaitedCount()` | Total times entered `WAITING`/`TIMED_WAITING` per JVM | Not an error count |
| `getWaitedTime()` | Approximate cumulative `WAITING`/`TIMED_WAITING` time (ms) | `-1` when monitoring is disabled |

### 5.1. Waiting Lock vs. Held Locks

Thread B may wait on monitor M:
- `B.getLockInfo()` says **B is waiting on M**;
- `B.getLockOwnerId()` gives thread A if known to the JVM;
- `A.getLockedMonitors()` can contain **M** when supported and requested;
- `B.getLockedMonitors()` does not contain M because B has not acquired it yet.

Conversely, a thread holding a `ReentrantLock` can have a `LockInfo` in `getLockedSynchronizers()`, while the thread waiting on that lock may be `WAITING` via AQS/`LockSupport.park`. Never search for locks solely by looking for `Thread.State.BLOCKED`.

### 5.2. `MonitorInfo` vs. `LockInfo`

- `MonitorInfo` provides class, `identityHashCode`, `getLockedStackDepth()`, and `getLockedStackFrame()`; it describes where a monitor is held, when available.
- `LockInfo` provides class/`identityHashCode` for locks; an ownable synchronizer such as `ReentrantLock` may appear under an **internal implementation class** rather than literally `ReentrantLock`.
- `identityHashCode` is not a memory address, not guaranteed JVM-wide unique, and not a persistent ID across snapshots/restarts. Combine class name, thread owner, and stack.
- Not every `java.util.concurrent` primitive is an ownable synchronizer: `Semaphore`, `CountDownLatch`, read locks, and external DB locks do not share the same owner model.

### 5.3. Never Invert Owner Direction

~~~text
Thread B: state=BLOCKED, awaiting M, ownerId=A
Thread A: holds monitor M

B ---> waits for M ---> held by A
~~~

This is a one-way waiting relationship, **not yet a deadlock**. A deadlock requires a **cycle** (e.g., A waits on M2 held by B and B waits on M1 held by A), or a dedicated detector confirming a cycle. An owner waiting 30 seconds on external I/O can cause a severe lock convoy without any in-JVM cycle.

## 6. Evaluating Time and Progress, Not Just Counting States

### 6.1. `BlockedCount` vs. `BlockedTime`

`getBlockedCount()` is the total **number of times the thread entered `BLOCKED` to acquire/re-enter a monitor**. It does not measure duration. A thread with 1,000 brief blocks behaves very differently from 1 block lasting 30 seconds. To inspect duration, the JVM can provide `getBlockedTime()` when **thread contention monitoring** is enabled.

Important: `getBlockedTime()` applies to **intrinsic monitor `BLOCKED`**, not a universal timer for **`ReentrantLock`, network, DB, or latches**. `getWaitedTime()` measures `WAITING`/`TIMED_WAITING` per Java definitions, and you cannot directly conclude "high `waitedTime` = bug".

### 6.2. Contention Monitoring Is Optional

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
boolean supported = bean.isThreadContentionMonitoringSupported();
if (supported) {
    boolean enabled = bean.isThreadContentionMonitoringEnabled();
    // Only change enabled after assessing overhead and ownership.
}
~~~

This is a snippet. Contention monitoring may be **disabled by default**, and enabling it carries JVM-dependent overhead. Never toggle a global JVM setting inside an API request just to populate a dashboard: it is **shared state** that affects other tools. The runnable example in Section 9 toggles it inside **an isolated test process** and restores the original configuration in `finally`.

### 6.3. When Disabled, `-1` Means Unavailable

~~~java
ThreadInfo info = bean.getThreadInfo(workerId);
long blockedMs = info == null ? -1 : info.getBlockedTime();
~~~

This is a snippet. If `blockedMs == -1`, contention monitoring may be disabled; **it does not mean "blocked for negative one millisecond"**. When `>= 0`, it is an **approximate cumulative measurement** since monitoring was enabled/re-enabled, not necessarily the exact duration of **a single `BLOCKED` occurrence**. Never subtract two readings across a reset/enablement change and treat the result as exact.

### 6.4. To Measure One Event's Duration, Prefer Explicit Instrumentation

When you need to know how long a business operation waited for a lock, measure `System.nanoTime()` before/after acquisition (without logging secrets) or use JFR lock contention events. At high throughput, collect histograms/percentiles and appropriate sampling. `ThreadInfo.getBlockedTime` is helpful for **thread-level aggregate evidence**, not a replacement for transaction-level tracing.

### 6.5. Observe Task Progress in Parallel

A thread `BLOCKED` across two snapshots while other threads keep processing requests may only reflect localized contention. Conversely, all requests stalling, growing queue depths, owners stuck in slow I/O, and rising error rates signal a more severe incident.

Metrics commonly cross-checked:

| Signal | How to interpret |
| --- | --- |
| Completed requests/second | Rising or falling during the observation window |
| Queue depth and oldest task age | Is the backlog growing steadily? |
| Request latency p95/p99 | Are clients being impacted? |
| Lock wait/hold durations | Are critical sections abnormally slow? |
| Thread state distribution | How many threads are `BLOCKED`/`WAITING` and for how long? |
| Owner stack & external dependency | Is the owner running logic or waiting on DB/I/O? |
| CPU, GC, safepoints, thread pool saturation | Are there non-lock root causes? |
| Retries and timeouts | Are they amplifying bottlenecks? |

The goal is not to collect every metric regardless of cost, but to **test hypotheses**.

## 7. Runnable Java 17+: Two `BLOCKED` Snapshots, Yet No Deadlock

`BlockedTimelineDemo.java` intentionally sets up a scenario that **could be misdiagnosed from a single snapshot**:

- `owner-holding-monitor` holds an object monitor with `synchronized` and awaits a latch.
- `waiting-to-enter-monitor` tries to enter the same monitor and becomes `BLOCKED`.
- `waiting-for-latch` awaits an **unrelated** latch, staying in `WAITING` with **no lock owner**.
- `independent-progress` keeps incrementing a counter to prove other JVM work is progressing.
- `main` waits for stable states and captures **two `dumpAllThreads(...)` snapshots** spaced ~90 ms apart.
- Both snapshots confirm the blocked monitor and consistent owner ID, alongside progress from the independent worker.
- `findDeadlockedThreads()`/`findMonitorDeadlockedThreads()` run per capability, verifying **these test threads are not in a deadlock cycle**.
- `finally` releases the latches and joins all workers; the blocked thread genuinely **terminates**.
- After the worker finishes, `getThreadInfo(id)` returns `null`.

**Lesson:** Even seeing `BLOCKED` in two snapshots, the real truth is **time-bounded contention**. A single snapshot cannot even distinguish this from a permanently held lock.

### 7.1. `BlockedTimelineDemo.java` File

~~~java
import java.lang.management.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class BlockedTimelineDemo {
    private static final Object MONITOR = new Object();
    private static final CountDownLatch OWNER_READY = new CountDownLatch(1);
    private static final CountDownLatch RELEASE = new CountDownLatch(1);
    private static final CountDownLatch WAITER_RELEASE = new CountDownLatch(1);
    private static final AtomicBoolean STOP_TICKS = new AtomicBoolean();
    private static final AtomicInteger TICKS = new AtomicInteger();
    private static final AtomicReference<Throwable> FAILURE = new AtomicReference<>();

    static void check(boolean condition, String reason) {
        if (!condition) throw new AssertionError(reason);
    }

    static void awaitState(Thread thread, Thread.State expected) throws Exception {
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
        while (System.nanoTime() < deadline && thread.getState() != expected) {
            Thread.sleep(5);
        }
        check(thread.getState() == expected,
                "Expected " + expected + " but got " + thread.getState());
    }

    static ThreadInfo find(ThreadInfo[] snapshot, long id) {
        for (ThreadInfo info : snapshot) {
            if (info != null && info.getThreadId() == id) return info;
        }
        return null;
    }

    static ThreadInfo[] take(ThreadMXBean bean) {
        return bean.dumpAllThreads(bean.isObjectMonitorUsageSupported(),
                bean.isSynchronizerUsageSupported(), 20);
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        Thread owner = new Thread(() -> {
            try {
                synchronized (MONITOR) {
                    OWNER_READY.countDown();
                    RELEASE.await();
                }
            } catch (Throwable error) {
                FAILURE.compareAndSet(null, error);
            }
        }, "owner-holding-monitor");

        Thread blocked = new Thread(() -> {
            try {
                synchronized (MONITOR) {
                    // Eventually succeeds after the owner releases MONITOR.
                }
            } catch (Throwable error) {
                FAILURE.compareAndSet(null, error);
            }
        }, "waiting-to-enter-monitor");

        Thread unrelatedWaiter = new Thread(() -> {
            try {
                WAITER_RELEASE.await();
            } catch (Throwable error) {
                FAILURE.compareAndSet(null, error);
            }
        }, "waiting-for-latch");

        Thread progressing = new Thread(() -> {
            while (!STOP_TICKS.get()) {
                TICKS.incrementAndGet();
                try { Thread.sleep(8); }
                catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    break;
                }
            }
        }, "independent-progress");

        owner.start();
        try {
            check(OWNER_READY.await(5, TimeUnit.SECONDS), "owner not ready");
            blocked.start();
            unrelatedWaiter.start();
            progressing.start();
            awaitState(blocked, Thread.State.BLOCKED);
            awaitState(unrelatedWaiter, Thread.State.WAITING);

            ThreadInfo[] first = take(bean);
            int firstTicks = TICKS.get();
            Thread.sleep(90);
            ThreadInfo[] second = take(bean);

            ThreadInfo blockedFirst = find(first, blocked.getId());
            ThreadInfo blockedSecond = find(second, blocked.getId());
            ThreadInfo waitingSecond = find(second, unrelatedWaiter.getId());
            ThreadInfo ownerSecond = find(second, owner.getId());

            check(blockedFirst != null && blockedSecond != null
                    && waitingSecond != null && ownerSecond != null,
                    "missing platform threads");
            boolean bothBlocked = blockedFirst.getThreadState() == Thread.State.BLOCKED
                    && blockedSecond.getThreadState() == Thread.State.BLOCKED;
            boolean sameOwner = blockedFirst.getLockOwnerId() == owner.getId()
                    && blockedSecond.getLockOwnerId() == owner.getId();
            boolean sameMonitor = blockedFirst.getLockInfo() != null
                    && blockedSecond.getLockInfo() != null
                    && blockedFirst.getLockInfo().getIdentityHashCode()
                       == System.identityHashCode(MONITOR)
                    && blockedSecond.getLockInfo().getIdentityHashCode()
                       == System.identityHashCode(MONITOR);
            boolean independentProgress = TICKS.get() > firstTicks;
            boolean unrelatedWaiting = waitingSecond.getThreadState() == Thread.State.WAITING
                    && waitingSecond.getLockOwnerId() == -1;

            check(bothBlocked, "not blocked in both samples");
            check(sameOwner, "owner changes");
            check(sameMonitor, "different monitor");
            check(independentProgress, "independent worker should advance");
            check(unrelatedWaiting, "latch waiter not identified");
            long[] deadlockedIds = bean.isSynchronizerUsageSupported()
                    ? bean.findDeadlockedThreads()
                    : bean.findMonitorDeadlockedThreads();
            boolean targetInDeadlock = deadlockedIds != null
                    && Arrays.stream(deadlockedIds).anyMatch(id ->
                        id == owner.getId() || id == blocked.getId());
            check(!targetInDeadlock, "scenario should be transient contention");
            System.out.println("blocked-samples=2");
            System.out.println("blocked-owner-consistent=" + sameOwner);
            System.out.println("blocked-monitor-consistent=" + sameMonitor);
            System.out.println("independent-work-progress=" + independentProgress);
            System.out.println("unrelated-latch-waiting=" + unrelatedWaiting);
            System.out.println("scenario-deadlock-detected=" + targetInDeadlock);
        } finally {
            RELEASE.countDown();
            WAITER_RELEASE.countDown();
            STOP_TICKS.set(true);
            if (owner.isAlive()) owner.join(5000);
            if (blocked.isAlive()) blocked.join(5000);
            if (unrelatedWaiter.isAlive()) unrelatedWaiter.join(5000);
            if (progressing.isAlive()) progressing.join(5000);
            check(!owner.isAlive() && !blocked.isAlive()
                    && !unrelatedWaiter.isAlive() && !progressing.isAlive(),
                    "test threads did not finish");
        }

        check(FAILURE.get() == null, "worker failure: " + FAILURE.get());
        check(blocked.getState() == Thread.State.TERMINATED,
                "blocked thread must eventually finish");
        check(bean.getThreadInfo(blocked.getId()) == null,
                "finished thread should disappear from ThreadMXBean");
        System.out.println("blocked-after-release=TERMINATED");
        System.out.println("threadinfo-after-join-null=true");
        System.out.println("workers-finished=true");
        System.out.println("tests=PASS");
    }
}
~~~

### 7.2. Compiling and Running

~~~bash
javac -encoding UTF-8 --release 17 BlockedTimelineDemo.java
java BlockedTimelineDemo
~~~

**Exact stdout** verified on OpenJDK 24 with Java 17 source/target:

~~~text
blocked-samples=2
blocked-owner-consistent=true
blocked-monitor-consistent=true
independent-work-progress=true
unrelated-latch-waiting=true
scenario-deadlock-detected=false
blocked-after-release=TERMINATED
threadinfo-after-join-null=true
workers-finished=true
tests=PASS
~~~

### 7.3. Explaining Each Conclusion

`blocked-samples=2` indicates both captures caught B in `BLOCKED`. `blocked-owner-consistent=true` and `blocked-monitor-consistent=true` confirm the same monitor object and the same owner at two timestamps—**still not proving deadlock**.

`independent-work-progress=true` shows another worker continued progressing: the application is not "completely frozen". `unrelated-latch-waiting=true` proves a `WAITING` thread without a lock owner is not automatically an error. `scenario-deadlock-detected=false` applies only to **the fixture's IDs** and does not mean other threads on the JVM cannot deadlock.

Finally, `blocked-after-release=TERMINATED` and `threadinfo-after-join-null=true` provide critical proof: once the owner released the lock, the contender finished and left the management registry. Keeping only the initial snapshot would miss the resolution and mislabel the incident.

### 7.4. Why Use Latches Instead of Fixed `Thread.sleep` to Hold the Owner?

A test using `Thread.sleep(1000)` inside `synchronized` can suffer noise from scheduling, slow machines, GC, or flaky CI. Here the owner waits on `RELEASE`; `main` actively releases it in `finally`, so **no permanent deadlock is created**. The `awaitState` assertions and timeouts verify states before sampling. This is a **test fixture**, not how to design critical sections in production code.

### 7.5. What Cannot Be Concluded from the Demo

- Does not prove a production application is deadlock-free.
- Does not infer all Java locks from a single `getLockInfo()`.
- Does not claim two snapshots are strictly synchronized.
- Does not treat an owner holding a monitor for 90 ms as a performance bug when SLAs differ.
- Does not use one independent worker's progress to declare all requests healthy.
- Does not automatically terminate/interrupt an owner when B is seen `BLOCKED`.

## 8. Diagnostic Comparison: Lack of Progress, Valid Waiting, and Real Deadlock

A production system must distinguish **scenarios that look alike yet have different causes**.

### 8.1. Same `WAITING`, Different Origins

| Thread stack/state | Likely explanation | Follow-up evidence |
| --- | --- | --- |
| `WAITING` at `CountDownLatch.await` | Validly awaiting event/signal or missing signal | Did producer task run? Deadline? |
| `WAITING` at `Thread.join` | Waiting for another thread to finish | Is target thread still working or blocked? |
| `WAITING` at `LockSupport.park` | AQS lock/condition/queue wait | `getLockInfo`, owner, queue length, progress |
| `TIMED_WAITING` at `Thread.sleep` | Retry backoff or timer | Deadline, error rate, retry count |
| `BLOCKED` at `synchronized` | Waiting on intrinsic monitor | Owner stack, hold time, lock ordering |
| `RUNNABLE` in loop | Busy work or starvation | CPU/JFR sampling, throughput |
| `RUNNABLE` in native I/O | May be blocked at OS/syscall | Socket timeouts, network traces |

### 8.2. An Owner Performing I/O Is Not a Monitor Deadlock Cycle

For instance, A holds a monitor while calling a slow remote service; B waits on the monitor held by A. `findDeadlockedThreads()` may return `null` because **there is no cycle among Java locks**, yet B is still impacted for seconds. The root cause is **blocking I/O inside a critical section**. The fix is shrinking the critical section, moving network I/O outside the monitor when consistency permits, using proper concurrency design, or adding timeouts/bulkheads/circuit breakers. Never treat "deadlock detector returned `null`" as "all OK".

### 8.3. Thread Pool Starvation

If every worker thread waits on futures with no workers left to run the tasks required to complete those futures, the system can stall even **without any Java monitor owner-cycle**. Investigate executor queue length, active counts, task dependencies, thread pool size, and work-stealing scheduling; never rely on a single `Thread.State`.

### 8.4. Application-Level Queues and Database Locks

Java `ThreadMXBean` knows nothing about the owner of a database row lock, distributed mutex, Redis lock, external API rate limiter, or network infrastructure. If `WAITING`/`BLOCKED` threads involve out-of-JVM resources, consult database diagnostics, traces, and service logs. `getLockOwnerId() == -1` **does not rule out** these dependencies.

## 9. Runnable Java 17+: `blockedCount` vs. `blockedTime`

`ContentionMetricsDemo.java` illustrates the difference between:
- **`getBlockedCount()`**: number of times a thread became `BLOCKED` trying to enter a monitor;
- **`getBlockedTime()`**: approximate cumulative blocked duration **only when contention monitoring is enabled**.

Inside an isolated test JVM, the program:
1. Checks `isThreadContentionMonitoringSupported()`.
2. Saves the initial `isThreadContentionMonitoringEnabled()` state.
3. If supported, **temporarily disables** monitoring, spawns an owner holding the monitor and a `BLOCKED` contender.
4. Contender's `getBlockedCount()` must be positive. With monitoring disabled, `getBlockedTime() == -1`.
5. If supported, **enables** monitoring and holds the blocked thread slightly longer.
6. Verifies `getBlockedTime() >= 0` when enabled, with the owner ID still matching.
7. In `finally`, releases the owner, joins workers, and **restores the original monitoring state**.

**Only toggle contention monitoring inside this standalone program.** In production or shared JVMs, mutating global management settings adds overhead and skews metrics for other tools.

### 9.1. `ContentionMetricsDemo.java` File

~~~java
import java.lang.management.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class ContentionMetricsDemo {
    private static final Object MONITOR = new Object();
    private static final CountDownLatch HOLDING = new CountDownLatch(1);
    private static final CountDownLatch RELEASE = new CountDownLatch(1);
    private static final AtomicReference<Throwable> FAILURE = new AtomicReference<>();

    static void check(boolean okay, String reason) {
        if (!okay) throw new AssertionError(reason);
    }

    static void untilBlocked(Thread t) throws Exception {
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
        while (System.nanoTime() < deadline && t.getState() != Thread.State.BLOCKED) {
            Thread.sleep(5);
        }
        check(t.getState() == Thread.State.BLOCKED, "thread not blocked");
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        boolean capability = bean.isThreadContentionMonitoringSupported();
        boolean originallyEnabled = capability
                && bean.isThreadContentionMonitoringEnabled();

        Thread owner = new Thread(() -> {
            try {
                synchronized (MONITOR) {
                    HOLDING.countDown();
                    RELEASE.await();
                }
            } catch (Throwable error) {
                FAILURE.compareAndSet(null, error);
            }
        }, "monitor-owner");

        Thread contender = new Thread(() -> {
            try {
                synchronized (MONITOR) {
                    // Obtains monitor after owner leaves synchronized block.
                }
            } catch (Throwable error) {
                FAILURE.compareAndSet(null, error);
            }
        }, "blocked-contender");

        try {
            if (capability) bean.setThreadContentionMonitoringEnabled(false);
            owner.start();
            check(HOLDING.await(5, TimeUnit.SECONDS), "owner not holding");
            contender.start();
            untilBlocked(contender);
            ThreadInfo withoutTime = bean.getThreadInfo(contender.getId(), 10);
            check(withoutTime != null && withoutTime.getBlockedCount() >= 1,
                    "blocked count should be positive");
            if (capability) check(withoutTime.getBlockedTime() == -1,
                    "time must be unavailable when monitoring disabled");

            if (capability) bean.setThreadContentionMonitoringEnabled(true);
            Thread.sleep(100);
            ThreadInfo afterEnable = bean.getThreadInfo(contender.getId(), 10);
            check(afterEnable != null, "thread absent during contention");
            boolean timeAvailable = capability && afterEnable.getBlockedTime() >= 0;
            if (capability) check(timeAvailable, "timing expected when enabled");
            check(afterEnable.getThreadState() == Thread.State.BLOCKED,
                    "still held by owner");
            check(afterEnable.getLockOwnerId() == owner.getId(), "owner id");

            System.out.println("contention-supported=" + capability);
            System.out.println("blocked-count-positive=true");
            System.out.println("disabled-time-unavailable=" +
                    (!capability || withoutTime.getBlockedTime() == -1));
            System.out.println("enabled-time-available=" + timeAvailable);
            System.out.println("blocked-owner-correct=true");
        } finally {
            RELEASE.countDown();
            if (owner.isAlive()) owner.join(5000);
            if (contender.isAlive()) contender.join(5000);
            if (capability) bean.setThreadContentionMonitoringEnabled(originallyEnabled);
            check(!owner.isAlive() && !contender.isAlive(),
                    "test threads still alive");
        }

        check(FAILURE.get() == null, "worker failure: " + FAILURE.get());
        System.out.println("contention-mode-restored=true");
        System.out.println("workers-finished=true");
        System.out.println("tests=PASS");
    }
}
~~~

### 9.2. Compiling and Running

~~~bash
javac -encoding UTF-8 --release 17 ContentionMetricsDemo.java
java ContentionMetricsDemo
~~~

**Exact stdout** on OpenJDK 24 (where contention monitoring is supported):

~~~text
contention-supported=true
blocked-count-positive=true
disabled-time-unavailable=true
enabled-time-available=true
blocked-owner-correct=true
contention-mode-restored=true
workers-finished=true
tests=PASS
~~~

### 9.3. Why Is `blockedTime` Not a Precise Stopwatch for Each Block?

`getBlockedTime()` is the **approximate accumulated milliseconds** the thread spent in `BLOCKED` **since contention monitoring was enabled**. The JVM may use timers of varying granularity and resets accumulated metrics when monitoring is re-enabled. Therefore:
- `-1` means unavailable, not a valid negative duration;
- `0` when enabled does not strictly mean "zero contention"—it may be rounded;
- Do not compare numbers before and after a disable/re-enable cycle as a continuous delta;
- Do not expect nanosecond timing accuracy;
- Do not treat `blockedTime` as `ReentrantLock.lock()` or DB/network wait duration;
- To investigate an individual request, use event-level instrumentation, JFR, or trace spans where appropriate.

### 9.4. The Program Is a Fixture, Not a Production Agent

The contender waits solely on a test monitor and does not measure business throughput. The program mutates global contention monitoring and restores it in `finally`; in real systems, enabling/disabling requires clear ownership, permissions, rollout controls, and observability cost assessments.

## 10. Grounded Deadlock Checks

### 10.1. Deadlock Requires a Dependency Cycle

A typical monitor deadlock:

~~~text
Thread A: holds monitor X -> waits for monitor Y
Thread B: holds monitor Y -> waits for monitor X

       A waits on Y (owned by B)
       B waits on X (owned by A)

       A ---> B ---> A  (cycle)
~~~

Two `BLOCKED` threads alone do not form a cycle; verify **who waits on which lock and who owns it**. An owner waiting 30 seconds on a DB creates no in-JVM cycle yet can still trigger a major incident.

### 10.2. Two Current Deadlock Detection APIs

~~~java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
long[] monitorCycles = bean.findMonitorDeadlockedThreads();

boolean syncUsageSupported = bean.isSynchronizerUsageSupported();
long[] allSupportedCycles = syncUsageSupported
        ? bean.findDeadlockedThreads()
        : null;
~~~

**Snippet**. `findMonitorDeadlockedThreads` finds **monitor-only cycles**. `findDeadlockedThreads` finds **monitor + ownable synchronizer cycles** if the JVM supports synchronizer usage; it can throw `UnsupportedOperationException` when unsupported. If your fallback sets `null` when unsupported, record the status as **"not supported"**, never "no deadlock found".

### 10.3. Limitations of the Approach

Both methods support **platform threads** and the API-covered lock types only. They do not detect:
- cycles involving virtual threads;
- deadlocks in database or distributed locks;
- thread pool starvation lacking a monitor owner cycle;
- waiting on a `CountDownLatch` nobody counts down;
- hung network I/O;
- application-level state-machine livelocks.

Hence `findDeadlockedThreads() == null` only means **no deadlock within the detector's scope was found at that instant**, not "everything is OK".

### 10.4. Do Not Create Permanent Deadlocks in Main Unit Tests

Two permanently deadlocked non-daemon threads can keep CI or the JVM from exiting. `BlockedTimelineDemo` used latches + `finally` to **simulate contention and clean up cleanly**. If you need to test the real detector, run it in an isolated process with a timeout and automatic process termination after the test; never create permanent deadlocks in a service or shared test runner.

## 11. Java 21+ Virtual Threads: What Is Missing from `ThreadMXBean`

Java 21 introduced **virtual threads** as a standard feature. Per Java SE 26 Javadoc, `ThreadMXBean` manages **platform threads** only:

- `dumpAllThreads(...)` does not list live virtual threads;
- `getAllThreadIds()` excludes virtual-thread IDs;
- `getThreadInfo(virtualId)` returns `null` even while the virtual thread is alive;
- `getThreadCount()` is not the total of all platform + virtual threads;
- `ThreadMXBean` deadlock detection does not detect cycles containing virtual threads.

**Never use `ThreadMXBean` as the sole observation source** for an application with virtual threads. A hang involving virtual tasks can be **completely absent** from a `ThreadMXBean` dump.

### 11.1. `jcmd Thread.dump_to_file` for Both Platform and Virtual Threads

Modern JDKs provide:

~~~bash
jcmd <pid> Thread.dump_to_file -format=text threads.txt
jcmd <pid> Thread.dump_to_file -format=json threads.json
~~~

These are **illustrative commands**—replace `<pid>` with an authorized process PID, use an appropriate file path, and note the output can be large. Oracle Java SE 26 documentation states `Thread.dump_to_file` contains both platform and virtual threads, timestamps, and related locks, yet **does not create a consistent stop-the-world snapshot** and **does not run deadlock detection**. That differs from `ThreadMXBean` in both scope and semantics.

**Avoid using `-format=plain` if your target JDK syntax requires `text` per current docs**; per Oracle Java SE 26, the command supports `-format=text` and `-format=json`.

### 11.2. JFR: Seeing What Happens Over Time

**Java Flight Recorder** provides events for lock contention, monitor enter, thread park, CPU scheduling, virtual-thread events, and more depending on JDK/configuration. It helps answer:
- How many monitor waits exceeded a threshold?
- Which stacks repeat?
- How long did the owner hold the lock, and were I/O or GC involved?
- During which traffic/time windows did the issue recur?
- How did general behavior differ between platform and virtual tasks?

Never enable all high-volume events unboundedly: configure thresholds, recording duration, max age/size, access controls, and redaction policies.

### 11.3. `Thread.print` Is Not Equivalent to `dump_to_file`

`jcmd <pid> Thread.print -l` on HotSpot differs from `Thread.dump_to_file` regarding virtual threads (it can show mounted virtual threads). When all virtual threads are needed, choose the right tool/command for your JDK; never assume all "thread dump" commands behave identically. Likewise, never rely on a JVM thread count from an exporter if that exporter only queries `ThreadMXBean`.

## 12. Multi-Evidence Diagnostic Workflow

This is a practical workflow that requires no whole-JVM pause or runtime synchronization edits:

### Step 1. Identify User-Facing Symptoms

Record:
- timestamp, service/instance/JDK version;
- endpoint/operation experiencing slowdowns or timeouts;
- blast radius: fraction of slow requests, queue depth, throughput, error rate;
- any recent deployments, config changes, GC activity, or traffic shifts.

Without real impact, a thread `WAITING` in an idle worker pool may be completely normal.

### Step 2. Capture Bounded Snapshots

Use `ThreadMXBean` for platform threads, bounding `maxDepth` and output size. Check monitor/synchronizer capabilities first. On Java 21+ with virtual threads, use `jcmd Thread.dump_to_file`/JFR appropriately if virtual threads must be observed.

### Step 3. Map the Waiting Chain

For each suspicious thread:
- state at snapshot time;
- stack trace;
- lock object class/identity;
- owner ID/name if available;
- ownable locks and object monitors held by the owner;
- blocked/waited counters/times if supported;
- correlation with business task/trace when safe.

### Step 4. Repeat While the Issue Persists

Capture a follow-up snapshot with a timestamp, matching **the same thread ID and lock identity/owner**. Record task/owner progress and changes rather than merely counting `BLOCKED`. Spacing between snapshots must respect service latency budgets and quotas.

### Step 5. Check Cycles Separately

Invoke the deadlock detector according to capabilities. If cycles appear, cross-check lock ownership/stacks to find the root cause. If none appear, still evaluate long critical sections, slow I/O, starvation, application dependencies, and virtual threads.

### Step 6. Evaluate Root Cause and Fix the Design

Possible fixes include:
- shortening `synchronized` blocks;
- avoiding holding Java locks across blocking network/database I/O if business consistency permits;
- standardizing lock acquisition order;
- using lock timeouts/cancellation and proper `finally` blocks;
- reducing shared mutable state;
- resolving thread pool starvation / `Future` dependencies;
- tuning queues/backpressure and external service timeouts;
- observing via JFR/tracing rather than aggressive polling.

### Step 7. Verify After Fixing

Do not stop at "no `BLOCKED` in one snapshot"; verify:
- requests complete properly;
- throughput, latency, and error rates recover;
- no abnormally prolonged waiting chains remain;
- the deadlock detector reports no cycles within its checked scope;
- CPU/GC/queue/lock pressures show no regressions;
- business and concurrency logic hold under integration/stress tests.

## 13. Security and Performance of Diagnostic Tooling

### 13.1. Thread Dumps Can Expose Internal Data

Stack traces, thread names, and lock class names can reveal internal package names, app-injected tenant/user IDs in thread names, and infrastructure paths. Never return raw dumps over public HTTP endpoints or paste them into uncontrolled tickets/logs.

Implement:
- authentication and admin-only authorization;
- audit trails for diagnostic actions;
- quotas on frequency, size, stack depth, and retention;
- redaction/handling of sensitive data;
- retention and deletion per policy;
- host/container permission controls on running `jcmd`/JFR.

### 13.2. Snapshot Cost Is Not Zero

`dumpAllThreads` and `findDeadlockedThreads` are meant for troubleshooting and can consume notable resources when processes have many platform threads. A JVM running thousands of platform threads with deep stacks and lock info can generate massive payloads. Never enable "dump every second" just to make a dashboard chart look pretty.

### 13.3. Never Drive Synchronization from Snapshots

`ThreadInfo` may be stale the moment it returns. Never use an owner ID to call `Thread.stop()`/`Thread.suspend()`, attempt to unlock another thread's object, or mutate state based on an assumption from a dump. Dangerous/legacy thread manipulation is not a solution. Fix the concurrency root cause, cancellation, and timeouts properly.

### 13.4. Mark the Report's Scope Clearly

A professional report should state:

~~~text
timestampUtc=...
jvmId=...
jdkVersion=...
captureSource=ThreadMXBean.dumpAllThreads
threadScope=platform-only
monitorUsageSupported=true/false
synchronizerUsageSupported=true/false
contentionMonitoringSupported=true/false
contentionMonitoringEnabled=true/false
maxDepth=20
sampleCount=3
sampleSpacingMs=...
deadlockDetectionScope=platform-monitor-and-ownable-only
virtualThreadsIncluded=false
dataSensitivity=admin-only
~~~

This is a **schema template**, not Java demo stdout. `true/false` values must be read from the live JVM; never fabricate production metadata. With `jcmd Thread.dump_to_file`, adjust `captureSource`/`threadScope`/`deadlockDetectionScope` to reflect that tool instead of `ThreadMXBean` metadata.

## 14. Common Diagnostic Mistakes

| Mistake | Why it is dangerous | Better approach |
| --- | --- | --- |
| Seeing one `BLOCKED` and concluding deadlock | Brief contention also causes `BLOCKED` | Multiple snapshots, owner cycle, progress |
| Seeing `WAITING` and concluding app hung | Idle workers/latches/queues wait normally | Traces, backlog, deadlines |
| Seeing `RUNNABLE` and concluding progress | Could be a busy loop or native I/O | CPU/JFR and request completion |
| Capturing snapshots without timestamps | Cannot tell whether it is prolonged | Record timestamps and spacing |
| Seeing three snapshots and assuming deadlock | Long lock holds need not involve a cycle | `findDeadlockedThreads` and owner chain |
| Looking only at the blocked thread, ignoring the owner | Misses why the lock is held | Inspect owner stack and held locks |
| Reading `getLockedMonitors` of blocked thread to find waited lock | Those are locks currently held | Use waiter's `getLockInfo` |
| Looking only for `BLOCKED` to spot `ReentrantLock` contention | AQS waiters are usually `WAITING` | Check `LockInfo`/owners + stack |
| Treating `identityHashCode` as a globally unique ID | Not guaranteed unique/stable | Correlate process + class + time |
| Treating `getBlockedCount` as duration | Count is event count, not ms | Use `getBlockedTime` if enabled, and traces |
| Reading `blockedTime = -1` as `-1 ms` | Sentinel for unavailable when disabled | Display N/A |
| Reading `getBlockedTime` as `ReentrantLock` wait time | Covers monitor `BLOCKED` time only | JFR/instrumentation for AQS |
| Toggling contention monitoring per request | Global state, overhead, resets stats | Explicit ownership/config change |
| Using `findDeadlockedThreads() == null` to declare healthy | Misses DB/latch/starvation hangs | Combine multiple sources |
| Calling `findDeadlockedThreads` when synchronizers unsupported | May throw `UnsupportedOperationException` | Check capability and report N/A |
| Treating `ThreadMXBean` as all Java 21+ threads | Excludes virtual threads | `jcmd`/JFR |
| Seeing `getThreadInfo(vtId) == null` and assuming thread died | Virtual threads are excluded by API | Virtual-aware diagnostics |
| Treating `jcmd` dump as a strictly atomic snapshot | Modern dump is not stop-the-world | Timestamps + correlation |
| Exposing public endpoint returning full stacks | Leaks structure and sensitive names | Admin-only, redaction |
| Dumping continuously with no quota | Allocation/latency overhead | Triggered/rate-limited capture |
| Using `Thread.stop` to "fix deadlock" | Unsafe/legacy | Fix lock ordering and cancellation |
| Holding DB/network calls inside `synchronized` | Causes lock convoys | Shrink critical sections |
| Mixing up test fixtures and production code | Fixture latches intentionally hold monitors | Keep strictly in isolated tests |
| Seeing `ownerId = -1` and asserting no dependencies | Latch/DB/unknown owner | App traces and external diagnostics |
| Mixing uptime/system clock with `nanoTime` | Broken elapsed-time math | Keep wall timestamps and monotonic durations separate |
| Querying global platform thread count to count virtual tasks | Virtual threads excluded | Virtual-aware tools/counters |

## 15. Testing and Investigation Checklist

| Scenario | Expected evidence/outcome |
| --- | --- |
| Short monitor hold | `BLOCKED` snapshot, then thread completes |
| Two snapshots both `BLOCKED` | Still insufficient to conclude deadlock |
| Stable owner ID | Lock relationship correlated |
| Owner changes | Re-evaluate hypothesis; discard stale assumptions |
| Independent task progress | JVM is not completely halted |
| Latch waiter `WAITING` | No mandatory monitor owner |
| `ReentrantLock` waiter `WAITING` | May be AQS contention |
| Blocking DB I/O inside owner | Not necessarily a JVM deadlock |
| Rising queue depth + falling throughput | Sign of user-visible app impact |
| Monitor-only cycle | `findMonitorDeadlockedThreads` detects if present |
| Monitor + ownable cycle | `findDeadlockedThreads` if supported |
| Thread pool starvation | May have no monitor deadlock |
| External/distributed locks | Requires DB/distributed diagnostics |
| Thread finishes between samples | `getThreadInfo(id)` may return `null` |
| `getBlockedCount` | Block count, not duration |
| Contention monitoring disabled | `getBlockedTime == -1` |
| Contention monitoring enabled | `getBlockedTime >= 0` (approximate) |
| Contention monitoring unsupported | Report unsupported; do not enable |
| `isObjectMonitorUsageSupported` false | Do not request `lockedMonitors=true` |
| `isSynchronizerUsageSupported` false | Do not request `lockedSynchronizers=true` |
| `maxDepth=20` | ≤ 20 frames/thread; does not cap thread count |
| Live Java 21+ virtual thread | Absent from `ThreadMXBean` dump |
| Virtual-aware dump | `jcmd Thread.dump_to_file` supports it |
| JFR recording | Appropriate thresholds, retention, permissions |
| Redaction/authorization | No sensitive stacks or thread names leaked |
| Rate limit | Diagnostics do not cause a new incident |
| After code fix | Request latency/throughput recover |
| Test cleanup | Latches released, threads joined, settings restored |
| JDK upgrade | Revalidate semantics and tool formats |

### 15.1. Even Deadlock-Free Tests Must Complete Cleanly

In `BlockedTimelineDemo`, **actively releasing locks and joining** proves the test termination condition, distinct from asserting `findDeadlockedThreads() == null` at one instant. You cannot use this demo test as proof a business app will never deadlock, yet it empirically shows why state snapshots alone are insufficient.

### 15.2. Collection Frequency Must Fit the Incident

A normal request taking milliseconds might use a few observations spaced 50–100 ms apart in a lab, whereas production has different SLAs, JVM sizes, and costs. **Never default to capturing 3 snapshots × 100 ms on every request**; instead use incident triggers, cooldowns/rate limits, and low-cost metrics. For very short-lived issues, prefer event-based profiling/JFR over continuous dump polling.

## 16. Self-Assessment Questions

**1.** Is a `BLOCKED` thread definitely deadlocked?

**Answer:** No. It is waiting on an intrinsic monitor and may be released immediately afterward.

**2.** Do two `BLOCKED` snapshots prove deadlock?

**Answer:** No. They show contention persisted over the observation window, but you still need owner cycles, progress, and root cause.

**3.** Is a `WAITING` thread definitely an error?

**Answer:** No. Waiting on a latch, queue, join, or `LockSupport.park` can be by design.

**4.** Does `RUNNABLE` mean the thread is using 100% CPU?

**Answer:** No. Java state is not equivalent to OS CPU sampling.

**5.** How do `getLockInfo()` and `getLockedMonitors()` differ?

**Answer:** `getLockInfo` describes the lock the thread is waiting on; `getLockedMonitors` describes monitors the thread is holding.

**6.** What does `getLockOwnerId() == -1` mean?

**Answer:** The owner is unknown or nonexistent per the API at snapshot time; it does not rule out all dependencies.

**7.** Does `getBlockedCount()` measure wait duration?

**Answer:** No, it counts the number of times `BLOCKED` occurred when acquiring a monitor.

**8.** Is `getBlockedTime() == -1` a valid duration?

**Answer:** No, it means unavailable when contention monitoring is disabled.

**9.** Does `getBlockedTime()` measure `ReentrantLock.lock()` waiting time?

**Answer:** Not directly; it measures monitor `BLOCKED` time. Use JFR/tracing for AQS and other waits.

**10.** Why does each snapshot need a timestamp?

**Answer:** To compare intervals and state transitions without mixing owners/states from different moments.

**11.** How do `findMonitorDeadlockedThreads` and `findDeadlockedThreads` differ?

**Answer:** The first finds monitor-only cycles; the second expands to monitor + ownable synchronizer cycles if supported by the JVM.

**12.** If the detector finds no deadlock, is the application guaranteed healthy?

**Answer:** No. There can still be starvation, database waits, virtual-thread issues, and long critical sections.

**13.** Does `ThreadMXBean` list Java 21+ virtual threads?

**Answer:** No; it manages platform threads only.

**14.** Which tool can dump both virtual threads and platform threads?

**Answer:** `jcmd <pid> Thread.dump_to_file -format=json <file>` or `-format=text` on supporting JDKs.

**15.** Is `jcmd Thread.dump_to_file` a strictly atomic snapshot?

**Answer:** No. Documentation states it does not stop the entire VM, uses per-thread timestamps, and performs no deadlock detection.

**16.** Should you capture full stacks every 10 ms in production?

**Answer:** No. That adds heavy overhead and data-exposure risk; use triggered captures and rate limits.

**17.** Why does the demo include an independent progress thread?

**Answer:** To prove work keeps advancing while one contender is `BLOCKED`; never infer the whole JVM froze from one thread.

**18.** Why does the demo include a separate latch waiter?

**Answer:** To show `WAITING` is a valid, owner-independent state that does not imply deadlock.

**19.** Why shouldn't contention monitoring metrics be toggled on every request?

**Answer:** It is JVM-global state with overhead and counter/time reset semantics; control it at the ops/config level.

**20.** After a fix, what should you verify besides thread states?

**Answer:** Throughput, latency, error rates, queue progress, owner dependencies, regression/stress tests, and appropriate diagnostics.

### Practice Exercises

1. Compile and run `BlockedTimelineDemo.java`; explain why both snapshots show `BLOCKED` yet after release the thread reaches `TERMINATED`.
2. Change the spacing between the two snapshots from 90 ms to 200 ms, and discuss why elapsed time alone does not prove deadlock.
3. Print `getLockOwnerName()`, `getLockInfo()`, and `getStackTrace()` of the blocked thread in the lab, distinguishing owner from waiter.
4. Try `dumpAllThreads(false, false, 5)` and confirm owned-monitor arrays are empty even while the lock is held.
5. Use `getThreadInfo(new long[]{ownerId, blockedId}, flags, 20)` instead of a whole-JVM dump when only two IDs matter.
6. Remove `RELEASE.countDown()` in **an isolated test process with a timeout** to observe why the test fails to exit; never run this in a shared build process.
7. Add an independent task incrementing a business counter and compare it with the `TICKS` heartbeat.
8. Try a `ReentrantLock` waiter and observe `WAITING`/`LockInfo`, comparing against intrinsic monitor `BLOCKED`.
9. Try `CountDownLatch.await` with a timed wait and explain states/timeouts.
10. Run `ContentionMetricsDemo` and confirm disabled blocked time is `-1` while enabled is non-negative on a supporting JVM.
11. Update code to restore contention monitoring in `finally` even if an assertion fails; verify ownership.
12. Explicitly note that `blockedCount` is a count rather than a duration in a mock dashboard.
13. Design app tracing to measure how long an owner holds a monitor instead of using thread snapshots as a timer.
14. Test `findMonitorDeadlockedThreads`/`findDeadlockedThreads` inside an isolated process with a timeout.
15. On Java 21+, create a virtual thread and observe `getThreadInfo(virtualId) == null` even while it is alive.
16. Use `jcmd <pid> Thread.dump_to_file -format=json <file>` (with proper permissions) and compare against platform-only `ThreadMXBean`.
17. Use JFR to capture contention events over an interval in a local benchmark.
18. Compare request progress and queue depth when the owner holds the lock for 50 ms vs. 500 ms.
19. Write an investigation runbook for a hung service: symptom → samples → owner chain → progress → deadlock check → fix → regression tests.
20. Design an admin-only diagnostic endpoint with `maxDepth`, rate limit, redaction, TTL, and auditing.
21. Write a test handling `getThreadInfo` returning `null` between two snapshots because a thread terminated.
22. Distinguish a task `WAITING` on a latch from a request awaiting a database query using application traces.
23. Inspect a `getBlockedTime() == 0` value while monitoring is enabled and explain rounding/measurement semantics.
24. Ensure tooling uses virtual-aware diagnostics when a service migrates to a virtual-thread-per-task executor.

## 17. Still-Applicable Official Documentation

- [Oracle Java SE 26 — ThreadMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html): platform-thread scope, `getThreadInfo`/`dumpAllThreads`, capability flags, contention monitoring, and deadlock detection.
- [Oracle Java SE 26 — ThreadInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadInfo.html): state, lock owner, blocked/wait counters and time semantics.
- [Oracle Java SE 26 — Thread.State](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.State.html): `NEW`, `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, `TERMINATED`.
- [Oracle Java SE 26 — Thread](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html): platform/virtual threads, IDs, and lifecycle.
- [Oracle Java SE 26 — ManagementFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ManagementFactory.html): obtaining the current `ThreadMXBean`.
- [Oracle Java SE 26 — LockInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/LockInfo.html): locked/waiting object identity.
- [Oracle Java SE 26 — MonitorInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MonitorInfo.html): monitor ownership and locked stack frame.
- [Oracle Java SE 26 — ReentrantLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): ownable synchronizer behavior.
- [Oracle Java SE 26 — CountDownLatch](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html): waiting fixtures.
- [Oracle Java SE 26 — LockSupport](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): `park`/`unpark` and `WAITING`.
- [Oracle Java SE 26 — ThreadMXBean deadlock contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html#findDeadlockedThreads()): cycle detection limits.
- [Oracle Java SE 26 — jcmd](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html): `Thread.dump_to_file`, `Thread.print`.
- [Oracle Java SE 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html): virtual-thread scope, virtual-aware dumps.
- [Oracle Java SE 26 — Java Flight Recorder API](https://docs.oracle.com/en/java/javase/26/jfapi/): event-based diagnostics.
- [Oracle Java SE 26 — Monitoring and Management Using JMX](https://docs.oracle.com/en/java/javase/26/management/): management/diagnostics infrastructure.
- [Oracle Java SE 21 — ThreadMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html): platform-only MXBean in the virtual-thread era.
- [Oracle Java SE 17 — ThreadMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadMXBean.html): API available for Java 17 runnable examples.
- [Oracle Java SE 17 — ThreadInfo](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadInfo.html): getter semantics and lock-owner information.

**Key takeaway:** A single `BLOCKED` is just point-in-time state data, **insufficient to conclude deadlock**. Gather multiple observations, compare lock owners/identities/stacks, measure latency and progress, and use appropriately scoped deadlock detectors; understand that `getBlockedCount` differs from `getBlockedTime` and `-1` time means unavailable. Java `ThreadMXBean` manages **platform threads** only; applications with virtual threads must also use **jcmd/JFR**. The strongest evidence is **what changes over time and which root cause blocks forward progress**, never an isolated `Thread.State` label.
