# Safepoints and the Need for JVM Internal Operation Coordination — Foundation of Thread-Local Handshakes (Java 10+)

## 1. Context and Learning Objectives

A modern JVM both runs **Java application threads** and must perform **VM operations** such as certain garbage collection (GC) phases, JIT-compiled code management, stack inspection, metadata updates, and diagnostic work. Many VM operations need to observe the state of Java threads **at a sufficiently safe and consistent point**. It is not always possible to arbitrarily read or modify stack frames, references, and machine code state while a thread is executing freely.

A **safepoint** is a mechanism that helps HotSpot coordinate Java threads so internal operations can proceed safely. **Thread-local handshakes**, introduced in **Java 10 by JEP 312**, extend that model: if the work only requires one thread or a subset of threads, the JVM can execute a per-thread callback **without necessarily bringing the entire JVM into a global safepoint**.

Four concepts must be distinguished:

- **Global safepoint:** relevant Java threads across the JVM are coordinated to reach a safepoint-safe state before a VM operation requiring a global condition runs.
- **Thread-local handshake:** one or more target Java threads are requested to participate in an internal callback at a safe state, avoiding a global stop when the operation allows it.
- **Safepoint poll/check:** locations or state-transition paths in the interpreter or JIT-generated code where a thread can receive a coordination request.
- **Stop-the-world (STW):** the duration during which Java application threads are paused so the VM can perform work requiring a global state. Not every handshake or every GC activity is STW.

Safepoints and handshakes belong to **HotSpot internal infrastructure**, not the public Java API. They are **not synonymous** with `Thread.sleep()`, `Thread.yield()`, `synchronized`, or `LockSupport.park()`.

## 2. Safepoint: A Safe State, Not Just Any Line of Java Code

At a safepoint, HotSpot has the conditions needed to understand **thread frames, object references, metadata, and execution state** as required by the VM operation in progress. With a **global safepoint**, the JVM brings the Java threads that need coordination into safe states before proceeding with global VM work.

A timeline model:

~~~text
Java threads running normally
        |
        | VM requests global safepoint
        v
SYNCHRONIZING
- Signal/polling and classify thread states
- Wait for still-running Java threads to reach a safe state
        |
        v
AT SAFEPOINT
- VM performs operation requiring global state
- Java application threads do not continue running arbitrarily
        |
        v
LEAVING SAFEPOINT
- Complete operation, release stop condition
        |
        v
Java threads resume running
~~~

In current HotSpot diagnostic documentation, Oracle also describes VM states such as `not at a safepoint`, `synchronizing`, and `at safepoint`. These are **virtual machine** states, not the `java.lang.Thread.State` enum.

### Does a global safepoint stop the entire operating system?

**No.** The JVM coordinates the **Java threads it manages**, rather than freezing all OS threads on the machine, other programs, or the kernel. Some Java threads may be in native code, blocked, or waiting and are considered already in a safe state under HotSpot rules; that does not require all of them to execute additional Java bytecode on their own before the VM performs the operation.

Threads running native/JNI code must follow state-transition mechanisms, especially **before returning to Java execution**, so they do not violate an ongoing global safepoint condition.

## 3. Why Must the JVM Coordinate?

Consider the Java object graph:

~~~java
final class Node {
    Node next;
    byte[] payload = new byte[1024];
}

Node a = new Node();
Node b = new Node();
a.next = b;
~~~

This is an **illustrative snippet placed inside a method**, not a complete program. While a thread is modifying `a.next`, the VM may need to:

1. Determine which objects are reachable from GC roots and which references reside in the stack/registers.
2. Identify where references are stored so a collector can update them if objects are relocated.
3. Know the exact state of a JIT-compiled method's frame for safe deoptimization or stack walking.
4. Ensure metadata read or updated by VM operations does not fall into an inconsistent state.
5. Preserve execution semantics when a thread transitions between Java, VM, and native code.

At defined safe points, the JIT/VM can use metadata describing object reference locations, often involving **oop maps**, to perform the required work.

**A safepoint is not an application-level transaction lock.** If two threads update a Java variable concurrently without proper synchronization, an intervening safepoint **does not fix the data race** and does not make the update atomic.

### Tasks That May Require JVM Coordination

