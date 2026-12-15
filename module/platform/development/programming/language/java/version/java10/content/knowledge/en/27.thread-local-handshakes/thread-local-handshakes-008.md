# Java 10 — Thread-Local Handshakes: Distinguishing Internal JVM Mechanisms from Java Synchronization APIs

## 1. Lesson Objectives

**Thread-Local Handshakes** are an enhancement **inside the HotSpot JVM**, introduced in Java 10 via **JEP 312 — Thread-Local Handshakes**. The main goal is enabling the JVM to perform certain operations involving **a specific JavaThread**, or coordinate JavaThreads individually per thread, **without always having to bring all Java threads into the same global safepoint**.

This is **not** a new Java API for synchronizing shared variables in an application.

Two statements to keep in mind from the start:

- **JVM-side handshake:** coordination mechanism between parts of the **JVM** and JavaThreads to execute internal operations when a thread is in a VM-safe state.
- **Java application synchronization:** developers use `synchronized`, `Lock`, `volatile`, `AtomicInteger`, `CountDownLatch`, `Future`, and `java.util.concurrent` APIs to ensure correctness when Java tasks run concurrently.

There is no public method `Thread.handshake(Runnable)` in Java SE. `ThreadLocal<T>` is also **not** Thread-Local Handshakes.

After this lesson, you will:

1. Understand JEP 312 and why HotSpot needed a per-thread handshake mechanism.
2. Distinguish **global safepoint**, **thread-local handshake**, **Java monitor**, **lock**, and **task-completion signal**.
3. Understand handshake callbacks are **JVM operations**, not arbitrary `Runnable`s in an application.
4. Distinguish atomicity, visibility, ordering/happens-before, and coordination.
5. Choose `synchronized`/`ReentrantLock`/atomics/`volatile` appropriately for each kind of shared state.
6. Use `CountDownLatch`, `Future.get`, and `Thread.join` to wait properly, avoiding `Thread.sleep` as synchronization.
7. Understand limitations when inspecting thread dumps, safepoint logs, and handshake logs.
8. Avoid incorrect inferences regarding virtual threads in Java 21+.
9. Run three Java 17+ programs and verify real stdout.
10. Apply a code review checklist for related concurrency bugs.

**Special Note:** use only knowledge **still applicable in modern Java**. Because this is an internal JVM feature, do not treat C++ function names or old diagnostic flags as stable Java SE public APIs. Examples use Java 17+ instead of legacy commands/techniques.

## 2. What Actually Is a Thread-Local Handshake?

In the JVM, certain thread-related tasks need to observe or modify JVM state **safely**. Conceptual example: the VM wants to process information related to **JavaThread A**.

Under the global safepoint approach, the JVM had to coordinate **all relevant JavaThreads** to reach a globally synchronized state before proceeding with the VM operation.

JEP 312 added infrastructure to:
- Target a VM operation to **one target JavaThread**;
- Or schedule an operation for **multiple JavaThreads**, each participating via its own mechanism;
- Complete each operation when the target is in a state deemed **handshake-safe**;
- Avoid using a global safepoint for **every** small task needing one thread's data.

### 2.1. JVM callback differs from Java application callback

JEP 312 describes a **handshake operation** as a callback managed by JVM infrastructure, executed when the target is in a safe state under VM rules.

This callback can be executed:
- By **the target JavaThread itself** when it reaches a poll/safe point;
- Or by an appropriate **VM thread/handshaker** when the target is already in a safe state and held so it cannot alter the observed state.

**Do not assume the callback necessarily runs inside the target JavaThread.** Who executes it depends on HotSpot design and target state. More importantly, this callback is **not** a `Consumer<Thread>` or `Runnable` directly invoked by the application.

### 2.2. "Safe for the VM" differs from "thread-safe for a shared Java object"

A target JavaThread being **handshake-safe** only means **the JVM can handle an eligible VM operation under those conditions**. It does not prove:

- An `Order` object is locked;
- A transfer between two accounts is complete;
- All shared fields are published under the Java Memory Model;
- There is no data race on `counter++`;
- Other Java threads waited on the same `CountDownLatch`;
- All application locks have been released.

**VM-internal safety** and **application data safety** address two different problems.

## 3. Global Safepoints and Thread-Local Handshakes

### 3.1. Global safepoint

A global safepoint coordinates JavaThreads to perform a VM operation requiring an appropriate global state.

```text
Time --------------------------------------------------------->

JavaThread A: [RUN] ----- | VM-SAFE / WAIT | ----- [RUN]
JavaThread B: [RUN] ----- | VM-SAFE / WAIT | ----- [RUN]
JavaThread C: [RUN] ----- | VM-SAFE / WAIT | ----- [RUN]

VM operation:              [ GLOBAL OP ]
                           <----------->
                           Global safepoint
```

