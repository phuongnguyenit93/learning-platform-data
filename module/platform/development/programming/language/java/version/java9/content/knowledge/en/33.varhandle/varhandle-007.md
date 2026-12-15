# `compareAndSet()`, `compareAndExchange()`, and the Observed Value

`VarHandle` provides atomic access modes to read, write, and update variables without writing a separate atomic class for each field. Two commonly used operations are `compareAndSet(expected, newValue)` and `compareAndExchange(expected, newValue)`. Both perform an atomic compare-and-update: writing the new value only when the current value equals the expected value.

The key difference lies in the return value. `compareAndSet()` returns a `boolean` indicating whether the update succeeded. `compareAndExchange()` returns the *witness value*—the value observed by the atomic operation at the exact moment of comparison. This value reveals why the exchange failed and often makes lock-free update loops clearer to write.

These APIs have existed since Java 9 and remain the current standard APIs. This article focuses on the semantics of both operations, how to interpret the witness value, memory ordering, common mistakes, and how to choose the right operation.

## 1. What is VarHandle?

`VarHandle` is a strongly typed reference to a variable or a group of variables sharing the same access structure. It can point to:

- An instance field of a class.
- A `static` field of a class.
- An element in an array.
- Certain data structures accessed through appropriate coordinates.

Each `VarHandle` has a variable type (`varType`) and a list of coordinate types (`coordinateTypes`). For example, a handle to an instance field requires the object holding the field as a coordinate; a handle to a static field requires no object coordinate.

Unlike calling ordinary getters/setters, `VarHandle` lets you select an access mode per operation: plain, opaque, acquire, release, volatile, or atomic update. Access modes determine the atomicity and memory ordering rules of that operation.

Example of creating a handle to a `static` `int` field:

```java
VarHandle VALUE = MethodHandles.lookup().findStaticVarHandle(
        Counter.class, "value", int.class
);
```

Looking up a handle is subject to `MethodHandles.Lookup` access permission checks. If the field is not accessible via the current lookup, lookup can fail with `IllegalAccessException`; if the field name or type is incorrect, `NoSuchFieldException` may be thrown.

## 2. How compare-and-set works

`compareAndSet(expectedValue, newValue)` performs an atomic operation:

1. Reads the current value of the variable with volatile read memory semantics.
2. Compares that value with `expectedValue`.
3. If equal, writes `newValue` with volatile write semantics and returns `true`.
4. If different, leaves the variable unchanged and returns `false`.

Example:

```java
boolean updated = VALUE.compareAndSet(10, 20);
```

If the value at the time of the operation is `10`, the variable is updated to `20` and the result is `true`. If the value is `15`, the variable remains `15` and the result is `false`.

`compareAndSet()` only answers the question "did the update succeed?". When returning `false`, it does not directly provide the value that caused the comparison to fail. If `getVolatile()` is called afterward to re-read the variable, the value read may have already been modified by another thread after the compare-and-set operation.

This is a strong compare-and-set operation: if the value observed at the atomic instant differs from `expectedValue`, the result is `false`; it is not allowed to fail spuriously when the two values are actually equal. This differs from `weakCompareAndSet...` access modes, which can suffer spurious failures and are typically used in properly designed retry loops.

## 3. How compare-and-exchange works

`compareAndExchange(expectedValue, newValue)` also compares and updates atomically, but returns the observed value instead of a `boolean`.

- If the witness value equals `expectedValue`, the variable is updated to `newValue`.
- If the witness value differs from `expectedValue`, the variable retains its value at the time of the operation.
- In both cases, the method returns the atomically observed witness value.

Example:

```java
int witness = (int) VALUE.compareAndExchange(10, 20);
```

If `witness == 10`, the exchange succeeded and the newly written value is `20`. If `witness == 15`, the exchange did not succeed; the variable was not changed by this operation and `witness` indicates the actual value that caused the comparison to fail.

Crucially, the witness is not a separate read after failure. It is the exact value observed within the same atomic operation. Thus, it accurately describes the state at the instant compare-and-exchange executed, even though another thread might update the variable immediately afterward.

## 4. Direct comparison of the two methods

| Criterion | `compareAndSet(expected, update)` | `compareAndExchange(expected, update)` |
| --- | --- | --- |
| Update condition | Current value equals expected | Current value equals expected |
| Update | Writes update if matched | Writes update if matched |
| Return value | `boolean` | Witness value of the variable's type |
| On success | `true` | Witness equals expected |
| On failure | `false` | Witness differs from expected |
| Provides observed value? | No | Yes |
| Default memory semantics | Volatile read + volatile write | Volatile read + volatile write |

If only a success/failure branch is needed, `compareAndSet()` is concise and clearly expresses intent. If on failure you need the actual value to compute the next update value, `compareAndExchange()` typically avoids a separate read that may already be stale.

Never assume the witness value is still the current value when the method returns. It is the value observed at the atomic point; the variable may change immediately afterward.

