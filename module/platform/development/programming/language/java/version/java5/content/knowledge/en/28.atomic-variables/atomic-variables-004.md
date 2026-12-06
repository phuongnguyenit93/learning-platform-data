# get, set, getAndSet, and compareAndSet

## 1. Four basic operations of atomic variables

The classes in the `java.util.concurrent.atomic` package provide atomic operations on a value shared among multiple threads. Classes such as `AtomicInteger`, `AtomicLong`, `AtomicBoolean`, and `AtomicReference<V>` appeared in Java 5 and are still used in modern Java.

This lesson focuses on four foundational operations:

- `get()`: safely reads the current value across threads.
- `set(value)`: writes a new value.
- `getAndSet(value)`: replaces the value and returns the old value in one atomic operation.
- `compareAndSet(expected, update)`: updates only if the current value still equals the expected value; checking and updating form a single atomic operation.

These operations address two different needs: reading/writing a single value and performing conditional updates without separating the check step from the write step. They also provide visibility and ordering guarantees under Java's memory contract.

After this lesson, you can:

- Distinguish single read/write operations from read-modify-write.
- Explain why `get()` followed by `set()` cannot replace CAS.
- Use `getAndSet()` to retrieve the old value and set a new value atomically.
- Write a CAS loop for conditional updates.
- Distinguish CAS on primitive types from CAS on references.
- Identify ABA and the limits of atomic variables when an invariant involves multiple variables.

## 2. get(): reading the current value

Example with `AtomicInteger`:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicGetDemo {
    public static void main(String[] args) {
        AtomicInteger activeRequests = new AtomicInteger(12);

        int current = activeRequests.get();
        System.out.println(current); // 12
    }
}
```

`get()` returns the value observed at the time of the read operation. If another thread updates the same atomic variable, a subsequent `get()` call may observe the new value.

Do not hold onto a read value and assume it is still the current value in later statements. Another thread can update the variable immediately after `get()` completes:

```java
int observed = activeRequests.get();
// Luồng khác có thể cập nhật activeRequests ở đây.
useObservedValue(observed);
```

`observed` is a snapshot of the value at the time of the read; it does not automatically update along with the atomic variable.

## 3. set(): writing a new value

`set(value)` writes a new value into the atomic variable:

```java
AtomicInteger activeRequests = new AtomicInteger(12);

activeRequests.set(20);
System.out.println(activeRequests.get()); // 20
```

Writing a primitive value via `set()` is an atomic operation. For atomic classes, `get()` and `set()` have memory semantics corresponding to a volatile read and a volatile write. Therefore, readers using the same atomic variable can observe the published value according to the API's memory consistency contract.

However, `set()` only writes the passed-in value. It does not check the old value before writing and does not protect a multi-step computation.

### 3.1. Why is get() followed by set() not an atomic operation?

The following snippet has a race condition if multiple threads increment the counter concurrently:

```java
AtomicInteger counter = new AtomicInteger(0);

int current = counter.get();
counter.set(current + 1);
```

Two threads can both read `0`, and then each writes `1`. The final result is `1` even though two increments were requested. Each `get()` and `set()` is individually safe, but the entire sequence is not atomic.

If the goal is to increment a counter, use built-in read-modify-write operations such as `incrementAndGet()` or `getAndIncrement()`. If the update depends on an application-computed condition, use a CAS loop.

## 4. getAndSet(): replacing the value and retrieving the old value

`getAndSet(newValue)` reads the current value and writes the new value in one atomic operation. The return value is the value **before replacement**:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class GetAndSetDemo {
    public static void main(String[] args) {
        AtomicInteger state = new AtomicInteger(10);

        int previous = state.getAndSet(25);

        System.out.println(previous);    // 10
        System.out.println(state.get()); // 25
    }
}
```

Unlike the pair `get()` and `set()`, no thread can interleave another update between reading the old value and writing the new value within the `getAndSet()` call itself.

### 4.1. Using getAndSet to take a pending batch of work

A pending counter can accumulate the number of events. A worker takes the current count and resets it to 0 in one operation:

```java
AtomicInteger pending = new AtomicInteger();

public void recordEvent() {
    pending.incrementAndGet();
}

public int takePendingBatch() {
    return pending.getAndSet(0);
}
```

