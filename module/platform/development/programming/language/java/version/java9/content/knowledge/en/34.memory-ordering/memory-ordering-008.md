# Distinguishing Memory Fences from Algorithm Atomicity

In multithreaded programming, two issues are frequently confused: **the observable ordering of memory operations** and **the atomicity of an update**. A memory fence controls which reads and writes are permitted to be observed before or after a boundary. An atomic operation guarantees that an update to a variable occurs as an indivisible unit that cannot be interleaved by competing updates.

A memory fence does not lock threads, does not hold exclusive ownership of a variable, and does not turn a read–compute–write sequence into an atomic operation. To protect an algorithm, you must identify the invariants to preserve and use an appropriate primitive: CAS, atomic read-modify-write, locks, `synchronized`, or a properly designed concurrent data structure.

## 1. Three Concepts to Keep Separate

### Ordering – Memory Ordering

Ordering describes constraints on how read and write operations can be observed across threads. The compiler and CPU may optimize or reorder operations if the outcome still conforms to the Java Memory Model. Therefore, line order in source code is not always sufficient to deduce the order observed by another thread.

Fences and access modes such as acquire/release establish ordering constraints.

### Visibility – Data Visibility

Visibility describes when one thread can observe values written by another thread. A correct synchronization protocol requires an appropriate signaling mechanism or synchronization edge, such as volatile accesses, lock/unlock, or release/acquire on the same coordinating variable.

Merely calling a fence does not create a message, does not guarantee another thread will read an arbitrary flag, and does not replace a data-transfer protocol.

### Atomicity – Indivisibility

Atomicity guarantees that an operation is observed as a single unit. For example, `VarHandle.compareAndSet` or `getAndAdd` performs an atomic read-modify-write on a supported variable.

The atomicity of one operation does not automatically protect an entire algorithm spanning multiple operations or multiple variables. You must clearly define the boundaries that the application requires to remain uninterrupted.

## 2. What Do Memory Fences Do?

Java 9 added static fence methods on `VarHandle`. They impose constraints on the order in which reads and writes on either side of the fence may be observed.

| Fence | Constraint |
|---|---|
| `fullFence()` | Loads and stores before the fence cannot reorder across loads and stores after the fence |
| `acquireFence()` | Loads before the fence cannot reorder across loads and stores after the fence |
| `releaseFence()` | Loads and stores before the fence cannot reorder across stores after the fence |
| `loadLoadFence()` | Loads before the fence cannot reorder across loads after the fence |
| `storeStoreFence()` | Stores before the fence cannot reorder across stores after the fence |

You can think of a fence as an ordering boundary in the execution stream of the calling thread. It does not read or write a specific variable and does not create mutual exclusion.

Example fence call:

~~~java
VarHandle.releaseFence();
// Subsequent stores cannot move before the fence under the release constraint.
publishFlag = true;
~~~

The snippet above only illustrates the placement of a fence. An actual data-exchange protocol also needs a proper way to publish and observe `publishFlag` under the Java Memory Model; do not use a plain flag variable with a data race and conclude that a standalone fence guarantees another thread will see it.

### fullFence

`fullFence` imposes the strongest constraint in `VarHandle`'s fence group: loads and stores before it cannot reorder with loads and stores after it. The API documentation describes its memory ordering effect as compatible with a sequentially consistent atomic fence, ignoring semantic differences between Java and C/C++.

`fullFence` is useful in low-level synchronization structures when an algorithm has clearly defined communication operations and needs a strong ordering boundary. Do not sprinkle `fullFence` arbitrarily into ordinary code; it does not replace locks, CAS, or volatile protocols.

### acquireFence

`acquireFence` prevents loads before the fence from reordering across loads/stores after the fence. It is typically used on the reading side of a data publication protocol, when a preceding read/condition has determined that data needs to be observed.

### releaseFence

`releaseFence` prevents loads/stores before the fence from reordering across stores after the fence. It is typically used on the writing side when data is prepared before publishing a status.

### loadLoadFence and storeStoreFence

These two fences constrain only specific pairs of operations:

- `loadLoadFence` preserves ordering between loads.
- `storeStoreFence` preserves ordering between stores.

They are weaker than `fullFence` and are only useful when an algorithm requires that exact constraint. Without a memory-ordering proof, do not replace `fullFence` with a weaker fence solely for optimization.

## 3. Fences Do Not Make Updates Atomic

Suppose two threads increment a `counter` variable concurrently. An ordinary increment consists of three steps:

1. Read the current value.
2. Compute the new value by adding 1.
3. Write the new value.

Two threads can interleave as follows:

| Step | Thread 1 | Thread 2 |
|---|---|---|
| 1 | Read `counter = 0` | |
| 2 | | Read `counter = 0` |
| 3 | Compute `1` | Compute `1` |
| 4 | Write `counter = 1` | |
| 5 | | Write `counter = 1` |

The final result is `1` despite two increments. This is a lost update.

Placing a `fullFence` between steps does not turn three steps into one atomic operation. Both threads can still read the same value before either thread writes its result. A fence constrains ordering; it does not acquire ownership of `counter` and does not prevent other threads from interleaving.

