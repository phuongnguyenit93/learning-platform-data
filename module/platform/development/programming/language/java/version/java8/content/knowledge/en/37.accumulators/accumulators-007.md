# Atomic updateAndGet, getAndUpdate, and accumulate Variants in Java

## 1. Context and objectives

In multi-threaded programs, **reading a variable, computing a new value, and writing it back** looks simple yet can lose updates:

```java
int old = counter;
counter = old + 1;
```

*This is an illustrative code snippet for a regular `int` variable, not a standalone program.*

When multiple threads run concurrently, two threads can read **the same old value** and overwrite each other. Even when the variable is declared `volatile`, `counter++` remains a multi-step read-compute-write operation, **not** an atomic update.

The classes in `java.util.concurrent.atomic` solve the case where a single value must be updated according to a function of its current value. Since **Java 8**, they provide four very useful method groups:

- `getAndUpdate(updateFunction)`: computes and stores the new value atomically, while **returning the old value**.
- `updateAndGet(updateFunction)`: computes and stores the new value atomically, while **returning the new value**.
- `getAndAccumulate(x, accumulatorFunction)`: combines the current value with argument `x`, **returning the old value**.
- `accumulateAndGet(x, accumulatorFunction)`: combines the current value with `x`, **returning the new value**.

These methods **remain current** in `AtomicInteger`, `AtomicLong`, `AtomicReference`, and the atomic array/field-updater classes. They are more convenient than hand-writing compare-and-set loops for many straightforward updates, yet **carry one critical safety caveat**: the update function may be **invoked again** when contention occurs between threads.

After this lesson, you can:

1. Choose properly between `getAndUpdate` and `updateAndGet` based on the returned value.
2. Distinguish **single-parameter** updates from **two-parameter** accumulation.
3. Read the parameter order of an accumulator function accurately: **(current, x)**.
4. Write pure/side-effect-free functions safe for use inside a CAS retry loop.
5. Use variants on `AtomicInteger`, `AtomicLong`, `AtomicReference`, `AtomicIntegerArray`, `AtomicReferenceArray`, and `AtomicIntegerFieldUpdater`.
6. Protect multiple **related fields inside a single immutable state** with `AtomicReference`.
7. Prove correct multi-threaded updates without relying on `Thread.sleep`.
8. Understand why atomic **does not mean** a multi-object transaction, a database update, or an exactly-once side effect.
9. Handle overflow, exceptions in lambdas, `null` references, and choose `LongAdder` when high-contention counters are needed.
10. Design code reviews, tests, and performance benchmarks grounded in Java's actual guarantees.

The runnable programs in this lesson use **Java 17+** to take advantage of `record` and `List.of`/`List.copyOf`; all atomic operations covered have existed since Java 8 and remain supported in current Java.

## 2. Atomic read-modify-write concept

An update of the form `newValue = f(currentValue)` must ensure another thread's update cannot interleave in a way that causes updates to be lost. The `updateAndGet`/`getAndUpdate` methods provide an **atomic update operation on that single atomic variable**.

For example, given `AtomicInteger count` holding `10`:

```text
updateAndGet(current -> current * 2)
   current = 10
   new     = 20
   atomic state becomes 20
   returns 20

getAndUpdate(current -> current + 5)
   current = 20
   new     = 25
   atomic state becomes 25
   returns 20
```

Note that both update **the same state if given the same function**. The difference is **the value returned to the caller**. If the caller needs the value written after the update, choose `updateAndGet`; if it needs to compute a delta or inspect the pre-update snapshot, choose `getAndUpdate`.

The same model applies to `accumulate`: the function takes **two** arguments, where the first argument is the existing value and the second argument is the new data to combine.

### 2.1. Table of the four methods

| API | Functional interface | Atomic formula | Returns |
| --- | --- | --- | --- |
| `getAndUpdate(f)` | `IntUnaryOperator` / `LongUnaryOperator` / `UnaryOperator<V>` | `new = f(current)` | **old `current`** |
| `updateAndGet(f)` | Same as above | `new = f(current)` | **updated `new`** |
| `getAndAccumulate(x,f)` | `IntBinaryOperator` / `LongBinaryOperator` / `BinaryOperator<V>` | `new = f(current,x)` | **old `current`** |
| `accumulateAndGet(x,f)` | Same as above | `new = f(current,x)` | **updated `new`** |

For array/field updaters, you also pass the **index** or **target object** before the parameters above. There is no `parallelismThreshold` parameter on these methods: that parameter belongs to **other bulk operations**, not single atomic updates.

## 3. `AtomicInteger` example: before and after return values

Save `AtomicReturnValuesDemo.java`:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicReturnValuesDemo {
    public static void main(String[] args) {
        AtomicInteger counter = new AtomicInteger(10);

        int beforeDouble = counter.getAndUpdate(v -> v * 2);
        int afterDouble = counter.get();

        int afterAdd = counter.updateAndGet(v -> v + 5);

        int beforeMinus = counter.getAndAccumulate(
                3, (current, x) -> current - x);
        int afterMinus = counter.get();

        int afterMultiply = counter.accumulateAndGet(
                4, (current, x) -> current * x);

        System.out.println("beforeDouble = " + beforeDouble);
        System.out.println("afterDouble = " + afterDouble);
        System.out.println("afterAdd = " + afterAdd);
        System.out.println("beforeMinus = " + beforeMinus);
        System.out.println("afterMinus = " + afterMinus);
        System.out.println("afterMultiply = " + afterMultiply);
        System.out.println("final = " + counter.get());
    }
}
```

Run:

```bash
javac AtomicReturnValuesDemo.java
java AtomicReturnValuesDemo
```

Stdout:

```text
beforeDouble = 10
afterDouble = 20
afterAdd = 25
beforeMinus = 25
afterMinus = 22
afterMultiply = 88
final = 88
```

Step-by-step explanation:

- `getAndUpdate(v -> v * 2)` transitions `10 → 20`, yet returns **10**.
- `updateAndGet(v -> v + 5)` transitions `20 → 25`, returning **25**.
- `getAndAccumulate(3,(current,x)->current-x)` transitions `25 → 22`, returning **25**.
- `accumulateAndGet(4,(current,x)->current*x)` transitions `22 → 88`, returning **88**.

**Key point to remember:** `getAndUpdate` and `updateAndGet` should not be judged solely by their return value. To know the post-update state, use `get()` or the new value returned by `updateAndGet`; to know the prior state, use the return value from `getAndUpdate`.

### 3.1. Compared with `getAndIncrement` and `incrementAndGet`

Built-in simple operations:

- `counter.getAndIncrement()`: adds 1, returns the old value.
- `counter.incrementAndGet()`: adds 1, returns the new value.
- `counter.getAndAdd(delta)` and `counter.addAndGet(delta)`: adds the given delta, returning old/new value.
- `counter.getAndSet(value)`: replaces with the given value, returning the old value.

If only adding 1, `incrementAndGet` is clearer and more appropriate than `updateAndGet(v -> v + 1)`. Lambda-taking methods shine when there is **custom state-transition logic**: clamping to a maximum, conditional transitions, bitmasks, rolling sequences, or constructing a new immutable DTO.

## 4. Parameter order `(current, x)` in accumulators

The Javadoc specifies that the binary function receives **the current value as the first parameter**, and `x` passed into `accumulate` as the second parameter. This is very easy to swap accidentally.

Example starting from state `10`:

```text
getAndAccumulate(3, (current, x) -> current * 10 + x)

