# Java Memory Model, Visibility, and the Happens-Before Relationship

When two Java threads access shared data, the order of statements in source code is **not enough** to conclude that one thread will see changes made by the other. Compilers, the JIT, CPUs, and the memory subsystem can optimize execution, while scheduling across threads is non-deterministic. The **Java Memory Model (JMM)** defines formal rules for which values a read is allowed to observe, operation ordering, and how threads coordinate safely.

This lesson belongs to the **Concurrency Fundamentals** chapter, module **JAVA_VERSION_JAVA27 — Java 27 and Related Knowledge**. The content is based on the Java Language Specification (JLS) and concurrency APIs **valid in Java SE 27**. The examples use `synchronized`, `volatile`, `Thread.start()`/`join()`, `AtomicInteger`, and utilities in `java.util.concurrent`; they do not rely on preview syntax or deprecated thread coordination techniques.

After this lesson, you will be able to:

- Distinguish **visibility** (observing changes), **ordering** (observed order), and **atomicity** (indivisibility).
- Read and explain the **happens-before** relationship, including single-thread program order, `synchronizes-with`, and transitivity.
- Identify a **data race** and why a program that "works on my machine" can still be broken.
- Choose appropriately among `volatile`, `synchronized`, atomic classes, `Thread.join()`, or higher-level coordination utilities.
- Perform **safe publication** of data, especially with `final` fields and immutable objects.
- Avoid misusing `sleep`, busy loops, time-based testing, or assuming that virtual threads automatically solve data races.

## 1. What problem does the JMM solve?

Consider an object used by two threads:

```java
class State {
    int value;
    boolean ready;

    void publish() {
        value = 42;
        ready = true;
    }

    int observe() {
        return ready ? value : -1;
    }
}
```

If the **same thread** calls `publish()` and then `observe()`, the expected result is `42`. However, if thread A calls `publish()` and thread B calls `observe()` **without synchronization**, you cannot infer that B seeing `ready == true` guarantees B must see `value == 42`. The program has a **data race** on the shared fields and no relationship guaranteeing data publication between the two threads.

Notable possibilities:

- Thread B may read `ready == false` even though thread A has already executed the assignment statement during the actual run.
- Even when observing `ready == true`, reading `value` is not guaranteed to behave as the programmer intended without appropriate synchronization.
- The code may appear "correct" across many runs and then fail when the JIT optimizes aggressively, the CPU architecture changes, or contention increases.

You should **not** use this unsynchronized example as a test expecting a fixed output. Its purpose is to recognize a design flaw, not to predict a specific interleaving.

The JMM is a **language contract** about permissible behaviors of memory operations; it is not a claim that every Java variable necessarily lives in a separate CPU cache or that every `volatile` access directly "flushes data to physical RAM."

## 2. Three properties to separate: visibility, ordering, and atomicity

| Property | Question | Example |
|---|---|---|
| **Visibility** | When A writes data, is B guaranteed to see the change when needed? | B reads `ready == true` and sees the published `value` |
| **Ordering** | Is operation A guaranteed to be observed before operation B in memory ordering? | Write payload before raising the `ready` signal |
| **Atomicity** | Can an operation or group of operations be interleaved by another thread to corrupt state? | Two threads increment a counter without losing an update |

An assignment `volatile int counter = 1` is a volatile write that carries the memory guarantees and atomicity of that individual write, but **`counter++` is not atomic**: the expression must read the old value, add one, and write it back. Two threads can read the same value and overwrite each other's result.

You must also distinguish **visibility** from **liveness**: guaranteeing that reading a synchronization signal sees the corresponding data does **not** automatically guarantee that a thread will always be scheduled by the CPU, remain unblocked, or terminate within a specific deadline.

## 3. How is the happens-before relationship defined?

Under JLS §17.4.5, writing `hb(A, B)` means operation A **happens-before** operation B. This relationship establishes a formal notion of ordering and visibility between operations, most importantly across different threads.

Three foundational rules:

1. **Program order:** within a single thread, each operation happens-before every operation that follows it in that thread's *program order*.
2. **Synchronizes-with:** if a synchronization action A *synchronizes-with* action B, then `hb(A, B)`.
3. **Transitivity:** if `hb(A, B)` and `hb(B, C)`, then `hb(A, C)`.

Illustrating the relationship:

```mermaid
flowchart LR
    A["Thread A: write payload = 42"] -->|"program order"| B["Thread A: volatile write ready = true"]
    B -->|"synchronizes-with"| C["Thread B: volatile read ready sees true"]
    C -->|"program order"| D["Thread B: read payload"]
    A -.->|"transitive happens-before"| D
```

In this example, suppose B's read of `ready` observes the value published by A and there are no other racing updates. A's write to `payload` happens-before B's read of `payload`. This is **message passing** via a synchronization variable.

**Subtlety:** happens-before is **not a wall-clock timer** and does not mean the JVM must execute every physical instruction in that exact order. The JMM allows implementation-level optimizations and reorderings as long as the observable behavior remains within the set of valid executions. Likewise, `hb(A, B)` does not mean B always reads the value A wrote if another write to the same variable is permitted to intervene.

## 4. Commonly used happens-before edges

| Mechanism | Guaranteed Relationship | Important Condition |
|---|---|---|
| **Program order** | Earlier action in the same thread happens-before later action | Does not itself create an edge between two threads |
| **Monitor** | Unlock of monitor M happens-before a **subsequent** lock on the same M in synchronization order | Both sides must use the same monitor |
| **`volatile`** | Volatile write to V happens-before a subsequent volatile read of V in synchronization order | **Same volatile variable V**; provides no mutual exclusion |
| **`Thread.start()`** | The action calling `start()` happens-before actions in the started thread | Does not automatically create the reverse edge |
| **`Thread.join()`** | Actions of the completed thread happen-before actions after `join()` returns normally in the waiting thread | Must wait for target thread to finish; do not confuse with a timeout while it is still running |
| **Interrupt** | An `interrupt()` action happens-before the point where another thread detects the interruption | Requires a mechanism that detects interruption |
| **Default initialization** | Writing default values of variables happens-before other actions per JMM rules | Does not make subsequent ordinary assignments safe |

The `java.util.concurrent` library classes add clearly specified **memory consistency effects**, including `Future.get()`, `Executor.execute(...)`, `CountDownLatch.await()`, and concurrent collections. These mechanisms are usually easier to use and express intent better than designing low-level synchronization protocols yourself.

Do not equate *synchronizes-with* and *happens-before*: *synchronizes-with* creates direct edges between synchronization actions; *happens-before* also includes program order **and all of their transitive closure**.

## 5. Data races and sequential consistency

Two operations accessing **the same variable** conflict if at least one of them is a write. Under the JLS, when two conflicting accesses are **not ordered by happens-before**, the program contains a **data race**.

Example:

```java
class UnsafeCounter {
    int count = 0;

    void increment() {
        count++;
    }
}
```

If two threads call `increment()` concurrently without synchronization, accesses to `count` are unprotected, so increments can be lost. The bug can occur **even when** each thread is scheduled fairly and no Java exception is thrown.

The JLS provides a strong guarantee: when a program is **correctly synchronized**, its behaviors can be understood as a sequentially consistent execution order (*sequential consistency*). That means developers can reason in terms of valid interleavings of operations instead of guessing cache/JIT transformations.

However, **being data-race-free does not mean an algorithm is always correct**. For example, two separate atomic operations—"check balance" and "deduct balance"—can still produce a business bug if they are required to be **one indivisible transaction**. You cannot replace invariant design merely by having good visibility on each individual access.

## 6. `volatile`: publishing signals and data

The `volatile` keyword is suitable for status flags or references published between threads, especially when one side writes and the other observes. A valid version of the opening example:

```java
final class PublishedValue {
    private int payload;
    private volatile boolean ready;

    void publish(int value) {
        payload = value; // Write data first.
        ready = true;    // Volatile write publishes the data.
    }

    int readOrDefault() {
        if (!ready) {    // Volatile read.
            return -1;
        }
        return payload;  // Sees the write that occurred before publish.
    }
}
```

Here, we assume **single-time publication**, `payload` is not modified after publication, and there are no competing publishers. If the reading thread observes `ready == true` after the publisher's write `ready = true`, the earlier write to `payload` **happens-before** the read of `payload`.

The order **must not be reversed**:

```java
// Unsafe for publishing payload:
// ready = true;   // Signals readiness too early.
// payload = 42;   // Receiver may read data before it is assigned.
```

Do not treat `volatile` as a "lightweight lock" for every situation. It does not protect a read-modify-write sequence and does not prevent two threads from concurrently mutating other fields of an object. If multiple fields must be updated as an indivisible unit, use a monitor/lock or an immutable snapshot replaced atomically.

### 6.1. `volatile` does not guarantee a waiter will ever complete

A loop:

```java
// Conceptual example, do not use as a default waiting mechanism:
// while (!ready) {
//     Thread.onSpinWait();
// }
```

`Thread.onSpinWait()` is only a **spin-loop optimization hint**; it creates no new happens-before edge and has no timeout. If the publisher never runs or never sets `ready = true`, the loop can run forever and consume resources. In normal applications, use `CountDownLatch`, `Future`, `BlockingQueue`, or a wait mechanism with a business-appropriate timeout.

## 7. `volatile counter++` is still not atomic

Common buggy example:

```java
class VolatileCounter {
    volatile int count;

    void increment() {
        count++; // Read + add + write: not an atomic operation.
    }
}
```

Suppose initially `count = 0`:

| Step | Thread A | Thread B |
|---|---|---|
| 1 | Reads `count == 0` | |
| 2 | | Reads `count == 0` |
| 3 | Computes `0 + 1`, writes `1` | |
| 4 | | Computes `0 + 1`, writes `1` |
| Result | | **1 instead of 2** |

Both reads/writes can be volatile and the result still loses an increment. You need an **atomic read-modify-write**:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    void increment() {
        count.incrementAndGet();
    }

    int current() {
        return count.get();
    }
}
```

`AtomicInteger.incrementAndGet()` performs an atomic update with memory effects defined by `VarHandle`. It fits a simple counter. However, multiple fields with mutual constraints do not automatically become a transaction just because one field uses `AtomicInteger`.

If you need counting under extremely high contention, `LongAdder` may be an appropriate choice for statistics, though `sum()` is not an atomic snapshot while updates are still occurring. Choose tools based on the **exact contract** to guarantee, not benchmarks alone.

## 8. `synchronized`: mutual exclusion and visibility

A monitor protects a critical section and creates a happens-before relationship between unlock/lock actions on **the same monitor**:

```java
final class SafeCounter {
    private int count;

    synchronized void increment() {
        count++;
    }

    synchronized int current() {
        return count;
    }
}
```

When threads use only these two methods to access `count`:

- At most one thread holds `SafeCounter`'s monitor at a time.
- Increments cannot be interleaved between the read and write inside the critical section.
- The first thread exiting the `synchronized` method is an unlock; when another thread enters a `synchronized` method on **the same object**, the subsequent lock receives the corresponding memory effects.
- Readers observe consistent state under that synchronization rule.

When using explicit blocks, **the lock must be the same on both the write side and the read side**:

```java
final class SharedBalance {
    private final Object lock = new Object();
    private long cents;

    void deposit(long amount) {
        if (amount < 0) throw new IllegalArgumentException();
        synchronized (lock) {
            cents = Math.addExact(cents, amount);
        }
    }

