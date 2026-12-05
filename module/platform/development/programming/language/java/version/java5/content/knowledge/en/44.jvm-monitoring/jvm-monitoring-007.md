# Detecting Lock Contention and Deadlocks Where Supported

## 1. Distinguishing Lock Contention from Deadlock

A thread waiting on a lock is not necessarily deadlocked. In multithreaded applications, a thread pausing to wait for a monitor, condition, task result, or I/O is normal behavior. A deadlock occurs when a group of threads forms a dependency cycle: each thread holds a resource and waits for a resource held by another thread in the cycle, preventing any thread from proceeding.

Two-thread example:

- Thread A holds the monitor of the account object and waits for the inventory monitor.
- Thread B holds the inventory monitor and waits for the account monitor.

If both continue waiting, neither thread can acquire the missing monitor to exit its critical section.

A thread in BLOCKED or WAITING state is only a signal to investigate. To conclude a deadlock, you must examine the relationship between the waiting thread, the lock it needs, and the thread owning that lock.

## 2. Reading Thread States Properly

`Thread.State` describes the observed state of a Java thread:

| State | Meaning | Does it prove deadlock by itself? |
| --- | --- | --- |
| `NEW` | Created but not started yet | No |
| `RUNNABLE` | Running or ready to run in the JVM; may be waiting for OS resources | No |
| `BLOCKED` | Waiting to acquire an intrinsic monitor to enter or re-enter a synchronized block/method | No |
| `WAITING` | Waiting indefinitely for an action by another thread, such as Object.wait(), Thread.join(), or LockSupport.park() | No |
| `TIMED_WAITING` | Waiting with a time limit, such as sleep, timed wait, timed join, or timed park | No |
| `TERMINATED` | Terminated | No |

BLOCKED specifically means waiting on an intrinsic monitor. When a thread waits on a ReentrantLock, it is typically parked and may show up as WAITING or TIMED_WAITING. Therefore, filtering only for BLOCKED will miss some lock-waiting situations.

Object.wait() also has special semantics: a thread must own the monitor before calling it, then releases the monitor and waits for a notification, timeout, or interruption. When woken up, it must re-acquire the monitor before continuing. A thread in WAITING inside Object.wait() does not by default hold the monitor it waited on.

## 3. ThreadMXBean: The JVM Thread Monitoring API

The JDK provides ThreadMXBean in the java.lang.management package. You can obtain the bean for the current JVM via:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threadMXBean =
        ManagementFactory.getThreadMXBean();
```

ThreadMXBean lets you:

- Get current thread count and peak recorded thread count.
- Get thread state, stack trace, lock owner, and lock details.
- Check the JVM's capability to monitor object monitors and ownable synchronizers.
- Detect deadlock cycles among lock types supported by the implementation.
- Track blocked/waited times if contention monitoring is supported and enabled.

This is a management and diagnostic API. Do not use deadlock detection results as a business synchronization mechanism or as a condition deciding which thread is allowed to run.

## 4. Two Levels of Deadlock Detection

ThreadMXBean has two methods that must be distinguished:

| API | Detection scope | API milestone |
| --- | --- | --- |
| `findMonitorDeadlockedThreads()` | Deadlock cycles involving intrinsic object monitors (synchronized) | Java 5 |
| `findDeadlockedThreads()` | Cycles involving object monitors and ownable synchronizers | Java 6 |

An ownable synchronizer is a synchronizer exclusively owned by one thread, such as locks based on AbstractQueuedSynchronizer like ReentrantLock and the locks of ReentrantReadWriteLock.

If the application uses ReentrantLock, findDeadlockedThreads() is a more comprehensive choice than findMonitorDeadlockedThreads(). Still, this API does not detect every form of waiting in an application. For example, circular dependencies across Futures, semaphores, CountDownLatch, message queues, database locks, or external resources may not be represented as monitor/ownable-synchronizer cycles recognized by ThreadMXBean.

You need to check JVM capabilities before requesting this information:

```java
boolean monitorsSupported =
        threadMXBean.isObjectMonitorUsageSupported();
boolean synchronizersSupported =
        threadMXBean.isSynchronizerUsageSupported();