current = 10
x       = 3
new     = 10 * 10 + 3 = 103
returns old = 10
```

Do not invert the calculation to `3 * 10 + 10 = 40`.

Save `AtomicAccumulateOrderDemo.java`:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicAccumulateOrderDemo {
    public static void main(String[] args) {
        AtomicInteger value = new AtomicInteger(10);

        int old = value.getAndAccumulate(
                3, (current, x) -> current * 10 + x);
        int afterAppend = value.get();

        int afterMinus = value.accumulateAndGet(
                2, (current, x) -> current - x);

        int previousBeforeLastMinus = value.getAndAccumulate(
                4, (current, x) -> current - x);

        System.out.println("old = " + old);
        System.out.println("afterAppend = " + afterAppend);
        System.out.println("afterMinus = " + afterMinus);
        System.out.println("previousBeforeLastMinus = " +
                previousBeforeLastMinus);
        System.out.println("final = " + value.get());
    }
}
```

```bash
javac AtomicAccumulateOrderDemo.java
java AtomicAccumulateOrderDemo
```

```text
old = 10
afterAppend = 103
afterMinus = 101
previousBeforeLastMinus = 101
final = 97
```

**Distinction from parallel reduction:** `AtomicInteger.accumulateAndGet` updates **a single state slot** in some atomic order; the binary function **does not have to be commutative or associative** like a reducer used for bulk parallel reductions. Subtraction or string concatenation **is valid here** if clearly defined. However, if multiple threads call with different values concurrently, **the actual update order can vary**, so the final result of a non-commutative function may depend on execution scheduling.

**For the accumulator function:** the primary Javadoc requirement is **side-effect-free**, because it may be re-evaluated on CAS retry. This differs from the algebraic requirements on `LongAccumulator`/`ConcurrentHashMap.reduce` used in parallel reductions.

## 5. `AtomicLong`: updates on 64-bit integers

`AtomicLong` has the same four method groups, using `LongUnaryOperator` and `LongBinaryOperator`.

Save `AtomicLongUpdateDemo.java`:

```java
import java.util.concurrent.atomic.AtomicLong;

public class AtomicLongUpdateDemo {
    public static void main(String[] args) {
        AtomicLong balance = new AtomicLong(1_000L);

        long previous = balance.getAndAccumulate(
                250L, Long::sum);
        long afterDeposit = balance.get();

        long afterDouble = balance.accumulateAndGet(
                2L, (current, x) -> current * x);

        long afterMinimum = balance.updateAndGet(
                current -> Math.max(current, 3_000L));

        long oldBeforeDivide = balance.getAndUpdate(
                current -> current / 3L);

        System.out.println("previous = " + previous);
        System.out.println("afterDeposit = " + afterDeposit);
        System.out.println("afterDouble = " + afterDouble);
        System.out.println("afterMinimum = " + afterMinimum);
        System.out.println("oldBeforeDivide = " +
                oldBeforeDivide);
        System.out.println("final = " + balance.get());
    }
}
```

```bash
javac AtomicLongUpdateDemo.java
java AtomicLongUpdateDemo
```

```text
previous = 1000
afterDeposit = 1250
afterDouble = 2500
afterMinimum = 3000
oldBeforeDivide = 3000
final = 1000
```

`Long::sum` expresses addition inside a CAS loop. If you only need to add `delta` to an atomic `long`, `getAndAdd(delta)` or `addAndGet(delta)` is more direct and expresses intent more clearly.

**Do not confuse `AtomicLong` with full monetary transaction processing.** A scalar `long` can model smallest currency units, yet atomically updating one value does not manage multiple accounts, ledger entries, persistence, authorization, or database rollbacks. Those rules require transactional design at the application/storage layer.

## 6. Conditional updates: clamping values at bounds

An application may need to clamp a counter within `[0, max]` or transition state only when a condition holds.

`updateAndGet` supports computing the new value from the current state:

```java
int capped = count.updateAndGet(
        current -> Math.min(10, current + 5));
```

*Snippet assumes `count` is an already-declared `AtomicInteger`.*

Save `AtomicBoundedCounterDemo.java`:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicBoundedCounterDemo {
    public static void main(String[] args) {
        AtomicInteger count = new AtomicInteger(8);

        int afterCapped = count.updateAndGet(
                current -> Math.min(10, current + 5));

        int beforeDecrease = count.getAndUpdate(
                current -> Math.max(0, current - 4));

        int afterDecrease = count.get();

        int afterMax = count.accumulateAndGet(
                9, Math::max);

        System.out.println("afterCapped = " + afterCapped);
        System.out.println("beforeDecrease = " + beforeDecrease);
        System.out.println("afterDecrease = " + afterDecrease);
        System.out.println("afterMax = " + afterMax);
    }
}
```

```bash
javac AtomicBoundedCounterDemo.java
java AtomicBoundedCounterDemo
```

```text
afterCapped = 10
beforeDecrease = 10
afterDecrease = 6
afterMax = 9
```

Correctness **depends on invariants**. With `current + delta`, if `int` overflow can occur before `Math.min` executes, clamping via `Math.min(max, current + delta)` **is insufficient**. You must check for overflow or use a wider type and `Math.addExact`, unless inputs are proven to stay within a safe range.

### 6.1. Wanting to know whether the operation succeeded?

`updateAndGet` returns the **new state**, yet sometimes the new state does not tell you "whether this request was accepted or rejected".

For instance, with inventory at `0` units: `current > 0 ? current - 1 : current` keeps `0`. Two calls can both return `0`, where one just sold the last unit and the other sold nothing. If a per-request business outcome is needed, use:

- A `compareAndSet` loop designed to return an **explicit success/failure status** once CAS succeeds.
- An `AtomicReference` holding full immutable state/metadata and determining the outcome per contract.
- A lock or transaction when updating multiple variables or out-of-JVM state.

**Do not emit a "sold item" event inside the lambda**; the lambda can be invoked again under contention and cause duplicate side effects.

## 7. CAS mechanism: why can the callback run multiple times?

The implementation can use a **compare-and-set (CAS)** loop:

```text
read current
     |
