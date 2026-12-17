# Locking in HotSpot and Implementation Changes Across Versions

From Java's perspective, `synchronized` has a stable semantic contract: at any time, only one thread owns the monitor of the same object; monitors are reentrant; an unlock operation creates a happens-before relationship with the subsequent successful lock on the same monitor. However, how HotSpot implements that contract has evolved across JDK releases.

In HotSpot, a lock is not always a full monitor structure allocated the moment a program enters `synchronized`. The JVM can use a lightweight locking path for uncontended cases, then transition to an inflated monitor when it needs to manage contention, `wait`/`notify`, or more complex state. How lock state is encoded in the object header and how threads track held locks have also changed.

This lesson distinguishes **Java's monitor semantics** from **HotSpot's internal locking mechanisms**, explaining biased locking, legacy stack locking, lightweight locking, monitor inflation, and key changes from JDK 15 through JDK 24. This is HotSpot implementation knowledge; other JVMs may use different mechanisms while adhering to the same Java specification.

## 1. Java's Locking Contract Does Not Depend on HotSpot's Implementation

Every Java object can be used as a monitor. A thread entering a `synchronized` region must own the corresponding monitor; upon leaving that region, the monitor is released, even when exiting due to an exception.

~~~java
final class Inventory {
    private final Object lock = new Object();
    private int quantity;

    void add(int amount) {
        synchronized (lock) {
            quantity += amount;
        }
    }

    int currentQuantity() {
        synchronized (lock) {
            return quantity;
        }
    }
}
~~~

Both methods use the same `lock` object, so reads and writes of `quantity` are serialized by that monitor. If they used two different lock objects, the two synchronized regions would not exclude each other.

### 1.1. Semantic Guarantees to Preserve

- **Mutual exclusion:** at any time, only one thread owns an object's monitor.
- **Reentrancy:** a thread already owning a monitor can re-enter another synchronized region using the same monitor. The JVM tracks nested entry depth and releases the monitor only after the final matching exit.
- **Visibility:** unlocking a monitor happens-before every subsequent successful lock on the same monitor under the Java Memory Model.
- **Exception safety:** the monitor is released when control leaves a synchronized block or method, even due to an exception.
- **Wait/notify:** only the thread owning the monitor may call `wait`, `notify`, or `notifyAll` on that object. `wait` temporarily releases the monitor and must re-acquire it before returning.

These guarantees did not change when HotSpot switched locking algorithms from biased locking to lightweight locking. Optimizations can change how locking is implemented, yet must not alter the outcomes observable by a Java program.

### 1.2. How Does Bytecode Represent `synchronized`?

For a synchronized block, the compiler typically emits `monitorenter` and `monitorexit` instructions. The compiler must also generate exception paths to guarantee the monitor is exited if code inside the block throws an exception.

~~~java
void update() {
    synchronized (lock) {
        state++;
    }
}
~~~

For a synchronized instance method or static method, the class file typically marks the method with the `ACC_SYNCHRONIZED` flag. The JVM handles acquiring and releasing the monitor when the method is called and returns.

Use `javap` to inspect the class file:

~~~shell
javac -g -d out src/com/example/Inventory.java
javap -classpath out -c -p -v com.example.Inventory
~~~

Bytecode shows that the program uses a monitor, yet does not indicate whether HotSpot will take a fast path, inflate a monitor, or use a particular lightweight lock form at runtime. That is a JVM decision based on version, configuration, and execution state.

## 2. Where Does HotSpot Manage Lock State?

HotSpot needs to know whether an object is unlocked, locked on a lightweight path, or associated with a full monitor. Part of that state information can be encoded in the **mark word** of the object header; another part resides in internal structures attached to the thread or monitor.

Conceptually, three states can be envisioned:

~~~text
Unlocked object
    |
    | thread enters synchronized
    v
Lightweight / fast-locked
    |
    | contention or full monitor state needed
    v
Inflated monitor (ObjectMonitor)
    |
    | no owner and monitor no longer needed
    v
May deflate per JVM policy
~~~

The diagram only illustrates common logical states. Encoding details, transition paths, and inflation/deflation timing vary by locking mode and HotSpot version.

### 2.1. Mark Word

In many HotSpot configurations, the mark word is part of the object header. It can store or encode information such as:

- Lock state.
- Identity hash code once generated.
- Object age for certain generational collectors.
- Information related to biased locking in versions that supported that mechanism.
- State or references related to an inflated monitor, depending on locking mode and layout.

A particular bit layout of the mark word must not be treated as a stable API. Object header layout depends on architecture, compressed class pointers, collector, locking mode, and HotSpot version. Projects changing object headers such as compact object headers also make reasoning based on fixed offsets inappropriate.

### 2.2. `ObjectMonitor`

When a full monitor is needed, HotSpot can **inflate** an object's lock state into an internal structure commonly called `ObjectMonitor`. This structure manages the owner, reentrancy count, and threads waiting or contending for the monitor.

An inflated monitor can be required for scenarios such as:

- Multiple threads contending on the same monitor.
- A thread calling `Object.wait()`, requiring placement in the wait set and temporary monitor release.
- The runtime needing a stable monitor representation for complex operations or state.
- Certain interactions with identity hash codes or other runtime requirements where the lightweight path is no longer suitable.

Not every `synchronized` entry creates an `ObjectMonitor`. HotSpot tries to keep uncontended cases on the fast path whenever possible.

## 3. Lightweight Paths and Legacy Stack Locking

Before the new lightweight locking, HotSpot used a mechanism commonly called **stack locking** or legacy lightweight locking for many uncontended cases. The idea was to store a displaced copy of the header in a lock record on the thread's stack, and then update the object's mark word to link to that lock record.

Conceptually:

1. The thread creates or uses a lock record in its stack frame.
2. The thread reads the object's current mark word.
3. If the object is in a suitable neutral state, the thread uses a compare-and-set operation to set the lock state and link to the lock record.
4. When exiting `synchronized`, the thread restores the saved header under the corresponding protocol.
5. If the fast path fails due to contention or an unsuitable state, the runtime can take the slow path and inflate a monitor.

This mechanism reduced overhead compared to always allocating a full monitor, but using the mark word to point to a stack lock record required the object header to represent additional lock state and thread relationships.

### 3.1. Reentrancy in Legacy Locking

Java permits nested `synchronized` on the same object. HotSpot must recognize that the current thread already owns the lock so it does not block itself. The legacy mechanism had to track nested entries and restore state properly on exit.

This is an implementation detail. From Java's perspective, what matters is that monitors are reentrant: if a synchronized method calls another synchronized method on the same receiver, the second call proceeds in the same thread.

~~~java
final class ReentrantExample {
    synchronized void outer() {
        inner();
    }

    synchronized void inner() {
        // The same thread re-enters the monitor of this.
    }
}
~~~

There is no need to add another lock manually to handle reentrancy; monitor semantics themselves support this scenario.

## 4. Biased Locking: Optimizing Objects Commonly Locked by One Thread

HotSpot previously included **biased locking** to optimize objects repeatedly locked by the same thread with little or no contention. Rather than performing ordinary locking operations each time, an object could be biased toward one thread. Subsequent re-entries by that thread could take a very cheap path.

This mechanism benefited certain older workloads, especially when many libraries used `synchronized` on data structures typically accessed by only one thread. However, biased locking also carried costs for managing bias, revocation, and rebiasing when other threads began using the object.

### 4.1. Bias, Revoke, and Rebias

Conceptually:

- An object is biased toward thread A.
- Thread A continues locking that object without going through the same CAS path as an ordinary lock acquisition.
- If thread B needs to lock the object, the JVM must handle the bias no longer being valid.
- The runtime may revoke the object's bias or apply a rebias/revoke policy to a group of objects based on observed behavior.

Revoking a bias can require coordinating with thread state and the runtime, so it is not always cheap. When workloads involve multiple threads sharing objects or ownership changing frequently, the benefit of biased locking diminishes.

### 4.2. Changes Across JDK 15 and JDK 18

| Version | Biased-locking change |
|---|---|
| JDKs prior to 15 | HotSpot had biased locking; in many configurations it was enabled by default after a startup delay |
| JDK 15 | JEP 374 disabled biased locking by default and deprecated related flags |
| JDK 15–17 | Some old flags could still be recognized for migration/testing, yet should not be relied upon for new configurations |
| JDK 18 | Related biased-locking options were obsoleted; the JVM warns when used and ignores them |

Since JDK 15, you should not add `-XX:+UseBiasedLocking` as a default tuning option. Since JDK 18, biased-locking flags are obsolete and are no longer a valid way to re-enable the old behavior. Consult the release notes of the exact vendor/JDK if a legacy application still passes these flags.