```

If the implementation does not support the needed usage type, operations requesting that information may throw UnsupportedOperationException. Record that limitation in monitoring results rather than concluding there is no deadlock.

## 5. Detecting Monitor Deadlocks

findMonitorDeadlockedThreads() returns the IDs of threads forming an intrinsic monitor waiting cycle, or null if none is found:

```java
long[] deadlockedIds =
        threadMXBean.findMonitorDeadlockedThreads();

if (deadlockedIds == null) {
    System.out.println("No monitor deadlock detected");
} else {
    for (int i = 0; i < deadlockedIds.length; i++) {
        System.out.println(
                "Deadlocked thread id=" + deadlockedIds[i]);
    }
}
```

This method is suitable when Java 5 API compatibility is required and the application mainly uses synchronized. It is insufficient for checking deadlocks involving ownable synchronizers.

## 6. Detecting Deadlocks Including Ownable Synchronizers

On JVMs supporting object monitor usage and synchronizer usage, use findDeadlockedThreads():

```java
long[] deadlockedIds = threadMXBean.findDeadlockedThreads();

if (deadlockedIds == null) {
    System.out.println("No supported lock deadlock detected");
} else {
    System.out.println(
            "Detected deadlocked threads: " + deadlockedIds.length);
}
```

This method covers deadlocks on both intrinsic monitors and ownable synchronizers. It is useful in applications using synchronized alongside ReentrantLock or ReentrantReadWriteLock.

Before calling, you should check:

```java
if (!threadMXBean.isObjectMonitorUsageSupported()
        || !threadMXBean.isSynchronizerUsageSupported()) {
    throw new UnsupportedOperationException(
            "JVM does not support full deadlock monitoring");
}
```

If only one usage type is supported, you can choose findMonitorDeadlockedThreads() when object monitor usage is supported and explicitly report that ownable synchronizers are not covered. Do not interpret a monitor-only result as meaning the entire application is free of deadlocks.

## 7. Retrieving Stack Traces, Lock Owners, and Lock Details

When suspicious IDs are detected, retrieve information to understand where threads are and whom they are waiting on. ThreadInfo has important fields:

| Property | Meaning |
| --- | --- |
| `getThreadName()` / `getThreadId()` | Thread name and ID |
| `getThreadState()` | State at snapshot time |
| `getStackTrace()` | Thread stack trace |
| `getLockInfo()` | Lock the thread is waiting on |
| `getLockOwnerId()` / `getLockOwnerName()` | Thread owning the waited-on lock, if determinable |
| `getLockedMonitors()` | Intrinsic monitors held by the thread, if requested and supported |
| `getLockedSynchronizers()` | Ownable synchronizers held by the thread, if requested and supported |

ThreadInfo is a point-in-time snapshot. A thread can change state or terminate right after the snapshot is taken; therefore, the information may no longer reflect the current state by the time you read the log.

## 8. Collecting a Full Snapshot for Deadlocked Threads

The following example uses the dumpAllThreads(boolean, boolean, int) API introduced in JDK 10 to fetch stack traces along with monitor and synchronizer info, then filters for the detected IDs:

```java
import java.lang.management.LockInfo;
import java.lang.management.ManagementFactory;
import java.lang.management.MonitorInfo;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.HashSet;
import java.util.Set;

static void reportDeadlocks(ThreadMXBean bean) {
    if (!bean.isObjectMonitorUsageSupported()
            || !bean.isSynchronizerUsageSupported()) {
        System.out.println(
                "Full monitor/synchronizer details are unsupported");
        return;
    }

    long[] deadlockedIds = bean.findDeadlockedThreads();
    if (deadlockedIds == null) {
        System.out.println("No supported lock deadlock detected");
        return;
    }

    Set<Long> deadlockedSet = new HashSet<Long>();
    for (int i = 0; i < deadlockedIds.length; i++) {
        deadlockedSet.add(Long.valueOf(deadlockedIds[i]));
    }

    ThreadInfo[] snapshot = bean.dumpAllThreads(true, true, 64);
    for (int i = 0; i < snapshot.length; i++) {
        ThreadInfo info = snapshot[i];
        if (info == null
                || !deadlockedSet.contains(
                        Long.valueOf(info.getThreadId()))) {
            continue;
        }

        System.out.println(info.toString());

        MonitorInfo[] monitors = info.getLockedMonitors();
        for (int j = 0; j < monitors.length; j++) {
            MonitorInfo monitor = monitors[j];
            System.out.println(
                    "  monitor=" + monitor
                    + ", lockedStackDepth="
                    + monitor.getLockedStackDepth());
        }

        LockInfo[] synchronizers = info.getLockedSynchronizers();
        for (int j = 0; j < synchronizers.length; j++) {
            System.out.println(
                    "  ownableSynchronizer=" + synchronizers[j]);
        }
    }
}

