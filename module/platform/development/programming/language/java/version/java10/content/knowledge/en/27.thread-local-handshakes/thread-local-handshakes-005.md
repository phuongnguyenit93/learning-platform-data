# Safe Execution Points and Target Thread Coordination in Thread-Local Handshakes (Java 10+)

## 1. Nature of the Problem

Certain operations inside the **HotSpot JVM** need to observe or manipulate the state of **a specific Java thread** at a moment when the JVM knows the thread's execution structures are sufficiently stable. For example, when a diagnostic tool needs to capture a stack trace of a running thread, reading arbitrarily while that thread's frames and registers are changing may be unsafe.

Before **Thread-Local Handshakes** existed, many operations of this kind had to bring Java threads to a **global safepoint**: all Java threads were coordinated to a state the JVM could safely observe. A significant cost was that **unrelated** threads were also affected.

**JEP 312 — Thread-Local Handshakes**, implemented in **Java 10**, introduced a mechanism allowing the JVM to request a callback (*handshake operation*) for a **target thread**, **without necessarily requiring** a global safepoint solely to perform that operation.

Core idea:

> The JVM coordinates with the target thread, waits for or confirms a **safepoint-safe** state, executes the corresponding operation, and then lets the target thread continue. Unrelated threads do not need to stop simultaneously **solely because of this handshake**.

This mechanism is not a new application-programming API like `Thread.handshake()`; it is **HotSpot internal infrastructure**. Public APIs (such as `Thread.getStackTrace()`) or tools such as JVMTI/JFR may be implemented by the JVM on top of that infrastructure, though how each API is implemented can vary across JVM versions.

### Summary via Two Visualizations

**Global safepoint:**

```text
VM requests globally safe state
                     |
Thread A:  run -> safe stop ----------> resume
Thread B:  run -> safe stop ----------> resume
Thread C:  run -> safe stop ----------> resume
                     | VM performs shared work
                     v
               End safepoint
```

**Thread-local handshake with B as target:**

```text
VM needs to observe B
       |
A:  continues running normally (unless another stop reason exists)
B:  run -> safe point/state -> handshake -> resume
C:  continues running normally (unless another stop reason exists)
       |
       +-- only B needs coordination for the operation dedicated to B
```

The second diagram is a **conceptual** model, not a guarantee that all other threads always run uninterrupted: the scheduler, GC, application synchronization, or **another** VM operation can still delay them.

## 2. Learning Objectives

After this article, you will be able to:

1. Distinguish **global safepoint** from **thread-local handshake**.
2. Explain how a "safe execution point" in the JVM context differs from `Thread.State.WAITING` or `Thread.sleep()`.
3. Describe how HotSpot inserts/checks **safepoint polls** in interpreted and JIT-compiled code.
4. Understand the flow **request → notification → reach safe state → execute → complete → resume**.
5. Distinguish two processing paths: **target thread self-executing the callback** and **a helper/requesting thread executing on its behalf when the target state is already safe**.
6. Understand why another thread's actively mutating stack cannot be read/mutated arbitrarily.
7. Examine states: running Java, blocked, in native code, and during state transitions.
8. Distinguish handshake safety from the **Java Memory Model**, `volatile`, locks, and `happens-before`.
9. Recognize `-Xlog:handshake=info`/`trace` and how to read current HotSpot logs.
10. Run a Java 17+ program capturing stack traces from both a running thread and a waiting thread, observing both execution paths on a supporting JDK.
11. Avoid inferring that every `Thread.getStackTrace()` call always triggers a handshake on every JVM.
12. Understand that handshakes do not imply real-time guarantees or `Thread.interrupt()`.
13. Identify limitations when threads are in JNI/native or when poll points are delayed.
14. Distinguish Java platform threads, internal `JavaThread`, and virtual threads.
15. Avoid treating old internal flags or legacy HotSpot options as a stable API.

## 3. What Is "Safepoint-Safe"?

At the JVM level, an operation touching stacks, object references, or metadata may require a state the VM **knows how to interpret safely**. For instance, the compiler/JVM needs sufficient metadata to locate object references in registers or stack frames; a stack walk requires frames to be in a state observable consistently under runtime mechanisms.

A thread executing JIT machine code can change:

- Program counter.
- Registers holding temporary values.
- Frame layout/stack pointer.
- Object references in registers or on the stack.
- Transition state from Java to VM/native and back.

Therefore, **not every instruction boundary can be treated as a valid moment for the VM to execute any callback**.

**Safepoint-safe** means the JVM has reached or verified a state **under the internal mechanism's contract** such that the requested operation can run without violating thread-state invariants.

This **does not mean**:

- The Java thread called `Thread.yield()`.
- The thread must be in `Thread.State.WAITING`.
- The thread released all Java monitors.
- The thread is CPU-idle.
- All other Java threads have stopped.
- The application reached a transactionally consistent point.
- A programmer can safely write directly to all fields of an object belonging to the target thread.

The scope of "safe" depends on the **operation** and VM control, not a boolean flag decided by the application.

### Safepoint-safe differs from a global safepoint

- **Safepoint-safe thread state:** state of a single thread verified to be suitable for performing a specific VM operation.
- **Global safepoint:** JVM mechanism coordinating **all relevant Java threads** into a safe state to carry out global work.
- **Thread-local handshake:** leverages a safe state **on the target thread**, without always forcing all other threads to participate together.

A global safepoint may occur while an application uses handshakes, yet a handshake itself **does not imply** creating a global safepoint.

## 4. HotSpot's "Checkpoint" (*Poll*)

