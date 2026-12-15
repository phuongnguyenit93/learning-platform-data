# Thread Monitoring: LockInfo, MonitorInfo, and Lock Information

## 1. Objectives and Context

When a Java application slows down or has stuck platform threads, the crucial questions are not just "what state is the thread in?" but also **"which lock is the thread waiting on, who holds that lock, which locks does the thread currently own, and at which stack frame did it acquire an object monitor?"**. In current Java SE, the `java.lang.management` package provides three closely related data types:

- **`LockInfo`:** the technical identity of **a lock object** in a JMX snapshot, consisting of class name and `System.identityHashCode`. Used for locks a thread is waiting on, or **ownable synchronizers** a thread holds.
- **`MonitorInfo extends LockInfo`:** information about an **object monitor** currently held by a thread upon entering `synchronized`, plus the stack position of the statement/method that acquired the monitor (`lockedStackDepth`, `lockedStackFrame`).
- **`ThreadInfo` + `ThreadMXBean`:** the thread's context and lock inventory: thread state, `getLockInfo`, `getLockOwnerId`, `getLockedMonitors`, `getLockedSynchronizers`, stack trace, and deadlock-finding tools.

This lesson belongs to the parent topic **Thread Monitoring** and is not a complete replacement for Java concurrency documentation. The focus is on **reading real diagnostic data**, distinguishing lock wait from lock ownership, choosing the right API, and handling thread dump limitations.

After this lesson you will be able to:

1. Distinguish `LockInfo` from `MonitorInfo`, and **waiting-on object** from **held object**.
2. Understand why `BLOCKED` with `synchronized` differs from `WAITING` with `ReentrantLock` in a concrete scenario.
3. Read `ThreadInfo.getLockInfo()` and `getLockOwnerId()`/`getLockOwnerName()` with proper `null`/`-1` checks.
4. Locate `MonitorInfo` entries via `getLockedMonitors()` and correlate `getLockedStackDepth` with `getStackTrace()` when a frame is provided.
5. Read `getLockedSynchronizers()` for `ReentrantLock`/`AbstractOwnableSynchronizer`; understand that the internal implementation object can differ from the `ReentrantLock` wrapper.
6. Capture snapshots with `ManagementFactory.getThreadMXBean()`, `getThreadInfo(long[],boolean,boolean,int)`, and `dumpAllThreads(boolean,boolean,int)`.
7. Check `isObjectMonitorUsageSupported()` and `isSynchronizerUsageSupported()` before requesting lock statistics.
8. Distinguish "holding no locks" from "lock information was not requested"; understand that simpler overloads return empty arrays.
9. Properly parse `LockInfo.from(CompositeData)`, `MonitorInfo.from(CompositeData)`, and `ThreadInfo.from(CompositeData)` when querying the platform MXBean via a raw `MBeanServer`.
10. Use `findDeadlockedThreads()` vs. `findMonitorDeadlockedThreads()` with accurate semantics, without intentionally triggering real deadlocks in production apps just to test.
11. Know that **`ThreadMXBean` does not monitor virtual threads** on JDK 26; when thread dumps including virtual threads are needed, use `jcmd Thread.dump_to_file` or JFR appropriately.
12. Understand snapshot costs/limits, thread dump security, and misleading diagnostic scenarios.
13. Run a **standalone Java 17+ example compiled with `javac --release 17`, executed on OpenJDK 24**, with **61/61 assertions PASS** against real threads/locks.

**Special Note:** Only cover knowledge that remains currently applicable. The `LockInfo`, `MonitorInfo`, `ThreadInfo`, `ThreadMXBean`, and `ManagementFactory` APIs belong to the **`java.management` module**, documented by Oracle Java SE 26. Examples use `CountDownLatch`, `ReentrantLock`, JMX Open Data, and public JDK APIs; they do not rely on `Thread.stop()`, `Thread.suspend()`, `Thread.resume()`, or internal `sun.*` classes. Do not present lock snapshots as a synchronization control mechanism, and do not assume `ThreadMXBean` sees virtual threads.

## 2. Overview: Threads Holding Locks vs. Threads Waiting on Locks

```text
                   MONITOR / synchronized
┌────────────────────────────────────────────────────────────────┐
│ Thread "demo-monitor-owner"                                     │
│   synchronized (MONITOR) { ... }                                │
│   ThreadInfo.getLockedMonitors()                                │
│       └── MonitorInfo(Object monitor, acquisition stack frame)  │
│                                                                │
│ Thread "demo-monitor-contender"                                 │
│   synchronized (MONITOR) { ... }   [BLOCKED]                     │
│   ThreadInfo.getLockInfo() -> LockInfo(Object monitor)          │
│   ThreadInfo.getLockOwnerId() -> owner thread ID                 │
└────────────────────────────────────────────────────────────────┘

                REENTRANTLOCK / ownable synchronizer
┌────────────────────────────────────────────────────────────────┐
│ Thread "demo-reentrant-owner"                                   │
│   lock.lock(); ...                                               │
│   ThreadInfo.getLockedSynchronizers() -> LockInfo(AQS Sync)     │
│                                                                │
│ Thread "demo-reentrant-contender" [WAITING in tested JDK]        │
│   lock.lock() -> park/wait                                        │
│   ThreadInfo.getLockInfo() -> LockInfo(AQS Sync)                 │
│   ThreadInfo.getLockOwnerId() -> owner thread ID                 │
└────────────────────────────────────────────────────────────────┘
```

The boxes above describe **two real tested scenarios** and do not claim that every `WAITING` thread is waiting on a `ReentrantLock` or every `BLOCKED` thread is deadlocked. Beyond these locks, there are `Object.wait()`, `LockSupport.park()`, `Condition.await()`, I/O waits, thread parking, class initialization, and other synchronization mechanisms. Having a lock wait in a snapshot **is not automatically a deadlock**.

### 2.1. "Waiting On" vs. "Holding"

A `ThreadInfo` has fields that are easily confused:

| API | Meaning | Owner or waiter? |
| --- | --- | --- |
| `getLockInfo()` | The lock object associated with the thread being blocked/waiting | **Waiter**, if any |
| `getLockOwnerId()` | ID of the thread holding the lock this thread is waiting on; `-1` if unknown/none | **Waiter → owner** |
| `getLockOwnerName()` | Name of the owner if known; may be `null` | **Waiter → owner** |
| `getLockName()` | String representation of the lock object being waited on; may be `null` | **Waiter** |
| `getLockedMonitors()` | Object monitors the thread **is holding** | **Owner** |
| `getLockedSynchronizers()` | Ownable synchronizers the thread **is holding** | **Owner** |
| `getThreadState()` | `BLOCKED`, `WAITING`, `TIMED_WAITING`, ... | Observed state |
| `getStackTrace()` | Call stack at snapshot time; may be empty/truncated | Context |

**You cannot substitute `getLockedMonitors()[0]` for `getLockInfo()`.** One describes "waiting on" and the other describes "currently owning"; two different threads can have `LockInfo` and `MonitorInfo` with the same class and identity in the same snapshot.

### 2.2. Common States

| State | Example | Observation when inspecting LockInfo |
| --- | --- | --- |
| `BLOCKED` | Waiting to acquire an object monitor to enter `synchronized` | `getLockInfo` is usually the monitor currently held; may have an owner |
| `WAITING` | `Object.wait`, `LockSupport.park`, `Condition.await` | Must inspect stack to see what notification/condition/park it awaits |
| `TIMED_WAITING` | Timed wait, `parkNanos`, `sleep` | `TIMED_WAITING` does not always mean waiting on a mutex |
| `RUNNABLE` | Running or ready | May still hold monitors/synchronizers |
| `NEW` / `TERMINATED` | Not started / terminated | Do not expect a live `ThreadInfo` like a running thread |

With `Object.wait()`, a thread temporarily **releases the monitor it waited on** while waiting for notification, and must re-acquire it before proceeding. Do not assume `WAITING` means holding all locks; observe `getLockedMonitors` and the semantics of the specific synchronization method.

## 3. LockInfo: Class Name and Identity Hash Code

### 3.1. API Structure

