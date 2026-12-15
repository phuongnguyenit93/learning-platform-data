# Java 10 – Thread-Local Handshakes: Difference from Stopping All Threads

> **Context:** Java 10 → **Thread-Local Handshakes** → **Difference from stopping all threads**. **JEP 312 – Thread-Local Handshakes** adds an internal mechanism to HotSpot to execute a safe operation on **one or a selected set of JavaThreads** without necessarily bringing **every Java thread** into a **global VM safepoint**. This article focuses on **coordination scope, consistency, latency, and the limits where Stop-the-World (STW) cannot be replaced**. The concepts presented still apply to Java 17+ and modern JDKs; they do not rely on removed JVM flags or unsupported APIs.

## 1. Learning Outcomes and Key Takeaways

After this lesson, you will be able to:

1. State accurately what **JEP 312** added starting in Java 10.
2. Distinguish **thread-local handshake** from **global safepoint** and **Stop-the-World**.
3. Understand why operating on **one thread** does not necessarily require stopping **all other Java threads**.
4. Describe the ways the JVM executes a callback: handled by the **target JavaThread** itself or by the **VM thread** when the target's state is safe and appropriately blocked.
5. Explain **per-thread polling** and why a handshake is not allowed to arbitrarily inspect or modify the stack of a thread executing any random instruction.
6. Recognize that an **all-thread handshake** still differs from a global safepoint in allowing **each thread to complete and resume** without waiting for all threads to finish the same operation together.
7. Understand that thread-local handshakes **do not create a JVM-wide snapshot at a single instant**.
8. Explain why **certain GC, deoptimization, and JVMTI/serviceability tasks** can leverage this mechanism, yet **not all GC pauses are replaced**.
9. Distinguish a **Java-level cooperative checkpoint** from an **internal HotSpot thread-local handshake**; pure Java examples only simulate scope and do not directly invoke JEP 312.
10. Use **unified logging** and **JFR** to investigate global safepoints and related JVM events without relying on fixed log formatting.
11. Understand limitations: native code/JNI, thread state, polling frequency, OS scheduling, contention, and virtual threads.
12. Avoid using `Thread.stop`, `Thread.suspend`/`resume`, or assumptions about a public handshake API.
13. Distinguish **global safepoint time**, **time-to-safepoint**, **operation duration**, **thread handshake latency**, and **request latency**.
14. Design fair tests/benchmarks to evaluate impact instead of extrapolating from thread counts or log line counts.
15. Compile and run a Java 17+ program illustrating a **single-thread checkpoint** contrasted with **holding both workers**, and then observe a real global safepoint in HotSpot logs.

**Quick summary:** **Local handshake:** the JVM only needs to coordinate relevant JavaThreads; non-target JavaThreads can continue. **Global safepoint:** the JVM asks eligible JavaThreads to reach a globally safe state before executing an operation needing JVM-wide consistency. JEP 312 makes **local** handling more flexible; it does not make every task requiring STW concurrent.

## 2. Terminology: JavaThread, Safepoint, and Handshake

### 2.1. `JavaThread` in HotSpot is not merely a `Thread` object

In HotSpot source code, **JavaThread** is the internal JVM type representing a Java execution thread in relevant contexts. JEP 312 targets **the JVM mechanism handling JavaThreads**, not a public API named `Thread.handshake(...)`.

In a Java application, you use `java.lang.Thread`, `Runnable`, `ExecutorService`, or virtual threads; **there is no Java SE public API** to pass an arbitrary callback into HotSpot's internal `Handshake::execute` mechanism. JEP 312 is **VM execution infrastructure**.

### 2.2. A safepoint is a safe state, not Java's `WAITING` state

A **safepoint** in HotSpot is a condition under which the JVM can safely perform internal operations that need to know the locations of references/GC roots and Java thread states. The JVM/JIT/interpreter provides locations or states permitting this coordination.

**Do not equate:**

- `Thread.State.WAITING` or `TIMED_WAITING`: states described by the Java API when a thread is waiting.
- **Safepoint-safe:** an internal state in which the VM can observe/manipulate required invariants.
- **Global safepoint:** a JVM-wide coordination condition for a VM operation.
- **Thread-local handshake:** a safety request scoped to selected JavaThreads.

A thread that is `RUNNABLE` at the Java level can still pass through a very brief polling/safepoint point. A blocked/native thread can be considered safe for certain VM tasks without needing to be "woken up to enter Java code."

### 2.3. What does Stop-the-World mean?

**STW** means application mutator threads stop executing Java heap-mutating code while the JVM performs an operation requiring a global safepoint. Saying "stop all threads" is easy to grasp, yet **it is not strictly synonymous with freezing every native OS thread in the process**: VM/GC/compiler/non-Java threads can keep running; Java threads in native/JNI states have safety rules and checks upon returning to Java.

Therefore, when comparing the two mechanisms, phrase it accurately as **"a global VM safepoint across the VM's Java threads,"** rather than imagining the OS suspends every thread in every state.

## 3. Before Java 10: Why Did Global Stop Requests Incur Overhead?

In the traditional mechanism, certain VM operations needing to process a single JavaThread's information had to use a **global safepoint**:

~~~text
VM wants to inspect/modify state of thread B
        |
        v
Request global safepoint
        |
        +--> Thread A must reach safe state
        +--> Thread B must reach safe state
        +--> Thread C must reach safe state
        +--> ...
        |
        v
Required operation
        |
        v
All Java mutators allowed to resume
~~~

If a JVM has hundreds or thousands of Java threads while an operation only needs to handle **B**, forcing **A, C, and other threads** into global synchronization can add unnecessary overhead and hurt latency.

However, some operations **genuinely** need global consistency: for instance, certain garbage collection phases must inspect all GC roots/heap under safe conditions. JEP 312 does not remove that requirement.

**JEP 312** altered the coordination foundation, enabling **thread-local callbacks** in situations that previously often required a global VM safepoint. This opened the door for subsystems, serviceability tools, and collectors to optimize local operations.

## 4. Core Model of JEP 312 – Thread-Local Handshakes

A **handshake operation** is a callback arranged by the JVM to execute for one or more JavaThreads when those threads are in a **safepoint-safe state**. In the JEP description:

- The callback can be **self-executed by the target JavaThread** at an appropriate polling point.
- Or executed on its behalf by the **VM thread** when the target is in a sufficiently safe state and appropriately blocked.
- A handshake can target **one JavaThread** or multiple JavaThreads.
- A **global VM safepoint** is not necessarily required.
- A thread **can resume** after completing its own operation.

~~~text
Request: handshake thread B only

Thread A: ─────────────────────────────────────────► continues
Thread B: ────────[safe poll / callback]───────────► continues
Thread C: ─────────────────────────────────────────► continues

                    Global safepoint not required
