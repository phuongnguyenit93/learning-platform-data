# Strong CAS, Weak CAS, and Spurious Failure in Java

## Goal

Compare-and-set (CAS) is a conditional atomic operation: it updates a variable only if the current value still equals the expected value. Java provides strong CAS and weak CAS through atomic classes and `VarHandle`.

The most important difference:

- **Strong CAS** does not fail spuriously. If the value at the time of the operation equals the expected value, the update succeeds.
- **Weak CAS** may return `false` even when the current value still equals the expected value. This is called *spurious failure*.
- Both perform an atomic comparison and update when they succeed. A difference in strength does not mean a difference in atomicity.
- Weak CAS is typically used in a retry loop. Do not interpret a single `false` return from weak CAS as conclusive proof that the value has changed.

Starting in Java 9, `VarHandle` provides CAS access modes and memory ordering variants. Classes such as `AtomicInteger`, `AtomicLong`, and `AtomicReference` also provide weak CAS methods whose names explicitly state the memory ordering.

## 1. How Does CAS Work?

A CAS operation takes three components:

1. The variable to update.
2. The expected value (`expected`).
3. The new value (`newValue`).

Conceptually:

~~~text
if current == expected:
    current = newValue
    return true
else:
    leave current unchanged
    return false
~~~

The entire comparison and update executes as a single atomic operation. Two threads cannot both succeed on the same old value if their operations compete to replace that value.

Example with `AtomicInteger`:

~~~java
AtomicInteger counter = new AtomicInteger(10);

boolean changed = counter.compareAndSet(10, 11);
System.out.println(changed);
System.out.println(counter.get());
~~~

Output:

~~~text
true
11
~~~

If another thread already changed the value before the CAS occurs, `compareAndSet(10, 11)` returns `false` and does not overwrite the other thread's new value.

CAS is not an ordinary assignment. It combines the condition check and the update at a single atomic point, thereby avoiding the bug of reading an old value and overwriting another thread's change.

## 2. How Do Strong CAS and Weak CAS Differ?

| Characteristic | Strong CAS | Weak CAS |
|---|---|---|
| Atomic update on success | Yes | Yes |
| Updates only if value matches expected | Yes | Yes |
| May fail spuriously when value still matches | No | Yes |
| `false` result | Value at atomic point did not match expected | Mismatch with expected or spurious failure |
| Typical usage | Single attempt needing clear success/failure result | Retry loop |
| Guaranteed to be faster | None | None |

With strong CAS, a `false` result indicates the comparison condition did not hold at the time of the operation. With weak CAS, `false` has two possibilities: the value did not match, or the operation failed spuriously.

Weak CAS is designed so that some platforms can implement the operation more efficiently inside a loop. However, there is no guarantee that weak CAS is always faster than strong CAS across all CPUs, JVMs, or workloads. Measure performance with representative benchmarks before choosing it for speed.

## 3. What Is Spurious Failure?

Spurious failure is the case where weak CAS returns `false` even though the value read at the comparison point still equals `expected`. This is permitted behavior under the API contract, typically related to how hardware or the runtime implements atomic operations under memory contention.

Example of a situation that can occur:

~~~text
Current value: 10
expected:      10
newValue:      11

weak CAS:
    does not update
    returns false

Re-read:
    current value is still 10

Retry weak CAS:
    updates 10 to 11
    returns true
~~~

Do not write code assuming weak CAS only returns `false` when another thread has updated the variable. Without retrying or rechecking the state, a program could skip a valid update.

Spurious failure is not a loss of atomicity. Each call still has an atomic outcome: either the value is conditionally updated, or it is not updated. What is weaker is the guarantee of success when the condition holds.

## 4. Strong CAS with VarHandle

`VarHandle.compareAndSet(...)` is a strong CAS. It updates the variable if the current value equals `expected` and returns a boolean:

~~~java
boolean changed = VALUE.compareAndSet(
        receiver,
        expected,
        newValue
);
~~~

If it returns `true`, the update occurred. If it returns `false`, the value at the time of the operation did not match `expected`; strong CAS is not allowed to return `false` solely due to spurious failure.

`VarHandle.compareAndSet` has volatile memory effects: reading the value for comparison and writing the new value follow volatile memory ordering. Therefore, it is the general-purpose choice when a strong CAS update with volatile ordering is needed.

A `VarHandle` can reference an instance field, static field, or array element. The coordinate types and value type must match the `VarHandle` created; otherwise, the call can fail with a runtime type error.

## 5. Weak CAS with VarHandle

Java 9 provides weak CAS access modes on `VarHandle`:

| Method | Memory Effects Reading `expected` | Memory Effects Writing `newValue` |
|---|---|---|
| `weakCompareAndSetPlain` | Plain | Plain |
| `weakCompareAndSetAcquire` | Acquire | Plain |
| `weakCompareAndSetRelease` | Plain | Release |
| `weakCompareAndSet` | Volatile | Volatile |