Conceptual diagram, not an exact timeline of a real GC. Certain JVM/VM threads can still work while Java mutators are at the safepoint.

### 3.2. Handshake for one thread

```text
Time --------------------------------------------------------->

JavaThread A: [RUN] ---- | HANDSHAKE | --------- [RUN]
JavaThread B: [RUN] ---------------------------- [RUN]
JavaThread C: [RUN] ---------------------------- [RUN]

VM request:          [operation for A]
                     does not force B/C into
                     the same global safepoint
```

If only A needs work, B/C **do not have to stop en masse solely for this handshake**. Still, B/C can be paused due to:
- Another global safepoint;
- An independent GC/VM operation;
- Waiting on a Java monitor or lock;
- OS scheduler or I/O;
- Each thread's own causes.

Therefore never say "handshakes guarantee all other threads always run uninterrupted."

### 3.3. Handshake for multiple threads

JEP 312 also allows coordination across multiple threads where each thread **completes its own operation and can resume**, without forcing all to wait together at a global barrier as in a full global safepoint.

This gives the JVM greater flexibility for per-thread information tasks. Yet it does not remove the need for **global safepoints** when a VM operation genuinely needs global consistency.

### 3.4. Polling and handshake-safe state

HotSpot has **polling/safepoint checks** executed at suitable locations. When a handshake request exists, the VM must verify the target is in an appropriate state before executing the operation.

A JavaThread can:
- Reach a polling point on its own while running Java code;
- Be in a blocked/native state that the VM verifies can be safely handled;
- Not yet satisfy execution conditions; the handshake must wait appropriately.

**Do not view** a handshake as the CPU arbitrarily injecting code between any random bytecode instructions. It is a safety-conditioned coordination mechanism controlled by HotSpot.

## 4. What Does JEP 312 Improve and What Does It Not Improve?

### Can improve

- Reduces need for global safepoints in VM operations needing only certain threads.
- Reduces unnecessary coordination with unrelated threads.
- Supports VM/tooling tasks needing access to suitable thread state.
- Lets threads that completed their handshake continue per VM policy, rather than forcing all into a single global state together.

### Does not automatically do

- Eliminate all STW GC pauses.
- Guarantee handshakes always finish in a fixed time.
- Change the Java Memory Model.
- Make `int counter++` atomic.
- Create a public `Thread.handshake` API.
- Protect business object invariants.
- Guarantee applications are deadlock-free.
- Make every thread-state read a handshake by default.
- Allow users to call internal HotSpot C++ functions from normal Java.

A HotSpot version may change how subsystems use handshakes. The durable knowledge to keep is **distinguishing the goals and boundaries of VM-side protocols from Java-level synchronization**.

## 5. Direct Comparison Table

| Criterion | JVM Thread-Local Handshakes | `synchronized`, `Lock`, atomics, and synchronizers |
|---|---|---|
| System layer | **HotSpot VM internals** | **Java language/Java SE APIs** |
| Who requests? | VM internal subsystems | Application code |
| Subject | JavaThread/VM thread state | Shared Java objects, variables, tasks |
| Safety condition | Handshake-safe per VM implementation | Mutual exclusion, memory ordering, completion contract |
| Public Java API? | **No public `Thread.handshake`** | Has `synchronized`, `ReentrantLock`, `AtomicInteger`, etc. |
| Protects `counter++`? | No | Appropriate lock/atomic can |
| Creates happens-before for user fields? | Not an application contract | Per JMM and `java.util.concurrent` |
| Can target one thread? | Yes, at JVM level | Lock/task orchestration by code design |
| Related to global safepoint? | Can avoid global stop for some work | Not a safepoint API |
| Portability | Depends on JVM implementation | Java SE APIs with compatible contracts |
| How to verify | Appropriate JVM logs/source/JFR/JVMTI | Unit/concurrency tests and code review |

**Sentence to remember:** "Java has Thread-Local Handshakes so locks are unnecessary" is **false**. The JVM needs handshakes to be safe when the **JVM** performs work; applications need synchronization to be safe when the **application** reads/writes shared state.

## 6. Java Memory Model: What Java Code Actually Needs

**Java Language Specification `17.4`** defines *happens-before* and memory effects for thread interactions. When picking synchronization tools, answer three questions:

1. **Atomicity:** Can a compound update be interleaved?
2. **Visibility:** Will Thread B see values Thread A wrote?
3. **Ordering / happens-before:** Which actions are guaranteed to happen before / be visible under contract?

### 6.1. Atomicity

```java
counter++;
```

This is a Java expression inside a method, not an atomic increment merely because the variable is `int`. It is read → compute → write. If two threads increment an unprotected variable concurrently, increments can be lost.