ThreadMXBean bean = ManagementFactory.getThreadMXBean();
reportDeadlocks(bean);
```

dumpAllThreads(true, true, 64) limits stack traces to at most 64 frames and requests monitor/synchronizer details. This is a JDK 10+ API. If older JDKs must be supported, use the corresponding overload supported by the runtime or fetch ThreadInfo by ID with stack depth; in that case, explicitly note which monitor/synchronizer info could not be collected.

Between running findDeadlockedThreads() and dumpAllThreads(), thread states can change. A thread in the list may terminate before the snapshot; conversely, the snapshot may capture a new state. When investigating incidents, record the sampling time and consider collecting an additional thread dump for cross-checking.

## 9. How to Read a Deadlock Cycle

A useful deadlock report must allow tracing the cycle:

1. Identify which lock thread A is waiting on.
2. Read getLockOwnerId() to find the thread owning that lock.
3. Check which lock the owner thread holds and which lock it is waiting on next.
4. Repeat until returning to the starting thread.
5. Cross-check stack traces to locate where the code acquired the lock and where it is waiting on the lock.

Illustrative example:

```text
Thread-A:
  - waiting to lock: InventoryLock
  - lock owner: Thread-B
  - currently holds: AccountLock

Thread-B:
  - waiting to lock: AccountLock
  - lock owner: Thread-A
  - currently holds: InventoryLock
