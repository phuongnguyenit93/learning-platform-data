# Compare-and-Set Loops and Recomputing Under Contention

Compare-and-set (CAS) is an atomic operation that checks whether the current value still equals the value a thread observed, and updates it only if that condition holds. CAS is the foundation of many classes in `java.util.concurrent.atomic` introduced in Java 5 and still used in modern Java.

When multiple threads concurrently update an atomic variable, one thread may read an old value and compute a result while another thread updates first. The first thread's CAS will fail. **The critical rule is to re-read the new value and recompute the result based on that new state**, and only then attempt CAS again. Repeat until the update succeeds or the business condition indicates there is no need to continue.

This lesson belongs to the **Atomic Variables** chapter of the `JAVA_VERSION_JAVA5` module. It focuses on CAS retry loops, how to avoid using results computed from stale snapshots, `AtomicInteger`, `AtomicReference`, immutable state, ABA, memory consistency, and the limits of lock-free updates.

## 1. What is CAS?

A CAS operation can be described by three values:

- **expected:** the value the thread read and expects to still be the current value.
- **update:** the new value to write.
- **current:** the actual value at the time CAS executes.

Rule:

```text
Nếu current == expected:
    ghi update
    trả về true
Ngược lại:
    không thay đổi giá trị
    trả về false
```

With `AtomicInteger`:

```java
AtomicInteger counter = new AtomicInteger(10);

boolean changed = counter.compareAndSet(10, 11);
System.out.println(changed);       // true
System.out.println(counter.get()); // 11
```

If another thread changed `counter` to 12 before CAS executes, `compareAndSet(10, 11)` returns `false` and does not overwrite the value 12.

CAS combines checking and updating into a single atomic operation on an atomic variable. It does not automatically make a sequence of operations across multiple variables atomic.

## 2. Why is a CAS loop needed?

A single CAS attempt can fail because another thread updated the variable after we read it. If the business logic needs to update based on the latest value, the thread must retry:

```text
Đọc current
    |
    v
Tính update từ current
    |
    v
compareAndSet(current, update)
    |
    +---- thành công ----> Hoàn tất
    |
    +---- thất bại ------> Đọc lại current mới
                              |
                              +----> Tính lại và thử tiếp
```

This is a CAS retry loop. Each iteration must use a fresh snapshot read from the atomic variable. If you keep using the old `expected` or reuse a computed result from the previous iteration, the algorithm may fail to make progress or write an outdated value.

For `AtomicInteger.compareAndSet()` and `AtomicReference.compareAndSet()`, this is a strong CAS operation: `false` indicates the value no longer matches `expected` at the time of check. Do not confuse it with weak CAS variants that can fail spuriously.

## 3. Core rule: on failure, re-read and recompute

Suppose `counter` is currently 5. Two threads both read 5 and both want to increment to 6:

```text
Thread A                         Thread B
   |                                |
   | đọc 5                          | đọc 5
   | tính next = 6                  | tính next = 6
   | CAS(5, 6) thành công           |
   |                                | CAS(5, 6) thất bại
   |                                |
   |                                | đọc lại 6
   |                                | tính next = 7
   |                                | CAS(6, 7) thành công
```

The final value is 7, corresponding to two increments. If thread B does not re-read and only repeats `CAS(5, 6)`, subsequent attempts keep failing because `counter` is already 6.

Do not merely update the `expected` variable after failure and forget to recompute the candidate. The new value usually changes the result that needs to be written.

## 4. CAS loop example with AtomicInteger

The following example increments `counter` without allowing it to exceed `Integer.MAX_VALUE`:

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class SaturatingCounter {
    public static int increment(AtomicInteger counter) {
        for (;;) {
            int current = counter.get();

            if (current == Integer.MAX_VALUE) {
                return current;
            }

            int next = current + 1;

            if (counter.compareAndSet(current, next)) {
                return next;
            }

            // CAS thất bại: đọc current và tính next mới ở vòng kế tiếp.
        }
    }
}
```

Each loop iteration:

1. Reads the current value using `get()`.
2. Checks the stopping condition.
3. Computes the new value from the snapshot just read.
4. Attempts CAS with that exact snapshot.
5. On failure, discards the old candidate and starts over.

If you only need a standard increment by one, use `incrementAndGet()` or `getAndIncrement()` instead of writing a CAS loop manually. Writing a loop manually is useful when business conditions, bound checks, or transformations not available in the API are needed.

## 5. Do not reuse a candidate computed from an old state

Incorrect code:

```java
int current = counter.get();
int next = calculateNext(current);