Solutions as needed:
- `synchronized` protecting the critical section;
- `ReentrantLock` when extra lock features are needed;
- `AtomicInteger.incrementAndGet()` for a simple counter;
- Immutable/CAS structures when invariants are complex and design fits.

There is **no** way to "invoke JEP 312" from a Java application to automatically protect `counter++`.

### 6.2. Visibility

Thread A can write `data=42`, and Thread B needs to read the accurate value once signaled "ready."

`volatile` can ensure visibility/ordering:
- A writes regular data;
- A writes `volatile ready = true`;
- B reads `ready == true`;
- B reads the data.

The corresponding volatile write/read pair establishes **happens-before** under JMM. Seeing published data comes from the **memory model**, not whether a JVM handshake ran.

### 6.3. Ordering

Typical guarantees:

| Situation | Happens-before |
|---|---|
| Same thread | Earlier action in program order before later action |
| `synchronized` | Unlock of a monitor before subsequent lock of the **same monitor** |
| `volatile` | Volatile write before subsequent corresponding volatile read |
| `Thread.start()` | Actions before `start` happen before actions of the started thread |
| `Thread.join()` | Worker actions before termination happen before actions after successful `join()` |
| `CountDownLatch` | Actions before `countDown()` before actions after successful `await()` |
| `Executor` | Actions before submission per `java.util.concurrent` guarantees before task execution |
| `Future.get()` | Asynchronous task actions before actions after retrieving result via `get` |
| `Lock` | Release/acquire of the same lock per lock contract |

There is no rule "a JVM handshake occurred, therefore every field in every Java object becomes synchronized."

## 7. When to Choose `synchronized`?

`synchronized` is appropriate when multiple threads modify **shared mutable state** and critical sections need protection.

Class snippet example:

```java
final class Counter {
    private int count;

    synchronized void increment() {
        count++;
    }

    synchronized int read() {
        return count;
    }
}
```

Both methods use **the same Counter instance's monitor**:
- No two threads execute the `increment()` body on the same instance simultaneously;
- Reads/writes inside the lock have appropriate memory-order semantics;
- A monitor release before the next lock establishes happens-before under JMM.

### 7.1. Choosing the exact same lock

Anti-pattern:

```java
synchronized (new Object()) {
    sharedCounter++;
}
```

Each execution creates a new monitor, failing to **protect** the shared variable from other threads using different monitors.

Proper pattern in a class:

```java
private final Object lock = new Object();

void increment() {
    synchronized (lock) {
        sharedCounter++;
    }
}
```

All code paths accessing `sharedCounter` must obey the corresponding locking policy.

### 7.2. An application lock is not a JVM safepoint

`synchronized(lock)` is a Java monitor operation; it does not mean "ask HotSpot to stop all Java threads" or "send a thread-local handshake to a target thread."

A JVM may perform internal work at monitor-related points, yet **the public contract of `synchronized`** remains mutual exclusion and memory ordering, not an internal handshake protocol.

## 8. Complete Java Example 1 — Synchronized Counter

File **`SynchronizedCounterDemo.java`**:

```java
import java.util.concurrent.CountDownLatch;

public class SynchronizedCounterDemo {
    static final class Counter {
        private int value;

        synchronized void increment() {
            value++;
        }

        synchronized int get() {
            return value;
        }
    }

    public static void main(String[] args)
            throws InterruptedException {
        Counter counter = new Counter();
        CountDownLatch start = new CountDownLatch(1);
        Thread[] workers = new Thread[4];

        for (int i = 0; i < workers.length; i++) {
            workers[i] = new Thread(() -> {
                try {
                    start.await();
                    for (int j = 0; j < 10_000; j++) {
                        counter.increment();
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });
            workers[i].start();
        }

        start.countDown();
        for (Thread worker : workers) {
            worker.join();
        }

        System.out.println("expected=40000");
        System.out.println("actual=" + counter.get());
        System.out.println("correct=" +
                (counter.get() == 40_000));
    }
}
```

```bash
javac --release 17 -encoding UTF-8 SynchronizedCounterDemo.java
java SynchronizedCounterDemo
```

**Verified stdout:**

```text
expected=40000
actual=40000
correct=true
```

### 8.1. Why is the result guaranteed right in normal runs?

- Four worker threads each increment `value` 10,000 times.
- `CountDownLatch start` lets workers wait for a start signal; it does **not** lock `value` itself.
- `synchronized` on the same Counter instance protects increments.
- `Thread.join()` ensures `main` proceeds only after each worker terminates.
- `get()` also uses the same monitor.
- The exact sum is `4 × 10000 = 40000`.

Removing `synchronized` from accesses introduces a **data race** and can lose increments. **One test run still printing 40,000 does not prove unlocked code is correct**: concurrency scheduling varies.

### 8.2. This demo does not simulate Handshake::execute