~~~

This is a **logical description**, not a diagram of a specific execution schedule. Threads A/C can still be preempted by the OS scheduler, paused by an unrelated STW GC, or blocked on locks; the point is that **the handshake request for B does not itself impose a stop barrier across all of A/C**.

### 4.1. Not an interrupt, signal, or sleep

An internal handshake is not simply the JVM calling:

~~~java
target.interrupt();
~~~

`Thread.interrupt()` is a Java-level control/cooperation mechanism, especially for supported waiting operations; it **does not** allow the JVM to safely traverse Java frames/GC roots arbitrarily.

Likewise, `Thread.sleep`, `CountDownLatch.await`, `LockSupport.park`, `ThreadLocal`, or `synchronized` blocks are not JEP 312 APIs. They can help write **intuitive models**, but do not replace JVM protocols and invariants.

### 4.2. Callbacks do not always "run on the target thread"

The JEP describes two callback execution paths. When the target executes it itself, that is **self-processing**. When the VM thread processes it on the target's behalf, the target must be in a state where the operation is safe under VM rules; callbacks are never run arbitrarily on a stack currently being mutated.

Do not teach the false rule **"a handshake callback definitely always runs on the target JavaThread"** or **"the VM thread only signals and never executes the callback."**

## 5. Global Safepoint: A Different Coordination Scope

With a **global safepoint**, the VM requires JavaThreads in the protocol to reach a safe state before executing an operation needing a global condition. Logical model:

~~~text
Request: global safepoint

Thread A: ─────────[safe / blocked]········┬──────► resumes
Thread B: ──────[safe / blocked]···········│──────► resumes
Thread C: ────────────[safe / blocked]·····│──────► resumes
                                           │
                                     VM operation
                                  at global safepoint
                                           │
                                       completed
~~~

Key points:

1. The VM does not care about just one thread; it must wait for the threads needing global coordination.
2. **Time to reach safepoint** can be impacted by a single thread that reaches a safe state slowly.
3. During the operation at the safepoint, mutators do not run Java code that modifies the heap in disallowed ways.
4. After the operation finishes, the JVM lets threads resume.
5. A global safepoint does not mean every thread executes a callback individually as in an **all-thread handshake**.

### 5.1. Tasks that still require STW

Depending on the JDK and collector, current examples include:

- Certain **Young/Mixed/Full GC** phases of stop-the-world collectors.
- Certain internal operations requiring invariants across the entire Java heap or set of GC roots.
- Certain deoptimization, class metadata/serviceability, or VM operations requiring JVM-wide consistency.
- Operations emitting `SafepointBegin`/`SafepointEnd` events in JFR when HotSpot actually executes a global safepoint.

Do not claim **every collector** or **every GC phase** is STW. Modern collectors perform substantial concurrent work, and each VM version may replace formerly global operations with local mechanisms. Distinguish based on **actual events/logs** and target JDK documentation.

## 6. Direct Comparison Table: Handshake vs. Stopping All Threads

| Aspect | Thread-local handshake | Global VM safepoint / STW |
| --- | --- | --- |
| **Target scope** | One or a specific set of JavaThreads | The set of JavaThreads needing JVM-wide coordination |
| **Must all JavaThreads reach a barrier together?** | **Not necessarily** | **Yes**, per the global safepoint protocol |
| **Non-target threads** | Can continue running Java | Do not continue Java mutator work during global stop |
| **Who executes the callback?** | Target JavaThread or VM thread when safe | VM operation executes once global condition is met; details depend on operation |
| **Once a thread finishes** | It can continue independently | Threads wait for the VM to finish the operation and exit the global safepoint |
| **Simultaneous global snapshot?** | **Not guaranteed automatically** | Provides a safe global state appropriate for the operation |
| **Scope cost** | Typically reduces unnecessary synchronization | Incurs coordination overhead across all Java threads |
| **Wait latency** | Depends on target(s), polling, and state | Depends on all required threads reaching the safepoint |
| **Applicable cases** | Local work with sufficient invariants, thread/serviceability/GC optimizations | Work requiring JVM-wide halt of Java heap mutation |
| **Direct public Java API?** | **No** | **No** general public API to "force global safepoint" |
| **Guarantees zero pauses?** | **No** for targets; other concurrent STWs can still occur | VM-wide pause under protocol conditions |
| **Eliminates GC STW?** | No | Specific GC phases use global safepoints |
| **Usability on virtual threads** | Does not auto-map 1:1 to every virtual thread | Depends on JVM/carrier model and subsystem |
| **How to observe** | Appropriate JVM source/diagnostic logs; not all handshakes are logged | `-Xlog:safepoint`, JFR safepoint events |
| **Portability** | HotSpot internal detail, varies by JVM/JDK | General STW safepoint concept, though details are VM-specific |

### 6.1. A memorable summary

A **global safepoint** is like "requiring all relevant employees to pause together to update the entire ledger." A **single-thread handshake** is like "only checking one employee's status when they are at a safe checkpoint; colleagues can keep working."

Metaphors do not replace specifications. In practice, VM operations involve locks, barriers, threads, and stricter invariant requirements than human actions; having a local mechanism does not mean it can be applied to every operation.

## 7. Single-Thread Handshake and "All-Threads Handshake" Also Differ

JEP 312 allows callbacks to execute on **one or more JavaThreads**. Even if the JVM requests a callback across a large set—or all JavaThreads—it does not automatically become a **global safepoint**.

~~~text
All-thread handshake (intuition):

A: ──[callback A]───► continues processing
B: ─────────[callback B]──► continues processing
C: ─────[callback C]──────► continues processing

All targets receive the operation; no forced wait for everyone to finish simultaneously.
~~~

Differences:

- Each thread executes the callback when in **its own safe state**.
- Completion for one thread can allow **that thread to resume**, rather than all waiting on a global resume barrier.
- **The execution timestamp on A can differ from the execution timestamp on C**.
- An operation needing a **consistent whole-heap snapshot at one point in time** cannot simply replace a global safepoint by asking A now and C later.
- If a specific VM mechanism must wait for all callbacks to finish to return an aggregated result, the **requesting thread** may wait; that **does not mean targets that already finished are forced to stay idle the whole time**.

### 7.1. Consistency: a data example

Suppose A and B both increment related counters:

~~~text
t1: handshake A, read counterA=7
t2: A and B continue modifying data
t3: handshake B, read counterB=10
~~~

One cannot infer that `(7,10)` is an atomic snapshot of the entire system at one instant. For a consistent snapshot, applications need business-appropriate synchronization or snapshot protocols; on the JVM side, corresponding global invariants are needed.

