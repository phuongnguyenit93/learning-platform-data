# Coordination Operations Targeting One Thread or a Set of Threads — Thread-Local Handshakes

*Parent topic: Thread-Local Handshakes. This Java 10 Knowledge article focuses on the meaning and how the HotSpot JVM coordinates a safe operation **with a target thread or multiple selected threads**, rather than forcing every Java thread to stop together at a global safepoint. The mechanism was introduced via JEP 312 in JDK 10 and continues to play a role in modern HotSpot. This is an **internal JVM mechanism**, not a public Java SE API named `Thread.handshake()`. The Java 17+/21+ programs below are illustrations and observation tools, not claims of directly executing internal HotSpot closures.*

## 1. Starting with a Scenario

Suppose a process has three platform threads:

- Thread **A** performs task A.
- Thread **B** performs task B.
- Thread **C** performs task C.

An internal JVM task only needs to process the safe state of **B**. If A, B, and C are all forced to reach a global stop just to inspect B, the JVM may incur unnecessary coordination overhead.

Thread-local handshakes give the JVM the ability to ask **B** to participate in an operation in a safe state, while **A and C do not have to pause because of this specific operation**. When **A and C** need processing, the JVM can organize requests directed to the relevant threads instead of assuming all three must always pass through the same global barrier.

Conceptual diagram:

```text
  VM / subsystem wants to execute operation H

       Single-target case: B
                 |
                 v
  A: continues --> [not targeted]
  B: runs -------> [handshake-safe] -> execute H(B) -> continues
  C: continues --> [not targeted]

       Target-set case: {A, C}
               /           \
              v             v
  A: runs -> [safe] -> H(A) -> continues
  B: runs -> [no H(B), not forced into a shared barrier]
  C: runs ------> [safe] -> H(C) -> continues

  Completion times of H(A) and H(C) may differ.
```

**Key idea:** processing a target set is a collection of **per-thread** coordinations, not equivalent to taking an "atomic snapshot" of the whole set at a single shared instant. An operation requiring global synchronization may still have to use a global safepoint or another suitable mechanism.

## 2. Article Objectives

After this article, you will be able to:

1. Explain what capability JEP 312 added to HotSpot starting in Java 10.
2. Distinguish handshakes targeting **one JavaThread**, multiple selected JavaThreads, and **all JavaThreads**, from a global safepoint.
3. Understand that internal callbacks/closures are only processed in an **appropriate thread-safe state**.
4. Know that callbacks may be handled by the target or an appropriate JVM/handshaker thread when the target is safe, rather than being guaranteed to always run on the target.
5. Explain why A and C can continue when only B is targeted.
6. Understand that a group handshake does not imply a global stop-the-world barrier by default.
7. Identify risks: target termination, slow arrival at handshake points, blocked operations, races, and completion ordering.
8. Distinguish **HotSpot internal handshakes** from `Thread.interrupt()`, `Thread.join()`, `CountDownLatch`, `ThreadMXBean`, and application-designed callbacks.
9. Write a Java 17+ example *simulating routing work to the right worker* without falsely claiming it invokes JEP 312.
10. Observe a set of threads via public management APIs on Java 21+, while understanding that it is not a public HotSpot handshake.
11. Use HotSpot unified logging to aid diagnostics without treating every log line or the absence of logs as absolute proof.
12. Identify boundaries regarding virtual threads (Java 21+) and different JDK/vendor/runtime builds.
13. Avoid using legacy/unstable JVM flags or deprecated Thread APIs to "force" handshakes.

## 3. JEP 312: Technical Foundation Since Java 10

**JEP 312 — Thread-Local Handshakes** introduced a way for the JVM to request callback execution on individual Java threads **without necessarily creating a global VM safepoint**. Prior to this mechanism, certain tasks needing a Java thread to reach a safe state had to rely on VM-wide stop coordination.

JEP 312 did not create a new class/library in `java.lang.Thread`. It laid **foundations inside HotSpot** so subsystems such as runtime management, garbage collectors, tooling/JVMTI, and optimizations requiring thread state inspection have the opportunity to narrow pause scopes.

**Distinguishing historical milestones from current behavior:**

- **Java 10:** JEP 312 introduced thread-local handshakes.
- **Newer JDKs:** HotSpot continued refining the implementation, encapsulating operations, supporting synchronous/asynchronous internal scenarios, and further integrating with tooling/runtime.
- **Java SE public API:** there is still no standard `Thread.handshake()` method for applications to submit a C++ handshake closure.
- **Historical JVM option flag:** some Java 10 tutorials mention `-XX:ThreadLocalHandshakes`. Do not rely on this old flag for JDK 17/21/25 because HotSpot options can be removed or changed; inspect the actual runtime instead of copying legacy commands.

This article's goal is not modifying HotSpot source code. Java developers need to understand **why some thread diagnostic/collection tasks can execute with fewer global pauses**, while recognizing the limits of that mechanism.

### 3.1. Terminology

| Term | Meaning in this article |
| --- | --- |
| **JavaThread** | Native/runtime object used in HotSpot to represent a corresponding Java execution thread; not 1-to-1 with every `java.lang.Thread` in the world of virtual threads |
| **Target** | The JavaThread or eligible entity to which a handshake operation is directed |
| **Handshake closure / callback** | Internal operation to be executed against the target thread when in a safe state |
| **Thread-local poll** | HotSpot point/check enabling a thread to recognize a coordination request directed at it |
| **Handshake-safe state** | State in which an operation can proceed with the necessary internal guarantees |
| **Global safepoint** | Mechanism coordinating all eligible JavaThreads into a shared stopped/safe state to perform VM-wide work |
| **Handshake requester** | Internal JVM/tooling component requesting the operation |
| **Completion** | The operation for the target has been processed or has produced its result per the corresponding protocol |
| **Subset** | Selected set of JavaThreads; not a Java `Set` passed by an application to a public `Thread.handshake(Set)` |
| **STW** | Stop-the-world, used when a JVM task genuinely requires pausing mutator threads across an appropriate scope |