    long balance() {
        synchronized (lock) {
            return cents;
        }
    }
}
```

`synchronized(lockA)` on the write side and `synchronized(lockB)` on the read side do **not** create an unlock–lock edge on the same monitor. A `lock` field should usually be kept `private final` to prevent external code from accidentally locking on the same object or replacing the lock reference.

**Note:** `synchronized` supports **reentrant** locking, and the JVM automatically releases the monitor when exiting a block/method even if an exception is thrown. Even so, design acquisition order across multiple locks to avoid **deadlock**; avoid holding locks during long blocking I/O whenever possible.

## 9. `Thread.start()` and `Thread.join()`: two-way publication

The JMM provides two particularly useful rules:

- **Before → after start:** all actions in the starting thread prior to calling `start()` are ordered happens-before actions in the started thread.
- **Before → after join:** all actions in a child thread happen-before actions in the waiting thread after `join()` completes normally for that thread.

```java
final class Result {
    int value;
}

Result result = new Result();
result.value = 7;

Thread worker = Thread.ofVirtual().start(() -> {
    // Sees value=7 assigned by creating thread before Thread.start().
    result.value = result.value * 6;
});

worker.join();
System.out.println(result.value); // 42.
```

Here `Result.value` **does not need `volatile`**, because the protocol uses only one child thread to update it, and the parent thread awaits a successful `join()` **before reading**. Assigning 7 before start is published to the worker; the worker assigning 42 is published back to the caller after join. If the parent thread reads `result.value` **while the worker is still running**, another synchronization mechanism is needed to avoid a data race.

`Thread.ofVirtual()` is a stable API supported in Java 27. A platform thread created with `Thread.ofPlatform()` follows the **exact same Java Memory Model**.

**Do not infer from `Thread.sleep(...)`** that another thread has finished writing data. `sleep` and `yield` create no memory synchronization relationships; they do not replace `join`, `volatile`, latches, or locks. With timed join, if the deadline expires while the worker is still alive, waiting does not prove the worker has finished.

### 9.1. Handling interrupts while waiting

`join()` can throw `InterruptedException`. In a method declaring `throws InterruptedException`, you can propagate the exception to the caller. If you catch it and cannot handle it, you should normally restore the interrupted status:

```java
try {
    worker.join();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Cancel work or return the decision to the caller.
    throw new IllegalStateException("Interrupted while waiting for worker", ex);
}
```

Never silently swallow an interrupt and then read data as if the worker had completed.

## 10. `final` fields: special initialization guarantees, not magic thread-safety

JLS §17.5 provides **final-field semantics**: if `final` fields are properly assigned in the constructor and the reference to the object **does not escape before the constructor finishes**, other threads seeing the object have special guarantees regarding the initialized values of those `final` fields.

```java
final class Settings {
    final int maxRetries;
    final String endpoint;

    Settings(int maxRetries, String endpoint) {
        this.maxRetries = maxRetries;
        this.endpoint = java.util.Objects.requireNonNull(endpoint);
    }
}
```

However:

- `final` does **not** make the object pointed to by that reference deeply immutable.
- `final List<String> items` does not stop another thread from mutating a shared `ArrayList`.
- Other **non-final** fields in the same object do not automatically receive the full special initialization guarantees of final-field semantics.
- Do not publish `this` from a constructor via shared variables, callbacks, listeners, or starting a thread that could access incomplete state.
- The safest practice remains **safe publication** of the object through an explicit synchronization mechanism.

A record or immutable class with immutable components, such as `record Config(int retries, String endpoint) {}`, often reduces the concurrency reasoning burden, provided its contents are validly constructed and properly published.

## 11. Safe publication: publishing an object instead of disjoint fields

If you need to replace a configuration set with multiple attributes as a single unit, you can build an **immutable snapshot** and publish it via **a single volatile reference**:

```java
record AppConfig(String endpoint, int timeoutMillis) {
    AppConfig {
        java.util.Objects.requireNonNull(endpoint);
        if (timeoutMillis <= 0) {
            throw new IllegalArgumentException("Timeout must be positive");
        }
    }
}

final class ConfigStore {
    private volatile AppConfig current =
            new AppConfig("https://example.test", 1_000);

    void replace(AppConfig next) {
        current = java.util.Objects.requireNonNull(next);
    }