Similarly, declaring the variable `volatile` does not make `counter++` atomic. `volatile` ensures the semantics of each volatile read/write, while the increment remains a separate read–compute–write sequence.

## 4. Using Atomic Read-Modify-Write for a Single Variable

If a variable needs atomic incrementing, use an appropriate read-modify-write operation. With `VarHandle`:

~~~java
int previous = (int) COUNTER.getAndAdd(1);
~~~

`getAndAdd` performs the addition and returns the pre-update value as an atomic operation on a supported variable. `compareAndSet` performs an atomic conditional update:

~~~java
boolean changed = (boolean) COUNTER.compareAndSet(
        expectedValue,
        newValue
);
~~~

If you need to compute a new value based on the current value, you can use a CAS loop:

~~~java
int current;
int next;

do {
    current = (int) COUNTER.getVolatile();
    next = calculateNext(current);
} while (!COUNTER.compareAndSet(current, next));
~~~

Each `compareAndSet` is atomic. If another thread updates first, CAS fails and the loop reads the new value and recomputes. This approach can protect one variable or state encapsulated in a reference variable, but you must verify the correctness of `calculateNext`, retry behavior, and side effects.

Do not place non-repeatable side effects inside the computation of a CAS loop. The function computing `next` may execute multiple times when CAS fails.

## 5. When Invariants Span Multiple Steps or Variables

An atomic operation on one variable does not necessarily protect invariants involving multiple variables.

For example, an account has `balance` and `reservedAmount`. Business rules may require:

- `balance` is non-negative;
- `reservedAmount` does not exceed `balance`;
- both values update as a single transaction.

If two separate fields are updated via two independent CAS calls, another thread can observe an intermediate state between the two updates. A fence does not turn two CAS operations into one atomic transaction.

Common options:

**Use `synchronized` or `Lock`**

~~~java
synchronized (accountLock) {
    if (balance - amount >= reservedAmount) {
        balance -= amount;
        reservedAmount += amount;
    }
}
~~~

All read/write paths involving the invariant must use the same lock. If one thread bypasses the lock, the protection is no longer complete.

**Encapsulate state in an immutable object and CAS a single reference**

~~~java
State current;
State next;

do {
    current = (State) STATE_HANDLE.getVolatile(this);
    next = current.reserve(amount);
} while (!STATE_HANDLE.compareAndSet(this, current, next));
~~~

If `State` is immutable and the entire invariant is represented in a single object, CAS on the reference can replace the entire state as a single unit. Watch out for ABA, retries, and not exposing mutable objects that could be modified after publication.

**Use built-in concurrent data structures**

Concurrent collections, `AtomicReference`, `AtomicInteger`, `LongAdder`, locks, or appropriate abstractions are usually safer and easier to maintain than assembling fences manually. Choose the tool based on invariants, contention, and required semantics.

## 6. How Do Fences, volatile, and acquire/release Differ?

| Mechanism | Ordering / Visibility | Atomicity |
|---|---|---|
| Plain `get`/`set` | Creates no inter-thread synchronization relationship | Single read/write has atomicity limits by type and platform |
| `volatile` read/write | Has volatile visibility and ordering | Individual volatile reads/writes are atomic; multi-op sequences are not atomic |
| `getAcquire` / `setRelease` | One-way ordering around accesses on the same coordinating variable | Does not make a sequence of operations atomic |
| Fence | Places ordering constraints within a thread | Does not provide atomic read-modify-write |
| `compareAndSet` / `getAndAdd` | Has memory semantics per access mode | Atomic for an operation on a single variable |
| `synchronized` / `Lock` | Visibility via unlock–lock edge and ordering | Protects a critical section if all threads obey the same lock |

Release/acquire access modes are usually easier to associate with a coordinating variable than placing standalone fences separately.

Example of publishing data with a flag:

~~~java
final class MessageBox {
    int payload;
    boolean ready;

    static final VarHandle READY;

