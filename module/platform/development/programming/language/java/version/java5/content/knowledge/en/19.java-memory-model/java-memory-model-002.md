# Data Races vs. Race Conditions

When multiple threads access shared state concurrently, the program's outcome can depend on **the order in which operations are executed**. There are two concepts to distinguish: **data race** and **race condition**. They are related to concurrency, but they are not synonymous. A data race is an issue of memory accesses not being ordered by an appropriate synchronization relationship; a race condition is a logic bug where correctness depends on how operations interleave.

This lesson belongs to the **Memory Model** chapter of the `JAVA_VERSION_JAVA5` module. The content uses the Java Memory Model (JMM) rules that still apply in modern Java to analyze the causes of, identify, and fix both types of issues. The primary tools include `synchronized`, `volatile`, atomic classes, concurrent data structures, immutability, and limiting shared state.

## 1. Distinguishing Data Race and Race Condition

The two terms are often used interchangeably in everyday conversation, but when analyzing bugs they must be separated:

| Concept | Nature | Question to Ask |
| --- | --- | --- |
| **Data race** | Two threads have conflicting accesses to the same variable, at least one access is a write, and those accesses are not ordered by a happens-before relationship | Are the reads/writes properly synchronized and published according to the JMM? |
| **Race condition** | The outcome or correctness depends on the order/timing of interleaved operations | Is there a sequence of related operations that must be executed as a single logical unit? |

A data race is a technical concept of the JMM. A race condition is a broader concept about the correctness of a concurrent program. A program can avoid data races yet still have a race condition if each individual operation is safe, but the **business operation sequence** is not atomic.

Examples:

- Two threads concurrently execute `counter++` on a shared variable without synchronization: there is a data race and increments can be lost.
- Two threads separately call `containsKey` and then `put` on a `ConcurrentHashMap`: each method is safe, and there is not necessarily a data race inside the map structure, but the check-then-insert sequence can have a race condition.

Therefore, merely finding and eliminating data races is not enough to prove that multithreaded logic is correct.

## 2. Data Race Under the Java Memory Model

The JMM describes how threads observe memory reads and writes. Two accesses are considered **conflicting accesses** when they access the same variable and at least one access is a write. A data race occurs when there are two conflicting accesses not ordered by a **happens-before** relationship.

Example:

```java
public class DataRaceExample {
    private int value = 0;

    public void write() {
        value = 42;
    }

    public int read() {
        return value;
    }
}
```

If one thread calls `write()` while another thread calls `read()`, and there is no synchronization mechanism creating a happens-before relationship between the two operations, the program has a data race on `value`.

Several points to understand accurately:

1. Having **multiple threads** alone is not enough to conclude there is a data race; there must be unordered conflicting accesses.
2. Two threads concurrently reading a variable with no writes do not create a data race on that variable.
3. If all conflicting accesses are ordered using the same lock or an appropriate synchronization mechanism, the data race is eliminated for those accesses.
4. Seeing a result “commonly during test runs” does not prove the program is safe under the JMM.

Java does not define a data race as “any arbitrary behavior” in the way commonly interpreted in some other language models. The JMM still specifies bounds on observable program behavior, but when a data race exists, the programmer cannot rely on the desired read/write ordering without a synchronization relationship.

## 3. Race Condition: Bugs Dependent on Execution Order

A race condition arises when the business outcome depends on how operations from multiple threads interleave. It can exist even when every individual method called is thread-safe.

### Example: Check-Then-Write on a Concurrent Map

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class CheckThenActExample {
    private final ConcurrentMap<String, String> owners =
        new ConcurrentHashMap<>();

    public void register(String key, String owner) {
        if (!owners.containsKey(key)) {
            owners.put(key, owner);
        }
    }
}
```

Suppose two threads register the same key concurrently:

```text
Luồng A                         Luồng B
-------                         -------
containsKey("job") -> false
                                containsKey("job") -> false