| Task category | Coordination need | Scope note |
| --- | --- | --- |
| Certain **GC stop-the-world** phases | Observe consistent roots/references and operate on the heap safely | Some operations require a global safepoint |
| **Concurrent GC** | Coordinate with threads allocating and modifying references | Cannot claim all phases are STW |
| **Deoptimization/JIT/code maintenance** | Active frame/code information must be safe during transition/adjustment | May use various mechanisms depending on the operation |
| **Thread stack inspection** | Read target thread information in an appropriate state | May use a handshake, not always global |
| **JVMTI/serviceability** | Safely query runtime/threads | Depends on the tool and JDK |
| **Class metadata/VM structures** | Ensure required structures are consistent | Not all class loading stops the whole JVM |

**Conclusion:** Each VM operation requires an appropriate synchronization scope. Some genuinely require the entire JVM; some only require a single thread. This difference is what led to JEP 312.

## 4. Safepoint Polling: How Does a Thread Know When to Coordinate?

HotSpot places **polls/checks** at appropriate locations in the interpreter, JIT-compiled code, and state-transition paths. Depending on the JDK/compiler, these locations typically relate to **loop back edges**, **method returns**, and transition points.

Illustrative model:

~~~text
while (running) {
    compute();              Java source
    [VM/compiler safepoint poll]  (not Java syntax)
}
~~~

**The line in square brackets is an annotation**, not code to copy into a program. Programmers **do not write** `safepointPoll()` in Java.

When the JVM needs coordination, HotSpot can arm the poll state. A running thread checks and enters the safepoint/handshake handling path at a valid location. The implementation uses **thread-local polling state** and runtime structures that depend on the version, CPU architecture, and interpreter/JIT.

### What about threads not running Java?

A Java thread may be:

- Executing bytecode in the interpreter.
- Running compiled Java code.
- Waiting on a monitor, `park`, or another event.
- Running native/JNI code, or transitioning from native back to Java.

HotSpot distinguishes these states when evaluating **safepoint-safety**. A blocked thread may be counted as already safe without needing to re-run a loop. A thread in native code **is not automatically stopped by the JVM at every native instruction**, but must obey checks when returning to Java.

### Why not use Thread.yield to create a safepoint?

`Thread.yield()` is only a **scheduling hint**. It is not a call requesting a global safepoint or handshake. Likewise, `Thread.sleep()` and `LockSupport.park()` serve application-level waiting/yielding purposes, not as a public API to control internal safepoints.

## 5. Drawbacks If Every Operation Required a Global Safepoint

Suppose a JVM has four Java threads:

~~~text
T1: processing request A
T2: processing request B
T3: waiting on queue
T4: long computation

The VM needs a safe operation involving only T4's stack.
~~~

If everything had to be executed via a **global safepoint**, the JVM might have to coordinate **T1, T2, T3, and T4** before handling T4's individual request. This introduces overhead and can create unnecessary pauses for T1/T2.

**JEP 312 (Java 10)** introduces an alternative mechanism for suitable operations: **thread-local handshakes**, allowing one or more target JavaThreads to be selected without forcing all Java threads to join a single global synchronization point.

Do not misinterpret this as "JEP 312 removed global safepoints." Operations with **whole-heap/whole-JVM** dependencies may still require a global safepoint.

## 6. How Does a Thread-Local Handshake Work in Principle?

A **handshake operation** is an **internal HotSpot callback** executed in relation to a JavaThread in a **safepoint-safe** state. Depending on the situation, the callback can be:

- Executed by **the target JavaThread itself** when entering a safe handling path.
- Executed by **the VM thread** on behalf of the JavaThread when the VM confirms the target is in an appropriate blocked/safe state.

JEP 312 introduced **thread-local polling**, allowing individual requests to target threads. Once a thread finishes its handshake work, it can continue **without necessarily waiting for completely unrelated threads**.

~~~text
GLOBAL SAFEPOINT: shared global condition

T1: ==== RUN ==== | STOP | ==== RUN ====
T2: ==== RUN ==== | STOP | ==== RUN ====
T3: ==== RUN ==== | STOP | ==== RUN ====
VM:                [operation]

THREAD-LOCAL HANDSHAKE: targets only T2 (conceptual diagram)

T1: ================= RUN =============
T2: ==== RUN ==== |callback| === RUN ===
T3: ================= RUN =============
VM:               [target T2]
~~~

**These two diagrams do not represent the full locking/scheduling machinery**; they illustrate why a smaller coordination scope can improve latency.