## 5. Complete Java example

The following example accesses a `static` `int` field. The field does not need to be declared `volatile` for `compareAndSet`, `compareAndExchange`, and `getVolatile` access modes to have memory semantics matching their access mode names. `VarHandle` determines the semantics for each individual access.

Create the file `CompareAndExchangeDemo.java`:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

public class CompareAndExchangeDemo {
    private static int value = 10;
    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findStaticVarHandle(
                    CompareAndExchangeDemo.class, "value", int.class);
        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    private static int readValue() {
        return (int) VALUE.getVolatile();
    }

    public static void main(String[] args) {
        boolean casSuccess = VALUE.compareAndSet(10, 20);
        System.out.println("CAS success: " + casSuccess);
        System.out.println("Value after CAS: " + readValue());

        boolean casFailure = VALUE.compareAndSet(10, 30);
        System.out.println("CAS failure: " + casFailure);
        System.out.println("Value after failed CAS: " + readValue());

        int exchangeWitness = (int) VALUE.compareAndExchange(20, 40);
        System.out.println("Exchange witness (success): " + exchangeWitness);
        System.out.println("Value after exchange: " + readValue());

        int mismatchWitness = (int) VALUE.compareAndExchange(20, 50);
        System.out.println("Exchange witness (mismatch): " + mismatchWitness);
        System.out.println("Value after mismatch: " + readValue());
    }
}
```

Compile and run with JDK 9 or later:

```bash
javac --release 9 -Xlint:all CompareAndExchangeDemo.java
java CompareAndExchangeDemo
```

Stdout output:

```text
CAS success: true
Value after CAS: 20
CAS failure: false
Value after failed CAS: 20
Exchange witness (success): 20
Value after exchange: 40
Exchange witness (mismatch): 40
Value after mismatch: 40
```

The first `compareAndSet(10, 20)` call succeeds. The next call still expects `10`, but the value is already `20`, so the result is `false` and the variable does not change. `compareAndExchange(20, 40)` returns witness `20` and updates to `40`. The final call expects `20` yet observes `40`, so it returns witness `40` and does not write `50`.

## 6. Why is the witness value useful in an update loop?

Suppose you want to atomically increment a variable by one. With `compareAndSet()`, when an update fails, the program usually has to re-read the value and retry:

```java
for (;;) {
    int current = (int) VALUE.getVolatile();
    int next = current + 1;
    if (VALUE.compareAndSet(current, next)) {
        break;
    }
}
```

If another thread changes the variable after reading `current`, CAS fails. The loop cycles back to re-read and compute `next`.

With `compareAndExchange()`, the witness value can serve directly as the input for the next attempt:

```java
int current = (int) VALUE.getVolatile();
for (;;) {
    int next = current + 1;
    int witness = (int) VALUE.compareAndExchange(current, next);
    if (witness == current) {
        break;
    }
    current = witness;
}
```

If `witness` equals `current`, the update succeeded. Otherwise, `witness` is the exact value the operation just observed; the loop uses it as the input for the next attempt without needing a separate read immediately after failure.

This is a common retry pattern for compare-and-exchange operations. In real-world applications, check for overflow, termination conditions, contention, and potential starvation. A loop may retry many times when multiple threads update concurrently; do not assume each thread will finish within a fixed number of attempts.

## 7. Observed value and race conditions

Suppose the variable is currently `5`. Thread A calls `compareAndExchange(3, 9)` and receives witness `5`. The result shows that at the atomic point, the variable did not equal `3`, so the operation did not write `9`.

Immediately afterward, Thread B may update the variable to `7`. When Thread A reads the variable again, it may see `7`, not `5`. This does not make the witness wrong: the witness recorded the true state at the instant of A's operation.

With `compareAndSet()`, if you receive `false` and then call a getter, the value returned by the getter may already have been updated by another thread. Therefore, do not interpret a post-failure getter read as the exact value that caused CAS to fail.

Do not use the witness to assume the variable remains unchanged after the method returns. If subsequent logic needs to guarantee that another state has not changed, perform appropriate synchronization/checks rather than relying on a previously observed value.

## 8. Memory semantics of the access modes

`compareAndSet()` and `compareAndExchange()` default to volatile read and volatile write memory semantics. This provides atomicity for the compare-and-update operation along with the corresponding visibility/ordering rules of volatile accesses.

`VarHandle` also offers memory-ordering variants for compare-and-exchange:

| Access mode | Read part | Write part |
| --- | --- | --- |
| `compareAndExchange()` | Volatile | Volatile |
| `compareAndExchangeAcquire()` | Acquire | Plain |
| `compareAndExchangeRelease()` | Plain | Release |

Acquire ensures that reads/writes after the access are not reordered before that access. Release ensures that reads/writes before the access are not reordered after that access. Acquire/release variants can be useful when an algorithm only needs weaker memory ordering than full volatile.

Use a weaker variant only when you have clearly established the algorithm's happens-before relationships and visibility requirements. Do not replace `compareAndExchange()` with acquire/release merely as an intuitive optimization; incorrect memory ordering can cause other threads to observe data out of the intended order.

The `VarHandle` access mode determines the semantics of that access. Do not assume that declaring a field `volatile` automatically gives every VarHandle access the same semantics; choose the proper access mode at every site.

## 9. Primitives, references, and comparison semantics

For primitive variables, the expected value is compared by the value of the corresponding primitive type. For reference variables, the match condition uses reference identity (`==`), not `equals()`.

For example, if two distinct objects return `true` for `equals()`, `compareAndSet(expected, update)` still fails if the stored reference is not the exact `expected` object. This is the required behavior for atomic operations on a reference variable.

Argument types at the call site must be strictly compatible with the VarHandle's access mode type. VarHandle methods are signature-polymorphic; the compiler uses the call expression's types to generate the descriptor. Type mismatches can cause `WrongMethodTypeException` or `ClassCastException` at runtime.

An access mode not supported for a specific variable kind or handle can throw `UnsupportedOperationException`. Use the right factory method and check the contract of the variable kind accessed by the handle.

## 10. The ABA problem

Compare-and-set and compare-and-exchange only check whether the current value equals `expected`. They do not automatically detect change history between two observations.

For example, one thread reads `A`; another thread changes `A` to `B` and then changes it back to `A`. The first thread calls `compareAndSet(A, C)` and may succeed because the current value is `A` again. It does not know the variable ever went through `B`.

This is the ABA problem. If changing and returning to the same value matters to the algorithm, combine a version/stamp with the data, use a state with a sequence number, or use an appropriate synchronization mechanism. For references, consider a versioned structure such as `AtomicStampedReference` when its semantics meet the requirements.

Not every algorithm is affected by ABA. If only the current value matters and returning to `A` is acceptable, CAS may still be appropriate. Determine the data invariants before adding versioning.

## 11. Choosing compareAndSet or compareAndExchange?

**Choose `compareAndSet()` when:**

- You only need to know whether the update succeeded.
- On failure, the algorithm can re-read and recompute from scratch.
- You want concise, readable code with a single boolean branch.

**Choose `compareAndExchange()` when:**

- You need to know the value observed during the atomic operation.
- You want to use the witness as the input for the next retry iteration.
- You need to accurately distinguish an expected mismatch at the instant of the operation without performing a separate read after failure.

**Both require:**

- Identifying the exact variable type and coordinates of the VarHandle.
- Selecting memory ordering based on the algorithm's visibility/ordering requirements.
- Handling contention, retries, overflow, and ABA when relevant.
- Not assuming the operation is lock-free on every platform; the API specifies atomicity and semantics, while performance characteristics depend on implementation/runtime/hardware.

## 12. Common mistakes

- **Thinking `compareAndSet()` returns the new value:** the method returns only a `boolean`; use a getter if you need to read state afterward.
- **Thinking `compareAndExchange()` returns the new value:** it returns the witness value, i.e., the value observed before updating (or the mismatch value).
- **Re-reading after CAS fails and treating it as a witness:** a separate read may see a newer change; only compare-and-exchange returns the witness from within the atomic operation itself.
- **Treating the witness as the permanent current value:** another thread can modify the variable immediately after the operation.
- **Using `equals()` for reference CAS:** reference comparison uses identity `==`.
- **Confusing strong and weak CAS:** `weakCompareAndSet...` access modes can fail spuriously; `compareAndSet()` is strong.
- **Ignoring memory ordering:** picking the wrong acquire/release/plain access mode can break cross-thread visibility and ordering.
- **Forgetting ABA:** a value can change and revert to expected while CAS still succeeds.
- **Not checking call-site types:** a wrong descriptor or coordinate type can cause runtime exceptions.

## 13. Implementation checklist

1. Identify the variable to update and create the VarHandle with the right lookup/factory.
2. Verify the access mode is supported and the call-site types match exactly.
3. Use `compareAndSet()` if only a boolean is needed; use `compareAndExchange()` if the witness is needed.
4. When retrying, use the witness as the new input state where appropriate and ensure clear termination conditions.
5. Choose volatile/acquire/release per Java Memory Model requirements; prefer semantics that are easy to reason about.
6. Consider ABA, overflow, contention, and starvation according to data invariants.
7. Test with multiple threads and benchmark on the target runtime/hardware; do not infer lock-freedom from the API name alone.

`compareAndSet()` answers whether the update succeeded; `compareAndExchange()` also provides the atomically observed witness value. Choose the method based on what information the algorithm needs after the comparison, while maintaining proper memory ordering and handling potential race conditions.

## References

- [Java 9 API: `VarHandle`](https://docs.oracle.com/javase/9/docs/api/java/lang/invoke/VarHandle.html)