The reason for the change was not that `synchronized` semantics changed. It was an implementation decision to reduce the complexity and overhead of an optimization that no longer delivered broad enough gains on modern workloads.

## 5. New Lightweight Locking in HotSpot

HotSpot introduced a new fast-locking mechanism replacing legacy stack locking starting in JDK 21. This mechanism is commonly called **lightweight locking** and uses a per-thread **LockStack** structure to track objects on which the thread holds lightweight locks.

Key difference from legacy stack locking:

- Legacy stack locking placed a reference to a stack lock record into the mark word.
- The new lightweight locking marks a fast-locked state in the header via CAS while pushing the object reference onto the thread's `LockStack`.
- On unlock, the runtime uses the object state and `LockStack` to verify ownership, handle reentrancy, and update state.
- If the lightweight path cannot handle a situation, the runtime takes the slow path and may inflate a monitor.

This remains a HotSpot detail. You must not assume other JVMs use a `LockStack` or share the same mark word format.

### 5.1. Why Switch to `LockStack`?

Legacy stack locking used the object header to store a link to a lock record on the stack. This forced the mark word to change with stack addresses and increased the complexity of other operations that also needed the header.

The new lightweight locking keeps lock-ownership information in a per-thread structure while the header primarily indicates the fast-locked state. This simplifies certain object header interactions and supports other runtime developments.

This description is a conceptual model; the actual implementation also includes CAS, retries, state checks, monitor inflation handling, and architecture-specific optimizations.

### 5.2. `LockStack` Is Not the Java Stack

`LockStack` is an internal per-thread HotSpot structure tracking lightweight-locked objects. It is not the local variable array, operand stack, or Java call stack described in the JVMS.

Nor is it a `ThreadLocal` API accessible by applications. Applications should not rely on the size, layout, or contents of `LockStack` as a compatibility contract.

## 6. `LockingMode` Milestones from JDK 21 to JDK 24

In HotSpot builds that support it, the `-XX:LockingMode` flag selects how monitors are implemented. Relevant historical values include:

| Value | Mode name | Meaning |
|---:|---|---|
| 0 | `LM_MONITOR` | Uses full monitors as the primary path, rather than a lightweight fast path |
| 1 | `LM_LEGACY` | Legacy stack locking mechanism |
| 2 | `LM_LIGHTWEIGHT` | New lightweight locking mechanism with `LockStack` |

Default history on HotSpot:

| JDK | Status |
|---|---|
| JDK 21 | Lightweight locking introduced as an alternative mechanism; `LM_LEGACY` remained default |
| JDK 22 | Lightweight locking selectable via `-XX:LockingMode=2` on supported builds; legacy remained default |
| JDK 23 | Default switched from `LM_LEGACY` to `LM_LIGHTWEIGHT` |
| JDK 24 | `LockingMode`, `LM_LEGACY`, and `LM_MONITOR` deprecated; lightweight locking is the default implementation direction and expected to become the sole mode in the future |

This is HotSpot's history, not a promise for every vendor or every backport. A JDK distribution might backport changes or include different flags. Always inspect the actual values of the running runtime.

### 6.1. Checking the Locking Mode

On HotSpot, you can check flags:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

Or on a running process:

~~~shell
jcmd <pid> VM.flags -all
~~~

Look for `LockingMode` if the runtime provides this flag. On newer releases, old flags or modes may be deprecated, obsolete, or unsupported. Do not put `-XX:LockingMode=1` into long-term configuration merely to restore legacy behavior on a test JDK build.

If you need to compare the two implementations, do so in an isolated benchmark environment using a build that supports both modes, and document the exact JDK, CPU, collector, workload, and flags. Do not apply results from JDK 21 directly to JDK 24.

## 7. Monitor Inflation and Deflation

Lightweight locks fit uncontended cases or simple state. When multiple threads contend for the same monitor, or a wait set is needed, HotSpot can **inflate** the object into an `ObjectMonitor`.

A simplified model:

~~~mermaid
flowchart TD
    A["Thread enters synchronized"] --> B{"Lightweight lock succeeded?"}
    B -- "Yes" --> C["Hold lightweight lock"]
    C --> D["Exit synchronized"]
    D --> E["Fast-path unlock"]
    B -- "No" --> F["Slow path"]
    F --> G{"Can retry/spin?"}
    G -- "Yes" --> B
    G -- "No" --> H["Inflate ObjectMonitor"]
    H --> I["Manage owner and contending threads"]
    I --> J["Monitor released"]
    J --> K["May deflate when eligible"]
~~~

Inflation is a transition to the full monitor structure to handle complex state. It does not mean the program has deadlocked or hit an error. A monitor can inflate and continue operating normally.

### 7.1. Contention

Contention occurs when a thread needs a monitor that is currently owned by another thread. The waiting thread can block or be managed according to internal runtime policy.

A thread in the `BLOCKED` state in a thread dump is typically waiting to enter a monitor. If you see many threads waiting on the same object, inspect the owner and the owner's stack to identify which critical section is holding the lock for a long time.

Not every monitor inflation causes long wait times. Some runtime paths may inflate because a full monitor structure is needed even when contention is brief.

### 7.2. `wait`/`notify` Requires a Full Monitor

`Object.wait()` places the thread into the monitor's wait set and temporarily releases the monitor. When notified or awakened for another reason, the thread must re-contend for and acquire the monitor before `wait` returns.

~~~java
final class JobSignal {
    private boolean ready;

    synchronized void awaitReady() throws InterruptedException {
        while (!ready) {
            wait();
        }
    }

    synchronized void markReady() {
        ready = true;
        notifyAll();
    }
}
~~~

Always check the predicate inside a `while` loop, because `wait` can experience spurious wakeups or another thread can alter the condition before this thread re-acquires the monitor. Using `wait`/`notify` should not be reasoned about as a simple fast-lock path; the runtime must manage the wait set and corresponding monitor state.

### 7.3. Deflation

Once a monitor is no longer needed, HotSpot can deflate the monitor and return the object to a lightweight-locked or unlocked state depending on implementation. Deflation may occur according to runtime policy and at safe points.

Do not assume a monitor deflates immediately when a synchronized block exits. Observing the number of inflated monitors at a given moment is a snapshot of runtime state, not necessarily the number of locks actively experiencing contention at that exact instant.

## 8. The JIT Can Eliminate or Coarsen Locks

Beyond runtime locking mechanisms, the JIT compiler can optimize synchronized operations when it proves doing so preserves semantics.

### 8.1. Lock Elimination

If an object is used only within the scope of a single thread and does not escape, the JIT can prove no other thread accesses that monitor. When appropriate, the compiler can eliminate unnecessary lock/unlock operations.

~~~java
static int compute(int value) {
    StringBuilder builder = new StringBuilder();

    synchronized (builder) {
        builder.append(value);
        builder.append(':');
    }

    return builder.length();
}
~~~

If `builder` does not escape the method and the JIT proves no other thread can observe it, the lock can be eliminated. This illustrates an optimization capability, not a guarantee that every compiler or every run will eliminate the lock.

### 8.2. Lock Coarsening

If the same object is locked in adjacent regions and there is no point between them where releasing the lock needs to be observed, the JIT can merge those regions to reduce lock/unlock overhead.

This optimization can reduce overhead, yet also lengthens the critical section. The compiler is permitted to apply it only when preserving synchronization semantics and observable program order.

### 8.3. Do Not Alter Code Manually to Force the JIT

Do not add pointless `synchronized` blocks to "help the JIT optimize", nor remove `synchronized` just because a microbenchmark shows locking is fast. Design atomicity, visibility, and invariants correctly first; the JIT can optimize when it proves an execution path is safe.

## 9. JDK 24 and Virtual Threads: `synchronized` No Longer Pins Carriers in Common Monitor Cases

When virtual threads were introduced in JDK 21, an important limitation was that a virtual thread could be **pinned** to its carrier platform thread if it performed a blocking operation inside a `synchronized` block or method. The carrier remained occupied during the wait, reducing the number of carriers available to run other virtual threads.

JEP 491 was integrated in JDK 24 and changed HotSpot's synchronization so that virtual threads can unmount when blocking inside `synchronized` constructs. When a virtual thread yields the CPU while waiting on a monitor or an eligible operation, the carrier can be used for other virtual threads.