put("job", "A")
                                put("job", "B")
```

The final result may be owner B, even though thread A checked and decided to register first. The individual methods of `ConcurrentHashMap` are thread-safe, but **the pair containsKey + put is not an atomic operation**.

Fix with an intentional operation (replace the registration method above with this version):

```java
public boolean registerIfAbsent(String key, String owner) {
    return owners.putIfAbsent(key, owner) == null;
}
```

`putIfAbsent` combines checking and inserting into a single atomic operation under the map's contract. Only one thread can receive the result “there was no previous value and it was added successfully” for the same key.

This example primarily illustrates a **logic-level race condition**. The `ConcurrentHashMap` structure protects its internal operations; the caller must still choose the right atomic API rather than combining multiple independent calls.

## 4. Classic Data Race Example: Non-Atomic Increment

The expression `counter++` looks like a single operation, but logically consists of:

1. Reading the current value.
2. Computing the new value.
3. Writing the new value.

```java
public class Counter {
    private int value;

    public void increment() {
        value++;
    }

    public int get() {
        return value;
    }
}
```

Suppose `value` is initially 0:

```text
Luồng A                         Luồng B
-------                         -------
đọc value -> 0
                                đọc value -> 0
tính 1
                                tính 1
ghi value = 1
                                ghi value = 1

Kết quả: 1, trong khi mong đợi 2.
```

This is a **lost update**, and at the same time there is a data race on `value`. An unprotected increment does not guarantee the result when multiple threads execute concurrently.

Do not confuse the atomicity of certain single reads/writes with the atomicity of an entire expression. The JMM specifies atomicity rules for variable read/write operations, but `value++` remains a read-modify-write sequence.

## 5. Visibility Data Race: Reading Thread Does Not See Changes as Expected

A data race does not only cause lost updates. It can also prevent a reading thread from observing a write at the time the programmer expects.

```java
public class StopFlag {
    private boolean stopped = false;

    public void runWorker() {
        while (!stopped) {
            // Thực hiện công việc.
        }
    }

    public void requestStop() {
        stopped = true;
    }
}
```

If one thread runs `runWorker()` and another thread calls `requestStop()` without synchronization, the program has a data race on `stopped`. There is no guarantee that the worker will see the write of `true` as the program intends; compiler/JIT optimizations are also allowed based on JMM rules.

This is why you should not use an ordinary boolean variable as a stop signal between threads. An appropriate state publication mechanism is needed, such as `volatile` or `AtomicBoolean`.

## 6. Happens-before: The Foundation for Eliminating Data Races

**Happens-before** is an ordering relationship in the JMM. If action A happens-before action B, the effects of A are guaranteed to be visible according to memory rules when B executes. This relationship is formed from synchronization rules and transitivity.

Important edges in Java applications:

| Rule | Relationship Created |
| --- | --- |
| **Program order** | Within a single thread, an earlier action in program order happens-before a later action |
| **Monitor unlock/lock** | Unlocking a monitor happens-before the next lock on the same monitor |
| **Volatile write/read** | Writing a volatile field happens-before subsequent reads of that field in synchronization order |
| **Thread start** | Actions before calling `Thread.start()` happen-before actions in the new thread |
| **Thread join** | All actions of a thread happen-before another thread successfully finishes `join()` on that thread |
| **Transitivity** | If A happens-before B and B happens-before C, then A happens-before C |

Example of publishing data with a monitor:

```java
class SharedState {
    private int data;

    public synchronized void publish(int newData) {
        data = newData;
    }