    static {
        try {
            READY = MethodHandles.lookup().findVarHandle(
                    MessageBox.class,
                    "ready",
                    boolean.class
            );
        } catch (ReflectiveOperationException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    void publish(int value) {
        payload = value;
        READY.setRelease(this, true);
    }

    int consume() {
        if ((boolean) READY.getAcquire(this)) {
            return payload;
        }
        return -1;
    }
}
~~~

When `getAcquire` observes the value published by `setRelease` on the same `ready` variable, writes before the release are ordered before reads after the acquire. This is a one-time publication protocol; if `ready` needs to be reset and reused across multiple rounds, state transitions and synchronization must be designed for each round.

This example uses release/acquire access modes on a coordinating variable. It does not prove that merely calling `releaseFence`/`acquireFence` without a communicating variable or event is enough to transfer data.

## 7. Common Reasoning Pitfalls

**Seeing `fullFence` and concluding there is no race condition**

A fence does not eliminate interleavings and does not lock data. Two threads can still read the same value and write competing results.

**Assuming `volatile counter++` is atomic**

Each volatile read/write has volatile semantics, but the increment is still a multi-step read-modify-write. Use `getAndAdd`, `AtomicInteger`, or a lock.

**Using a fence instead of a happens-before protocol**

A standalone fence does not notify another thread that data is ready. A coordinating variable or appropriate synchronization primitive is needed.

**Assuming CAS on one field protects multiple fields**

CAS is atomic only for the variable referenced by the handle. If an invariant spans multiple variables, use a lock or encapsulate state into a single value that can be atomically replaced.

**Using overly strong fences everywhere**

`fullFence` can restrict optimizations more than necessary. Prefer `volatile`, acquire/release, or locks with clear contracts; use low-level fences only with justification and verification under the Java Memory Model.

**Arbitrarily mixing plain, volatile, and other access modes**

A `VarHandle`'s access mode determines the memory semantics of that access, even if the field is declared `volatile`. Mixing modes on the same variable requires careful analysis; do not deduce that declaring `volatile` automatically upgrades all plain accesses to volatile accesses.

**Using a CAS loop with side effects**

CAS can fail and re-run. Compute only the new state inside the loop; perform sending emails, writing files, or non-repeatable side effects only after the update succeeds.

## 8. Choosing a Mechanism by Requirement

| Requirement | Mechanism to Consider |
|---|---|
| A counter requiring atomic increments | `VarHandle.getAndAdd`, `AtomicInteger`, or `LongAdder` |
| Conditional update on a single variable | `compareAndSet` or `compareAndExchange` |
| Publishing data between writer and reader | `volatile` flag or `setRelease`/`getAcquire` on the same variable |
| Protecting a multi-step invariant across multiple fields | `synchronized` or `Lock` |
| Replacing an entire immutable state | `AtomicReference` or `VarHandle` CAS on a reference |
| Ordering constraints in low-level lock-free algorithms | Appropriate fence, combined with a proven synchronization protocol |

Before using a fence, write down the invariants and relationships between threads: which thread writes data, which thread reads, which variable carries the signal, which access mode is used, and what happens with multiple writers. If you cannot describe the protocol, adding a fence will not automatically make the algorithm correct.

## 9. Runnable Example with Java 17+

Create the file **FenceVsAtomicityDemo.java**:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FenceVsAtomicityDemo {
    private static int counter;
    private static final VarHandle COUNTER;

    static {
        try {
            COUNTER = MethodHandles.lookup().findStaticVarHandle(
                    FenceVsAtomicityDemo.class,
                    "counter",
                    int.class
            );
        } catch (ReflectiveOperationException exception) {
            throw new ExceptionInInitializerError(exception);
        }
    }

    public static void main(String[] args) throws Exception {
        int workerCount = 4;
        int incrementsPerWorker = 100_000;
        ExecutorService executor =
                Executors.newFixedThreadPool(workerCount);

        try {
            List<Future<?>> tasks = new ArrayList<>();
            for (int worker = 0; worker < workerCount; worker++) {
                tasks.add(executor.submit(() -> {
                    for (int i = 0; i < incrementsPerWorker; i++) {
                        COUNTER.getAndAdd(1);
                    }
                }));
            }

            for (Future<?> task : tasks) {
                task.get();
            }
        } finally {
            executor.shutdown();
        }

        System.out.println("atomic increments: " + counter);

        VarHandle.fullFence();
        System.out.println("full fence invoked");
    }
}
~~~

Compile and run:

~~~bash
javac FenceVsAtomicityDemo.java
java FenceVsAtomicityDemo
~~~

Stdout output:

~~~text
atomic increments: 400000
full fence invoked
~~~

There are four threads, each incrementing `counter` 100,000 times. `getAndAdd` is an atomic read-modify-write operation, so the final sum is 400,000.

The `fullFence` call at the end only demonstrates the fence API. It does not participate in protecting `counter` and is not the reason the sum increments accurately. If `getAndAdd` were replaced by a `get` then `set` sequence, placing `fullFence` between the two operations still would not prevent lost updates.

## 10. Checklist Before Using Fences or Atomics

- Identify whether the problem is ordering, visibility, atomicity, or a multi-variable invariant.
- Identify which variables or states are shared between threads.
- Choose the access mode according to the required memory semantics.
- Use `getAndAdd` or CAS for atomic updates on a single variable.
- Use a lock when protecting a multi-step or multi-field critical section.
- If using release/acquire, ensure both sides coordinate on the same coordinating variable.
- Do not treat a fence as a lock, cache flush, or atomic read-modify-write.
- Do not assume `volatile` makes the `++` operator atomic.
- Analyze CAS retries, ABA, and side effects if using a lock-free algorithm.
- Test critical interleavings and document the invariants that tests must preserve.

## References

- [VarHandle — Java SE 24 API: memory fence methods](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/invoke/VarHandle.html)
- [VarHandle — Java SE 9 API](https://docs.oracle.com/javase/9/docs/api/java/lang/invoke/VarHandle.html)
- [Java Language Specification — Threads and Locks / Memory Model](https://docs.oracle.com/javase/specs/jls/se24/html/jls-17.html)