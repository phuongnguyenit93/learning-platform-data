# Designing Atomic Update Loops with VarHandle

An atomic update loop typically performs four steps: read the current value, compute a new value from that snapshot, attempt an update with compare-and-set (CAS), and retry if another thread has modified the variable. This is the optimistic update pattern: multiple threads may compute candidates concurrently, but only one thread wins for a given expected state; the remaining threads must fetch the new value and recompute.

With `VarHandle`, you can use `compareAndSet` or `compareAndExchange` to perform the conditional update step. `compareAndExchange` is particularly useful in a loop because it returns the value observed at the time of the atomic operation. On failure, the loop can use that returned value directly as the next snapshot rather than immediately re-reading the field.

## 1. The Read – Compute – CAS – Retry Pattern

Suppose a field currently has value `current` and we want to add `delta`. We cannot simply read and write:

```java
int current = readValue();
writeValue(current + 1);
```

Two threads could both read 10, both compute 11, and both write 11. The final result increases by only one despite two increment requests.

A CAS loop ensures the update occurs only if the value still matches the snapshot read:

```java
for (;;) {
    int current = readValue();
    int next = current + 1;

    if (compareAndSet(current, next)) {
        return next;
    }

    // Another thread modified the value.
    // Re-read and compute a new candidate.
}
```

CAS (compare-and-set) checks and updates in a single atomic operation. If the current value still equals `expected`, it writes `update` and returns `true`. If the value no longer matches, it does not write and returns `false`.

The crucial point is that the candidate must be computed from the latest snapshot the loop is using. When CAS fails, do not keep retrying the same stale `expected`/`update` indefinitely; fetch the new value and recompute.

## 2. compareAndSet and compareAndExchange in a Loop

`VarHandle` provides two common ways to perform conditional updates:

| API | Return Value | How to Continue on Failure |
|---|---|---|
| `compareAndSet(expected, update)` | `true` if update succeeded, `false` if `expected` did not match | Re-read current value and compute new candidate |
| `compareAndExchange(expected, update)` | Witness value observed at the atomic operation | If witness differs from `expected`, use witness as the new snapshot |

With `compareAndSet`:

```java
int current = (int) VALUE.getVolatile(this);

for (;;) {
    int next = Math.addExact(current, delta);

    if (VALUE.compareAndSet(this, current, next)) {
        return next;
    }

    current = (int) VALUE.getVolatile(this);
    Thread.onSpinWait();
}
```

With `compareAndExchange`:

```java
int current = (int) VALUE.getVolatile(this);

for (;;) {
    int next = Math.addExact(current, delta);
    int witness = (int) VALUE.compareAndExchange(this, current, next);

    if (witness == current) {
        return next;
    }

    // CAS failed: witness is the value at the check point.
    current = witness;
    Thread.onSpinWait();
}
```

Both perform an atomic comparison and update. `compareAndSet` returns a boolean, so after a failure an additional read is typically needed. `compareAndExchange` returns the witness, allowing the value observed during the failed CAS to be reused.

The witness is the value observed at the linearization point of the operation, not a commitment that the field still holds that value as the thread continues running. Another thread can still modify the field immediately afterward; the loop merely uses the witness as `expected` for the next attempt.

## 3. Strong CAS, Weak CAS, and Termination Conditions

`compareAndSet` and `compareAndExchange` are strong operations: they fail if `expected` does not match; they are not allowed to report spurious failure when the value still matches. Therefore, loops using these operations only repeat under actual contention.

Weak CAS variants such as `weakCompareAndSetPlain`, `weakCompareAndSetAcquire`, `weakCompareAndSetRelease`, and `weakCompareAndSetVolatile` can fail spuriously even when the value still matches. If weak CAS is chosen for a specific algorithm or platform, the loop must tolerate spurious failures and retry. Do not use a `false` result from weak CAS as proof that another thread definitely modified the field.

An update loop must have clear termination conditions:

- Success: the atomic operation replaced `expected` with `update`.
- Business error: candidate computation fails, e.g., `Math.addExact` throws `ArithmeticException` on overflow.
- Cancellation or deadline: if the operation has a time limit, the loop must check cancellation conditions by design.
- Prolonged contention: consider backoff or another synchronization mechanism rather than spinning endlessly on the CPU.

Do not place side effects inside each CAS attempt. Computing the candidate may run multiple times; perform side effects only after CAS succeeds.

## 4. Memory Ordering in the Loop

`VarHandle` separates variable access operations from memory ordering levels. Common access modes include:

| Mode | Primary Meaning |
|---|---|
| Plain (`get` / `set`) | Ordinary access; provides no additional inter-thread synchronization guarantees |
| Opaque (`getOpaque` / `setOpaque`) | Guarantees opaque-level consistency/coherence but does not provide full acquire/release |
| Acquire (`getAcquire`) | Read with acquire semantics; subsequent operations cannot move before this read under memory rules |
| Release (`setRelease`) | Write with release semantics; preceding operations are published before this write under memory rules |
| Volatile (`getVolatile` / `setVolatile`) | Volatile semantics, with appropriate synchronization order across volatile accesses |

For CAS, choose the access mode matching the protected data. `compareAndSet` and `compareAndExchange` have volatile memory effects. Variants `compareAndExchangeAcquire` and `compareAndExchangeRelease` provide weaker ordering in the acquire or release direction; use them only when you have proven the algorithm needs that exact ordering level.

The example in this article uses `getVolatile` combined with `compareAndExchange`. This is easy to verify: both the snapshot read and the update operation use volatile semantics. When optimizing down to acquire/release, inspect both the success and failure paths, what data is published, and which mode other threads use to read that data.

Do not arbitrarily mix plain accesses with atomic/volatile accesses on the same shared state. If one thread reads a field with plain while another updates it with CAS, the program may lack the visibility/ordering the algorithm requires. Establish a consistent access policy for that field.

## 5. Runnable Example: Multi-Threaded Atomic Increment Counter

The program below uses an `int` field and a `VarHandle`. Each thread performs 50,000 increments. Four threads run concurrently, yet the final total must be 200,000 because each update succeeds only when `expected` still matches.