### Handshake does not mean zero-pause

The target thread may have to pause briefly, respond to the callback, and update state. It may also have to wait until a safe point is reached. Therefore, a handshake **does not guarantee instant completion** and **cannot replace global safepoints for every VM operation**.

### A handshake can target multiple threads

The name "thread-local" does not restrict an operation to executing on strictly one thread. The VM can request a callback across **a set of Java threads**, allowing each thread to handle its part when safe. The scope and waiting behavior depend on the specific callback/algorithm.

## 7. Comparison Table: Global Safepoint vs. Thread-Local Handshake

| Criterion | Global safepoint | Thread-local handshake |
| --- | --- | --- |
| Scope | JVM-wide coordination condition | One or a group of target JavaThreads |
| Purpose | VM operations requiring global safety | VM operations that can be handled per-thread |
| Unrelated threads | May be stopped | Can generally continue |
| Target threads | Reach safepoint-safe state | Reach safepoint-safe state for callback |
| Must threads stop simultaneously? | Requires a global condition window | Does not enforce a single global barrier |
| Can cause pauses? | Yes | Yes, for the target thread |
| Since when? | Existed before Java 10 | Infrastructure added in Java 10 |
| Standard Java API to invoke directly? | No | No |
| Complete replacement for GC STW? | Not applicable | No |

**Key point:** A thread-local handshake is **a finer-grained level of coordination**, not "safepoints being removed from the JVM."

## 8. Time to Safepoint and Latency

When a global safepoint is requested, total elapsed time can be broken down into:

1. **Reaching safepoint**: time to bring relevant Java threads into a safe state.
2. **At safepoint**: time the VM spends executing the operation once the safepoint condition is reached.
3. **Leaving safepoint**: time to finish up and release threads to resume.

On current HotSpot, `-Xlog:safepoint=info` may log entries like:

~~~text
Safepoint "G1CollectFull", Time since last: ...,
  Reaching safepoint: ... ns,
  At safepoint: ... ns,
  Leaving safepoint: ... ns,
  Total: ... ns
~~~

The output above is **line-wrapped for readability**, and ellipses replace specific timings. This is not a fixed output across all JVMs.

### Time To Safepoint (TTSP)

`Reaching safepoint` is often examined when analyzing **Time To Safepoint** — the time the JVM waits for threads to reach a safe condition. It is not necessarily equal to the duration of the GC operation itself.

Example with **hypothetical numbers**:

~~~text
Reaching safepoint : 40,000,000 ns (40 ms)
At safepoint       :  2,000,000 ns ( 2 ms)
Leaving safepoint  :    100,000 ns ( 0.1 ms)
Total              : 42,100,000 ns (42.1 ms)
~~~

If an application only optimizes the 2 ms VM operation while ignoring the 40 ms spent waiting for coordination, it may miss the true cause of latency.

**Do not immediately conclude from high TTSP that the application is deadlocked.** Native/JNI transitions, thread scheduling, busy threads, code sections with different polling characteristics, and other VM activities can all contribute. Appropriate logs and diagnostic tools must be analyzed.

### How does JEP 312 help latency?

When only a single thread needs processing, not having to wait for every Java thread to enter a global safepoint can reduce overhead and the frequency of global pauses suffered by the application. Even so, **there is no fixed response-time guarantee** for every handshake.

## 9. Complete Java Program to Observe a Real Safepoint

This demo creates two platform threads with different behaviors:

- `busy-worker` continuously executes Java code and reads a `volatile` variable.
- `parked-worker` waits for a signal using `LockSupport.park()`.
- `main` waits for both to start, issues a **GC request**, then releases the threads and calls `join()`.

**Limitation:** the demo **does not invoke a handshake API directly**. Java SE does not expose a `Thread.handshake()` or `Thread.safepoint()` method. We use HotSpot's GC/safepoint log to **observe a global safepoint**, and then understand why JEP 312 is useful for tasks needing only a single thread.

Save the file **`SafepointCoordinationDemo.java`**:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.locks.LockSupport;

public final class SafepointCoordinationDemo {

    private static volatile boolean running = true;
    private static volatile boolean releaseParked = false;
    private static volatile long checksum;