There is no public `Handshake::execute` in Java SE. This program only verifies the **Java synchronization contract**. Do not attribute `correct=true` to an invisible JVM handshake.

## 9. When to Choose `ReentrantLock`?

`java.util.concurrent.locks.ReentrantLock` provides mutual exclusion similar to monitors, plus:

- `tryLock()` when trying to acquire the lock without blocking;
- `tryLock(timeout, unit)` when a timeout is needed;
- `lockInterruptibly()` when handling interruption while waiting;
- `Condition` to coordinate waiting/signaling on a specific lock;
- Optional fairness policy (with a throughput trade-off).

Class snippet pattern:

```java
private final java.util.concurrent.locks.ReentrantLock lock =
        new java.util.concurrent.locks.ReentrantLock();

private int stock = 10;

void reserve() {
    lock.lock();
    try {
        if (stock <= 0) {
            throw new IllegalStateException("out of stock");
        }
        stock--;
    } finally {
        lock.unlock();
    }
}
```

`unlock()` must be in `finally`. All other methods reading/modifying `stock` must follow the same lock policy.

**Do not confuse `ReentrantLock.lock()` with a JVM thread-local handshake**. One protects shared application state; the other serves VM-internal coordination.

### 9.1. Deadlocks remain the application's responsibility

A holds `lock1` waiting for `lock2`, while B holds `lock2` waiting for `lock1`: that is an application **deadlock** risk. JVM handshakes do not automatically order two locks properly.

Proper measures:
- Choose consistent lock ordering;
- Keep critical sections short;
- Use timeouts/cancellation where appropriate;
- Minimize shared mutable invariants;
- Use concurrent collections/immutable data where suitable.

## 10. What Does `volatile` Guarantee and Not Guarantee?

`volatile` provides **memory visibility and ordering** for certain shared state, yet **does not create mutual exclusion**.

Pattern:

```java
final class Publication {
    int payload;
    volatile boolean ready;
}
```

If a producer writes `payload=42` then `ready=true`, and a consumer observes `ready==true` via volatile read then reads `payload`, the JMM provides the appropriate happens-before relationship.

**Incorrect:** assuming `volatile int counter; counter++;` is an atomic increment. The increment still consists of multiple steps.

Other APIs:
- `AtomicBoolean` for atomically updated flags;
- `AtomicInteger` for counters;
- `AtomicReference<T>` to publish an immutable snapshot or perform CAS updates;
- `VarHandle` for memory access modes with formal semantics.

None of these APIs ask user code to "send a HotSpot handshake."

### 10.1. `Thread.onSpinWait()` is not a handshake either

`Thread.onSpinWait()` is a **CPU/runtime hint** for busy-wait loops. It does not ensure visibility, confirm producer publication, or provide a mutex.

Use busy-spinning only with a very clear latency/CPU reason. For waiting on data, typically prefer `CountDownLatch`, `Future`, `BlockingQueue`, or an appropriate synchronizer.

## 11. `AtomicInteger` Handles Increments; Does Not Auto-Protect Multi-Variable Invariants

`AtomicInteger.incrementAndGet()` is an atomic update of **one integer variable**.

```java
java.util.concurrent.atomic.AtomicInteger total =
        new java.util.concurrent.atomic.AtomicInteger();

total.incrementAndGet();
int result = total.get();
```

Snippet inside a method. These methods are specified by Java SE and need no public JVM handshake.

If maintaining invariant `available + reserved == 100`:
- Incrementing/decrementing **two separate AtomicIntegers** does not form an atomic transaction across both;
- Another thread can observe intermediate state between the two updates;
- Protect the invariant with **a single critical section**, or publish an **immutable aggregate** atomically via `AtomicReference` if the design fits.

Never use handshake/JVM safepoint counts as proof that invariants are preserved.

## 12. Complete Java Example 2 — Volatile Publication and Atomic Counter

