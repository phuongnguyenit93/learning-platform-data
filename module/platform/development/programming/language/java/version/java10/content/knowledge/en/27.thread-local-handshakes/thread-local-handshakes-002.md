# Concept of Thread-Local Handshake in HotSpot

**Topic:** Thread-Local Handshakes — Java 10 and later.

A **thread-local handshake** is an **internal mechanism of the HotSpot JVM** that allows the JVM to request a short, safe operation on **a specific JavaThread** (or a selected group of JavaThreads) **without necessarily bringing all JavaThreads into a global safepoint**. This mechanism was introduced in **Java 10 — JEP 312: Thread-Local Handshakes**. It remains present in modern HotSpot source code and serves as an infrastructure component to reduce reliance on JVM-wide stops for work involving only one or a few threads.

**Key takeaway:** a *global safepoint* coordinates a safe state across the entire set of relevant JavaThreads; a *thread-local handshake* coordinates an operation at the **per-thread level**. When only one thread needs processing, other threads **do not have to stop and wait by default** for that handshake itself. However, this **does not mean HotSpot has eliminated all global safepoints**, does not guarantee "zero pauses ever," and does not mean callbacks execute at arbitrary points regardless of safety conditions.

This article analyzes the motivation, polling mechanism, callbacks and handshake-safe state, differences from safepoints, practical limitations, implications for GC/diagnostics, and observation via supported tools. It includes **four standalone Java programs** that compile and run with `javac --release 10`, with results verified on **OpenJDK HotSpot 24.0.2**. The public Java examples only demonstrate **application-level thread observation or control**; they **do not pretend that the Java standard library has a public API to construct a HotSpot `HandshakeClosure`**.

## 1. Why Does the JVM Need a Per-Thread Handshake Mechanism?

HotSpot needs to inspect a JavaThread's state at appropriate points to carry out internal tasks. For example, the JVM may need to read or update stack/thread metadata, perform certain forms of deoptimization, or support memory management and observability tools. Such operations are not always safe if executed **at any arbitrary moment** while a thread is running compiled code or holding temporary values in registers.

Traditionally, JavaThreads were asked to reach a **global safepoint**, where the JVM knows state is stable enough for globally coordinated work. Yet if a task only concerns **thread A**, forcing **A, B, C, and D** to stop together can cause an unnecessarily wide disruption.

~~~text
CONTEXT: Three JavaThreads are running

   Thread A: processing request 1
   Thread B: processing request 2
   Thread C: processing request 3

             TASK CONCERNING ONLY A
                       |
            Previously often needed
            a VM-wide stop mechanism
                       v
GLOBAL SAFEPOINT:
   A ---- [wait and enter safepoint] ---->
   B ---- [wait and enter safepoint] ---->
   C ---- [wait and enter safepoint] ---->
             JVM performs required task
             then lets threads resume

THREAD-LOCAL HANDSHAKE:
   A ---- [safe point][callback for A] ---->
   B --------------------------------------> continues running
   C --------------------------------------> continues running
~~~

The diagram above illustrates the difference in **coordination scope**; it does not assert that threads always execute physically in parallel or that a handshake always takes zero time. Threads B and C can still experience effects from CPU scheduling, GC, or other mechanisms independent of the handshake in question.

### Goals of JEP 312

- Enable the JVM to execute an **internal callback** in a safe state for a selected thread.
- Make handling an individual thread feasible **without requiring a global VM safepoint solely for that task**.
- Provide a foundation so HotSpot subsystems can shift certain work **from coordinating all threads to coordinating only the needed threads**.
- Help improve latency and scalability in situations where a global stop is excessive.
- Preserve JVM safety invariants when observing/modifying thread state.

**Non-goals:** replacing all of GC, replacing Java `Thread`, guaranteeing no stop-the-world pauses, or creating a new Java programming API for applications to register internal VM callbacks.

## 2. First, Understand "Safepoint"

A **safepoint** in HotSpot is an internal concept: the JVM can bring a thread to **a state where relevant data is sufficiently well-defined/safe** to execute specific operations. It is **not synonymous** with a particular line of Java source code, nor with `Thread.State.WAITING` or `Thread.State.BLOCKED` observed at the application level.

During Java code execution:

- The JVM/JIT places **safepoint polls** at appropriate locations in interpreted code or compiled machine code.
- When no request is pending, polls need a fast path to minimize overhead.
- When a handshake/safepoint request is active, the corresponding poll state can be *armed* so the thread handles the request upon reaching a safe point.
- Thread states and transitions into/out of Java, native, and JVM code are also involved in determining when an operation is safe.
- If a thread is in an unsuitable state, the JVM **does not arbitrarily run a callback** against unstable registers/stack; it must coordinate until an allowed state is reached.