    public static void main(String[] args)
            throws InterruptedException {

        CountDownLatch started = new CountDownLatch(2);

        Thread busy = new Thread(() -> {
            started.countDown();

            long sum = 0;
            while (running) {
                sum += 3;
                if (sum >= 1_000_000) {
                    sum = 0;
                }
            }
            checksum = sum;
        }, "busy-worker");

        Thread parked = new Thread(() -> {
            started.countDown();
            while (!releaseParked) {
                LockSupport.park();
            }
        }, "parked-worker");

        busy.start();
        parked.start();
        started.await();

        System.out.println("workersStarted=2");
        System.out.println("busyAlive=" + busy.isAlive());
        System.out.println("parkedAlive=" + parked.isAlive());

        // This is only a GC request, not a promise of a Full GC.
        System.gc();
        System.out.println("gcRequestReturned=true");

        running = false;
        releaseParked = true;
        LockSupport.unpark(parked);

        busy.join();
        parked.join();
        System.out.println("workersStopped="
                + (!busy.isAlive() && !parked.isAlive()));
    }
}
~~~

**Compile** with JDK 17+:

~~~bash
javac SafepointCoordinationDemo.java
~~~

**Run with logging**, for example HotSpot G1:

~~~bash
java -XX:+UseG1GC -XX:-ExplicitGCInvokesConcurrent -Xms64m -Xmx64m -Xlog:gc=info,safepoint=info SafepointCoordinationDemo
~~~

In bash/zsh or PowerShell, the command is written on **one line** with no line-continuation characters needed.

**Program output (excluding JVM logs) verified on JDK 24:**

~~~text
workersStarted=2
busyAlive=true
parkedAlive=true
gcRequestReturned=true
workersStopped=true
~~~

The program was tested **both with the flags above and without flags**; the five lines of application output are identical.

### Sample GC/safepoint log observed in the JDK 24 test

~~~text
[info][gc] Using G1
...
GC(0) Pause Full (System.gc()) 3M->1M(64M) ...
[safepoint] Safepoint "G1CollectFull",
  Reaching safepoint: ... ns,
  At safepoint: ... ns,
  Leaving safepoint: ... ns,
  Total: ... ns
~~~

MB counts, timings, and timestamps **may vary** when run on another system. In this configuration, the GC request actually resulted in a **G1 Full GC** and safepoint. However, **`System.gc()` is not a Java SE guarantee that a Full GC will always occur**; for example, other flags like `-XX:+DisableExplicitGC` or a different collector can change the behavior.

### Reading the five lines accurately

1. `workersStarted=2`: `CountDownLatch` confirms both workers reported startup.
2. `busyAlive=true`: the computing thread is still alive when `main` checks.
3. `parkedAlive=true`: the second thread is still alive; it uses `park()` to wait without necessarily running a continuous Java loop.
4. `gcRequestReturned=true`: the `System.gc()` call returned in this run. Do not infer from this line alone that a Full GC occurred; check the **GC log** to confirm.
5. `workersStopped=true`: `volatile`, `LockSupport.unpark`, and `join` ensure `main` waits for both threads to terminate.

**Key observation:** a running thread and a waiting thread can be coordinated by the VM in different ways. That does not mean `park` itself is a "handshake call" or that `volatile` creates a safepoint by itself.

### Why use volatile and a loop when parking?

`running` and `releaseParked` are shared control variables. `volatile` ensures threads observe appropriate updates under the Java Memory Model. `LockSupport.park()` can return spuriously (*spurious wakeup*), so a `while (!releaseParked)` loop is used to keep waiting if not yet released.

## 10. How to Enable Safepoint Logging on Modern JDKs

**Safepoint logging only:**

~~~bash
java -Xlog:safepoint=info -jar app.jar
~~~

**GC and safepoint logging:**

~~~bash
java -Xlog:gc=info,safepoint=info -jar app.jar
~~~

**Check which tags the current JDK supports:**

~~~bash
java -Xlog:help
~~~

On the tested JDK 24, the list includes **`safepoint`** and **`handshake`**. You can try `-Xlog:handshake=debug` for diagnostics when needed, but **there is no guarantee that a small Java program will print every handshake callback** or that global safepoint logs reflect the full callback count.

**Use Unified Logging `-Xlog`** instead of legacy safepoint/GC logging options that are no longer suitable for current JDKs.

### Distinguishing GC logs and safepoint logs

- `-Xlog:gc=info`: reports GC events, potentially with pause durations and heap info.
- `-Xlog:safepoint=info`: reports safepoint events, VM operation names, and coordination timings.
- The number of `Safepoint ...` entries **is not** the number of thread-local handshakes.
- **Not every safepoint is caused by GC**; other VM operations can require a safepoint condition.