    AppConfig snapshot() {
        return current;
    }
}
```

A single call to `snapshot()` retrieves **one consistent `AppConfig` reference**, containing both the endpoint and timeout of the same version. There is no scenario where you read the old config's endpoint and the new config's timeout **if the caller only uses components from the same retrieved snapshot**, and the record does not leak mutable state.

`volatile` does not turn `replace` plus any multi-step check/update involving other state into a transaction. If multiple threads build new snapshots based on the current snapshot and must avoid overwriting lost updates, use `AtomicReference<AppConfig>` with an appropriate CAS/`updateAndGet` loop.

### 11.1. Safe publication differs from an "unchanging reference"

A `final` reference pointing to a mutable collection does not protect mutations occurring after the constructor. Conversely, you can publish an immutable structure using `volatile`, a monitor, a thread-safe queue, or completing a task and retrieving via `Future.get()`. After publication, do not mutate unprotected internal contents.

When accepting a mutable collection as input, consider a defensive copy like `List.copyOf(source)` before publishing, keeping in mind that this copy **does not deep-copy** mutable element objects.

## 12. High-level concurrency tools that establish happens-before

You do not need to build every memory protocol from `volatile` and monitors. The `java.util.concurrent` package documentation defines useful **memory consistency effects**:

| Tool | Notable Relationship | Use Case |
|---|---|---|
| `Executor.execute(task)` | Actions before submitting a task happen-before the task begins executing | Handing off work to an executor |
| `Future.get()` | Actions of the async task happen-before actions after retrieving the result | Receiving a completed result |
| `CountDownLatch.countDown()` → `await()` | Actions before `countDown` happen-before actions after `await` returns normally | Waiting for data preparation |
| `BlockingQueue.put()` → `take()` | Publication through placing/taking elements in a concurrent collection | Transferring data between producer/consumer |
| `Lock.unlock()` → `lock()` | Release–acquire on the same synchronizer | Protecting state with `ReentrantLock` |
| `ConcurrentHashMap` | Carries memory effects corresponding to element publication/read operations | Multi-threaded lookup tables |

Do not interpret individual lookups in `ConcurrentHashMap` as a consistent snapshot of **the entire map** while updates are still ongoing. Thread safety of individual operations does not equate to atomicity of a multi-operation workflow.

### 12.1. `CountDownLatch` transfers state without needing volatile on the payload

```java
import java.util.concurrent.CountDownLatch;

final class Handoff {
    int answer;
    final CountDownLatch done = new CountDownLatch(1);
}

Handoff handoff = new Handoff();

Thread producer = Thread.ofVirtual().start(() -> {
    handoff.answer = 42;
    handoff.done.countDown();
});

handoff.done.await();
System.out.println(handoff.answer); // 42.
producer.join(); // Clean up worker lifecycle; visibility already comes from await.
```

When `await()` returns normally because the latch reached 0, the write `answer = 42` before `countDown()` is guaranteed visible to code following `await()`. There is no need to declare `answer volatile` **if there are no other unsynchronized updates**.

If using the `await(timeout, unit)` overload, you must **check the boolean return value**: a timeout does not confirm the producer has finished.

### 12.2. `Future.get()` and result transfer

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Integer> result = executor.submit(() -> 40 + 2);
    System.out.println(result.get()); // 42.
}
```

In Java 27, the virtual-thread-per-task executor is an official API. `Future.get()` both supplies the completed result and provides memory effects for the task's actions before the caller uses the result. Handle `InterruptedException` and `ExecutionException` according to the enclosing method's contract.

## 13. Atomic classes, VarHandle, and memory guarantee levels

Common tools include:

- `AtomicInteger`, `AtomicLong`, `AtomicBoolean`, and `AtomicReference<T>`: tools for individual values with get/set and appropriate atomic update operations.
- `VarHandle`: a lower-level API providing access modes such as plain, opaque, acquire/release, volatile, and compare-and-set.
- `ReentrantLock`, `Semaphore`, `CountDownLatch`: tools for managing thread coordination.