**Spotting the fallacy:** "Handshakes were invoked on all threads, so the collected data means all threads stopped at the exact same moment." That is **not** guaranteed by JEP 312.

## 8. Polling Mechanism and Safepoint-Safe State

HotSpot has checks when a thread executes interpreted or JIT-compiled Java code at safe locations. JEP 312 ties into **per-thread polling** so the VM can signal a specific target instead of only raising a single shared global flag.

A simplified path:

~~~text
VM/service needs handshake on JavaThread B
           |
           v
Enqueue operation into B's state/queue
           |
           v
Arm polling / processing condition on B
           |
           +----> If B runs Java, B reaches safe poll and self-processes
           |
           +----> If VM verifies B is in an appropriate safe state,
                  VM thread can process on its behalf
           |
           v
Callback executes safely
           |
           v
Clean up handshake state; B resumes when conditions allow
~~~

This is an **architectural model** for learning, not a promise about exact queue structures in every HotSpot version. `handshake.cpp`/`handshake.hpp` may change details, locks, helper threads, and polling methods between releases.

### 8.1. Do not arbitrarily read/write a mutating stack

While a JavaThread is running, its stack, registers, and GC roots can change with every executed instruction. If the VM wants to inspect sensitive info, it must wait for **a state with appropriate invariants** or coordinate that thread. Callbacks execute only when this holds; that is the meaning of "handshake in safepoint-safe state."

### 8.2. Not every request is handled instantaneously

Even when targeting a single thread, a handshake can be delayed because:

- The target has not yet reached a suitable polling/safe transition point.
- The target is in a native/JNI/VM state needing a special protocol.
- The thread is in synchronization conditions hindering progress.
- The target has long work on a code path with limited check frequency.
- The OS scheduler has not granted CPU time yet.
- The VM is executing or waiting on another operation needing coordination.
- Lock/monitor contention or subsystem-internal conditions.

Thus **narrow-scope handshake** does not mean **real-time deadline**. It reduces one **source** of global overhead, without guaranteeing zero latency or an upper bound fixed to a single number.

### 8.3. Native threads and JNI

A JavaThread executing native code differs from one modifying the Java heap via bytecode. HotSpot can evaluate whether that state is safepoint-safe, requires executing the callback on its behalf, or must wait for a transition. Upon returning to Java, relevant safepoint/handshake checks still apply.

**Do not claim** all native OS threads are halted at a global safepoint; nor claim every JNI thread can have callbacks run immediately without state checks. Specific details depend on the protocol and JDK.

## 9. Improvements Enabled by JEP 312 and Limits to Understand

JEP 312 is a **building block** inside HotSpot:

- Allows subsystems needing work on **a single JavaThread** to avoid requesting a global safepoint in safe cases.
- Forms the basis for **thread-local processing** optimizations, thread stack/serviceability work, and GC improvements in later JDKs.
- Can reduce the **frequency or scope** of global stops caused by operations that previously needed VM-wide coordination.
- Can improve scalability when there are many JavaThreads.
- Does not require changing application Java source; normal Java concurrency APIs continue to work.

**But do not infer that:**

1. JEP 312 eliminated global safepoints.
2. It turned an STW collector into a fully concurrent one.
3. Every thread dump/stack trace on every JDK uses only handshakes.
4. Every JVMTI operation runs without blocking other threads.
5. Handshake callbacks are user-defined Java lambdas.
6. Handshake cost is always lower than a global safepoint in every workload.
7. Having handshakes means an application can never see latency spikes.
8. Legacy/removed optimizations such as **biased locking** are modern advice for leveraging JEP 312.

### 9.1. Do not use biased locking as a modern configuration example

Historical documents on JEP 312 sometimes mention revoking biased locks locally instead of stopping all threads. However, **biased locking was disabled and then removed in newer JDKs**. This lesson cites it only as **historical context for design motivation**, not as advice to enable `-XX:+UseBiasedLocking` or related flags on modern JDKs.

A durable way to learn: focus on the **safepoint/handshake protocol**, rather than relying on a locking optimization that once existed and is now gone.

## 10. GC and Handshakes: Why Does Stop-the-World Still Exist?

A garbage collector must examine reachable objects and may need to update/relocate objects, GC roots, or class metadata. How this is done depends on the collector algorithm and specific phase.

- In **G1**, Young/Mixed pauses and the Full GC path still contain **STW** phases.
- Some modern collectors perform extensive concurrent work and use sophisticated thread coordination techniques where thread-local processing can help.
- Certain operations on **thread stacks/roots** can be optimized via per-thread handshakes when invariants and the collector permit.
- Operations requiring a **global safepoint** or suitable global synchronization still exist.

### 10.1. Do not say "with handshakes, GC never pauses"

Two different requirements:

~~~text
A. Operation: update/inspect info specific to thread B.
   Can use a thread-local handshake if invariants permit.

B. Operation: process heap/roots under a global invariant requiring
   mutators to pause simultaneously.
   Requires global synchronization/safepoint per the algorithm.
~~~

JEP 312 makes case A easier to do **without a global safepoint**. It does not magically turn B into A.

### 10.2. A safepoint for a VM operation is not necessarily a Full GC

A log `Safepoint "G1CollectFull"` explicitly names a GC-related VM operation; yet the JVM also triggers safepoints for other reasons. Do not conflate **safepoint count** with **Full GC count**. When investigating latency, classify the cause and duration of each event type.

### 10.3. Parallel G1 Full GC is still STW

**Parallel** Full GC (JEP 307, also in Java 10) means multiple GC workers operate concurrently with each other **while the application is paused**. It is a **different** concept from JEP 312 thread-local handshakes. Parallelizing GC work does not mean Java mutators can keep running without violating invariants.

## 11. Latency Implications: Coordination Scope Matters More Than Thread Count

### 11.1. Global safepoints have two main latency components to analyze

A conceptual model:

~~~text
Global elapsed time
≈ time for required JavaThreads to reach safepoint
+ VM operation time at safepoint
+ thread release/resume overhead
~~~

In logs/JFR, components may carry different names depending on version. Large **time to safepoint** can be caused by one thread reaching a safe state slowly; large **time at safepoint** can come from the operation itself (e.g., GC) taking time.

Do not lump everything together as "GC stop time," especially when not every event is GC.

### 11.2. Thread-local handshakes have a different waiting scope

A request targeting only B may need to wait for **B** to become safepoint-safe, run the callback, and resume. Threads A/C are not directly blocked merely because B has not finished yet. If a request targets 100 threads, completing the whole operation may require waiting for 100 callbacks, yet each target can be released independently.