| Version | Behavior regarding `synchronized` and virtual threads |
|---|---|
| JDK 21–23 | Blocking while holding a monitor or waiting to enter `synchronized` can pin the virtual thread to its carrier |
| JDK 24 and later | JEP 491 removes most pinning caused by Java monitors; virtual threads can unmount in supported monitor scenarios |

This does **not** eliminate monitor contention. If thread A holds a monitor during a network call, thread B still has to wait on the same monitor. JEP 491 prevents the carrier from being held hostage merely because a virtual thread is blocked on a monitor, yet it does not shorten critical sections or allow multiple threads into a synchronized region simultaneously.

### 9.1. Remaining Pinning

JDK 24 removes pinning tied to Java monitors under JEP 491, yet that does not mean every blocking operation can unmount a virtual thread. Native/foreign calls and certain I/O or specialized runtime paths can still hold the carrier depending on version and platform.

When investigating virtual threads, use JFR events and the target JDK's documentation rather than mechanically applying pre-JDK 24 advice that every blocking operation inside `synchronized` pins the carrier.

### 9.2. Should `synchronized` Be Replaced with `ReentrantLock` After JDK 24?

Bulk replacement is unnecessary. On JDK 24, `synchronized` retains its familiar monitor semantics and no longer triggers the monitor pinning addressed by JEP 491.

`ReentrantLock` remains valuable when you need lock acquisition timeouts, multiple `Condition`s, optional fairness, or flexible lock/unlock outside lexical structure. Choose the abstraction based on synchronization requirements and readability, not on an outdated assumption about virtual-thread pinning.

## 10. Using `synchronized` Properly Regardless of Locking Mode

Several design principles remain important across all versions:

- Use a `private final` lock object if you do not need the instance's own monitor.
- Do not lock on `String` literals, wrapper objects, or public objects reachable by external code.
- Keep critical sections short and avoid network calls, database calls, or uncontrolled callbacks while holding a monitor.
- Use the same monitor for data protected by the same invariant.
- Use `while` around `wait()` and update predicates under the same monitor protocol.
- Do not use `Thread.sleep()` inside `synchronized` to wait for a condition; `sleep` does not release monitors.
- Do not assume `volatile` replaces mutual exclusion when there are read-modify-write operations or multi-field invariants.
- Do not hold locks while invoking external code if that can create lock-order cycles or re-entrant callbacks into the object.

Example of why locking on a `String` literal should be avoided:

~~~java
synchronized ("inventory") {
    // Code may contend for the same monitor with unrelated components using this literal.
}
~~~

`String` literals can be shared/interned, so unrelated code can inadvertently use the exact same object as a monitor. Use a private lock:

~~~java
private final Object inventoryLock = new Object();

void updateInventory() {
    synchronized (inventoryLock) {
        // Update protected state.
    }
}
~~~

## 11. Diagnosing Monitor Contention in HotSpot

When an application is slow, distinguish monitor contention from CPU bottlenecks, slow I/O, GC pauses, and other locks in concurrent libraries.

### 11.1. Thread Dumps

Capture a thread dump:

~~~shell
jcmd <pid> Thread.print -l
~~~

Look for:

- Threads in the `BLOCKED` state.
- `waiting to lock` or `locked` lines.
- Object monitors that many threads are waiting on.
- Stack of the thread owning the lock.
- Critical sections holding monitors too long or calling external dependencies.

A thread in `WAITING` or `TIMED_WAITING` is not automatically monitor contention. It may be parked in a queue, waiting on a condition, or sleeping on a timeout.

### 11.2. Java Flight Recorder

JFR can record monitor-related events, depending on JDK and recording settings:

- `jdk.JavaMonitorEnter`: wait time to enter a monitor when the event is recorded.
- `jdk.JavaMonitorWait`: wait activity via `Object.wait()`.
- Thread CPU load and execution samples to correlate CPU time.
- Virtual-thread pinning events on supported releases.

Create a recording:

~~~shell
jcmd <pid> JFR.start name=monitor-diagnosis settings=profile duration=120s filename=monitor-diagnosis.jfr
~~~

Once finished:

~~~shell
jfr summary monitor-diagnosis.jfr
jfr metadata monitor-diagnosis.jfr
jfr print --events jdk.JavaMonitorEnter,jdk.JavaMonitorWait monitor-diagnosis.jfr
~~~

Event names and whether they are enabled depend on JDK version and settings. Check metadata before assuming a recording file contains full events. JFR typically records monitor contention events above a threshold or per configuration; not every fast `synchronized` entry produces an event.