How a thread running Java detects that the VM needs coordination is via **safepoint polling**. The JVM can place suitable checks at locations the runtime knows how to handle safely, such as:

- Loop backedges/headers in JIT code.
- Method exit or transition points according to compiler strategy.
- Points in interpreted code corresponding to dispatch/branch/return activity.
- **State transitions** between Java, VM, and native that must check safepoint/handshake status before resuming Java execution.

These are **mechanism examples**, not a promise that every Java statement, every bytecode, or every iteration contains a separate poll. Poll placement depends on interpreter, compiler tier, CPU architecture, optimizations, JDK version, and method shape.

JEP 312 enables managing handshake requests at **per-thread granularity**: instead of only a "global poll" mechanism for every JavaThread, the VM can mark/request a specific target thread to respond.

```text
Java / JIT code of thread B

  [execute] -> [execute] -> [poll point] -> [execute]
                                 |
                        Pending handshake?
                           /           \
                         No            Yes
                         |              |
                     continue      enter VM handler
                                        |
                               safepoint-safe state
                                        |
                                process operation
                                        |
                                  resume running
```

A poll acts as a **cooperative point inserted/controlled by the runtime**, not an application instruction `if (handshakeRequested)`.

## 5. Why Let the Target Thread Cooperate?

Suppose a process wants to inspect thread B's stack while B executes a JIT-optimized loop. If another thread arbitrarily reads B's stack/PC/registers, it could see an inconsistent combination of data or lack sufficient metadata to decode frames.

In a handshake:

1. **B is identified** as the thread to observe or operate on.
2. A VM request is attached to handshake state for B.
3. The VM arranges for B to **notice the request** at an appropriate poll point or state/transition.
4. The operation runs only when B is in a **safepoint-safe state**.
5. Execution is **coordinated to prevent both B and a helper thread from running the callback twice**.
6. The request is marked completed and B resumes.

Thread B does not "agree" via a public application call; cooperation lives inside interpreter, JIT, and VM state transitions.

### Cooperation does not mean waiting for B to do everything itself

If B is **blocked** in a state the VM can verify as safe, a handshake-handling thread on the VM side can execute the callback **on B's behalf** while B stays blocked. Thus there is no need to wake B up to run Java code just to perform a stack observation.

This mechanism has existed since JEP 312's design and continues to evolve; exactly which thread executes on B's behalf can be the VM/service/requesting JavaThread depending on the handling path and HotSpot version. **Do not hardcode the assumption that only VMThread ever executes it.**

## 6. Lifecycle of a Thread-Local Handshake Operation

The general coordination flow can be described as:

```text
   [Requester / JVM subsystem]
               |
      1. Select target B
               |
      2. Enqueue/register
         handshake operation
               |
      3. Arm poll or set
         signal for target B
               |
           +---+-------------------------+
           |                             |
    B running Java               B in safe state
           |                             |
  4a. B hits safepoint poll     4b. VM verifies stable state
           |                             |
  5a. B executes "by self"      5b. helper/requester executes
           |                             |
           +-------------+---------------+
                         |
                6. Callback completes
                   + update state
                         |
                7. Disarm/clear request
                         |
            8. B resumes or keeps its
               application blocked state
                         |
              Requester observes completion
               (if synchronous handshake)
```

**Do not treat this as an immutable implementation spec**: HotSpot internals include synchronous/asynchronous operations, queues, locks, counters, and thread lifecycle rules that can change across JDK releases. The diagram shows only the core invariant: **ensuring the operation executes under safe conditions for the targeted thread, without duplicate execution due to races**.

### Why "arm" and then "disarm"?

This mechanism tells the VM there is work to serve at the corresponding poll. Once the operation is processed and no further requests remain, the VM can clear the signal. Without this state management, threads might perform unnecessary checks or enter handlers needlessly, or the requester could misinterpret whether the handshake completed.

### Handshakes do not replace the Java scheduler

The VM **does not promise** thread B will immediately receive CPU time. If B has not been scheduled yet, or is in an unready runtime/native section, completion may have to wait. Thread-local handshakes reduce unnecessary unrelated stops; they **do not guarantee fixed deadlines**.

## 7. First Execution Path: Target Thread Self-Executes (*by self*)

When B is running Java code and encounters an armed poll:

1. The JVM transitions B to the appropriate handshake handler.
2. B enters a VM state safe for the callback.
3. B executes its own operation.
4. B signals completion and returns to what it was doing.

```text
Thread B (target)

while (running Java code) {
    [JIT/interpreter work]
    [armed poll] -----------------------+
                                        |
                                handshake handler
                                        |
                                   callback(B)
                                        |
                                 clear/complete
                                        |
                                resume Java work
}
```

**This is pseudocode, not Java code with a `callback(B)` API.** The JVM decides how polls are inserted, how stacks are kept safe, and how execution proceeds.

### Observing via HotSpot logging

In tests on JDK 24, calling `target.getStackTrace()` repeatedly from the main thread while the target is running produces logs like:

```text
[...][trace][handshake] Proc handshake synchronous ... by self
[...][info ][handshake] Handshake "GetStackTraceClosure",
    Targeted threads: 1, Executed by requesting thread: 0,
    Total completion time: ... ns
```

How to read this:

- `GetStackTraceClosure` is an **internal callback name** in the observed HotSpot build.
- `Targeted threads: 1`: the handshake targeted a single thread.
- `Executed by requesting thread: 0` in that run: zero operations were executed by the requester on behalf of the target; the target **self-processed**.
- `... ns` is the completion time measured in **that single instance**, not a fixed benchmark target.
- Log formatting/counts and path selection are not Java SE API guarantees.