**Performance implication:** If thread C is slow reaching a safepoint, a global safepoint can be delayed by C; a handshake solely for B generally **does not have to wait for C**. Still, locks, VM operations, or the scheduler can cause indirect dependencies; never advertise "handshaking B can never be affected by C."

### 11.3. No universal speedup formula

You cannot state "with 1000 threads, handshakes are 1000x faster" or "each handshake costs exactly one poll." Workload, thread states, machine topology, VM implementation, target count, and concurrent operations all matter.

Measure real request **latency distributions**, **global safepoint pauses**, GC latency, and VM operation counts. Use JFR/GC logs/async profilers suitable for your environment, rather than deducing performance solely from a JEP name.

## 12. Standalone Java 17+ Example: Simulating Coordination Scope

**Critical note on accuracy:** There is no public Java API to instruct HotSpot to execute `Handshake::execute` for an arbitrary JavaThread. The program below uses **two application workers**, queues, and `CountDownLatch` to **simulate the difference in coordination scope**. It is **not** code invoking JEP 312 inside the JVM. After the simulation, the program invokes `System.gc()` in a controlled test environment to trigger an observable global safepoint event in the logs.

### 12.1. Logical model

~~~text
Round 1 – Hold only target:
  target: [job checkpoint -> wait for release]  ... then resume
  other:  [finishes a job]                      ... stays active

Round 2 – Hold both workers:
  target: [checkpoint] ... held until releaseBoth
  other:  [checkpoint] ... held until releaseBoth
  subsequent jobs: not run while both workers are held
  releaseBoth -> both resume and execute post-barrier jobs
~~~

These are **application-level cooperative controls** for illustration, completely different from a VM global safepoint: beyond the two demo workers, the main thread and other JVM threads keep running. When a real global safepoint occurs, HotSpot's protocol applies to the JavaThreads the JVM needs to stop.

### 12.2. Complete Java program