```

The cycle Thread-A → Thread-B → Thread-A shows two threads mutually dependent on each other. When reading real reports, inspect object/lock identity and stack frames, not just the lock class name, because many instances can share the same class.

## 10. Thread Dumps via jcmd

When diagnosing a running JVM, jcmd is the modern JDK tool for requesting a thread dump:

```bash
jcmd <pid> Thread.print -l
```

<pid> is the process ID of the JVM to inspect. Depending on the OS and permissions, the command must run under a user with appropriate attach permissions. The -l option requests additional lock information in the thread dump.

When reading the output:

- Look for the deadlock description detected by the JVM.
- Read thread names, states, and stack traces.
- Find waited-on locks and held locks.
- For java.util.concurrent locks, inspect ownable synchronizer details if provided by the dump.
- Cross-check threads within the same cycle.

Do not run dump commands continuously at high frequency in production. Large thread dumps can generate substantial log volume and the collection itself has overhead.

## 11. Tracking Lock Contention Over Time

Deadlocks stop a group of threads from progressing, yet ordinary contention can also drive latency high without forming a cycle. ThreadMXBean provides blocked time and waited time if the JVM supports contention monitoring.

Check and enable the feature when needed:

```java
if (bean.isThreadContentionMonitoringSupported()) {
    if (!bean.isThreadContentionMonitoringEnabled()) {
        bean.setThreadContentionMonitoringEnabled(true);
    }
}
```

getBlockedTime() and getWaitedTime() on ThreadInfo are cumulative milliseconds per thread while contention monitoring is enabled; if unsupported or not enabled, the value may be -1. These are diagnostic indicators, not exact per-request timers.

Enabling monitoring can create overhead depending on the JVM and workload. Evaluate the cost before leaving it enabled permanently, especially in systems with many threads.

## 12. Java Flight Recorder and Observation Tools

Java Flight Recorder (JFR) can record events related to lock waiting and parking, which is useful when you need to inspect contention over a timeline rather than capturing only a single point in time:

- jdk.JavaMonitorEnter: wait time when entering an intrinsic monitor.
- jdk.JavaMonitorWait: instances where a thread calls Object.wait().
- jdk.ThreadPark: instances where a thread parks, common in java.util.concurrent synchronization mechanisms.

You can start a short recording using jcmd on JDKs supporting JFR:

```bash
jcmd <pid> JFR.start name=LockInvestigation settings=profile duration=60s filename=locks.jfr
```

Open the recording file with Java Mission Control to filter by thread, event type, wait duration, and stack trace. Event names and recording settings depend on the JDK/version; check the list of events available in the target runtime.

JFR helps detect prolonged lock contention, thread parking, and code paths that frequently wait. It does not replace analyzing deadlock cycles with ThreadMXBean or thread dumps.

## 13. Scope Limitations of Deadlock Detection

ThreadMXBean's deadlock detection APIs focus on:

- Intrinsic object monitors, typically from synchronized.
- Ownable synchronizers recognized by the JVM, such as certain exclusive locks in java.util.concurrent.

They are not an analyzer for the entire application dependency graph. Several situations can stall system progress without appearing in the results:

- Two tasks waiting on each other's Future results.
- A thread waiting on a CountDownLatch with no thread left to count down.
- An unreleased Semaphore.
- Deadlocks between transactions/database locks in a database management system.
- Threads waiting for responses from a remote service or message queue.
- Logical dependency cycles through callbacks, executors, or resource pools.

In such cases, combine thread dumps, correlation IDs in logs, executor metrics, tracing, database diagnostics, and JFR. Do not interpret findDeadlockedThreads() == null as "the application definitely has no deadlock".

## 14. From Detection to Remediation

Once a cycle is found, prioritize fixing lock acquisition rules:

- Establish a global lock ordering and follow it on all code paths.
- Reduce lock hold duration; avoid calling remote services or doing slow I/O inside a locked section when avoidable.
- Avoid nesting multiple locks unnecessarily.
- With Lock, consider tryLock(timeout, unit) to bound wait time and provide a fallback path when the lock cannot be acquired.
- For cancellable operations, consider lockInterruptibly() and design proper interruption handling.
- Review ownership and resource lifecycles to ensure locks are always released in finally or an equivalent try/finally block.

Example of bounding wait time:

```java
if (lock.tryLock(500, TimeUnit.MILLISECONDS)) {
    try {
        updateAccount();
    } finally {
        lock.unlock();
    }
} else {
    handleLockTimeout();
}
```

A timeout does not fix a deadlock on its own; it gives a task the opportunity to escape indefinite waiting and handle the error in a controlled way. Data consistency must be evaluated before retrying.

Do not attempt to kill threads using unsafe thread-stopping APIs. You cannot safely release a held monitor by forcing a thread to stop; fixing lock ordering and critical section design is the sustainable solution.

## 15. Practical Monitoring Workflow

An operational workflow can follow these steps:

1. Monitor thread count, BLOCKED ratio, wait times, and executor latency.
2. When anomalies appear, capture a thread dump via jcmd <pid> Thread.print -l.
3. Call ThreadMXBean.findDeadlockedThreads() if you need to confirm monitor/ownable synchronizer cycles in the JVM.
4. Retrieve ThreadInfo, lock owners, and stack traces for the involved threads.
5. If there is no cycle yet contention is high, record JFR to inspect monitor enter/wait and thread parks over time.
6. Cross-check stack traces against lock ordering and code paths to find the cause.
7. After fixing, re-run the contending workload and verify no cycles or above-threshold contention remain.

Record timestamp, PID, JVM version, thread ID/name, state, lock owner, stack trace, and the collection tool used. Redact sensitive data that may appear in arguments, thread names, or stack/log context before sharing reports.

## 16. Common Mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Treating every BLOCKED thread as deadlocked | It may just be short-term contention | Check the owner → waiter cycle |
| Treating every WAITING thread as deadlocked | Thread may be waiting on a notification or valid task | Read stack traces and lock owners |
| Calling only findMonitorDeadlockedThreads() when using ReentrantLock | This method only inspects object monitors | Use findDeadlockedThreads() when synchronizer usage is supported |
| Treating null as absence of all deadlock types | The API does not see dependencies outside monitors/ownable synchronizers | Combine thread dumps, JFR, executor, and resource diagnostics |
| Ignoring support flags | The JVM/provider may lack full support | Check isObjectMonitorUsageSupported() and isSynchronizerUsageSupported() |
| Looking only at the lock class name | Multiple instances share the same class name | Inspect lock identity, owner, and stack frames |
| Taking a snapshot and assuming state does not change | Threads may have progressed or terminated | Record timestamps and take additional dumps to cross-check |
| Enabling contention monitoring without measuring overhead | May impact workload | Evaluate and enable as needed |
| Using JFR as the sole deadlock confirmation | JFR shows contention events, not lock cycle graphs | Combine with ThreadMXBean/thread dumps |
| Waiting indefinitely on locks in business code | Can hang requests or workers | Use timeouts/cancellation where appropriate |
| Trying to stop threads to release locks | Can corrupt invariants and data | Fix lock ordering, critical sections, and lifecycle |

## 17. Self-Check Exercises

### Exercise 1: BLOCKED

Is a thread in the BLOCKED state definitely deadlocked?

**Answer:** No. It is waiting on an intrinsic monitor; you must identify the owner and check whether a lock-waiting cycle exists.

### Exercise 2: WAITING with ReentrantLock

Why might a thread waiting on a ReentrantLock not be in the BLOCKED state?

**Answer:** The lock mechanism may park the thread via LockSupport, putting the thread into WAITING or TIMED_WAITING.

### Exercise 3: Two Detection APIs

How does findMonitorDeadlockedThreads() differ from findDeadlockedThreads()?

**Answer:** The first detects intrinsic monitor cycles; the second also includes ownable synchronizers if supported by the JVM.

### Exercise 4: ReentrantLock

An application uses ReentrantLock and needs cycle detection. Which API should be preferred?

**Answer:** findDeadlockedThreads(), after verifying monitor and synchronizer usage are supported.

### Exercise 5: Null Result

findDeadlockedThreads() returns null. Can you conclude there is no dependency deadlock between a Future and a CountDownLatch?

**Answer:** No. Those dependencies fall outside the monitor/ownable-synchronizer cycles detected by the API.

### Exercise 6: ThreadInfo

Which fields help find the thread owning the lock that another thread is waiting on?

**Answer:** getLockOwnerId() and getLockOwnerName(), combined with getLockInfo() and stack traces.

### Exercise 7: JFR

In what situation is the jdk.ThreadPark event useful?

**Answer:** Observing thread parking, common in java.util.concurrent synchronization and waiting mechanisms; further cross-checking is needed to conclude the cause.

### Exercise 8: Remediation

A deadlock originates from two pieces of code acquiring two locks in opposite order. What is the sustainable fix?

**Answer:** Establish a consistent lock acquisition order across all code paths, reduce lock hold time, and add appropriate timeouts/cancellation.

## 18. Reference Documentation

- [Java SE 25 API — ThreadMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html): deadlock detection, thread states, contention monitoring, and thread dumps.
- [Java SE 25 API — ThreadInfo](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadInfo.html): lock owners, stack traces, held monitors and synchronizers.
- [Java SE 25 API — ManagementFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ManagementFactory.html): retrieving platform MXBeans.
- [Java SE 25 API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): locking, timed tryLock, and interruptible acquisition.
- [Java SE 25 API — LockSupport](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): park/unpark and synchronization support primitives.
- [Java launcher tools — jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): sending diagnostic commands to a running JVM.
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-api-programmers-guide.pdf): recording and analyzing runtime events.

**Key takeaway:** BLOCKED/WAITING are waiting states, insufficient on their own to conclude a deadlock. Use findMonitorDeadlockedThreads() for intrinsic monitor cycles and findDeadlockedThreads() to include ownable synchronizers when supported by the JVM. Read ThreadInfo, lock owners, and stack traces to trace cycles; combine jcmd/JFR for contention and dependencies outside the detection API's scope.
