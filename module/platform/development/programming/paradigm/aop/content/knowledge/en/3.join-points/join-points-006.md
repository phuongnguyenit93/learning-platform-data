# Lock and Synchronization Points When Supported in AOP

Multithreaded programs often contain sections requiring **mutual exclusion**, protecting shared state, or coordinating execution order. When you want to record lock wait times, detect synchronized regions running too long, or audit contention points, you might ask from an **Aspect-Oriented Programming (AOP)** perspective: can moments related to locking be treated as **join points** for an aspect to advise?

The answer is **yes, if the join point model and AOP implementation mechanism genuinely support them**. Not every AOP system sees monitor acquisition/release, and observing a synchronized method call does not equate to accurately observing each individual lock acquisition/release event. This lesson analyzes the observable points, their meanings, how to select points, context binding, recording metrics, and safety limits.

## 1. Review: Join Points Depend on the Implementation Mechanism

In AOP:

- **Join point:** a location or execution event where an AOP mechanism allows attaching additional behavior.
- **Pointcut:** selects the set of join points matching a rule.
- **Advice:** runs when a corresponding join point is selected, capable of reading context and performing behavior before, after, or around depending on mechanism capabilities.
- **Weaving:** combining aspect behavior with the program; this can happen at different times and via different techniques.

One AOP model may only support intercepting calls through a proxy object. Another model may transform code or bytecode to see points deeper inside methods. Consequently, two mechanisms using the same term "aspect" **do not necessarily share the same set of interceptable points**.

For locks, this is the decisive difference: **lock acquisition and release typically occur inside method bodies**, outside the observation scope of a mechanism that only intercepts calls at object boundaries.

## 2. Which Mechanisms Are "Locks" in Java?

To avoid confusing a join point with a specific synchronization behavior, distinguish at least two groups of Java mechanisms.

### 2.1 Monitors Tied to `synchronized`

Every Java object is associated with a monitor. A thread entering a `synchronized (lockObject)` region must acquire the object's monitor; upon exiting that region, the monitor is released, including when exiting due to an exception.

~~~java
private final Object gate = new Object();

void update() {
    synchronized (gate) {
        // Region protected by gate's monitor
    }
}
~~~

This is an **illustrative code snippet inside a class**, not a standalone program. For a non-static `synchronized` method, the monitor relates to `this`; for a `static synchronized` method, the monitor relates to that class's `Class` object.

At the JVM implementation level, `synchronized` blocks are typically represented via `monitorenter` and `monitorexit` instructions in bytecode, whereas a method declared `synchronized` can express synchronization via a method flag. **Do not assume a mechanism that only scans for `monitorenter` instructions covers `synchronized` methods as well.**

Java monitors are **reentrant**: the same thread can re-acquire a monitor it already holds. Every acquisition must pair with a release; one release in a nested block does not necessarily free the monitor completely if the thread still holds outer lock levels.

### 2.2 Explicit Locks via API

Java also provides explicit lock tools, such as `ReentrantLock` in `java.util.concurrent.locks`:

~~~java
lock.lock();
try {
    // Protected region
} finally {
    lock.unlock();
}
~~~

This is also an **illustrative snippet**, assuming `lock` is initialized. Calling `lock()`, `tryLock()`, and `unlock()` are **API method calls**. They are not identical to intrinsic monitor events of `synchronized`. An AOP mechanism that observes certain API calls does not automatically observe when a monitor is acquired or released; the converse holds too.

In particular, `tryLock()` can return `false`, meaning **the lock was not acquired**. With `lockInterruptibly()` or `tryLock(timeout, unit)`, there are also interruption or timeout paths. Distinguish **having called a lock API** from **actually owning the lock**.

## 3. Lock/Synchronization Points of Interest

Depending on mechanism support, an observation model may distinguish several events:

| Conceptual point/event | Meaning | What to check |
| --- | --- | --- |
| **Begin lock acquisition attempt** | Thread prepares to try obtaining entry into the protected region | Can wait time be measured starting here? |
| **Lock acquired successfully** | Thread obtained permission to execute inside the protected region | Was it truly acquired, or was `lock()` merely called? |
| **Inside synchronized region** | Executing code while a lock is held | Measure protected region duration and detect slow operations |
| **About to release lock** | Thread is about to exit the protected scope or call release | Does advice add expensive work inside the lock? |
| **Lock released / region exited** | One release step completed | Under reentrancy, is the lock completely free yet? |
| **Failed to acquire / interrupted** | An acquisition attempt did not succeed | Do not misrecord as owned and do not wrongly call unlock |
| **Waiting for synchronization signal** | Thread pauses and waits on a condition | May release and re-acquire the lock; do not confuse with initial lock wait |

**This is a semantic analysis table**, not a catalog of join points supported by every AOP engine. Some mechanisms may expose events close to monitor operations; some only observe method calls or explicitly wrapped code; some do not provide the needed point kind at all.

For monitors, "begin waiting", "acquired", "begin leaving", and "released" are not necessarily four independent join points in an API. Do not invent pointcut expressions like `lock(...)` or `unlock(...)` and claim they are universal AOP syntax.

## 4. Two Axes to Separate: Execution Point and Synchronization State

A **join point** only describes a location where the mechanism can intervene. **Lock state** is the runtime truth about ownership or waiting for a resource.

For example, if intercepting calls to `lock.lock()`:

1. **Before-call** advice runs when the call is about to start; at this moment the thread may not hold the lock yet.
2. The body of `lock()` may wait for another thread to release the lock.
3. **After-returning** advice runs after `lock()` returns normally; for `ReentrantLock.lock()`, normal return happens once the thread has acquired the lock.
4. For `tryLock()`, **after returning does not mean the lock was acquired**; you must inspect the returned boolean value.
5. For `unlock()`, distinguish "about to call", "finished calling", and **remaining hold count**; completing one `unlock()` on a reentrant lock does not necessarily open it to other threads.

Similarly, if intercepting execution of a **`synchronized` method**, how the scope wrapped by advice compares to when the JVM acquires/releases the monitor depends on where advice is woven. You cannot infer from a join point kind's name alone that a measurement includes lock wait time.

### 4.1 Four Important Milestones for a Monitor Region

~~~text
Thread requests entry into synchronized region
               |
          [May have to wait]
               |
          ACQUIRE MONITOR
               |
       Run protected block
               |
       LEAVE SYNCHRONIZED REGION
               |
          RELEASE MONITOR
               |
         Continue execution
~~~

How to read timings:

- **Lock wait time (acquisition wait):** from attempting to acquire until acquired. Can be near zero when uncontended.
- **Lock hold time:** from acquired until released. Includes code running inside the protected region plus any waiting that genuinely happens while still holding the lock.
- **Total operation time:** may include other steps before/after the lock region; not identical to either measurement above.

The "acquired" milestone must lie **after** the acquisition succeeds. The "released" milestone must lie **after** the corresponding release completes. If the AOP system only intervenes on the outer method, you can measure *method* latency, yet you must not label that number **exact monitor wait time** without proving the measurement boundaries.

## 5. Java 17 Example: Manually Observing Lock Milestones

This example uses **manually placed hooks** to explain milestone meanings, not an AOP mechanism automatically inserting advice into bytecode. It shows the places a sufficiently capable interception tool *might* wish to observe.

Create file `LockPointsDemo.java`:

~~~java
import java.util.concurrent.locks.ReentrantLock;

public class LockPointsDemo {
    private final Object monitor = new Object();
    private final ReentrantLock explicitLock = new ReentrantLock();
    private int counter;

    void updateWithMonitor() {
        System.out.println("MONITOR attempt");
        try {
            synchronized (monitor) {
                System.out.println("MONITOR acquired");
                try {
                    counter++;
                    System.out.println("MONITOR body=" + counter);
                } finally {
                    System.out.println("MONITOR leaving-body");
                }
            }
        } finally {
            System.out.println("MONITOR region-finished");
        }
    }

    void updateWithExplicitLock() {
        System.out.println("LOCK attempt");
        explicitLock.lock();
        System.out.println("LOCK acquired");
        try {
            counter++;
            System.out.println("LOCK body=" + counter);
        } finally {
            System.out.println("LOCK before-unlock");
            explicitLock.unlock();
            System.out.println("LOCK after-unlock");
        }
    }