Save with exact name **`HandshakeScopeDemo.java`**:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class HandshakeScopeDemo {
    private static void await(CountDownLatch latch) {
        try {
            if (!latch.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Checkpoint timeout");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted", ex);
        }
    }

    private static final class Worker extends Thread {
        private static final Runnable STOP = () -> { };
        private final BlockingQueue<Runnable> commands = new LinkedBlockingQueue<>();

        Worker(String name) {
            super(name);
        }

        void submit(Runnable task) {
            commands.add(task);
        }

        void shutdown() {
            commands.add(STOP);
        }

        @Override
        public void run() {
            try {
                while (true) {
                    Runnable task = commands.take();
                    if (task == STOP) {
                        return;
                    }
                    task.run();
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        Worker target = new Worker("target");
        Worker other = new Worker("other");
        CountDownLatch releaseTarget = new CountDownLatch(1);
        CountDownLatch releaseBoth = new CountDownLatch(1);
        target.start();
        other.start();
        try {
            CountDownLatch targetReady = new CountDownLatch(1);
            CountDownLatch otherDone = new CountDownLatch(1);
            CountDownLatch targetContinued = new CountDownLatch(1);
            target.submit(() -> {
                targetReady.countDown();
                await(releaseTarget);
            });
            await(targetReady);
            other.submit(otherDone::countDown);
            await(otherDone);
            System.out.println("single-target-held=" +
                    (releaseTarget.getCount() == 1));
            System.out.println("other-progressed=true");
            releaseTarget.countDown();
            target.submit(targetContinued::countDown);
            await(targetContinued);
            System.out.println("target-resumed=true");

            CountDownLatch bothReady = new CountDownLatch(2);
            CountDownLatch bothDone = new CountDownLatch(2);
            AtomicInteger completed = new AtomicInteger();
            Runnable hold = () -> {
                bothReady.countDown();
                await(releaseBoth);
            };
            target.submit(hold);
            other.submit(hold);
            await(bothReady);
            Runnable afterward = () -> {
                completed.incrementAndGet();
                bothDone.countDown();
            };
            target.submit(afterward);
            other.submit(afterward);
            System.out.println("both-workers-held=" +
                    (releaseBoth.getCount() == 1));
            System.out.println("tasks-before-release=" + completed.get());
            releaseBoth.countDown();
            await(bothDone);
            System.out.println("tasks-after-release=" + completed.get());
        } finally {
            releaseTarget.countDown();
            releaseBoth.countDown();
            target.shutdown();
            other.shutdown();
            target.join(5000);
            other.join(5000);
        }
        System.out.println("workers-finished=" +
                (!target.isAlive() && !other.isAlive()));
        System.gc();
    }
}
~~~

### 12.3. Verified compile and run commands

~~~bash
javac --release 17 -encoding UTF-8 HandshakeScopeDemo.java

java -XX:+UseG1GC \
     -XX:-DisableExplicitGC \
     -XX:-ExplicitGCInvokesConcurrent \
     -Xlog:handshake=debug,safepoint=info:file=vm.log \
     HandshakeScopeDemo
~~~

On Windows PowerShell, use a single line because POSIX `\` is not a PowerShell line-continuation character:

~~~powershell
javac --release 17 -encoding UTF-8 HandshakeScopeDemo.java
java -XX:+UseG1GC -XX:-DisableExplicitGC -XX:-ExplicitGCInvokesConcurrent "-Xlog:handshake=debug,safepoint=info:file=vm.log" HandshakeScopeDemo
~~~

Flags:

- `UseG1GC`: selects the G1 collector so explicit GC events are easy to identify.
- `DisableExplicitGC` with `-`: ensures `System.gc()` is not ignored in the test environment.
- `ExplicitGCInvokesConcurrent` with `-`: avoids redirecting the explicit request to a concurrent path in the HotSpot test configuration.
- `-Xlog:...:file=vm.log`: writes diagnostic logs to a **file**, keeping stdout clean.
- `handshake=debug` may produce no log lines if the workload triggers no events logged at that level by the JVM. **Absence of handshake logs does not prove JEP 312 is disabled**.
- `safepoint=info`: logs global safepoint events emitted by HotSpot at that level.

**Do not put frequent `System.gc()` calls in production to "monitor handshakes"**; this is a test operation and can cause STW pauses. On another VM/collector/config, the GC request may be ignored or redirected and might not produce the exact same event as the example.

### 12.4. Verified exact stdout

~~~text
single-target-held=true
other-progressed=true
target-resumed=true
both-workers-held=true
tasks-before-release=0
tasks-after-release=2
workers-finished=true
~~~

These lines are independent of thread IDs and scheduler timing because the program uses latches to synchronize printing. On an extremely slow or long-stalled machine, the 5-second timeout may cause the demo to throw an exception rather than print everything; this is an **intentional test guard**, not a VM handshake latency guarantee.

### 12.5. Line-by-line explanation

1. `single-target-held=true`: after `target` signaled ready, `target`'s release latch was still closed.
2. `other-progressed=true`: the other worker completed a job while `target` was still held at the checkpoint.
3. `target-resumed=true`: `target` processed its next job once its own latch opened.
4. `both-workers-held=true`: both demo workers reached the barrier and had not yet been released.
5. `tasks-before-release=0`: neither of the two tasks queued **after the barrier** had run while both workers were held.
6. `tasks-after-release=2`: both workers finished their tasks after the barrier was released.
7. `workers-finished=true`: workers exited cleanly and joined successfully.

**Interpretation warning:** The numbers `0` and `2` are **results of application queues/cooperation**, not global safepoint statistics reported by HotSpot. The global model here is "blocking both demo workers," not blocking the entire JVM.

### 12.6. Verifying a real global safepoint in the log

After the Java command:

~~~bash
grep -i safepoint vm.log
~~~

or in PowerShell:

~~~powershell
Select-String -Path .\vm.log -Pattern "Safepoint"
~~~

In the tested JDK/HotSpot, the log contains an event equivalent to:

~~~text
[info][safepoint] Safepoint "G1CollectFull",
  Time since last: ... ns,
  Reaching safepoint: ... ns,
  At safepoint: ... ns,
  Leaving safepoint: ... ns,
  Total: ... ns
~~~

The output above **abbreviates environment-specific numbers/timestamps** and is not byte-for-byte output. This event was triggered by `System.gc()` in the test configuration and is a **real global safepoint**, distinct from the simulated latches above.

In this HotSpot JDK run, the logfile recorded the global safepoint `G1CollectFull` and printed no handshake debug lines; that is completely expected because the Java demo **does not directly request a VM handshake**, and logging/internal operations also depend on the version.

## 13. Why Aren't `Thread.getStackTrace()` or `ThreadMXBean` Public Handshake APIs?

`Thread.getStackTrace()`, `Thread.getAllStackTraces()`, and `ThreadMXBean.getThreadInfo(...)` are **Java management/diagnostic APIs** used to retrieve thread information.

~~~java
Thread target = Thread.currentThread();
StackTraceElement[] stack = target.getStackTrace();
System.out.println(stack.length > 0);
~~~

This example shows only **public stack inspection**. It does not state that a HotSpot handshake callback is dispatched to the target, does not guarantee whether the runtime uses or avoids a global safepoint, and does not let a Java program control how HotSpot collects stacks.

**Do not infer:**

- "Because only B's stack was requested, the JVM definitely used a local handshake for B."
- "Because `getAllStackTraces()` was called, the JVM definitely stopped the whole application."
- "A stack snapshot returned by the API is an atomic snapshot of all threads."
- "Reading thread info is an operation with zero pause/overhead."

How the JVM implements diagnostic APIs is an **implementation detail that can vary by JDK, vendor, flags, and thread state**. If your goal is optimizing production profiling, measure directly with JFR/an appropriate profiler and check JDK release notes rather than guessing from method names.

### 13.1. Which public APIs relate to managing threads?

- `Thread.interrupt()`: asks a thread to cooperatively exit interruptible operations or check interrupt state; not a VM handshake.
- `Thread.join()`: caller waits for target to finish; not a global safepoint.
- `CountDownLatch`/`Phaser`/`CyclicBarrier`: intentional synchronization of application threads; do not execute JVM safepoints on their own.
- `LockSupport.park/unpark`: parking management primitives; do not grant permission to read arbitrary running thread stacks.
- `ThreadLocal`: per-thread state storage; its name contains "thread local" yet it is **not directly related** to JEP 312.
- `ThreadMXBean` and `JFR`: observation tools; not APIs to dispatch arbitrary handshake callbacks.

### 13.2. Avoid unsafe thread-stopping APIs

Operations like `Thread.stop`, `Thread.suspend`, and `Thread.resume` have been deprecated/removed or strongly warned against in modern Java due to severe risks of breaking invariants, retaining locks, or corrupting state. **Do not** use them to mimic or "self-implement thread-local handshakes" in applications.

Instead, use **cooperative cancellation**, interruption, latches, executors, and structured concurrency per supported API/JDK when the real problem is coordinating application threads.

## 14. Logging: Distinguishing Safepoint and Handshake Events

### 14.1. Query which log tags the current JDK supports

~~~bash
java -Xlog:help
~~~

Look for tags such as `safepoint` and `handshake` when supported by the HotSpot version. Do not hardcode tag combinations without checking the runtime, as JVM vendors and releases can differ in diagnostic logging details.

### 14.2. Observing only global safepoints

~~~bash
java -Xlog:safepoint=info:file=safepoints.log -jar app.jar
~~~

If more detail is needed on a supporting HotSpot:

~~~bash
java -Xlog:safepoint*=debug:file=safepoint-detail.log -jar app.jar
~~~

Explanation:

- `safepoint=info` generally focuses on global events.
- `safepoint*=debug` enables additional tag combinations/verbosity; can generate significant log volume/overhead.
- **Absence of global safepoint events in an interval** does not mean "no handshakes occurred."
- **Presence of safepoint events** does not mean JEP 312 is disabled or every VM operation requires STW.

### 14.3. Observing handshakes (best-effort)

~~~bash
java -Xlog:handshake=debug:file=handshakes.log -jar app.jar
~~~

Log levels/tags may not emit all internal handshakes at that level; log content depends on the JDK and subsystem. Do not try to determine exact handshake counts by counting a few log lines when JDK docs do not promise that coverage.

### 14.4. Do not enable verbose logging by default on every production instance

- Trace/debug logging can impact throughput and I/O.
- Size/rotation/retention must be bounded; thread names/stacks can contain sensitive info.
- Enable experimentally in representative environments or for bounded intervals under appropriate operational controls.
- Read the exact JDK manual to confirm logging syntax and available tags.
- When comparing latency, ensure logging variables do not differ between baseline and test configurations.

## 15. JFR and Safepoint Analysis

**Java Flight Recorder (JFR)** helps capture runtime events (depending on recording configuration, thresholds, and JDK version). Events related to safepoints may appear with names such as:

- `jdk.SafepointBegin`.
- `jdk.SafepointEnd`.
- `jdk.SafepointStateSynchronization`.
- `jdk.ExecuteVMOperation` (carrying VM operation/safepoint fields in supporting builds).
- Other GC-related events to determine pause/cause.

**Not every JDK's JFR has the same default enabled event set or thresholds**, and not every thread-local handshake has its own observable JFR event.

### 15.1. A current observation workflow

1. Create a JFR recording according to application/JDK policy.
2. Run a representative workload.
3. Open the recording in JDK Mission Control or run `jfr print` (where supported by CLI).
4. Inspect global safepoint events, VM operation names, and durations.
5. Correlate with GC pauses, thread counts, CPU saturation, and request latency.
6. If you need to know whether a specific subsystem uses handshakes, consult docs/changelogs/HotSpot source **for the exact release** rather than guessing from graphical profiles.

Example CLI to inspect some events (substitute your actual recording file):

~~~bash
jfr print --events jdk.SafepointBegin,jdk.SafepointEnd recording.jfr
~~~

Run only when `recording.jfr` actually exists; uncollected events will not appear. Never use `Thread.stop` or force Full GCs to record JFR on production workloads.

### 15.2. Classifying durations

If there is a long global safepoint:

- Large **Reaching safepoint**: investigate why JavaThreads reached the safe point slowly.
- Large **At safepoint**: investigate what the VM operation/GC was doing.
- Large **Leaving safepoint**: inspect release/restoration duration.
- High **request latency** with no matching safepoint: check CPU scheduling, locks, DB/network, JIT, OS, and other causes.
- High **handshake work volume** does not automatically imply global pauses: separate local scope from aggregate overhead.

## 16. Thread States, Native Code, and Edge Cases to Understand

### 16.1. Thread not running Java when a request arrives

If a JavaThread is:

- Blocked in a JVM primitive;
- Waiting on I/O;
- In native code/JNI;
- Preempted by the OS;
- Executing JIT or compiler-generated code;

HotSpot has distinct mechanisms/conditions to determine whether the thread is already safepoint-safe or must wait until it performs a suitable transition/poll. **Do not** invent a simplistic algorithm like "always interrupt to force a handshake" because it does not match the VM protocol.

### 16.2. Non-target threads can still be blocked for other reasons

A handshake for B does not require a global safepoint, yet A may fail to progress because:

- A is waiting on a lock held by B.
- A is starved of CPU scheduler time.
- Concurrently, the VM runs an STW GC.
- A itself is waiting on network, I/O, or conditions.
- A suffers backpressure or thread pool starvation.

Therefore, the accurate statement is **"the local handshake mechanism does not itself force non-target threads to stop,"** not **"all non-target threads always run continuously without any interruption."**

### 16.3. Waiting at a safe state does not mean the app must call `Thread.yield`

The interpreter/JIT/VM manages safepoint polling. Developers do not need to insert `Thread.yield()` or `sleep(1)` into loops to "make JEP 312 work." Patching an application by adding sleeps to fix an undiagnosed handshake issue can worsen both throughput and latency.

## 17. Java 21+ Virtual Threads and Avoiding Wrong Conclusions

Since Java 21, **virtual threads** became a standard feature (JEP 444). Java API virtual threads do not map 1:1 to a native OS thread across their entire lifecycle: they can be mounted/unmounted onto **carrier platform threads**.

JEP 312 is a **HotSpot mechanism for handling JavaThreads/VM runtime**, so do not assume:

- "One virtual thread corresponds to its own handshake poll page just like an OS thread."
- "With one million virtual threads, the VM must handshake one million kernel threads simultaneously."
- "Thread-local handshake is a public API to suspend a virtual thread."
- "Global safepoints do not affect virtual-thread workloads."

Carriers, heap roots, continuation stacks, and runtime schedulers have their own safety rules. If investigating handshake impacts with virtual threads, read documentation and JVM source **for the exact JDK version**. To learn local vs. global scope of JEP 312, master the JavaThreads/HotSpot model before applying it to virtual-thread systems.

## 18. Performance Experiments: Properly Evaluating Local Coordination Benefits

A two-thread test lasting a few milliseconds **is insufficient** to measure JVM handshake improvements. Responsible performance analysis requires:

1. Locking down JDK build/vendor and VM flags.
2. Using real workloads or appropriate stress workloads.
3. Verifying whether the operation of interest **actually uses thread-local handshakes** on that JDK.
4. Not assuming a Java public API equals an internal handshake.
5. Measuring global safepoint counts and durations using JFR/`-Xlog:safepoint`.
6. Measuring application throughput/latency, especially p95/p99.
7. Checking platform JavaThread counts, JNI/native time, and CPU busyness.
8. Recording GC type/heap, JIT, allocation rate, class loading, and relevant thread dumps.
9. Comparing configurations with identical CPU/memory resources and I/O load.
10. Repeating runs and inspecting distributions instead of a single "pretty" number.
11. Separating reductions in **time-to-safepoint** from reductions in **VM operation duration**.
12. Checking side effects: CPU overhead from many local callbacks/diagnostics.
13. Not enabling experimental/removed JVM flags just expecting local handshakes.
14. Clearly stating limits: results on one JDK do not automatically hold across all JVM implementations.

### 18.1. Hypothetical scope example

Suppose there are 500 platform threads and an operation only needs to check the state of thread #7:

~~~text
Before an appropriate local mechanism existed:
  might need to coordinate hundreds of threads via a global safepoint

With JEP 312 when the operation qualifies:
  request handshake for thread 7;
  remaining threads are not targets of this operation
~~~

This illustrates **scope**, not a 500x speedup measurement. If thread 7 is in an unsafe position or the operation is blocked on a lock, the handshake can still be slow. If the operation genuinely demands whole-heap synchronization, a global safepoint may still be the right approach.

## 19. Operational Scenarios: Thread Dumps, GC, and Service Monitoring

### Scenario A – Investigating a thread with a suspicious stack

A profiler/serviceability tool may need info on one platform JavaThread. Thread-local handshakes give the JVM an available mechanism to coordinate that thread individually on suitable internal paths. However, **do not claim** a specific Java API always uses handshakes; that belongs to implementation.

Recommended actions:

1. Use supported diagnostic tools/public APIs.
2. Check the runtime JDK version.
3. Verify whether the collector/profiler/VM operation has global impact.
4. Measure overhead if sampling at high frequency.
5. Do not use `Thread.suspend`/`stop` to "freeze" the target for stack reading.

### Scenario B – Logs show `Safepoint "G1CollectFull"`

This is an event about a **global safepoint/Full GC**, not proof of a single-thread handshake. You should:

1. Determine the cause of the Full GC and its STW duration.
2. Inspect heap occupancy, allocation rate, and pause logs.
3. Not expect JEP 312 to handle Full GC without pausing mutators.
4. Address the root cause of GC pressure or consider collector/heap sizing per application goals.
5. Compare business latency against recorded GC events.

### Scenario C – Application has many threads and high safepoint latency

Thread count is one factor, not the whole story. Check time-to-safepoint, native states, monitor contention, OS scheduling, GC work, and VM operations. Local mechanisms help when operations **do not need** global scope; if an operation truly needs a global safepoint, merely increasing or decreasing application thread count will not eliminate that requirement.

### Scenario D – Optimizing profiling and stack sampling

Modern profilers may use multiple technologies: JVMTI, JFR, AsyncGetCallTrace/AsyncGetStackTrace depending on runtime, thread-local protocols, or native sampling. Not all sampling methods share the same precision or pause impact. Pick tools based on goals and current documentation; verify data correctness/overhead in production-like environments.

### Scenario E – Interpreting handshake log counts

If `-Xlog:handshake=debug` outputs zero events:

- The workload may not have triggered corresponding logs;
- The tag level may not be verbose enough;
- The operation may have taken a path not logged in the current version;
- No code path triggering a handshake was exercised.

**Do not** conclude JEP 312 is disabled solely from 0 log lines. Conversely, seeing handshake logs does not prove the application has zero other STW events.

## 20. Common Reasoning Errors

| False claim | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "A local handshake stops all Java threads" | Scope can be just one JavaThread | Only targets need coordination |
| "Global safepoint means stopping all OS native threads" | Native/VM threads follow different rules | STW primarily halts Java mutator execution |
| "JEP 312 eliminated global safepoints" | Some VM/GC operations still require global scope | Handshakes only replace eligible cases |
| "Handshake callback definitely runs on target" | VM thread can handle it on behalf when safe | Self/VM-thread paths |
| "Just calling `Thread.interrupt` is a handshake" | Interrupt is a Java cooperation primitive | Distinct from internal HotSpot protocol |
| "`ThreadLocal` enables thread-local handshakes" | ThreadLocal only stores per-thread data | Not directly related to JEP 312 |
| "All-thread handshake equals global safepoint" | Targets can process and resume independently | No global barrier for a single shared instant |
| "All-thread handshake gives an atomic snapshot" | Callbacks can happen at different times | Requires separate synchronization/snapshot protocol |
| "Handshakes are always instant" | Requires safepoint-safe state/polls, scheduling | No hard real-time guarantee |
| "Non-target threads never pause" | Locks/GC/scheduler/IO still apply | They are simply not forced to stop by the handshake |
| "If G1 Full GC is still STW, JEP 312 is broken" | Full GC has a different global scope | Both mechanisms coexist |
| "JEP 307 and 312 are the same improvement" | JEP 307 parallelizes Full GC; JEP 312 enables local handshakes | Distinguish GC algorithms from coordination scope |
| "Every Java stack trace API definitely uses handshakes" | Implementation depends on JDK/tool | Do not guess from public method names |
| "Thread WAITING is always a JVM safepoint" | Java state differs from VM safe state | Read concepts accurately |
| "Delay reaching poll means the thread is buggy" | Delays can be valid due to code path/JNI/OS | Analyze states and safepoint timings |
| "No handshake logs means the feature does not exist" | Log coverage/tag/level may be partial | Check JDK source/docs |
| "Global safepoint count equals Full GC count" | Safepoints have many causes | Classify event causes |
| "Two-latch benchmark proves HotSpot JEP 312 is fast" | Latches only model application-level behavior | Demo illustrates scope, not VM benchmark |
| "Virtual thread = one OS JavaThread each" | Virtual threads have carriers | Do not apply a 1:1 model |
| "Disable biased locking to trigger handshakes" | Biased locking is no longer a current optimization | Read only as history; avoid old flags |

## 21. Self-Check Exercises with Answers

**Exercise 1.** Which JEP added thread-local handshakes in Java 10?

**Answer:** **JEP 312 – Thread-Local Handshakes**.

**Exercise 2.** Does a handshake for thread B force A and C to stop Java execution?

**Answer:** No; the operation only needs to coordinate B. A/C can continue, barring independent causes such as STW GC, scheduling, or locks.

**Exercise 3.** Does a global safepoint mean all native OS threads halt completely?

**Answer:** No. VM/GC/non-Java threads can continue; Java threads in native/JNI state have special rules. The goal is holding Java mutators in a VM-wide safe state.

**Exercise 4.** Can a handshake callback run only on the target JavaThread itself?

**Answer:** No. The JEP describes target self-processing or the VM thread performing it on the target's behalf when the target's state is sufficiently safe.

**Exercise 5.** Why shouldn't a callback run arbitrarily while the target is modifying its stack?

**Answer:** Because references/registers/GC roots may be changing; the VM needs a safepoint-safe state to preserve invariants.

**Exercise 6.** Does a thread being in `WAITING` mean it has executed a handshake?

**Answer:** No. `WAITING` is a Java-level state; it does not prove a pending or completed HotSpot handshake.

**Exercise 7.** Does an all-thread handshake automatically produce an atomic snapshot for all threads?

**Answer:** No. Callbacks can occur at different times and each thread continues independently.

**Exercise 8.** Why can a global safepoint be slow when a single thread is not yet safe?

**Answer:** Because the VM must wait for required JavaThreads to reach a safepoint-safe state before performing the global operation.

**Exercise 9.** Is there a Java SE public API `Thread.handshake`?

**Answer:** No. JEP 312 is an internal HotSpot mechanism.

**Exercise 10.** Does `Thread.interrupt()` replace JVM handshakes?

**Answer:** No. Interrupt is an application-level cooperative signal; it does not carry VM-safety invariants like a handshake.

**Exercise 11.** Is `ThreadLocal` used to invoke JEP 312?

**Answer:** No. `ThreadLocal` is for per-Java-thread private data.

**Exercise 12.** Why does `Pause Full` still exist after Java 10?

**Answer:** Because certain GC operations require global synchronization/STW; JEP 312 does not remove them.

**Exercise 13.** How do JEP 307 and JEP 312 differ?

**Answer:** JEP 307 parallelizes the fallback G1 Full GC while remaining STW. JEP 312 allows the JVM to execute callbacks with thread-local scope instead of a global safepoint when eligible.

**Exercise 14.** What does the demo printing `other-progressed=true` prove?

**Answer:** In an **application-level** model, worker `other` finished a job while `target` was held at a latch. It is not proof that the VM invoked an internal handshake.

**Exercise 15.** Does `tasks-before-release=0` prove the whole JVM is STW?

**Answer:** No. Both demo workers were at a barrier while the main thread kept running; this differs from a real global safepoint.

**Exercise 16.** What is the `Safepoint "G1CollectFull"` event in `vm.log`?

**Answer:** A real global safepoint in HotSpot related to a G1 Full GC operation in the test configuration; not a handshake event directly issued by the application.

**Exercise 17.** Does having no `handshake` lines in debug logs prove JEP 312 is disabled?

**Answer:** No. One must consider code paths, log tags/levels, and JDK version; internal handshakes are not required to log lines for every event.

**Exercise 18.** Why aren't thread-local handshakes "free"?

**Answer:** Coordination, polling, callbacks, and potentially waiting for the target to reach a safepoint-safe state still have cost.

**Exercise 19.** If non-target A is blocked on a lock held by B, does a handshake for B guarantee A immediately resumes?

**Answer:** No. A is not asked to stop by the handshake, yet it still depends on existing lock contention.

**Exercise 20.** Is using `Thread.stop` to simulate stopping a target safe?

**Answer:** No. `stop`/`suspend`/`resume` APIs have been deprecated/removed or discouraged because they violate invariants; use cooperative mechanisms and current public concurrent APIs.

**Exercise 21.** Do virtual threads from Java 21 map to separate OS threads?

**Answer:** No. They are mounted by a scheduler onto carrier platform threads; do not assume one virtual thread equals an independent HotSpot JavaThread in every state.

**Exercise 22.** When investigating latency, should you measure only the duration of a single GC event?

**Answer:** No. Separate time-to-safepoint, at-safepoint time, GC causes, application latency, CPU scheduling, and other workload factors.

**Exercise 23.** When should a global safepoint be used instead of a per-thread handshake?

**Answer:** When an operation genuinely needs JVM-wide invariants/consistency across an interval that per-thread snapshots cannot guarantee.

**Exercise 24.** Does JEP 312 force developers to rewrite `Runnable`/`Executor` code?

**Answer:** No. It is an internal VM mechanism; applications do not need to integrate directly to benefit from runtime usage of it.

## 22. Checklist for Reading Logs or Analyzing the JVM

1. **Which JVM is being analyzed?** Specific HotSpot/OpenJDK version/vendor/flags?
2. **Does the operation truly need a VM-wide stop?** If not, local coordination may be used.
3. **Is it single-thread, multi-thread, or global synchronization?**
4. **Are all-thread handshakes being confused with a global safepoint?**
5. **Are callbacks executed in a safe state?** Do not assume stacks can be read arbitrarily.
6. **Are Java-level WAITING and VM safepoint-safe distinguished?**
7. **Are internal JVM handshakes distinguished from Java interrupt/latch/ThreadLocal?**
8. **Is official JEP 312 used instead of old JVM flag tricks?**
9. **Are safepoint causes/times logged on the exact target JDK?**
10. **Is it understood that handshake events may not appear at the enabled log level?**
11. **Are time-to-safepoint and at-safepoint measured separately when diagnosing latency?**
12. **Are GC collector/Full GC events separated from other safepoints?**
13. **Is global latency examined alongside request p95/p99?**
14. **Are speedup predictions avoided based solely on thread counts?**
15. **Are JNI/native code, OS scheduling, and lock contention checked?**
16. **Is it understood that per-thread observation does not guarantee a global atomic snapshot?**
17. **Are `Thread.stop/suspend/resume` and unsupported tricks avoided?**
18. **Are platform vs. virtual threads distinguished when applying to JDK 21+?**
19. **Are diagnostics used with appropriate logging overhead/rotation?**
20. **Is demo scope kept separate from internal JVM experimentation?**
21. **Are identical runtimes/builds/VM flags compared in before-and-after benchmarks?**
22. **Does reporting clearly distinguish spec/JEP, environmental observations, and assumptions?**

## 23. Official Documentation and Still-Applicable References

1. [OpenJDK JEP 312 – Thread-Local Handshakes](https://openjdk.org/jeps/312): defines the Java 10 goal, callbacks on JavaThreads in a safe state, and avoiding global VM safepoints when appropriate.
2. [Oracle – Introducing Java SE 10](https://blogs.oracle.com/java/introducing-java-se-10): Java 10 JEP listing including JEP 312 and description of callbacks without global safepoints.
3. [OpenJDK – HotSpot Handshake source (`handshake.hpp`)](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/handshake.hpp): handshake structure in current JDKs; VM internals can change across releases.
4. [OpenJDK – HotSpot Handshake implementation (`handshake.cpp`)](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/handshake.cpp): VM-internal implementation path, for understanding mechanisms rather than Java public APIs.
5. [OpenJDK – Safepoint implementation (`safepoint.cpp`)](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/safepoint.cpp): global safepoint logic and thread-state handling in modern HotSpot.
6. [Oracle Java SE 17 – java launcher / Unified JVM Logging](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `-Xlog`, log tags/levels/file syntax, and Java launcher configuration effects.
7. [Oracle Java SE 25 – java launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): current info on logging/VM flags on modern JDKs.
8. [Oracle Java SE 17 – Java Flight Recorder CLI](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jfr.html): `jfr print` and inspecting events in recordings.
9. [Oracle Java SE 17 – jcmd](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html): VM diagnostics and starting/dumping JFR when permitted by the JVM.
10. [Oracle Java SE 17 – Thread](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Thread.html): public APIs for lifecycle/interrupt/join, distinct from internal handshakes.
11. [Oracle Java SE 17 – ThreadMXBean](https://docs.oracle.com/en/java/javase/17/docs/api/java.management/java/lang/management/ThreadMXBean.html): public thread diagnostics, without mandating a specific VM handshake implementation.
12. [Oracle Java SE 17 – CountDownLatch](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountDownLatch.html): demo cooperative synchronization and application-level memory consistency.
13. [OpenJDK JEP 444 – Virtual Threads](https://openjdk.org/jeps/444): virtual/platform thread model since Java 21, helping avoid 1:1 OS-thread assumptions when interpreting JEP 312.
14. [OpenJDK HotSpot JFokus – Handshaking Design](https://cr.openjdk.org/~rehn/jfokus2020/JFokus-2020-HotSpot-Handshaking-v5.pdf): slides from HotSpot authors explaining self-processing, VM-thread processing, and per-thread callbacks.
15. [OpenJDK – Historical Handshake header design](https://cr.openjdk.org/~rehn/8185640/v10/Coleen-n-Test-Cleanup-4/webrev/src/hotspot/share/runtime/handshake.hpp.sdiff.html): explicitly notes callbacks are only invoked when JavaThread is safepoint-safe and may be executed by the target or VM thread.

**Summary:** **Thread-local handshakes** (JEP 312, Java 10) allow HotSpot to coordinate one or more JavaThreads **individually**, processing callbacks when they are in a **safepoint-safe** state, without necessarily stopping all threads. **Global safepoints** remain necessary for operations requiring global consistency, including certain GC pauses. **All-thread handshakes** are not global STW by default, because callbacks can run at different times and each thread resumes independently. This is a **HotSpot internal mechanism**, not a public Java API; use Java concurrency primitives only as illustrations of **scope**, and use `-Xlog:safepoint`/JFR to investigate global safepoints in a real VM.