Words like "synchronous" and "handshake" must be understood in the context of the **VM-internal protocol**, not by default as `synchronized` blocks or TLS handshakes.

## 4. Single Target: Coordinating with Just the Thread Needing Processing

For example, the VM needs to read information related to **B** in a safe internal state.

A high-level logical sequence:

1. The requester verifies that target `JavaThread B` is still valid.
2. The VM/handshake infrastructure creates an operation carrying the appropriate closure.
3. The operation is attached to B's handshake state/queue.
4. B has polling or state-transition mechanisms so it can process the operation when safe.
5. The callback executes for B in a **handshake-safe state**.
6. Completion is recorded, and resources/lifetimes are handled according to the JVM protocol.
7. B resumes normal execution unless the operation is meant to keep B suspended.
8. A and C are not forced to stop **solely because of the request targeting B**.

Not every callback is executed by B itself. In modern HotSpot source code, depending on the **closure type** and target state, it can be executed by the target, the initiating thread, or the VMThread/handshaker while the target is in a safely blocked state. Therefore, **do not phrase this as "the callback always runs on B's stack."**

### 4.1. When B is running Java code

A running JavaThread may need to reach a **poll** or suitable state-transition point before the handshake is handled. Thus the operation is not "instantaneous in 0 ns," and loops must have polling mechanisms guaranteed by the JVM implementation.

Application authors do not need to manually insert `Thread.yield()` or `Thread.sleep()` just to "enable JEP 312." Those calls are public Java APIs with their own contracts, not APIs to command internal handshakes.

### 4.2. When B is blocked or in a native/VM state

A thread may be waiting on a monitor, in the OS kernel, in a native call, or in a state unsafe for a particular operation. The VM must **verify safety conditions** rather than arbitrarily applying callbacks to any state.

If a VM/handshaker can prove the target is in an appropriate state and keep it blocked according to protocol, the operation can be performed **on behalf of the target**. If not yet safe, the operation waits for the target to reach a suitable state or follows the JVM's transition procedure.

**Do not equate:** "B is `WAITING` in `Thread.State`" and "every handshake closure is permitted to run on B." `Thread.State` is a Java API model, not HotSpot's full safety model.

### 4.3. When B is about to terminate

Between selecting the target and processing, a race can occur: B exits or leaves the thread list. The runtime must protect lifetimes and handle cancellation/completion so stale pointers are never accessed.

In modern HotSpot, mechanisms such as `ThreadsListHandle` and internal lifecycle protocols protect targets. This is **not** an invitation for applications to grab a native `JavaThread*` address and hold onto it after the thread terminates.

Do not claim a handshake always succeeds on a dead target or automatically transfers to a "new thread" with a similar name. **Target identity and lifetime must be determined at request time.**

## 5. A Target Set: A and C, Not B

The main lesson of this section is that coordination scope can be **only the threads actually involved**. Suppose the VM needs to execute the same operation for A and C:

```text
Logical input: selectedTargets = { A, C }

  1. Identify living and valid targets in the list.
  2. Dispatch/attach appropriate operations for A and C.
  3. A reaches a safe state; execute A's operation.
  4. A can resume immediately after finishing its part.
  5. C reaches a safe state at another time; execute C's operation.
  6. The requester can aggregate completion status for A and C.
  7. B is not asked to process this operation.

Output: per-target results, without automatically forming an atomic snapshot.
```

**This is a conceptual diagram**, not Java code or the name of a public HotSpot API accepting a `Set<Thread>`. HotSpot builds provide primitives targeting one JavaThread, all JavaThreads, and multi-target coordination protocols; never assume a Java SE overload `handshake(Collection<Thread>)` exists.

### 5.1. When should one target be chosen?

- A VM service needs to observe/query the state of **one** JavaThread.
- An operation is designed safely when only the target has to reach a safe state.
- No global invariant requires all threads to stop at the same instant.
- VM-wide coordination cost would exceed actual need.

**Having data in B does not mean everything can be done via a one-thread handshake.** If logic modifies shared structures while A/C are still accessing them, or needs a consistent snapshot across the entire heap, global coordination may be required.

### 5.2. When should a target set be chosen?

- The data to process pertains only to the selected JavaThreads.
- Each per-thread closure can execute in its own target's safe state.
- The requester can accept each target completing at different times.
- Threads outside the set do not need to participate in a shared barrier for that operation.

Examples include inspecting the state of a subset of threads serving a subsystem, or performing per-stack/JavaThread work. This describes a **problem pattern**, not a promise that every diagnostic tool uses the exact same handshake API across every JDK.

### 5.3. An all-threads handshake still differs from a global safepoint

A VM may need to perform the same per-thread operation for **all JavaThreads**, yet each thread can reach a handshake-safe state and complete the operation on its own schedule. It **does not automatically turn into** a global safepoint where everyone is held at a barrier until a VM-wide action completes.

```text
Time --->
 A: ---[H(A)]-----running------------------>
 B: --------[H(B)]---running--------------->
 C: --[H(C)]---------running--------------->

 All receive H; A, B, and C do not have to stand still together.
```

Conversely, a **global safepoint** is used when VM-wide guarantees are needed: relevant threads are coordinated into a safe state and held per the global operation's protocol. The two mechanisms have different goals and safety conditions.

**Do not infer that an all-thread handshake == point-in-time consistency across every thread.** If data must be captured during a single global quiet period, that protocol must be designed explicitly rather than inferred from the target count.

## 6. Comparing Coordination Modes