while (!counter.compareAndSet(current, next)) {
    // Sai: current và next không được tính lại.
}
```

If CAS fails because another thread changed `counter`, the loop keeps trying the same expected/update pair. When the current value no longer equals `current`, subsequent attempts continue failing.

Another incorrect variant is updating only `expected` while keeping the old candidate:

```java
int current = counter.get();
int next = calculateNext(current);

while (!counter.compareAndSet(current, next)) {
    current = counter.get();
    // Sai: next vẫn dựa trên current cũ.
}
```

Correct pattern:

```java
for (;;) {
    int current = counter.get();
    int next = calculateNext(current);

    if (counter.compareAndSet(current, next)) {
        break;
    }
}
```

All input data dependent on the atomic state must be recomputed after a failed CAS. Business parameters independent of state, such as the `delta` of an increment request, can remain unchanged across attempts.

## 6. AtomicReference and updating a multi-field state

Atomic primitives suit a single value. If multiple fields must change consistently together, they can be grouped into an immutable object and stored using `AtomicReference`.

Warehouse inventory state example:

```java
import java.util.concurrent.atomic.AtomicReference;

final class InventoryState {
    final int available;
    final long version;

    InventoryState(int available, long version) {
        this.available = available;
        this.version = version;
    }
}

final class Inventory {
    private final AtomicReference<InventoryState> state =
        new AtomicReference<>(new InventoryState(100, 0));

    public boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity phải > 0");
        }

        for (;;) {
            InventoryState current = state.get();

            if (current.available < quantity) {
                return false;
            }

            InventoryState next = new InventoryState(
                current.available - quantity,
                current.version + 1
            );

            if (state.compareAndSet(current, next)) {
                return true;
            }
        }
    }

    public InventoryState snapshot() {
        return state.get();
    }
}
```

`available` and `version` are replaced together via a single CAS on the state reference. If two threads concurrently reserve based on the same snapshot, only one thread can replace that exact snapshot object. The other thread must read the new state and recompute the remaining quantity.

The fields of `InventoryState` are `final`, so the snapshot cannot be modified after publication. If the object placed in `AtomicReference` remains mutable, CAS only protects swapping the reference; it does not automatically synchronize field modifications inside the object.

## 7. How does AtomicReference.compareAndSet compare objects?

With `AtomicInteger`, CAS compares integer values. With `AtomicReference`, `compareAndSet(expected, update)` checks **reference identity**, equivalent to reference comparison, without calling `equals()` to compare object contents.

Example:

```java
AtomicReference<String> ref =
    new AtomicReference<>(new String("ready"));

String expected = new String("ready");
boolean changed = ref.compareAndSet(
    expected,
    new String("running")
);
```

In this example, `expected` has equal content to the stored object according to `equals()`, but is a different object. CAS fails because the two references do not share identity.

In a CAS loop with `AtomicReference`, use the exact object received from `get()` as `expected`:

```java
State current = stateRef.get();
State next = transform(current);
boolean changed = stateRef.compareAndSet(current, next);
```

Do not create a new `expected` object with identical contents to the snapshot and pass that object to CAS.

## 8. Using updateAndGet and functional update methods

Atomic classes provide function-based update APIs, for example:

- `updateAndGet(function)`: returns the new value after the update.
- `getAndUpdate(function)`: returns the value before the update.
- `accumulateAndGet(value, function)`: combines the current value with an argument and returns the new result.
- `getAndAccumulate(value, function)`: returns the old value before the update.

Example:

```java
AtomicInteger counter = new AtomicInteger(10);

int updated = counter.updateAndGet(
    current -> current == Integer.MAX_VALUE
        ? current
        : current + 1
);
```

These APIs typically implement a CAS retry loop internally. The update function may be invoked multiple times under contention. Therefore, the function must be **side-effect-free**: the same input must compute the result without causing external effects.

Do not place the following actions inside an update function:

- Sending emails or HTTP requests.
- Writing to a database or file.
- Incrementing another counter to record "processed".
- Logging under the assumption that each request runs only once.
- Mutating external mutable objects.

Unsafe example:

```java
counter.updateAndGet(current -> {
    sendNotification(); // Có thể chạy nhiều lần khi CAS retry.
    return current + 1;
});
```

If an event must be emitted after a successful update, perform it after CAS succeeds. However, the atomic update and sending an external event still do not form an atomic transaction; the process could stop between the two steps. When events must not be lost, a durable mechanism such as a transactional outbox or an appropriate state-persistence protocol is needed.

## 9. What to recompute and what to keep after a CAS failure?

Not all data needs to be recomputed. Distinguish:

| Data | Handling after CAS failure |
| --- | --- |
| Atomic snapshot just read | Re-read |
| Candidate computed from snapshot | Recompute |
| Conditions depending on current state | Re-check |
| Independent request parameters such as `quantity` or `delta` | Keep unchanged |
| External side effects | Do not execute inside retry loop |
| Unsynchronized external mutable data | Do not use as a reliable snapshot |

For example, when reserving inventory, `quantity` is a request input so it stays unchanged; `available` must be re-read; the condition `available >= quantity` must be re-checked; the new state must be created from the new snapshot.

This avoids having a retry accidentally apply the same candidate to a different state than the one from which that candidate was computed.

## 10. The ABA problem

CAS may simply see the current value return to `expected` without knowing that the value changed through an intermediate state:

```text
Thread A đọc: A