Do not deduce from `Thread.getStackTrace()` that the JVM **must always** use handshakes; this is simply an example of how current HotSpot uses that infrastructure.

## 8. Second Execution Path: Helper Thread Handles When Target Is Blocked

A target may be waiting on `CountDownLatch.await()`, a Java monitor, a park, or another blocked/transition situation. Targets are not always actively executing Java code to reach a poll.

If the JVM verifies the target is in a **stable handshake-safe state**, a **helper/handshaker** side can claim and execute the callback on its behalf:

```text
Thread B / blocked-target: [await ... still waiting]
                                  |
Requester/VM:         [check if B is safe?]
                                  |
                     [stabilize/hold B's state]
                                  |
                     [execute callback for B]
                                  |
                     [mark as completed]
                                  |
Thread B:             [still waiting on latch as before]
```

This **does not** turn thread B runnable and **does not** require it to finish `await()`.

In the JDK 24 lab, `blocked.getStackTrace()` logged:

```text
[...][trace][handshake] Processing handshake ... by handshaker(JavaThread)
[...][info ][handshake] Handshake "GetStackTraceClosure",
    Targeted threads: 1, Executed by requesting thread: 1,
    Total completion time: ... ns
```

The `1` is the count of operations in that log entry executed by the requesting thread; **it is not a Java thread ID** and not proof that every HotSpot version only lets the requester execute it.

### Why must a stable state be verified?

A target **may be transitioning from blocked to runnable**. If a requester merely read a status flag and immediately inspected B's stack, B could resume and alter its frames concurrently. HotSpot uses internal synchronization protocols to prevent **races between target self-processing and helper processing**.

In principle:

- One side must **claim** the operation under appropriate synchronization rules.
- Either the target or helper can process it while safety conditions still hold.
- The other side must not execute the same callback a second time.
- Once completed, pending state is updated accurately.

Do not use `Thread.State.WAITING` as **sufficient proof** to access stacks via native/Unsafe code from an application. `Thread.getState()` is only a Java-level snapshot and can itself change right after being read.

## 9. Comparing the Two Execution Paths

| Situation | Can target self-process? | Might a helper be needed? | Core condition |
| --- | --- | --- | --- |
| Target running Java and reaches safepoint poll | **Yes** | Possible depending on race/implementation | Handler moves target into safe state |
| Target waiting on monitor/latch/park | Not necessarily running | **Possible** | VM confirms stable and safe blocked state |
| Target in native code | Depends on transition | **Possible** if eligible | State/stack anchor can be verified safe |
| Target transitioning state | May need to wait | Do not process arbitrarily | Avoid treating unstable transition as safe |
| Target has terminated | No longer running Java | JVM handles lifecycle per contract | Do not dereference freed JavaThread |
| Multiple targets | Each target must be handled appropriately | Depends on implementation and operation type | Does not create a global pause by default |

This table indicates **possibilities**, not a mechanical rule that "`Thread.State.X` is always handled by a helper."

### Why don't other threads need to stop?

Because the **request** targets one or a specific group of threads. If target B is safe and the callback only needs B's state, the VM does not have to wait for all of A/C/D to reach a safepoint.

If the JVM **simultaneously** runs a global GC, class redefinition, or a task requiring a global safepoint, unrelated threads can stop due to **that task**. Never state "during a handshake, no global pause can ever happen."

## 10. Safepoint Polling Is Not `Thread.sleep`, `yield`, or `onSpinWait`

A common mistake is thinking applications can "designate a handshake point" using:

```java
Thread.yield();
Thread.sleep(1);
Thread.onSpinWait();
```

**Incorrect.**

- `Thread.yield()` is a scheduler hint about yielding CPU.
- `Thread.sleep(...)` is a timed sleep request, with no exact timing promise and subject to interruption.
- `Thread.onSpinWait()` is a CPU/JVM hint for an active spin-wait loop.

They **are not APIs to create handshake operations**, nor do they guarantee "as soon as this line runs, pending handshakes execute."

HotSpot inserts safepoint polls at internal points on its own; for example, running a loop with `onSpinWait()` merely gives a busy thread well-defined spin behavior, rather than "sending a handshake."

### `synchronized` and monitors

A thread waiting on a monitor can be considered safe by the JVM for a specific operation, yet that does not mean user stack operations are allowed to interfere with monitors. The JVM manages this interaction internally; **Java code must still obey normal locking, visibility, and thread-safety rules**.

### `Thread.interrupt()`

`interrupt()` sets interrupt status and affects certain blocking operations. It is **not** a call asking the JVM to run a JEP 312 `HandshakeClosure`. To stop a worker by application design, use cancellation/interrupt/flags per contract rather than relying on internal handshakes.

## 11. Java Threads in Native Code and State Transitions

Not every Java thread is always running bytecode or a compiled Java method.

When a thread enters **native code/JNI**, VM state and the ability to walk the Java stack follow dedicated rules. In some situations, the VM can verify the native state is safe if there are no Java frames or there is a suitable walkable stack anchor.

However, **do not** infer:

- "Entering native means handshakes always execute instantly."
- "Every JNI call can be interrupted between any two machine instructions."
- "A thread in native needs no VM checks when returning to Java."
- "JNI stacks can be handled by reading object memory arbitrarily."

At state transitions, HotSpot enforces necessary checks/memory ordering so a thread **cannot escape into an unsafe state** while a VM operation relies on its being safe.

A long-running native call or one in a critical region can delay an operation's latency. A handshake is a **safety mechanism**, carrying no maximum completion-time contract.

### A safe point is not a point where all objects are immutable