| Criterion | Single-target handshake | Subset/multi-target handshake | All-target handshake | Global safepoint |
| --- | --- | --- | --- | --- |
| Scope | One JavaThread | Selected JavaThreads | All eligible JavaThreads | Required VM-wide scope |
| Forces unrelated threads to stop | No, not by this operation itself | No, not by this operation itself | Does not force stopping together for long | Relevant threads are synchronized into a barrier |
| Completion timing | One target | Per target | Per target | Has synchronized stop/resume phases |
| Global atomic snapshot | Not guaranteed automatically | Not guaranteed automatically | Not guaranteed automatically | Can serve operations requiring stable global state per protocol |
| Cost | Depends on target/state | Depends on target count, slowest target, and coordination | Depends on the whole set | Incurs cost of gathering threads into the safepoint |
| Controlling entity | HotSpot internal | HotSpot internal/subsystem | HotSpot internal | HotSpot internal |
| Public Java API to call directly | No | No | No | No |
| Meaningful example | Safely querying one thread | Same kind of operation on a subset | Per-thread cleanup/inspection | Tasks truly requiring STW or VM-wide consistency |

This table is a general conceptual overview, not an invariant performance guarantee or implementation spec across all releases. A handshake can end up waiting a long time for a thread, and a short global safepoint can finish very quickly. Measure instead of concluding that handshakes are **always** faster.

## 7. Who Executes the Callback?

This is an easily misunderstood technical point. A simplified explanation often says "the thread runs the callback itself at a poll," but modern HotSpot allows multiple execution forms depending on the closure.

Per comments in `src/hotspot/share/runtime/handshake.hpp` in OpenJDK:

- A handshake closure is associated with a JavaThread in a safepoint/handshake-safe state.
- Depending on the nature of the closure, the **initiating thread**, **target thread**, or **VMThread** may execute it.
- If the target does not execute it, the target must be kept **blocked** while the operation is performed on its behalf.

This covers both the case where the target is running Java code and the case where the target is in a state where another handshaker can process it safely. It also refutes the assumption "the callback always runs on thread B itself."

### 7.1. The protocol must prevent duplicate execution

If both B and a VMThread are capable of handling a pending operation, the runtime must **ensure they do not both execute the same synchronous closure twice**. HotSpot uses internal queues, locks/ownership, and completion mechanisms to assign execution rights.

That is a major reason why **you should not try to mimic VM handshakes by grabbing a Java `Thread` object and arbitrarily blocking/resuming it**. Internal mechanisms protect states that Java APIs do not fully represent.

### 7.2. A closure is not arbitrary like `Runnable`

A closure invoked by HotSpot in a handshake-safe state must obey **strict VM code constraints** regarding thread state, resource management, locks, safepoints, thread lifecycles, and whether it is allowed to run on the target or another thread. It is not equivalent to an arbitrary `Runnable` submitted to a Java Executor.

The C++ classes `Handshake`, `HandshakeClosure`, and `HandshakeState` are **internal implementation details**, not Java SE libraries. Signatures can change as HotSpot evolves. Do not paste C++ fragments into a Java project and claim `javac` can compile them.

## 8. Relationship to Safepoint Polling

Thread-local handshakes rely on the JVM's ability to know when a JavaThread reaches a safe state to carry out an operation.

Overview:

1. The JVM requests an operation and updates polling/queue state for the target.
2. When the target reaches a poll or transitions state, the runtime checks for pending work.
3. If an eligible operation exists, the target/handshaker processes it under the safe-state protocol.
4. The operation is marked complete, and the target can resume.
5. If another request exists, the VM can continue processing per internal mechanisms.

### 8.1. Polling is not a deadline promise

The mechanism can allow a handshake to finish quickly, yet there is no public Java SE guarantee that "within 1 ms every target will complete."

Reasons latency varies:

- The thread may not have passed an appropriate polling point yet.
- The thread may be in native code, kernel wait, or a state unsafe for that specific closure.
- The operation may have to wait for locks/resources or another VM operation.
- The target may terminate, be paused by another subsystem, or require race handling.
- When coordinating multiple targets, total request time may depend on the slowest target.

**Do not write tests asserting absolutely that a handshake will always finish within 2 ms on any CPU/JDK.** Benchmarks and logs must be tied to real workloads and runtimes.

### 8.2. Not every thread necessarily "self-executes" the operation

A thread in a blocked safe state can be assisted by the VMThread/initiating thread. Therefore, documentation should say *the operation is executed for the target in a safe state* rather than *the target always invokes the callback itself*.

### 8.3. Polling is managed by the JVM, not by the app inserting `yield`

`Thread.yield()` is a scheduler hint. `Thread.sleep()` is a wait operation; `Thread.onSpinWait()` is a spin-wait hint. Each has its own purpose and **is not a public switch for JEP 312**. The Java compiler/JIT/HotSpot is responsible for placing, checking, or performing polling per the implementation.

## 9. Reading "One Thread or a Set of Threads" Correctly

The topic has two scope levels:

**A. One thread:** pick one exact target and one operation. Do not force other threads to participate unnecessarily.

**B. A set of threads:** pick multiple relevant targets, process the operation per thread, and aggregate results/completion. This set could be two, a group, or all-threads depending on the VM subsystem. Do not treat "set" as meaning a shared C++ API call guarantees all targets stop together and execute callbacks at the exact same instant.

Progress diagram:

```text
       VM/subsystem dispatcher
                 |
       +---------+--------+
       |                  |
   target A            target C
       |                  |
  A reaches safe     C not safe yet
       |                  |
  H(A) completes     waits/handshaker checks state
       |                  |
  A resumes          C reaches safe
                          |
                      H(C) completes
                          |
                      C resumes

  Requested set {A,C} complete after both have completed.
  B is not among requested targets.
```

Do not assume H(A) and H(C) share a single C++ callback object with unsynchronized mutable state; the VM subsystem must design proper ownership, results, and serialization. If a target is no longer alive, completion/cancellation must reflect that case according to the internal API used.

## 10. Java 17 Program Illustrating Target Selection

**Important:** the program below **does not invoke internal HotSpot handshakes**. It is a Java-level learning model using a **mailbox** and **`BlockingQueue`** to show how a request can be directed to one worker or a subset of workers. In reality, VM handshakes use HotSpot's polling and safepoint-safe protocols, not a Java mailbox like this example.

Create file **`CooperativeTargetsDemo.java`**:

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.atomic.AtomicInteger;

public final class CooperativeTargetsDemo {
    private static final Runnable STOP = () -> {};