    public synchronized int read() {
        return data;
    }
}
```

Both methods lock on the same monitor of the `SharedState` object. When the writing thread exits the synchronized method, it releases the lock; the next lock on the same monitor creates a happens-before relationship. This both protects the operation and guarantees visibility for accesses through the same lock.

**Condition:** all accesses that need to be coordinated to the shared state must follow the same locking rule. If there is an unlocked direct read/write method, the synchronization invariant can be broken.

## 7. Using `synchronized` When Protecting Operations or Multi-Variable Invariants

`synchronized` provides two important things:

- **Mutual exclusion:** at any time only one thread holds the corresponding monitor to execute that synchronized region.
- **Visibility/order:** releasing a monitor and re-acquiring the same monitor creates a happens-before relationship.

Fix the counter with a lock:

```java
public class SynchronizedCounter {
    private int value;

    public synchronized void increment() {
        value++;
    }

    public synchronized int get() {
        return value;
    }
}
```

Increments and reads are protected by the same object monitor. Two threads cannot concurrently execute the bodies of two synchronized methods on the same instance.

### Protecting a Multi-Field Invariant

Suppose a wallet has a balance and a transaction count. If both fields must always be updated as a single unit, the same lock should be used:

```java
public class Wallet {
    private final Object lock = new Object();
    private long balance;
    private long transactionCount;

    public void deposit(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        synchronized (lock) {
            balance += amount;
            transactionCount++;
        }
    }

    public Snapshot snapshot() {
        synchronized (lock) {
            return new Snapshot(balance, transactionCount);
        }
    }

    public record Snapshot(long balance, long transactionCount) {
    }
}
```

Here `Snapshot` is a record (Java 16+), carrying a copy of the values at a point while the lock is held. For earlier Java versions, the record can be replaced with an immutable class with a corresponding constructor and getters.

If two independent locks were used for `balance` and `transactionCount`, a reading thread could observe two values belonging to two different transaction states. A single shared lock clearly expresses that the two fields form **one business invariant**.

## 8. Using `volatile` for Simple State Needing Visibility

`volatile` is suitable when multiple threads read/write an independent state variable, and each update does not need to be combined with other operations to form an atomic transaction.

```java
public class VolatileStopFlag {
    private volatile boolean stopped;

    public void runWorker() {
        while (!stopped) {
            doOneUnitOfWork();
        }
    }

    public void requestStop() {
        stopped = true;
    }

    private void doOneUnitOfWork() {
        // Một bước công việc hữu hạn.
    }
}
```

Writing `stopped = true` is a volatile write; corresponding volatile reads have the visibility and ordering rules of the JMM. This is an appropriate pattern for a simple stop flag.

### `volatile` Does Not Make Increment Atomic

```java
private volatile int count;

public void increment() {
    count++; // Vẫn là read-modify-write, có thể mất cập nhật.
}
```

`volatile` guarantees that reads and writes of the variable have visibility and synchronization-order semantics, but does not turn a read–compute–write sequence into an atomic operation. If multiple threads increment the counter concurrently, use `synchronized` or `AtomicInteger`.

**Rule:** use `volatile` for simple state that does not depend on multi-step read-then-write; use a lock or atomic when read-modify-write is needed or when maintaining an invariant involving multiple variables.

## 9. Using Atomic Classes for Read-Modify-Write Operations

Classes in `java.util.concurrent.atomic` provide atomic operations based on mechanisms such as compare-and-set (CAS). For a simple counter, `AtomicInteger` or `AtomicLong` is usually more suitable than writing an unsynchronized increment yourself.

```java
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicCounter {
    private final AtomicInteger value = new AtomicInteger();

    public int increment() {
        return value.incrementAndGet();
    }

    public int get() {
        return value.get();
    }
}
```

`incrementAndGet()` performs an atomic increment and returns the value after incrementing. Multiple threads calling this method will not lose increments like the unsynchronized `int++` example.

When a conditional update is needed:

```java
AtomicInteger stock = new AtomicInteger(10);