**Main.java**

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class Main {
    static final class AtomicCounter {
        private int value;
        private static final VarHandle VALUE;

        static {
            try {
                VALUE = MethodHandles.lookup().findVarHandle(
                        AtomicCounter.class, "value", int.class);
            } catch (ReflectiveOperationException exception) {
                throw new ExceptionInInitializerError(exception);
            }
        }

        int addAndGet(int delta) {
            int current = (int) VALUE.getVolatile(this);

            for (;;) {
                int next = Math.addExact(current, delta);
                int witness = (int) VALUE.compareAndExchange(
                        this, current, next);

                if (witness == current) {
                    return next;
                }

                // Another update won. Use witness as the new snapshot.
                current = witness;
                Thread.onSpinWait();
            }
        }

        int get() {
            return (int) VALUE.getVolatile(this);
        }
    }

    public static void main(String[] args) throws Exception {
        final int threadCount = 4;
        final int incrementsPerThread = 50_000;

        AtomicCounter counter = new AtomicCounter();
        ExecutorService pool = Executors.newFixedThreadPool(threadCount);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<?>> tasks = new ArrayList<>();

        try {
            for (int i = 0; i < threadCount; i++) {
                tasks.add(pool.submit(() -> {
                    start.await();

                    for (int j = 0; j < incrementsPerThread; j++) {
                        counter.addAndGet(1);
                    }

                    return null;
                }));
            }

            start.countDown();

            for (Future<?> task : tasks) {
                task.get();
            }
        } finally {
            start.countDown();
            pool.shutdown();

            if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                pool.shutdownNow();

                if (!pool.awaitTermination(10, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Worker threads did not stop");
                }
            }
        }

        int expected = threadCount * incrementsPerThread;
        System.out.println("Expected: " + expected);
        System.out.println("Actual: " + counter.get());
        System.out.println("Threads: " + threadCount);
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Stdout output:

```text
Expected: 200000
Actual: 200000
Threads: 4
```

The result is consistent because each increment is an atomic read-modify-write operation. If two threads both read `100`, only one thread can change `100` to `101`. The other thread receives witness `101` from `compareAndExchange`, recomputes candidate `102`, and continues. No increments are overwritten and lost.

`Math.addExact` lets the example detect overflow instead of silently wrapping around the integer. If the calculation overflows, an exception is thrown before the CAS so that update writes no new value.

## 6. Why Must the Candidate Be Recomputed After Every Failure?

A common mistake is keeping the old candidate and retrying CAS:

```java
int current = (int) VALUE.getVolatile(this);
int next = current + 1;

while (!VALUE.compareAndSet(this, current, next)) {
    // Wrong: current and next are not updated.
}
```

If another thread already changed `current`, the old `expected` no longer matches. Repeating the same `expected`/`update` pair makes no progress. You must re-read the value or take the witness from `compareAndExchange`, then compute a new candidate from the new snapshot.

You must also not update only `expected` while keeping the old candidate. For example, if `current` changes from `10` to `15` and the old candidate was `11`, trying CAS with `expected=15, update=11` could write backward and lose the other thread's update. The candidate must be recomputed from the new `current`.

## 7. Avoiding Side Effects Inside the Retry Region

The update function in a CAS loop can be called multiple times. Therefore, the candidate computation should be pure, or at least produce no non-repeatable side effects.

Avoid doing this:

```java
for (;;) {
    int current = readValue();
    int next = current + 1;

    auditLog("increment requested"); // May run multiple times.
    sendNotification(next);          // May send duplicates.

    if (compareAndSet(current, next)) {
        return next;
    }
}
```

Commit side effects only after CAS succeeds:

```java
int updated = atomicAddAndGet(1);
auditLog("value updated to " + updated);
sendNotification(updated);
```

If a side effect must be atomic with the state update, a single CAS cannot create a transaction across a logging system, message broker, or database. In that case, design idempotency, a transactional outbox, or an appropriate transaction.

Similarly, if passing an `IntUnaryOperator` or update function into a loop, assume that function can be invoked multiple times due to contention. Do not increment external counters, write files, or send messages inside the candidate-computing function.

## 8. Contention, Backoff, and Progress

A CAS loop does not wait on a monitor, but that does not mean every thread is guaranteed to finish in bounded time. One thread can repeatedly lose to other threads. This is thread-level starvation; the algorithm can still make global progress while a specific thread makes no progress.

`Thread.onSpinWait` (since Java 9) is a hint to the runtime/CPU that the thread is inside a spin loop. It does not lock other threads, does not yield the CPU with a specific guarantee, and does not replace synchronization mechanisms. You can place it after a failed CAS, though there is no need to insert it mechanically into every loop.

Under high contention:

- Reduce update frequency with batching if the business logic allows it.
- Split data into multiple independent counters (striping) if a single global order is not required.
- Use bounded backoff to reduce simultaneous retries.
- Consider a lock or queue if work is long-running, has many side effects, or requires fairness.
- Measure throughput and tail latency on realistic workloads; do not draw conclusions from a simple microbenchmark.

A CAS loop is a tool for short updates that can be recomputed and represented by a single atomic state. It is not the best default choice for every data structure.

## 9. ABA and Multi-Field State

CAS compares the current value with `expected`. If state changes A → B → A between two observations, CAS can observe A and succeed despite the intermediate change. This is the ABA problem.

For monotonically increasing counters that do not wrap around (e.g., accepting only positive deltas and using `Math.addExact`), ABA is usually not a practical issue. However, for counters that can increment and decrement, stacks, free lists, pointers, or states with historical significance, returning to an identical value can break the algorithm.

One solution is to attach a version/stamp to the state. Increment the version on each update so that A at version 1 differs from A at version 3. For multiple fields that must change together as an invariant, encapsulate them into an immutable state object and CAS on the reference to that object; do not update individual fields separately if atomicity across the group is needed.

For a reference `VarHandle`, CAS compares by reference identity, not by calling `equals` to compare contents. Creating a new object with the same data does not make it the same expected reference.

## 10. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Plain read then write | Lost updates when multiple threads run concurrently | Use an atomic RMW operation |
| Retrying with stale `expected` | Loop may fail to make progress | Fetch new value or use witness |
| Updating `expected` while keeping stale candidate | May overwrite newer values with an outdated candidate | Recompute candidate from the new snapshot |
| Side effects before CAS | Logs/messages may repeat even when CAS fails | Execute only after CAS succeeds |
| Ignoring overflow | Values may wrap around unexpectedly | Define semantics clearly or use overflow-checked math |
| Treating weak CAS like strong CAS | May retry even without contention | Handle spurious failure in the loop |
| Choosing too weak a memory mode | Missing required visibility/ordering | Start with volatile semantics and optimize with proof |
| Splitting an invariant into multiple independent CAS calls | Readers may observe half-old, half-new state | CAS on a single immutable state object |
| Ignoring ABA | CAS succeeds on state that changed back and forth | Attach a version or use an ABA-safe design |

## 11. CAS Loop Design Checklist

- Does the initial read have the right type and `VarHandle` coordinates?
- Is the candidate computed entirely from the current snapshot?
- Does CAS check `expected` and update in a single atomic operation?
- On failure, does the loop obtain a new value or witness?
- Are there proper termination conditions, overflow handling, and cancellation policies?
- Do side effects run only after the update succeeds?
- Does the memory mode satisfy both visibility and ordering requirements of the algorithm?
- Are fields belonging to the same invariant encapsulated into a single atomic state?
- Can ABA occur, and is a version/stamp needed?
- Have contention, starvation, throughput, and latency been measured under realistic load?

A correct atomic update loop must read a snapshot, compute a candidate from that snapshot, perform CAS, and recompute after failure. `compareAndExchange` helps the loop leverage the returned witness to continue faster; the memory mode determines memory ordering guarantees; and side effects, ABA, overflow, and contention must be addressed as part of the algorithm design.