    public static void main(String[] args) {
        LockPointsDemo demo = new LockPointsDemo();
        demo.updateWithMonitor();
        demo.updateWithExplicitLock();
        System.out.println("RESULT " + demo.counter);
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac LockPointsDemo.java
java LockPointsDemo
~~~

Exact stdout of this single-threaded program:

~~~text
MONITOR attempt
MONITOR acquired
MONITOR body=1
MONITOR leaving-body
MONITOR region-finished
LOCK attempt
LOCK acquired
LOCK body=2
LOCK before-unlock
LOCK after-unlock
RESULT 2
~~~

**Explanation of milestones:**

- `MONITOR attempt` runs **before** the `synchronized` block; it does not assert the lock has been acquired.
- `MONITOR acquired` runs **inside** the block after the JVM has successfully acquired the monitor.
- `MONITOR leaving-body` runs in `finally` **still inside the monitor region**, before the JVM exits the block.
- `MONITOR region-finished` belongs to the `finally` outside the block. In the example, `monitor` is always non-null, so once the region is entered, exiting the block (even on an error in the body) releases that lock level before running this outer `finally`.
- `LOCK attempt` is the milestone before calling `lock()`; `LOCK acquired` runs when the call returns normally.
- `LOCK before-unlock` is the milestone while the thread still holds the lock; `LOCK after-unlock` lies after `unlock()` completes normally.
- `RESULT 2` shows both counter increments, and does not prove an AOP tool intervened.

The example has only **one thread**, so it does not simulate contention. It prioritizes presenting milestone ordering clearly. When multiple threads are added, log order across threads depends on scheduling, timings vary, and excessive logging inside the lock region can alter the very phenomenon being observed.

## 6. If Lock Join Points Are Supported, What Does an Aspect Do?

The table below separates three AOP responsibilities from the synchronization mechanism:

| AOP responsibility | Question | Example applied to locks |
| --- | --- | --- |
| **Point selection (pointcut)** | Which locations to observe? | Points attempting to acquire or release locks in monitored components |
| **Context binding** | Which data does advice receive? | Operation kind, code location info, observational lock identifier, thread involved, timestamp |
| **Advice** | What to do at selected points? | Start/stop timers, increment contention counters, emit warning if lock region runs too long |
| **Weaving** | How to integrate handling? | Mechanism compatible with desired join points: call wrapping, code transformation, or suitable observation tools |

Example policy described *in conceptual pseudocode*, not valid pointcuts for every tool:

~~~text
when attemptAcquire(lock):
    startWaitTimer(currentOperation, lock)

when acquired(lock):
    stopWaitTimer(currentOperation, lock)
    startHoldTimer(currentOperation, lock)

when releaseCompleted(lock):
    stopHoldTimer(currentOperation, lock)
~~~

The model above is valid only if the system genuinely provides all these events with the stated ordering, pairing, and semantics. With reentrant locks, a thread can acquire the same lock multiple times; a naive pair of timestamps can **miscount hold time** if nesting depth is not tracked. For failed acquisitions, no "acquired" event may be emitted; for `tryLock` returning `false`, end the attempt without starting a hold timer.

Do not put ultra-high-cardinality data such as the identity of every lock object into public metric labels by default: label counts can explode. A system should have sampling, grouping, and state-cleanup strategies tied to measurement lifecycles.

## 7. When Monitor Join Points Are Not Supported: What Can Still Be Observed?

If the AOP mechanism only intercepts calls via interfaces or methods, you can still:

- Measure total processing time of a method, even if it uses `synchronized` or explicit locks internally.
- Track calls to a lock API *if* those calls cross the mechanism's interception point.
- Explicitly place lock operations inside an application wrapper, placing hooks before and after acquiring/releasing locks.
- Use independent runtime observability or thread-analysis tools when deeper contention diagnosis is needed.

However, state accurately **what is being measured**. Timing `service.update()` is not automatically timing lock wait; timing `lock()` does not automatically cover `synchronized`; counting `unlock()` calls does not necessarily count how many times the lock became free.

Specifically, `synchronized` is a synchronization construct with language/JVM semantics. A proxy outside a method cannot automatically "look inside" every monitor operation across nested blocks. Observing those operations directly requires capability at the right level—such as instrumenting code or bytecode at the exact locations; **being able to observe runtime events** is also not equivalent to **being able to execute arbitrary advice at those events**.

An AOP API might even define constant names or structures describing lock events while the tool version in use still lacks corresponding selection rules or weaving. Therefore check **the list of supported join points in the actual version and deployment mode**, rather than inferring from API names.

## 8. Advanced Cases Requiring Special Attention

### 8.1 Reentrancy and Acquisition/Release Balance

With `synchronized` and `ReentrantLock`, the same thread can re-enter a lock it already holds. The "held" state does not necessarily transition to "unheld" after *one* region exit in the same nested chain.

A statistics aspect must understand ownership-counter semantics or track nested acquisition/release pairs. Counting every "release" as fully unlocking will skew hold-time reports and contention counts.

### 8.2 `wait`, `notify`, and `Condition.await`

`Object.wait()` makes a thread temporarily release the monitor of **the waited-on object**, wait, and re-acquire that monitor before continuing. `notify()` or `notifyAll()` wakes waiting threads per monitor rules but **does not immediately release the calling thread's monitor**.

With `Condition.await()` tied to a matching lock, waiting normally involves releasing and re-acquiring the lock per the condition contract. Thus, measuring "how long a method segment ran" cannot assume all of that time was "lock hold time". Accurate calculation requires knowing which wait phases temporarily release the lock.

### 8.3 Failed Acquisition, Timeout, Interrupt

For explicit locks:

- `tryLock()` can return `false`; never call `unlock()` when that attempt did not acquire the lock.
- `tryLock(timeout, unit)` can fail due to timeout or throw `InterruptedException`.
- `lockInterruptibly()` can be interrupted while waiting; `lock()` has different interrupt-response semantics.

Advice must accurately represent each outcome branch. Statistics for "attempt", "acquired", "failed", and "released" are distinct quantities and must not be blindly added/subtracted while ignoring reentrancy and abnormal exits.

### 8.4 Avoid Introducing New Contention Inside Advice

Advice running at lock points might perform synchronous logging, acquire secondary locks, send network data, or allocate memory. That lengthens lock hold regions and can create lock cycles leading to deadlock. In particular, never casually acquire a second lock inside advice running while the first lock is still held: differing lock orders across threads can cause deadlock.

Prefer short event collection, bounded overhead, monotonic clocks, asynchronous export where appropriate, and avoiding repeated dependency on the instrumented point itself. Guard against **advice re-triggering itself** if logging or metrics operations also match the pointcut.

### 8.5 Intervention Must Not Break Synchronization Semantics

AOP can be used to observe or coordinate policies, yet writing advice is never proof that a program is properly synchronized. Protected code must still use valid locks and design principles. Never casually move `unlock` to a different thread for an owner-bound lock, skip `finally` branches, swap lock acquisition order, or invoke business logic multiple times without understanding the consequences.

Releasing and re-acquiring locks also relates to **memory relationships** across threads. Visibility guarantees come from language/library synchronization semantics; logging a join point neither creates nor replaces those guarantees.

## 9. Distinguishing Quantities in Performance Analysis

| Quantity | Which milestones are needed? | Must not be confused with |
| --- | --- | --- |
| **Attempt** count | Each request/attempt | Successful acquisition count |
| **Successful acquisition** count | Valid acquisition outcomes | Distinct thread count or times lock became free |
| **Wait time** | From attempt to acquired or failed finish | Total protected region execution time |
| **Hold time** | From acquired to matching release, accounting for nesting/condition waits | Actual CPU time used |
| **Operation latency** | Start/end business milestones | Contention time alone |
| **Timeout/interrupt** count | Corresponding outcome branches | A lock release |

**Inference example:** an operation takes 120 ms, of which 80 ms is waiting for the lock, 35 ms is inside the lock region, and 5 ms is outside. Placing around advice solely on the method may show roughly 120 ms, yet cannot separate 80/35/5 ms without the corresponding lock milestones. Conversely, measuring right inside `synchronized` happens after waiting for the monitor; that measurement misses the 80 ms wait before entry.

The numbers in this scenario are **hypothetical values illustrating how to interpret metrics**, not output from a specific benchmark program.

## 10. Common Misunderstandings

1. **"Having advice for methods automatically gives advice for monitors."** False. Call/method boundaries and monitor operations are different point kinds; support must be verified.
2. **"Seeing `lock()` called means the lock is held."** False before the call finishes; with `tryLock` you must also inspect the `true/false` result.
3. **"Seeing `unlock()` means the lock is completely free."** False under reentrancy if the hold count remains positive.
4. **"After `notify()`, the calling thread has released the monitor."** False; signaling does not end the monitor-holding region by itself.
5. **"`finally` inside `synchronized` runs after releasing the monitor."** False: it sits inside the synchronized region; only after leaving the block does that block's release occur.
6. **"Any measurement around a method can measure contention."** False without pre/post acquisition milestones or visibility into inner locks.
7. **"Adding timing/logging advice does not affect contention."** False: advice itself adds duration and sometimes acquires additional locks.
8. **"A lock pointcut kind exists in every AOP system."** False. Events and syntax depend on the join point model, tool, and version.

## 11. Testing the Right Scope and Semantics

When designing lock-observation aspects, verify:

- **Support availability:** does the exact join point kind exist and is weaving permitted in the active mode? Does it cover `synchronized` blocks, `synchronized` methods, and explicit locks?
- **Success path:** attempt → acquired → release are recorded in proper order per real acquisition.
- **Failure path:** timeouts, `false`, interrupts, and exceptions are never misrecorded as acquired.
- **Nested path:** the same thread re-acquiring a lock multiple times does not make the probe mark "lock completely free" too early.
- **Condition-wait path:** `wait`/`await` can temporarily alter ownership; hold-time measurements must handle it appropriately.
- **Safety:** advice does not acquire extra locks causing deadlock, alter business outcomes/exceptions, or retain context data longer than needed.
- **Measurability:** overhead is low and clear; under real contention, metrics reflect the exact stated quantities.

A test that merely sees "LOCK acquired" in logs is not enough. Verify the log point truly sits **after acquisition**, the same thread owns the right lock, and all failure paths are reflected faithfully.

## 12. Thought Exercise

A team wants an alert whenever "any `synchronized` region holds a monitor for more than 50 ms". The current AOP tool only wraps calls to public methods.

**Question 1 — Is there enough information?** No. Timing an entire method does not isolate `synchronized` regions; a method may contain multiple synchronized blocks or wait for the monitor before entering a block.

**Question 2 — What capability is needed?** Observing monitor acquisition and release milestones (or reliable hooks right at the boundaries), pairing milestones properly, and accounting for nesting or condition waits.

**Question 3 — What if the tool does not support it?** Critical regions can be instrumented explicitly, scoped wrappers can be used around explicit locks, or appropriate runtime diagnostic tools can be used. Rename the metric if only total method latency can be measured.

**Question 4 — Should a network log be sent right before releasing the monitor?** No. That extends lock hold time and can create secondary contention. Collecting minimal metrics at the probe and processing them outside the hot critical section is usually the better approach.

**Takeaway:** lock and synchronization points become **advisable join points** only when the AOP model explicitly supports them. During analysis, separate **attempting to acquire**, **acquired successfully**, **holding**, **releasing**, **failed attempt**, and **condition waiting**. Doing so helps aspects measure the right events, preserve lock semantics, and avoid introducing new hazards into multithreaded programs.

## Technical References

- [Java SE 17, JLS §14.19 — `synchronized` statement](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.19)
- [Java SE 17, JLS §17.1 — Synchronization](https://docs.oracle.com/javase/specs/jls/se17/html/jls-17.html#jls-17.1)
- [Java SE 17 — `ReentrantLock` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html)
- [AspectJ Programming Guide — Join Points and Pointcuts](https://eclipse.dev/aspectj/doc/latest/progguide/language.html) (reference on join point models; syntax and support must be verified against the tool in use).