All of the methods above may fail spuriously. The suffix describes the memory ordering, not turning weak CAS into strong CAS.

Meaning of each mode:

- **Plain:** establishes no inter-thread ordering beyond the variable's plain guarantees.
- **Acquire:** the read operation has acquire semantics; subsequent operations cannot be reordered before this read.
- **Release:** the write operation has release semantics; preceding operations cannot be reordered after this write.
- **Volatile:** has volatile ordering for both the read and the write.

Choose the memory mode according to the protocol for publishing and reading data across threads. Do not downgrade ordering from volatile to plain just to use weak CAS; doing so can break a happens-before relationship that the program relies on.

Note: the `VarHandle` access mode determines the memory effects for that access, even when the field is declared `volatile`. When mixing plain, opaque, acquire/release, and volatile on the same variable, design carefully according to the Java Memory Model.

## 6. CAS Methods in AtomicInteger and AtomicReference

Atomic classes provide a simpler API when working with a specific value:

- `compareAndSet(expected, newValue)`: strong CAS with volatile memory effects.
- `weakCompareAndSetPlain(expected, newValue)`: weak CAS with plain effects.
- `weakCompareAndSetAcquire(expected, newValue)`: weak CAS with acquire read and plain write.
- `weakCompareAndSetRelease(expected, newValue)`: weak CAS with plain read and release write.
- `weakCompareAndSetVolatile(expected, newValue)`: weak CAS with volatile effects.

Weak methods with explicit memory ordering names allow readers to recognize the memory contract directly at the call site. These overloads have existed since Java 9.

Example with `AtomicInteger`:

~~~java
AtomicInteger value = new AtomicInteger(0);

int expected = value.get();
while (!value.weakCompareAndSetVolatile(expected, expected + 1)) {
    expected = value.get();
}
~~~

In this example, each failure re-reads the value and computes `expected` and the new value for the next attempt. If you only need to attempt an update once and want `false` to mean the condition did not match, use `compareAndSet`.

## 7. Using Weak CAS in a Retry Loop

The most common pattern is to read the current value, compute the new value, and attempt the update. If weak CAS returns `false`, re-read and recompute:

~~~java
int increment(AtomicInteger counter) {
    int current;
    int next;

    do {
        current = counter.get();
        next = current + 1;
    } while (!counter.weakCompareAndSetVolatile(current, next));

    return next;
}
~~~

The loop has three steps:

1. Read the current value.
2. Compute the result based on the value just read.
3. Try weak CAS; if it fails, repeat from the read step.

Do not keep the old `expected` and `newValue` indefinitely. If an attempt fails due to contention, the new value may differ; the next attempt must recompute from the current value.

You can add `Thread.onSpinWait()` inside the retry loop when appropriate for the workload:

~~~java
while (!counter.weakCompareAndSetVolatile(current, next)) {
    Thread.onSpinWait();
    current = counter.get();
    next = current + 1;
}
~~~

`Thread.onSpinWait()` is a hint to the runtime/CPU during short wait loops; it is not a lock, does not guarantee another thread runs immediately, and does not replace synchronization mechanisms. If retries last too long, re-evaluate the algorithm, contention, and the possibility of using a lock or another concurrent structure.

## 8. Strong CAS Is Also Often Used in Retry Loops

Strong CAS does not fail spuriously, but it can still return `false` because another thread changed the value between the read and the update. Therefore, strong CAS also frequently appears in loops:

~~~java
int increment(AtomicInteger counter) {
    int current;
    int next;

    do {
        current = counter.get();
        next = current + 1;
    } while (!counter.compareAndSet(current, next));

    return next;
}
~~~

The difference lies in the meaning of each failure:

- Strong CAS fails because the value did not match at the atomic point.
- Weak CAS fails because the value did not match or the operation failed spuriously.

When both are placed in a proper retry loop, they can perform the same logical update. Choosing weak or strong depends on the required contract, memory ordering, and actual performance on the deployment platform.

## 9. compareAndExchange and the Witness Value

Java 9 added `compareAndExchange` on `VarHandle` and the corresponding atomic classes. Unlike `compareAndSet`, which returns a boolean, compare-and-exchange returns the value observed at the atomic point (the witness value).

~~~java
int witness = (int) VALUE.compareAndExchange(
        receiver,
        expected,
        newValue
);

if (witness == expected) {
    // Update succeeded.
} else {
    // witness is the observed value; use it to compute the next attempt.
}
~~~

This is a strong operation: there is no spurious failure. If `witness` equals `expected`, the update succeeded; otherwise, `witness` provides the value observed by the operation so the caller can decide the next step.

The `compareAndExchangeAcquire` and `compareAndExchangeRelease` variants allow choosing appropriate ordering. Choose them based on data synchronization requirements, not just by name or the assumption that weaker ordering is always faster.