calculate new = f(current)
     |
CAS(current, new) --------------+
     |                          |
     | success                  | failure (other thread changed state)
     v                          v
  return old/new             read latest value
                                |
                                +-- evaluate f(latest) again
```

This is a **conceptual model** for understanding behavior. The JDK may optimize the loop, use `weakCompareAndSetVolatile` internally, and avoid recomputation if the read value has not changed; do not rely on a specific invocation count as a contract.

The Oracle Javadoc states clearly: **the update function should be side-effect-free because it may be reapplied when attempted updates fail due to contention among threads**.

Therefore **do not** write:

```java
counter.updateAndGet(current -> {
    sendPaymentRequest();    // WRONG: may execute multiple times
    return current + 1;
});
```

*Snippet is an illustrative anti-pattern; `counter` and `sendPaymentRequest` are undefined. Do not run in production.*

Or:

```java
counter.accumulateAndGet(delta, (current, amount) -> {
    auditLog.append("charged"); // WRONG: no exactly-once guarantee
    return current + amount;
});
```

*Anti-pattern snippet, not a standalone program.*

A valid function computes **a result solely from its arguments and immutable data**:

```java
counter.accumulateAndGet(delta,
        (current, amount) -> current + amount);
```

*Snippet assumes `counter` and `delta` are already declared.*

If the update succeeds and you need to send a notification, perform the side effect **after the operation returns**, while still accounting for failure modes (process crash between update and notification, caller retries, idempotency requirements). An in-memory atomic variable does not form a transaction with external systems.

## 8. Demo testing CAS retry deterministically with two synchronized threads

You can prove **the function is recomputed** by orchestrating intentional contention:

1. Thread A enters the first lambda evaluation, reads `current = 0`, and pauses.
2. Thread B atomically writes the value `10`.
3. Thread A resumes: CAS expecting `0` fails because the state changed to `10`.
4. The update loop re-evaluates the function on the new value and ends at `11`.

In this test, a counter recording **how many times the callback was invoked** is intentional test instrumentation; in real production code, such side effects **must not** be placed in the update function.

Save `AtomicRetryUnderContentionDemo.java`:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicRetryUnderContentionDemo {
    private static void await(CountDownLatch latch) {
        try {
            latch.await();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }

    public static void main(String[] args)
            throws InterruptedException {

        AtomicInteger state = new AtomicInteger(0);
        AtomicInteger evaluations = new AtomicInteger();

        CountDownLatch firstCall = new CountDownLatch(1);
        CountDownLatch changed = new CountDownLatch(1);

        Thread updater = new Thread(() ->
                state.updateAndGet(current -> {
                    int n = evaluations.incrementAndGet();

                    if (n == 1) {
                        firstCall.countDown();
                        await(changed);
                    }

                    return current + 1;
                }));

        Thread interferer = new Thread(() -> {
            await(firstCall);
            state.set(10);
            changed.countDown();
        });

        updater.start();
        interferer.start();

        updater.join();
        interferer.join();

        System.out.println("final = " + state.get());
        System.out.println("lambdaInvokedAgain = " +
                (evaluations.get() > 1));
    }
}
```

```bash
javac AtomicRetryUnderContentionDemo.java
java AtomicRetryUnderContentionDemo
```

```text
final = 11
lambdaInvokedAgain = true
```

**Significance:** one call to `updateAndGet` does not mean **one call to the lambda**. Any I/O, message sending, non-idempotent ID generation, or external state mutation inside the lambda risks executing more than once.

A pure computation function:

```java
current -> current + 1
```

can be re-evaluated any number of times and retain the exact same meaning for **each `current` value it receives**.

### 8.1. Side-effect-free differs from "cannot allocate objects"

A lambda `AtomicReference.updateAndGet(old -> new State(...))` can **create a new immutable object** and still be side-effect-free in application terms: it does not mutate any published object or perform I/O. If CAS fails, the intermediate object can be discarded and the lambda re-runs; that allocation cost is acceptable when immutable state is needed.

**Do not** mutate a `List`/`Map` already shared across threads inside the lambda and return that same object; CAS only guards the **reference**, without rolling back mutations already made.

## 9. `AtomicReference<V>` with a multi-field immutable state

`AtomicInteger`/`AtomicLong` guard **one primitive value**. When two or more fields must change together under an invariant, place them in **an immutable object** and use `AtomicReference<State>` to swap **the entire state** in a single CAS.

Save `AtomicReferenceStateDemo.java`:

```java
import java.util.concurrent.atomic.AtomicReference;

public class AtomicReferenceStateDemo {
    record AccountState(long balance, int revision) {
    }

    public static void main(String[] args) {
        AtomicReference<AccountState> account =
                new AtomicReference<>(
                        new AccountState(100L, 0));

        AccountState previous = account.getAndUpdate(
                state -> new AccountState(
                        state.balance() - 25L,
                        state.revision() + 1));

        AccountState updated = account.accumulateAndGet(
                new AccountState(10L, 0),
                (current, deposit) -> new AccountState(
                        current.balance() + deposit.balance(),
                        current.revision() + 1));

        System.out.println("previous = " + previous);
        System.out.println("updated = " + updated);
        System.out.println("final = " + account.get());
    }
}
```

```bash
javac AtomicReferenceStateDemo.java
java AtomicReferenceStateDemo
```

```text
previous = AccountState[balance=100, revision=0]
updated = AccountState[balance=85, revision=2]
final = AccountState[balance=85, revision=2]
```

This style guarantees a reader calling `account.get()` receives a **balance + revision pair from the same published state**, never a new balance mixed with an old revision from two independent atomics.