    static final class Worker {
        private final BlockingQueue<Runnable> mailbox =
                new LinkedBlockingQueue<>();
        private final AtomicInteger processed = new AtomicInteger();
        private final Thread thread;

        Worker(String name) {
            thread = new Thread(() -> {
                try {
                    while (true) {
                        Runnable task = mailbox.take();
                        if (task == STOP) {
                            return;
                        }
                        task.run();
                    }
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }, name);
            thread.start();
        }

        CompletableFuture<String> request() {
            var reply = new CompletableFuture<String>();
            mailbox.add(() -> {
                processed.incrementAndGet();
                reply.complete(Thread.currentThread().getName());
            });
            return reply;
        }

        int count() {
            return processed.get();
        }

        void stop() throws InterruptedException {
            mailbox.add(STOP);
            thread.join();
        }
    }

    public static void main(String[] args) throws Exception {
        Worker a = new Worker("A");
        Worker b = new Worker("B");
        Worker c = new Worker("C");

        try {
            // Single target: B. A/C do not receive this task.
            System.out.println("single=" + b.request().join());
            System.out.println("afterSingle="
                    + a.count() + "," + b.count() + "," + c.count());

            // Two-target subset: A and C, not sent to B.
            var ra = a.request();
            var rc = c.request();

            System.out.println("subset=["
                    + ra.join() + ", " + rc.join() + "]");
            System.out.println("afterSubset="
                    + a.count() + "," + b.count() + "," + c.count());
        } finally {
            a.stop();
            b.stop();
            c.stop();
        }
    }
}
```

Compile and run with Java 17 or later:

```bash
javac --release 17 CooperativeTargetsDemo.java
java CooperativeTargetsDemo
```

Verified stdout:

```text
single=B
afterSingle=0,1,0
subset=[A, C]
afterSubset=1,1,1
```

### 10.1. Output analysis

- `single=B`: only B received the first request; B handled it and returned its own name.
- `afterSingle=0,1,0`: A and C have processed no program requests yet; only B's counter incremented.
- `subset=[A, C]`: requests were sent to A and C, then results were retrieved in the order fixed by `main`, independent of the actual execution order of the two workers.
- `afterSubset=1,1,1`: A and C each processed one task; B's count remained 1, receiving no new request during subset processing.
- `CompletableFuture.join()` here waits for the **Java request's** result; it does not prove a VM handshake ran.
- `STOP` shuts down workers cleanly when the demo ends; obsolete forced thread-stopping methods are avoided.

The printing is structured to be deterministic: `main` only inspects counts after the `CompletableFuture`s have completed. Even though A and C can execute in any order, the printed string puts A before C because `main` combines `ra` then `rc`.

### 10.2. Why is this example only a simulation?

Key differences:

| Example's Java mailbox | HotSpot thread-local handshake |
| --- | --- |
| Application creates `Runnable` and Queue | HotSpot creates internal handshake closure/protocol |
| Target pulls task via `mailbox.take()` | Target or VM/handshaker executes at handshake-safe state |
| Does not manage native JavaThread state | Performs internal state/lifecycle/serialization checks |
| Uses `CompletableFuture` to wait for result | VM uses internal completion/protocol |
| Processes only application-contract work | Can manipulate appropriate metadata/stack/runtime state |
| Has no access to VM structures | Is a mechanism used inside the JVM |

**Educational purpose:** learners see why targeting a single target or subset avoids sending requests to unrelated threads. Successful execution of this demo must not be taken as proof that JEP 312 was invoked at `mailbox.add(...)`.

## 11. Querying a Set of Threads via Public Management API (Java 21+)

If you want to **observe a real subset of threads** from standard Java API code, `java.lang.management.ThreadMXBean` lets you query information by thread IDs. The fact that this API selects exact IDs does not mean an application can directly control HotSpot handshakes; the diagnostic tool's implementation may vary across JDKs.

This example uses `Thread.threadId()` (Java 19 API) and compiles for **Java 21+** to avoid deprecated `Thread.getId()`. It is not a Java 17 program; the Java 17 example in the previous section remains the baseline program.

Create file **`SelectedThreadInfoDemo.java`**:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;

public final class SelectedThreadInfoDemo {
    private static void awaitRelease(
            CountDownLatch started, CountDownLatch release) {
        started.countDown();
        try {
            release.await();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) throws Exception {
        var started = new CountDownLatch(3);
        var release = new CountDownLatch(1);

        var a = new Thread(
                () -> awaitRelease(started, release), "worker-A");
        var b = new Thread(
                () -> awaitRelease(started, release), "worker-B");
        var c = new Thread(
                () -> awaitRelease(started, release), "worker-C");

        a.start();
        b.start();
        c.start();

        try {
            started.await();

            // Request info only for A and C; omit B from the list.
            long[] targets = {a.threadId(), c.threadId()};

            ThreadInfo[] info =
                    ManagementFactory.getThreadMXBean()
                            .getThreadInfo(targets, 0);

            System.out.println("requested=" + targets.length);
            System.out.println("selected="
                    + Arrays.toString(Arrays.stream(info)
                    .map(ThreadInfo::getThreadName)
                    .toArray(String[]::new)));
            System.out.println("excludedB="
                    + Arrays.stream(info).noneMatch(
                    t -> t.getThreadName().equals("worker-B")));
            System.out.println("allAlive="
                    + (a.isAlive() && b.isAlive() && c.isAlive()));
        } finally {
            release.countDown();
            a.join();
            b.join();
            c.join();
        }
    }
}
```

Compile/run with JDK 21 or later:

```bash
javac --release 21 SelectedThreadInfoDemo.java
java SelectedThreadInfoDemo
```

Stdout verified on a modern JDK:

```text
requested=2
selected=[worker-A, worker-C]
excludedB=true
allAlive=true
```

### 11.1. Explaining determinism

- All three workers signal `started` and then wait on `release`.
- Because `release` has not been counted down yet, they remain alive when `main` retrieves info.
- `targets` holds only the IDs of A and C, in array creation order.
- `ThreadMXBean.getThreadInfo(targets, 0)` requests info with max stack depth 0 and returns results matching the ID order.
- `excludedB=true` confirms thread B is absent from the result.
- `finally` opens the latch and calls `join` so no waiting threads are left behind.

This shows that **public APIs also have operations for observing a selected set of threads**, yet **there is no Java SE contract guaranteeing this call always uses JEP 312, never triggers a safepoint, or has identical cost on every VM**. Do not use it as a direct benchmark of internal handshakes.

### 11.2. Right mindset for production debugging

If a debugger, JFR, profiler, or JVMTI agent requests info for a target/subset, the implementation can use various VM primitives. On modern HotSpot, handshakes are **an important foundation** for tasks that can be done per-thread.

Check the documentation/configuration of the specific tool instead of declaring that all `ThreadMXBean` calls must use thread-local handshakes.

## 12. What Is NOT a HotSpot Handshake?

Commonly confused APIs:

### 12.1. `Thread.join()`

`join()` waits for **a thread to terminate**. It does not ask HotSpot to run a safe closure on the target.

```java
Thread worker = new Thread(() -> System.out.println("done"));
worker.start();
worker.join();
```

The snippet above must be inside a method handling `InterruptedException`; it illustrates thread lifecycle. `join` is not a request to read that thread's stack/VM metadata at a handshake-safe state.

### 12.2. `Thread.interrupt()`

`interrupt()` sends an interruption signal under Java rules. It can cause certain blocking operations to throw `InterruptedException` or set the interrupted status. It is not "the JEP 312 internal mechanism" to execute a safe callback on the target thread.

One cannot assume `Thread.interrupt()` will immediately terminate every CPU-bound task. Applications must check/interact with interrupted status and manage cancellation per contract.

### 12.3. `CountDownLatch` / `CyclicBarrier` / `Phaser`

These are **public coordination utilities** between application threads. They are appropriate when you **intentionally** synchronize in business code. They do not allow applications to intervene in the JVM's safepoint-safe native state.

**Important example:** `CyclicBarrier` makes participants wait for each other at a barrier in Java code. A set of HotSpot handshakes **does not inherently create** such a barrier across all participants. Only when a VM subsystem designs a global/collective protocol do corresponding shared guarantees exist.

### 12.4. `ThreadLocal<T>`

`ThreadLocal` stores private values per application thread. Its name contains "thread-local," yet it is **not** `Thread-Local Handshakes`. Setting a `ThreadLocal` creates no safepoint, selects no target group, and triggers no VM callback.

### 12.5. `synchronized` / `Lock`

Java primitives for protecting shared data are not identical to handshakes at a safepoint-safe state. The JVM's implementation of them may interact with the runtime at a low level, but user code does not control a VM handshake by locking a monitor.

### 12.6. TLS handshake

A "handshake" in TLS/JSSE is two network endpoints authenticating and negotiating security. It is completely unrelated to `JEP 312`, despite sharing the English word. Do not use `javax.net.debug=ssl:handshake` to diagnose HotSpot thread-local handshakes.

### 12.7. `Thread.stop()` / `Thread.suspend()`

These are legacy thread-stopping/suspending APIs carrying severe risks and are not a way to implement JEP 312. **Do not use them in new examples or guides**. When application tasks need cancellation, prefer cooperative cancellation, interrupted status, executor shutdown, and appropriate timeouts.

## 13. Boundary with Java Virtual Threads (Java 21+)

Since Java 21, **virtual threads** have been a standard platform component. When discussing HotSpot's JEP 312 mechanism, avoid assuming that every virtual `java.lang.Thread` always corresponds to a dedicated, continuously running native `JavaThread`.

Briefly:

- A platform thread typically maps directly to an OS execution thread and a HotSpot `JavaThread`.
- A virtual thread can be **mounted** onto a carrier platform thread while running Java code and **unmounted** when parked/blocked under runtime conditions.
- Thus "handshaking JavaThread X" and "querying virtual thread V" are not the same simple 1-to-1 mapping.
- Modern HotSpot/JVMTI have dedicated protocols for mounted/unmounted virtual threads and tooling; details can vary across JDK releases.
- Do not assert that every internal operation from Java 10 applies verbatim to millions of virtual threads as if they were a set of native JavaThreads.

JEP 312 was created **before** virtual threads. When explaining history, describe Java 10's per-JavaThread foundation; when implementing profilers/JVMTI with virtual threads in Java 21+, read that version's documentation and test both mounted and unmounted states.

**Do not treat a C++ snapshot from JDK 10 as an immutable contract for every JDK 21/25.** Modern OpenJDK has overloads and target/virtual-thread protection logic that differ from the initial version.

## 14. When Does the VM Still Need a Global Safepoint Despite Handshakes?

Not every VM task is safe when handled independently per target.

### 14.1. Global invariants

If an operation must observe whole-heap state or VM-wide data structures within a consistent invariant window, each thread completing a callback at a different time may not suffice. The JVM may require:

- a global safepoint;
- GC barriers and concurrent protocols;
- more complex snapshots/synchronizations;
- other specifically designed states/locks.

**A handshake across all threads is not stop-the-world by default.** Misusing this assumption can lead to racy reads, false consistency, or broken profiler designs.

### 14.2. Garbage collection

Some GC/VM operations require stop-the-world phases, while other work can proceed concurrently or use thread-local handshakes per JavaThread. Each collector (G1, ZGC, Shenandoah where supported, etc.) has different strategies and version details.

Do not claim JEP 312 "eliminates all GC pauses" or "every collector since Java 10 is concurrent." It is **a primitive reducing the need for global coordination when the problem allows**, not a guarantee of zero STW.

### 14.3. Diagnostics and runtime maintenance

Tasks like retrieving stack/monitor info or maintaining thread state can benefit from per-thread scope. However, **public APIs do not obligate HotSpot or other JVMs to use handshakes**. Exact details must come from product documentation or version-specific source code during deep investigation.

## 15. Performance: Why Targeted Handshakes Help, Yet Are Not "Free"

### 15.1. Benefits of narrowing scope

With N JavaThreads, a global safepoint must coordinate threads under a VM-wide protocol even if the final operation only concerns B. A targeted handshake can avoid asking A/C to stop just for B's operation.

When only a few threads out of a large set are needed, the ability to limit scope gives the VM an opportunity to reduce global pause pressure, reduce disruption to unrelated requests, and serve runtime tasks more flexibly.

### 15.2. But handshakes also have costs

- Dispatching/attaching the operation to the target thread's state.
- Target polling or handshaker safe-state checking.
- Serialization/locks/queues and completion tracking.
- Lifetime checks when targets exit.
- Waiting on the slowest target if aggregating multiple results is required.
- Potential contention with global safepoints/GC operations and other handshakes.

Do not claim a set of 100 targets will complete in the same time as one target. Duration can be affected by target count, each thread's state, closure length, and contention.

### 15.3. Measuring the right thing

Useful metrics depending on need:

| Metric | What it can show | Limitations |
| --- | --- | --- |
| Request tail latency | Final user-facing impact | Many factors unrelated to handshakes |
| Pause distribution | Presence of global pauses or not | Does not identify individual handshakes |
| Safepoint statistics/logs | Specific global safepoints | Does not mean every handshake is logged as a safepoint |
| Handshake debug/trace logs | Some handshake activity per VM/log tags | May not fire in demos; log tags depend on JDK |
| JFR/async profiling | Execution timing/event order | Requires knowing semantics of each event/profiler |
| Thread state/CPU profile | Which threads are running/waiting | Does not directly identify closures |

**Do not measure a single startup and declare "JEP 312 is 80% faster."** You need workloads, baselines, JDK vendor/build info, thread counts, and statistically sound repeated runs.

## 16. Diagnostics with HotSpot Unified Logging

On modern HotSpot, you can view supported log tags:

```bash
java -Xlog:help
```

If your runtime lists the `handshake` tag, you can try in a diagnostic environment:

```bash
java -Xlog:handshake=debug CooperativeTargetsDemo
```

Or when more detail is needed (if the runtime actually supports that tag/level):

```bash
java -Xlog:handshake=trace YourMainClass
```

**Distinctions:**

- `-Xlog:handshake=debug` is a **HotSpot diagnostic flag**, not a command requesting a handshake.
- `CooperativeTargetsDemo` only uses Java `BlockingQueue`; it **does not necessarily** produce handshake logs. On the tested JDK, the `handshake` tag is listed in `-Xlog:help`, yet running the demo emits no internal handshake lines.
- Other JDK runtimes, VMs, or configurations may have different tags/log formats. Check `-Xlog:help` first rather than making an old log command a prerequisite for application correctness.
- Do not turn on high-volume trace logging across all production services; it can consume I/O, log sensitive data, or degrade performance.
- For diagnosing global safepoints, tags like `safepoint` are related yet **distinct** from handshakes; do not use one to infer everything about the other.

### 16.1. Absence of logs does not prove absence of the mechanism

A program might not trigger an internal operation needing a handshake during that particular run, the log level might not expose the event, or a logging path might not be hit. Therefore, **no log lines ≠ implementation lacks thread-local handshakes**. Verify documentation, VM version, and traces under realistic workloads.

### 16.2. When deep verification is needed

If developing HotSpot/JVMTI/native agents, study source code for the exact JDK version, such as:

- `src/hotspot/share/runtime/handshake.hpp`: closures, targets, internal overloads.
- `src/hotspot/share/runtime/handshake.cpp`: execution protocol.
- `src/hotspot/share/runtime/safepoint.*`: safepoint and handshake safety.
- Relevant JVMTI code if querying threads/stacks.

These are only **reference paths in OpenJDK source**, not project files to edit while learning Java application development and not stable application APIs.

## 17. Correctness Concerns When Coordinating a Target Set

### 17.1. Do not assume callback ordering

For subset `{A,C}`, A may complete before C or vice versa. A VM subsystem must not assume ordering from an input list's order unless serialization/ordering guarantees are explicitly designed.

If results must be processed in order, the requester can collect each result and **sort/output** after completion, just as the Java demo prints `ra` before `rc`. That does not mean the two real operations actually executed in that order.

### 17.2. Do not assume simultaneity

If closure A reads state at t1 and closure C reads at t2, data can change in between. If a consistent snapshot is needed, a protocol must freeze or version data across the required scope.

**An all-target handshake does not automatically provide a simultaneous snapshot of the whole Java heap.**

### 17.3. If a target disappears

When a target exits while an operation is pending, the requester may need to handle "target not alive," cancellation, or no-op completion depending on the protocol. Never hold raw native pointers without protecting lifetime.

In Java code, `Thread.isAlive()` is likewise only an observation at the time of the call; it does not prevent the target from terminating immediately afterward. In user-level designs, cancellation/timeout/lifetime must be handled properly.

### 17.4. A closure may impose special requirements

Some operations are safe when another handshaker executes them on behalf of the target, while others may require the target itself to execute. Therefore, do not collapse every callback into a generic "run on target" interface and assume identical semantics across implementations.

Modern HotSpot source expresses this distinction in internal closure types/protocols. When working with real native code, adhere to the specific version's contract.

### 17.5. Deadlocks and lock ordering

An operation holding an inappropriate lock while waiting for a target to reach a safe state can cause deadlock or timeouts. Internal handshakes involve VM locks/thread states; arbitrarily calling blocking Java callbacks in such contexts is unsafe.

In application code, learn from this principle: do not hold locks broader than necessary while awaiting multiple `CompletableFuture`s, and do not make a thread pool wait on itself inside a bounded pool. But **this is a general concurrency lesson**, not a user-invoked handshake API.

### 17.6. Timeouts require a policy

A targeted operation does not necessarily finish immediately. Tooling/operations should have appropriate timeout/cancellation policies; do not let one stuck thread stall an entire process indefinitely.

In Java applications, `CompletableFuture.orTimeout` or `Future.get(timeout, unit)` can be used for **the application's own requests**. They do not set timeouts on internal HotSpot handshakes used by JVM subsystems.

## 18. Distinguishing Internal JavaThread from Virtual Thread and Thread Object

Since Java 21, virtual threads are part of the Java platform. A `java.lang.Thread` object can represent a virtual thread, yet not every virtual thread holds a dedicated **OS platform thread / HotSpot JavaThread**.

- A virtual thread can be **mounted** on a carrier platform thread while running.
- It can **unmount** when blocking/parking under runtime conditions.
- JVM tooling and JVMTI handle virtual threads with dedicated protocols where appropriate.
- Any reference to "selecting thread B" must clarify whether it means a **logical virtual thread**, a **carrier platform JavaThread**, or a native VM thread.
- Do not assert that a classic JEP 312 handshake always targets all virtual threads 1-to-1 directly.

**For public Java 21+ code**, calling `thread.threadId()` and `ThreadMXBean` as in Section 11 is an appropriate way to manage thread IDs; specifically for virtual threads, thread management API visibility has limitations documented per method. Do not assume they behave identically to platform threads.

If studying virtual thread profilers, read the corresponding JDK/JVMTI docs and test mounted/unmounted states; do not treat a 2017 HotSpot guide as the implementation spec for JDK 25.

## 19. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Thread-local handshake is Java `ThreadLocal`." | No: `ThreadLocal` holds application per-thread data; handshake is VM coordination |
| "There is a `Thread.handshake()` in Java 10." | No such public Java SE method exists |
| "A handshake always stops all threads." | No: it can target one thread or a group of targets |
| "If targeting {A,C}, B must always stop." | Not due to this operation itself; B can still be affected by another VM operation |
| "All-thread handshakes equal a global safepoint." | No: per-thread completion does not enforce a global barrier |
| "The callback always runs on the target thread." | No: VM/initiating thread can handle it when target is in a safe state |
| "Callbacks can run even when the target is in any state." | No: must obey safepoint/handshake-safe protocol |
| "Selecting two targets gives an atomic snapshot of them." | No: processing timestamps may differ |
| "Handshakes eliminate all STW GC pauses." | No: global work may still require safepoints |
| "Handshakes are always instant, bounded by 1 ms." | No such guarantee exists in public APIs |
| "`Thread.join()` is a VM handshake." | No: it waits for a thread to terminate |
| "`Thread.interrupt()` is a VM handshake." | No: it signals an interrupt per application API |
| "`CountDownLatch` is the mechanism HotSpot JEP 312 calls directly." | No: it is a Java application coordination primitive |
| "`Thread.onSpinWait()` forces the JVM to run a handshake." | No: it is a spin-wait hint |
| "`Thread.State.WAITING` is always handshake-safe for every closure." | No: Java `Thread.State` does not fully describe internal VM state |
| "Every Java 21 virtual thread has its own native JavaThread." | No: virtual threads use carrier/mount-unmount |
| "`ThreadMXBean.getThreadInfo` is `Handshake::execute`." | Not an API contract; implementations may differ |
| "Having `-Xlog:handshake` means the Java demo triggers handshakes." | No: the flag only enables logging when the runtime emits events |
| "Flag `-XX:ThreadLocalHandshakes` from Java 10 must be used on all newer JDKs." | No: historical flags may be unsupported; avoid copying legacy tuning |
| "More targets are always cheaper than a global safepoint." | Not guaranteed: depends on targets, latency, and protocol |
| "An operation on a dead target auto-transfers to a thread with the same name." | No: identity/lifetime must be protected |
| "JEP 312 is a public API for arbitrary Runnables in a VM-safe state." | No: internal closures have specific conditions and restrictions |
| "No handshake logs means the JVM lacks support." | No: the demo may not trigger the event or logging may not match |

## 20. Self-Check Exercises with Answers

### Exercise 1 — Single target

A, B, and C are running. An internal operation only needs B's state. What does a per-thread handshake mean here?

**Answer:** The VM can direct the request to B in an appropriate safe state without forcing A/C into a global barrier **solely for this operation**. A/C can still encounter other safepoints/handshakes from other subsystems.

### Exercise 2 — Target set

You need to process A and C, without B. How should "target set" be understood?

**Answer:** each target is coordinated under the safe-state protocol, and individual completions are recorded/aggregated. Do not assume A's and C's callbacks occur simultaneously or that a public `Thread.handshake(Set)` exists.

### Exercise 3 — All targets

An operation targets all JavaThreads. Is it definitely a global safepoint?

**Answer:** no. An all-thread handshake can let threads finish the callback and resume on their own timelines. A global safepoint is a different protocol requiring a VM-wide barrier.

### Exercise 4 — Callback execution context

When B is blocked in a safe state, must the callback run on B?

**Answer:** no. HotSpot may let the VMThread or initiating thread handle it on B's behalf depending on closure/protocol properties, while B remains safely blocked.

### Exercise 5 — Data consistency

H(A) finishes at t1 and H(C) finishes at t2. Is data read from A/C guaranteed to be a simultaneous snapshot?

**Answer:** no. A snapshot with global invariants requires an additional protocol or an appropriate safepoint.

### Exercise 6 — Java demo

`CooperativeTargetsDemo` prints:

```text
single=B
afterSingle=0,1,0
subset=[A, C]
afterSubset=1,1,1
```

What does that prove?

**Answer:** the user-level queues routed requests to B, then to A/C without sending a new request to B. It **does not prove** HotSpot internally executed JEP 312 handshakes for those mailbox operations.

### Exercise 7 — Public API

`ThreadMXBean.getThreadInfo(long[], int)` can return info for exactly two threads. Can we claim Java SE requires using thread-local handshakes for this method?

**Answer:** no. It is a public management API with its own output contract; HotSpot/JVMs are free to choose a suitable implementation.

### Exercise 8 — Virtual threads

In Java 21+, does a virtual thread have a dedicated OS thread for its entire lifetime?

**Answer:** no. Virtual threads can mount/unmount on carrier platform threads. When explaining handshakes, distinguish logical virtual threads from native JavaThreads.

### Exercise 9 — Thread interrupt

What can `t.interrupt()` do, and why is it not a JEP 312 handshake?

**Answer:** it signals an interrupt under the Java API, potentially causing blocking operations to throw `InterruptedException` or setting a flag; it does not provide an internal VM-safe callback mechanism.

### Exercise 10 — Thread exit

A requester selected target B, and then B terminates before the operation finishes. What must be handled?

**Answer:** target lifetime, cancellation/completion, and avoiding stale pointers; never redirect the operation to another thread just because it shares the same name.

### Exercise 11 — Safepoints and latency

JEP 312 enables per-thread operations, but does it guarantee all operations complete within 1 ms?

**Answer:** no. Polling, native/blocked states, locks, workload, and VM protocols all affect latency.

### Exercise 12 — Debug flags

`java -Xlog:handshake=debug CooperativeTargetsDemo` produces no handshake log lines. Does that prove the JDK lacks JEP 312?

**Answer:** no. The demo only uses `BlockingQueue` and may not trigger a handshake logged at debug level. Check `java -Xlog:help` first, test a realistic workload, and distinguish logging from the internal request itself.

### Exercise 13 — Global operations

A subsystem needs simultaneous invariants over whole-heap data. Can global safepoints be replaced by independent handshakes solely because JEP 312 exists?

**Answer:** no. Changing protocols requires preserving equivalent correctness, which may require a global safepoint or specially designed concurrent synchronization.

### Exercise 14 — Target identification

If selecting a set of threads for diagnostics, should thread names be relied on as permanent identity?

**Answer:** no. Names can collide, and threads can die or be recreated; use API-managed identity/lifetime, not names or raw native pointers outliving the thread.

### Exercise 15 — Measuring performance

You observe fewer safepoint logs after upgrading the JDK. Can you conclude all improvement came from JEP 312?

**Answer:** not yet. JDK upgrades include many GC/JIT/runtime changes. Controlled benchmarks, accurate event logs, and matching workloads are needed to isolate the cause.

### Exercise 16 — Modern versions

A 2018 document instructs enabling `-XX:ThreadLocalHandshakes`. Should you apply it directly to JDK 25 production?

**Answer:** no. Internal VM flags can be modified or removed. The mechanism remains useful, but do not use legacy flags if the current runtime does not document/support them; check the exact HotSpot version.

## 21. Checklist for Learners and Tooling Developers

1. **Do you understand JEP 312 is a Java 10 VM-internal enhancement?**
2. **Have you distinguished native JavaThread from `java.lang.Thread` and virtual threads?**
3. **Are you requesting one target, a subset, or all targets?**
4. **Which targets actually need the operation?** Do not widen to the whole VM needlessly.
5. **Does each target have an appropriate handshake-safe state?**
6. **Can the closure run on another thread on behalf of the target?**
7. **Are completion/cancellation defined if a target dies?**
8. **Do you understand there is no ordering guarantee across targets?**
9. **Is an atomic snapshot required, or just individual per-thread results?**
10. **If global invariants are needed, have safepoints or another protocol been considered?**
11. **Are polling, queue/lock costs, and waiting for the slowest target accounted for?**
12. **Have you avoided claiming handshakes are always faster than global safepoints?**
13. **Have you avoided modifying HotSpot internal code when simply writing Java applications?**
14. **Have you distinguished the Java mailbox example from real handshakes?**
15. **Are public management APIs used by their contracts without guessing implementation?**
16. **Have `Thread.stop()/suspend()` and legacy flags been avoided?**
17. **Were log tags checked with `java -Xlog:help` before testing?**
18. **Have you avoided confusing `-Xlog:handshake` with a command that triggers handshakes?**
19. **Are global safepoint logs distinguished from per-thread handshake logs?**
20. **Are timeouts/cleanup designed for application-layer requests?**
21. **Is correct lifecycle checked when a thread exits?**
22. **Are tail latency/throughput measured with realistic workloads and clear JDK versions?**
23. **Are newer versions consulted when discussing modern virtual threads/JVMTI?**
24. **Is `ThreadMXBean` target selection kept separate from internal VM protocols?**
25. **Are conclusions about GC kept within the specific collector's contract?**

## 22. Summary

**Coordination operations targeting one thread or a set of threads** in JEP 312 give HotSpot a safe tool to process work **per JavaThread**, rather than always requiring every thread to enter a global safepoint. For one target, the VM directs the work to just the thread needing handling. For multiple targets, each operation can finish on its own timeline; threads outside the set do not have to stop due to that operation itself. For all-thread handshakes, "everyone gets a callback" **does not mean** everyone is held at a single global barrier.

Callbacks run only under the **handshake-safe** protocol, either by the target or a suitable handshaker/VMThread; polling, blocked states, and lifecycles mean instantaneous latency is never promised. The mechanism remains valuable in modern HotSpot, yet **it is not a public Java SE API**. The Java 17+/21+ examples illustrate target selection and subset observation, **without directly invoking JEP 312**.

For deeper study, rely on JEP 312, version-appropriate JDK/HotSpot sources, and proper logs; avoid legacy flags, avoid assuming every virtual thread is a native JavaThread, and never replace a global safepoint with per-thread handshakes when the problem genuinely requires VM-wide invariants.

### Official References and Study Sources

- [JEP 312 — Thread-Local Handshakes](https://openjdk.org/jeps/312)
- [OpenJDK HotSpot — handshake.hpp (current source)](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/handshake.hpp)
- [OpenJDK HotSpot — handshake.cpp (current source)](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/handshake.cpp)
- [OpenJDK HotSpot — safepoint.hpp](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/safepoint.hpp)
- [Oracle Java SE 21 — ThreadMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html)
- [Oracle Java SE 21 — Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html)
- [Oracle Java SE 17 — java command and Unified Logging](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html)
- [JEP 444 — Virtual Threads (Java 21)](https://openjdk.org/jeps/444)
- [JDK implementation notes — Java Threads](https://docs.oracle.com/en/java/javase/21/core/java-threads.html)
