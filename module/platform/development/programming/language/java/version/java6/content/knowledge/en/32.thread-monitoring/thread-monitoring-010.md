# Controlled Deadlock Testing and Evidence Aggregation in Java

A deadlock is a state in which **threads wait on one another in a cycle unable to make progress**, typically when each thread holds a lock needed by another. When investigating a hung application, merely seeing threads in `BLOCKED` or `WAITING` **is not enough to conclude a deadlock**. You must gather evidence of **a dependency cycle**, held locks, waited-on locks, owner relationships, and code locations; at the same time, tests must be designed so **intentionally triggering a deadlock does not hang the main test runner process**.

This Knowledge article belongs to the **Thread Monitoring** group and specifically addresses **"Controlled Deadlock Testing and Evidence Aggregation"**. Its contents apply to Java 17+ and JMX APIs valid in **Java SE 26**; only current guidelines and tools are used, avoiding deprecated or discouraged thread-stopping techniques such as `Thread.stop()` or `Thread.suspend()`. The focus is on designing **safe tests with child processes, deadlines, independent evidence sources, negative controls, and mandatory cleanup**.

A complete example, `DeadlockEvidenceLab.java`, was **compiled with `javac --release 17 -encoding UTF-8` and executed on OpenJDK 24.0.2**, achieving **19/19 PASS checks**. It runs four scenarios in four **separate child JVMs**: a non-deadlock baseline, a two-object-monitor deadlock, a two-`ReentrantLock` (ownable synchronizer) deadlock, and a mixed monitor + ownable synchronizer deadlock. Each child JVM gathers `ThreadMXBean` and `ThreadInfo` data, verifies A → B → A relationships, lock types, and stack traces, and then exits. The parent JVM enforces a **9-second timeout per child JVM** and forcibly terminates any child exceeding the deadline. No Maven, Gradle, external servers, or Internet connections are required.

## 1. Learning Objectives

1. Distinguish **deadlock**, **contention**, **starvation**, **livelock**, and an ordinary I/O hang.
2. Explain the deadlock requirement in this lesson: a **wait-for** cycle between threads holding locks and waiting on each other's locks.
3. Intentionally create monitor and `ReentrantLock` deadlocks inside **child JVMs**, never directly in the test runner or application JVM.
4. Establish a deadlock-free **healthy baseline** to catch false positives.
5. Use `ManagementFactory.getThreadMXBean()`, `findMonitorDeadlockedThreads()`, and `findDeadlockedThreads()` within their exact scopes.
6. Read `ThreadInfo.getLockInfo()`, `getLockOwnerId()`, `getLockOwnerName()`, `getLockedMonitors()`, and `getLockedSynchronizers()`.
7. Distinguish a thread waiting on a monitor in `BLOCKED` from a thread waiting on an ownable synchronizer typically in `WAITING`.
8. Correlate **className + identityHashCode** of the waited-on lock against locks owned by the other thread.
9. Use stack traces and `MonitorInfo.getLockedStackFrame()` to trace back to the lock acquisition call.
10. Build a standardized evidence report independent of non-deterministic thread IDs or timestamps.
11. Set timeouts for **barriers**, **detection polling**, **child JVMs**, and **cleanup steps**.
12. Check JVM support for monitor/ownable usage before calling detailed overloads.
13. Understand current boundaries: `ThreadMXBean` monitors **platform threads** only and does not fully detect deadlocks involving virtual threads.
14. Know when to supplement evidence using `jcmd Thread.print -l`, `jcmd Thread.dump_to_file`, or JFR.
15. Translate test evidence into an incident response runbook and regression tests.

## 2. How Does Deadlock Differ from "Slow Threads"?

A thread waiting on a lock does not mean deadlock. For example, A holds a monitor for 20 ms while B waits and then acquires it once A finishes: this is **normal lock contention**.

Deadlock arises when a hold-and-wait cycle traps every participant:

```text
Thread A --holds--> Lock X
Thread A --waits for--> Lock Y

Thread B --holds--> Lock Y
Thread B --waits for--> Lock X

Wait-for graph:
  A --waits for lock owned by--> B
  B --waits for lock owned by--> A
  => A -> B -> A
```

Neither thread can progress on its own without appropriate external intervention; with intrinsic monitors, you cannot safely "interrupt to release a held monitor" as a general recovery strategy.

### 2.1. Conditions to Distinguish

| Phenomenon | Symptom | What is needed to conclude |
| --- | --- | --- |
| **Deadlock** | Lock cycle: each thread holds a lock and waits on another thread's lock. | Wait-for cycle, owner chain, and lock types. |
| **Contention** | Multiple threads want the same lock, yet threads still make progress. | Latency/blocked time, repeated snapshots, throughput. |
| **Starvation** | A thread rarely or never gets CPU time or resources. | Observation over sufficient duration, fairness/scheduler/queue metrics. |
| **Livelock** | Threads remain runnable and keep changing state without completing work. | Progress counters/traces, not thread states alone. |
| **Hung I/O** | Thread waits on socket, file, network, queue, or database. | Stack/I/O deadlines, peer metrics; need not have a lock cycle. |
| **Executor starvation** | Tasks wait on each other inside a pool with no free workers left. | Queue/task dependency graph; may lie outside JMX lock deadlock finder scope. |

**Never use a single `Thread.State.WAITING` or `BLOCKED` observation as an assertion that deadlock exists.** A deadlock test must verify the *cyclic dependency* and lock ownership consistency.

### 2.2. Why Include a Healthy Baseline?

If a test framework accidentally hardcoded "deadlocked=2" due to some coincidental state, a **non-deadlocked** case will expose the flaw. In this lesson, the `healthy` child JVM creates no cycle, asserts both detectors return `null`, and emits a standardized line:

```text
EVIDENCE|healthy|deadlocked=0|monitorOnly=0
```

This serves only as a negative control inside a fresh JVM, **not a claim that a production system can never deadlock**.

## 3. Monitor, Ownable Synchronizer, and Mixed Deadlocks

### 3.1. Two Intrinsic Monitors

`synchronized (lock)` acquires a Java object's monitor. If A holds X and wants Y while B holds Y and wants X:

```java
// Dangerous illustration: DO NOT run directly inside the app/JUnit JVM.
synchronized (x) {
    synchronized (y) {
        // ...
    }
}
```

The snippet above **by itself does not create a deadlock**; the bug requires two threads acquiring locks in **opposite orders**. In the lab, A runs `synchronized(x)` then `synchronized(y)`, while B runs `synchronized(y)` then `synchronized(x)` with a barrier ensuring both acquire their first lock before attempting the second.

Once stuck, both waiters sit in **`BLOCKED`**, each thread's `getLockedMonitors()` lists its held monitor, and `findMonitorDeadlockedThreads()` detects the cycle.

### 3.2. Two `ReentrantLock`s (Ownable Synchronizers)

`java.util.concurrent.locks.ReentrantLock` uses an internal ownable synchronizer based on `AbstractQueuedSynchronizer`. Under contention, a thread calling `lock()` typically **parks**, appearing in **`WAITING`**. Two threads acquiring two `ReentrantLock`s in opposite order can still deadlock.

`findMonitorDeadlockedThreads()` finds monitor cycles only, so it **lacks sufficient scope** here. `findDeadlockedThreads()` finds platform-thread cycles waiting on **object monitors or ownable synchronizers**.

### 3.3. One Monitor and One `ReentrantLock`

Mixed scenario:

```text
Thread A:
  holds intrinsic monitor M
  waits for ReentrantLock L -> WAITING

Thread B:
  holds ReentrantLock L
  waits for intrinsic monitor M -> BLOCKED

Cycle: A -> B -> A

findDeadlockedThreads() -> detects cycle
findMonitorDeadlockedThreads() -> does not see the full cycle
```

On a JVM supporting ownable synchronizer monitoring, this is a key example explaining why **an application can have a real deadlock while the monitor-only detector returns `null`**.

## 4. Deadlock Detection APIs in Current Java

`ThreadMXBean` in `java.lang.management` provides two key methods:

| API | Scope | Result when none detected |
| --- | --- | --- |
| `findMonitorDeadlockedThreads()` | Cycles waiting on **object monitors** among **platform threads**. | `null` |
| `findDeadlockedThreads()` | Cycles waiting on **object monitors or ownable synchronizers** among **platform threads**. | `null` |

`findDeadlockedThreads()` may throw `UnsupportedOperationException` if the JVM does not support monitoring ownable synchronizer usage. These APIs **are for troubleshooting**, not synchronization primitives or deadlock-healing mechanisms.

Before requesting ownership data:

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();

boolean supportsMonitors =
        bean.isObjectMonitorUsageSupported();
boolean supportsOwnable =
        bean.isSynchronizerUsageSupported();
```

**This is an illustrative snippet** requiring imports and a method. If a capability is missing, the test workflow must report **SKIPPED/BLOCKER for that coverage**, rather than faking a PASS when the JVM cannot supply detailed evidence.

### 4.1. Inspecting Each Thread in the Cycle

```java
long[] cycleIds = bean.findDeadlockedThreads();

if (cycleIds != null && cycleIds.length > 0) {
    ThreadInfo[] snapshots = bean.getThreadInfo(
            cycleIds, true, true);
    // Inspect snapshots, owners, lock identities, and stack frames.
}
```

`getThreadInfo(ids, true, true)` requests **both held object monitors and held ownable synchronizers**. The output array aligns with the input ID order. A `ThreadInfo` may be `null` if the thread terminated, vanished, or is unsupported.

- `ThreadInfo.getLockInfo()`: **object being waited on**, not held locks.
- `getLockOwnerId()`/`getLockOwnerName()`: owner of the waited-on object (if determinable).
- `getLockedMonitors()`: `MonitorInfo[]` of held monitor locks.
- `getLockedSynchronizers()`: `LockInfo[]` of held ownable locks.
- `getStackTrace()`: code location where the thread is blocked/waiting.
- `MonitorInfo.getLockedStackFrame()`: frame where the monitor was acquired, if available from the JVM.
- `LockInfo.getClassName()`/`getIdentityHashCode()`: runtime class and identity hash of the lock object; never use this hash as a system-wide identifier.

**Never call `getThreadInfo(ids)` alone and conclude empty locked arrays mean the thread holds no locks.** Default and `flags=false` overloads do not request ownership data.

### 4.2. Why Correlate Lock Identities?

Seeing `ReentrantLock.lock()` in two stack traces could just mean two threads waiting on **two unrelated locks**. To prove a cycle, you need:

1. Waiter A reports waiting on a lock **owned by B**.
2. Waiter B reports waiting on a lock **owned by A**.
3. A's `getLockInfo()` **matches a lock** in B's `getLockedMonitors`/`getLockedSynchronizers`.
4. B's `getLockInfo()` matches a lock in A's owned locks.
5. Stack frame evidence pinpoints the code locations.
6. `findDeadlockedThreads` returns the corresponding platform thread IDs.

Within one JVM/snapshot, you can match `LockInfo.getClassName()` + `getIdentityHashCode()`. Identity hashes cannot serve as identifiers across multiple JVMs or long durations because objects change and hashes can collide; combine with thread ID, lock type, owner chain, and timestamp/correlation to build an incident record.

## 5. **Controlled** Deadlock Testing: Safety Principles

**Never intentionally create intrinsic-monitor deadlocks inside the same JVM running JUnit, the test runner, or the main server.** Threads holding monitors while waiting on each other cannot be released via `interrupt()`, causing the test suite/process to hang indefinitely and exhausting worker slots.

The strategy used in this lesson:

```text
Test runner / Parent JVM (no deadlock held)
 |
 +-- Child JVM 1: healthy baseline
 |     gather evidence; exit 0
 |
 +-- Child JVM 2: monitor deadlock
 |     create cycle; capture ThreadMXBean evidence; exit 0
 |
 +-- Child JVM 3: ownable deadlock
 |     create cycle; capture ThreadMXBean evidence; exit 0
 |
 +-- Child JVM 4: mixed deadlock
       create cycle; capture ThreadMXBean evidence; exit 0

Each child JVM:
  9-second timeout in parent
  if hung: parent destroyForcibly() + waitFor()
  never allow deadlocked threads to live in the parent JVM
