# Volatile, Atomics, and Lock-Free Updates in Java 27

In a concurrent Java program, multiple threads may read and modify data at the same time. Without a coordination mechanism, one thread may **fail to see changes in time**, two threads may **overwrite each other's results**, or an object may be exposed with state that was not safely published.

Three concepts frequently appear together, yet cannot substitute for one another:

- **`volatile`**: establishes visibility and memory-ordering guarantees for a variable; individual volatile reads and writes have special semantics in the Java Memory Model.
- **Atomic operation**: an operation treated as an indivisible step according to the API's contract; for example, `AtomicInteger.incrementAndGet()` updates a counter atomically.
- **Lock-free / non-blocking updates**: building concurrent algorithms on primitives such as *compare-and-set* (CAS), rather than blindly replacing every `synchronized` block with `volatile`.

This lesson belongs to the **Concurrency Fundamentals** chapter of the **Java 27 and Related Knowledge** module. Examples use the Java Memory Model, `java.util.concurrent.atomic`, `VarHandle`, concurrent structures, and standardized thread utilities; no preview features or internal/legacy APIs are required.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **visibility**, **atomicity**, and **ordering** in concurrency.
2. Explain `happens-before` and the role of a `volatile` write/read.
3. State why `volatile int counter` is still **unsafe** when calling `counter++` from multiple threads.
4. Use `AtomicInteger`, `AtomicLong`, `AtomicBoolean`, and `AtomicReference` according to their contracts.
5. Understand CAS operations, construct immutable-state update loops, and recognize the risk of repeated recomputation.
6. Know when to use `LongAdder`, `VarHandle`, and `AtomicStampedReference`.
7. Distinguish *lock-free*, *wait-free*, *blocking*, and contention/starvation phenomena.
8. Choose appropriate solutions for stop flags, counters, multi-field state, and shared data.

## 2. Three distinct problems: visibility, atomicity, ordering

Suppose two threads access shared data:

```java
class Shared {
    int data;
    boolean ready;
}
```

Thread A:

```java
shared.data = 42;
shared.ready = true;
```

Thread B:

```java
while (!shared.ready) {
    // Wait.
}
System.out.println(shared.data);
```

**This is an unsynchronized example, not code to run in production.** Without a proper synchronization relationship, these accesses create a *data race*. Java does not promise that B will promptly observe `ready == true`, nor does it promise that once B sees the flag it will see `data == 42`.

| Issue | Question | Common Measures |
|---|---|---|
| **Visibility** | Does Thread B see the value published by Thread A? | `volatile`, locks, atomics/synchronization with matching contracts |
| **Atomicity** | Can two threads interleave and lose an update? | `AtomicInteger`, CAS, `synchronized`, `Lock` |
| **Ordering** | Are operations before/after the publication point observed in a guaranteed order? | `happens-before`, acquire/release, locks, volatile |

A technique can solve some problems while **not solving all of them**. For example, `volatile` helps publish a flag and data written before the flag, yet **does not make the read–compute–write sequence of `++` an atomic operation**.

## 3. Java Memory Model and happens-before

The **Java Memory Model (JMM)** specifies which values a read can observe in a multi-threaded program and which ordering relationships must be respected.

The **happens-before** (HB) relationship is essential: if action A happens-before action B, the necessary memory effects of A are guaranteed visible to B under the rules of the JMM.

Key sources of happens-before relationships:

| Relationship | Meaning |
|---|---|
| **Program order** | Within one thread, an earlier action HB a later action in program order |
| **Volatile write/read** | A volatile write HB every subsequent read of the same volatile field in *synchronization order* |
| **Monitor unlock/lock** | Exiting a monitor (`unlock`) HB a subsequent entry into the same monitor (`lock`) |
| **Thread.start()** | Calling `start()` on a thread HB the actions inside that thread |
| **Thread termination/join** | Actions of a completing thread HB another thread detecting its termination via a mechanism like successful `join()` |
| **Transitivity** | If A HB B and B HB C, then A HB C |

Do not confuse happens-before with a physical wall clock or assume one thread must finish running completely before another thread starts. It is a **memory visibility guarantee**, not an OS execution schedule.

### 3.1. Why println or sleep does not fix races

`System.out.println` may use internal synchronization in some implementations, causing a buggy program to accidentally change behavior when logging is added. However, printing logs is not how you define synchronization relationships for business state.

`Thread.sleep(...)` delays a thread and **creates no happens-before relationship** with an arbitrary write from another thread. Therefore, you cannot fix a data race by "waiting longer."

## 4. Volatile: meaning and guarantees

Declaration:

```java
class WorkerState {
    volatile boolean stopRequested;
}
```

Write:

```java
state.stopRequested = true;
```

And read:

```java
if (state.stopRequested) {
    // Stop request observed.
}
```

`volatile` ensures field accesses carry JMM memory effects:

- A **volatile write** has a publishing (*release-like*) effect with respect to operations preceding it.
- A **volatile read** has an acquiring (*acquire-like*) effect with respect to operations following it.
- Volatile reads/writes participate in synchronization-order rules; they are not treated as ordinary variable accesses.
- Individual reads/writes of volatile variables, including `long` and `double`, are atomic per JMM guarantees for that single access.

This does **not** make every expression using a volatile field atomic, nor does it guarantee that a running thread will be scheduled immediately by the OS to see the change.

### 4.1. Safe publication with a volatile flag

Example:

```java
final class MessageSlot {
    private String text;
    private volatile boolean ready;

    void publish(String value) {
        text = value;
        ready = true;
    }

    String awaitMessage() {
        while (!ready) {
            Thread.onSpinWait();
        }
        return text;
    }
}
```

Assuming **there is only one publisher**, `text` is not rewritten after publishing, and the consumer reads the flag as above:

1. Publisher assigns `text = value`.
2. Publisher writes `ready = true` with a volatile write.
3. Consumer reads `ready == true` via a volatile read.
4. By transitive happens-before, the consumer can rely on the `text` value written **before** the flag was published.

`text` itself does not need to be volatile in this **one-time publication** pattern. However, if multiple threads continue modifying `text` independently afterward, the `ready` flag is no longer enough to protect the new updates.

**Important:** `while (!ready) Thread.onSpinWait()` is *busy waiting*, which can burn CPU and has no wait bound. The example only illustrates memory relationships. For ordinary event waiting, prefer `CountDownLatch`, `BlockingQueue`, `Future`, `Condition`, or an appropriate wait mechanism; do not spin by default.

### 4.2. Volatile is not a solution for all mutable state

Declaring:

```java
volatile java.util.List<String> names = new java.util.ArrayList<>();
```

only gives volatile semantics to **the `names` reference**. It does not automatically make internal `ArrayList` operations (such as `add` or `remove`) safe when multiple threads mutate it concurrently.

Similarly:

```java
volatile int[] counts = new int[10];
```

does not turn `counts[0]++` into an atomic operation. The `volatile` keyword applies to **the reference field**, not automatically to individual array elements.

## 5. Why does volatileCounter++ still lose updates?

Consider:

```java
class Counter {
    volatile int value;

    void increment() {
        value++;
    }
}
```

The expression `value++` comprises these logical steps:

1. Read `value`.
2. Compute `old + 1`.
3. Write the result back to `value`.

Even when each read/write has volatile semantics, **the three-step sequence is not an atomic transaction**.

Example interleaving:

| Time | Thread A | Thread B | value |
|---|---|---|---|
| Initially | | | 0 |
| 1 | Reads 0 | | 0 |
| 2 | | Reads 0 | 0 |
| 3 | Computes 1, writes 1 | | 1 |
| 4 | | Computes 1, writes 1 | 1 |

There were **two** calls to `increment()`, yet the result only increased by **one**: this is a *lost update*. `volatile` does not prevent two threads from reading the same stale value.

The following operations are also read-modify-write and are not made atomic by `volatile`:

```java
counter += 10;
counter--;
counter = Math.max(counter, newValue);
```

When an atomic update is required, choose an atomic API or an appropriate lock.

## 6. AtomicInteger and AtomicLong: safely updated counters

`java.util.concurrent.atomic.AtomicInteger` provides atomic operations on an `int` value:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger(0);

counter.incrementAndGet(); // Increment and return new value.
counter.getAndIncrement(); // Return old value, then increment.
counter.addAndGet(5);      // Add 5, return new value.

System.out.println(counter.get()); // 7
```

Trace:

- Initialized to 0.
- `incrementAndGet()` returns 1, current value is 1.
- `getAndIncrement()` returns 1, current value is 2.
- `addAndGet(5)` returns 7, current value is 7.

### 6.1. Key methods

| Method | Behavior |
|---|---|
| `get()` | Reads the value with volatile memory effects per API |
| `set(value)` | Writes the value with volatile memory effects per API |
| `incrementAndGet()` | Atomically updates `+1`, returns new value |
| `getAndIncrement()` | Atomically updates `+1`, returns old value |
| `addAndGet(delta)` | Atomically adds, returns new value |
| `getAndAdd(delta)` | Atomically adds, returns old value |
| `compareAndSet(expect, update)` | Attempts update if current value equals `expect`, returns boolean |
| `compareAndExchange(expect, update)` | Returns the observed witness value at update position, swaps if matching expected |
| `updateAndGet(operator)` | Updates using a function and returns new value |
| `accumulateAndGet(x, operator)` | Combines current value with `x`, returns new result |

`AtomicLong` offers the corresponding operations on `long`. `AtomicBoolean` is commonly used for toggle states and boolean `compareAndSet`.

### 6.2. AtomicInteger does not automatically check for overflow

`incrementAndGet()` and `addAndGet()` perform arithmetic with `int` semantics, where integer overflow wraps around. If business logic **forbids overflow**, place a validation policy inside the atomic update:

```java
AtomicInteger count = new AtomicInteger(0);