int remaining = stock.updateAndGet(
    current -> current > 0 ? current - 1 : current
);
```

This snippet updates the quantity atomically, but from the final value alone it is not always possible to deduce accurately **whether the current thread successfully claimed one unit** when multiple threads operate concurrently. If you need a success/failure result for this specific reservation attempt, use a CAS loop:

```java
static boolean tryReserve(AtomicInteger stock) {
    while (true) {
        int current = stock.get();
        if (current <= 0) {
            return false;
        }
        if (stock.compareAndSet(current, current - 1)) {
            return true;
        }
    }
}
```

CAS attempts to replace the value only if it still equals the value just read. If another thread updated it first, the attempt fails and the loop reads again. This approach keeps the check and decrement in a single atomic operation.

### Atomic Does Not Automatically Protect a Group of Variables

If multiple related fields need to be updated simultaneously, one `AtomicInteger` per field does not create a joint transaction. You can use a lock, or encapsulate the related state in an immutable object and replace the reference using `AtomicReference<State>`. Clearly identify the invariant to protect before choosing a concurrency primitive.

## 10. When Does a Race Condition Still Exist Despite No Data Race?

A thread-safe data structure protects its own operations, but does not automatically know the business sequence the application intends to perform.

`ConcurrentHashMap` example:

```java
if (map.get(key) == null) {
    map.put(key, createValue());
}
```

Each map call may be safe, yet two threads can still both see that no value exists yet and both create an object. If you only want to set a value when the key does not exist yet, use `putIfAbsent`. If you need to create a value in a coordinated way per key, consider `computeIfAbsent` and ensure the mapping function has no dangerous side effects when invoked under the API's contract.

Another example is **check-then-act on an external resource**:

```java
// Không an toàn về logic khi nhiều tiến trình/luồng cùng tạo file:
if (!Files.exists(path)) {
    Files.createFile(path);
}
```

Both parties may check that the file does not exist yet, after which one succeeds in creating it and the other receives an error. If the goal is to create a new file when it does not exist, calling `Files.createFile(path)` directly and handling `FileAlreadyExistsException` is more appropriate. Creating the file is a conditional operation performed by the file system and does not need to be split into two check and action steps.

**Lesson:** look for an atomic API that matches the business operation itself, instead of combining multiple thread-safe operations into a sequence and assuming the sequence is also thread-safe.

## 11. Thread Confinement and Immutability: Reducing the Need for Synchronization

Not all state needs a lock. One way to reduce data races is **not sharing mutable data**:

- **Thread confinement:** each thread owns its own data; other threads do not access or modify that data.
- **Immutable object:** state does not change after creation, so multiple threads can read without coordinating writes.
- **Message passing:** threads exchange messages via a queue or concurrent mechanism rather than modifying the same object together.

Example where each invocation creates a local accumulator:

```java
public int sum(int[] values) {
    int total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}
```

The `total` variable belongs to the call's stack and is not shared across threads if each thread calls the method independently. The input array itself must still be protected if another thread can modify it while summing.

With message passing, `BlockingQueue` or appropriate concurrent constructs can serve as the boundary for exchanging data. Remember that putting a reference into a queue does not automatically turn a mutable object into an immutable one; after sending, the sender should stop modifying it or use a clear ownership contract.

## 12. Safe Publication Is Also Part of the Problem

Even when an object has been properly initialized in one thread, another thread still needs to **see the reference and initialized state** through a valid publication mechanism. Common ways include:

| Publication Method | Meaning |
| --- | --- |
| A `static final` field initialized during class initialization | The class initialization mechanism guarantees publication of the assigned values |
| A `final` field in a properly constructed object without letting `this` escape early | The JMM provides special guarantees for final fields after the constructor completes |
| Writing/reading via the same `synchronized` monitor | Unlock happens-before the next lock on the same monitor |
| Writing/reading a `volatile` field | A volatile write happens-before corresponding volatile reads in synchronization order |
| Putting/taking via a concurrent collection per the collection's contract | Operations have memory consistency relationships specified by the API documentation |

Example of why `this` should not escape in a constructor before initialization finishes:

```java
public class UnsafeRegistration {
    private int value;