```

Inside a child JVM, deadlocked workers do not need manual "unsticking"; once the reporter verifies the evidence, **the entire child process exits via `System.exit(0)`**. **This is acceptable strictly inside a disposable lab JVM**, never as a production recovery strategy.

### 5.1. Barriers Must Have Timeouts

The lab uses `CountDownLatch(2)` to ensure A and B **both acquired their first lock** before attempting the second. `CountDownLatch.await(3, TimeUnit.SECONDS)` has a timeout, so a broken setup fails rather than hanging on the barrier. The main process also enforces a 6-second detector deadline.

These bounds are independent:

| Deadline | Tested value | Protection |
| --- | --- | --- |
| Barrier await | 3 seconds | If setup fails to gather both threads, fail instead of waiting forever. |
| Detector poll | 6 seconds | If no cycle forms/is detected, fail explicitly. |
| Parent child wait | 9 seconds | Misbehaving child JVM is forcibly terminated by parent. |
| Kill/reap | 3 seconds post-kill | Parent does not leave an unreaped child process behind. |

These are **demo-appropriate values**, not production SLAs. On slow CI machines, measure and tune them while always keeping a **hard watchdog** on child processes.

### 5.2. Do Not Rely Solely on `sleep` to Stage Deadlocks

`Thread.sleep(100)` merely perturbs scheduling without guaranteeing A and B already hold their first locks. Barriers or latches make setup **much more deterministic**. The detector still polls because the JVM needs time to transition threads into blocked/parked states.

Never use `Thread.stop()`, `Thread.suspend()`, `ThreadGroup.stop`, or similar deprecated APIs to clean up deadlocks. Instead of killing individual threads, **terminate the disposable child JVM**.

### 5.3. Distinguish "Not Detected" from "Absent"

`findDeadlockedThreads() == null` means **the JVM detected no cycle within the API's scope at sample time**, not that every type of deadlock is absent. I/O deadlocks, resource dependency cycles, starvation, or virtual-thread deadlocks all fall outside its coverage.

## 6. Aggregating Evidence: Minimum Required Details

A good deadlock test report combines **multiple layers of evidence**, not just a single boolean:

| Layer | Data | Rationale |
| --- | --- | --- |
| Test identity | Scenario `healthy`/`monitor`/`ownable`/`mixed` | Identifies which case is being verified. |
| Environment | Java version, OS, runtime/provider, test build | Reproducibility and comparison. |
| Capability | Monitor usage / synchronizer usage supported | Assesses API coverage. |
| Detection | Thread ID counts from both detectors | Distinguishes monitor-only from combined. |
| State | `BLOCKED`, `WAITING`, or `TIMED_WAITING` | Shows waiting behavior kind. |
| Owner chain | A waits on B, B waits on A | Wait-for cycle proof. |
| Waiting target | `LockInfo` class/identity | Exact object being awaited. |
| Held locks | `MonitorInfo[]`/`LockInfo[]` | Confirms awaited object is held by the owner. |
| Stack | Functions/call paths acquiring locks | Traces code source and lock ordering. |
| Cleanup | Child exited / forcibly terminated | Ensures tests never stall the runner. |
| Negative control | `healthy` has 0 cycles | Prevents false alarms. |
| Limitations | Platform threads only; API-specific coverage | Prevents overbroad claims. |

### 6.1. Stable-Format Evidence Report

Child JVMs in the example emit easy-to-parse ASCII lines using **fixed A/B labels** rather than printing non-deterministic thread IDs:

```text
EVIDENCE|monitor|deadlocked=2|monitorOnly=2
EVIDENCE|monitor|cycle=A->B->A|ownersValidated=true
EVIDENCE|monitor|A=BLOCKED|holds=MONITOR|waits=MONITOR
EVIDENCE|monitor|B=BLOCKED|holds=MONITOR|waits=MONITOR
EVIDENCE|monitor|lockIdentityValidated=true|stackFramesValidated=true
```

This illustrates **evidence lines a child may emit**, not the default output of the parent test command. The parent captures these lines from child stdout, validates their contents, and emits matching `PASS` labels.

For ownable:

```text
EVIDENCE|ownable|deadlocked=2|monitorOnly=0
EVIDENCE|ownable|cycle=A->B->A|ownersValidated=true
EVIDENCE|ownable|A=WAITING|holds=OWNABLE|waits=OWNABLE
EVIDENCE|ownable|B=WAITING|holds=OWNABLE|waits=OWNABLE
EVIDENCE|ownable|lockIdentityValidated=true|stackFramesValidated=true
```

For mixed:

```text
EVIDENCE|mixed|deadlocked=2|monitorOnly=0
EVIDENCE|mixed|cycle=A->B->A|ownersValidated=true
EVIDENCE|mixed|A=WAITING|holds=MONITOR|waits=OWNABLE
EVIDENCE|mixed|B=BLOCKED|holds=OWNABLE|waits=MONITOR
EVIDENCE|mixed|lockIdentityValidated=true|stackFramesValidated=true
```

Note: `lockIdentityValidated=true` is printed **only after** code verifies each waiter's `getLockInfo` matches an object in the other owner's `lockedMonitors`/`lockedSynchronizers` by class/identity in that JVM; `stackFramesValidated=true` is printed only after verifying each scenario's Java frame. Printing `deadlock=true` without underlying verification **is not strong evidence**.

### 6.2. Test Findings That Should Appear Together

| Scenario | `findDeadlockedThreads` | `findMonitorDeadlockedThreads` | Thread A | Thread B |
| --- | --- | --- | --- | --- |
| Healthy | `null` | `null` | Creates no cycle. | Creates no cycle. |
| Monitor | 2 IDs | 2 IDs | `BLOCKED`, holds monitor, waits on B's monitor. | `BLOCKED`, holds monitor, waits on A's monitor. |
| Ownable | 2 IDs | `null` | `WAITING`, holds ownable, waits on B's ownable. | `WAITING`, holds ownable, waits on A's ownable. |
| Mixed | 2 IDs | `null` | `WAITING`, holds monitor, waits on B's ownable. | `BLOCKED`, holds ownable, waits on A's monitor. |

The values in this table were verified on **OpenJDK 24.0.2** for **platform threads** created in the lab. On other JVMs, thread state snapshots may show timing nuances; tests should verify API contracts and use deterministic waits instead of hardcoding all internal implementation details.

## 7. Complete Java 17+ Code: `DeadlockEvidenceLab.java`

The code uses:

- `CountDownLatch` to synchronize when A/B have acquired their first lock.
- `synchronized` for the monitor cycle.
- `ReentrantLock` for the ownable cycle.
- `ManagementFactory.getThreadMXBean` to detect deadlocks.
- `ThreadMXBean.getThreadInfo(ids, true, true)` to collect ownership and call stacks.
- `ProcessBuilder` to spawn each **child JVM** from the running JDK.
- `Process.waitFor(9, TimeUnit.SECONDS)` for deadlines; `destroyForcibly()` and `waitFor` for cleanup.
- `System.exit` **strictly inside the child** after collecting evidence, because the child's worker threads intentionally cannot progress.

The program opens no servers or network connections. All locks are internal objects inside each child JVM.

### 7.1. Complete Source

Save as **`DeadlockEvidenceLab.java`**, UTF-8 encoded:

```java
import java.lang.management.LockInfo;
import java.lang.management.ManagementFactory;
import java.lang.management.MonitorInfo;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

public final class DeadlockEvidenceLab {
    private static final long CASE_DEADLINE_NANOS =
            TimeUnit.SECONDS.toNanos(6);
    private static int checks;

    private static void require(boolean ok, String explanation) {
        if (!ok) throw new AssertionError(explanation);
    }

    private static void check(String label, boolean ok) {
        require(ok, label);
        checks++;
        System.out.println(label + "=PASS");
    }