If collecting logs to files in production, choose an appropriate verbosity and rotation mechanism. Do not leave ultra-verbose trace logging enabled continuously without evaluating overhead.

## 11. Safepoints and Java Applications: Do Not Confuse with Synchronization

Lost update risk example:

~~~java
final class Counter {
    long value;

    void increment() {
        value++;
    }
}
~~~

When two threads call `increment()` concurrently, the update is not protected by proper synchronization. **The JVM occasionally entering a global safepoint does not fix that data race**.

A proper way using Java primitives is:

~~~java
final class SafeCounter {
    private final java.util.concurrent.atomic.AtomicLong value =
            new java.util.concurrent.atomic.AtomicLong();

    void increment() {
        value.incrementAndGet();
    }

    long get() {
        return value.get();
    }
}
~~~

Both snippets are **class-level illustrative code**, not two programs with `main`.

| Goal | Mechanism |
| --- | --- |
| VM needs safe stack/heap/code state | Safepoint/handshake/appropriate VM mechanism |
| Java threads need mutual exclusion | `synchronized` or `Lock` |
| Java threads need atomic counters | `AtomicLong`, `LongAdder` as needed |
| Threads need to wait for a signal | `CountDownLatch`, `Condition`, `LockSupport`, etc. |
| Transactional updates across multiple records | Database transactions |
| Observing VM pauses | `-Xlog:safepoint`, GC logs/JFR as appropriate |

**Do not call `System.gc()` to "synchronize" Java thread state**, and do not assume `Thread.yield()` can replace `synchronized`.

## 12. Why Does a Waiting Thread Still Involve VM Coordination?

A thread in `WAITING` or `TIMED_WAITING` under `Thread.State` may have yielded execution, but the JVM still needs to know what stack frames/references it holds and how the thread returns to running Java.

For example:

~~~java
LockSupport.park();
~~~

This is **a snippet inside a method**. It means **wait for a permit**; it is not a command to "freeze the VM." Because `park()` can wake up via `unpark()`, an interrupt, or a spurious return, application logic must re-check the wait condition.

If the VM needs a global safepoint while a thread is blocked, it can coordinate via **thread state/transition** without forcing that thread to execute a safepoint poll instruction in a Java loop at that moment.

**Do not infer from `Thread.State.WAITING` that all VM safety conditions are guaranteed** across every collector/JVM. This is a VM state detail; HotSpot determines it according to its implementation.

## 13. Safepoint Polling in JIT Code and Loops

A Java computation loop can keep running for a long time:

~~~java
while (running) {
    // Perform computation
}
~~~

HotSpot needs to place/check polling mechanisms at appropriate locations so the VM can bring that thread to a safepoint when needed. Actual locations depend on the interpreter, C1/C2 JIT, loop type, optimizations, and CPU.

**Avoid these three mistakes:**

1. Manually inserting `Thread.sleep(0)` or `Thread.yield()` into every loop thinking it is "the proper way to enable safepoints."
2. Interpreting JIT-compiled code as a 1-to-1 sequence of Java source statements; HotSpot can optimize or restructure loops.
3. Treating a safepoint poll as business-level synchronization to ensure shared data consistency.

What programmers **should** do: write loops properly under the Java Memory Model (`volatile`, atomics, appropriate locks), avoid pointless busy-spinning, and when abnormal pauses appear, use GC/safepoint logs to find the specific cause.

## 14. Cases Where a VM Operation Still Needs a Global Safepoint

Although thread-local handshakes reduce the need to stop all threads for **work that can be done per-thread**, there remain operations that genuinely require a global state.

For example, certain **stop-the-world GC operations** require the JVM to know that relevant threads have been coordinated to access roots/heap and perform work without letting the application keep mutating the heap during that STW window.

**Avoid these wrong conclusions:**

- "Java 10 removed global safepoints": **false**.
- "Thread-local handshakes make G1 Full GC concurrent": **false**.
- "All GCs must use global safepoints": **false**, because many GC phases can be concurrent.
- "All diagnostic operations use handshakes": **false**, as it depends on the JDK/command.

**The principle for choosing a mechanism is correctness of the VM operation**, not merely minimizing the number of stopped threads.

## 15. Certain VM Operations Serving Observability