If a producer increments the counter before the linearization point of `getAndSet(0)`, that increment is included in the batch just taken. If the producer increments after that point, the new value belongs to the next batch. No increment is lost simply because taking and resetting are done in one atomic operation.

This is a useful pattern for statistics, event aggregation, or claiming accumulated work counts. In a real application, the batch processor must have a retry policy if processing fails; an atomic reset does not automatically restore a claimed batch.

### 4.2. Example of a one-time state transition

With `AtomicBoolean`, `getAndSet(true)` can report the previous state and set the new state in one operation:

```java
import java.util.concurrent.atomic.AtomicBoolean;

public class StartFlagDemo {
    private final AtomicBoolean started = new AtomicBoolean(false);

    public boolean markStarted() {
        return !started.getAndSet(true);
    }
}
```

The method returns `true` for the first call that observes the old value `false`; subsequent calls return `false`. If the goal is that only one thread is allowed to transition state from `false` to `true`, `compareAndSet(false, true)` usually expresses the intent more clearly because it only succeeds when the previous state is literally `false`.

## 5. compareAndSet(): updating if the value has not changed

CAS (Compare-And-Set) takes two values:

```java
boolean compareAndSet(int expectedValue, int newValue);
```

The method performs the following logic as **a single atomic operation**:

1. Read the current value.
2. Compare with `expectedValue`.
3. If equal, write `newValue` and return `true`.
4. If not equal, leave the value unchanged and return `false`.

Example:

```java
AtomicInteger state = new AtomicInteger(10);

boolean first = state.compareAndSet(10, 20);
boolean second = state.compareAndSet(10, 30);

System.out.println(first);       // true
System.out.println(second);      // false
System.out.println(state.get()); // 20
```

The first call succeeds because the value at the time of CAS is 10. Afterward the value is 20, so the second CAS expecting 10 fails and does not write 30.

### 5.1. CAS avoids races between checking and updating

You should not write:

```java
if (state.get() == 10) {
    state.set(20);
}
```

Another thread can change `state` after the `if` condition is checked but before `set(20)` runs. The current thread could overwrite the new update unknowingly.

Instead, use:

```java
boolean updated = state.compareAndSet(10, 20);
```

The check and update are performed atomically. If another thread changed the value before CAS, CAS fails; the caller knows its assumption about the old value is no longer valid.

### 5.2. A failed CAS does not automatically re-update

When `compareAndSet(expected, update)` returns `false`, the atomic variable was not modified by that call itself. The caller must decide the next step:

- Skip because another thread already handled it.
- Re-read the state and compute a new value.
- Retry in a loop.
- Return an error or report a conflict to the calling layer.

Do not reuse the old `expected` indefinitely without re-reading the state; the initial condition may already be stale.
## 6. CAS loops for conditional updates

A common pattern is to read the value, compute the desired value, try CAS; if it fails, read again and retry:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class CasUpdateDemo {
    public static int incrementUpTo(AtomicInteger value, int limit) {
        while (true) {
            int current = value.get();
            if (current >= limit) {
                return current;
            }

            int next = current + 1;
            if (value.compareAndSet(current, next)) {
                return next;
            }
            // CAS thất bại: quay lại đọc trạng thái mới.
        }
    }

    public static void main(String[] args) {
        AtomicInteger active = new AtomicInteger(4);
        System.out.println(incrementUpTo(active, 5)); // 5
        System.out.println(incrementUpTo(active, 5)); // 5
    }
}
```

In the example, no thread can increment the value past `limit` via this method. If multiple threads call it concurrently, only one CAS can transition a specific `current` value to `current + 1`; the remaining threads must read again.

Suppose two threads both read the value 4. Both compute the next value 5. Thread A performs CAS from 4 to 5 and succeeds; Thread B's CAS expecting 4 fails. B must re-read 5, see that the limit has been reached, and return. If B ignores the failure or retries forever with the old expected value, the algorithm does not fulfill its intent.

## 7. CAS on AtomicReference

With `AtomicReference<V>`, similar methods apply to references:

```java
import java.util.concurrent.atomic.AtomicReference;

public class AtomicReferenceDemo {
    static final class Config {
        final String mode;

        Config(String mode) {
            this.mode = mode;
        }
    }