`java.lang.management.LockInfo` provides:
- `getClassName()`: fully qualified class name of **the lock object represented by JMX**.
- `getIdentityHashCode()`: `System.identityHashCode(lockObject)` of that object.
- `toString()`: typically `className + "@" + Integer.toHexString(identityHashCode)`.
- Public constructor `new LockInfo(String className, int identityHashCode)`.
- `static LockInfo.from(CompositeData)`: converts an MXBean Open Data value into a `LockInfo`.

```java
LockInfo info = new LockInfo("demo.TestLock", 0x2a);
System.out.println(info.getClassName());
System.out.println(info.getIdentityHashCode());
System.out.println(info.toString());
```

**Standalone object snippet**; inside a class with imports and `main`, stdout is sequentially:

```text
demo.TestLock
42
demo.TestLock@2a
```

Here `42` comes from `0x2a`. Data constructed manually via the constructor **does not prove** the real JVM owns a lock; for real data, use a `ThreadMXBean` snapshot.

### 3.2. Identity Hash Is Not a Thread ID or Memory Address

The value of `getIdentityHashCode()`:
- Is an `int` matching the JVM's `System.identityHashCode(lockObject)`.
- **Is not** `ThreadInfo.getThreadId()`.
- **Is not** a guaranteed memory address, even though `toString` has the form `class@hex`.
- **Is not guaranteed strictly unique** across distinct objects (identity hash collisions can occur).
- Does not depend on an object's overridden `hashCode()` as a business key; `identityHashCode` ignores that override.

To match owner and waiter **within the same snapshot**, combine **class name + identity hash code**, thread state, owner ID, and stack trace. Do not use `className@hex` keys as persistent global identifiers across time, JVMs, processes, or restarts.

### 3.3. LockInfo Can Be an Internal Implementation Object

For `ReentrantLock`, `ThreadInfo.getLockedSynchronizers()` on HotSpot/Sun JDK typically produces a `LockInfo` for an internal `AbstractQueuedSynchronizer`-based implementation (for example, a `ReentrantLock$...Sync` subclass). It **does not necessarily** have `className` equal to `java.util.concurrent.locks.ReentrantLock` or `identityHashCode` equal to `System.identityHashCode(reentrantLockWrapper)`.

The runnable example verifies **matching class/identity between the waiter's `LockInfo` and the owner's `LockInfo`**, rather than assuming it matches the wrapper object. That is the proper way to correlate them.

## 4. MonitorInfo: Where the Monitor Was Acquired

`java.lang.management.MonitorInfo extends LockInfo`, describing **an object monitor currently held by a thread**. Two additional attributes:

- `getLockedStackDepth()`: index into `ThreadInfo.getStackTrace()` where the monitor was acquired; **negative** if unavailable.
- `getLockedStackFrame()`: the corresponding `StackTraceElement`; **`null`** when no frame is available.

In a snapshot with a full stack, if `depth >= 0` and `depth < stack.length`:

```java
for (MonitorInfo m : threadInfo.getLockedMonitors()) {
    int depth = m.getLockedStackDepth();
    StackTraceElement frame = m.getLockedStackFrame();
    if (depth >= 0 && depth < threadInfo.getStackTrace().length) {
        System.out.println(frame.equals(threadInfo.getStackTrace()[depth]));
    }
}
```

This is a snippet requiring `ThreadInfo threadInfo` captured **in the same snapshot as the monitor info**. Never take monitor info from snapshot A and compare it against a stack trace from snapshot B, because the thread may have changed state and stack.

### 4.1. MonitorInfo May Lack a Stack Frame

Javadoc allows `getLockedStackDepth()` to return a negative value and `getLockedStackFrame()` to return `null` if it cannot be determined. The constructor enforces consistency:

```java
MonitorInfo unknown = new MonitorInfo("demo.Monitor", 99, -1, null);
assert unknown.getLockedStackDepth() < 0;
assert unknown.getLockedStackFrame() == null;
```

Passing `stackDepth >= 0` with `stackFrame == null` causes the constructor to throw `IllegalArgumentException`. Conversely, a negative depth with a non-null frame is also invalid. Do not conclude a monitor does not exist simply because a `MonitorInfo` lacks a frame.

### 4.2. Stack Index Is Not a Source-Code Line Number

`getLockedStackDepth()` is a **0-based array index** into `ThreadInfo.getStackTrace()`. It is not a source file line number; line numbers are obtained separately from `StackTraceElement.getLineNumber()` and may be absent if debug symbols are missing. `getLockedStackFrame()` contains class name, method name, and file/line when available.

### 4.3. Monitors Are Not Every Lock Type

`MonitorInfo` applies to **`synchronized` object monitors**, not arbitrary `java.util.concurrent.locks.Lock` instances. `ReentrantLock`/`StampedLock`, `Semaphore`, `Condition`, and other synchronizers have different semantics; `getLockedSynchronizers` specifically records VM-supported **ownable synchronizers**, not all synchronizer primitives. Do not assume `Semaphore` permits or `Condition` waiters appear as `MonitorInfo`.

## 5. ThreadInfo Connects the Pieces

`java.lang.management.ThreadInfo` is a **snapshot for a single platform thread**. It stores thread name/ID/state, lock waiter info, lock owner, owned object monitors, ownable synchronizers, stack trace, and contention statistics depending on JVM capabilities.

### 5.1. Fetching a Blocked Thread

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
ThreadInfo[] infos = bean.getThreadInfo(
        new long[]{threadId}, true, true, Integer.MAX_VALUE);
ThreadInfo blocked = infos[0];

if (blocked != null) {
    LockInfo waitingFor = blocked.getLockInfo();
    long ownerId = blocked.getLockOwnerId();
    String ownerName = blocked.getLockOwnerName();
}
```

**Snippet** requiring a valid `long threadId` and a JVM supporting both lock monitoring modes; always check `isObjectMonitorUsageSupported()` and `isSynchronizerUsageSupported()` before passing `true`. If the thread has stopped or is a virtual thread, **`null`** may be returned. Capture lock info strictly for diagnosis—never use the result to decide acquire/unlock order in program logic.

### 5.2. Distinguishing Easily Confused Overloads

| Call | Stack trace | LockedMonitors | LockedSynchronizers |
| --- | --- | --- | --- |
| `getThreadInfo(id)` | **empty** | empty | empty |
| `getThreadInfo(id, maxDepth)` | Up to `maxDepth` frames | empty | empty |
| `getThreadInfo(ids, false, false, maxDepth)` | Up to `maxDepth` frames | empty | empty |
| `getThreadInfo(ids, true, true, maxDepth)` | Up to `maxDepth` frames | Collected if JVM supports | Collected if JVM supports |
| `dumpAllThreads(true, true, maxDepth)` | Live platform threads | Collected if JVM supports | Collected if JVM supports |

**Empty arrays do not prove a thread holds no monitors** if the code called an overload that does not request lock data! The runnable example directly proves `getThreadInfo(id)` returns the thread with empty `getLockedMonitors()`/`getLockedSynchronizers()`, even while a full snapshot detects the locks.

### 5.3. Support Flags and UnsupportedOperationException

`ThreadMXBean` provides:
- `isObjectMonitorUsageSupported()`: can held monitors be collected?
- `isSynchronizerUsageSupported()`: can held ownable synchronizers be collected?
- `getThreadInfo(ids, lockedMonitors, lockedSynchronizers, maxDepth)`.
- `dumpAllThreads(lockedMonitors, lockedSynchronizers, maxDepth)`.

If `true` is requested for an unsupported type, these APIs may throw `UnsupportedOperationException`; do not assume every JVM/provider behaves like OpenJDK 24.

A snippet that works safely with uneven provider capabilities:

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
boolean monitors = bean.isObjectMonitorUsageSupported();
boolean syncs = bean.isSynchronizerUsageSupported();
ThreadInfo[] snapshot =
        bean.dumpAllThreads(monitors, syncs, 64);
```

This snippet handles capability flags safely. `64` only limits the number of stack frames, **not** the number of threads, monitors, or total snapshot size. On large systems, control dump frequency and cardinality.

### 5.4. Thread IDs, Nulls, and Races

`getAllThreadIds()` lists IDs of **live platform threads** at the time of the call. By the time `getThreadInfo(ids, ...)` executes, a thread may have terminated. In that case, the corresponding slot in the output array can be **`null`** and must not be dereferenced immediately.