int updated = count.updateAndGet(
        old -> Math.addExact(old, 1)
);
```

If already at `Integer.MAX_VALUE`, `Math.addExact` throws `ArithmeticException` instead of producing a wrapped result. The updater function must have no unsafe side effects because it may be re-evaluated if CAS fails.

## 7. Complete example: volatile and AtomicInteger under contention

Create the file `AtomicCounterDemo.java`:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

public class AtomicCounterDemo {

    private static final int THREADS = 8;
    private static final int INCREMENTS_PER_THREAD = 20_000;

    private static final class Counters {
        volatile int volatileCount = 0;
        final AtomicInteger atomicCount = new AtomicInteger();
        final LongAdder adder = new LongAdder();
    }

    public static void main(String[] args) throws InterruptedException {
        Counters counters = new Counters();
        CountDownLatch start = new CountDownLatch(1);
        Thread[] workers = new Thread[THREADS];

        for (int i = 0; i < THREADS; i++) {
            workers[i] = new Thread(() -> {
                try {
                    start.await();
                } catch (InterruptedException exception) {
                    Thread.currentThread().interrupt();
                    return;
                }

                for (int n = 0; n < INCREMENTS_PER_THREAD; n++) {
                    counters.volatileCount++;
                    counters.atomicCount.incrementAndGet();
                    counters.adder.increment();
                }
            });

            workers[i].start();
        }

        start.countDown();

        for (Thread worker : workers) {
            worker.join();
        }

        int expected = THREADS * INCREMENTS_PER_THREAD;

        System.out.println("Expected: " + expected);
        System.out.println("Volatile ++: " + counters.volatileCount);
        System.out.println("AtomicInteger: " + counters.atomicCount.get());
        System.out.println("LongAdder: " + counters.adder.sum());
    }
}
```

Compile and run:

```bash
javac AtomicCounterDemo.java
java AtomicCounterDemo
```

Two values are guaranteed once **all workers have completed their loops and terminated normally**:

```text
Expected: 160000
AtomicInteger: 160000
LongAdder: 160000
```

The `Volatile ++` value **has no fixed outcome**: it can be lower than 160000 due to lost updates, or occasionally even equal 160000 on a given run. If one run happens to yield the expected value, that **does not prove** `volatileCount++` is safe.

`CountDownLatch` only helps workers start closer together; it does not make `volatileCount++` atomic. `Thread.join()` lets `main` wait for all workers to finish and observe the results after completion.

### 7.1. Limits of concurrency testing

Do not conclude an algorithm is correct simply from running an example 100 times without failure. Thread scheduling varies across machines, JVMs, and system loads. To verify JMM guarantees, combine contract-based reasoning, code review, and appropriate stress testing.

## 8. How does Compare-and-Set (CAS) work?

**CAS** compares the current value against an expected value and updates it to a new value **if the condition matches**, as a single atomic operation.

```java
AtomicInteger state = new AtomicInteger(10);

boolean first = state.compareAndSet(10, 20);  // true
boolean second = state.compareAndSet(10, 30); // false

System.out.println(first);      // true
System.out.println(second);     // false
System.out.println(state.get()); // 20
```

The first succeeds because the current value is 10; the second fails because the value is already 20.

### 8.1. CAS loop for conditional read-modify-write

Example of incrementing only if below a limit:

```java
static boolean tryIncrement(
        AtomicInteger counter,
        int max
) {
    while (true) {
        int current = counter.get();

        if (current >= max) {
            return false;
        }

        if (counter.compareAndSet(current, current + 1)) {
            return true;
        }
    }
}
```

The function has three steps inside its loop:

1. Take a snapshot `current`.
2. Check the condition `current < max`.
3. Write `current + 1` only if no other thread has changed the observed value.

If CAS fails, the method re-reads and re-checks the condition from the beginning. It must **not** compute once and then `set` over another thread's newer value.

The example assumes `max` is within bounds so `current + 1` does not overflow; in strict implementations, use `Math.addExact` or validate input bounds.

### 8.2. compareAndExchange vs. compareAndSet

- `compareAndSet` returns `true` if the update succeeded.
- `compareAndExchange` returns **the observed value** at the comparison location; it updates only when matching `expected`.

Do not mistake the return value of `compareAndExchange` for "the new value." Choose the API matching what the algorithm actually needs.

### 8.3. A failed CAS is not necessarily a business error

When multiple threads contend, a failed CAS may simply mean **another thread updated first**. This is a signal to retry or return "not applied" per contract, not always an exception to log.

## 9. AtomicReference<T>: updating a reference

`AtomicReference<T>` provides atomic operations on a **reference** to an object of type `T`:

```java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<String> status =
        new AtomicReference<>("NEW");

boolean claimed = status.compareAndSet("NEW", "PROCESSING");

System.out.println(claimed);    // true
System.out.println(status.get()); // PROCESSING
```

For object references, `compareAndSet(expected, update)` compares **reference identity**, not `equals`. The example above uses interned String literals for illustration, whereas business code should use an enum for finite states or keep the exact reference snapshot read rather than relying on `equals` equality.

### 9.1. AtomicReference does not make the referenced object immutable

```java
AtomicReference<java.util.List<String>> reference =
        new AtomicReference<>(new java.util.ArrayList<>());
```

Calling `reference.set(newList)` updates **the reference** atomically. However, the following operation is not protected automatically:

```java
reference.get().add("data");
```

If multiple threads concurrently mutate the referenced `ArrayList`, they can still corrupt data. An atomic reference does not automatically make fields or mutable collections inside the referenced object thread-safe.

To manage multi-field state, a common pattern is **an immutable object + CAS replacing the entire reference**.

## 10. Multi-field state with an immutable record and CAS

Suppose an account has:

- `revision`: change version number.
- `balanceVnd`: balance in Vietnamese dong.

If stored as two independent atomic fields, a client might observe the new `revision` alongside the old `balanceVnd` (or vice versa). When two values must stay **mutually consistent**, store them in an immutable snapshot and update the entire snapshot with one CAS.

### 10.1. Complete example: LedgerCASDemo.java