**Important:** the object must be genuinely immutable in all relevant fields. A Java `record` has `final` fields, yet if the record holds a mutable `ArrayList` or another object with mutable state, that record is only **shallowly immutable**; internal mutation can still happen outside CAS. Use immutable structures or defensive copies where needed.

**Do not mistake this for a multi-account money transfer system**: CAS on one `AtomicReference` ensures atomic updates of **one reference within one process**, not a transaction across two accounts, two processes, or a database. Enforce balance rules and persistence at the appropriate business layer.

## 10. Updating lists by creating an immutable copy

A common bug with `AtomicReference<List<T>>`:

```java
ref.updateAndGet(list -> {
    list.add("A");     // WRONG if list is shared
    return list;
});
```

*Counterexample snippet: if the callback runs multiple times, the list can be modified multiple times; CAS does not protect mutations of `list`.*

Instead, treat the old state as read-only input, build a **new** list, and swap the reference to an immutable list:

Save `AtomicReferenceListDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

public class AtomicReferenceListDemo {
    public static void main(String[] args) {
        AtomicReference<List<String>> state =
                new AtomicReference<>(List.of());

        List<String> afterOne = state.updateAndGet(old -> {
            List<String> next = new ArrayList<>(old);
            next.add("A");
            return List.copyOf(next);
        });

        List<String> afterMore = state.accumulateAndGet(
                List.of("B", "C"),
                (old, incoming) -> {
                    List<String> next = new ArrayList<>(old);
                    next.addAll(incoming);
                    return List.copyOf(next);
                });

        System.out.println("afterOne = " + afterOne);
        System.out.println("afterMore = " + afterMore);
        System.out.println("sameFinal = " +
                state.get().equals(afterMore));
    }
}
```

```bash
javac AtomicReferenceListDemo.java
java AtomicReferenceListDemo
```

```text
afterOne = [A]
afterMore = [A, B, C]
sameFinal = true
```

Here each CAS retry only creates a **fresh local copy**, never touching a shared list. Once CAS succeeds, the state is an **unmodifiable** list per the `List.copyOf` contract. `List.copyOf` disallows `null` elements and does not make mutable objects inside the list immutable.

**Performance limitation:** copying the entire list on every update costs $O(n)$. If the list is very large, written continuously, or appended to by many threads, this may not be the right structure. Consider a concurrent queue, persistent immutable structures, or batching depending on the problem; do not use CAS-loop list copying as a universal collection solution.

## 11. `AtomicReference` allows null — yet lambdas must handle it

Unlike `ConcurrentHashMap`, which rejects `null` values, `AtomicReference<V>` can hold `null` as a valid state. If a lambda calls a method on `current` without checking for `null`, it can throw `NullPointerException`.

Save `AtomicReferenceNullDemo.java`:

```java
import java.util.concurrent.atomic.AtomicReference;

public class AtomicReferenceNullDemo {
    public static void main(String[] args) {
        AtomicReference<String> status =
                new AtomicReference<>(null);

        String initialized = status.updateAndGet(
                previous ->
                        previous == null ? "READY" : previous);

        String old = status.getAndUpdate(
                String::toLowerCase);

        String extended = status.accumulateAndGet(
                "!", String::concat);

        System.out.println("initialized = " + initialized);
        System.out.println("old = " + old);
        System.out.println("extended = " + extended);
        System.out.println("final = " + status.get());
    }
}
```

```bash
javac AtomicReferenceNullDemo.java
java AtomicReferenceNullDemo
```

```text
initialized = READY
old = READY
extended = ready!
final = ready!
```

If a callback returns `null`, `AtomicReference` can update to `null`. That may be a valid contract meaning "no value", provided you account for how other threads read it and guard against `null`.

A `null` from an atomic reference does not mean "failed future" or "missing map key"; it is the current value of the reference itself and must be interpreted according to the domain.

## 12. Atomic arrays: `AtomicIntegerArray` and `AtomicReferenceArray`

When many independent slots are needed, atomic array classes provide overloads taking an **index**:

- `getAndUpdate(index, operator)` / `updateAndGet(index, operator)`.
- `getAndAccumulate(index, x, operator)` / `accumulateAndGet(index, x, operator)`.
- `get(index)`, `set(index,value)`, `compareAndSet(index,expected,update)`.

Each update protects **a single slot**. It **does not** turn updates across two different indices into one transaction.

Save `AtomicArrayVariantsDemo.java`:

```java
import java.util.concurrent.atomic.AtomicIntegerArray;
import java.util.concurrent.atomic.AtomicReferenceArray;

public class AtomicArrayVariantsDemo {
    public static void main(String[] args) {
        AtomicIntegerArray numbers =
                new AtomicIntegerArray(3);

        int oldAtOne = numbers.getAndUpdate(
                1, current -> current + 5);

        int afterAccumulate = numbers.accumulateAndGet(
                1, 7, Integer::sum);

        numbers.updateAndGet(
                2, current -> current + 3);

        int previousAtTwo = numbers.getAndAccumulate(
                2, 2, (current, x) -> current * x);

        AtomicReferenceArray<String> labels =
                new AtomicReferenceArray<>(
                        new String[]{"a", "b"});

        String first = labels.updateAndGet(
                0, String::toUpperCase);
        String second = labels.accumulateAndGet(
                1, "!", String::concat);

        System.out.println("oldAtOne = " + oldAtOne);
        System.out.println("afterAccumulate = " +
                afterAccumulate);
        System.out.println("previousAtTwo = " +
                previousAtTwo);
        System.out.println("values = [" +
                numbers.get(0) + ", " +
                numbers.get(1) + ", " +
                numbers.get(2) + "]");
        System.out.println("referenceValues = [" +
                first + ", " + second + "]");
    }
}
```

```bash
javac AtomicArrayVariantsDemo.java
java AtomicArrayVariantsDemo
```

```text
oldAtOne = 0
afterAccumulate = 12
previousAtTwo = 3
values = [0, 12, 6]
referenceValues = [A, b!]
```

Indices run from `0` to `length()-1`. Out-of-bounds access throws `IndexOutOfBoundsException`. Just like regular `AtomicReference`, `AtomicReferenceArray` protects **swapping the reference at a single slot**, not mutable objects pointed to by that slot.

**Choosing types:** if you need a long array where each element is updated atomically, an atomic array makes sense; if you need an invariant spanning all indices, consider immutable aggregate state, locks, or a better-suited structure.