## 10. The ABA Problem Is Not Spurious Failure

CAS compares the current value with `expected`. If the value changes from A to B and back to A before CAS executes, the comparison can observe A and succeed.

~~~text
Thread 1 reads A
Thread 2 changes A -> B
Thread 2 changes B -> A
Thread 1 CAS(expected=A, new=C) succeeds
~~~

This is the ABA problem. Both strong CAS and weak CAS can encounter this issue; it differs from spurious failure:

- **Spurious failure:** weak CAS returns `false` even though the value still matches `expected`.
- **ABA:** the value changed between two observations but returned to the same `expected` value before CAS.

If the algorithm needs to detect change history, you can combine the value with a version/stamp, such as `AtomicStampedReference`, or use a data design with a dedicated version. Adding a stamp must be managed consistently and must also account for possible version wrap-around.

## 11. Complete Runnable Example

File `CasStrengthDemo.java`:

~~~java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class CasStrengthDemo {
    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                    Counter.class, "value", int.class);
        } catch (ReflectiveOperationException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    static final class Counter {
        int value;
    }

    public static void main(String[] args) {
        Counter counter = new Counter();

        boolean strongSuccess = VALUE.compareAndSet(counter, 0, 1);
        boolean strongMismatch = VALUE.compareAndSet(counter, 0, 2);

        int expected;
        do {
            expected = (int) VALUE.getVolatile(counter);
        } while (!VALUE.weakCompareAndSet(
                counter, expected, expected + 1));

        int weakValue = (int) VALUE.getVolatile(counter);
        int witness = (int) VALUE.compareAndExchange(counter, 2, 7);
        int finalValue = (int) VALUE.getVolatile(counter);

        System.out.println("strong CAS success: " + strongSuccess);
        System.out.println("strong CAS mismatch: " + strongMismatch);
        System.out.println("weak CAS final value: " + weakValue);
        System.out.println("compareAndExchange witness: " + witness);
        System.out.println("value after exchange: " + finalValue);
    }
}
~~~

Compile and run with JDK 9 or later:

~~~bash
javac --release 9 -Xlint:all CasStrengthDemo.java
java CasStrengthDemo
~~~

Standard output:

~~~text
strong CAS success: true
strong CAS mismatch: false
weak CAS final value: 2
compareAndExchange witness: 2
value after exchange: 7
~~~

The example shows strong CAS updating `0` to `1`; the next strong CAS uses the old `expected` and therefore fails. Weak CAS is placed in a loop and updates `1` to `2`. Finally, `compareAndExchange` observes witness `2`, updates to `7`, and returns that witness.

Because the example runs single-threaded, it will not necessarily observe spurious failure. Not seeing spurious failure in a single run does not eliminate the possibility of weak CAS failing spuriously under the API contract.

## 12. Common Pitfalls and Checklist

| Pitfall | Cause | Resolution |
|---|---|---|
| Calling weak CAS once and treating `false` as value changed | `false` can be a spurious failure | Re-read and retry if the algorithm requires the update |
| Assuming strong CAS always succeeds if `expected` was just read | Another thread may modify the value before the CAS | Check the boolean and retry with the new value |
| Retrying while keeping the old `expected` | The current value may have changed | Re-read and recompute `newValue` on every iteration |
| Confusing spurious failure with ABA | One is `false` without mismatch; the other is a value changing and returning | Analyze update history and use stamp/version when needed |
| Choosing weak CAS assuming it is always faster | Performance depends on CPU, JVM, and contention | Benchmark on realistic workloads |
| Using plain mode when publishing data to another thread | Plain lacks necessary inter-thread ordering | Choose acquire/release or volatile according to the protocol |
| Thinking `Acquire`/`Release` suffixes make weak CAS strong | Suffixes only describe memory effects | Still must handle spurious failure |
| Using a single weak CAS for a non-retriable decision | A `false` result does not distinguish mismatch from spurious failure | Use strong CAS when a clear mismatch result is needed |
| Assuming CAS alone solves all concurrency issues | CAS only protects one conditional update | Design invariants, ordering, retries, and ABA handling |

Before choosing CAS, determine:

- Whether a single attempt with a clear mismatch result is needed.
- If using weak CAS, whether retrying is safe.
- Whether the new value must be recomputed after each failure.
- Whether memory ordering requires plain, acquire, release, or volatile.
- Whether the algorithm is sensitive to ABA.
- Whether contention could cause long retry loops.
- Whether benchmarking strong vs. weak on the actual runtime platform is needed.

Strong CAS fits when a single attempt needs clear failure semantics. Weak CAS fits loops that handle both mismatch and spurious failure. Whichever is chosen, maintain the algorithm's memory ordering and invariants; CAS strength does not replace overall synchronization design.