```java
import java.util.concurrent.atomic.AtomicReference;

public class LedgerCASDemo {

    record Balance(long revision, long balanceVnd) {
        Balance {
            if (revision < 0 || balanceVnd < 0) {
                throw new IllegalArgumentException("Negative state");
            }
        }
    }

    static final class Ledger {
        private final AtomicReference<Balance> state =
                new AtomicReference<>(new Balance(0L, 0L));

        void deposit(long amountVnd) {
            if (amountVnd < 0) {
                throw new IllegalArgumentException("Negative deposit");
            }

            while (true) {
                Balance current = state.get();

                Balance next = new Balance(
                        Math.incrementExact(current.revision()),
                        Math.addExact(current.balanceVnd(), amountVnd)
                );

                if (state.compareAndSet(current, next)) {
                    return;
                }
            }
        }

        Balance snapshot() {
            return state.get();
        }
    }

    public static void main(String[] args)
            throws InterruptedException {

        Ledger ledger = new Ledger();

        Thread first = new Thread(() -> {
            for (int i = 0; i < 10_000; i++) {
                ledger.deposit(10L);
            }
        });

        Thread second = new Thread(() -> {
            for (int i = 0; i < 10_000; i++) {
                ledger.deposit(10L);
            }
        });

        first.start();
        second.start();

        first.join();
        second.join();

        Balance finalState = ledger.snapshot();

        System.out.println("Revision: " + finalState.revision());
        System.out.println("Balance: " + finalState.balanceVnd());
    }
}
```

Compile and run:

```bash
javac LedgerCASDemo.java
java LedgerCASDemo
```

Output when all threads complete normally:

```text
Revision: 20000
Balance: 200000
```

### 10.2. Why does this example have no lost updates?

Each thread:

1. Reads a current `Balance` object.
2. Computes a new `Balance` record.
3. Attempts CAS to replace **the entire snapshot**.
4. If another thread replaced the snapshot first, CAS fails and the thread recomputes from the new value.

Both numbers are always read from **the same immutable record**. When CAS succeeds, the `(revision, balanceVnd)` pair becomes the new state in a single atomic reference swap.

### 10.3. Notes on records and immutability

A record containing primitive `long` fields as above has an immutable structure well-suited for snapshots. However, if a record holds a mutable `List`, the record **does not automatically guarantee deep immutability**:

```java
record State(java.util.List<String> items) {}
```

If the inner object can be mutated through an alias, using `AtomicReference<State>` cannot save data immutability. When needed, use defensive copies and appropriate unmodifiable collection types.

## 11. Updater functions for AtomicInteger/AtomicReference should be pure if possible

Methods such as:

- `AtomicInteger.updateAndGet(IntUnaryOperator)`,
- `AtomicInteger.getAndUpdate(IntUnaryOperator)`,
- `AtomicReference.updateAndGet(UnaryOperator<T>)`,
- `AtomicReference.getAndUpdate(UnaryOperator<T>)`

may need to re-apply the updater function when CAS fails under contention. Therefore, **do not place side effects that must execute exactly once** inside the updater function.

### 11.1. Error-prone example

```java
AtomicInteger counter = new AtomicInteger();

counter.updateAndGet(current -> {
    // DO NOT send emails, deduct money, or write audit logs here:
    // the function may be invoked multiple times.
    System.out.println("Calculating next value");
    return current + 1;
});
```

`println` may execute multiple times for a single `updateAndGet` call under contention. Likewise, an I/O call or external counter increment with side effects could repeat without corresponding one-to-one with a committed update.

### 11.2. Preferred way to write it

```java
int newValue = counter.updateAndGet(
        current -> Math.addExact(current, 1)
);

// Only perform the action after the update commits.
System.out.println("Committed value: " + newValue);
```

This code avoids side effects inside the retry function. Still, after CAS succeeds, another thread **may update again** before you log. Thus, the log only describes the value returned by that call, not necessarily the live value at the instant of logging.

If a business operation requires a synchronized transaction with a database or external API, an in-memory CAS **does not automatically provide exactly-once guarantees** for the external system.

## 12. AtomicBoolean and stop flags: distinguish from interruption

An application-owned stop flag can use `volatile boolean` or `AtomicBoolean`:

```java
import java.util.concurrent.atomic.AtomicBoolean;

AtomicBoolean running = new AtomicBoolean(true);

running.set(false); // Request stop.
```

If **only one thread writes the flag** and other threads read it, `volatile` is usually sufficient. If a conditional one-time state transition is required (e.g., only one thread may initiate shutdown), `AtomicBoolean.compareAndSet` is useful:

```java
AtomicBoolean closing = new AtomicBoolean(false);

if (closing.compareAndSet(false, true)) {
    System.out.println("This thread takes responsibility for closing");
}
```

Only one thread can succeed in transitioning the state from `false` to `true` in a one-way transition.

### 12.1. Volatile does not wake up a blocking operation

If a worker is blocked in `BlockingQueue.take()`, `Thread.sleep()`, or blocking I/O, another thread setting `stopRequested = true` **does not automatically wake the worker up**.

In many designs, interrupting the thread via `interrupt()` or using the executor/queue's shutdown mechanism is a better choice. When catching `InterruptedException` and unable to rethrow it, code should typically restore the interruption flag:

```java
try {
    Thread.sleep(1_000L);
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
    return;
}
```

Interruption is a **cooperative signal**, not a mechanism to forcibly stop arbitrary code. Check the contract of any operation that may block.

### 12.2. Virtual threads do not change volatile/atomic rules