## 13. `AtomicIntegerFieldUpdater`: updating a volatile field in an object

You do not always need to wrap every counter in an `AtomicInteger` object. `AtomicIntegerFieldUpdater<T>` provides atomic updates to an accessible `volatile int` field in an object of the target class.

Important requirements:

- The target field must have the right type (e.g., `volatile int` for `AtomicIntegerFieldUpdater`).
- It cannot be an arbitrary non-volatile field or wrong data type.
- Java access controls still apply; calling `newUpdater(...)` can fail if the field does not exist, has invalid modifiers, or lacks visibility.
- The updater's updates apply to **the field on the passed-in object**, not an updater object storing its own counter.
- The callback function must still be side-effect-free and may be recomputed under contention.

Save `AtomicFieldUpdaterDemo.java`:

```java
import java.util.concurrent.atomic.AtomicIntegerFieldUpdater;

public class AtomicFieldUpdaterDemo {
    static class Holder {
        volatile int count;
    }

    private static final AtomicIntegerFieldUpdater<Holder>
            COUNT = AtomicIntegerFieldUpdater.newUpdater(
                    Holder.class, "count");

    public static void main(String[] args) {
        Holder holder = new Holder();

        int previous = COUNT.getAndUpdate(
                holder, current -> current + 2);

        int updated = COUNT.accumulateAndGet(
                holder, 5, Integer::sum);

        System.out.println("previous = " + previous);
        System.out.println("updated = " + updated);
        System.out.println("fieldValue = " + holder.count);
    }
}
```

```bash
javac AtomicFieldUpdaterDemo.java
java AtomicFieldUpdaterDemo
```

```text
previous = 0
updated = 7
fieldValue = 7
```

Analogous classes exist such as `AtomicLongFieldUpdater` and `AtomicReferenceFieldUpdater`, with corresponding field modifier and type requirements.

### 13.1. When should you avoid field updaters?

`AtomicFieldUpdater` imposes constraints on fields, access rights, and object layout details. Without a clear reason involving memory footprint or object-model compatibility, using `AtomicInteger`/`AtomicReference` is usually more straightforward. In newer codebases needing fine-grained access modes or field updates via `VarHandle`, `VarHandle` has been the modern API since Java 9; however, do not rewrite everything to `VarHandle` if only these four common update operations are needed.

## 14. Multiple threads updating a shared AtomicInteger

To prove **no lost updates**, run multiple threads, each updating 1,000 times, and await completion of all tasks before reading the result. This is a correctness test, not a speed benchmark.

Save `AtomicConcurrentCounterDemo.java`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

public class AtomicConcurrentCounterDemo {
    public static void main(String[] args) {
        AtomicInteger counter = new AtomicInteger();
        ExecutorService executor =
                Executors.newFixedThreadPool(4);

        try {
            CompletableFuture<?>[] tasks =
                    IntStream.range(0, 4)
                    .mapToObj(worker -> CompletableFuture.runAsync(
                            () -> {
                                for (int i = 0; i < 1_000; i++) {
                                    counter.updateAndGet(
                                            old -> old + 1);
                                }
                            }, executor))
                    .toArray(CompletableFuture<?>[]::new);

            CompletableFuture.allOf(tasks).join();

            System.out.println("expected = 4000");
            System.out.println("actual = " + counter.get());
            System.out.println("correct = " +
                    (counter.get() == 4_000));
        } finally {
            executor.shutdown();
        }
    }
}
```

```bash
javac AtomicConcurrentCounterDemo.java
java AtomicConcurrentCounterDemo
```

```text
expected = 4000
actual = 4000
correct = true
```

Here the final result is 4000 because adding 1 is an atomic update on a single variable and **all writers finished before the assertion**. It does not depend on how threads interleave.

**Do not infer from this test that `updateAndGet` is always optimal for counters.** If business logic only increments by 1, `incrementAndGet` is shorter; if only high-throughput summation across many threads is needed, `LongAdder` may deliver better throughput under contention, though `sum()` has different semantics during updates. See Section 18.

## 15. Preserving multi-field invariants with AtomicReference

A multi-field example is inventory consisting of:

- `available`: remaining quantity.
- `sold`: quantity sold.

Suppose the system starts with 3 units and only decrements `available` when `available > 0`. To preserve the invariant `available + sold == 3`, place both in **the same record** and update the entire state via `AtomicReference.updateAndGet`.

Save `AtomicInventoryInvariantDemo.java`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;
import java.util.stream.IntStream;

public class AtomicInventoryInvariantDemo {
    record Stock(int available, int sold) {
    }

    public static void main(String[] args) {
        AtomicReference<Stock> inventory =
                new AtomicReference<>(new Stock(3, 0));

        ExecutorService executor =
                Executors.newFixedThreadPool(3);

        try {
            CompletableFuture<?>[] requests =
                    IntStream.range(0, 5)
                    .mapToObj(i -> CompletableFuture.runAsync(
                            () -> inventory.updateAndGet(
                                    current ->
                                            current.available() > 0
                                            ? new Stock(
                                                    current.available() - 1,
                                                    current.sold() + 1)
                                            : current),
                            executor))
                    .toArray(CompletableFuture<?>[]::new);

            CompletableFuture.allOf(requests).join();

            Stock result = inventory.get();

            System.out.println("state = " + result);
            System.out.println("invariant = " +
                    (result.available() + result.sold() == 3));
            System.out.println("nonNegative = " +
                    (result.available() >= 0));
        } finally {
            executor.shutdown();
        }
    }
}
```

```bash
javac AtomicInventoryInvariantDemo.java
java AtomicInventoryInvariantDemo
```

```text
state = Stock[available=0, sold=3]
invariant = true
nonNegative = true
```

5 requests contend for 3 units; **only three units are deducted from state**, and the remaining two requests leave state at 0. However, this example **does not return per-request success status**, does not persist orders, and provides no persistence or distributed transactions. In a real sales system, you must design how each request gets its result and coordinate with the database/orders.

**Do not place `chargeCreditCard()` inside the update lambda**: due to CAS retries, one request could be charged multiple times for a single state update. Separate recording the sale decision from external-system interactions into an explicit transactional/idempotent workflow.

## 16. Overflow and exceptions in update functions

`AtomicInteger` and `AtomicLong` have finite numeric ranges. If an update function computes `current + 1` on an `int` at `Integer.MAX_VALUE`, Java wraps around to `Integer.MIN_VALUE` per integer rules.