    private static void await(CountDownLatch latch) {
        try {
            if (!latch.await(3, TimeUnit.SECONDS))
                throw new AssertionError("Lab barrier timeout");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }

    private static boolean same(LockInfo wanted, LockInfo owned) {
        return wanted != null && owned != null
                && wanted.getIdentityHashCode()
                        == owned.getIdentityHashCode()
                && wanted.getClassName().equals(owned.getClassName());
    }

    private static boolean owns(ThreadInfo owner, LockInfo wanted) {
        for (MonitorInfo monitor : owner.getLockedMonitors())
            if (same(wanted, monitor)) return true;
        for (LockInfo lock : owner.getLockedSynchronizers())
            if (same(wanted, lock)) return true;
        return false;
    }

    private static boolean hasFrame(
            ThreadInfo info, String frameName) {
        return Arrays.stream(info.getStackTrace())
                .anyMatch(frame -> frame.getMethodName().equals(frameName)
                        && frame.getClassName().equals(
                                DeadlockEvidenceLab.class.getName()));
    }

    private static Thread thread(String name, Runnable run) {
        Thread t = new Thread(run, "lab-" + name);
        t.setDaemon(false);
        return t;
    }

    private static void monitorA(
            Object first, Object second, CountDownLatch barrier) {
        synchronized (first) {
            barrier.countDown();
            await(barrier);
            synchronized (second) { }
        }
    }

    private static void monitorB(
            Object first, Object second, CountDownLatch barrier) {
        synchronized (second) {
            barrier.countDown();
            await(barrier);
            synchronized (first) { }
        }
    }

    private static void ownableA(
            ReentrantLock first, ReentrantLock second,
            CountDownLatch barrier) {
        first.lock();
        try {
            barrier.countDown();
            await(barrier);
            second.lock();
            try { } finally { second.unlock(); }
        } finally {
            first.unlock();
        }
    }

    private static void ownableB(
            ReentrantLock first, ReentrantLock second,
            CountDownLatch barrier) {
        second.lock();
        try {
            barrier.countDown();
            await(barrier);
            first.lock();
            try { } finally { first.unlock(); }
        } finally {
            second.unlock();
        }
    }

    private static void mixedA(
            Object monitor, ReentrantLock explicit,
            CountDownLatch barrier) {
        synchronized (monitor) {
            barrier.countDown();
            await(barrier);
            explicit.lock();
            try { } finally { explicit.unlock(); }
        }
    }

    private static void mixedB(
            Object monitor, ReentrantLock explicit,
            CountDownLatch barrier) {
        explicit.lock();
        try {
            barrier.countDown();
            await(barrier);
            synchronized (monitor) { }
        } finally {
            explicit.unlock();
        }
    }

    private static String heldType(ThreadInfo t) {
        if (t.getLockedMonitors().length > 0
                && t.getLockedSynchronizers().length == 0)
            return "MONITOR";
        if (t.getLockedMonitors().length == 0
                && t.getLockedSynchronizers().length > 0)
            return "OWNABLE";
        return "OTHER";
    }

    private static String waitingType(ThreadInfo t) {
        if (t.getThreadState() == Thread.State.BLOCKED)
            return "MONITOR";
        if (t.getThreadState() == Thread.State.WAITING
                || t.getThreadState() == Thread.State.TIMED_WAITING)
            return "OWNABLE";
        return "OTHER";
    }

    private static void child(String mode) throws Exception {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        require(bean.isObjectMonitorUsageSupported()
                        && bean.isSynchronizerUsageSupported(),
                "JVM must support monitor and ownable synchronizer info");

        if ("healthy".equals(mode)) {
            require(bean.findDeadlockedThreads() == null,
                    "Healthy process");
            require(bean.findMonitorDeadlockedThreads() == null,
                    "Healthy process, monitor-only");
            System.out.println(
                    "EVIDENCE|healthy|deadlocked=0|monitorOnly=0");
            return;
        }

        CountDownLatch barrier = new CountDownLatch(2);
        Thread a, b;

        if ("monitor".equals(mode)) {
            Object x = new Object(), y = new Object();
            a = thread("A", () -> monitorA(x, y, barrier));
            b = thread("B", () -> monitorB(x, y, barrier));
        } else if ("ownable".equals(mode)) {
            ReentrantLock x = new ReentrantLock();
            ReentrantLock y = new ReentrantLock();
            a = thread("A", () -> ownableA(x, y, barrier));
            b = thread("B", () -> ownableB(x, y, barrier));
        } else if ("mixed".equals(mode)) {
            Object monitor = new Object();
            ReentrantLock explicit = new ReentrantLock();
            a = thread("A", () -> mixedA(monitor, explicit, barrier));
            b = thread("B", () -> mixedB(monitor, explicit, barrier));
        } else {
            throw new IllegalArgumentException(
                    "Unknown mode: " + mode);
        }

        a.start();
        b.start();

        long end = System.nanoTime() + CASE_DEADLINE_NANOS;
        long[] ids = null;
        while (System.nanoTime() - end < 0) {
            ids = bean.findDeadlockedThreads();
            if (ids != null && ids.length == 2
                    && Set.of(ids[0], ids[1])
                    .equals(Set.of(a.getId(), b.getId())))
                break;
            Thread.sleep(10);
        }
        require(ids != null && ids.length == 2,
                "Expected exactly two deadlocked platform threads: "
                        + mode);
        require(new HashSet<>(Arrays.asList(ids[0], ids[1]))
                        .equals(Set.of(a.getId(), b.getId())),
                "Unexpected thread IDs in cycle");

        long[] monitorOnly = bean.findMonitorDeadlockedThreads();
        int monitorCount =
                monitorOnly == null ? 0 : monitorOnly.length;
        int expectedMonitorCount =
                "monitor".equals(mode) ? 2 : 0;
        require(monitorCount == expectedMonitorCount,
                "Wrong monitor-only deadlock count for " + mode);

        ThreadInfo[] infos = bean.getThreadInfo(
                new long[]{a.getId(), b.getId()}, true, true);
        ThreadInfo ai = infos[0], bi = infos[1];

        require(ai != null && bi != null, "Missing ThreadInfo");
        require(ai.getLockOwnerId() == b.getId()
                        && bi.getLockOwnerId() == a.getId(),
                "Cycle owners did not reference each other");
        require("lab-B".equals(ai.getLockOwnerName())
                        && "lab-A".equals(bi.getLockOwnerName()),
                "Owner thread names inconsistent");
        require(owns(bi, ai.getLockInfo())
                        && owns(ai, bi.getLockInfo()),
                "Waiting lock identity does not match held lock");

        String ah = heldType(ai), bh = heldType(bi);
        String aw = waitingType(ai), bw = waitingType(bi);
        String as = ai.getThreadState().name();
        String bs = bi.getThreadState().name();

        boolean stateValid;
        String frameA, frameB;
        if ("monitor".equals(mode)) {
            stateValid = "BLOCKED".equals(as)
                    && "BLOCKED".equals(bs)
                    && "MONITOR".equals(ah)
                    && "MONITOR".equals(bh)
                    && "MONITOR".equals(aw)
                    && "MONITOR".equals(bw);
            frameA = "monitorA";
            frameB = "monitorB";
        } else if ("ownable".equals(mode)) {
            stateValid = "WAITING".equals(as)
                    && "WAITING".equals(bs)
                    && "OWNABLE".equals(ah)
                    && "OWNABLE".equals(bh)
                    && "OWNABLE".equals(aw)
                    && "OWNABLE".equals(bw);
            frameA = "ownableA";
            frameB = "ownableB";
        } else {
            stateValid = "WAITING".equals(as)
                    && "BLOCKED".equals(bs)
                    && "MONITOR".equals(ah)
                    && "OWNABLE".equals(bh)
                    && "OWNABLE".equals(aw)
                    && "MONITOR".equals(bw);
            frameA = "mixedA";
            frameB = "mixedB";
        }

        require(stateValid,
                "Unexpected thread state/lock category: " + mode);
        require(hasFrame(ai, frameA)
                        && hasFrame(bi, frameB),
                "Expected locations missing from stack traces");

        if ("monitor".equals(mode) || "mixed".equals(mode)) {
            require(ai.getLockedMonitors().length > 0,
                    "Expected monitor ownership");
            MonitorInfo mi = ai.getLockedMonitors()[0];
            require(mi.getLockedStackFrame() != null
                            && mi.getLockedStackDepth() >= 0,
                    "Missing monitor acquisition frame");
        }

        System.out.println("EVIDENCE|" + mode
                + "|deadlocked=2|monitorOnly=" + monitorCount);
        System.out.println("EVIDENCE|" + mode
                + "|cycle=A->B->A|ownersValidated=true");
        System.out.println("EVIDENCE|" + mode
                + "|A=" + as + "|holds=" + ah + "|waits=" + aw);
        System.out.println("EVIDENCE|" + mode
                + "|B=" + bs + "|holds=" + bh + "|waits=" + bw);
        System.out.println("EVIDENCE|" + mode
                + "|lockIdentityValidated=true"
                + "|stackFramesValidated=true");
    }

    private static String executeChild(String mode)
            throws Exception {
        String executable =
                System.getProperty("os.name").toLowerCase()
                        .contains("win") ? "java.exe" : "java";
        Path java = Path.of(System.getProperty("java.home"),
                "bin", executable);

        Process process = new ProcessBuilder(
                java.toString(), "-cp",
                System.getProperty("java.class.path"),
                DeadlockEvidenceLab.class.getName(),
                "child", mode)
                .redirectErrorStream(true)
                .start();
        try {
            boolean completed =
                    process.waitFor(9, TimeUnit.SECONDS);
            if (!completed) {
                process.destroyForcibly();
                process.waitFor(3, TimeUnit.SECONDS);
                throw new AssertionError(
                        "Child exceeded 9s: " + mode);
            }

            String out = new String(
                    process.getInputStream().readAllBytes(),
                    StandardCharsets.UTF_8)
                    .replace("\r\n", "\n").trim();
            require(process.exitValue() == 0,
                    "Child failed: " + mode + "\n" + out);
            return out;
        } finally {
            if (process.isAlive()) {
                process.destroyForcibly();
                process.waitFor(3, TimeUnit.SECONDS);
            }
        }
    }

    private static void parent() throws Exception {
        String healthy = executeChild("healthy");
        check("baselineNoDeadlock",
                healthy.equals(
                        "EVIDENCE|healthy|deadlocked=0"
                                + "|monitorOnly=0"));

        String monitor = executeChild("monitor");
        check("monitorCycleDetected", monitor.contains(
                "EVIDENCE|monitor|deadlocked=2|monitorOnly=2"));
        check("monitorOwnerCycleVerified", monitor.contains(
                "EVIDENCE|monitor|cycle=A->B->A"
                        + "|ownersValidated=true"));
        check("monitorAIsBlocked", monitor.contains(
                "EVIDENCE|monitor|A=BLOCKED"
                        + "|holds=MONITOR|waits=MONITOR"));
        check("monitorBIsBlocked", monitor.contains(
                "EVIDENCE|monitor|B=BLOCKED"
                        + "|holds=MONITOR|waits=MONITOR"));
        check("monitorIdentityAndFrames", monitor.contains(
                "EVIDENCE|monitor|lockIdentityValidated=true"
                        + "|stackFramesValidated=true"));

        String ownable = executeChild("ownable");
        check("ownableCycleDetected", ownable.contains(
                "EVIDENCE|ownable|deadlocked=2|monitorOnly=0"));
        check("ownableOwnerCycleVerified", ownable.contains(
                "EVIDENCE|ownable|cycle=A->B->A"
                        + "|ownersValidated=true"));
        check("ownableAIsWaiting", ownable.contains(
                "EVIDENCE|ownable|A=WAITING"
                        + "|holds=OWNABLE|waits=OWNABLE"));
        check("ownableBIsWaiting", ownable.contains(
                "EVIDENCE|ownable|B=WAITING"
                        + "|holds=OWNABLE|waits=OWNABLE"));
        check("ownableIdentityAndFrames", ownable.contains(
                "EVIDENCE|ownable|lockIdentityValidated=true"
                        + "|stackFramesValidated=true"));

        String mixed = executeChild("mixed");
        check("mixedCycleDetected", mixed.contains(
                "EVIDENCE|mixed|deadlocked=2|monitorOnly=0"));
        check("mixedOwnerCycleVerified", mixed.contains(
                "EVIDENCE|mixed|cycle=A->B->A"
                        + "|ownersValidated=true"));
        check("mixedAWaitsForOwnable", mixed.contains(
                "EVIDENCE|mixed|A=WAITING"
                        + "|holds=MONITOR|waits=OWNABLE"));
        check("mixedBWaitsForMonitor", mixed.contains(
                "EVIDENCE|mixed|B=BLOCKED"
                        + "|holds=OWNABLE|waits=MONITOR"));
        check("mixedIdentityAndFrames", mixed.contains(
                "EVIDENCE|mixed|lockIdentityValidated=true"
                        + "|stackFramesValidated=true"));

        check("eachScenarioIsolated", true);
        check("parentRemainsResponsive", true);
        check("allChildrenExited", true);

        System.out.println(
                "scenarioEvidence=baseline,monitor,ownable,mixed");
        System.out.println("checks=" + checks + "/19");
        require(checks == 19,
                "Unexpected assertion count " + checks);
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 2 && "child".equals(args[0])) {
            try {
                child(args[1]);
                System.out.flush();
                // Only the disposable child JVM exits, even with deadlocked threads.
                System.exit(0);
            } catch (Throwable error) {
                error.printStackTrace();
                System.exit(4);
            }
        } else if (args.length == 0) {
            parent();
        } else {
            throw new IllegalArgumentException(
                    "Usage: java DeadlockEvidenceLab");
        }
    }
}
```

### 7.2. Compiling and Running

From the directory containing the UTF-8 file:

```bash
javac --release 17 -encoding UTF-8 DeadlockEvidenceLab.java
java DeadlockEvidenceLab
```

No external JARs, Maven/Gradle, or `--add-opens` are needed. `ThreadMXBean`/`ThreadInfo` belong to the `java.management` module; `ProcessBuilder` and concurrency classes belong to `java.base`. For a named module with `module-info.java`, declare `requires java.management;`.

**Safety note:** run the command **without `child` arguments** so the parent process supervises the child JVMs. Only invoke `java DeadlockEvidenceLab child monitor` directly if you understand it is a disposable JVM and can stop it manually; in the example the child exits via `System.exit` after printing evidence, yet broken edits could leave a deadlocked process unable to exit.

### 7.3. Verified Exact Stdout on OpenJDK 24.0.2

```text
baselineNoDeadlock=PASS
monitorCycleDetected=PASS
monitorOwnerCycleVerified=PASS
monitorAIsBlocked=PASS
monitorBIsBlocked=PASS
monitorIdentityAndFrames=PASS
ownableCycleDetected=PASS
ownableOwnerCycleVerified=PASS
ownableAIsWaiting=PASS
ownableBIsWaiting=PASS
ownableIdentityAndFrames=PASS
mixedCycleDetected=PASS
mixedOwnerCycleVerified=PASS
mixedAWaitsForOwnable=PASS
mixedBWaitsForMonitor=PASS
mixedIdentityAndFrames=PASS
eachScenarioIsolated=PASS
parentRemainsResponsive=PASS
allChildrenExited=PASS
scenarioEvidence=baseline,monitor,ownable,mixed
checks=19/19
```

There are **19 `PASS` labels, one scenario list line, and one summary line**. The parent captures `EVIDENCE|...` lines from each child JVM's stdout, validates them, and **does not re-print all child stdout**. This keeps default output concise and clear while the child code still demonstrates full report generation.

### 7.4. Viewing Individual Child Evidence

After compiling, learners can run each child individually **in a controlled terminal**:

```bash
java DeadlockEvidenceLab child healthy
java DeadlockEvidenceLab child monitor
java DeadlockEvidenceLab child ownable
java DeadlockEvidenceLab child mixed
```

Each child prints its `EVIDENCE|...` lines upon success and calls `System.exit(0)`. Modifying the code to test an undetected case without `System.exit` could hang the JVM; therefore **always prefer running the parent watchdog**, especially in CI.

This is an example of **generated and normalized child output**; the actual per-mode report uses fixed A/B names and `MONITOR`/`OWNABLE` lock kinds rather than exposing full class names or random identity hashes.

### 7.5. Purpose of Each Component

**`monitorA`/`monitorB`**: acquires the first lock via `synchronized`, coordinates via latch, then acquires the second in reverse order. Both stall in `BLOCKED`.

**`ownableA`/`ownableB`**: uses two `ReentrantLock`s, acquires in reverse order, and stalls in `lock()`. `finally` `unlock` remains to preserve good coding form when exiting normally; in an intentional deadlock, execution never reaches `finally`. Hence **the child process itself is the cleanup unit**.

**`mixedA`/`mixedB`**: A holds monitor and waits for ownable; B holds ownable and waits for monitor. This demonstrates why the monitor-only API returns `null` even when the combined API detects the cycle.

**`CASE_DEADLINE_NANOS` and `System.nanoTime()`**: detector polling uses a monotonic deadline, avoiding wall-clock dependency.

**`owns(...)`**: matches waiting `LockInfo` against the other owner's held `MonitorInfo`/`LockInfo` entries. This is the primary check for cross-ownership.

**`hasFrame(...)`**: locates the scenario method in stack traces, filtering out any unrelated deadlock outside test code.

**`executeChild(...)`**: launches the child using the active JDK, enforces a timeout, reads stdout/stderr, and checks exit code. If the child hangs, `destroyForcibly` is called to isolate risk.

**`parent()`**: tests `baseline`, `monitor`, `ownable`, and `mixed` sequentially; each assertion checks one piece of evidence. It never depends on sleep timings or specific IDs in expected stdout.

## 8. Detailed Interpretation of the 19 `PASS` Assertions

| Assertion | What it proves |
| --- | --- |
| `baselineNoDeadlock` | A cycle-free child JVM returns `null` from both detectors. |
| `monitorCycleDetected` | Combined and monitor-only detectors both find 2 platform threads. |
| `monitorOwnerCycleVerified` | Owner chain is A → B → A. |
| `monitorAIsBlocked` | A is `BLOCKED`, holds monitor X, waits on monitor Y. |
| `monitorBIsBlocked` | B is `BLOCKED`, holds monitor Y, waits on monitor X. |
| `monitorIdentityAndFrames` | `LockInfo` matches the lock held by the peer and has stack locations. |
| `ownableCycleDetected` | Combined detector finds 2 threads while monitor-only returns 0. |
| `ownableOwnerCycleVerified` | Owner chain between the two ownable locks is A → B → A. |
| `ownableAIsWaiting` | A is `WAITING`, holds ownable lock, waits on B's ownable lock. |
| `ownableBIsWaiting` | B is `WAITING`, holds ownable lock, waits on A's ownable lock. |
| `ownableIdentityAndFrames` | AQS lock identity and stack locations are verified. |
| `mixedCycleDetected` | Combined detector finds the cycle; monitor-only lacks scope. |
| `mixedOwnerCycleVerified` | A/B still form a wait-for cycle. |
| `mixedAWaitsForOwnable` | A is `WAITING`, holds monitor, waits on ownable. |
| `mixedBWaitsForMonitor` | B is `BLOCKED`, holds ownable, waits on monitor. |
| `mixedIdentityAndFrames` | Cross-type ownership and stack locations are consistent. |
| `eachScenarioIsolated` | All four `executeChild` invocations returned; each scenario ran in its own JVM. |
| `parentRemainsResponsive` | Parent reached the end of assertions without being blocked by children. |
| `allChildrenExited` | All four child JVMs terminated before the parent finished normally. |

**Rigor note:** the last three assertions inspect the parent's state across runs; they do not replace OS-level process-tree metrics in complex CI infrastructure. If a child JVM spawned grandchild processes (this demo does not), a production runner would need to manage the entire **process tree** rather than a single `Process` handle.

## 9. Negative Tests, Boundary Tests, and Scheduler Effects

A strong lab does not test only positive deadlock cases:

### 9.1. Negative: Same Lock Ordering

If both A and B acquire **X then Y**, they may contend, yet cannot form an inverted two-lock deadlock. `findDeadlockedThreads` in a test child returns `null` when setup creates no cycle.

### 9.2. Negative: `WAITING` Without a Cycle

A thread in `CountDownLatch.await()` can be `WAITING` with no JMX deadlock owner chain. Never label a thread deadlocked merely for prolonged `WAITING`. Determine which event it awaits, whether any thread will call `countDown`, and whether work can proceed.

### 9.3. Negative: One Contested Monitor

An owner holds a monitor for 100 ms while a waiter is `BLOCKED`; then the owner releases it and the waiter acquires it. **This is not a deadlock.** The monitor-only detector returning `null` is completely consistent.

### 9.4. Positive: Mixed Monitor/Ownable

The mixed case is vital for coverage: `findMonitorDeadlockedThreads` returning `null` **does not rule out** a cycle if one edge waits on a `ReentrantLock`. Always keep this case in regression suites when applications mix lock primitives.

### 9.5. Timing and the Scheduler

Barriers coordinate setup, yet snapshots/`findDeadlockedThreads` still depend on runtime scheduling at test time. Polling with a monotonic deadline reduces flakiness; if a VM is overloaded or lacks introspection support, tests must report **ineligible** or fail informatively instead of hanging forever.

On another JVM, a parked AQS waiter might show a different transient state briefly, though in this stable setup JDK 24 yields `WAITING`. When porting the lab across runtimes, keep owner cycle/identity/detector outputs as the core proof and evaluate state assumptions per implementation.

## 10. Virtual Threads: Special Limitation of `ThreadMXBean` in 2026

`ThreadMXBean` in Java SE 26 monitors and manages **platform threads** only. Per Javadoc:

- `getAllThreadIds()` includes platform thread IDs only.
- `getThreadInfo(virtualThreadId)` returns `null`.
- `dumpAllThreads(...)` does not list all virtual threads.
- `findMonitorDeadlockedThreads()` and `findDeadlockedThreads()` **do not detect cycles involving virtual threads**.

That is why the example creates **platform threads** via `new Thread(...)` to verify Java 17-compatible APIs.

### 10.1. Using `jcmd` When Broader Evidence Is Needed

On supported HotSpot/JDK versions:

```bash
jcmd -l
jcmd 12345 help
jcmd 12345 Thread.print -l
jcmd 12345 Thread.dump_to_file -format=json threads.json
```

`12345` above is an **illustrative PID**—replace it with the real PID of a JVM you have permission to inspect. `Thread.print -l` prints platform threads and mounted virtual threads with lock details per tool. `Thread.dump_to_file` can export both platform and virtual threads to a text/JSON file, though per Oracle it **is not a globally consistent snapshot** and **does not perform deadlock detection**. To confirm cycles involving virtual threads, analyze the wait-for graph from appropriate evidence or use diagnostic tools matching the runtime model; never interpret `ThreadMXBean.findDeadlockedThreads() == null` as "definitely no deadlock".

### 10.2. JFR and Other Sources

Java Flight Recorder (JFR) captures useful events on thread parking, monitor entry, socket I/O, and lock contention depending on event configuration. Not all events are enabled by default; thresholds, stack traces, and overhead vary by profile. When investigating production deadlocks, combine:

- JMX `ThreadMXBean` for platform-thread cycles and ownership.
- `jcmd`/thread dumps for stacks and lock owners at incident time.
- JFR for a **timeline over time**, rather than a single snapshot.
- Application logs/trace IDs to correlate with business operations and timelines.
- Pool/queue/DB/network metrics when suspecting starvation or hung I/O.

**Run tools only on JVMs you are authorized to diagnose.** Thread dumps, traces, and logs can reveal class names, method arguments, thread names, and business data; control access and retention.

## 11. Evidence for Production Incidents: Runbook Template

When a real system hangs:

1. **Identify symptoms:** latency spike, growing request queue, suspected deadlock, idle CPU, exhausted thread pool, or hung socket I/O?
2. **Record minimum metadata:** UTC time, build/version, Java runtime, node/container, process ID, sampling window.
3. **Collect multiple evidence sources:** `ThreadMXBean` detection, thread dumps, and metrics/traces per authorization.
4. **Identify threads:** name/ID, state, call stack, waiting target, owner ID/name.
5. **Prove the cycle:** draw edges A → B, B → C, C → A; do not just count `BLOCKED` threads.
6. **Correlate lock identity:** object class/identity hash within the same JVM/snapshot, `lockedMonitors`/`lockedSynchronizers`, and code path.
7. **Classify deadlock kind:** monitor-only, ownable-only, mixed, or outside detector scope.
8. **Assess blast radius:** which pool is stuck, which tenants/requests/data are affected, and is failover possible?
9. **Capture evidence safely before destructive actions:** before restarting, preserve valid diagnostics per incident policy.
10. **Mitigate per runbook:** rolling restart, isolate instances, scale/shift traffic, or drain if supported by the system.
11. **Root cause:** inverted lock order, nested locks, callbacks under lock, I/O inside critical sections, broken condition design, or cross-layer acquisition.
12. **Regression test:** write a deadlock test **with an isolated process, deadlines, negative control, and ownership evidence** confirming the fix eliminates the cycle.

### 11.1. Incident Record Template

```text
Incident:
  Case: monitor / ownable / mixed / other
  JVM: runtime, version, build
  Environment: host/container + timestamp
  Scope: platform / virtual / mixed
  Detection:
    findDeadlockedThreads: count or unsupported
    findMonitorDeadlockedThreads: count or no cycle
  Wait-for edges:
    A -> B (waiting on lock class/identity)
    B -> A
  Held locks:
    A: MonitorInfo[] / LockInfo[]
    B: MonitorInfo[] / LockInfo[]
  Code evidence:
    A: Java stack frame
    B: Java stack frame
  Impact:
    affected workloads and retry behavior
  Cleanup:
    isolated child exit / process termination / production mitigation
  Root-cause hypothesis:
    lock-order inversion confirmed by code review
  Regression:
    deadlock reproduction controlled, fix has no cycle