**Key distinction:** `Thread.sleep(...)`, `Thread.yield()`, or `Thread.interrupt()` are **not** API calls to "trigger a HotSpot handshake." They are public Java behaviors with their own contracts. Conversely, safepoint polling is a VM/JIT-managed mechanism; programmers do not need to manually put a `sleep()` call inside loops.

### Global safepoint

With a **global safepoint**, HotSpot asks relevant JavaThreads to transition to appropriate states so the JVM can carry out a VM-wide operation. Threads executing Java code must coordinate; threads already in safe states such as blocked/native have corresponding handling. Once the global condition is met, the JVM can proceed with tasks needing a broader consistent view.

For instance, some GC phases or runtime management operations may still require global synchronization. **JEP 312 is not a claim that from Java 10 onward all GCs are completely concurrent.**

### Thread-local handshake

With a **thread-local handshake**, the request is associated with a **target JavaThread**. The callback executes when the JVM has safe conditions for the target. There is no need to wait for *all* JavaThreads to reach a global safepoint together if the work does not require it.

Effectiveness depends on: callback policy, target state, polling progress, CPU scheduling, and other synchronizations in the JVM. **There is no guarantee that every handshake completes instantaneously**.

## 3. Conceptual Flow of a Handshake

Step-by-step breakdown:

1. **A JVM subsystem issues a request:** a HotSpot component needs to operate on thread A (e.g., inspect/manipulate thread-related state).
2. **Select the target:** the request can target **one JavaThread** or be applied to a set of JavaThreads; not necessarily all of them in a VM-wide stop.
3. **Record the pending operation:** HotSpot stores the request/closure in handshake state associated with the target. Exact structures vary across versions.
4. **Signal the target via the polling mechanism:** thread-local polling lets the thread detect that the JVM has work to handle at an appropriate point.
5. **Reach a handshake-safe state:** the target reaches a valid point on its own, or the JVM observes that the target's state is suitable for handling on its behalf.
6. **Execute the callback:** depending on the closure type, the callback can run **on the target thread**, or be executed by **the initiating thread / VMThread** while keeping the target safely blocked.
7. **Complete/signal:** the handshake state is resolved according to the operation's contract; the target can resume application work when appropriate.

~~~text
HotSpot component needs to inspect thread A
                  |
                  v
       Attach handshake operation
                  |
                  v
   Thread-local poll / state of A
                  |
              Is A safe?
              /        \
            Yes         No
             |           |
             |      Wait for A to reach
             |      a handshake-safe
             |      state
             |           |
             +-----+-----+
                   v
           Callback for A
           (by A or another
         handshaker, depending
          on operation type)
                   |
                   v
             Complete A
                   |
                   v
         A resumes its work

Threads B/C are not forced to stop solely for A's operation.
~~~

**This is an explanatory diagram, not complete algorithm code.** Newer OpenJDK releases add queue models, asynchronous handshakes, coordination with virtual threads/continuations, or new invariants. One should not copy a Java 10 pseudo-code snippet and claim it accurately describes every line of HotSpot in a modern JDK.

## 4. Who Executes the Callback?

A common misconception:

> "Thread-local handshake means the target Java thread must always run the callback itself."

**Incorrect.** According to `src/hotspot/share/runtime/handshake.hpp` in modern OpenJDK, a `HandshakeClosure` is executed for a `JavaThread` when the target is in a **safepoint/handshake-safe state**. Depending on the nature of the closure, the callback may be executed **by the target thread, the initiating thread, or the VMThread**. If someone other than the target executes the callback, the target is kept **blocked** until the callback finishes.

Hence, the phrase **thread-local** emphasizes **the entity being coordinated**, not a promise that the **CPU thread actually executing the callback** is always the target.

Concepts to distinguish:

| Concept | Meaning |
| --- | --- |
| **Target / handshakee** | The `JavaThread` the operation concerns and whose state must be safe |
| **Initiator / handshaker** | The component/thread requesting and potentially executing the handshake depending on closure type |
| **`HandshakeClosure`** | **HotSpot-internal** callback describing work for the target |
| **Handshake-safe state** | State suitable for the callback to operate without violating JVM invariants |
| **Thread-local polling** | Per-thread mechanism to check whether a handshake/safepoint request is pending |
| **Synchronous/asynchronous operation** | Coordination model/lifecycle of the handshake depends on implementation; do not assume all operations share one blocking behavior |

**Do not equate `HandshakeClosure` (C++/HotSpot internal) with `java.util.function.Consumer<Thread>`, `Runnable`, or `Callable` from the Java standard library.** Those are application-layer interfaces, not APIs to enqueue callbacks into the VM's handshake queue.

### An "all-threads" request can still be multiple individual handshakes