In current Java, **virtual threads** and platform threads are both subject to the same JMM rules. Virtual threads do not make `counter++` safe or turn ordinary fields into volatile ones. Differences in scheduling and thread overhead do not replace synchronization of shared state.

## 13. LongAdder: high-contention counters

`LongAdder` is designed to optimize accumulation when many threads update the same counter concurrently:

```java
import java.util.concurrent.atomic.LongAdder;

LongAdder requests = new LongAdder();

requests.increment();
requests.add(5L);

System.out.println(requests.sum()); // 6
```

### 13.1. How does LongAdder differ from AtomicLong?

| Requirement | `AtomicLong` | `LongAdder` |
|---|---|---|
| Atomic cumulative updates on one value | Yes | `add`/`increment` designed for contended accumulation |
| Reading a value consistent with updates (atomic snapshot) | `get()` yields an atomic value per contract | `sum()` is **not** an atomic snapshot during concurrent updates |
| CAS against current value | Has `compareAndSet` | Provides no CAS over the sum |
| High-frequency metrics counters | Usable | Often worth considering |
| Constraints tied to a value or conditional update | Better fit | Not suitable |

`LongAdder.sum()` sums internal cells. If updates are still happening while `sum()` executes, the result **may not reflect an atomic snapshot of all updates**. Once updating threads have completed and no more writes occur, `sum()` reflects the total recorded updates.

### 13.2. sumThenReset is not a transaction across all writers

`sumThenReset()` reads the sum and resets the internal components, yet this call should not be treated as an atomic "snapshot-and-reset" across concurrent ongoing updates. If exact period-boundary accounting is required, use a different design.

### 13.3. DoubleAdder

`DoubleAdder` supports `double` accumulation in a similar manner, though floating-point addition has different arithmetic and evaluation-order properties than integers. For metrics involving financial precision, do not pick `DoubleAdder` by default to represent money.

## 14. VarHandle: controlling memory access modes

`java.lang.invoke.VarHandle` is a standard API for accessing variables and array elements with different memory modes. It is useful when building low-level concurrency libraries where a simple `AtomicInteger` or `volatile` cannot express the exact requirements.

Current access modes include:

| Mode | Examples | General Meaning |
|---|---|---|
| Plain | `get` / `set` | Plain access, adding no volatile synchronization guarantees |
| Opaque | `getOpaque` / `setOpaque` | Limited coherence without full acquire/release ordering |
| Acquire | `getAcquire` | Read with acquire effect |
| Release | `setRelease` | Write with release effect |
| Volatile | `getVolatile` / `setVolatile` | Volatile access semantics |
| Atomic update | `compareAndSet`, `getAndAdd` when supported by variable type | Atomic operations with corresponding access modes |

Do not arbitrarily replace `getVolatile` with `getOpaque` or `getAcquire` just because it is "lighter": the modes carry **different guarantee levels**, so the algorithm must be proven against the JMM and `VarHandle` documentation.

### 14.1. Example of getAcquire/setRelease

Create the file `VarHandlePublicationDemo.java`:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class VarHandlePublicationDemo {

    private static final VarHandle READY;

    static {
        try {
            READY = MethodHandles.lookup().findVarHandle(
                    VarHandlePublicationDemo.class,
                    "ready",
                    boolean.class
            );
        } catch (ReflectiveOperationException exception) {
            throw new ExceptionInInitializerError(exception);
        }
    }

    private String message;
    private boolean ready;

    void publish(String value) {
        message = value;
        READY.setRelease(this, true);
    }

    String await() {
        while (!(boolean) READY.getAcquire(this)) {
            Thread.onSpinWait();
        }
        return message;
    }

    public static void main(String[] args)
            throws InterruptedException {

        VarHandlePublicationDemo slot =
                new VarHandlePublicationDemo();

        Thread reader = new Thread(() ->
                System.out.println(slot.await()));

        reader.start();
        slot.publish("Published data");
        reader.join();
    }
}
```

Output:

```text
Published data
```

The example uses a single writer publishing exactly once. `setRelease` and `getAcquire` establish the appropriate release/acquire relationship when the consumer observes the flag written by the publisher, allowing the consumer to read `message` set prior to the flag.

This is a low-level illustration; **busy-waiting is not recommended in regular applications**. For one-time synchronization events, `CountDownLatch` is usually easier to use and has a clearer contract.

### 14.2. When to use Atomic* instead of VarHandle?

If you only need counter increments, reference CAS, boolean flags, or simple atomic operations, `AtomicInteger`, `AtomicLong`, `AtomicBoolean`, or `AtomicReference` usually provide more readable and intent-safe APIs.

`VarHandle` shines when designing specialized frameworks/concurrent data structures, but demands stricter review of access modes, memory ordering, and variable-type compatibility.

## 15. The ABA problem: returning to A does not mean unchanged

Standard CAS only compares **the value or reference at the time of checking** against the current expectation.

Imagine:

1. Thread A reads state `A`.
2. Thread B changes `A -> B`.
3. Thread B changes `B -> A` again.
4. Thread A executes CAS, sees `A`, and assumes the state "never changed."

If the algorithm needs to detect **any intermediate change** since the old snapshot, CAS on the current value alone is insufficient. That is the **ABA problem**.

### 15.1. Example with AtomicStampedReference

`AtomicStampedReference<T>` stores a pair of **reference and version stamp**, allowing CAS on both.

Create `ABADemo.java`:

```java
import java.util.concurrent.atomic.AtomicStampedReference;