`VarHandle.getVolatile()`/`setVolatile(...)` carry the corresponding volatile memory effects; `getAcquire()` and `setRelease(...)` express different constraints from full volatile pairs. Do not randomly change access modes just to "go faster" without proving all required synchronization edges.

Normal application code should start with the **simplest high-level API** that accurately expresses the contract: `synchronized` for a group of state fields, `AtomicInteger` for a counter, `BlockingQueue` for message passing. Use `VarHandle` only when you genuinely need fine-grained memory control and thoroughly understand the specification.

## 14. `long` and `double`: atomicity of individual reads/writes

Under JLS §17.7, a **non-volatile** read/write on `long` or `double` may, by specification, be treated as two 32-bit halves in some implementations. Modern JVMs often provide better practical optimizations/guarantees on many platforms, yet you should not rely on hardware assumptions in place of Java's contract.

A read/write of a `volatile long` or `volatile double` is guaranteed **atomic** at the level of that single value:

```java
final class Sequence {
    volatile long lastPublished;
}
```

This does **not** mean incrementing `lastPublished++` is atomic, or that reading two separate volatile fields produces a simultaneous snapshot of both.

If a structure needs to update `long balance` and `long version` as an indivisible pair, protect both with **the same monitor/lock** or publish an immutable record through a single reference.

## 15. Virtual threads must also obey the JMM

Java 27 supports **virtual threads** as a lightweight thread model for many tasks with I/O wait times. However:

- Virtual threads and platform threads **both** obey the Java Memory Model.
- Replacing `new Thread(...).start()` with `Thread.ofVirtual().start(...)` **does not automatically fix** a data race.
- `Thread.start()`, `join()`, `synchronized`, `volatile`, and `java.util.concurrent` utilities still retain their synchronization meaning.
- Multiple virtual threads concurrently writing to an unsynchronized `HashMap` is still an unsafe design.
- Do not assume that "more virtual threads" makes a non-atomic counter increment correct.

Virtual threads help choose an appropriate execution model, but **correctness** still comes from clear state-sharing boundaries and happens-before relationships.

## 16. Complete runnable example with Java 27

Create the file `HappensBeforeDemo.java`:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

public class HappensBeforeDemo {
    static final class Holder {
        int value;
    }

    static final class SynchronizedCounter {
        private int count;

        synchronized void increment() {
            count++;
        }

        synchronized int get() {
            return count;
        }
    }