**Do not use `Thread.getId()` in new Java examples**: it is deprecated in newer JDKs; instead read IDs from `ThreadInfo.getThreadId()` when analyzing a snapshot, or use `Thread.threadId()` if the target Java runtime guarantees that API. The runnable lesson still compiles on Java 17 by selecting threads by name from the dump and reading `ThreadInfo.getThreadId()`.

### 5.5. LockOwnerId and LockOwnerName May Be Missing

`getLockOwnerId()` can be **-1** if the thread is not blocked/waiting on an object with an identifiable owner. `getLockOwnerName()` can be `null`. `getLockInfo()` can also be `null` when the thread is not in one of the wait states described by the API. Never replace a missing owner with `0` or fabricate a phantom thread.

### 5.6. Snapshots Are Not Transactional or Globally Atomic

`ThreadMXBean` is designed for troubleshooting. Thread states change constantly; array order is not chronological, and a thread may terminate right after the dump. Metrics such as blocked/waited time require `isThreadContentionMonitoringSupported()` and an enabling policy, incur overhead, and are disabled by default on many JVMs. Never claim a single dump proves the whole system is deadlocked.

## 6. Reading Object Monitors via `synchronized`

In this example:

```java
private static final Object MONITOR = new Object();

Thread owner = new Thread(() -> {
    synchronized (MONITOR) {
        // hold the monitor while a contender tries to enter
    }
}, "demo-monitor-owner");

Thread contender = new Thread(() -> {
    synchronized (MONITOR) {
        // only enters after the owner releases
    }
}, "demo-monitor-contender");
```

This is an **illustrative skeleton** without latches, startup, or cleanup; the runnable file in Section 11 uses `CountDownLatch` to keep states stable during testing.

In the snapshot:
- Owner has a `MonitorInfo` in `getLockedMonitors()` with `getClassName() == "java.lang.Object"` and `getIdentityHashCode() == System.identityHashCode(MONITOR)`.
- Contender has `getThreadState() == BLOCKED` and `getLockInfo()` describing **the same monitor**.
- Contender's `getLockOwnerId()` matches the owner's ID in the same snapshot.
- Owner's `MonitorInfo.getLockedStackFrame()` shows where the monitor was acquired; `getLockedStackDepth()` is the index.
- Once the owner exits `synchronized`, the contender proceeds; waiting on a monitor **is not automatically a deadlock**.

The test example **does not** rely on `Thread.sleep(1000)` hoping contention occurs. It uses `CountDownLatch` to hold the lock and `waitState` to wait for the thread to enter `BLOCKED` before taking the snapshot.

## 7. Reading Ownable Synchronizers via `ReentrantLock`

`ReentrantLock` belongs to `java.util.concurrent.locks` and is typically backed by an internal `AbstractQueuedSynchronizer`. For ownable synchronizers:
- The owner thread has `LockInfo[] getLockedSynchronizers()`.
- A thread waiting on `lock.lock()` may be recorded with `ThreadInfo.getLockInfo()`; in the OpenJDK 24 fixture it is in `WAITING`.
- `getLockOwnerId()` identifies the owner when determinable by the JVM.
- `LockInfo.getClassName()` may be an internal synchronizer class (`ReentrantLock$...Sync`), **not the `ReentrantLock` class held by the application**.

### 7.1. Structured Comparison Without Hashing the Wrong Object

```java
LockInfo waiting = waiterInfo.getLockInfo();

boolean foundOwner = Arrays.stream(ownerInfo.getLockedSynchronizers())
        .anyMatch(held ->
                held.getClassName().equals(waiting.getClassName())
                && held.getIdentityHashCode() == waiting.getIdentityHashCode());
```

This snippet uses `ThreadInfo waiterInfo` and `ownerInfo` captured in the same pass, after verifying `waiting != null`. **Do not** take `System.identityHashCode(reentrantLock)` expecting it to match the internal `AbstractQueuedSynchronizer` hash.

### 7.2. Do Not Attribute Every WAITING State to a Lock

`LockSupport.park()` has a blocker object depending on the primitive. `Condition.await()` causes a thread to **release its `ReentrantLock`** while awaiting the condition; the stack trace and lock list differ from competing directly on `lock.lock()`. In some cases, `getLockOwnerId() == -1` even when `getLockInfo() != null`. Read the stack, state, owner, and held locks together rather than guessing from a single property.

### 7.3. `ReentrantLock` Requires Explicit Release

When writing business code with `ReentrantLock`, always call `unlock()` in `finally` after a successful `lock()`:

```java
lock.lock();
try {
    // operate on shared state
} finally {
    lock.unlock();
}
```

This is a snippet where `lock` is a `ReentrantLock`. Lock monitoring with `ThreadMXBean` only **observes**; it never replaces `lock`/`unlock`. Never call `unlock()` on a lock owned by another thread just because you saw an owner in a dump.

## 8. Reading JMX MXBean Results as `CompositeData`

`ThreadMXBean` is a platform MXBean with `ObjectName = "java.lang:type=Threading"`. When using the typed `ManagementFactory.getThreadMXBean()`, you receive `ThreadInfo` directly. When invoking **raw JMX `MBeanServer.invoke`**, complex types may be converted to JMX **Open Data**:

- `ThreadInfo` → `CompositeData`.
- `ThreadInfo[]` → `CompositeData[]`.
- `LockInfo` → `CompositeData` with fields `className` and `identityHashCode`.
- `MonitorInfo` → `CompositeData` with basic lock fields plus `lockedStackDepth`/`lockedStackFrame`.
- `StackTraceElement` → `CompositeData` containing method/class/file/line and additional version-dependent metadata.

### 8.1. Raw JMX Call to the Threading MXBean

```java
MBeanServer platform = ManagementFactory.getPlatformMBeanServer();
ObjectName threadBean =
        new ObjectName(ManagementFactory.THREAD_MXBEAN_NAME);

Object value = platform.invoke(
        threadBean,
        "getThreadInfo",
        new Object[]{ids, Boolean.TRUE, Boolean.TRUE},
        new String[]{"[J", "boolean", "boolean"}
);
CompositeData[] result = (CompositeData[]) value;
```

This snippet uses `long[] ids` (live platform thread IDs). The signature `[J` is the **JVM descriptor for `long[]`**; the raw invocation parameters are the ID array and boolean flags. **Do not** substitute arbitrary Java names like `"java.lang.Long[]"` for the JMX operation signature.

### 8.2. Reconstructing `LockInfo` and `MonitorInfo`

```java
CompositeData waiter = result[1];
LockInfo waiting = LockInfo.from(
        (CompositeData) waiter.get("lockInfo"));

CompositeData owner = result[0];
CompositeData[] monitorRows =
        (CompositeData[]) owner.get("lockedMonitors");

for (CompositeData row : monitorRows) {
    MonitorInfo m = MonitorInfo.from(row);
    System.out.println(m.getClassName());
}
ThreadInfo typedWaiter = ThreadInfo.from(waiter);
```

This snippet assumes `result[0]` is the owner and `result[1]` is the waiter as in the fixture code; **do not assume this order for arbitrary raw results** if the input ID array differs. Check elements for `null` when threads may terminate. `LockInfo.from(null)`, `MonitorInfo.from(null)`, and `ThreadInfo.from(null)` return `null`. If a `CompositeData` does not conform to the mapped type, `from` may throw `IllegalArgumentException`.

### 8.3. Do Not Parse `ThreadInfo.toString` as an API

`ThreadInfo.toString()` produces human-readable text, but its format is **implementation-dependent**. Tooling that needs programmatic processing should read `ThreadInfo`, `CompositeData`, `CompositeType`, and public fields instead of applying regexes to `toString()` or hardcoding column counts in a thread dump.

### 8.4. Schema Versions Can Add New Fields

`ThreadInfo.from(CompositeData)` documents mapped attributes across Java runtime versions. Open Data clients should respect actual schema/optional fields and never assume `CompositeData` on every JDK has only JDK 6 fields. Attributes such as `daemon`, `priority`, and stack trace metadata were added over time. Use `ThreadInfo.from(...)` or `CompositeType` introspection instead of maintaining incomplete manual mappings.