A subsystem may want to operate on multiple threads. HotSpot has mechanisms to coordinate across the entire target set using per-thread operations. Still, this **does not automatically turn into a global safepoint** in the sense of forcing all threads to stop at the exact same time boundary.

A **global safepoint** enforces VM-wide state simultaneity when required. **All-thread handshakes** can allow each thread to finish its part and continue when appropriate. The two forms **are not always interchangeable** because the consistency contract of the task may differ.

## 5. Why Is Per-Thread Polling Needed?

If all JavaThreads used a single global flag or polling page, the VM could easily announce "everyone check for a stop request." But if a request targets only A, we want **A to react without B and C automatically picking up the same request**.

JEP 312 added **thread-local polling** infrastructure: HotSpot can arm requests specifically for **individual JavaThreads**. When execution reaches compiled/interpreted poll points, the JVM can transfer control to handshake/safepoint handling logic.

In various HotSpot versions/architectures, the mechanism uses **protected polling pages** or appropriate address/generation flag values. Do not reduce every implementation to a **single assembly instruction** or a **single page model**: optimizations and safety mechanisms can change across JVM versions, CPU architectures, and code types.

### Why not check on every machine instruction?

- Polling has a cost, even though the no-request fast path is heavily optimized.
- The JVM needs a state where stack/registers/object references can be interpreted accurately.
- Placing polls at compiler/VM-selected locations balances response latency against overhead.
- Internal operations must not force a thread into an arbitrary state that could break runtime invariants.

When a thread is running native code or undergoing a state transition, HotSpot has specific rules to ensure VM actions remain valid. This explains why **handshake latency cannot be reliably predicted solely from the number of JavaThreads**.

## 6. No Public Java API to "Handshake One HotSpot Thread"

**There is no method in the Java standard library such as `HotSpot.handshake(Thread, Runnable)` for applications.** JEP 312 is a **VM-internal** feature serving the JVM implementation and its subsystems.

These familiar APIs are **not** handshake APIs:

| Public Java API | Actual function | Why it is not a HotSpot handshake |
| --- | --- | --- |
| `ThreadLocal<T>` | Each thread accesses its own value | A **per-thread variable storage mechanism**, not a VM callback |
| `Thread.interrupt()` | Sends an interrupt request under Java's contract | Interacts with the interrupt flag and blocking operations, not a handshake callback |
| `Thread.yield()` | Hint to the scheduler | Does not ask the thread to enter a handshake-safe point |
| `Thread.sleep(...)` | Timed wait | Does not issue a VM-internal handshake request |
| `Thread.join()` | Waits for thread termination | Not a callback mechanism at a VM safepoint |
| `ThreadMXBean.getThreadInfo(id)` | Retrieves thread info via management API | An **observation API**, publishing no contract that it "used a handshake" |
| `Thread.getStackTrace()` | Retrieves observable stack trace | Cannot be used as proof that a specific handshake occurred |
| `Thread.getAllStackTraces()` | Retrieves snapshot of multiple threads | Makes no guarantee about the internal VM synchronization used |

An observation API may be implemented by HotSpot **using certain handshake mechanisms in a specific JDK**, but that is an **implementation detail**. Application code **must not treat this Java API as a direct call to `Handshake::execute`** or claim that its snapshot definitely avoids a global safepoint.

**Important:** `ThreadLocal` and *thread-local handshake* only happen to share the phrase "thread-local." One is **per-thread value storage** in Java; the other is a **VM coordination protocol to process a JavaThread in a safe state**.

## 7. Runnable Program 1 — Observing Exactly One Thread

To explore the context of "handling a single thread," we can use the Java Management API to **observe one thread by ID**. The snippet below **is not a handshake implementation**; it merely shows that Java allows targeting a specific thread to retrieve information.

Save file **`TargetedThreadInfoDemo.java`**:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