    public UnsafeRegistration(Registry registry) {
        registry.register(this); // this thoát ra trước khi constructor hoàn tất
        value = 42;
    }
}
```

If the registry publishes the reference to another thread while the constructor is still running, that thread can observe the object before initialization finishes. Complete initialization first and then publish through a safe mechanism.

## 13. Approaches That Do Not Replace Synchronization

| Approach | Why It Does Not Solve Data Race/Race Condition |
| --- | --- |
| Calling `Thread.sleep(...)` to “let the other thread finish” | Sleep does not create a happens-before relationship and does not guarantee required ordering |
| Running tests multiple times without seeing errors | The execution schedule may not reproduce the buggy interleaving |
| Using `volatile` for `counter++` | Visibility does not make read-modify-write atomic |
| Using `ConcurrentHashMap` while combining multiple independent calls | Thread-safe individual methods do not mean the business sequence is atomic |
| Locking one object while another thread locks a different object | Two different monitors do not create the same synchronization boundary |
| Marking a field `final` while leaving a mutable object inside | `final` fixes the reference, not making the referenced object's state immutable |
| Relying on log ordering or `println` | Logging may affect execution scheduling, but does not replace a synchronization contract |

Data races and race conditions should also be distinguished from **deadlock**, **livelock**, and **starvation**. Deadlock is threads waiting on each other in a cycle; livelock is threads remaining active without making progress; starvation is a thread not receiving enough opportunities to execute. A system can be free of data races yet still suffer from these liveness failures.

## 14. How to Inspect and Test Concurrency Bugs

Concurrency bugs are often hard to reproduce because they depend on execution scheduling. An inspection process should combine:

1. **Identify shared state:** list variables, objects, collections, and resources that multiple threads can access.
2. **Map accesses:** where each variable is read/written, which threads perform it, and what lock or volatile mechanism protects it.
3. **Identify business invariants:** for example, non-negative balance, only one owner per key, or each job assigned to only one consumer.
4. **Verify happens-before:** point out the specific mechanism establishing ordering; do not rely on guessing that one thread “must have run first.”
5. **Stress test with multiple interleavings:** run many threads and many iterations and verify final invariants; an error-free result in one run is not sufficient proof.
6. **Use appropriate tools:** for small, JMM-sensitive concurrency snippets, specialized testing tools such as OpenJDK JCStress can help explore execution outcomes; examine all valid outcomes under the JMM rather than looking only for a single expected output.

JMH is primarily used for measuring performance, not as a tool for proving concurrency correctness. Testing and benchmarking have different purposes.

### Example of Testing a Counter Invariant

```java
import java.util.concurrent.CountDownLatch;

public class CounterStressShape {
    private int count;

    private void increment() {
        synchronized (this) {
            count++;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        CounterStressShape counter = new CounterStressShape();
        int threadCount = 8;
        int iterations = 100_000;
        CountDownLatch ready = new CountDownLatch(threadCount);
        CountDownLatch start = new CountDownLatch(1);
        Thread[] workers = new Thread[threadCount];

        for (int i = 0; i < threadCount; i++) {
            workers[i] = new Thread(() -> {
                ready.countDown();
                try {
                    start.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }
                for (int j = 0; j < iterations; j++) {
                    counter.increment();
                }
            });
            workers[i].start();
        }

        ready.await();
        start.countDown();
        for (Thread worker : workers) {
            worker.join();
        }

        System.out.println(counter.count); // 800000
    }
}
```

`CountDownLatch` synchronizes the start time to increase the likelihood of threads contending simultaneously; actions before `countDown()` happen-before actions after the corresponding successful `await()`. `join` waits for the workers to finish before reading the result. Using `synchronized` protects the increment. This is a basic verification example, not a substitute for thorough stress testing or JMM analysis.

## 15. Solution Selection Table by Problem Type

| Problem | Typically Suitable Solution | Reason |
| --- | --- | --- |
| An independent status flag needing visibility | `volatile boolean` or `AtomicBoolean` | Publishes changes across threads |
| Concurrent increment/decrement counter | `AtomicInteger`, `AtomicLong`, or `LongAdder` depending on requirements | Atomic operations or statistics under contention |
| Multiple fields that must change together | Shared `synchronized`/`Lock` protection | Maintains multi-variable invariants |
| Check-then-insert on a concurrent map | `putIfAbsent`/`computeIfAbsent` | Combines logic into a per-key atomic operation |
| Multiple threads exchanging work | `BlockingQueue` or concurrent queue | Coordination mechanism and memory consistency per API |
| State that does not need to be shared | Thread confinement | Eliminates contention by design |
| Read-heavy, write-light configuration | Immutable snapshot and safe publication | Readers do not need to lock on every read |
| Conditional operation on an external resource | Atomic API of the resource, handling conflict errors | Avoids multi-step check-then-act |

No single concurrency primitive solves every problem. Start from the **invariant to protect**, then choose a mechanism with the matching contract.

## 16. Practice Exercises: Classify and Fix Bugs

### Exercise 1 — Data Race or Not?

```java
class Example {
    private int value;