File **`VolatileAtomicDemo.java`**:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class VolatileAtomicDemo {
    static final class Shared {
        int payload;
        volatile boolean ready;
    }

    public static void main(String[] args)
            throws InterruptedException {
        Shared shared = new Shared();
        Thread producer = new Thread(() -> {
            shared.payload = 42;
            shared.ready = true;
        });
        producer.start();

        long deadline =
                System.nanoTime() + 5_000_000_000L;
        while (!shared.ready &&
                System.nanoTime() < deadline) {
            Thread.onSpinWait();
        }
        if (!shared.ready) {
            throw new IllegalStateException(
                    "producer did not publish");
        }

        System.out.println(
                "publishedPayload=" + shared.payload);
        producer.join();

        AtomicInteger total = new AtomicInteger();
        Thread a = new Thread(() -> {
            for (int i = 0; i < 5_000; i++) {
                total.incrementAndGet();
            }
        });
        Thread b = new Thread(() -> {
            for (int i = 0; i < 5_000; i++) {
                total.incrementAndGet();
            }
        });

        a.start();
        b.start();
        a.join();
        b.join();

        System.out.println("atomicCounter=" + total.get());
        System.out.println("atomicCorrect=" +
                (total.get() == 10_000));
    }
}
```

```bash
javac --release 17 -encoding UTF-8 VolatileAtomicDemo.java
java VolatileAtomicDemo
```

**Verified stdout:**

```text
publishedPayload=42
atomicCounter=10000
atomicCorrect=true
```

### 12.1. Why is payload 42 observed?

The producer performs:
1. `shared.payload = 42`;
2. `shared.ready = true` (volatile write).

The consumer reads `payload` **only after** seeing the volatile flag is `true`. Under JMM, corresponding volatile write/read in order **establishes happens-before** for prior data. There is no need to invoke a JVM handshake from Java.

### 12.2. Why is the atomic total 10,000?

Two threads each increment `AtomicInteger` 5,000 times; the increment method is atomic. Main calls `join()` to wait for both to finish before reading the value. The result is 10,000.

### 12.3. Why have a deadline?

The spin loop is used **solely to illustrate visibility** and has a deadline to avoid waiting forever. If the producer is severely delayed by the scheduler, the example can throw a timeout. Real apps should use blocking synchronizers unless specialized latency requirements apply.

**Do not infer:** `Thread.onSpinWait()` is a thread-local handshake. The word "spin" in the app says nothing about how the JVM coordinates JavaThreads at the VM level.

## 13. When to Use `CountDownLatch`?

`CountDownLatch` is a one-time (*one-shot*) synchronizer:

- Created with count N;
- `countDown()` decrements the count;
- `await()` waits for the count to reach zero;
- Once zero, subsequent `await()` calls return immediately;
- Does **not** reset its count for reuse like `CyclicBarrier`.

Per Javadoc, actions before `countDown()` happen-before actions after a successful `await()` in another thread.

Use cases:
- N worker tasks starting upon a signal;
- A main thread waiting for multiple workers to prepare resources;
- Waiting for a group of asynchronous tasks to finish.

**Note:** a latch **coordinates completion/ordering**; it does not mutually exclude writes to an `int counter` if workers still increment a plain variable without locking.

## 14. `Future.get()` and `Thread.join()` Are Completion Synchronization

`Thread.join()` waits for a thread to **terminate**.

`Future.get()` waits for an asynchronous computation's result, or throws `ExecutionException` if the task failed. It provides memory consistency guarantees for task actions prior to retrieval.

`ExecutorService` lets you submit tasks and manage pools.

Distinguish:
- `submit()`: task was submitted for execution/queueing, **not necessarily finished yet**;
- `future.get()`: waits for task result and receives exceptions per contract;
- `shutdown()`: instructs pool to accept no new tasks;
- `isShutdown()`: pool received shutdown request;
- `isTerminated()`: all tasks finished and pool terminated per contract.

**Do not replace `join/get` with `Thread.sleep(100)`** because sleeping 100 ms does not prove workers finished.

## 15. Complete Java Example 3 — CountDownLatch + ExecutorService + Future

File **`LatchExecutorDemo.java`**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class LatchExecutorDemo {
    public static void main(String[] args)
            throws Exception {
        ExecutorService executor =
                Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<Integer>> futures = new ArrayList<>();

        try {
            for (int i = 1; i <= 4; i++) {
                final int n = i;
                Callable<Integer> job = () -> {
                    start.await();
                    return n * n;
                };
                futures.add(executor.submit(job));
            }

            start.countDown();
            int sum = 0;
            for (Future<Integer> future : futures) {
                sum += future.get();
            }

            System.out.println("tasks=" + futures.size());
            System.out.println("sumOfSquares=" + sum);
        } finally {
            start.countDown();
            executor.shutdown();
        }

        System.out.println("shutdownRequested=" +
                executor.isShutdown());
    }
}
```

```bash
javac --release 17 -encoding UTF-8 LatchExecutorDemo.java
java LatchExecutorDemo
```

**Verified stdout:**

```text
tasks=4
sumOfSquares=30
shutdownRequested=true
```

Four tasks compute squares of 1, 2, 3, and 4. The sum is `1 + 4 + 9 + 16 = 30`.

### 15.1. Why does `Future.get` matter?

Main does not assume workers finish within an arbitrary sleep duration. It **waits for actual results** of each task via `get()`.

`CountDownLatch` only determines when tasks are allowed to begin; it does not protect shared mutable variables inside each task if tasks write to shared state.

### 15.2. Why `shutdownRequested=true`?

The pool received `shutdown()` in `finally`. `isShutdown()` returns `true`, though that does not mean `isTerminated()` is immediately `true`. Those are two different states.