### 11.3. Unified Logging

HotSpot can provide logs related to monitor inflation/deflation:

~~~shell
java -Xlog:monitorinflation=info -jar service.jar
~~~

If more detail is needed, you can try debug or trace levels in a controlled environment:

~~~shell
java -Xlog:monitorinflation=debug -jar service.jar
~~~

Log levels and messages can vary across JDKs. Trace can produce large output and perturb measurements. Enable only for brief investigation windows and compare against the default state.

### 11.4. Checking Runtime Flags

~~~shell
jcmd <pid> VM.flags -all
java -XX:+PrintFlagsFinal -version
~~~

Flags such as `LockingMode` may exist or carry meaning only on certain HotSpot releases. On newer JDKs, old modes may be deprecated or obsolete. Do not assume a flag exists on every JVM just because it appears in documentation for a specific version.

## 12. Investigation Example: Many Requests Waiting on the Same Monitor

Suppose a service has a method:

~~~java
final class ReportCache {
    private final Object lock = new Object();
    private Report cached;

    Report getReport() {
        synchronized (lock) {
            if (cached == null) {
                cached = loadFromRemoteService();
            }
            return cached;
        }
    }
}
~~~

If `loadFromRemoteService()` takes several seconds, every other thread needing the lock must wait. JDK 24 may allow virtual threads waiting on the monitor to release their carriers, yet requests are still serialized by the same lock.

An investigation approach:

1. Capture thread dumps when latency spikes and identify the thread holding the monitor.
2. Check the owner's stack to see if it is waiting on network or database I/O inside `synchronized`.
3. Use JFR to measure monitor enter duration and I/O time in the same window.
4. Determine whether loading data can be moved outside the lock.
5. If preventing multiple threads from loading concurrently is required, use an in-flight state or `Future` to coordinate a single load, then publish the result via an explicit synchronization mechanism.
6. Re-benchmark throughput, p95/p99, and duplicate load counts.

A structure that separates I/O from the critical section:

~~~java
final class ReportCache {
    private final Object lock = new Object();
    private Report cached;

    Report getReport() {
        synchronized (lock) {
            if (cached != null) {
                return cached;
            }
        }

        Report loaded = loadFromRemoteService();

        synchronized (lock) {
            if (cached == null) {
                cached = loaded;
            }
            return cached;
        }
    }

    private Report loadFromRemoteService() {
        // I/O is outside the monitor.
        return new Report();
    }
}
~~~

This example avoids holding the monitor during I/O, yet allows multiple threads to load the report concurrently. If duplicate loading is unacceptable, a single-flight or cache-loader protocol is needed. Optimizing locks must preserve business semantics, not just shorten monitor hold duration.

## 13. Comparing `synchronized` and `ReentrantLock`

| Criterion | `synchronized` | `ReentrantLock` |
|---|---|---|
| Mutual exclusion semantics | Object's monitor | Separate lock object |
| Reentrant | Yes | Yes |
| Unlocking | Automatic on exiting block/method | Must call `unlock` in `finally` |
| Timeout on lock acquisition | No direct timeout API | Has `tryLock(timeout, unit)` |
| Interruptible wait on lock acquisition | Waiting on monitor has no equivalent interruptible API | `lockInterruptibly()` |
| Multiple conditions | Each monitor has one wait set | Can create multiple `Condition`s |
| Optional fairness | No fairness option | Constructor supports fairness |
| JIT/HotSpot optimizations | JVM recognizes monitor semantics directly | Has its own library/JIT optimizations, yet different structure |

There is no rule that `ReentrantLock` is always faster than `synchronized`. HotSpot optimizes uncontended monitors very well; `ReentrantLock` offers more control features at the cost of extra state and protocol. Choose by synchronization requirements first, then benchmark on real workloads.