## 9. Deadlock Detection, Contention, and Blind Spots

### 9.1. Two Deadlock APIs with Different Scopes

| API | Scope | Returns |
| --- | --- | --- |
| `findMonitorDeadlockedThreads()` | Cycles of **platform threads** waiting to acquire object monitors | `long[]` IDs or `null` |
| `findDeadlockedThreads()` | Cycles of **platform threads** waiting on object monitors **or ownable synchronizers** | `long[]` IDs or `null` |

`findDeadlockedThreads()` is broader, but depends on the JVM's ability to monitor ownable synchronizers; check capabilities and handle `UnsupportedOperationException` per Javadoc. Deadlocks involving other resources, application protocol wait cycles, database locks, network, or conditions may **not** be reported by either method.

```java
ThreadMXBean bean = ManagementFactory.getThreadMXBean();
long[] deadlocked = bean.isSynchronizerUsageSupported()
        ? bean.findDeadlockedThreads()
        : bean.findMonitorDeadlockedThreads();
if (deadlocked != null) {
    ThreadInfo[] report = bean.getThreadInfo(
            deadlocked,
            bean.isObjectMonitorUsageSupported(),
            bean.isSynchronizerUsageSupported(),
            64);
    // Sanitized alert + investigation; do not terminate threads automatically.
}
```

**Snippet** for diagnosis, not automatic deadlock resolution. If calling `findDeadlockedThreads` on an unsupported runtime/provider, use a proper fallback without swallowing errors. The runnable example in Section 11 **does not intentionally create a deadlock**; it only verifies both methods return `null` when four threads contend and are later released.

### 9.2. Contention Does Not Equal Deadlock

If thread A holds a monitor and B is `BLOCKED` waiting for it, while A waits on a latch that will be released by a controller, there is no cycle A ↔ B, so **it is not a deadlock**. Thread dumps can show thousands of `BLOCKED` occurrences in a high-contention application. Inspect the **wait-for graph** and duration rather than reacting to the state alone.

### 9.3. Do Not Use `ThreadMXBean` as Primary Synchronization

Javadoc explicitly states thread information is for **monitoring**, not synchronization control. Because a snapshot can become stale immediately after capture:
- Do not call `unlock`, `notify`, or `interrupt` solely based on a lock owner ID in a snapshot.
- Do not assume a thread still holds a lock after you receive the array.
- Do not use deadlock detection to automatically call `Thread.stop`/suspend (dangerous/deprecated methods).
- Do not expose thread dumps containing secrets on public endpoints.

### 9.4. Contention Statistics Are a Separate Feature

`ThreadInfo.getBlockedCount()`/`getBlockedTime()` and `getWaitedCount()`/`getWaitedTime()` belong to contention/wait statistics. Blocked/waited times require JVM support and enabled thread contention monitoring; they can return `-1` when disabled or unsupported. Do not confuse **lock ownership snapshots** with **blocking duration statistics** or CPU profiling.

## 10. Java Virtual Threads and Current Observation Approaches

**JDK 26 `ThreadMXBean` does not track or manage virtual threads.** Methods such as `getAllThreadIds()`, `getThreadInfo(id)`, `dumpAllThreads(...)`, and `findDeadlockedThreads()` are scoped to platform threads by contract. If an app has thousands of virtual threads, `ThreadMXBean` omitting them **does not mean they terminated or the app has no lock contention**.

### 10.1. Using `jcmd` for Dumps Including Virtual Threads

Per JDK 26 documentation, `jcmd Thread.dump_to_file` can generate a thread dump containing both platform and virtual threads. Example in an administrative environment with permission to attach to **a process you operate**:

```bash
jcmd <PID> Thread.dump_to_file -format=plain threads.txt
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

`<PID>` here is a **placeholder to replace with the actual PID** at runtime; do not copy angle brackets literally into the shell. `plain`/`json` are the values documented in the JDK 26 `jcmd` command reference. To overwrite an existing output file, the command offers `-overwrite`—do not use it unless you control the destination file.

Note that **`Thread.dump_to_file` does not perform deadlock detection**. The dump contains state and lock info, but it is not a globally consistent system snapshot; threads have individual timestamps. Combine it with metrics/JFR to validate hypotheses.

### 10.2. Do Not Confuse the Two `jcmd` Thread Dump Forms

- `jcmd <PID> Thread.print -l`: HotSpot thread dump for platform threads and mounted virtual threads, adding native/VM info depending on version.
- `jcmd <PID> Thread.dump_to_file -format=json threads.json`: thread dump file for **all virtual threads** and platform threads; suited for JSON analysis tooling.
- `ThreadMXBean.dumpAllThreads(...)`: management API for **platform threads**, supporting structured `LockInfo`/`MonitorInfo`.

These tools do not share identical output; do not invoke one expecting the exact same fields or coverage as another.

### 10.3. JFR for Contention and Prolonged Blocking

Java Flight Recorder (JFR) helps diagnose lock contention events, thread parking, virtual thread behavior, and performance impact depending on runtime/JFR configuration. Do not enable every event threshold or stack trace capture by default; choose a recording policy appropriate for overhead, sensitive data, and retention. When virtual threads dominate the workload, combine JFR and `jcmd Thread.dump_to_file` rather than looking solely at `ThreadMXBean`.

## 11. Complete Java 17+ Example: Two Lock Types and 61 Real Checks

### 11.1. Fixture Design

The program `ThreadLockInfoDemo.java` ran in practice on Windows **OpenJDK 24**, compiled with `javac --release 17`:

- Uses `new Object()` with `synchronized` to create an **object monitor**.
- Uses `new ReentrantLock()` to create an **ownable synchronizer**.
- Four platform threads are given fixed names; two hold locks and wait on latches, while two contend on the respective locks.
- Uses `CountDownLatch` and `waitState(...)` instead of sleeping a random duration before taking the snapshot. On the tested runtime, the monitor contender reaches `BLOCKED`; the `ReentrantLock` contender reaches `WAITING`.
- `ThreadMXBean.dumpAllThreads(true, true, Integer.MAX_VALUE)` collects data for all four threads; afterward `getThreadInfo(ids, true, true, Integer.MAX_VALUE)` verifies order and held locks.
- Overloads that omit lock info are verified to return empty arrays; stack depth is bounded.
- Raw JMX platform MXBean `java.lang:type=Threading` returns `CompositeData[]`; the test converts them back to `LockInfo`/`MonitorInfo`/`ThreadInfo`.
- Synthetic `LockInfo`/`MonitorInfo` instances are constructed to test constructors and validation, without mixing them into real JVM observation data.
- **Does not create an unrecoverable deadlock.** In `finally`, both latches are released and all threads are joined, without calling `Thread.stop` or forcing unlocks from another thread.

**Portability:** The fixture requires a JVM supporting monitor and ownable synchronizer monitoring. If a provider does not support them, the first two assertions fail with clear names. On the tested OpenJDK 24 runtime, both PASS. Do not assume an exact portable `WAITING` state across every JVM/provider, though within the real fixture the thread names and states are verified.

### 11.2. Complete `ThreadLockInfoDemo.java` File

```java
import java.lang.management.LockInfo;
import java.lang.management.ManagementFactory;
import java.lang.management.MonitorInfo;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.locks.ReentrantLock;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import javax.management.openmbean.CompositeData;

public final class ThreadLockInfoDemo {
    private static final Object MONITOR = new Object();
    private static final ReentrantLock REENTRANT = new ReentrantLock();

    private static void check(String name, boolean ok) {
        if (!ok) throw new AssertionError(name);
        System.out.println(name + "=true");
    }
    private static void await(CountDownLatch latch) {
        try {
            if (!latch.await(5, TimeUnit.SECONDS))
                throw new AssertionError("latch timeout");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new AssertionError(ex);
        }
    }
    private static void waitState(Thread thread, Thread.State target)
            throws InterruptedException {
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
        while (thread.getState() != target) {
            if (System.nanoTime() >= deadline)
                throw new AssertionError("unexpected state: " + thread.getState());
            Thread.sleep(5);
        }
    }
    private static ThreadInfo byName(ThreadInfo[] infos, String name) {
        return Arrays.stream(infos)
                .filter(x -> x != null && x.getThreadName().equals(name))
                .findFirst().orElseThrow(() -> new AssertionError(name));
    }
    private static void join(Thread thread) throws InterruptedException {
        thread.join(5000);
        if (thread.isAlive())
            throw new AssertionError("thread still alive: " + thread.getName());
    }