Thread B: A → B → A

Thread A CAS(expected=A, update=C)
         |
         +-- thành công vì giá trị hiện tại lại là A
```

This is the ABA problem. For a simple counter, the value returning to A may not matter. However, for data structures or states where transition history is meaningful, CAS may succeed even though the state underwent an intermediate change.

One way to handle this is to attach a version/stamp to the reference, such as `AtomicStampedReference`:

```java
AtomicStampedReference<Node> head =
    new AtomicStampedReference<>(initialNode, 0);

int[] stampHolder = new int[1];
Node observed = head.get(stampHolder);
int observedStamp = stampHolder[0];

Node replacement = createReplacement(observed);

boolean changed = head.compareAndSet(
    observed,
    replacement,
    observedStamp,
    observedStamp + 1
);
```

CAS succeeds only when both the reference and the stamp still match. If an intermediate transition changed the stamp, the stale thread detects it and must re-read.

An `int` stamp can wrap around after a very large number of increments. If the problem requires strict guarantees over a long period, evaluate version bounds and the object lifecycle protocol. You do not need stamped references for every CAS; use them only when ABA could break algorithm correctness.

## 11. Memory consistency and state publication

Atomic classes provide memory effects similar to volatile operations for their corresponding read/write methods. With a successful CAS, the atomic update is published under the Java Memory Model; another thread reading the state through the atomic variable can observe actions that occurred before the state was published under the appropriate happens-before relationship.

Example:

```java
final class Config {
    final String endpoint;
    final int timeoutMillis;