Tools like **JFR** or **jcmd** help observe the JVM and Java threads. When capturing thread dumps, stack samples, or runtime diagnostics, the implementation needs a sound way to collect data. Handshakes are infrastructure that can support some of these operations.

However, the fact that a tool **can** use handshakes **does not mean every version/command of it always uses handshakes**. For instance, different thread dump paths may use different VM coordination strategies across releases.

### When investigating production

1. Record the JDK release, vendor, collector, and JVM flags.
2. Collect GC/safepoint logs or JFR if permitted.
3. Identify the **op name** and **Reaching/At/Leaving** durations.
4. Separate VM work cost from application costs such as lock contention, I/O, and CPU starvation.
5. Do not enable excessive trace-level diagnostics in production without evaluating overhead.
6. Re-measure after tuning, comparing under the same workload/hardware.

Do not blame a particular thread solely from a single high TTSP timeline line: additional evidence is required.

## 16. Virtual Threads in Modern Java

Since Java 21, **virtual threads** have been a standard part of Java. They can run on **carrier platform threads** managed by a scheduler and can mount/unmount via continuations.

Therefore, when studying JVM infrastructure:

- Do not assume "every virtual thread corresponds to an OS thread with its own polling page just like a platform thread."
- Do not treat virtual threads as something that eliminates all safepoints/handshakes.
- When measuring observability on a modern JDK, understand how the tool/collector interprets **virtual threads, carriers, and frames**.

The demo program uses **platform threads** to illustrate the mechanism introduced in Java 10. It does not rely on preview features or unstable virtual thread implementation details.

## 17. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "A safepoint is a Java statement you can call." | It is a VM/interpreter/JIT mechanism; there is no public `Thread.safepoint()`. |
| "A global safepoint stops all OS processes." | It coordinates only relevant Java threads within the JVM. |
| "The JVM interrupts Java threads at any arbitrary machine instruction." | Appropriate safepoint-safe states/polls/transitions are required. |
| "A sleeping/parked thread is a global safepoint." | `park`/`sleep` are application waiting behaviors, distinct from VM coordination. |
| "A handshake means no thread pauses at all." | The target thread may pause briefly for the callback. |
| "A handshake runs strictly on a single thread." | It can target a set of threads. |
| "Since Java 10, all global safepoints were removed." | Global safepoints are still needed for certain VM ops. |
| "Java GC always stops the entire program." | Many collectors have concurrent phases. |
| "Safepoints automatically make `balance++` atomic." | No; use atomics/locks for application data. |
| "`Thread.yield()` guarantees immediate handshake response." | No, it is a scheduling hint. |
| "`System.gc()` must always trigger a Full GC." | It is only a GC request, depending on HotSpot/JVM config. |
| "`-Xlog:safepoint` counts every handshake callback." | It is not a log of all per-thread callbacks. |
| "GC pause equals only At safepoint." | Reaching/Leaving costs also exist when analyzing events. |
| "High TTSP always means deadlock." | Many causes exist and must be verified. |
| "Virtual threads make safepoints unnecessary." | The JVM still needs runtime coordination, though the detailed model differs. |

## 18. Self-Check Exercises

### Question 1 — Purpose of safepoints

Why doesn't the JVM arbitrarily read all stacks and references while Java threads are running?

**Answer:** Certain VM operations require thread/metadata state to be sufficiently safe and consistent. Safepoints are the coordination mechanism that establishes those conditions.

### Question 2 — Global or handshake?

The VM only needs to inspect a thread-local state of T2. Which infrastructure since Java 10 can help avoid stopping T1/T3?

**Answer:** `Thread-local handshakes` from JEP 312, if the operation is suitable for per-thread handling.

### Question 3 — Can a handshake cause a pause?

**Answer:** Yes. The target thread may need to reach a safe state and execute the callback, though it does not necessarily stop unrelated threads together.

### Question 4 — TTSP

Logs show `Reaching safepoint=50ms` and `At safepoint=1ms`. Should you only tune the 1ms GC op duration?

**Answer:** No. Investigate the 50ms thread coordination first, then evaluate the entire pause per event.

### Question 5 — Waiting threads

Must a Java thread in `LockSupport.park()` continuously run a Java loop on its own so the VM can coordinate with it?

**Answer:** Not necessarily. HotSpot can evaluate blocked/safe thread states and transition points. `park` is not a public handshake API.