public class ABADemo {

    enum State {
        A, B, C
    }

    public static void main(String[] args) {
        AtomicStampedReference<State> ref =
                new AtomicStampedReference<>(State.A, 0);

        int[] observedStamp = new int[1];

        State observed = ref.get(observedStamp);
        int oldStamp = observedStamp[0];

        // Illustrate an interleaved schedule:
        // Another thread changes A -> B -> A, incrementing the stamp each time.
        boolean first = ref.compareAndSet(State.A, State.B, 0, 1);
        boolean second = ref.compareAndSet(State.B, State.A, 1, 2);

        // Operation using stale snapshot: A with stamp 0.
        boolean stale = ref.compareAndSet(
                observed,
                State.C,
                oldStamp,
                oldStamp + 1
        );

        System.out.println("A to B: " + first);
        System.out.println("B to A: " + second);
        System.out.println("Stale CAS: " + stale);
        System.out.println("Current stamp: " + ref.getStamp());
    }
}
```

Output:

```text
A to B: true
B to A: true
Stale CAS: false
Current stamp: 2
```

Even though the current state is `A` again, the stamp is no longer 0, so the CAS using the stale snapshot fails.

### 15.2. ABA is not an issue in every application

If business logic cares only about **the current value**, `A->B->A` may be completely valid. ABA matters when an algorithm relies on the assumption "if the value looks the same, the structure was not modified," common in certain lock-free data structures.

Stamps can overflow after very many increments; stamp-based solutions must match the scale, lifecycle, and guarantees required. Do not apply `AtomicStampedReference` to every boolean or counter simply because it carries version metadata.

## 16. How do lock-free, wait-free, and blocking differ?

The term "*lock-free*" is easily overused.

| Term | Practical Meaning |
|---|---|
| **Blocking** | A thread may have to wait on a lock/monitor or condition to proceed |
| **Lock-free** | An algorithm with a global progress guarantee: if threads keep executing, the system as a whole makes progress, even if an individual thread may repeatedly fail |
| **Wait-free** | Every operation by a thread completes in an appropriately bounded finite number of steps, independent of other threads' progress |
| **Obstruction-free** | An operation can complete if executed in isolation long enough without interference from other threads |

A CAS loop can fail repeatedly for **one thread** under contention. Thus **lock-free does not mean never having to wait**, nor does it automatically guarantee fairness or per-thread latency.

### 16.1. Using CAS does not mean every algorithm is lock-free

To claim a data structure is lock-free, you must reason about **the entire algorithm**: execution paths, memory management, retries, wait conditions, and dependencies on other components.

For instance, wrapping `synchronized` around a `compareAndSet` call does not make the overall method lock-free. Similarly, a CAS loop waiting on a flag updated only by a thread holding a lock requires re-evaluating its progress guarantee.

### 16.2. Do not use spin loops for every waiting need

`Thread.onSpinWait()` is only a *hint* to the runtime/processor when an application actively spins. It does not deterministically yield control, does not sleep, and does not guarantee progress.

When a thread must wait milliseconds, seconds, or on I/O, proper blocking/parking mechanisms usually save far more CPU than spinning. Current virtual threads reduce thread overhead in many blocking models, though they do not alter JMM rules.

## 17. Atomic operations and linearizability

Certain atomic APIs provide behavior that can be viewed as taking effect at **a single logical point** during the call's execution (*linearization point*). This forms the basis for reasoning about the observed order of operations on the same atomic variable.

Example:

```java
AtomicInteger counter = new AtomicInteger();

int a = counter.incrementAndGet();
int b = counter.incrementAndGet();
```

With two threads, which one gets 1 or 2 depends on scheduling, yet two successful increments on the same atomic variable never lose an update.

**Do not overgeneralize**: two separate atomic variables do not automatically form **one transaction**.

```java
AtomicInteger width = new AtomicInteger(10);
AtomicInteger height = new AtomicInteger(20);

width.set(30);
height.set(40);
```

Another reader can observe `(30, 20)` between the two updates, even though each individual `set` has atomic semantics.

If a pair of values must be updated consistently, consider **an immutable snapshot + AtomicReference CAS** (section 10) or `synchronized`/`Lock` matching the business invariant.

## 18. When to choose volatile, atomics, locks, or concurrent collections?

| Problem | Typically Suitable Choice | Reason |
|---|---|---|
| One thread publishes a flag, others observe | `volatile boolean` | Visibility/ordering for one simple state |
| Multiple threads race to flip a flag once | `AtomicBoolean.compareAndSet` | Conditional, atomic state transition |
| Counter needing exact update results | `AtomicInteger` / `AtomicLong` | Atomic increment/CAS |
| High-frequency metrics counter | `LongAdder` | Contention-optimized, accepts non-atomic `sum` snapshots |
| Multiple fields sharing a simultaneous invariant | `AtomicReference<ImmutableState>` or a lock | Replaces entire state in one step |
| Multi-step operations needing rollback/complex conditions | `synchronized` or `Lock` | Explicit critical section |
| Multi-threaded shared map | `ConcurrentHashMap` | Provides concurrent operations/contracts per key |
| Work queue between producers/consumers | `BlockingQueue` or suitable concurrent queue | Expresses communication and waiting |
| Low-level data structure with specialized memory ordering | `VarHandle` | Needs access-mode control and strict review |

**Prefer the highest-level abstraction that accurately expresses the contract.** Do not hand-roll a CAS queue merely to avoid `synchronized` when the JDK already provides a suitable concurrent structure.

## 19. Why are locks sometimes more appropriate than CAS?

CAS works well when state can be represented as a single value or immutable snapshot. However, when a transaction needs to:

- Update multiple separate objects.
- Control external resources (files, databases, HTTP).
- Perform multi-step calculations that may throw errors requiring rollback.
- Enforce complex invariants across multiple mutable structures.
- Apply explicit waiting conditions instead of spinning/retrying continuously.

...then a critical section or transactional design can be **easier to prove correct and maintain**.

Example of a short critical section:

```java
final class TwoBalances {
    private long first = 100;
    private long second = 200;