`AtomicInteger` performs updates atomically, **without automatically checking for overflow**.

If business logic forbids overflow, use `Math.addExact`/`Math.multiplyExact` in the updater (or a wider-range check) to throw an exception rather than storing a wrapped value.

Save `AtomicOverflowDemo.java`:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicOverflowDemo {
    public static void main(String[] args) {
        AtomicInteger wrapping =
                new AtomicInteger(Integer.MAX_VALUE);

        int wrapped = wrapping.updateAndGet(
                current -> current + 1);

        AtomicInteger checked =
                new AtomicInteger(Integer.MAX_VALUE);

        try {
            checked.accumulateAndGet(
                    1, Math::addExact);
            System.out.println("unexpected");
        } catch (ArithmeticException e) {
            System.out.println("checkedRejected = true");
        }

        System.out.println("wrapped = " + wrapped);
        System.out.println("checkedValue = " + checked.get());
    }
}
```

```bash
javac AtomicOverflowDemo.java
java AtomicOverflowDemo
```

```text
checkedRejected = true
wrapped = -2147483648
checkedValue = 2147483647
```

In this single-threaded example with no concurrent writers, the exception occurs **before the update**, so `checked` retains `Integer.MAX_VALUE`. However, when other threads exist, do not assume that after an exception "nobody modified the state": another thread could still update the `AtomicInteger` concurrently.

### 16.1. What if the lambda throws an exception?

If the update function throws, **that update attempt** produces no new value from the function. The exception propagates to the caller (wrapped or unwrapped depending on the application call path). Never swallow the exception and pretend the update succeeded.

Save `AtomicUpdateExceptionDemo.java`:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicUpdateExceptionDemo {
    public static void main(String[] args) {
        AtomicInteger value = new AtomicInteger(3);

        try {
            value.updateAndGet(current -> {
                if (current >= 3) {
                    throw new IllegalArgumentException(
                            "limit reached");
                }
                return current + 1;
            });
            System.out.println("unexpected");
        } catch (IllegalArgumentException e) {
            System.out.println("rejected = true");
        }

        System.out.println("afterRejected = " + value.get());

        int afterValid = value.updateAndGet(
                current -> current - 1);

        System.out.println("afterValid = " + afterValid);
    }
}
```

```bash
javac AtomicUpdateExceptionDemo.java
java AtomicUpdateExceptionDemo
```

```text
rejected = true
afterRejected = 3
afterValid = 2
```

In production call paths, log the cause at the authorized layer and return an appropriate domain error. Never turn a callback exception into another side effect inside the CAS loop and ignore it.

## 17. A single atomic update does not make a whole workflow atomic

An `AtomicInteger` guarantees atomicity for updating **a single value**; it does not create atomicity for:

- Two separate `AtomicInteger` instances.
- Two different slots in an `AtomicIntegerArray`.
- An `AtomicReference` update and a database transaction.
- An atomic counter and a sent network request.
- Updating a mutable object sitting behind an `AtomicReference`.
- A multi-step workflow with unguarded check rules and separated side effects.

Wrong example:

```java
if (balance.get() >= amount) {
    balance.addAndGet(-amount);
}
```

*This is an anti-pattern snippet: `balance` and `amount` would need to be declared. Check and update are two separate operations, so multiple threads can both read sufficient balance and both deduct.*

**How to fix** for a single numeric state: place the condition right inside the `updateAndGet` callback to uphold the state invariant and design a way to signal success; or write a CAS loop returning a valid outcome when the operation is accepted only if balance suffices. If business logic needs multiple fields/results, use immutable state inside one `AtomicReference`; if multiple accounts or a database are involved, use a transaction or appropriate synchronization mechanism.

### 17.1. CAS retry and visibility

Per current Java API documentation, these methods have **memory effects like `VarHandle.compareAndSet`**. That includes the update/observation guarantees appropriate for CAS on that atomic variable itself.

Do not describe every state read as an application-wide transactional snapshot. Thread safety at the atomic-variable level **does not imply** safety when accessing dozens of mutable objects captured by the lambda.

### 17.2. Reference equality and ABA

`AtomicReference.compareAndSet(expected,newValue)` compares **reference identity** for the expected state; functional update methods may use CAS internally. In some lock-free algorithms, the **ABA** phenomenon occurs when state changes `A→B→A`, making a reference-only CAS believe nothing changed.

`AtomicStampedReference` and `AtomicMarkableReference` are current APIs for handling cases needing versions or marks, though **that does not mean every `AtomicReference.updateAndGet` must use a stamped reference**. Use those primitives only when designing an algorithm with a specific ABA risk, and verify invariants with tests.

In the `AccountState(balance, revision)` immutable record example, `revision` is stored in the state to illustrate data; it does not automatically replace every ABA-prevention mechanism in a specialized CAS algorithm.

## 18. Choosing between AtomicInteger, AtomicLong, AtomicReference, and LongAdder

| Need | Type/API to consider | Why |
| --- | --- | --- |
| An `int` counter with custom logic | `AtomicInteger.updateAndGet` / `accumulateAndGet` | Atomically updates a scalar |
| A `long` counter with custom logic | `AtomicLong` | Wider numeric range |
| Only incrementing/decrementing by 1 or a delta | `incrementAndGet` / `getAndAdd` | Simpler intent, no lambda needed |
| An invariant spanning a few fields | `AtomicReference<ImmutableState>` | Replaces entire state in one CAS |
| Many independent slots | `AtomicIntegerArray`/`AtomicReferenceArray` | Per-index atomicity |
| A `volatile` field in an existing object | `Atomic*FieldUpdater` | Avoids wrapper object, must meet constraints |
| High-contention stats counter, no need for updated value per op | `LongAdder` | Can reduce contention |
| Associative/commutative accumulation with identity | `LongAccumulator` | Specialized accumulation API |
| Multiple values sharing a business transaction | Lock/DB transaction/aggregate state | One atomic scalar is insufficient |

**Different guarantees:**

- `AtomicLong.addAndGet` returns the **exact new value** of the operation at the point of the atomic update.
- `LongAdder.add` returns `void`; `LongAdder.sum()` **is not an atomic snapshot** while threads are updating. It suits throughput-oriented statistics rather than fully replacing `AtomicLong` for algorithms needing `compareAndSet`, before/after values of an individual update, or update-coupled conditions.
- `LongAccumulator.accumulate(x)` accumulates using a function and identity, readable via `get()`; its algebraic and snapshot conditions differ from `AtomicLong` functional updates. Do not use it when results depend on a specific operation order.
- `AtomicReference` is convenient for maintaining consistency of small/immutable state, though each retry may allocate more objects and increase contention if state is large.