    Config(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

AtomicReference<Config> current =
    new AtomicReference<>();

Config next = new Config("https://api.example", 2_000);
current.set(next);
```

A thread reading `current.get()` receives the reference safely published via the atomic variable. `final` fields also make configuration state easier to use as an immutable snapshot.

An atomic reference does not automatically protect mutable fields modified after the object has been published. To share state safely, prefer immutable objects or use additional synchronization for mutable parts.

## 12. What progress guarantees does a CAS loop provide?

A CAS loop generally does not lock other threads with a monitor while attempting an update. When a CAS fails due to contention, it indicates that the value changed since the read; another update made progress.

For a simple CAS loop algorithm, if each successful CAS corresponds to a completed operation and the computation inside the loop takes finite time, the system typically has **lock-free progress**: under contention, at least one operation can continue to complete.

That does not mean every individual thread is guaranteed to finish in a bounded number of attempts:

- A single thread may repeatedly lose CAS against other threads.
- The retry count of an operation has no fixed upper bound.
- An algorithm is not wait-free just because it uses CAS.
- If I/O, blocking calls, or unbounded work are placed inside the loop, progress cannot be inferred from CAS alone.

If a wait time limit is needed for individual callers, a timeout or a synchronization mechanism with an appropriate contract is required; CAS does not provide deadlines automatically.

## 13. High contention and strategies to reduce retries

When many threads continuously update the same atomic variable, repeated CAS failures can increase CPU usage and reduce throughput.

Several approaches:

1. **Reduce shared scope:** split state into independent parts if business logic allows.
2. **Use specialized APIs:** use `LongAdder` for multi-writer statistics counters when an exact total snapshot at every moment is not required.
3. **Backoff:** after multiple failures, wait briefly or space out retries to reduce contention.
4. **Use a lock:** when contention is high or update logic is complex, a lock can be easier to control and more efficient.
5. **Measure before optimizing:** monitor retry rate, CPU, throughput, and tail latency on realistic workloads.

`Thread.onSpinWait()` on modern JDKs can be used as a hint to the CPU in short spin loops:

```java
if (!atomic.compareAndSet(current, next)) {
    Thread.onSpinWait();
}
```

This is only a hint; it does not yield for a deterministic duration, does not guarantee fairness, and does not replace backoff. Do not add spin hints or delays arbitrarily without measuring an actual issue.

## 14. When to use atomics, LongAdder, or locks?

| Need | Usually suitable choice |
| --- | --- |
| Increment/decrement a simple counter | `AtomicInteger` or `AtomicLong` |
| Conditional update based on a single variable | CAS loop or `updateAndGet()` |
| Replace an immutable snapshot with multiple fields | `AtomicReference<State>` |
| Multi-writer statistics counter, total read needs not be exact at an instant | `LongAdder` |
| Multiple variables must change as one invariant and logic is complex | `Lock` or `synchronized` |
| Need fairness, interruptible waits, or condition queues | Suitable lock such as `ReentrantLock` |

`LongAdder.sum()` is not a linearized snapshot like reading an `AtomicLong`; during concurrent updates, the sum can reflect a changing state. Therefore, `LongAdder` suits statistics, not deciding an invariant requiring an exact point-in-time value.

`AtomicReference` can group multiple fields into one object for atomic replacement, but you should not turn every domain object into a large CAS loop when a lock is simpler and easier to prove correct.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Retrying with the same `expected` after CAS failure | CAS keeps failing because state has changed | Re-read the atomic variable |
| Re-reading `expected` but keeping the old candidate | Candidate no longer fits the new state | Recompute the candidate on every iteration |
| Putting side effects inside `updateAndGet()` | Side effect may run multiple times | Keep function pure; execute side effects after commit with an appropriate protocol |
| Using `equals()` to prepare `expected` for `AtomicReference` | CAS compares reference identity | Use the exact object obtained from `get()` |
| Updating multiple separate atomics and treating them as one transaction | Other threads can observe intermediate state | Group immutable state into one `AtomicReference` or use a lock |
| Ignoring ABA | CAS may succeed even though state changed through an intermediate step | Use stamp/version when transition history matters |
| Assuming CAS guarantees every thread finishes | One thread may retry for a very long time | Evaluate starvation, timeouts, or use a lock |
| Using `LongAdder` for invariants needing an exact instantaneous sum | `sum()` is not an atomic snapshot under concurrent updates | Use an appropriate atomic or lock |
| Performing I/O inside a CAS loop | Retries can repeat I/O and occupy CPU for long periods | Separate pure computation from side effects |

## 16. Practice exercises

### Exercise 1: Recomputing after CAS failure

A counter starts at 8. Threads A and B both read 8 and both compute 9. A succeeds with CAS first.

**Question:** What must B do after CAS fails?

**Answer:** Re-read the counter (now 9), compute the new candidate 10, and attempt `compareAndSet(9, 10)`.

### Exercise 2: Stale candidate

```java
int current = value.get();
int next = current * 2;

while (!value.compareAndSet(current, next)) {
    current = value.get();
}
```

**Question:** Why is this code incorrect?

**Answer:** `next` is not recomputed after `current` changes. `next` must be computed inside the loop from the snapshot just read.

### Exercise 3: Updating inventory state

An inventory has `available` and `version`. Both fields must change together when placing an order.

**Hint:** Use `AtomicReference<InventoryState>` with immutable state. Each time CAS fails, read the new state, re-check remaining quantity, and create a new state.

### Exercise 4: Update function with side effects

An `updateAndGet()` sends an HTTP request and then increments a counter.

**Question:** What can happen when contention causes CAS to retry?

**Answer:** The function may be called multiple times, resulting in sending multiple HTTP requests even though only one atomic update succeeds. Separate the HTTP request from the pure update function.

### Exercise 5: Detecting ABA

A thread reads reference A. Another thread changes A to B and then sets it back to the exact reference A. The first thread's CAS succeeds.

**Question:** Why can this be dangerous?

**Answer:** CAS only sees that the current identity equals `expected`, without seeing the transition history. If history matters, use a version/stamp such as `AtomicStampedReference`.

## 17. Rules for modern Java

1. Each CAS iteration must read the current state, compute the candidate from that state, and only then attempt CAS.
2. When CAS fails, re-read and recompute all values depending on the snapshot; keep independent request parameters unchanged.
3. Use `incrementAndGet()`, `addAndGet()`, or `updateAndGet()` when standard APIs already express the update accurately.
4. Functions passed to `updateAndGet()` and similar APIs must be side-effect-free because they may be called again.
5. For multiple fields requiring consistency, group them into an immutable object and replace via `AtomicReference`.
6. Remember `AtomicReference.compareAndSet()` compares reference identity, not `equals()`.
7. Use `AtomicStampedReference` or a version protocol when ABA can break correctness.
8. Do not place I/O, blocking operations, or uncontrolled callbacks inside a CAS retry loop.
9. Understand that a CAS loop can be lock-free at the system level but does not guarantee wait-freedom for individual threads.
10. When contention is high or invariants are complex, compare atomics against `LongAdder`, locks, and state-partitioning approaches using real metrics.

A CAS loop is not about repeatedly trying to write the same value. It is a workflow of **reading the new state, recomputing the decision, and committing only when the snapshot is still valid**. Following this rule keeps atomic updates safe when multiple threads contend on shared state.