**Everything here uses Java SE APIs**, not a user-controllable wrapper around HotSpot handshakes.

## 16. `ThreadLocal` Is Not Thread-Local Handshakes

The two concepts only share the phrase "thread-local."

### `ThreadLocal<T>`

```java
ThreadLocal<String> requestContext =
        ThreadLocal.withInitial(() -> "none");

requestContext.set("request-123");
String id = requestContext.get();
requestContext.remove();
```

Snippet inside a method, needing `java.lang.ThreadLocal`. Each thread has its own thread-local value instead of sharing a single field.

When used to hold request context or thread-bound data, remember:
- Thread pools **reuse threads**, which can leak context if `remove()` is not called timely;
- `ThreadLocal` is not synchronization between threads;
- A `ThreadLocal` creates no mutex for shared objects;
- It does not cause the VM to run a handshake operation.

### Thread-Local Handshakes

HotSpot uses handshakes to **coordinate VM operations with a JavaThread**. No `ThreadLocal<String>` object is a way to register a VM callback. You cannot add a `ThreadLocal` and expect global safepoints to stop occurring.

## 17. How Do `Thread.sleep()`, `interrupt()`, and `LockSupport.park()` Differ from Handshakes?

| API | Meaning in applications | Should not be mistaken for |
|---|---|---|
| `Thread.sleep(...)` | Wait for a duration | Completion guarantee or JVM handshake |
| `Thread.join()` | Wait for thread termination | VM callback on another thread |
| `Thread.interrupt()` | Interruption request, behavior per operation | Immediate thread kill or VM handshake |
| `Thread.onSpinWait()` | Hint inside busy-wait loops | Memory barrier protecting shared state itself |
| `LockSupport.park()` | Parking primitive for synchronizers | JVM global safepoint |
| `Object.wait()/notifyAll()` | Monitor wait/signal | Thread-local handshake |
| `CountDownLatch.await()` | Wait for count completion | JVM-internal handshake callback |

A common anti-pattern:

```java
while (!done) {
    Thread.sleep(10);
}
```

This is a **faulty illustrative snippet**, assuming `done` can be written from another thread; `InterruptedException` must be handled. If `done` lacks proper synchronization/volatile, sleeping provides no general happens-before guarantee for B to observe A's update.

If waiting for completion, use `join`/`Future.get`/`CountDownLatch`. If needing state visibility, use `volatile`, locks, or appropriate primitives. The two goals can be combined, yet they do not overlap.

## 18. Thread Dumps, ThreadMXBean, JFR, and JVMTI

In a modern JVM, developers or tools can inspect thread state via:

- `Thread.getState()` or `Thread.getStackTrace()`;
- `java.lang.management.ThreadMXBean`;
- `jcmd` thread dumps / diagnostic commands;
- Java Flight Recorder (JFR);
- Java Virtual Machine Tool Interface (JVMTI) for native agents.

These tools help **observe or diagnose**, not guarantee the application has locked its data.

**Do not claim** every call to `Thread.getStackTrace()` or `ThreadMXBean.dumpAllThreads` triggers **strictly one thread-local handshake**. Public Java APIs promise no 1:1 mapping to any HotSpot implementation; how the JVM collects data can change.

A thread dump showing a `BLOCKED` thread may mean it is waiting on a monitor. That **does not prove by itself** a JEP 312 handshake occurred. Distinguish:

- Application **thread state**;
- **VM safepoint/handshake events**;
- **Lock contention**;
- **Race conditions**;
- **Lifecycle/completion**.

Never use a diagnostic command to "force the JVM to synchronize all Java variables."

## 19. Observing Handshakes with HotSpot Unified Logging

On verified OpenJDK 24.0.2, `java -Xlog:help` lists the **`handshake` tag**. To find valid tags on the current runtime:

```bash
java -Xlog:help
```

On supporting HotSpot/JDKs, diagnostic logging can be enabled in a test environment:

```bash
java -Xlog:handshake=debug -cp . MyApp
```

**Note:** `MyApp` is an existing main class; this is an **illustrative command**, not a standalone program.

Conditions:
1. Not every run produces obvious handshake logs.
2. Absence of logs **does not prove** handshake infrastructure is unused.
3. `-Xlog:safepoint=info` and `-Xlog:handshake=debug` are two **different** perspectives.
4. Formats/tag levels can vary across HotSpot builds.
5. Excessive `trace/debug` incurs overhead; do not leave it on in production without evaluation.
6. Never treat the presence of handshake logs as proof that `counter++` is atomic or Java data was properly published.

A global safepoint may have its own logs; a thread-local handshake does not necessarily require a global safepoint. **Observing internal JVM events** and **testing business concurrency correctness** are two separate tasks.

## 20. Do Java 21+ Virtual Threads Change This Distinction?