    synchronized void transfer(long amount) {
        if (amount < 0 || amount > first) {
            throw new IllegalArgumentException("Invalid amount");
        }

        long nextFirst = Math.subtractExact(first, amount);
        long nextSecond = Math.addExact(second, amount);

        first = nextFirst;
        second = nextSecond;
    }

    synchronized long total() {
        return Math.addExact(first, second);
    }
}
```

With all accesses to these fields protected by **the same monitor**, both values update consistently. This shows that "using a lock" is not an anti-pattern; what matters is proper lock scope and clear contracts.

In practice, avoid holding locks during network calls or uncontrolled slow work, and pay attention to lock ordering to reduce deadlock risk.

## 20. Contention, retries, and performance limits

**Contention** happens when multiple threads compete over the same state region. With CAS:

1. Multiple threads read the same snapshot.
2. One thread succeeds in updating.
3. Other threads try to update with the stale snapshot, and their CAS fails.
4. Those threads must re-read and recompute.

Under high contention, excessive retry loops can degrade throughput. Atomics are not automatically faster than locks in every scenario.

### 20.1. False sharing

Two independent variables may sit close together on the same cache line, causing cores to repeatedly invalidate each other's cached data even though threads are not modifying the same logical variable. This phenomenon is called **false sharing**.

Do not use internal JVM options or unsupported non-public annotations as a default optimization. First measure the workload and choose appropriate data structures/partitioning.

### 20.2. When LongAdder can be better

For statistical counters:

```java
LongAdder processed = new LongAdder();

processed.increment();
```

Multiple threads can reduce contention on a single hotspot thanks to how `LongAdder` distributes accumulation. However, if you need CAS to cap concurrent in-flight requests at 100, `AtomicInteger` or a semaphore is more suitable because `LongAdder.sum()` does not produce an atomic snapshot sufficient for admission control.

### 20.3. Do not benchmark with a single run

Results depend on core count, thread count, JIT compilation, garbage collection, contention distribution, and warm-up time. When performance matters, use a properly designed benchmark harness such as JMH and measure representative workloads.

## 21. Testing concurrent code

### 21.1. Check invariants, not just logs

In `AtomicCounterDemo`, what matters is the invariant after all threads finish:

```java
int expected = THREADS * INCREMENTS_PER_THREAD;