### 18.1. Example comparing results with no writers running

Save `AtomicVsLongAdderDemo.java`:

```java
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;
import java.util.concurrent.atomic.LongAccumulator;

public class AtomicVsLongAdderDemo {
    public static void main(String[] args) {
        AtomicLong exact = new AtomicLong();
        LongAdder statistics = new LongAdder();
        LongAccumulator maximum = new LongAccumulator(
                Long::max, Long.MIN_VALUE);

        for (int i = 1; i <= 1_000; i++) {
            exact.accumulateAndGet(1L, Long::sum);
            statistics.add(1L);
        }

        maximum.accumulate(5L);
        maximum.accumulate(30L);
        maximum.accumulate(12L);

        System.out.println("atomic = " + exact.get());
        System.out.println("adder = " + statistics.sum());
        System.out.println("max = " + maximum.get());
        System.out.println("sameSum = " +
                (exact.get() == statistics.sum()));
    }
}
```

```bash
javac AtomicVsLongAdderDemo.java
java AtomicVsLongAdderDemo
```

```text
atomic = 1000
adder = 1000
max = 30
sameSum = true
```

In this test without concurrent writers, both sums match. Do not infer identical latency or that `LongAdder.sum()` provides an atomic snapshot while other threads continue incrementing. To compare performance, benchmark on a real workload with representative thread counts, contention, and CPU environment.

## 19. Choosing the method based on what the caller needs

Quick questions:

- "Do I need the **value before the change**?" → `getAndUpdate` or `getAndAccumulate`.
- "Do I need the **value just written**?" → `updateAndGet` or `accumulateAndGet`.
- "Do I have **only one current value** to recompute?" → unary update.
- "Do I have a **new argument `x`** to fold into the operation?" → binary accumulate.
- "Am I only adding a constant?" → `getAndAdd` / `addAndGet` is usually clearer.
- "Do I need multiple fields always consistent?" → `AtomicReference<ImmutableState>` or an appropriate synchronization mechanism.
- "Must I call a network/API during the update?" → **do not place inside the CAS callback**; design workflow/idempotency outside the lambda.
- "Do I need to know whether a request was accepted?" → do not deduce from post-update state when multiple cases yield the same value; return an explicit business result.

### 19.1. Trap with non-commutative functions

A function like `(current,x) -> current - x` works with `accumulateAndGet`, because each successful CAS establishes a serialized update step on a single atomic variable. However, if two threads concurrently call `accumulateAndGet(2, subtract)` and `accumulateAndGet(5, subtract)`, the order in which CAS succeeds is not determined by call order in source code.

With simple addition/subtraction, the final number may happen to match, yet with string concatenation, state merging, order-dependent multiply-add, or other non-commutative rules, the outcome can vary.

**Do not extrapolate from this behavior to conclude `ConcurrentHashMap.reduce` reducers can be non-associative/non-commutative.** Bulk parallel reductions are a different API family with distinct algebraic requirements because branches can be split and combined in a tree.

## 20. Testing strategy: verifying correctness without depending on timing

A solid test suite for atomic functional updates should cover:

1. **Old/new return values**: with the same function, verify `getAndUpdate` returns the old state and `updateAndGet` returns the new state.
2. **Argument order**: accumulators must compute from `(current,x)`, not `(x,current)`.
3. **Boundary cases**: zero, negative numbers, max/min bounds, overflow.
4. **Rejecting functions**: when the lambda throws an exception, no new value from that attempt is written.
5. **Contention**: multiple threads updating concurrently; await completion of all before asserting the final result.
6. **CAS retry**: orchestrated with latches; verify the callback can re-run without performing I/O.
7. **Immutable state reference**: all fields within a state preserve the invariant.
8. **Atomic arrays**: valid indices, out-of-bounds errors, per-slot updates.
9. **Field updaters**: `volatile` field, valid access level, and failure when the field violates contract.
10. **Null values**: `AtomicReference` can hold `null`; lambdas must handle it if the domain permits `null`.
11. **LongAdder**: after writers stop, sum is exact; do not assert atomic snapshots while writers are incrementing.
12. **No external side effects**: callbacks never send emails, create orders, or update external systems.
13. **No exact lambda count assumptions**: except in a deliberately controlled retry test, never assume the callback runs exactly once.
14. **Memory and performance**: measure contention, allocation, and throughput separately; correctness tests are not benchmarks.

**Do not use `Thread.sleep` to try to force contention** and rely on thread ordering. Example `AtomicRetryUnderContentionDemo` uses `CountDownLatch` to create the exact CAS boundary; `AtomicConcurrentCounterDemo` awaits all tasks via `CompletableFuture.allOf` before checking.

### 20.1. Practice exercises

**Exercise 1 — Return values.** Initialize `AtomicInteger(7)`, call `getAndUpdate(v->v*2)`, then `accumulateAndGet(5,Integer::sum)`. Print the old and new values.

**Exercise 2 — Cap.** Given a maximum quota of 10, write `updateAndGet` to add 5 without exceeding 10; explain how to avoid overflow when `current` is near `Integer.MAX_VALUE`.

**Exercise 3 — Functional accumulator.** Explain why `accumulateAndGet(3,(current,x)->current*10+x)` on value 10 yields 103. If arguments are swapped, what wrong result occurs?

**Exercise 4 — Retry hazard.** If an update is invoked once yet the lambda evaluates twice due to a CAS failure, what happens to `sendEmail()` inside the lambda? Describe how to separate side effects.

**Exercise 5 — Immutable state.** Given record `State(int available, int sold)`, use `AtomicReference` to move 1 unit from `available` to `sold` if stock remains, keeping the total invariant constant.

**Exercise 6 — Atomic arrays.** Use a 3-slot `AtomicIntegerArray`; increment slot 1 by 5 and then add 7 with `accumulateAndGet`. Prove slots 0 and 2 remain unchanged.

**Exercise 7 — LongAdder.** With 10 threads updating a counter many times, when should you choose `LongAdder` over `AtomicLong`? If the algorithm must return the new number after every update, is it a full semantic replacement?