Java objects on the heap can still be modified by other threads. A safepoint-safe state only describes safety conditions for **a specific VM operation on the target**; it **does not** guarantee global consistency of application data. For a consistent snapshot of a data structure updated by multiple threads, dedicated locks/atomicity/mechanisms are required.

## 12. Synchronous and Asynchronous Handshakes

Not every handshake is invoked with the same completion-timing requirement.

**Synchronous handshake** in general terms: the requester needs to know the operation has been executed/processed sufficiently before continuing dependent work.

**Asynchronous handshake:** the VM can dispatch an operation and continue with other tasks without waiting in place for the callback to finish.

Modern HotSpot internals contain multiple operation classes and scheduling paths, yet **queue, type, ownership, cancellation, timeout, and spin/yield** details are implementation details. Do not write Java code relying on assumed poll counts or completion ordering.

For a handshake targeting **multiple targets**:

- Each target must reach an appropriate safe state.
- Callbacks do not necessarily run at the same instant.
- Whichever target finishes can resume earlier than another depending on implementation/configuration.
- It is not equivalent to a **global barrier** for all Java threads.

**Key sentence:** "Thread-local" refers to **the targeting granularity of the mechanism**, not an implication that all callbacks have equal completion times.

## 13. Practical Application: Capturing a Specific Thread's Stack Trace

An easily observable action is **capturing another thread's stack trace** via public API:

```java
StackTraceElement[] trace = target.getStackTrace();
```

From the Java side, you receive an array of stack frames. The **internal JVM** mechanism to collect it can use a per-thread handshake when safely observing the target, as verified on **HotSpot JDK 24.0.2**.

**Do not treat `getStackTrace()` as a "send handshake" API guaranteed by Java SE.** The Java API only promises the properties of retrieving a stack trace; HotSpot is free to change its implementation, and other JVMs may handle it differently.

In this lab, the calls:

```java
target.getStackTrace();
blocked.getStackTrace();
```

are used because on HotSpot JDK 24 they allow **observing handshake logs directly**. This is a learning/diagnostic technique, not a mechanism for an application to "precisely pause thread B at a chosen safe point."

### A stack trace is not a business-state snapshot

A stack trace shows the methods/frames observed at a moment. It **does not** contain full fields/transactions, does not guarantee an atomic snapshot across threads, and is not a safe way to directly interfere with another thread's stack contents.

When collecting operational information, use standard diagnostic APIs (`Thread.getStackTrace`, `ThreadMXBean`, `Thread.dumpStack` in appropriate contexts), JFR, or `jcmd` as required. Never use unsupported `sun.*`/`jdk.internal.*` classes as application APIs.

## 14. Standalone Java 17+ Program: Running Target and Waiting Target

Create file **`ThreadHandshakeSafetyDemo.java`**:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