public class TargetedThreadInfoDemo {
    public static void main(String[] args) throws Exception {
        CountDownLatch ready = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        Thread target = new Thread(() -> {
            ready.countDown();
            try {
                release.await();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "target-worker");
        target.start();
        ready.await();

        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        ThreadInfo info = bean.getThreadInfo(target.getId(), 32);

        System.out.println("target-found=" + (info != null));
        System.out.println("target-name=" + info.getThreadName());
        System.out.println("id-matches=" +
                (info.getThreadId() == target.getId()));
        System.out.println("stack-nonempty=" +
                (info.getStackTrace().length > 0));

        AtomicInteger otherWork = new AtomicInteger();
        Thread other = new Thread(otherWork::incrementAndGet,
                "other-worker");
        other.start();
        other.join();
        System.out.println("other-work-completed=" +
                (otherWork.get() == 1));

        release.countDown();
        target.join();
        System.out.println("target-terminated=" + !target.isAlive());
    }
}
~~~

Commands:

~~~bash
javac --release 10 TargetedThreadInfoDemo.java
java TargetedThreadInfoDemo
~~~

**Verified stdout:**

~~~text
target-found=true
target-name=target-worker
id-matches=true
stack-nonempty=true
other-work-completed=true
target-terminated=true
~~~

**Scope-accurate explanation:**

1. `CountDownLatch` keeps `target-worker` alive to avoid a race where the thread finishes before its info is read.
2. `getThreadInfo(target.getId(), 32)` requests info for **one thread by ID** and up to 32 stack frames; it is not an API requesting a HotSpot handshake.
3. `stack-nonempty=true` only means the management API returned a stack during that observation.
4. `other-work-completed=true` shows another thread completed work within the demo program; it **does not prove that absolutely no global safepoint occurred during the snapshot**.
5. `CountDownLatch` is an application-level Java synchronization mechanism; it is **distinct** from VM polling/safepoint handshakes.
6. Do not use `Thread.State` to infer that a JavaThread is in an internal `handshake-safe state`; the two state models are not the same.

The example is practical in diagnostic tooling, but do not use it to infer the **exact C++ callback schedule inside HotSpot**.

## 8. Runnable Program 2 — `ThreadLocal` Is Completely Different

Save file **`ThreadLocalContrastDemo.java`**:

~~~java
public class ThreadLocalContrastDemo {
    public static void main(String[] args) throws Exception {
        ThreadLocal<String> storage =
                ThreadLocal.withInitial(() -> "default");
        String[] result = new String[2];

        Thread one = new Thread(() -> {
            storage.set("one");
            result[0] = storage.get();
            storage.remove();
        }, "one");

        Thread two = new Thread(() -> {
            storage.set("two");
            result[1] = storage.get();
            storage.remove();
        }, "two");

        one.start();
        two.start();
        one.join();
        two.join();

        System.out.println("thread-one=" + result[0]);
        System.out.println("thread-two=" + result[1]);
        System.out.println("main-value=" + storage.get());
        System.out.println("isolated=" +
                !result[0].equals(result[1]));
    }
}
~~~

Run:

~~~bash
javac --release 10 ThreadLocalContrastDemo.java
java ThreadLocalContrastDemo
~~~

**Stdout:**

~~~text
thread-one=one
thread-two=two
main-value=default
isolated=true
~~~

`ThreadLocal` provides a separate value per thread, and `remove()` clears the calling thread's value. That is a **Java API for thread-bound data**. No call in the program above requests an internal `HandshakeClosure` callback. Therefore, never use "thread-local handshake" to refer to `ThreadLocal.set/get/remove`.

In modern applications using **virtual threads** (standardized in Java 21), using `ThreadLocal` also requires considering lifecycle characteristics and overhead; this **does not turn ThreadLocal into a VM handshake**.

## 9. Runnable Program 3 — `interrupt()` Is Not a Handshake

A beginner might assume that because `Thread.interrupt()` targets one thread, it is equivalent to a thread-local handshake. That is not true.

Save file **`InterruptContrastDemo.java`**:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;

public class InterruptContrastDemo {
    public static void main(String[] args) throws Exception {
        CountDownLatch ready = new CountDownLatch(1);
        CountDownLatch blocker = new CountDownLatch(1);
        AtomicBoolean caught = new AtomicBoolean(false);

        Thread waiting = new Thread(() -> {
            ready.countDown();
            try {
                blocker.await();
            } catch (InterruptedException e) {
                caught.set(true);
                Thread.currentThread().interrupt();
            }
        }, "interrupt-target");

        waiting.start();
        ready.await();
        waiting.interrupt();
        waiting.join();

        System.out.println("interrupt-observed=" + caught.get());
        System.out.println("interrupted-flag-restored=" +
                waiting.isInterrupted());
        System.out.println("thread-terminated=" +
                !waiting.isAlive());
    }
}
~~~

Run:

~~~bash
javac --release 10 InterruptContrastDemo.java
java InterruptContrastDemo
~~~

**Exact stdout:**

~~~text
interrupt-observed=true
interrupted-flag-restored=true
thread-terminated=true
~~~

Here, `interrupt` affects interruption state under the **Java contract**, causing `CountDownLatch.await()` to throw `InterruptedException`. The `catch` block explicitly restores the interrupt flag to preserve the signal. That is **application-level synchronization/lifecycle**, not a VM-internal callback at a handshake-safe state.

General lesson: **"an operation targeting one thread" does not mean "thread-local handshake"**. One must distinguish the semantics of the API the application actually calls.

## 10. Observing HotSpot with Unified Logging

HotSpot includes the **Unified JVM Logging** system. You can ask the current JVM which **log tags** are supported instead of guessing from old blog posts:

~~~bash
java -Xlog:help
~~~

In **HotSpot OpenJDK 24.0.2** used to test this article, the list includes both `handshake` and `safepoint` tags. You can run a program with diagnostic logging configured:

~~~bash
java -Xlog:handshake=debug -cp . TargetedThreadInfoDemo
~~~

Or have the JVM write those tags' output to a file:

~~~bash
java -Xlog:handshake*=debug,safepoint*=info:file=vm-events.log:uptime,level,tags -cp . TargetedThreadInfoDemo
~~~

**Important limitations:**

- The launcher accepting the `handshake` tag **does not mean** every run will emit handshake log lines.
- A very short program, one that triggers no handshakes logged at the chosen level, or a VM with changed logging internals may **print nothing besides application stdout**.
- **Not seeing handshake logs does not prove HotSpot lacks handshake support** or that the VM never processed a handshake.
- Seeing handshake logs also **does not automatically prove** that a particular public Java API uses handshakes instead of global safepoints; you must inspect the operation context and the source code of the VM version being analyzed.
- `-Xlog:safepoint=info` observes logs within the safepoint scope as implemented; do not use the line count to deduce "all pauses" of the JVM absolutely.
- Debug/trace logging has overhead; enable only what is needed in diagnostic environments, and do not treat startup benchmarks with heavy logging as default benchmarks.

**A stable test should verify log tag acceptance and Java behavior; never assert that a handshake log must contain a fixed number of lines.**

### Runnable Program 4 — Checking Tags on the Running JVM

Save file **`HotSpotLogCapabilityDemo.java`**:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Paths;
import java.util.Locale;

public class HotSpotLogCapabilityDemo {
    public static void main(String[] args) throws Exception {
        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("win");
        String javaExecutable = Paths.get(
                System.getProperty("java.home"),
                "bin", windows ? "java.exe" : "java").toString();

        Process process = new ProcessBuilder(
                javaExecutable, "-Xlog:help")
                .redirectErrorStream(true)
                .start();

        ByteArrayOutputStream captured = new ByteArrayOutputStream();
        try (InputStream input = process.getInputStream()) {
            byte[] buffer = new byte[4096];
            int n;
            while ((n = input.read(buffer)) != -1) {
                captured.write(buffer, 0, n);
            }
        }

        int code = process.waitFor();
        String output = new String(
                captured.toByteArray(), StandardCharsets.UTF_8);

        System.out.println("java-feature-at-least-10=" +
                (Runtime.version().feature() >= 10));
        System.out.println("xlog-help-exit-zero=" + (code == 0));
        System.out.println("handshake-tag-listed=" +
                output.matches("(?s).*\\bhandshake\\b.*"));
        System.out.println("safepoint-tag-listed=" +
                output.matches("(?s).*\\bsafepoint\\b.*"));
    }
}
~~~

Compile/run:

~~~bash
javac --release 10 HotSpotLogCapabilityDemo.java
java HotSpotLogCapabilityDemo
~~~

**Stdout on HotSpot 24.0.2:**

~~~text
java-feature-at-least-10=true
xlog-help-exit-zero=true
handshake-tag-listed=true
safepoint-tag-listed=true
~~~

**Limitations:** the program checks **the presence of logging tags in a specific VM**; it does not trigger a `HandshakeClosure` and does not verify a handshake occurred. On a non-HotSpot JVM implementation or a version without those tags, results may differ. `-Xlog:help` is a vendor/VM-specific tool, so check the exit code before relying on the log output.

The program reads child-JVM output via `ProcessBuilder`; in production applications, remember timeouts/output limits when running an external command. This is a small demo tool, not a full process monitor.

## 11. An Application Check Is Not Proof of HotSpot Internals

When a user reports "reading one thread's stack caused other requests to pause," ask the right questions:

1. **Which API did the application call?** `ThreadMXBean`, `Thread.getStackTrace`, JVMTI via a profiler, or a diagnostic command?
2. **Which JDK/vendor/GC is running?** VM code, safepoint/handshake policies, and profiler implementations can differ.
3. **Is there a thread-local handshake?** If so, which callback and which target? Appropriate logs/source/diagnostics are needed.
4. **Is there a global safepoint?** Separate safepoint events and their time correlation must be observed.
5. **Why were other threads slow?** CPU contention, lock contention, GC, I/O, OS scheduling, and safepoints can all cause latency.
6. **Is there a record confirming the cause?** Looking at two request log timestamps alone is insufficient to blame a handshake.
7. **Were benchmarks run with identical configuration?** Do not compare a debug/trace-logging JVM against a lightly logged production JVM and blame the difference on handshakes.

Using **JFR**, `jcmd`, related Java Flight Recorder events, safepoint logs, or thread dumps can help investigate **a specific JDK release**. Yet **a command that produces a thread dump does not automatically prove the VM's implementation path is always a handshake**.

For example, if the JVM supports the command:

~~~bash
jcmd <pid> Thread.print
~~~

This is an **illustrative command**; replace `<pid>` with the actual Java process PID. The output shows threads and stacks/states for diagnosis. It is **not an API to issue arbitrary C++ `Handshake::execute` calls**, and how the JVM performs a thread dump can depend on different mechanisms/safepoints across versions.

## 12. Uses of Handshakes in Modern HotSpot

Thread-local handshakes are **VM infrastructure**. Subsystems can use them to handle part of per-thread work without forcing every JavaThread to stop simultaneously. Potential areas include:

- **Inspecting/reading thread state and stacks** for internal operations requiring a safe state.
- **Deoptimization** or per-thread metadata maintenance in cases supported by HotSpot.
- **GC support tasks involving thread/stack roots**, depending on the GC algorithm and specific phase.
- **Certain JVMTI/profiling/monitoring behaviors** when the implementation has integrated handshakes or cooperative VM tooling.
- **Coordinating suspend/resume or internal asynchronous exception handling**, depending on closure type and JDK.

**Do not turn this list into a claim that "all of the above operations always use handshakes."** An operation may use a handshake, a global safepoint, locking mechanisms, or a combination depending on JVM version/GC and conditions.

In current HotSpot, `runtime/handshake.hpp` exposes `HandshakeClosure`, `HandshakeState`, and `Handshake::execute(...)` overloads to process a target set or specific target. Asynchronous operations are supported, yet their details are **native VM implementation**, not a public contract for Java applications.

### Thread stack roots and GC

A GC algorithm must identify live **object references** in stacks/registers. To touch such data, the VM must ensure a safe observation point. If work can be divided per thread, handshakes help avoid some cases of "stop all threads to do one thread's work."

However, **the handshake feature by itself does not make every GC phase concurrent**. Different GCs have different designs and pause profiles; for some tasks, a global view is still required.

### Global safepoints still exist

In current HotSpot source code, `SafepointSynchronize::begin/end` still carries out mechanisms to bring relevant JavaThreads into a global safepoint when required. The two mechanisms **coexist**; Handshakes do not replace all of SafepointSynchronize.

## 13. Distinguishing Application Threads, JavaThread, and Virtual Threads

The name "thread-local" can be misleading when modern Java includes **virtual threads** (standardized in Java 21):

- `java.lang.Thread` is the Java API abstraction used to manage thread work and state.
- A **platform thread** maps to an OS thread under the traditional execution model and is managed by HotSpot through internal structures.
- **HotSpot JavaThread** is the native VM structure used in safepoint/handshake logic. It is not a `ThreadLocal<T>` object.
- A **virtual thread** is a Java abstraction that can be mounted/unmounted on a carrier platform thread and does not always maintain a **one virtual thread ↔ one OS thread** relationship.
- Newer HotSpot source code includes handshake coordination paths related to virtual threads, but **do not infer that original JEP 312 already supported all Java 21 virtual thread semantics**.

In this article, pure Java programs use **platform threads** via `new Thread(...).start()` so examples are easy to observe and compile at Java 10 level. For systems using virtual threads, VM-internal analysis requires documentation for the **exact JDK and profiler version**.

## 14. Do Thread-Local Handshakes Guarantee "No Pauses for Other Threads"?

State this accurately:

- **True by mechanism design:** to handle a target thread, the VM **does not have to require a global safepoint of all threads** solely for that handshake.
- **False if overgeneralized:** other threads **have no hard guarantee** that throughout the handshake they will always run uninterrupted, free from scheduling, GC, lock contention, or memory pressure.
- **No fixed latency bound** is guaranteed by JEP 312 across all workloads/hardware.
- **Not lock-free / zero-cost.** Coordinating state, queues, memory ordering, and the handshaker still incurs overhead.
- **Not an arbitrary callback command** at any bytecode position. Callbacks must run when handshake-safe conditions are satisfied.

For benchmarks, distinguish **VM-wide pause time**, **handshake completion latency**, **CPU utilization**, **request tail latency**, and **throughput**. A single metric does not capture all aspects.

### Single-thread handshake and many-thread handshake

In the thread-local approach, an operation can target **one target** or multiple threads. The goal of "not stopping the whole VM" is especially clear for one target, yet a multi-target operation can also let each thread finish and continue at its own pace.

Do not call a handshake targeting **all threads** "definitely equivalent to a global safepoint." A global safepoint may require all threads to be in suitable states simultaneously to achieve **global consistency within the same phase**.

## 15. Common Misconceptions

| Misconception | Why is it wrong? | What to remember |
| --- | --- | --- |
| "Thread-local handshake is `ThreadLocal`" | Two completely different mechanisms | Handshake = VM coordination; ThreadLocal = per-thread storage |
| "Thread-local handshake is `Thread.interrupt()`" | Interrupt has its own Java contract | Interrupt is not a HotSpot `HandshakeClosure` |
| "JEP 312 creates a public Java handshake API" | It is a HotSpot-internal enhancement | Applications only use suitable public APIs |
| "The callback always runs on the target thread itself" | Implementation may let initiator/VMThread handle it when target is blocked | Target must be safe; executor depends on closure |
| "A handshake can run at any instruction" | Requires a handshake-safe state | Polls/VM state transitions preserve invariants |
| "Handshakes force all threads to stop together" | That is the different goal of a global safepoint | Targets can be handled individually |
| "Since Java 10 there are no global safepoints" | Global safepoints are still needed for certain tasks | Both mechanisms coexist |
| "All GCs are pause-free thanks to handshakes" | GCs have various phases and models | Do not infer that all STW pauses disappear |
| "`ThreadMXBean.getThreadInfo` is a public handshake call" | The API only promises a thread snapshot | Internal implementation is not a public contract |
| "Having tag `handshake` in `-Xlog:help` means all operations log" | Logging depends on event/level/JDK | Do not treat empty logs as a handshake failure |
| "No handshake logs means the JDK lacks handshake support" | No logged event may have been triggered | Use JEP/source and appropriate diagnostics |
| "Reading a thread dump can never cause a global safepoint" | Mechanism depends on version and call path | Do not promise no-STW from API name alone |
| "A virtual thread is always an OS JavaThread" | Virtual threads use a carrier model | Distinguish virtual threads from HotSpot JavaThreads |
| "Callbacks can arbitrarily access stacks anytime" | Safety and lifecycle constraints apply | Act only in a safe state |
| "All JDK vendors implement this identically to HotSpot" | JEP 312 is a HotSpot feature | Check the specific runtime/vendor |
| "If Thread A handshakes, Thread B definitely never paused" | B still experiences independent pauses | Only assert that A's handshake did not force a global safepoint |

## 16. Diagnostics and Testing Checklist

When explaining thread-local handshakes in a code review or JVM latency investigation:

1. **Identify the JVM:** HotSpot or another implementation? Check `java -version`; avoid applying HotSpot details to every JVM.
2. **Identify the version:** JEP 312 belongs to Java 10, but the implementation can evolve substantially in newer JDKs.
3. **Distinguish the target:** a single JavaThread, multiple threads, or the entire VM?
4. **Distinguish safe states:** a handshake-safe state is not identical to Java `Thread.State`.
5. **Identify callbacks as belonging to the JVM:** do not label `ThreadLocal`, `Runnable`, or `interrupt` as handshake closures.
6. **Identify who runs the callback:** it could be the target, initiator, or VMThread depending on implementation and closure.
7. **Is global consistency needed?** Some tasks still require a global safepoint.
8. **Check `-Xlog:help`:** are `handshake` and `safepoint` tags actually present in the running VM?
9. **Enable logs selectively:** `-Xlog:handshake=debug` / `-Xlog:safepoint=info` per JDK docs; do not enable unconditionally in production.
10. **Do not assert a fixed log line count:** absence of logs does not mean handshakes are disabled.
11. **Use thread management tools within scope:** `ThreadMXBean` or `jcmd` can provide observational data, but do not guarantee the internal implementation path.
12. **Public Java tests:** ensure threads remain alive, avoid races, join completely, and avoid arbitrary sleeps for synchronization.
13. **Separate measured metrics:** startup pauses, safepoint pauses, GC pauses, handshake activity, and request latency are distinct metrics.
14. **Check workload:** native/JNI, thread pinning, scheduling, and compiler behavior can affect progress toward safe points.
15. **Read docs/source for the exact JDK:** do not copy C++/VM assertions from an old version onto a new release.
16. **Do not toggle experimental VM flags without reliable sources:** use supported diagnostic commands first; do not put diagnostic/develop flags into production recklessly.
17. **Do not use a Java API result to claim you observed a handshake callback:** e.g., `getThreadInfo` only checks a thread snapshot.
18. **When stating benefits:** write "can reduce VM-wide synchronization for per-thread work" rather than "eliminated all pauses."

### Accurate Reporting Template

~~~text
Verified: environment uses HotSpot, JDK version X.
Observed: able to retrieve thread info and safepoint/handshake logs
using JVM-supported tags. Handshake is an internal VM mechanism.

Cannot be inferred from this alone:
- Every thread dump uses a handshake instead of a global safepoint.
- There are no stop-the-world pauses left in the system.
- All request tail latency improved because of JEP 312.

To draw stronger conclusions:
- Need version-specific events/logs or source code for the exact operation.
- Need end-to-end workload measurements controlling for noise factors.
~~~

This is a **template for reading evidence**, not stdout from a Java program.

## 17. Self-Check Questions

1. Which JEP introduced thread-local handshakes, and in which Java version?
2. Why does HotSpot want to execute a callback on a single JavaThread without stopping the whole VM?
3. Is a handshake-safe state the same as `Thread.State.WAITING`?
4. What requirement on unrelated JavaThreads does the per-thread polling mechanism help avoid?
5. Must the callback always be executed by the target JavaThread?
6. Does an operation targeting multiple JavaThreads equate to a global safepoint?
7. Does `ThreadLocal<String>` trigger a VM handshake?
8. Is `Thread.interrupt()` a command to dispatch a `HandshakeClosure`?
9. Does `ThreadMXBean.getThreadInfo(id)` guarantee using a handshake without a global safepoint?
10. Why does invoking `java -Xlog:handshake=debug` not guarantee printing handshake logs?
11. Since Java 10 has JEP 312, can we conclude all garbage collectors from then on are pause-free?
12. What limits affect handshake latency?
13. Is a Java 21 virtual thread always equivalent to a dedicated HotSpot JavaThread?
14. If logs show a global safepoint, does that contradict the existence of thread-local handshakes?
15. Which sources of data would you use to verify whether a specific VM version uses handshakes for a diagnostic operation?
16. Why shouldn't you benchmark performance with heavy trace logging enabled and declare production results?

**Answers:**

1. **JEP 312**, starting in **Java 10**.
2. To avoid unnecessary VM-wide coordination when a task concerns only one or a few threads; this can reduce disruption scope.
3. No. One is a sufficiently safe VM-internal state, while the other is a Java API state.
4. Avoiding forcing other threads into a global safepoint by default solely for one target.
5. No. Depending on the closure, the callback can be executed by the target, initiator, or VMThread while the target is held safely.
6. No. A global safepoint has its own global consistency coordination requirements.
7. No; it is only per-thread value storage.
8. No; `interrupt` has its own Java contract.
9. There is no such public contract. The API returns thread info; internals depend on the VM.
10. Logging depends on emitted events, log level, workload, and implementation. Absence of logs does not prove absence of handshakes.
11. No; GC has multiple phases and global safepoints still exist.
12. Target state, poll points, native transitions, scheduling, synchronization, and the callback itself.
13. No. Virtual threads can be mounted/unmounted on carrier threads.
14. No. Both mechanisms coexist because different tasks require different scopes.
15. The JEP, HotSpot source at the exact tag/commit, corresponding diagnostic logs/JFR, and testing the specific operation.
16. Logging incurs overhead and can affect timing; controlled benchmarks with production-like configurations are required.

## 18. Official Documentation and Still-Applicable Verification Sources

- **OpenJDK JEP 312 — Thread-Local Handshakes (Java 10):** https://openjdk.org/jeps/312
- **Current HotSpot source — `runtime/handshake.hpp`, `HandshakeClosure` and `HandshakeState`:** https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/handshake.hpp
- **Current HotSpot source — `runtime/safepoint.hpp`, global safepoint synchronization:** https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/safepoint.hpp
- **Current HotSpot source — `runtime/safepoint.cpp`, polling and safepoints:** https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/safepoint.cpp
- **Oracle JDK 25 — `java` command / `-Xlog:help`, unified logging tags/levels:** https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- **Oracle Java SE 25 — `ThreadMXBean` and `getThreadInfo`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/ThreadMXBean.html
- **Oracle Java SE 25 — `java.lang.ThreadLocal` and `java.lang.Thread`:** https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ThreadLocal.html
- **Inside.java — JVM Logging (distinguishing log tags and logging impact):** https://inside.java/2022/11/07/sip071/
- **Aleksey Shipilëv — Safepoint Polls, JVM mechanism and JEP 312 analysis:** https://shipilev.net/jvm/anatomy-quarks/22-safepoint-polls/
- **Foojay — The Inner Workings of Safepoints, polling mechanisms and global/thread-local safepoints:** https://foojay.io/today/the-inner-workings-of-safepoints/

**Conclusion:** A *thread-local handshake* is **an internal VM coordination mechanism introduced into HotSpot in Java 10** to execute a callback for one JavaThread or a set of targets in a safe state, **without forcing all JavaThreads into a global safepoint solely for one thread's task**. The callback may be executed by the target or another handshaker under VM conditions; `ThreadLocal`, `interrupt`, or `ThreadMXBean` are not public handshake APIs. **Global safepoints still exist**, and whether optimization occurs depends on workload/VM. In operations, verify using documentation, source code, and logging for the exact JDK; never use a single thread dump or request latency measurement as sole proof of a handshake.