**No.** Virtual threads (Java 21+) let programs run many concurrent tasks with lower thread cost in suitable workloads. They are typically executed by the runtime on platform carrier threads.

However:
- Virtual threads **do not abolish the Java Memory Model**;
- `synchronized`/`Lock` still retain their contracts;
- `volatile`/atomics remain necessary when shared state demands them;
- `CountDownLatch`/`Future` remain necessary for completion;
- `ThreadLocal` is an abstraction for per-thread data, **not** Java 10 JEP 312 handshakes;
- HotSpot target JavaThread/carrier and handshake details can differ across JDK versions.

**Do not assume** calling a `Thread` API on a virtual thread dispatches a HotSpot handshake corresponding to an internal JavaThread; that is not a public API contract.

With virtual threads, continue examining lock contention, blocking, cancellation, and resource management. Do not apply a 2018 JVM mechanism description to every new implementation without verification.

## 21. Practical Scenario: Multi-Variable Invariant

Suppose an application manages inventory:

```java
int available = 100;
int reserved = 0;

void reserveOne() {
    available--;
    reserved++;
}
```

This is a **non-thread-safe snippet**. Business rules require `available + reserved == 100` in every snapshot a reader observes.

Two separate updates are not an atomic transaction. Unprotected increments/decrements of shared variables can cause **lost updates** or readers seeing intermediate states.

Valid solutions:
- A shared monitor/`ReentrantLock` covering both updates and snapshot reads;
- A combined immutable state published via `AtomicReference` with CAS;
- A design avoiding shared mutable state.

**Do not solve this** by:
- Putting a couple of fields in `ThreadLocal` expecting shared state synchronization;
- Calling `Thread.sleep()` between two assignments;
- Running `jcmd` to take a thread dump;
- Enabling `-Xlog:handshake`;
- Believing a VM handshake paused the exact thread and blocked readers.

## 22. Common Misconceptions

| False claim | Correction |
|---|---|
| "JEP 312 added a public `Thread.handshake` API." | No, it is a HotSpot internal mechanism. |
| "Thread-Local Handshake is `ThreadLocal`." | No, `ThreadLocal` stores per-thread data. |
| "A handshake is a monitor lock." | No, VM-internal coordination differs from Java mutual exclusion. |
| "VM handshakes make `counter++` thread-safe." | No, locks/atomics are required. |
| "With handshakes there are never global safepoints." | No, eligible global VM operations still need safepoints. |
| "Every handshake callback is run by the target itself." | No, the VM can handle it when the target is in a safe state. |
| "No safepoint log means no handshakes." | No, logging categories and events differ. |
| "Taking a thread dump synchronizes all Java variables." | No, it is diagnostic. |
| "`volatile int x` makes `x++` atomic." | No, `volatile` is insufficient for compound updates. |
| "`Thread.sleep(100)` guarantees a worker finished." | No, use `join`/future/latch. |
| "`CountDownLatch` protects a mutable counter itself." | No, the latch coordinates timing; the counter still needs synchronization. |
| "`ExecutorService.shutdown` means all tasks are done." | No, shutdown request differs from termination. |
| "AtomicInteger protects an invariant across multiple fields." | Not automatically. |
| "`ReentrantLock` is the API to call HotSpot handshakes." | No, it is a Java mutual exclusion API. |
| "Virtual threads mean happens-before is no longer needed." | No, the JMM still applies. |
| "One passing concurrency test proves no data race exists." | No, proper semantic design and testing are required. |
| "JEP 312 guarantees latency always decreases." | No guarantee; depends on workload/VM. |

## 23. Checklist Before Review or Merge

- [ ] Accurately state JEP 312 was introduced in **Java 10** and is a **JVM internal improvement**?
- [ ] Distinguish global safepoints from thread-targeted handshakes?
- [ ] Avoid claiming every callback always runs directly on the target thread?
- [ ] Avoid claiming handshakes eliminate all STW pauses?
- [ ] Avoid inventing a nonexistent `Thread.handshake(...)` API?
- [ ] Shared mutable state has proper lock/atomic/happens-before?
- [ ] Methods accessing shared fields use the **same monitor**?
- [ ] Avoided misusing `volatile` for compound increments?
- [ ] Multi-variable invariants protected under a consistent policy?
- [ ] `ReentrantLock.unlock()` placed inside `finally`?
- [ ] Completion uses `join`/`Future.get`/`CountDownLatch` rather than sleep-based guessing?
- [ ] Interruption/timeouts handled during long waits?
- [ ] Avoided confusing `ExecutorService.shutdown` with `isTerminated`?
- [ ] `ThreadLocal` cleaned up properly when using thread pools?
- [ ] Diagnostic logs/JFR/JVMTI used for **observation**, not replacing synchronization?
- [ ] Java 21+ virtual threads distinguished from HotSpot internal `JavaThread`?
- [ ] Java examples compiled/run and stdout verified?
- [ ] Knowledge still valid for modern Java, without using legacy APIs to "stop" threads?