if (counters.atomicCount.get() != expected) {
    throw new AssertionError("Atomic counter lost updates");
}
```

By contrast, `volatileCount == expected` on a single run proves nothing about safety.

### 21.2. CountDownLatch instead of sleep for test coordination

`CountDownLatch` lets workers wait at a shared starting gate. It does not force every possible interleaving, yet it is far better than placing `Thread.sleep` hoping a race will surface.

### 21.3. Test failure modes and contention

A test suite can include:

- Multiple workers updating the same atomic counter.
- `CAS` failures under competing updates.
- Boundary/overflow checks during addition.
- Immutable state updated by multiple threads with invariant assertions.
- Behavior when threads are interrupted while waiting.
- ABA scenarios if the algorithm requires detecting intermediate changes.
- Throughput/latency evaluation under low and high contention.

### 21.4. Stress tests do not replace JMM reasoning

Even running millions of times without seeing a data race does not prove a program is correct across all JVMs/hardware. For subtle lock-free structures, use specialized tools for valid memory outcomes (such as JCStress), verify JMM rules, and review the algorithm thoroughly.

This article provides only fundamentals and examples; it does not perform the specialized Content QA/refactoring passes of other content-pipeline stages.

## 22. Common mistakes to avoid

| Misconception or Bug | Problem | Fix |
|---|---|---|
| "`volatile int count; count++;` is safe" | `++` is read-modify-write, can lose updates | `AtomicInteger.incrementAndGet()` or a lock |
| "`volatile List<T>` makes the List thread-safe" | Only the reference is volatile | Concurrent collection, lock, or immutable state |
| "Two atomic variables form a transaction" | Readers can still see intermediate pairs | `AtomicReference` of a snapshot or a lock |
| "Using `sleep()` to publish data" | Sleep creates no required HB edge | Volatile/lock/latch/queue per contract |
| "Using `ready()` or infinite busy-wait everywhere" | Burns CPU or hangs without timeout | Blocking primitives/cancellation |
| "Sending email/logging inside `updateAndGet`" | Function may re-run after failed CAS | Keep function pure; side effects after commit |
| "`AtomicReference<List>` protects every `add`" | Mutable List contents still race | Immutable copy or concurrent collection |
| "Comparing `AtomicReference.compareAndSet` by `equals`" | CAS compares reference identity | Use true reference snapshots or suitable state types |
| "`LongAdder.sum()` is an atomic snapshot during writes" | May miss or skew concurrent updates | `AtomicLong` or snapshot mechanism |
| "`LongAdder.sumThenReset()` is an atomic cut-off across writers" | Does not provide a global reset transaction during updates | Coordinate writers or use another design |
| "Labeling every CAS loop wait-free" | Retries can be unbounded | Analyze progress guarantee of the full algorithm |
| "`Thread.onSpinWait()` means the thread sleeps" | Just a hint, does not guarantee yielding CPU | Use proper waiting mechanisms |
| "Successful CAS means no intermediate changes occurred" | ABA can occur | Use stamps/versions when the contract needs it |
| "`AtomicInteger` reports integer overflow automatically" | Arithmetic can wrap around | `Math.addExact` inside updates |
| "Picking VarHandle opaque/acquire by intuition" | Each mode has different memory guarantees | Default to atomics/volatile; review JMM before optimizing |
| "Virtual threads eliminate data races automatically" | Same shared-data synchronization rules apply | Design thread safety as usual |
| "One passing test run is enough" | Races may not reproduce every time | Invariants, stress tests, JCStress, formal reasoning |

## 23. Practice exercises

### Exercise 1. Distinguishing visibility and atomicity

Write a class with `volatile int count` and 4 threads, each incrementing 10,000 times. Print the result after `join` and explain why increments can fail even though every read and write is volatile.

### Exercise 2. Safe publication with volatile

Write a publisher that assigns `message` and then sets `volatile boolean ready = true`. Write a consumer that waits for the flag and reads `message`. Identify the main happens-before edges, then replace the busy loop with `CountDownLatch` to avoid continuous CPU usage.

### Exercise 3. Bounded AtomicInteger

Create a counter capped at 100. Write `tryIncrement()` using a CAS loop and guarantee it never exceeds 100 when called concurrently by 10 threads. Assert the invariant and explain why you must not write `if (counter.get() < 100) counter.incrementAndGet()`.

### Exercise 4. AtomicReference with an immutable record

Design a record `Inventory(int version, int available)`, updated via `AtomicReference` so stock can never be deducted below zero. Use CAS so the entire snapshot is replaced atomically. Test multiple threads placing orders concurrently.

### Exercise 5. Side effects in updateAndGet

Write an `AtomicInteger.updateAndGet` call whose lambda increments an external counter. Explain why the side-effect count does not necessarily equal the number of successful CAS commits, and rewrite it safely.

### Exercise 6. LongAdder or AtomicLong?

Choose the appropriate type for two scenarios: a page-view counter for a dashboard with very heavy updates, and a counter capping maximum concurrent running jobs at 500. State the limitation of `sum` during concurrent updates.

### Exercise 7. ABA

Use an `A, B, C` enum and `AtomicStampedReference` to illustrate the `A -> B -> A` schedule, then attempt CAS with the stale stamp. Explain when stamps are needed and when they add unnecessary complexity.

### Exercise 8. VarHandle

Create a class using `VarHandle` for `ready` and `payload`. Write a publisher assigning `payload` first and calling `setRelease` on `ready` afterward; have the consumer use `getAcquire`. Compare this with `volatile` and describe the risk of reading the flag in plain mode without other synchronization.

### Exercise 9. Analyzing a lock-free algorithm

Given a CAS loop updating a counter, identify why retries can happen multiple times. Find the condition for arguing system-wide progress and explain why it cannot automatically be called *wait-free*.

### Exercise 10. Design choices

You are building a payment processor with multiple fields: status, amount, transaction ID, confirmation timestamp. Should you make every field separately atomic? Propose an appropriate immutable snapshot/CAS, lock, or database transaction approach; explain the boundary between in-RAM guarantees and external system guarantees.

## 24. Summary

**`volatile`** is a tool for visibility and ordering. When one thread publishes data before a volatile write and another observes the matching volatile read, the JMM provides the required happens-before relationship. However, `volatile` does not turn `counter++` or multi-operation sequences into atomic updates.

**`AtomicInteger`, `AtomicLong`, `AtomicBoolean`, and `AtomicReference`** provide atomic reads, writes, and updates per their contracts. CAS enables conditional updates and retries under contention. For multi-field state, swap an immutable snapshot with `AtomicReference` or use a lock when consistency demands it.

**`LongAdder`** fits high-contention statistical counters, though `sum()` is not an atomic snapshot during ongoing updates. **`VarHandle`** exposes low-level access modes; use it only when you thoroughly understand its memory guarantees. **ABA** reminds us that a value returning to what it was before does not mean it was never changed.

Lock-free programming is not automatically faster, easier to maintain, or guaranteed to finish each thread in bounded time. In Java 27, **choose primitives that match your invariants and progress goals**, prefer concurrent structures already provided by the JDK, and test and reason from the Java Memory Model rather than hoping races will not occur.

## References

- [Java Language Specification, Java SE 27 — Section 17.4: Memory Model](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html#jls-17.4)
- [Java SE 27 API — java.util.concurrent.atomic package](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/package-summary.html)
- [Java SE 27 API — AtomicInteger](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)
- [Java SE 27 API — AtomicReference](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html)
- [Java SE 27 API — AtomicBoolean](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicBoolean.html)
- [Java SE 27 API — LongAdder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html)
- [Java SE 27 API — AtomicStampedReference](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicStampedReference.html)
- [Java SE 27 API — VarHandle](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html)
- [Java SE 27 API — CountDownLatch](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Java SE 27 API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