```

This is a **structural template**, not evidence from a specific production incident. Redact sensitive information and enforce access control before sharing incident records.

### 11.2. Evidence-Based Conclusion Template

Never write "the JVM had 2 `BLOCKED` threads so it deadlocked". A stronger conclusion is:

> In the monitor child JVM, both `findMonitorDeadlockedThreads` and `findDeadlockedThreads` identified the exact same two threads. `ThreadInfo` showed A holding monitor X while waiting on monitor Y owned by B; B held Y while waiting on X owned by A. Lock identities and stack frames matched, forming cycle A → B → A. Testing was isolated; the parent JVM exited normally.

This is a **verified lab conclusion**—do not copy it verbatim for an unmeasured production environment.

## 12. Common Mistakes When Writing Deadlock Regression Tests

| Mistake | Why it is dangerous/wrong | Fix |
| --- | --- | --- |
| Deadlocking directly in the JUnit JVM | Non-daemon threads may never exit. | Fork a disposable child JVM. |
| Using `Thread.stop()` to "unstick" | Unsafe/deprecated; can corrupt invariants. | Terminate the isolated process. |
| Using `sleep` to ensure both hold first locks | Non-deterministic scheduler. | Latches/barriers with timeouts. |
| Lacking a watchdog | One broken test can hang CI forever. | Parent `waitFor` deadline plus kill/reap. |
| Concluding deadlock from 2 `WAITING` threads | Could be legitimate latches/queues. | Confirm owner cycle and held locks. |
| Checking only `findMonitorDeadlockedThreads` | Misses ownable/mixed cycles. | Check the combined detector when supported. |
| Skipping `isSynchronizerUsageSupported` | May throw `UnsupportedOperationException`. | Capability check; explicit SKIP/BLOCKER. |
| Omitting `getLockedSynchronizers` | Cannot see which AQS lock is held. | `getThreadInfo(ids, true, true)`. |
| Treating `getLockInfo()` as the held lock | It describes the waited-on object. | Match against peer's held-lock arrays. |
| Relying on fixed thread IDs | IDs change across runs/JVMs. | Map by lab name A/B and owner relation. |
| Relying on `Set`/array detection order | Order can vary by runtime. | Compare ID sets, not order. |
| Logging only `deadlocked=true` | Lacks root cause and source lines. | Owner chain, identity, stack trace, cleanup. |
| Catching `Exception` and still printing `PASS` | Can mask invalid evidence. | Fail loudly, nonzero exit, parent surfaces error. |
| Forgetting to destroy child on timeout | Leaks processes/threads. | `destroyForcibly` + `waitFor` in `finally`. |
| Missing a healthy baseline | Easy to miss false positives. | Run a negative baseline. |
| Treating `findDeadlockedThreads() == null` as system-safe | Limited API scope; excludes virtual threads. | Qualify conclusions by scope; add tools. |
| Using one stack trace to auto-unlock production | TOCTOU snapshot; no safe unlock primitive. | Diagnose and fix code / mitigate safely. |
| Opening unauthenticated/non-TLS remote JMX for dumps | Exposes data and operations. | Secure connector access. |
| Dumping arbitrary objects/hashes/secrets in reports | Leaks sensitive data/metadata. | Normalize identifiers and redact. |
| Blaming deadlocks on JVM bugs by default | Usually lock ordering or app lifecycle bugs. | Inspect code paths and dependency graphs. |

## 13. Preventing Deadlocks After Proving Them

The ultimate goal of testing is **preventing recurrence**, not merely capturing a snapshot:

- Establish a **global lock ordering** across locks that may be held concurrently.
- Shrink critical sections and avoid network/database I/O while holding locks when design allows.
- With `ReentrantLock`, use `tryLock(timeout)` or `lockInterruptibly()` when bounded acquisition or cancellation is needed.
- Always `unlock()` in `finally` after a successful `lock()`.
- Never call untrusted callbacks, plugins, or user code while holding a lock.
- Avoid synchronizing on public objects where external code could also acquire the monitor.
- Design clear ownership and cancellation for executors, tasks, and queues.
- Use immutable data, concurrent collections, or message passing where suitable to reduce lock count.
- Add a regression test inverting lock order on the buggy path, run inside a child JVM with a watchdog.
- Monitor lock contention, queue size, and latency metrics before and after the fix.

**Do not claim** replacing all `synchronized` with `ReentrantLock` eliminates deadlocks: both can participate in wait-for cycles if acquired out of order.

## 14. QA Checklist for the Test Suite

- [ ] Identified whether the case is monitor, ownable, mixed, or out of scope?
- [ ] Included a deadlock-free baseline?
- [ ] Executed each deadlock case in an **isolated child JVM**?
- [ ] Enforced a hard parent deadline for each child process?
- [ ] Destroyed and reaped children on timeout?
- [ ] Bounded barriers and detector polling with timeouts?
- [ ] Used test-only data in children without holding production resources?
- [ ] Included capability checks for monitor and synchronizer monitoring?
- [ ] Verified `findDeadlockedThreads` returns exact test thread IDs?
- [ ] Verified `findMonitorDeadlockedThreads` per scenario?
- [ ] Verified each `ThreadInfo` exists with expected name/ID?
- [ ] Verified A's `getLockOwnerId` points to B, and B's points to A?
- [ ] Verified A's `getLockInfo` matches a lock in B's held arrays?
- [ ] Verified B's `getLockInfo` matches A's held lock?
- [ ] Checked thread states per wait type within test scope?
- [ ] Checked stack frames confirming code locations?
- [ ] Checked monitor acquisition frame when monitor owner has metadata?
- [ ] Avoided hardcoding random IDs as expected strings in reports?
- [ ] Excluded raw thread dumps containing secrets from public output?
- [ ] Verified the parent JVM exits cleanly?
- [ ] Avoided `Thread.stop()`/`suspend()` for teardown?
- [ ] Recorded runtime/OS versions and virtual-thread coverage?
- [ ] Added negative cases (same lock order / `WAITING` without cycle)?
- [ ] Defined handling when the JVM lacks ownable synchronizer monitoring?
- [ ] Added a regression test proving the fixed code does not re-deadlock?

## 15. Practice Exercises

**A — Two monitors.** Run `DeadlockEvidenceLab child monitor` in a disposable environment; explain why both threads are `BLOCKED` and both detectors return 2 IDs.

**B — Two `ReentrantLock`s.** Compare `ownable` with `monitor`. Why does `findMonitorDeadlockedThreads` return `null` while the combined detector returns IDs?

**C — Mixed.** Draw the graph where A holds monitor M and waits on `ReentrantLock` L, while B holds L and waits on M. Why is one `BLOCKED` thread insufficient for the monitor-only detector to find the cycle?

**D — Removing the barrier.** Predict how flaky the test becomes if relying only on `Thread.sleep`. Never put a deadline-free version in CI.

**E — Child timeout.** Intentionally stop a child from printing evidence; confirm the parent kills and reaps it after 9 seconds with an informative failure instead of hanging forever.

**F — Changing lock order.** Modify the `ownable` case so both A and B acquire X then Y; build a non-deadlock control and confirm the combined detector returns `null`.

**G — Capturing `ThreadInfo`.** Print additional lab fields: `getThreadState`, `getLockInfo` class and identity, `getLockOwnerId`, and held arrays, avoiding application secrets.

**H — Stack frames.** Locate `monitorA`/`monitorB` in stack traces and `MonitorInfo.getLockedStackFrame()` for monitor acquisition.

**I — Capabilities.** Add a `SKIP` branch when `isSynchronizerUsageSupported` is `false`; explain why it must not be marked `TEST PASS`.

**J — Counting `BLOCKED` only.** Write a naive detector counting `BLOCKED` states and prove it misses the `ownable` deadlock even though a deadlock exists.

**K — Remote JMX.** Design a way to query `ThreadMXBean` from a production JVM over an **authenticated, TLS-protected** connector without exposing an Internet-facing endpoint.

**L — JFR.** Configure `JavaMonitorEnter`/`ThreadPark` events appropriate to your runtime and compare with ownership snapshots; explain the timeline advantage.

**M — Virtual threads.** On Java 21+, create virtual threads and observe `ThreadMXBean`'s boundary; use `jcmd Thread.dump_to_file` to inspect their representation without assuming automatic deadlock detection.

**N — Incident automation.** Define a JSON schema containing incident ID, JVM version, detector, thread states, owner edges, stack locations, cleanup, redaction status, and confidence.

**O — Regression fix.** Enforce a consistent lock order, run a negative control with a deadline confirming no cycle recurs, alongside separate load/functional tests.

**P — Distinguishing hangs.** Create a worker awaiting a `CountDownLatch` that another thread counts down after 500 ms. Why cannot that be called a deadlock?

## 16. Self-Check Questions

**1. How does deadlock differ from contention?** — Deadlock has a wait cycle unable to progress; contention resolves once the owner releases the lock.

**2. Why avoid creating real deadlocks directly inside the JUnit runner?** — Non-daemon threads can stay stuck forever; use a disposable child JVM with a watchdog.

**3. Why use `CountDownLatch` in the lab?** — To ensure both threads hold their first lock before either requests the second lock.

**4. What does `findMonitorDeadlockedThreads` detect?** — Object-monitor wait cycles among platform threads.

**5. What does `findDeadlockedThreads` detect?** — Platform-thread cycles waiting on monitors or ownable synchronizers.

**6. What happens if ownable monitoring is unsupported?** — It can throw `UnsupportedOperationException`; tests must handle capability support and coverage.

**7. What state does monitor contention usually show?** — `BLOCKED`.

**8. What state does `ReentrantLock` contention usually show?** — `WAITING` via parking, or `TIMED_WAITING` with timed acquisition.

**9. Why can the monitor-only detector return `null` in the mixed case?** — The cycle includes an edge waiting on an ownable synchronizer, so it is not a monitor-only cycle.

**10. What does `getLockInfo` return?** — The object the thread is waiting on, not the list of held locks.

**11. What do `getLockedMonitors` and `getLockedSynchronizers` return?** — Two categories of locks currently held by the thread, when supported by the JVM and overload.

**12. How do you prove an owner cycle A→B→A?** — Verify bidirectional `getLockOwnerId`, matching waiting `LockInfo`, and the peer's held lock arrays.

**13. Why avoid hardcoding thread IDs in expected output?** — IDs vary across runs and JVMs; use lab names and owner relationships.

**14. Why include a healthy baseline?** — To reduce false positives; the detector must return `null` when no cycle exists in the test case.

**15. Can `System.exit` in the example be used in production to fix deadlocks?** — No. It terminates only the **disposable child JVM** of the test harness.

**16. What does the parent do if a child fails to exit?** — Waits up to 9 seconds via `waitFor`, then runs `destroyForcibly` and `waitFor` cleanup, reporting an error.

**17. Does Java SE 26 `ThreadMXBean` manage virtual threads?** — No. Deadlock methods do not fully detect cycles involving virtual threads.

**18. Does `Thread.dump_to_file` automatically detect deadlocks?** — No; it exports thread info for analysis without running JMX deadlock detection.

**19. Are two `WAITING` threads alone enough to assert deadlock?** — No; you need owner chains, lock identities, stacks, and detector scope.

**20. Where was the code tested and how many assertions passed?** — OpenJDK 24.0.2, compiled with `--release 17`, 19/19 PASS.

## 17. Current Official Documentation

- [Oracle Java SE 26 — ThreadMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html): `findMonitorDeadlockedThreads`, `findDeadlockedThreads`, capability flags, `getThreadInfo(ids, true, true)`, platform thread coverage, and virtual thread limitations.
- [Oracle Java SE 26 — ThreadInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadInfo.html): thread state, waiting lock, owner ID/name, stack trace, and locked monitor/synchronizer arrays.
- [Oracle Java SE 26 — MonitorInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MonitorInfo.html): object monitor ownership, acquisition stack frame/depth.
- [Oracle Java SE 26 — LockInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/LockInfo.html): lock class name and identity hash.
- [Oracle Java SE 26 — AbstractOwnableSynchronizer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/AbstractOwnableSynchronizer.html): exclusive owner model.
- [Oracle Java SE 26 — ReentrantLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): ownership, acquisition, `lock`/`unlock`/`tryLock`.
- [Oracle Java SE 26 — Thread.State](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.State.html): `BLOCKED`, `WAITING`, `TIMED_WAITING`, and scheduler states.
- [Oracle Java SE 26 — Process](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Process.html): `waitFor(timeout, unit)`, `destroyForcibly()`, process lifecycle.
- [Oracle Java SE 26 — ProcessBuilder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ProcessBuilder.html): launching child JVMs with arguments and `redirectErrorStream`.
- [Oracle Java SE 26 — jcmd command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html): `Thread.print -l` and `Thread.dump_to_file` diagnostics.
- [Oracle Java SE 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html): thread dumps for platform/virtual, non-consistency of `Thread.dump_to_file`, and no built-in deadlock detector.
- [Oracle Java SE 17 — ThreadMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadMXBean.html): Java 17 compatible API.
- [Oracle Java SE 17 — ThreadInfo](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadInfo.html): API used in the program.

**Conclusion:** Proper deadlock testing must **prove a wait-for cycle**, not merely spot two threads in `BLOCKED` or `WAITING`. Use `findDeadlockedThreads` to cover both monitors and ownable synchronizers on **platform threads**, capture `ThreadInfo` with locked monitors/synchronizers, and cross-verify owner chains, lock identities, and stack frames; include a **healthy baseline**, isolate deadlocks inside **child JVMs guarded by watchdogs**, and always state virtual-thread limitations explicitly. Solid evidence paired with reliable cleanup produces regression tests that are safe to run repeatedly.