A good code review comment:

> "JEP 312 helps HotSpot coordinate with a target JavaThread when a VM operation is needed. It **does not make `counter++` safe**. If multiple threads update the same counter, choose `AtomicInteger.incrementAndGet()` or a monitor protecting the shared state."

Another comment:

> "Do not use `Thread.sleep` to wait for a task. It does not confirm completion and does not guarantee visibility. Use `Future.get`, `CountDownLatch`, or `join`, with proper timeout/cancellation handling."

## 24. Review Questions and Answers

**1.** In which Java release were Thread-Local Handshakes added?

**Answer:** **Java 10**, via **JEP 312**.

**2.** Is this a public Java API or a HotSpot VM internal mechanism?

**Answer:** **HotSpot internal mechanism**.

**3.** Is there a Java SE `Thread.handshake(Runnable)`?

**Answer:** **No**.

**4.** How does a global safepoint differ from a handshake for one thread?

**Answer:** A global safepoint coordinates multiple JavaThreads under a global condition; a thread-local handshake can coordinate with one target without forcing all threads into the same safepoint.

**5.** Does a handshake callback always run on the target JavaThread?

**Answer:** **No**; the VM can handle it when the target is already in a safe state.

**6.** Does a JVM handshake make `counter++` atomic?

**Answer:** **No**; use appropriate synchronization/atomic operations.

**7.** Why is `synchronized` useful?

**Answer:** It provides mutual exclusion on the same monitor and memory-ordering guarantees.

**8.** Is `volatileCounter++` atomic?

**Answer:** **No**, because it is a multi-step read–modify–write.

**9.** What does `AtomicInteger.incrementAndGet()` guarantee?

**Answer:** Atomic increment of a value with Java SE-specified memory effects.

**10.** Is `ThreadLocal<T>` Thread-Local Handshakes?

**Answer:** **No**.

**11.** Does `Thread.sleep` guarantee a task completed?

**Answer:** **No**; use `join`/`Future.get`/latch.

**12.** When does `CountDownLatch.await()` return successfully?

**Answer:** When the count reaches zero per contract, or was already zero.

**13.** What does `Future.get()` provide?

**Answer:** Waiting for the task result and memory consistency guarantees for task actions.

**14.** Does `ExecutorService.shutdown` immediately make `isTerminated()` true?

**Answer:** Not necessarily.

**15.** Is `-Xlog:handshake=debug` an API to synchronize business data?

**Answer:** **No**, it only enables VM diagnostic logging.

**16.** Does a thread dump showing `BLOCKED` prove a JEP 312 handshake?

**Answer:** **No**, it may be monitor contention.

**17.** Do virtual threads allow dropping locks and the JMM?

**Answer:** **No**; shared mutable state still requires proper synchronization.

**18.** Why shouldn't JVM handshakes be used to protect an inventory invariant?

**Answer:** Handshakes handle VM operations; invariants must be protected at the application level via locks, atomic snapshots, or designs avoiding shared state.

## 25. Official Documentation

- [OpenJDK JEP 312 — Thread-Local Handshakes](https://openjdk.org/jeps/312): specification of purpose and design limits in Java 10.
- [OpenJDK HotSpot `handshake.hpp`](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/handshake.hpp): modern HotSpot-internal example; **not a Java SE API**.
- [OpenJDK HotSpot `safepoint.hpp`](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/runtime/safepoint.hpp): global safepoint mechanism in the VM.
- [JLS `17 — Threads and Locks`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): Java Memory Model and happens-before.
- [Oracle Java SE 25 — `java.util.concurrent` package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html): memory consistency effects.
- [Oracle Java SE 25 — `Thread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): platform/virtual threads, join/start/interruption.
- [Oracle Java SE 25 — `ReentrantLock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): lock semantics and usage.
- [Oracle Java SE 25 — `AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic access.
- [Oracle Java SE 25 — `CountDownLatch`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): task coordination and happens-before.
- [Oracle Java SE 25 — `ExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit/shutdown/lifecycle.
- [Oracle Java SE 25 — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): completion and result visibility.
- [Oracle Java SE 25 — `ThreadLocal`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ThreadLocal.html): per-thread variables.
- [Oracle Java SE 25 — The `java` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): Unified Logging options such as `-Xlog:help`.

**Summary:** **Java 10 JEP 312** lets HotSpot coordinate internally with specific JavaThreads in a safe state without always requiring a global safepoint. It **does not** add a Java synchronization API. For multithreaded programs, continue protecting shared state using **`synchronized`, `ReentrantLock`, `volatile`, `AtomicInteger`, and synchronizers** grounded in the **Java Memory Model**.