    public static void main(String[] args) {
        Config initial = new Config("safe");
        AtomicReference<Config> current =
                new AtomicReference<Config>(initial);

        Config observed = current.get();
        Config replacement = new Config("strict");
        boolean changed = current.compareAndSet(observed, replacement);

        System.out.println(changed);
        System.out.println(current.get().mode); // strict
    }
}
```

With `AtomicReference`, CAS compares **reference identity** (equivalent to `==`), without calling `equals()`. Two objects with equal content according to `equals()` that are two different instances are still not treated as the same expected reference.

Objects updated via CAS should generally be immutable: create a new version, then swap the reference atomically. Readers take the current reference and read the object snapshot without modifying that object in place.

`getAndSet()` also works with references:

```java
AtomicReference<Config> current =
        new AtomicReference<Config>(new Config("safe"));
Config previous = current.getAndSet(new Config("strict"));

System.out.println(previous.mode);       // safe
System.out.println(current.get().mode); // strict
```

Replacing the reference and retrieving the old reference form a single atomic operation. Other threads may still hold references to the old object; replacing it in AtomicReference does not automatically destroy the old object.

## 8. Memory visibility and ordering

Atomic classes do not only prevent lost updates caused by races. They also provide memory effects specified in the Java API:

- `get()` has the semantics of a volatile read.
- `set(value)` has the semantics of a volatile write.
- `getAndSet(value)` is an atomic read-modify-write with memory effects per the operation's contract.
- `compareAndSet(expected, update)` performs an atomic conditional read/write with memory effects per the CAS contract.

Example of publishing a configuration:

```java
final class Config {
    final String endpoint;
    final int timeoutMillis;