    public static void main(String[] args) throws Exception {
        ThreadMXBean mx = ManagementFactory.getThreadMXBean();
        check("monitorSupport", mx.isObjectMonitorUsageSupported());
        check("synchronizerSupport", mx.isSynchronizerUsageSupported());
        CountDownLatch monitorHeld = new CountDownLatch(1);
        CountDownLatch monitorRelease = new CountDownLatch(1);
        CountDownLatch monitorAttempt = new CountDownLatch(1);
        CountDownLatch reentrantHeld = new CountDownLatch(1);
        CountDownLatch reentrantRelease = new CountDownLatch(1);
        CountDownLatch reentrantAttempt = new CountDownLatch(1);
        AtomicBoolean monitorEntered = new AtomicBoolean();
        AtomicBoolean reentrantEntered = new AtomicBoolean();

        Thread monitorOwner = new Thread(() -> {
            synchronized (MONITOR) {
                monitorHeld.countDown();
                await(monitorRelease);
            }
        }, "demo-monitor-owner");
        Thread monitorContender = new Thread(() -> {
            monitorAttempt.countDown();
            synchronized (MONITOR) {
                monitorEntered.set(true);
            }
        }, "demo-monitor-contender");
        Thread reentrantOwner = new Thread(() -> {
            REENTRANT.lock();
            try {
                reentrantHeld.countDown();
                await(reentrantRelease);
            } finally {
                REENTRANT.unlock();
            }
        }, "demo-reentrant-owner");
        Thread reentrantContender = new Thread(() -> {
            reentrantAttempt.countDown();
            REENTRANT.lock();
            try {
                reentrantEntered.set(true);
            } finally {
                REENTRANT.unlock();
            }
        }, "demo-reentrant-contender");

        try {
            monitorOwner.start();
            await(monitorHeld);
            monitorContender.start();
            await(monitorAttempt);
            waitState(monitorContender, Thread.State.BLOCKED);
            reentrantOwner.start();
            await(reentrantHeld);
            reentrantContender.start();
            await(reentrantAttempt);
            waitState(reentrantContender, Thread.State.WAITING);

            ThreadInfo[] snapshot =
                    mx.dumpAllThreads(true, true, Integer.MAX_VALUE);
            ThreadInfo mo = byName(snapshot, "demo-monitor-owner");
            ThreadInfo mc = byName(snapshot, "demo-monitor-contender");
            ThreadInfo ro = byName(snapshot, "demo-reentrant-owner");
            ThreadInfo rc = byName(snapshot, "demo-reentrant-contender");
            check("platformThreadsCaptured",
                    mo != null && mc != null && ro != null && rc != null);
            check("distinctThreadIds",
                    mo.getThreadId() != mc.getThreadId()
                    && ro.getThreadId() != rc.getThreadId());
            check("monitorContenderBlocked",
                    mc.getThreadState() == Thread.State.BLOCKED);
            check("monitorNotEnteredYet", !monitorEntered.get());
            check("monitorWaitLockPresent", mc.getLockInfo() != null);
            check("monitorWaitClassName",
                    mc.getLockInfo().getClassName().equals("java.lang.Object"));
            check("monitorWaitIdentity",
                    mc.getLockInfo().getIdentityHashCode()
                            == System.identityHashCode(MONITOR));
            check("monitorWaitOwnerId",
                    mc.getLockOwnerId() == mo.getThreadId());
            check("monitorWaitOwnerName",
                    "demo-monitor-owner".equals(mc.getLockOwnerName()));
            check("monitorWaitLockName",
                    mc.getLockName().equals(mc.getLockInfo().toString()));
            MonitorInfo monitor = Arrays.stream(mo.getLockedMonitors())
                    .filter(x -> x.getClassName().equals("java.lang.Object")
                            && x.getIdentityHashCode()
                                    == System.identityHashCode(MONITOR))
                    .findFirst().orElseThrow();
            check("monitorOwnerHoldsLock", monitor != null);
            check("monitorInfoIsLockInfo", monitor instanceof LockInfo);
            check("monitorStackDepthValid",
                    monitor.getLockedStackDepth() >= 0
                    && monitor.getLockedStackDepth()
                            < mo.getStackTrace().length);
            check("monitorFrameMatchesStack",
                    monitor.getLockedStackFrame().equals(
                            mo.getStackTrace()[monitor.getLockedStackDepth()]));
            check("monitorClassName",
                    monitor.getClassName().equals("java.lang.Object"));
            check("monitorIdentityHash",
                    monitor.getIdentityHashCode()
                            == System.identityHashCode(MONITOR));
            check("monitorOwnerStackVisible", mo.getStackTrace().length > 0);

            check("reentrantContenderWaiting",
                    rc.getThreadState() == Thread.State.WAITING);
            check("reentrantNotEnteredYet", !reentrantEntered.get());
            check("reentrantWaitLockPresent", rc.getLockInfo() != null);
            check("reentrantWaitOwnerId",
                    rc.getLockOwnerId() == ro.getThreadId());
            check("reentrantWaitOwnerName",
                    "demo-reentrant-owner".equals(rc.getLockOwnerName()));
            LockInfo owned = Arrays.stream(ro.getLockedSynchronizers())
                    .filter(x -> x.getClassName().equals(rc.getLockInfo().getClassName())
                            && x.getIdentityHashCode()
                                    == rc.getLockInfo().getIdentityHashCode())
                    .findFirst().orElseThrow();
            check("ownableLockVisible", owned != null);
            check("ownableLockMatchesWaiter",
                    owned.getIdentityHashCode()
                            == rc.getLockInfo().getIdentityHashCode());
            check("ownableLockType",
                    owned.getClassName().contains("ReentrantLock"));
            check("ownableClassNotAssumedToBePublicLock",
                    owned.getClassName().equals(rc.getLockInfo().getClassName()));
            check("ownerNotHoldingFixtureMonitor",
                    Arrays.stream(ro.getLockedMonitors()).noneMatch(x ->
                            x.getIdentityHashCode()
                                    == System.identityHashCode(MONITOR)));

            long[] ids = {mo.getThreadId(), mc.getThreadId(),
                    ro.getThreadId(), rc.getThreadId()};
            ThreadInfo[] selected =
                    mx.getThreadInfo(ids, true, true, Integer.MAX_VALUE);
            check("getThreadInfoPreservesIdOrder",
                    selected.length == 4
                    && selected[0].getThreadId() == ids[0]
                    && selected[1].getThreadId() == ids[1]
                    && selected[2].getThreadId() == ids[2]
                    && selected[3].getThreadId() == ids[3]);
            check("getThreadInfoIncludesMonitor",
                    selected[0].getLockedMonitors().length > 0);
            check("getThreadInfoIncludesSynchronizer",
                    selected[2].getLockedSynchronizers().length > 0);
            ThreadInfo[] shallow = mx.getThreadInfo(ids, false, false, 8);
            check("falseFlagOmitsMonitors",
                    Arrays.stream(shallow).allMatch(x ->
                            x != null && x.getLockedMonitors().length == 0));
            check("falseFlagOmitsSynchronizers",
                    Arrays.stream(shallow).allMatch(x ->
                            x != null && x.getLockedSynchronizers().length == 0));
            check("maxDepthBoundsStack",
                    Arrays.stream(shallow).allMatch(x ->
                            x.getStackTrace().length <= 8));
            ThreadInfo noStack = mx.getThreadInfo(mc.getThreadId());
            check("simpleGetThreadInfoOmitsStack",
                    noStack.getStackTrace().length == 0);
            check("simpleGetThreadInfoOmitsMonitors",
                    noStack.getLockedMonitors().length == 0);
            check("simpleGetThreadInfoOmitsSynchronizers",
                    noStack.getLockedSynchronizers().length == 0);
            check("noDeadlock", mx.findDeadlockedThreads() == null);
            check("noMonitorDeadlock",
                    mx.findMonitorDeadlockedThreads() == null);

            MBeanServer platform = ManagementFactory.getPlatformMBeanServer();
            ObjectName threading = new ObjectName(
                    ManagementFactory.THREAD_MXBEAN_NAME);
            Object raw = platform.invoke(threading, "getThreadInfo",
                    new Object[]{ids, Boolean.TRUE, Boolean.TRUE},
                    new String[]{"[J", "boolean", "boolean"});
            check("rawMxbeanReturnsCompositeArray",
                    raw instanceof CompositeData[]);
            CompositeData[] rawRows = (CompositeData[]) raw;
            check("rawArrayHasFourEntries", rawRows.length == 4);
            check("rawWaiterLockComposite",
                    rawRows[1].get("lockInfo") instanceof CompositeData);
            LockInfo fromWaiter = LockInfo.from(
                    (CompositeData) rawRows[1].get("lockInfo"));
            check("lockInfoFromCompositeData",
                    fromWaiter.getIdentityHashCode()
                            == System.identityHashCode(MONITOR));
            check("rawMonitorArrayIsComposite",
                    rawRows[0].get("lockedMonitors")
                            instanceof CompositeData[]);
            MonitorInfo fromMonitor = Arrays.stream(
                    (CompositeData[]) rawRows[0].get("lockedMonitors"))
                    .map(MonitorInfo::from)
                    .filter(x -> x.getIdentityHashCode()
                            == System.identityHashCode(MONITOR))
                    .findFirst().orElseThrow();
            check("monitorInfoFromCompositeData",
                    fromMonitor.getClassName().equals("java.lang.Object"));
            check("rawSynchronizerArrayIsComposite",
                    rawRows[2].get("lockedSynchronizers")
                            instanceof CompositeData[]);
            check("synchronizerLockInfoFromCompositeData",
                    Arrays.stream((CompositeData[])
                            rawRows[2].get("lockedSynchronizers"))
                        .map(LockInfo::from)
                        .anyMatch(x -> x.getClassName().equals(owned.getClassName())
                                && x.getIdentityHashCode()
                                        == owned.getIdentityHashCode()));
            check("threadInfoFromCompositeData",
                    ThreadInfo.from(rawRows[1]).getLockOwnerId()
                            == mo.getThreadId());
            check("lockInfoFromNull", LockInfo.from(null) == null);
            check("monitorInfoFromNull", MonitorInfo.from(null) == null);
            check("threadInfoFromNull", ThreadInfo.from(null) == null);

            LockInfo synthetic = new LockInfo("demo.TestLock", 0x2a);
            check("syntheticLockClass",
                    synthetic.getClassName().equals("demo.TestLock"));
            check("syntheticLockIdentity", synthetic.getIdentityHashCode() == 42);
            check("syntheticLockToString",
                    synthetic.toString().equals("demo.TestLock@2a"));
            MonitorInfo noFrame = new MonitorInfo("demo.Monitor", 99, -1, null);
            check("missingFrameIsNull", noFrame.getLockedStackFrame() == null);
            check("missingFrameDepthIsNegative",
                    noFrame.getLockedStackDepth() < 0);
            boolean badFrameRejected = false;
            try {
                new MonitorInfo("demo.Bad", 8, 1, null);
            } catch (IllegalArgumentException expected) {
                badFrameRejected = true;
            }
            check("invalidFrameRejected", badFrameRejected);

            System.out.println("monitorOwner=demo-monitor-owner");
            System.out.println("monitorContender=BLOCKED");
            System.out.println("ownableOwner=demo-reentrant-owner");
            System.out.println("ownableContender=WAITING");
        } finally {
            monitorRelease.countDown();
            reentrantRelease.countDown();
            for (Thread t : new Thread[]{monitorOwner, monitorContender,
                    reentrantOwner, reentrantContender}) {
                if (t.getState() != Thread.State.NEW) join(t);
            }
            check("allDemoThreadsFinished",
                    !monitorOwner.isAlive() && !monitorContender.isAlive()
                    && !reentrantOwner.isAlive() && !reentrantContender.isAlive());
            check("monitorEventuallyEntered", monitorEntered.get());
            check("reentrantEventuallyEntered", reentrantEntered.get());
        }
    }
}
```

### 11.3. Compiling and Running

Save the entire source above to a file named **`ThreadLockInfoDemo.java`**. Only JDK 17+ is required:

```bash
javac --release 17 ThreadLockInfoDemo.java
java ThreadLockInfoDemo
```

No Maven, Spring, external libraries, network, remote JMX, or new ports are needed. The program uses the built-in `java.management` module. In a project with `module-info.java`, you need:

```java
module demo.threadlocks {
    requires java.management;
}
```

This is a **snippet for a separate `module-info.java` file**; do not place it alongside `ThreadLockInfoDemo.java` when running as a classpath example. A custom `jlink` runtime must include the `java.management` module if the application needs `ThreadMXBean`.

### 11.4. Exact Stdout on OpenJDK 24

```text
monitorSupport=true
synchronizerSupport=true
platformThreadsCaptured=true
distinctThreadIds=true
monitorContenderBlocked=true
monitorNotEnteredYet=true
monitorWaitLockPresent=true
monitorWaitClassName=true
monitorWaitIdentity=true
monitorWaitOwnerId=true
monitorWaitOwnerName=true
monitorWaitLockName=true
monitorOwnerHoldsLock=true
monitorInfoIsLockInfo=true
monitorStackDepthValid=true
monitorFrameMatchesStack=true
monitorClassName=true
monitorIdentityHash=true
monitorOwnerStackVisible=true
reentrantContenderWaiting=true
reentrantNotEnteredYet=true
reentrantWaitLockPresent=true
reentrantWaitOwnerId=true
reentrantWaitOwnerName=true
ownableLockVisible=true
ownableLockMatchesWaiter=true
ownableLockType=true
ownableClassNotAssumedToBePublicLock=true
ownerNotHoldingFixtureMonitor=true
getThreadInfoPreservesIdOrder=true
getThreadInfoIncludesMonitor=true
getThreadInfoIncludesSynchronizer=true
falseFlagOmitsMonitors=true
falseFlagOmitsSynchronizers=true
maxDepthBoundsStack=true
simpleGetThreadInfoOmitsStack=true
simpleGetThreadInfoOmitsMonitors=true
simpleGetThreadInfoOmitsSynchronizers=true
noDeadlock=true
noMonitorDeadlock=true
rawMxbeanReturnsCompositeArray=true
rawArrayHasFourEntries=true
rawWaiterLockComposite=true
lockInfoFromCompositeData=true
rawMonitorArrayIsComposite=true
monitorInfoFromCompositeData=true
rawSynchronizerArrayIsComposite=true
synchronizerLockInfoFromCompositeData=true
threadInfoFromCompositeData=true
lockInfoFromNull=true
monitorInfoFromNull=true
threadInfoFromNull=true
syntheticLockClass=true
syntheticLockIdentity=true
syntheticLockToString=true
missingFrameIsNull=true
missingFrameDepthIsNegative=true
invalidFrameRejected=true
monitorOwner=demo-monitor-owner
monitorContender=BLOCKED
ownableOwner=demo-reentrant-owner
ownableContender=WAITING
allDemoThreadsFinished=true
monitorEventuallyEntered=true
reentrantEventuallyEntered=true
```

**61/61 guarded assertions PASS**, along with 4 fixed state/label output lines. `check(name, ok)` throws `AssertionError` if the condition is false; it only prints `name=true` when true. The run was compiled with `javac --release 17` and executed with OpenJDK 24 on Windows. All four threads terminated normally after `countDown()`/`join()`, with no background thread exceptions. Test files/classes were placed in a temporary directory and cleaned up without modifying the repository.

### 11.5. Why Does Stdout Omit Specific IDs or `identityHashCode` Values?

- Thread IDs and identity hash codes depend on the JVM/process and are non-deterministic.
- The code verifies the right relationships: matching class/hash between waiter and monitor owner, correct owner ID, and matching stack frame.
- The example prints only deterministic values such as names, observed states, and assertion results.
- On different environments, the `ReentrantLock` waiter's thread state may vary due to timing details; this is a **tested fixture**, not a scheduler specification across all JVMs.
- Do not rely on JMX `dumpAllThreads` ordering to select threads: select by name, then construct an explicitly ordered array of IDs.

### 11.6. Meaning of the 61 Checks by Group

| Group | Sample assertions | Evidence |
| --- | --- | --- |
| Provider capabilities | `monitorSupport`, `synchronizerSupport` | Test JVM supports monitor and ownable synchronizer stats |
| Thread selection | `platformThreadsCaptured`, `distinctThreadIds` | Selects the exact four platform threads |
| Monitor contender | `monitorContenderBlocked`, `monitorWaitClassName`, `monitorWaitIdentity` | Waiter is waiting on the exact `Object` monitor |
| Owner identity | `monitorWaitOwnerId`, `monitorWaitOwnerName`, `monitorWaitLockName` | Links waiter to owner |
| Owner monitor | `monitorOwnerHoldsLock`, `monitorInfoIsLockInfo` | `MonitorInfo` describes the lock held by the owner |
| Stack acquisition | `monitorStackDepthValid`, `monitorFrameMatchesStack` | `lockedStackDepth` is an index into the same snapshot's stack |
| Ownable | `reentrantContenderWaiting`, `ownableLockMatchesWaiter`, `ownableLockType` | `ReentrantLock` is represented by the implementation's ownable synchronizer |
| Snapshot flags | `getThreadInfoIncludesMonitor`, `falseFlagOmitsMonitors` | Flags control whether owned locks are snapshotted |
| Shallow info | `simpleGetThreadInfoOmitsStack`, `maxDepthBoundsStack` | Overloads and stack bounds |
| Deadlock | `noDeadlock`, `noMonitorDeadlock` | Controlled contention creates no deadlock cycle |
| Raw MXBean | `rawMxbeanReturnsCompositeArray`, `rawWaiterLockComposite` | Open Data MXBean mapping is accurate |
| Conversion | `lockInfoFromCompositeData`, `monitorInfoFromCompositeData`, `threadInfoFromCompositeData` | `from(CompositeData)` reconstructs objects |
| Constructor | `syntheticLockToString`, `missingFrameDepthIsNegative`, `invalidFrameRejected` | `LockInfo`/`MonitorInfo` contracts |
| Cleanup | `allDemoThreadsFinished`, `monitorEventuallyEntered`, `reentrantEventuallyEntered` | Releases locks and joins cleanly |

## 12. Diagnosing Lock Contention in Real Applications

### Step 1 — Determine the Thread Scope to Inspect

Does the application run platform threads or virtual threads? `ThreadMXBean` tracks platform threads only. Record the JDK version/runtime, `ThreadMXBean.isObjectMonitorUsageSupported()`, and `isSynchronizerUsageSupported()`.

### Step 2 — Capture with Appropriate Flags and Bounds

If you only care about specific platform thread IDs, `getThreadInfo(ids, true, true, maxDepth)` reduces scope compared to a full-JVM dump. If you need to discover the owner of an unknown waiter, dump relevant threads and follow `getLockOwnerId()`. For large apps, avoid continuous deep dumps on hot paths; use targeted sampling during diagnostics.

### Step 3 — Trace the Wait Chain

For each `ThreadInfo`:
1. Record `getThreadName`/`getThreadId`/`getThreadState`.
2. Check `getLockInfo()`: which lock is it waiting on?
3. Check `getLockOwnerId`/`getLockOwnerName`: who holds it, and is an owner known?
4. Locate the owner's `ThreadInfo` in the same snapshot by ID.
5. Correlate the monitor in `getLockedMonitors` or the synchronizer in `getLockedSynchronizers`, combining class/hash + stack.
6. Inspect both waiter and owner stacks to identify the code path and blocking primitive.
7. Repeat if the owner is waiting on yet another lock; check for cycles to distinguish deadlock from a finite chain.
8. Compare multiple snapshots over time; prioritize repeated evidence over a single instantaneous stack.

### Step 4 — Distinguish a Stuck Holder from a Deadlock

If an owner is waiting on external I/O or a latch that a controller will release, that may be a **prolonged lock hold** rather than a lock-cycle deadlock. If there is a cycle of 2+ owners-waiters, `findDeadlockedThreads` can detect it (scoped to platform monitors/ownable syncs only). Review traces before changing code.

### Step 5 — Fix in Source Code, Not via MXBean

Typical fixes include:
- Shrinking critical sections.
- Avoiding remote I/O or blocking operations while holding a monitor.
- Enforcing consistent lock ordering.
- Designing timeouts/cancellation with appropriate APIs instead of "force-unlocking" an owner from another thread.
- With `ReentrantLock`, ensuring `try`/`finally` after `lock`.
- Limiting coarse-grained global monitors for workloads with high concurrency.
- If the output only reflects parked virtual threads, use more suitable tooling rather than blaming a platform thread as the culprit.

## 13. Common Troubleshooting Cases

| Symptom | Likely cause | Verification / resolution |
| --- | --- | --- |
| `getLockedMonitors()` is empty even with `synchronized` | Called an overload that does not request monitors, or snapshot at another instant | Pass `true` flag if supported |
| `getLockedSynchronizers()` is empty with `ReentrantLock` | Flag `false`, JVM unsupported, or not held at snapshot time | Check `isSynchronizerUsageSupported` + `true` |
| `getLockInfo() == null` | Thread is not blocked/waiting as defined | Inspect state and stack |
| `getLockOwnerId() == -1` | No identifiable owner | Do not guess or assign an ID |
| Many `BLOCKED` threads | Monitor contention | Compare owners/stacks; do not jump to deadlock |
| `WAITING` with unclear lock owner | Park / Condition / `Object.wait` | Read stack, blocker, and primitive semantics |
| ClassName is `ReentrantLock$NonfairSync` | Internal AQS lock object | Match class + identity between waiter and owner, not wrapper |
| `ReentrantLock` hash differs from `LockInfo` | Comparing two different objects | Use the synchronizer's actual `LockInfo` |
| Negative `MonitorInfo` depth | No acquisition frame available | Accept `null` frame; check stack/other data |
| Stack index mismatch | Mixing two different snapshots | Read `MonitorInfo` and stack from the same `ThreadInfo` |
| `getThreadInfo(id)` has empty stack | Default overload omits stack | Use overload with `maxDepth` |
| `getThreadInfo(ids)` contains `null` | Thread terminated or ID not a live platform thread | Handle `null` and races |
| `UnsupportedOperationException` | JVM does not support requested lock monitoring | Check capability flags |
| `findDeadlockedThreads() == null` yet app hangs | No supported lock cycle, or involves virtual threads/other waits | Inspect stacks/JFR/other diagnostics |
| Raw MXBean result is `CompositeData` | MXBean maps Java types to Open Data | Use `ThreadInfo.from`/`LockInfo.from`/`MonitorInfo.from` |
| `ClassCastException` raw result → `ThreadInfo` | Incorrect class cast on JMX result | Convert from `CompositeData` or use typed API |
| `MBeanServer.invoke` signature not found | Wrong operation name or raw Java type signature | Use `getThreadInfo` with `"[J","boolean","boolean"` |
| `ThreadInfo.toString` format changed | No text serialization guarantee | Access API fields |
| Virtual threads do not appear | `ThreadMXBean` does not support virtual threads | `jcmd Thread.dump_to_file`, JFR |
| CPU/`blockedTime` is `-1` | Monitoring disabled/unsupported | Check flags and overhead |
| Thread dump contains sensitive data | Stack traces/locks expose implementation details | Access control, sanitization, retention |
| Dumps consume high CPU/latency | Deep/full-JVM snapshots taken too frequently | Target specific IDs, bound `maxDepth`/frequency |

## 14. Practice Exercises

**Exercise 1 — Identity:** Print `className` and `Integer.toHexString(identityHashCode)` of `LockInfo` from a real waiter. Why is this value not a memory address and unusable as a global key?

**Exercise 2 — Monitor acquire frame:** Capture a monitor owner from a snapshot. Compare `monitor.getLockedStackFrame()` with `thread.getStackTrace()[monitor.getLockedStackDepth()]` when depth is valid.

**Exercise 3 — Overloads:** On the same owner thread, call `getThreadInfo(id)` and then `getThreadInfo(new long[]{id}, true, true, 64)`. Compare stack and locked monitors. Explain the "empty array" when data is not requested.

**Exercise 4 — ReentrantLock:** Add a second `ReentrantLock` and create a controlled waiter. Compare `getLockInfo` on the waiter with `getLockedSynchronizers` on the owner.

**Exercise 5 — Waiting with Condition:** Use `Condition.await` with timeout/cancellation to observe state and lock owner; distinguish condition waits from direct lock contention.

**Exercise 6 — Deadlock detector:** Use a dependency graph design (without creating an unrecoverable deadlock) and compare `findMonitorDeadlockedThreads` against `findDeadlockedThreads`. If you want an integration test with a real deadlock, run it in a **separate process** with a hard timeout and never inside a business JVM.

**Exercise 7 — Raw JMX:** Call `MBeanServer.invoke` to fetch `CompositeData[]` and verify `lockInfo`/`lockedMonitors`/`lockedSynchronizers` in the attributes.

**Exercise 8 — Mapping:** Use `MonitorInfo.from(CompositeData)` and `LockInfo.from(CompositeData)` with valid schemas; test a malformed `CompositeData` schema to observe `IllegalArgumentException`.

**Exercise 9 — `ThreadInfo.from`:** Convert a raw `CompositeData` from the Threading MXBean back to `ThreadInfo`, and compare lock owner ID and thread state with the typed `ThreadMXBean`.

**Exercise 10 — Missing owner:** Use `LockSupport.parkNanos` with a timeout to observe that a lock owner can be unidentified. Never assume every park has an owner.

**Exercise 11 — Virtual threads:** On JDK 21+, spawn test virtual threads; compare visibility between `ThreadMXBean` and `jcmd Thread.dump_to_file -format=json`. Do not bypass attach/JFR security policies.

**Exercise 12 — Safe monitoring:** Measure the overhead of `dumpAllThreads(true, true, Integer.MAX_VALUE)` with 10, 1,000, and many platform threads in a separate benchmark. Tune frequency and never run continuous dumps on the request-handling path.

**Exercise 13 — Snapshot consistency:** Take two snapshots of the same threads after the holder releases the lock. Compare each `ThreadInfo` and explain why the later snapshot may be `null` or show a different state.

**Exercise 14 — Secret handling:** Write a tool that logs only controlled thread ID/state/lock class/hash, strips stack frames containing sensitive information, and enforces a clear retention policy.

## 15. Review Questions

**1. What does `LockInfo` contain?** Class name and identity hash code of the lock object.

**2. How does `MonitorInfo` differ?** It extends `LockInfo` and adds `lockedStackDepth`/`lockedStackFrame` for an owned object monitor.

**3. Is `MonitorInfo` the lock type for `ReentrantLock`?** No; it describes a `synchronized` object monitor.

**4. Is `ThreadInfo.getLockInfo` the lock a thread is holding?** No; it is typically the lock the thread is waiting on.

**5. Does `getLockedMonitors` describe the waiter or the owner?** Monitors the thread is holding: the owner.

**6. What does `getLockedSynchronizers` describe?** Ownable synchronizers the thread holds, if this information was requested.

**7. Does `getLockOwnerId() == -1` mean thread 0 holds the lock?** No; no identifiable owner.

**8. Is the identity hash code a real memory address?** Not guaranteed.

**9. Must the hash code of a `ReentrantLock` wrapper match the `LockInfo` of its AQS sync?** No.

**10. Is `getLockedStackDepth` a Java source line number?** No, it is an index into `StackTraceElement[]`.

**11. Does a negative `MonitorInfo` depth always mean corrupted data?** No; frame information may simply be unavailable.

**12. Does `getThreadInfo(id)` fetch monitors/synchronizers?** No; the arrays are empty, and the stack is empty too.

**13. Which API retrieves both lock types?** `getThreadInfo(ids, true, true, maxDepth)` or `dumpAllThreads(true, true, maxDepth)` when supported.

**14. What does `isObjectMonitorUsageSupported` check?** Whether the JVM supports inspecting object monitor usage.

**15. What does `isSynchronizerUsageSupported` check?** Whether the JVM supports inspecting ownable synchronizers.

**16. Can `getThreadInfo` return `null` for a valid ID?** Yes, if the thread is not live, is a virtual thread, or has terminated.

**17. Does `findMonitorDeadlockedThreads` detect `ReentrantLock` deadlocks?** No; it covers monitor locks only.

**18. What does `findDeadlockedThreads` cover?** Deadlock cycles of platform threads on monitors or ownable synchronizers.

**19. Is a `BLOCKED` thread always deadlocked?** No.

**20. Does `ThreadMXBean` monitor Java 21+ virtual threads?** No, per the JDK 26 contract.

**21. Which JDK tool can dump both platform and virtual threads?** `jcmd <pid> Thread.dump_to_file` on a supported JDK.

**22. Does `Thread.dump_to_file` automatically detect deadlocks?** No.

**23. Does the raw Threading MXBean return `ThreadInfo[]` or `CompositeData[]`?** Raw MXBean mapping returns `CompositeData[]` in the example.

**24. Does `LockInfo.from` accept a `CompositeData` with an invalid schema?** It may throw `IllegalArgumentException`.

**25. Should you parse `ThreadInfo.toString()` as a stable format?** No.

**26. Should lock snapshot info be used to unlock a lock from another thread?** No.

**27. Is a `ThreadInfo` snapshot guaranteed atomic across all threads?** Do not assume so.

**28. Which Java version is the lesson's source compatible with?** `javac --release 17`; tested in practice on OpenJDK 24.

**29. Do 61/61 PASS assertions prove production readiness and impossibility of deadlock?** No; they verify the lock/monitor/JMX fixture on one runtime.

## Current Official Documentation

- [Oracle Java SE 26 — LockInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/LockInfo.html): `className`, `identityHashCode`, `toString`, `from(CompositeData)`.
- [Oracle Java SE 26 — MonitorInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/MonitorInfo.html): `lockedStackDepth`, `lockedStackFrame`, and constructor validation.
- [Oracle Java SE 26 — ThreadInfo](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadInfo.html): lock owner, blocked lock, held monitors/synchronizers, stack, and JMX mapping.
- [Oracle Java SE 26 — ThreadMXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ThreadMXBean.html): `getThreadInfo`, `dumpAllThreads`, support flags, deadlock APIs, platform-thread scope.
- [Oracle Java SE 26 — ManagementFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ManagementFactory.html): `getThreadMXBean`/`getPlatformMBeanServer` and `ObjectName`.
- [Oracle Java SE 26 — java.management module](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/module-summary.html): Java Management/JMX public APIs.
- [Oracle Java SE 26 — JMX MXBean](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/MXBean.html): Open Data mapping of `LockInfo`, `MonitorInfo`, `ThreadInfo`.
- [Oracle Java SE 26 — ReentrantLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): ownable lock, ownership, `try`/`finally`.
- [Oracle Java SE 26 — LockSupport](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): parking, blocker, and ownership caveats.
- [Oracle Java SE 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html): monitoring virtual threads, JFR, `jcmd` thread dumps.
- [Oracle Java SE 26 — jcmd](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html): `Thread.dump_to_file`, `Thread.print`, and format options.
- [Oracle Java SE 26 — CompositeData](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/javax/management/openmbean/CompositeData.html): JMX raw structured result.

**Key takeaways:** **`LockInfo`** answers "what is this lock object?", while **`MonitorInfo`** also answers "from which stack frame did the thread acquire this object monitor?". `ThreadInfo.getLockInfo()` describes the **lock being waited on**; `getLockedMonitors()`/`getLockedSynchronizers()` describe **locks being held**; `getLockOwnerId()` links the waiter to the owner when possible. Query `ThreadMXBean` with `true` flags and capability checks; remember simpler overloads can return empty lock arrays even when the thread genuinely holds locks. Never use identity hashes as addresses, never treat every `BLOCKED`/`WAITING` thread as deadlocked, and never use snapshots to drive lock control. For virtual threads, use `jcmd Thread.dump_to_file` or JFR because `ThreadMXBean` supports platform threads only. The Java 17+ program ran in practice with **61/61 checks PASS**, no deadlocks, and clean cleanup.