### 20.2. Java solution for Exercise 1

Save `AtomicPractice.java`:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class AtomicPractice {
    public static void main(String[] args) {
        AtomicInteger value = new AtomicInteger(7);

        int before = value.getAndUpdate(
                current -> current * 2);

        int after = value.accumulateAndGet(
                5, Integer::sum);

        AtomicReference<String> status =
                new AtomicReference<>("PENDING");

        String updatedStatus = status.updateAndGet(
                current -> "READY");

        System.out.println("before = " + before);
        System.out.println("after = " + after);
        System.out.println("final = " + value.get());
        System.out.println("status = " + updatedStatus);
    }
}
```

```bash
javac AtomicPractice.java
java AtomicPractice
```

```text
before = 7
after = 19
final = 19
status = READY
```

For Exercise 2 solution, see `AtomicBoundedCounterDemo` plus the overflow notes. For Exercise 3, see `AtomicAccumulateOrderDemo`. For Exercise 4, see `AtomicRetryUnderContentionDemo`. For Exercise 5, see `AtomicInventoryInvariantDemo`. For Exercise 6, see `AtomicArrayVariantsDemo`. For Exercise 7, see `AtomicVsLongAdderDemo`.

## 21. Common mistakes and how to prevent them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `getAndUpdate` returns the new value | Caller receives old number and miscalculates | Read names carefully: `getAnd...` returns old |
| Thinking `updateAndGet` returns the old value | Broken delta logic | Verify return semantics |
| Swapping `(current,x)` to `(x,current)` | Wrong subtraction, concatenation, ordered updates | `current` is always the first argument |
| Putting email/I/O inside the lambda | May run multiple times on CAS retries | Side-effect-free function; I/O outside CAS |
| Mutating the old object in `AtomicReference` | State may already be changed before CAS succeeds | Build a new immutable state |
| Thinking CAS on reference protects mutable fields behind it | Races on mutable objects | Use deep immutability or synchronization |
| Using `volatile int++` instead of `AtomicInteger` | Lost increments | `incrementAndGet`/`updateAndGet` |
| Thinking `updateAndGet` protects two independent `AtomicInteger`s | Multi-variable invariant can still be torn | Single immutable aggregate or lock/transaction |
| Using `Math.min(max, current+delta)` when overflow is possible | Can wrap negative before clamping | Check overflow / `Math.addExact` |
| Swallowing exceptions in operator and returning arbitrary state | Masks business errors | Propagate errors or define transparent fallback contract |
| Assuming lambda runs exactly once | Duplicate side effects or wrong metrics | No side effects in updaters |
| Using `AtomicReference<List>` and calling `list.add` | Mutation outside CAS, races | Copy locally and publish immutable list |
| Treating `getAndUpdate` as a database transaction | Only atomic inside the JVM | Transactions at storage/DB layer |
| Using CAS when needing to know if a sale request was accepted | New state value may not distinguish outcomes | Design explicit outcome and valid CAS loop |
| Treating `AtomicInteger` increment and `LongAdder.add` as having identical semantics | `LongAdder` returns no updated value, `sum` is no atomic snapshot | Pick according to contract |
| Passing non-commutative custom functions into bulk parallel reduction | Results depend on grouping | Distinguish parallel reduction from atomic accumulator |
| Benchmarking once with `System.nanoTime` and claiming speedup | Skewed by JIT, scheduling, machine load | Warmup, JMH, representative workloads |
| Forgetting to handle `null` in `AtomicReference` | NPE when callback accesses `null` | Clear initialization policy |
| Using `FieldUpdater` on a non-volatile field | Updater initialization fails | Follow type/volatile/access contract |

## 22. Production code-review checklist

- Is the value I need returned **before** or **after** the update?
- Is this a unary update or an accumulate with argument `x`?
- Am I using the right `(current,x)` order?
- Are any variables/mutable objects captured into the lambda while other threads can modify them?
- Is the lambda completely side-effect-free? Does it perform I/O, uncontrolled randomness, sequence generation, event-counting logs, or shared-state mutation?
- If CAS retries 10 times, is evaluating the lambda 10 times still safe?
- Do I need to return the **accepted/rejected status** of this specific request rather than just the new state?
- Have I avoided separate read-check-write sequences on contended invariants?
- Could overflow or out-of-range values slip past the operator?
- With `AtomicReference`, is the new state truly immutable rather than shallowly immutable?
- If multiple fields are related, do they reside in one atomically published state?
- With arrays, do I understand atomicity is **per index**, not across the whole array?
- With field updaters, does the target field have the right `volatile` modifier and access level?
- When an exception occurs in an updater, does the code report an error instead of faking success?
- Have I tested contention using latches/barriers and asserted after writers finish?
- If using `LongAdder` or `LongAccumulator`, do I understand snapshot/ordering and return semantics differ from `AtomicLong`?
- If a database/network is involved, are transaction/idempotency boundaries clearly defined?
- Have I chosen current Java APIs and avoided legacy knowledge?

## 23. Current Oracle Java documentation

- `AtomicInteger` — `getAndUpdate`, `updateAndGet`, `getAndAccumulate`, `accumulateAndGet`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html
- `AtomicLong` — `long` variants: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html
- `AtomicReference` — reference variants: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html
- `AtomicIntegerArray` — per-index updates: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicIntegerArray.html
- `AtomicReferenceArray` — reference array: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicReferenceArray.html
- `AtomicIntegerFieldUpdater` — updating `volatile` fields: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicIntegerFieldUpdater.html
- `AtomicReferenceFieldUpdater` — reference field updater: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicReferenceFieldUpdater.html
- `LongAdder` — contended counter: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html
- `LongAccumulator` — accumulator with identity: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/LongAccumulator.html
- `VarHandle` — memory effects and `compareAndSet`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/VarHandle.html

**Summary:** `getAndUpdate` and `getAndAccumulate` return the **old state**, whereas `updateAndGet` and `accumulateAndGet` return the **new state**. `accumulatorFunction(current,x)` receives **`current` first, `x` second**. Updates are performed atomically on a single managed variable/slot/field, yet **the lambda may be recomputed under contention**, so it must be side-effect-free and never mutate shared objects. When a problem spans multiple fields, you need a single immutable state or an appropriate transaction mechanism. Choose `AtomicInteger`/`AtomicLong`/`AtomicReference` or `LongAdder` based on the **actual business guarantees required**, not merely the word "atomic".