## 14. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| `synchronized` always creates an `ObjectMonitor` immediately upon entering a block | HotSpot can use a lightweight locking path and inflate only when needed |
| The mark word has a fixed layout across all JDKs | Header and lock states depend on version, architecture, flags, and implementation |
| Biased locking is still default on newer JDKs | JDK 15 disabled by default/deprecated; JDK 18 obsoleted related flags |
| New lightweight locking is the same as legacy stack locking | The new mechanism uses a per-thread `LockStack` instead of storing a stack lock-record pointer in the mark word |
| JDK 23 changed `synchronized` semantics | JDK 23 switched the default implementation to `LM_LIGHTWEIGHT`, without changing semantics |
| Monitor inflation means deadlock | Inflation is transitioning to the full monitor structure, which can happen in normal operation |
| JDK 24 eliminates `synchronized` contention | JEP 491 addresses virtual-thread pinning due to monitors, not mutual exclusion |
| After JDK 24 there is no pinning at all | Native/foreign calls and certain runtime paths can still pin depending on JDK/platform |
| `ReentrantLock` is always faster than `synchronized` | Performance depends on workload, contention, compiler, and API requirements |
| A `BLOCKED` thread is always the root cause | You must find the owner and stack holding the monitor to see which critical section is causing the wait |

## 15. Lock Verification Process When Upgrading JDKs

When upgrading from older JDKs to newer JDKs, especially from JDK 8/11/17 to JDK 21/23/24, check:

1. **Record exact runtime details:** vendor, version, build, architecture, collector, and JVM flags.
2. **Audit legacy flags:** remove deprecated/obsolete biased-locking flags; check `LockingMode` if present.
3. **Measure representative workloads:** throughput, p95/p99, CPU, and monitor wait times.
4. **Capture thread dumps/JFR:** identify which monitors have contention and which threads hold locks.
5. **Compare under identical conditions:** same data, load, CPU quota, heap, and warmup duration.
6. **Check virtual threads:** if using JDK 21–23, determine whether blocking in `synchronized` pins carriers; on JDK 24+, verify monitor pinning is resolved while still checking native/foreign calls.
7. **Read vendor release notes:** do not assume all distributions share the same backports or flags.
8. **Do not tune from a single snapshot:** take multiple recordings or thread dumps and verify trends.
9. **Preserve semantics:** do not change lock objects, critical section scopes, or access order merely to match an old implementation.

## 16. Key Takeaways

- Java specifies monitor semantics; HotSpot is free to change internal mechanisms as long as semantics are preserved.
- `synchronized` provides mutual exclusion, reentrancy, visibility, and happens-before.
- HotSpot can use mark words, lock records, `LockStack`, and `ObjectMonitor` depending on locking mode.
- Legacy stack locking used stack lock records and linked object state via the mark word.
- Biased locking previously optimized objects mostly locked by one thread; JDK 15 disabled it by default/deprecated it, and JDK 18 obsoleted related flags.
- New lightweight locking appeared in HotSpot starting in JDK 21; JDK 23 switched the default to `LM_LIGHTWEIGHT`.
- JDK 24 deprecated `LockingMode` along with old legacy/monitor modes and moved toward lightweight locking.
- Monitor inflation transitions an object to an `ObjectMonitor` structure when needed for contention or `wait`/`notify`; inflation is not automatically an error.
- The JIT can eliminate or coarsen some locks when proven safe.
- JEP 491 in JDK 24 allows virtual threads to block in `synchronized` without holding carriers via the old monitor-pinning behavior; monitor contention still exists.
- Use thread dumps, JFR, unified logging, and `VM.flags` to analyze on the exact JDK.
- Do not replace `synchronized` wholesale or tweak locking flags based solely on a performance assumption.

When a service has many threads waiting on monitors, find the lock object and owning thread before changing locking mechanisms. During JDK upgrades, separating HotSpot implementation changes from Java semantics helps accurately assess the impact of biased locking, lightweight locking, inflation, and virtual threads.

## Version Reference Documents

- JEP 374 — Disable and Deprecate Biased Locking: https://openjdk.org/jeps/374
- JDK 15 Release Notes — Disabled Biased-locking and Deprecated Biased-locking Flags: https://www.oracle.com/java/technologies/javase/15-relnote-issues.html
- JDK 18 Release Notes — Obsoleted Biased-Locking options: https://www.oracle.com/java/technologies/javase/18-relnote-issues.html
- JDK 23 Release Notes — Change LockingMode Default from LM_LEGACY to LM_LIGHTWEIGHT: https://www.oracle.com/java/technologies/javase/23-relnote-issues.html
- JDK 24 Release Notes — Deprecate LockingMode and legacy modes: https://www.oracle.com/java/technologies/javase/24-relnote-issues.html
- JEP 491 — Synchronize Virtual Threads without Pinning: https://openjdk.org/jeps/491