    Config(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

AtomicReference<Config> configRef =
        new AtomicReference<Config>();

// Producer khởi tạo object rồi công bố:
configRef.set(new Config("https://service.example", 3000));

// Reader lấy tham chiếu đã công bố:
Config config = configRef.get();
if (config != null) {
    use(config.endpoint, config.timeoutMillis);
}
```

When a reader obtains the reference through the atomic variable after the producer publishes it, initialization actions occurring before the publishing write are visible according to the API's memory relationship. Designing immutable objects avoids having to synchronize field modifications after publication.

Memory visibility does not mean any business operation involving multiple variables becomes a transaction. Atomics only protect operations on the atomic variable itself.

## 9. Atomics do not protect invariants spanning multiple variables

Suppose an account has two variables:

```java
AtomicInteger balance = new AtomicInteger(100);
AtomicInteger transactionCount = new AtomicInteger(0);
```

If `balance` and `transactionCount` are updated with two separate atomic operations, a reading thread can still observe an intermediate state between the two updates. Each atomic variable is individually valid, but the pair of values may not satisfy the invariant at read time.

If an invariant requires multiple fields to change together, consider:

- Using a lock to protect the entire state and related read/write operations.
- Wrapping the state in an immutable object and using `AtomicReference` CAS to replace the entire snapshot.
- Using a transaction or synchronization mechanism at the storage layer if state resides outside memory.

Do not create multiple separate atomics and assume they share a common commit point.

## 10. The ABA problem

Regular CAS only compares the current value with `expected`. It does not detect that a value changed and then returned to the exact initial value.

Example with `AtomicReference`:

1. Thread A reads reference A.
2. Thread B replaces A with B.
3. Thread B replaces B back with A.
4. Thread A calls `compareAndSet(A, C)` and succeeds because the current reference is A again.

CAS succeeds even though the state underwent an intermediate change. This is the ABA problem. If the algorithm only cares about the current value, returning to A might not cause an issue. If change history also matters, `AtomicStampedReference` can be used to attach a stamp/version to the reference:

```java
import java.util.concurrent.atomic.AtomicStampedReference;

String initial = "A";
AtomicStampedReference<String> reference =
        new AtomicStampedReference<String>(initial, 0);

int[] observedStamp = new int[1];
String observed = reference.get(observedStamp);
String replacement = "C";

boolean changed = reference.compareAndSet(
        observed, replacement, observedStamp[0], observedStamp[0] + 1);
```

CAS succeeds only if both the reference and the stamp match. The stamp must be updated according to a consistent application protocol; it does not automatically solve all object lifecycle or version overflow issues.

## 11. Which operation to choose?

| Need | Method | Result |
| --- | --- | --- |
| Read current value | `get()` | Value observed at read time |
| Write new value unconditionally | `set(value)` | Writes the new value |
| Replace value and need to know the old value | `getAndSet(value)` | Returns value before replacement |
| Write only if value is still as expected | `compareAndSet(expected, update)` | `true` if updated; `false` if expected is no longer valid |
| Increment/decrement counter | `incrementAndGet()`, `decrementAndGet()` | Dedicated read-modify-write |
| Compute new value based on current state | CAS loop | Re-read and recompute when CAS fails |
| Update multiple fields consistently at once | Lock or immutable snapshot via a single AtomicReference | A single clear invariant protection point |

## 12. Common mistakes

| Mistake or assumption | Correct understanding |
| --- | --- |
| `get()` then `set(get() + 1)` is atomic | Two separate operations; updates can be lost |
| `set()` checks old value before writing | `set()` writes unconditionally |
| `getAndSet()` returns the new value | It returns the old value before replacement |
| A failed CAS still writes the update value | A failed CAS does not modify the variable |
| CAS failure means a program error | Another thread may simply have updated first; caller must decide whether to retry or skip |
| CAS on AtomicReference uses `equals()` | Compares reference identity |
| One AtomicInteger protects invariants of multiple fields | It only protects operations on that value itself |
| AtomicReference automatically makes the inner object immutable | Mutable fields still require thread-safe design |
| CAS cannot encounter ABA | CAS can succeed when a value changed and returned to expected |
| Atomics are always faster than locks | Performance depends on contention, algorithm, and workload; measure in real context |

## 13. Self-check exercises

1. Initialize `AtomicInteger(5)`. Call `get()`, `set(8)`, `getAndSet(10)`, and `compareAndSet(10, 12)`. Record the return values and final value.
2. Two threads both execute `get()` followed by `set(current + 1)`. Describe an execution schedule that loses an increment.
3. Replace the snippet above with `incrementAndGet()`. Why does the result not lose updates?
4. Use `getAndSet(0)` to retrieve a batch counter. A producer increments the counter right around the reset; explain whether the event belongs to the previous batch or the next batch by atomic order.
5. Write a CAS loop to increment a counter only up to a limit. Why must you re-read and recompute after CAS failure?
6. With `AtomicReference`, create two objects where `equals()` returns `true` but they are different instances. Verify why CAS with the second instance does not match the expected first instance.
7. Describe an A → B → A sequence that allows CAS expecting A to still succeed. When is that a problem?
8. Two `AtomicInteger` variables represent balance and transaction count. Why can a reader see an intermediate pair of values?
9. Design an immutable configuration object and publish it via `AtomicReference`. Explain the roles of `get()` and `set()`.
10. When should a lock be used instead of multiple separate atomic variables?

## 14. Principles for modern Java

- Use `get()` and `set()` for single reads/writes; do not combine them into a read-modify-write assuming the sequence is atomic.
- Use `getAndSet()` when retrieving the old value and setting a new value at one atomic point is needed.
- Use `compareAndSet()` when an update is valid only if the state still matches expectations.
- When CAS fails, re-read the state and recompute according to the algorithm's retry policy.
- Use `AtomicReference` with immutable objects when publishing a state snapshot is needed.
- Remember `AtomicReference` CAS compares identity, not `equals()`.
- Evaluate ABA if the algorithm depends on change history, and consider a stamp/version when appropriate.
- Use a lock or a single atomic snapshot when an invariant spans multiple fields.
- Measure performance under contention and workload; do not assume atomics are always faster than locks.

## References

- [Java SE 25 API – AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) — get, set, getAndSet, compareAndSet, and atomic update operations.
- [Java SE 25 API – AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html) — atomic operations on references and CAS semantics.
- [Java SE 25 API – AtomicBoolean](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicBoolean.html) — atomic boolean state.
- [Java SE 25 API – AtomicStampedReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicStampedReference.html) — combining a reference and a stamp to detect certain ABA cases.
- [Java SE 25 API – Package java.util.concurrent.atomic](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/package-summary.html) — general overview of atomic variables and memory effects.