### Question 6 — Application synchronization

Two threads update the same `long value` without a proper happens-before relationship. Will an intervening safepoint reliably prevent a lost update?

**Answer:** No. Use `AtomicLong` or other synchronization according to the Java Memory Model.

### Question 7 — Demo program

Why does `SafepointCoordinationDemo` call `started.await()` before `System.gc()`?

**Answer:** So that both workers have started under application-level synchronization before `main` issues the GC request. It does not create a safepoint by itself.

### Question 8 — Diagnostics

Which log helps read the time it takes the JVM to reach a global safepoint?

**Answer:** `-Xlog:safepoint=info` on current HotSpot, typically including Reaching/At/Leaving fields.

### Question 9 — Collectors

Does a G1 Full GC STW contradict G1 having concurrent phases?

**Answer:** No. Different phases of a collector have different coordination strategies; Full GC STW still exists.

### Question 10 — Thread-local polling

Why is thread-local polling the foundation of JEP 312?

**Answer:** The VM can ask one or a group of JavaThreads to reach a safe point to handle a callback without forcing the whole JVM to satisfy a single global barrier.

### Question 11 — Diagnostic flags

Why shouldn't you copy `TraceSafepoint`/`PrintGCApplicationStoppedTime` flags from older guides?

**Answer:** They are not recommended logging options for modern JDKs; use `-Xlog` and check supported tags with `java -Xlog:help`.

### Question 12 — Modern Java

Does an application using virtual threads still involve safepoints?

**Answer:** Yes. HotSpot must still ensure safe VM state, though the carrier/continuation model means you cannot mechanically apply one polling page per virtual thread like a platform thread.

## 19. Diagnostic Checklist

1. Identify the actual **JDK and JVM implementation**.
2. Distinguish global safepoints from per-thread handshakes.
3. Enable `-Xlog:safepoint=info` when measuring global safepoints.
4. Combine `-Xlog:gc=info,safepoint=info` to correlate with GC.
5. Check the VM operation name and Reaching/At/Leaving times.
6. Do not attribute every safepoint to GC or every GC to a global STW.
7. Do not equate TTSP with the entire VM operation duration.
8. When Reaching time is high, examine native transitions, polling, scheduling, and CPU pressure.
9. Do not use `Thread.yield` or `System.gc` as business synchronization tools.
10. Use locks/atomics/transactions for application state.
11. When needing to check handshake logs, run `java -Xlog:help` on the current JDK.
12. Use benchmarks and logs under identical workloads to evaluate latency.
13. For virtual threads, read release-accurate documentation on carriers and stack observability.

## 20. Conclusion and References

**Safepoints** are one of the key mechanisms enabling HotSpot to coordinate Java threads for VM operations that require a safe state. A **global safepoint** establishes JVM-wide conditions but can pause Java threads and increase pause latency. **Thread-local handshakes (JEP 312, Java 10)** allow suitable work to be coordinated per thread, reducing unnecessary global safepoints.

Not every JVM internal operation uses safepoints or handshakes, not every GC is STW, and handshake infrastructure **does not eliminate** global safepoints that are still required. On modern HotSpot, use **`-Xlog:safepoint`** alongside GC logs to separate thread-coordination cost from VM operation cost, and optimize based on measurements.

### Official and Current Documentation

1. [OpenJDK — JEP 312: Thread-Local Handshakes](https://openjdk.org/jeps/312) — goal of per-JavaThread callbacks without necessarily requiring a global safepoint, starting in Java 10.
2. [OpenJDK HotSpot — `safepoint.cpp`](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/safepoint.cpp) — how safepoint coordination works in HotSpot.
3. [OpenJDK HotSpot — `handshake.cpp`](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/handshake.cpp) — handshake implementation, VM-internal code only.
4. [Oracle Java SE 26 — java launcher and Unified Logging](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — `-Xlog:safepoint`, `-Xlog:gc,safepoint`, and tag usage.
5. [Oracle Java SE 26 — Troubleshooting Guide](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-guide.pdf) — explanation of VM states related to safepoints.
6. [OpenJDK JEP 312 implementation review](https://cr.openjdk.org/~rehn/8185640/v10/Coleen-n-Test-Cleanup-4/webrev/src/hotspot/share/runtime/handshake.hpp.sdiff.html) — description of target-thread or VM-thread callbacks in a safe state.