public final class ThreadHandshakeSafetyDemo {
    static void require(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        var running = new AtomicBoolean(true);
        var begun = new CountDownLatch(2);
        var targetTicks = new AtomicLong();
        var peerTicks = new AtomicLong();

        Thread target = new Thread(() -> {
            targetTicks.incrementAndGet();
            begun.countDown();
            while (running.get()) {
                targetTicks.incrementAndGet();
                Thread.onSpinWait();
            }
        }, "running-target");

        Thread peer = new Thread(() -> {
            peerTicks.incrementAndGet();
            begun.countDown();
            while (running.get()) {
                peerTicks.incrementAndGet();
                Thread.onSpinWait();
            }
        }, "unrelated-peer");

        target.start();
        peer.start();
        begun.await();

        boolean activeFramesPresent = true;
        try {
            for (int i = 0; i < 32; i++) {
                activeFramesPresent &= target.getStackTrace().length > 0;
            }
        } finally {
            running.set(false);
            target.join();
            peer.join();
        }

        var releaseBlocked = new CountDownLatch(1);
        var blockedStarted = new CountDownLatch(1);
        Thread blocked = new Thread(() -> {
            blockedStarted.countDown();
            try {
                releaseBlocked.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "blocked-target");

        blocked.start();
        blockedStarted.await();

        boolean wasWaiting = false;
        boolean blockedFramesPresent = true;
        try {
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(3);
            while (System.nanoTime() < deadline) {
                if (blocked.getState() == Thread.State.WAITING) {
                    wasWaiting = true;
                    break;
                }
                Thread.onSpinWait();
            }
            require(wasWaiting, "target not WAITING");

            for (int i = 0; i < 12; i++) {
                blockedFramesPresent &= blocked.getStackTrace().length > 0;
            }
        } finally {
            releaseBlocked.countDown();
            blocked.join();
        }

        require(activeFramesPresent, "running target stacks missing");
        require(blockedFramesPresent, "blocked target stacks missing");

        System.out.println("runningSamples=32");
        System.out.println("runningStacksPresent=" + activeFramesPresent);
        System.out.println("runningTargetProgress=" + (targetTicks.get() > 0));
        System.out.println("unrelatedThreadProgress=" + (peerTicks.get() > 0));
        System.out.println("blockedReachedWaiting=" + wasWaiting);
        System.out.println("blockedSamples=12");
        System.out.println("blockedStacksPresent=" + blockedFramesPresent);
        System.out.println("allThreadsTerminated="
                + (!target.isAlive() && !peer.isAlive() && !blocked.isAlive()));
    }
}
```

### How It Works

**Phase 1 — running target:**

- `running-target` and `unrelated-peer` are started.
- `CountDownLatch begun` waits until both threads enter their bodies.
- Inside the loop, each thread increments an `AtomicLong` and calls `onSpinWait` as a *spin-wait hint*.
- The `main` thread reads `target.getStackTrace()` **32 times** while the target is still running.
- `running.set(false)` and `join()` shut down cooperatively, avoiding `Thread.stop()` or unbounded busy-waiting.
- `targetTicks`/`peerTicks` values are checked via a positive condition, **not** asserting exact loop counts tied to scheduling.

**Phase 2 — waiting target:**

- `blocked-target` calls `releaseBlocked.await()` and has state `WAITING` when observed.
- `main` allows up to 3 seconds to observe `WAITING` in the **lab environment**; if not seen, it fails clearly instead of pretending the test succeeded.
- `main` captures stack traces **12 times** before releasing the target's latch.
- `finally` releases the latch and calls `join()` to avoid leaving background threads behind.

**Important part:** the two phases create easily observable situations, yet they **do not** turn `Thread.State.WAITING` into an API confirming handshake-safety or mandating internal VM processes.

### Compile command

```bash
javac --release 17 -encoding UTF-8 ThreadHandshakeSafetyDemo.java
```

Normal run:

```bash
java ThreadHandshakeSafetyDemo
```

**Program stdout:**

```text
runningSamples=32
runningStacksPresent=true
runningTargetProgress=true
unrelatedThreadProgress=true
blockedReachedWaiting=true
blockedSamples=12
blockedStacksPresent=true
allThreadsTerminated=true
```

This is stdout **verified** on HotSpot JDK 24. The program does not print actual thread IDs, JVM log arrival order, pause durations, or scheduler-dependent counter values.

### Output analysis

- `runningSamples=32` and `blockedSamples=12` confirm the number of stack trace captures performed by the code.
- `runningStacksPresent=true` and `blockedStacksPresent=true` confirm the targets had frames during the selected reads.
- `runningTargetProgress=true`: target executed code and incremented its counter.
- `unrelatedThreadProgress=true`: the other thread executed code. **This is not mathematical proof that the peer ran continuously without stopping at every nanosecond during handshakes.**
- `blockedReachedWaiting=true`: target was in `WAITING` state when observed, then had its latch released.
- `allThreadsTerminated=true`: all three worker threads finished cleanly.

The program **does not call a public `Handshake` API**, as no such Java SE API exists. Evidence of the mechanism comes from **HotSpot logs** once logging is enabled.

## 15. Observing Handshake Logs on HotSpot

On HotSpot JDKs supporting the Unified Logging tag `handshake`, run:

```bash
java -Xlog:handshake=trace ThreadHandshakeSafetyDemo
```

Logs contain substantial internal detail and may interleave with stdout. To separate them:

```bash
java -Xlog:handshake=trace:file=handshake.log:uptime,level,tags \
     ThreadHandshakeSafetyDemo
```

PowerShell (one line):

```powershell
java "-Xlog:handshake=trace:file=handshake.log:uptime,level,tags" ThreadHandshakeSafetyDemo
```

**Check tags supported by the JVM:**

```bash
java -Xlog:help
```

Look for the tag name `handshake` in the list; that is the HotSpot logging tag present in the lab runtime. If a runtime does not support that tag/log syntax or produces no events for the API, do not automatically conclude the Java application is wrong.

### Logs observed in the JDK 24 lab

With the program above and proper logging configuration:

```text
... Proc handshake synchronous ... by self
... Handshake "GetStackTraceClosure",
    Targeted threads: 1, Executed by requesting thread: 0,
    Total completion time: ... ns

... Processing handshake ... by handshaker(JavaThread)
... Handshake "GetStackTraceClosure",
    Targeted threads: 1, Executed by requesting thread: 1,
    Total completion time: ... ns
```

Two illustrated groups:

- Running thread: **32 operations** logged along the `by self` path.
- Waiting thread: **12 operations** logged as executed by the **requesting thread**.
- Both targeted **1 target** per observed call.

**Never assert literal timestamps, memory addresses, nanosecond durations, or exact full-log ordering.** The counts 32/12 belong to **one tested run**; other JDKs may use different mechanisms, coalesce events, or choose different self/helper paths given identical Java behavior.

### Notes on interpreting logs

`Executed by requesting thread: 1` **does not** mean thread ID = 1. It is the count of handshake operations in that event handled by the requester on the target's behalf. Logs can also reflect asynchronous events in other scenarios; do not reverse-infer all application handshakes from a single line.

To quickly inspect on Linux/macOS:

```bash
grep -E 'GetStackTraceClosure|by self|by handshaker' handshake.log
```

PowerShell:

```powershell
Select-String -Path .\handshake.log -Pattern 'GetStackTraceClosure|by self|by handshaker'
```

These commands only filter **generated logs** and do not modify Java source. Avoid leaving `handshake=trace` on long-term in production if logs grow too large, expose runtime info, or add unnecessary overhead.

## 16. Safe Coordination Preventing Duplicate Callback Execution

A classic race the JVM must guard against:

1. Requester sees target B is blocked.
2. It considers executing the operation on B's behalf.
3. At that exact moment, B wakes up and approaches a safepoint poll.
4. **Both sides** might notice the pending operation.

If both sides ran the callback without a synchronization protocol, the operation could execute **twice**, or the target could resume while the helper was relying on stale state.

HotSpot handles this via handshake state and appropriate synchronization (ownership/locking/claiming/queues/counters depending on implementation). The key principles to grasp:

- Never execute an operation for a target before its state is sufficiently safe.
- Guard the boundary between a helper verifying safe state and B resuming.
- Never allow self and helper to simultaneously process the **same operation** outside the protocol.
- Complete/cancel operations when a target terminates per lifecycle rules.
- Notify the requester of completion conditions for synchronous operations.

Internal class names such as `HandshakeState` or `Semaphore`/`Mutex` details from a specific HotSpot commit **are not public APIs or immutable design docs**. Rely on invariants and check the source matching your JDK version when deep debugging is required.

## 17. Handshakes and the Java Memory Model Do Not Replace Each Other

A dangerous mistake:

> "With handshakes, I can safely read regular fields of another thread without volatile or locks."

**False.** Safepoint-safety concerns JVM stability and observability during an internal callback. It **does not create application-level synchronization rules** for shared data.

In the demo program:

```java
var running = new AtomicBoolean(true);
var counter = new AtomicLong();
```

`AtomicBoolean` ensures other threads observe the stop signal under concurrency contracts, and `AtomicLong` ensures counter increments/reads are atomic. `CountDownLatch` coordinates start/end points; `Thread.join` ensures waiting for thread termination.

If all of them were replaced with plain `boolean` fields and heavily optimized loops, the code could suffer visibility bugs regardless of JVM support for thread-local handshakes.

### `volatile` has its own semantics

`volatile` establishes visibility/happens-before relationships for reads/writes under the Java Memory Model. It does not ask the JVM to pause the target thread at a safepoint or wait for an internal callback.

**Separate the two layers:**

| Layer | Examples | Purpose |
| --- | --- | --- |
| **Java application concurrency** | `volatile`, `AtomicBoolean`, `synchronized`, `CountDownLatch` | Application data synchronization/visibility |
| **HotSpot safepoint/handshake** | Per-thread poll, safe-state checks, handshake closure | Enabling the VM to perform internal operations with safe thread state |

Do not treat handshakes as a replacement or optimization for application data synchronization.

## 18. Blocked, Native, and Timing Limitations

Handshakes have no real-time guarantees. Completion times can vary due to:

- The scheduler has not run the target yet.
- The target is inside native/JNI/critical code.
- The target is in a state transition needing verification.
- The compiler/runtime is performing other work.
- Contention when multiple threads handle an internal request.
- Certain operations genuinely needing a global safepoint.
- CPU/container configurations and GC activity.

A very busy thread **does not necessarily** make handshakes slow if it continually passes safepoint polls; conversely, a long-waiting thread can be processed by a helper when safe. One cannot simply conclude "busy cannot handshake" or "waiting is always instantaneous."

### What about native/JNI?

In some native states, the VM can confirm a walkable Java stack anchor and run the callback without waiting for the target to resume running. Yet not every native call is safe in the same way. Upon returning to Java, the VM checks pending operations at necessary transitions.

Rules for native pinning and JVMTI also evolve across JDKs. When investigating a specific runtime, inspect logs and source **for that exact JDK build**, rather than applying a JDK 10 diagram to every detail of JDK 26.

## 19. Internal JavaThread Differs from `java.lang.Thread` and Virtual Threads

Reading JEP 312 or HotSpot source, you will encounter **`JavaThread`**. This is a C++ class inside HotSpot representing a Java execution thread in the VM. It is not the same type as `java.lang.Thread` in Java source.

With traditional **platform threads**, capturing stack traces in the lab maps to an execution thread managed by HotSpot. Since Java 21, **virtual threads** exist as a type of `java.lang.Thread` that can mount/unmount on carrier platform threads. Therefore, never assume:

- Every modern `java.lang.Thread` maps **1:1 permanently** to a HotSpot `JavaThread`/OS thread.
- Handshakes always directly target each virtual thread like a separate OS thread.
- Virtual-thread stack walking/continuation/carrier strategies are identical to the platform-thread example.
- Every `getStackTrace()` call on a virtual thread emits the same `GetStackTraceClosure` log.

This lab intentionally uses **platform threads** via `new Thread(...)` to clearly illustrate JEP 312 infrastructure. For virtual threads, follow the documentation and implementation of the JDK version in use.

### Handshake is not `Thread.stop`

`Thread.stop()` was deprecated and had its compatibility removed over time due to the risk of corrupting application invariants. The JVM's safe handshake mechanism **does not grant Java developers the ability to forcibly halt any thread between arbitrary instructions**. To stop work, use cooperative cancellation via appropriate interrupts/flags/structured concurrency.

## 20. Applications and Evolution of the Mechanism

Thread-local handshakes were designed as **general-purpose VM infrastructure**:

- Observing a single JavaThread's stack with a narrow target scope.
- Supporting diagnostics/profiling needs that benefit from not halting the whole JVM.
- Providing a mechanism to deliver VM callbacks at safe states.
- Serving as a foundation for other JVM improvements in latency and thread coordination.

Do not claim every JVMTI, JFR, profiler, or GC feature **exclusively** uses handshakes. Some operations still require global safepoints or have separate asynchronous mechanisms.

### Avoiding historically-only examples

JEP 312 originally cited **biased-lock revocation** as a promising optimization case, yet **biased locking was later disabled and removed** during Java's evolution. Because Special Note keeps only still-applicable knowledge, this article focuses on the **still-present per-thread safepoint-safe callback model and diagnostics**, rather than instructing you to enable biased-locking flags or treating that mechanism as a default modern JDK feature.

## 21. Measuring and Diagnosing Handshake Latency

When a system has many threads or needs JVM responsiveness analysis, distinguish:

- **Global safepoint pause**: the application can be paused across many Java threads.
- **Handshake completion time**: time for one handshake request to finish, not synonymous with the whole application being STW for the same duration.
- **Java application latency**: user request duration, involving scheduler, locks, I/O, GC, and many other factors.

A log entry:

```text
Handshake "GetStackTraceClosure", Targeted threads: 1,
Executed by requesting thread: 0,
Total completion time: 27000 ns
```

does not prove all Java threads were frozen for 27 microseconds. It measures **the completion time of that operation** on that runtime/run.

### Procedure when handshakes appear slow

1. Identify the JDK version and whether the runtime is HotSpot or another implementation.
2. Enable logging carefully: `-Xlog:handshake=info` first, `trace` when detail is needed.
3. Inspect handshake type/closure name and target count.
4. Distinguish self-execution from requesting/helper processing if logged.
5. Correlate with `-Xlog:safepoint=info` when checking other global safepoints.
6. Check GC pauses, native/JNI, thread dumps, CPU contention, and thread states.
7. Observe multiple samples; do not conclude from a single latency measurement.
8. If benchmarking, run on the exact JDK build, CPU/container limits, and identical workload.
9. Remove or dial back verbose logging after diagnosis to avoid overhead/exposing runtime info.

**Do not** randomly tweak internal JVM thread-handshake flags to "cut" latency without proper understanding and documentation. Many flags from JDK 10 no longer exist or are not intended for production tuning.

## 22. Common Pitfalls

### Pitfall 1 — A handshake must stop the entire JVM

No. JEP 312's goal is enabling **per-thread** callbacks without requiring a global safepoint. Another global task can still pause the JVM independently.

### Pitfall 2 — A handshake is an application-registered Java callback

No. It is a **HotSpot internal mechanism**; there is no public `Thread.handshake(Runnable)` in Java SE.

### Pitfall 3 — The target must always self-execute the callback

No. When the target is in a safe blocked state, a handshaker/helper can execute on its behalf. In the JDK 24 lab, logs showed the requester handling it for the blocked target.

### Pitfall 4 — Another thread seeing `WAITING` can modify the stack

False. `Thread.State` is only an observable Java state; HotSpot needs internal checks/synchronization to ensure a stable safe state.

### Pitfall 5 — `Thread.sleep` is a safepoint-poll API

False. It is a timed wait API. Polls belong to the interpreter/JIT/VM.

### Pitfall 6 — `Thread.yield` and `onSpinWait` guarantee handshake completion

False. These are scheduler/spin hints. Completion timing cannot be guaranteed from these calls.

### Pitfall 7 — Log `Executed by requesting thread: 1` means thread ID equals 1

False. It is the **count of operations** handled by the requester in that event.

### Pitfall 8 — `getStackTrace()` must always use `GetStackTraceClosure`

False. The Java API does not fix the implementation; lab results hold for HotSpot JDK 24. Other runtimes may use different techniques.

### Pitfall 9 — Handshakes guarantee application data races are fixed

False. You must properly use `Atomic*`, `volatile`, locks, latches, and the Java Memory Model.

### Pitfall 10 — Native threads are always in a safe state

False. It depends on JNI/native state, ability to walk the Java stack, and transitions.

### Pitfall 11 — Every virtual thread equals a separate JavaThread/OS thread

False. Virtual threads can use carrier platform threads and continuations; applying 1:1 assumptions leads to incorrect explanations.

### Pitfall 12 — Thanks to handshakes, no JVM operation since Java 10 is STW

False. Global safepoints remain necessary for many other tasks. Handshakes only **open the capability** to run narrowly targeted tasks.

### Pitfall 13 — Measuring completion time and calling it "application-wide pause"

Incorrect. A handshake's scope may be a single target; app latency has many other components.

### Pitfall 14 — Calling `Thread.stop()` to test handshakes

Wrong and dangerous. `Thread.stop` is not a handshake mechanism and was deprecated/removed. Use cooperative lifecycles.

### Pitfall 15 — Putting JDK 10 internal class names into production Java code

Do not do this. Internal C++ classes like `HandshakeState` are implementation details that can change; use public, supported APIs in production code.

## 23. Checklist When Reading HotSpot Source or Logs

1. **Exact JDK release/build?** Do not directly apply a JDK 10 patch detail to JDK 26.
2. **Looking at a global safepoint or a thread-local handshake?**
3. **Does the operation target one thread or multiple targets?**
4. **Is the target running Java, blocked, native, or in transition?**
5. **Is there evidence of an armed poll / target self-processing?**
6. **Is there evidence of the requester/helper processing on the target's behalf?**
7. **Is callback execution guarded so it runs only per contract?**
8. **Can the target terminate while the request is pending?**
9. **Is the timing metric handshake completion or a stop-the-world pause?**
10. **Are there `handshake`, `safepoint`, and GC logs to correlate?**
11. **Is `Thread.State` used only as reference data rather than internal proof?**
12. **Is `Thread.onSpinWait` distinguished from safepoint polls?**
13. **Are `AtomicBoolean` or valid visibility controls used for application control flags?**
14. **Are public supported APIs used instead of `jdk.internal.*` in Java source?**
15. **Have JNI/native code delays on execution been checked?**
16. **Are you analyzing a platform thread or a virtual thread?**
17. **Have claims of real-time/absolute latency guarantees been avoided?**
18. **Have assumptions that every stack trace logs the same closure name been avoided?**
19. **Was the log number "Executed by requesting thread" read accurately?**
20. **Was verbose logging dialed down after finishing the investigation?**

## 24. Practice Exercises

**Question 1.** Is JEP 312's goal to stop the whole JVM at a global safepoint to handle one thread, or to enable per-thread handshakes?

**Question 2.** Is a safepoint-safe state synonymous with `Thread.State.WAITING`?

**Question 3.** How does a thread running JIT code know the VM has a pending handshake in general principle?

**Question 4.** Is every Java statement a safepoint poll?

**Question 5.** If the target is running and hits a poll, who can execute the callback?

**Question 6.** If the target is blocked in a state verified safe by the VM, who can process the callback?

**Question 7.** Why must the VM synchronize when the target can self-process and a helper can process on its behalf?

**Question 8.** Does `Thread.onSpinWait()` force HotSpot to execute a pending handshake immediately?

**Question 9.** Is `Thread.interrupt()` a JEP 312 `HandshakeClosure` call?

**Question 10.** In the log `Targeted threads: 1, Executed by requesting thread: 1`, is the second `1` a thread ID?

**Question 11.** Can `Thread.getStackTrace()` be considered the official API for managing thread-local handshakes?

**Question 12.** Does a callback inside a handshake guarantee concurrent consistency for application transactions/data structures?

**Question 13.** If a target is not scheduled by the OS CPU scheduler for a long time, does a handshake guarantee a fixed completion deadline?

**Question 14.** Do Java 21+ virtual threads always map 1:1 to an OS thread for their entire lifetime?

**Question 15.** If a system still has global STW GCs, does that prove JEP 312 is not working?

**Question 16.** Why is "being in native code is always safe" an unqualified conclusion?

**Question 17.** What should applications use to cooperatively stop threads in a standard way?

**Question 18.** In the lab, why can logs show `by self` when the target is running and `by handshaker` when the target is `WAITING`?

**Question 19.** Should legacy biased locking flags be used to test handshake benefits on JDK 26?

**Question 20.** Why shouldn't the nanoseconds of a single handshake be taken and declared system-wide downtime?

**Answers:**

1. To allow per-thread handshakes **without requiring a global safepoint**.
2. No; it is an internal VM concept and requires verifying appropriate conditions.
3. Via **safepoint polling** placed by the VM/compiler/runtime.
4. No; poll placement depends on compiler/interpreter and runtime.
5. The target itself along the `process-by-self` path.
6. An appropriate VM/helper/requesting thread can process on its behalf under synchronization rules.
7. To preserve safety invariants, avoiding duplicate callback execution or operating while the target has resumed running.
8. No; `onSpinWait` is only a spin hint.
9. No; `interrupt` has its own cancellation/blocking semantics.
10. No; it is the **operation count** in the log.
11. No; stack-trace retrieval APIs make no implementation guarantees.
12. No; proper Java Memory Model/locking mechanisms are still required.
13. No; scheduling/native/VM states affect latency.
14. No; virtual threads use carriers and can mount/unmount.
15. No; global safepoints are still needed for other tasks.
16. It is safe only when the VM can verify thread state/stack anchor and non-racy conditions.
17. `interrupt`, `AtomicBoolean`/`volatile`, `CountDownLatch`, cancellation, or supported lifecycle mechanisms.
18. A running thread can hit a poll and self-process; a blocked thread can be handled by the requester when safe.
19. No; biased locking is a historical mechanism no longer default or relevant in modern JVMs.
20. Because a handshake has narrow scope; completion time is not identical to a stop-the-world pause of all application threads.

## 25. Summary and Still-Applicable Sources

- **JEP 312 (Java 10)** provides **Thread-Local Handshakes** infrastructure to execute a VM callback on a target thread **without necessarily stopping all Java threads**.
- Safety relies on a **safepoint-safe state**, not any arbitrary point on a thread.
- A target running Java code can self-serve the operation at a **safepoint poll**.
- A target blocked or in another sufficiently safe state can be **handled by a helper/requester/VM** after verifying a stable state.
- The JVM must guard against races between **self-processing** and **helper processing**, as well as handle completion/lifecycle.
- `Thread.sleep`, `yield`, `onSpinWait`, and `interrupt` are **not** public handshake APIs.
- `Thread.getStackTrace` can help observe handshake logs on HotSpot JDK 24, yet **does not guarantee** identical implementations across all JDKs.
- Handshakes do not replace application `volatile`/`Atomic*`/locks and do not guarantee fixed completion times.
- With virtual threads and newer JDKs, distinguish internal `JavaThread` from `java.lang.Thread`; do not apply 1:1 assumptions to carrier threads.
- Use only sources and APIs **still applicable in modern Java**, avoiding legacy biased-locking examples/flags as deployment patterns.

**References:**

1. [OpenJDK JEP 312 — Thread-Local Handshakes](https://openjdk.org/jeps/312): motivation and scope of per-thread callbacks without global safepoints.
2. [OpenJDK JDK 10 release features](https://openjdk.org/projects/jdk/10/): JEP 312 as a Java 10 feature.
3. [OpenJDK HotSpot — handshake.hpp, current source](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/handshake.hpp): handshake protocol and runtime safety conditions.
4. [OpenJDK HotSpot — handshake.cpp, current source](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/handshake.cpp): self/helper paths and callback synchronization, for understanding the implementation only.
5. [OpenJDK HotSpot — safepointMechanism.hpp](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/safepointMechanism.hpp): safepoint polling and per-thread poll control.
6. [Java SE 26 — Thread.getStackTrace](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html#getStackTrace()): public stack trace API, making no promise about the underlying handshake strategy.
7. [Java SE 26 — Thread.onSpinWait](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html#onSpinWait()): spin-loop hint, not a handshake request.
8. [Java SE 26 — AtomicBoolean](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicBoolean.html): visibility and atomic state for application coordination.
9. [Java SE 26 — The java Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): Unified Logging `-Xlog` and checking logging support.
10. [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): distinguishing virtual threads from platform/carrier threads.