    static void repeat(int times, Runnable operation) {
        for (int i = 0; i < times; i++) {
            operation.run();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        // A. Write before start, read in worker, then join.
        Holder initial = new Holder();
        initial.value = 7;

        Thread reader = Thread.ofVirtual().start(() ->
                System.out.println("start sees: " + initial.value));
        reader.join();

        // B. Worker writes ordinary field; join publishes result to main.
        Holder result = new Holder();
        Thread writer = Thread.ofVirtual().start(() ->
                result.value = 42);
        writer.join();
        System.out.println("join result: " + result.value);

        // C. Two threads increment a counter through the same monitor.
        SynchronizedCounter counter = new SynchronizedCounter();
        Thread first = Thread.ofVirtual().start(
                () -> repeat(1_000, counter::increment));
        Thread second = Thread.ofVirtual().start(
                () -> repeat(1_000, counter::increment));
        first.join();
        second.join();
        System.out.println("synchronized counter: " + counter.get());

        // D. Atomic read-modify-write for a single counter.
        AtomicInteger atomic = new AtomicInteger();
        Thread a = Thread.ofVirtual().start(
                () -> repeat(1_000, atomic::incrementAndGet));
        Thread b = Thread.ofVirtual().start(
                () -> repeat(1_000, atomic::incrementAndGet));
        a.join();
        b.join();
        System.out.println("atomic counter: " + atomic.get());

        // E. Latch publishes data: does not require volatile on payload.
        Holder payload = new Holder();
        CountDownLatch done = new CountDownLatch(1);
        Thread publisher = Thread.ofVirtual().start(() -> {
            payload.value = 99;
            done.countDown();
        });
        done.await();
        System.out.println("latch result: " + payload.value);
        publisher.join();
    }
}
```

Run with JDK 27:

```bash
java --version
java HappensBeforeDemo.java
```

Output:

```text
start sees: 7
join result: 42
synchronized counter: 2000
atomic counter: 2000
latch result: 99
```

Quick explanation:

1. `initial.value = 7` occurs before `start`, so the worker reads the prepared value.
2. `result.value = 42` in the worker happens-before main's read **after `join()`**.
3. Increments to `counter` are protected by the same monitor; main waits for both threads and thus observes all 2,000 increments.
4. `AtomicInteger.incrementAndGet()` provides atomic read-modify-write; `join` ensures main reads after both workers finish.
5. `CountDownLatch.countDown()` and `await()` form a publication protocol; after waiting succeeds, main reads `payload.value == 99`.

This is an **example with deterministic output via synchronization**, without trying to reproduce a probabilistic race condition.

## 17. Common misconceptions and mistakes

| Misconception / Flawed Design | Why Is It Wrong? | Appropriate Approach |
|---|---|---|
| "Thread A ran earlier in wall-clock time, so thread B is guaranteed to see every write." | Observed wall-clock order does not replace happens-before. | Establish synchronization via monitors, volatile, join, latches, or appropriate APIs. |
| "Putting `volatile` on a counter makes `counter++` atomic." | `++` is a multi-step read-modify-write. | `AtomicInteger.incrementAndGet()` or `synchronized`. |
| "Both use `synchronized`, so any lock works." | The unlock–lock edge requires **the same monitor**. | Choose the exact same lock object for both reads and writes. |
| "`Thread.sleep(100)` is enough to wait for the result." | Sleep does not confirm the worker finished and creates no synchronization. | `join`, `Future.get`, or a latch, with timeouts where needed. |
| "With `final`, all internal state is immutable." | Final does not automatically make referenced objects/collections immutable. | Build immutable snapshots; avoid exposing mutable references. |
| "Calling `join()` once still yields the result even if interrupted." | InterruptedException means the wait did not complete as expected. | Propagate or restore interruption; never assume the worker finished. |
| "`volatile ready` lets multiple writers update payload freely." | Single-publication protocols do not resolve overlapping updates. | Locks, atomic snapshots, or a task-serialization mechanism. |
| "`ConcurrentHashMap` makes a multi-step check–update cycle atomic." | Thread safety of individual operations does not always protect multi-step invariants. | Use combined operations like `compute` per contract or overarching synchronization. |
| "Adding virtual threads will cure race conditions." | Scheduling mechanics change; the JMM does not. | Fix the state-sharing protocol. |
| "Tests ran 10,000 times with no errors, so there is no race." | A data race may not manifest on the tested configuration. | Design by the JMM, code review, and use appropriate stress tools. |
| "`volatile long` makes `long++` atomic." | Atomicity of a single load/store does not cover addition. | `AtomicLong` or a lock. |

## 18. Exercises and review matrix

### Exercise 1 — Identifying data races

Examine the following code:

```java
class Pair {
    int x;
    int y;
}

Pair p = new Pair();
// Thread 1: p.x = 1; p.y = 1;
// Thread 2: int a = p.x; int b = p.y;
```

Identify which operation pairs conflict and whether a happens-before relationship exists between the two threads. Why must you not assume thread 2 always sees `(0, 0)` or `(1, 1)`? Design a solution using **one** monitor or one volatile reference to an immutable record.

### Exercise 2 — Two increments

Given two threads, each calling `increment()` 1,000 times on the same object, compare `int count`, `volatile int count`, `AtomicInteger`, and a `synchronized` method. Which cases guarantee a total of 2,000 once both threads finish and the caller has called `join`?

### Exercise 3 — Publishing data with volatile

A producer writes `payload = 123`, then `ready = true` where `ready` is a volatile field. A consumer reads `ready` and, if it returns `true`, reads `payload`. Draw the chain of program-order and synchronizes-with edges; explain what changes if the producer writes `ready = true` **before** `payload = 123`.

### Exercise 4 — Thread start and join

A main thread populates data in a `Holder`, then calls `Thread.ofVirtual().start(...)`. The worker reads and updates the holder, and main calls `join()`. Draw both publication directions: main → worker via start, and worker → main via join.

### Exercise 5 — Timeout is not success

Write an example using `CountDownLatch.await(1, TimeUnit.SECONDS)`. If it returns `false`, do not read the payload as if it were ready. Define appropriate handling: returning an error, canceling work, or executing a bounded retry workflow.

### Essential review matrix

| Scenario | Review Question |
|---|---|
| Reading and writing ordinary variables from multiple threads | Is there a data race? |
| Using `volatile` | Are the operations being protected truly just status publication/observation? |
| Using `synchronized` | Do both readers and writers use the exact same monitor? |
| Using `AtomicInteger` | Does the business invariant fit inside **a single atomic variable**? |
| Using `join` or `Future.get` | Does the caller wait for normal completion before reading results? |
| Timeouts/interrupts present | Does the code recognize an unsuccessful wait outcome? |
| `final` and object graphs | Does the constructor let `this` escape early? Are mutable elements shared? |
| Virtual threads present | Are shared-state operations synchronized just as with platform threads? |

## 19. Safe concurrent program design checklist

1. List all data that can be **accessed by multiple threads**, especially with write operations.
2. Identify each **write → read** path that must be published; pinpoint its exact happens-before edge.
3. Separate needs for **visibility**, **ordering**, and **atomicity**; never pick `volatile` to fix a read-modify-write.
4. If using monitors, place the same lock on both writes and reads; avoid holding multiple locks without an ordering rule.
5. When publishing a group of values, consider an **immutable snapshot** instead of updating separate fields piecemeal.
6. Keep objects private until constructors complete; never leak `this`.
7. When awaiting threads or tasks, use `join`/`Future.get`/latches/queues and handle **timeouts, interrupts, and task failures**.
8. Do not treat `Thread.sleep`, `Thread.yield`, or `Thread.onSpinWait` as proof of visibility.
9. Check concurrent collection contracts: thread safety of single operations does **not** imply a multi-step sequence is atomic.
10. Even when using virtual threads, apply the JMM in full and minimize shared mutable state.
11. Use tests to help uncover issues, but prove correctness with **synchronization rules**, not scheduling luck.

**Conclusion:** the essence of the Java Memory Model is **happens-before**, not a simplistic story about caches or execution speed. When happens-before relationships are properly placed, one thread can observe operations published by another thread under Java's contract. `volatile` fits signals or carefully designed snapshots; `synchronized` and atomic classes support correct state updates; high-level concurrency APIs connect work stages. Prioritize **correctness and clear contracts** before performance tuning.

## 20. Official References

- [Java SE 27 — JLS §17.4: Memory Model](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html#jls-17.4): memory actions, synchronization order, valid execution conditions.
- [Java SE 27 — JLS §17.4.4: Synchronization Order](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html#jls-17.4.4): `synchronizes-with`, volatile, monitors, start, termination, and interrupt.
- [Java SE 27 — JLS §17.4.5: Happens-before Order](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html#jls-17.4.5): program order, transitivity, and data races.
- [Java SE 27 — JLS §17.5: Final Field Semantics](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html#jls-17.5): initialization guarantees for final fields.
- [Java SE 27 — JLS §17.7: Non-Atomic Treatment of double and long](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html#jls-17.7): limits of non-volatile reads/writes on 64-bit values.
- [Java SE 27 — `java.util.concurrent` Package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/package-summary.html): memory consistency effects of `Executor`, `Future`, synchronizers, and concurrent collections.
- [Java SE 27 — Thread API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): `start`, `join`, interruption, and virtual threads.
- [Java SE 27 — AtomicInteger API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomicity of increments and reads/writes.
- [Java SE 27 — VarHandle API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html): plain, opaque, acquire/release, and volatile access modes.