    void write() {
        value = 10;
    }

    int read() {
        return value;
    }
}
```

Two threads may call `write` and `read` concurrently on the same instance without synchronization.

**Answer:** There is a data race on `value` because there are conflicting accesses, at least one write, and no happens-before between the two operations.

### Exercise 2 — Is Volatile Enough?

```java
private volatile int count;

void increment() {
    count++;
}
```

**Answer:** Not enough if multiple threads increment concurrently. `volatile` guarantees visibility and ordering, but increment is still read-modify-write. Use `AtomicInteger.incrementAndGet()` or a lock.

### Exercise 3 — Race Condition Despite Using a Concurrent Collection

```java
if (!map.containsKey(key)) {
    map.put(key, value);
}
```

**Answer:** There is a race condition in the check-then-act sequence. Use `putIfAbsent` if you only want to insert when the key is absent; use `computeIfAbsent` when creating a value per key with an appropriate mapping function.

### Exercise 4 — Protecting a Two-Field Invariant

A class holds `balance` and `transactionCount`. Each deposit must increment both; a snapshot read method must observe a consistent pair of values.

**Hint:** protect both the update and the snapshot read with the same monitor; return an immutable snapshot object instead of letting the caller read two separate getters at two points in time.

### Exercise 5 — Safe Publication

A constructor registers `this` into a registry before assigning the remaining fields.

**Answer:** There is a risk of publishing an incompletely initialized object. Finish the constructor first and then publish through a mechanism with a happens-before relationship, or use an immutable design and a safe initialization process.

## 17. Rules for Applying in Modern Java

1. Distinguish **data race** (conflicting accesses without happens-before) from **race condition** (logic dependent on interleaving); check for both.
2. Identify shared variables, reads/writes, and business invariants before choosing a concurrency primitive.
3. Use `synchronized` or `Lock` when protecting a sequence of operations or multiple fields as a single unit.
4. Use `volatile` for simple state needing visibility; do not use it in place of atomic read-modify-write.
5. Use `AtomicInteger`/`AtomicReference` for appropriate atomic updates; remember one atomic variable does not automatically protect multiple related variables.
6. Prefer immutability, thread confinement, and message passing to reduce shared mutable state.
7. Use atomic APIs such as `putIfAbsent`, `computeIfAbsent`, or specialized resource operations instead of check-then-act.
8. Prove synchronization paths with happens-before relationships; do not rely on `sleep`, logs, or single test run results.
9. Test invariants under concurrent load and consider specialized stress testing tools when analyzing JMM outcomes.

**Key takeaway:** a data race is a problem of memory read/write relationships; a race condition is a problem of correctness of an action sequence. A good concurrent Java design must both ensure accesses are properly published and ordered under the JMM and protect business invariants against any interleaving of operations.
