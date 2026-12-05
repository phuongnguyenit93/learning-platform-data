# AtomicBoolean, AtomicInteger, and AtomicLong

The `AtomicBoolean`, `AtomicInteger`, and `AtomicLong` classes in the `java.util.concurrent.atomic` package provide atomic read, write, and update operations on a single value. They were introduced in Java 5 and remain foundational tools in modern Java when multiple threads need to coordinate through a small piece of state such as a toggle flag, a counter, or a sequence number.

The key point is that **a single atomic update does not make an arbitrary sequence of operations atomic**. For example, `incrementAndGet()` safely increments a counter, whereas a pattern that reads a value, adds to it, and writes it back can lose updates. For complex conditions, atomic classes provide compare-and-set (CAS) to change a value only if it still equals the expected state.

Atomic variables also establish visibility relationships under the Java Memory Model. However, they only protect the atomic value they manage; if the value is a mutable object or an invariant spans multiple fields, additional design is required using immutable state, an atomic reference, locks, or transactions.

## 1. Three basic atomic classes

| Class | Managed value | Use cases |
| --- | --- | --- |
| `AtomicBoolean` | `boolean` | Stop flags, toggles, claiming an action within a JVM |
| `AtomicInteger` | `int` | Counters, retry counts, small integer states |
| `AtomicLong` | `long` | Large counters, sequence numbers, accumulated quantities |

These classes are reference objects, but operations on the inner value are provided through the atomic API. They do not replace every primitive field in an application; use them only when concurrent access requires atomic operations or the corresponding visibility.

Declaration example:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

AtomicBoolean enabled = new AtomicBoolean(true);
AtomicInteger activeRequests = new AtomicInteger(0);
AtomicLong processedRecords = new AtomicLong(0L);
```

The constructor accepts an initial value. If no value is passed, the default value is `false`, `0`, or `0L`, respectively.

## 2. AtomicBoolean: true/false state

`AtomicBoolean` is useful when multiple threads need to observe or toggle a status flag:

```java
final AtomicBoolean acceptingRequests = new AtomicBoolean(true);

public void stopAccepting() {
    acceptingRequests.set(false);
}

public boolean isAccepting() {
    return acceptingRequests.get();
}
```

`get()` reads the current value; `set(value)` writes a new value. Both individual operations are atomic, but if a decision must be based on the old value, `compareAndSet(expected, update)` should be used.

### 2.1. Claiming an action only once

Suppose multiple threads can call the same startup procedure. Only one thread is allowed to transition the flag from `false` to `true`:

```java
final AtomicBoolean started = new AtomicBoolean(false);

public void startOnce() {
    if (!started.compareAndSet(false, true)) {
        return; // Một thread khác đã claim việc khởi động.
    }

    startService();
}
```

`compareAndSet(false, true)` checks the current value and changes it in one atomic operation. Only one caller can succeed when the state is `false`; the remaining callers receive `false` and do not run the startup branch.

This is a way to create a one-time gate within **a single JVM**. It does not guarantee exactly-once across multiple processes, across restarts, or with external side effects. If `startService()` runs partway and fails, the flag remains `true`; the application must decide on error states, retries, or rollbacks.

### 2.2. Using getAndSet to retrieve the old value and update

`getAndSet(newValue)` returns the value before replacing it with the new value:

```java
AtomicBoolean dirty = new AtomicBoolean(true);

boolean wasDirty = dirty.getAndSet(false);
if (wasDirty) {
    flushChanges();
}
```

Multiple threads can call `getAndSet(false)` simultaneously; if no thread sets the flag back to `true` during contention, only one thread receives `true` when the flag is initially `true`. Other threads receive `false`. This is a useful pattern for one thread to claim responsibility for processing pending state.

If `flushChanges()` fails, the flag reset has already occurred before processing. Decide whether to reset the flag back in `catch`/`finally` or record a separate error state. Do not assume an atomic flag automatically recovers when work fails.

## 3. AtomicInteger: counters and integer updates

`AtomicInteger` provides atomic reads/writes and read-modify-write operations. Commonly used methods:

| Method | Behavior | Return value |
| --- | --- | --- |
| `get()` | Read the value | Current value |
| `set(value)` | Write a value | No return value |
| `getAndSet(value)` | Write a new value | Old value |
| `incrementAndGet()` | Increment by 1 | Value after incrementing |
| `getAndIncrement()` | Increment by 1 | Value before incrementing |
| `decrementAndGet()` | Decrement by 1 | Value after decrementing |
| `addAndGet(delta)` | Add delta | Value after adding |
| `getAndAdd(delta)` | Add delta | Value before adding |
| `compareAndSet(expect, update)` | Update only if current value equals expect | `true` if successful |

### 3.1. Safe request counter

```java
final AtomicInteger requestCount = new AtomicInteger(0);

public void handleRequest() {
    int current = requestCount.incrementAndGet();
    processRequest();
    System.out.println("Requests started: " + current);
}
```

Multiple threads can call `incrementAndGet()` concurrently without losing increments. Each call returns a unique post-increment value in the atomic integer's update sequence.

If the number of active requests is needed, it must be decremented on all exit paths:

```java
final AtomicInteger active = new AtomicInteger(0);

public void handle() {
    active.incrementAndGet();
    try {
        process();
    } finally {
        active.decrementAndGet();
    }
}
```

This pattern keeps the counter balanced even when processing throws an exception. However, if you need to limit the number of concurrent requests, a single atomic counter is not enough: checking the threshold and incrementing must be one atomic conditional operation, or use a `Semaphore`.

### 3.2. Difference between getAndIncrement and incrementAndGet

```java
AtomicInteger value = new AtomicInteger(10);

int before = value.getAndIncrement(); // before = 10, value = 11
int after = value.incrementAndGet();  // after = 12, value = 12
```

Method names indicate when the result is retrieved:

- `getAndIncrement()`: returns the old value, then increments.
- `incrementAndGet()`: increments, then returns the new value.
- `getAndAdd(delta)` and `addAndGet(delta)` follow the same rule with `delta`.

Do not misuse the return value when assigning sequence numbers or checking thresholds.

## 4. AtomicLong: long counters and sequence numbers

`AtomicLong` provides operations similar to `AtomicInteger` but manages a 64-bit `long` value:

```java
final AtomicLong sequence = new AtomicLong(0L);

public long nextId() {
    return sequence.incrementAndGet();
}
```

Threads calling `nextId()` receive atomically incremented values within the same instance. This is useful for in-process sequences, but does not produce cluster-wide unique IDs if multiple JVMs start from the same value. Distributed systems require namespaces, database sequences, distributed ID generators, or another sequence allocation mechanism.

### 4.1. Overflow

`int` and `long` have finite ranges. When incremented beyond the maximum value, Java integer arithmetic wraps around in two's complement representation; atomic classes do not automatically throw exceptions on overflow.

If overflow is valid, define clearly how to interpret it. If it is not allowed, conditional checking and updating are needed:

```java
final AtomicLong sequence = new AtomicLong(0L);

long nextSequence() {
    while (true) {
        long current = sequence.get();
        if (current == Long.MAX_VALUE) {
            throw new IllegalStateException("sequence exhausted");
        }

        long next = current + 1L;
        if (sequence.compareAndSet(current, next)) {
            return next;
        }
    }
}
```

If another thread updates before CAS succeeds, the loop re-reads the new value and retries. Do not assume read-add-write is atomic without CAS or the corresponding read-modify-write API.

## 5. CAS: compare-and-set

CAS is an atomic operation with three parts:

1. Read the current value.
2. Compare with the expected value.
3. If equal, replace with the new value; if different, leave unchanged.

The entire check and replacement occurs as one atomic operation. For atomic classes, the typical method is `compareAndSet(expected, update)`.

```text
compareAndSet(expected, update)

Giá trị hiện tại == expected?
       /             \
     Có               Không
     |                  |
Ghi update          Giữ nguyên
Trả true            Trả false
```

Example transitioning state only when in `READY`:

```java
final AtomicInteger state = new AtomicInteger(0);
final int READY = 0;
final int RUNNING = 1;

boolean claimJob() {
    return state.compareAndSet(READY, RUNNING);
}
```

Only one thread can transition the state from `READY` to `RUNNING`. Another thread seeing `RUNNING` will receive `false`.

### 5.1. CAS loop for complex conditions

When the API does not provide a built-in suitable update operation, a CAS loop can be written:

```java
final AtomicInteger maximum = new AtomicInteger(0);

void recordIfGreater(int candidate) {
    while (true) {
        int current = maximum.get();
        if (candidate <= current) {
            return;
        }

        if (maximum.compareAndSet(current, candidate)) {
            return;
        }
        // Thread khác đã cập nhật; đọc lại và kiểm tra lại.
    }
}
```

The loop terminates when `candidate` is no longer greater than the current value or when CAS succeeds. This is a safe maximum-update pattern when multiple threads compete.

### 5.2. Do not place side effects inside a CAS loop

CAS can fail because another thread updated first. Therefore, code inside the loop may run multiple times:

```java
while (true) {
    int current = count.get();
    int next = calculateNext(current);
    if (count.compareAndSet(current, next)) {
        break;
    }
}
```

`calculateNext` must be safe to re-run and preferably pure computation. Do not send emails, write to a database, increment another counter, or call external APIs before CAS succeeds; if CAS fails, side effects may repeat even though the main update has not been committed.

## 6. Atomic update functions since Java 8

Since Java 8, `AtomicInteger` and `AtomicLong` add methods such as `updateAndGet`, `getAndUpdate`, `accumulateAndGet`, and `getAndAccumulate`. They accept a function to compute the new value and use an atomic update mechanism:

```java
AtomicInteger count = new AtomicInteger(10);

int updated = count.updateAndGet(current -> current + 5);
// updated = 15
```

Or:

```java
AtomicLong total = new AtomicLong(100L);

long previous = total.getAndUpdate(current -> current * 2L);
// previous = 100, total = 200
```

The function may be re-evaluated if contention causes CAS to fail. Thus, the function must have no side effects or must tolerate multiple executions. Rely only on the input value to compute the output value.

These lambda methods belong to Java 8+ and are not in the Java 5 baseline. If code must compile on JDK 5, use available operations such as `compareAndSet` in a loop or direct read-modify-write operations.

## 7. How do atomic and volatile differ?

`volatile` guarantees visibility and access ordering under the Java Memory Model for a single variable, but does not make a read-modify-write sequence atomic.

Unsafe example:

```java
private volatile int count;

void increment() {
    count++; // Đọc, cộng, ghi là nhiều bước.
}
```

Two threads can both read `count = 5`, both compute 6, and both write 6. One increment is lost even though the field is `volatile`.

Using atomic:

```java
private final AtomicInteger count = new AtomicInteger(0);

void increment() {
    count.incrementAndGet();
}
```

`incrementAndGet()` performs an atomic read-modify-write. If you only need to publish a single value and have no updates depending on the old value, `volatile` may suffice. If conditional updates or atomic increments/decrements are needed, use an atomic class or a lock.

| Need | `volatile` | Atomic variable |
| --- | --- | --- |
| Read/write a single value with visibility | Yes | Yes |
| Increment/decrement without lost updates | No with `++` | Yes with `incrementAndGet()` |
| Compare-and-set | No | Yes |
| Atomic update based on old value | No with regular read/write sequence | Yes via CAS or update methods |
| Protect multi-variable invariants | No | Not automatically |

## 8. Atomic vs. synchronized/Lock

Atomic classes suit simple state that can be updated via a single value. Locks suit cases where a critical section includes multiple operations or multiple variables that must change together.

| Criterion | Atomic variable | `synchronized` / `Lock` |
| --- | --- | --- |
| Self-protected scope | A single atomic value | The entire locked code region |
| Conditional update | CAS and update APIs | Can check then update inside critical section |
| Multiple fields must stay consistent | Must encapsulate into one state or add coordination | More natural when all accesses use the same lock |
| Condition waiting | No direct Condition | Has `Condition` or `wait/notify` |
| High contention | CAS retries may loop many times | Threads may block; performance depends on workload |

Do not replace a lock with an atomic just because atomics seem lighter. If an operation must update `balance`, `reserved`, and `auditState` together, a single atomic integer cannot protect the overall invariant.

## 9. Using AtomicReference when state consists of multiple fields

When multiple fields must change together, you can encapsulate them in an immutable object and store that object in an `AtomicReference`. CAS will replace the entire reference as one operation:

```java
import java.util.concurrent.atomic.AtomicReference;

final class AccountState {
    final int available;
    final int reserved;

    AccountState(int available, int reserved) {
        this.available = available;
        this.reserved = reserved;
    }
}

final AtomicReference<AccountState> state =
        new AtomicReference<AccountState>(
                new AccountState(100, 0));

void reserve(int amount) {
    if (amount <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }

    while (true) {
        AccountState current = state.get();
        if (current.available < amount) {
            throw new IllegalStateException("insufficient balance");
        }

        AccountState next = new AccountState(
                current.available - amount,
                current.reserved + amount);

        if (state.compareAndSet(current, next)) {
            return;
        }
    }
}
```

Both `available` and `reserved` are replaced together because they reside in a newly created object published by CAS. The `final` fields prevent the state from being modified after creation.

`AtomicReference.compareAndSet` compares references by identity, without calling `equals()`. Therefore, inside the loop, you must use the exact object reference just read as the expected value. If a thread replaces the state and then puts the old reference back, the ABA problem can appear in some designs; when detecting version changes is also needed, consider `AtomicStampedReference` or include a version in the state.

AtomicReference only protects swapping the reference. If the stored object is mutable and continues to be modified after publication, those mutations need separate synchronization. Immutable state helps keep the contract clearer.

## 10. LongAdder for high-contention statistics counters

Since Java 8, `LongAdder` provides an accumulating counter designed for updates from multiple threads under high contention:

```java
import java.util.concurrent.atomic.LongAdder;

final LongAdder requests = new LongAdder();

void onRequest() {
    requests.increment();
}

long currentTotal() {
    return requests.sum();
}
```

`LongAdder` distributes updates across multiple internal cells under contention and aggregates them when `sum()` is called. This often improves throughput for metrics, statistics, or accumulated counts.

Distinction:

- Use `AtomicLong` when you need a single value with atomic updates, CAS, sequences, or logic decisions based on the exact value of an update.
- Use `LongAdder` for statistics counters with many writers; `sum()` during concurrent updates is not an atomic snapshot at a single point in time.
- `LongAdder` does not provide `compareAndSet` and is not suitable for enforcing logic limits such as "allow at most N active requests".

`LongAdder` is not part of Java 5; it is a Java 8+ utility that remains useful in modern Java.

## 11. Memory visibility and publication

Atomic classes provide memory effects under the Java Memory Model. Basic read/write operations have semantics corresponding to volatile access; compare-and-set and read-modify-write operations additionally combine checking and updating into one atomic operation.

A write to an atomic variable has the effect of a volatile write; a corresponding read has the effect of a volatile read. When a reader observes that write through the same atomic variable, the volatile write happens-before the volatile read. This is a useful visibility mechanism when one thread prepares state and then publishes a flag or a reference:

```java
final class Snapshot {
    int version;
    String endpoint;
}

final AtomicReference<Snapshot> current =
        new AtomicReference<Snapshot>();

void publish() {
    Snapshot snapshot = new Snapshot();
    snapshot.version = 3;
    snapshot.endpoint = "https://api.internal";
    current.set(snapshot); // Công bố object đã được khởi tạo.
}

void readPublished() {
    Snapshot snapshot = current.get();
    if (snapshot != null) {
        use(snapshot.version, snapshot.endpoint);
    }
}
```

When a reader obtains a reference published by a writer through an atomic variable, initialization operations prior to `set` are published to the reader. However, if the writer continues modifying mutable fields of the object after `set` while readers are accessing it, those subsequent mutations require separate synchronization. Publication does not make a mutable object immutable or thread-safe.

For state replaced by version, prefer immutable objects with `final` fields. Then the writer creates a new snapshot and sets/CASes the reference; readers hold a consistent snapshot without needing the writer to modify the published object.

## 12. Limits and progress guarantees

Atomic variables make operations on a value atomic, but do not guarantee that the entire application algorithm always finishes quickly.

- A CAS loop can retry many times under high contention.
- A thread can repeatedly fail CAS while other threads succeed; there is no fairness guarantee for individual callers.
- A lock-free algorithm can guarantee overall system progress without necessarily ensuring every thread finishes within a deadline.
- Atomic variables do not make I/O, database transactions, or external side effects atomic.

If an operation may run for a long time or needs to wait for a condition, use a queue, semaphore, lock, or appropriate executor instead of spinning continuously around CAS.

## 13. Common mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Using `volatile int` and calling `count++` | Increment is a read-modify-write sequence | Use `AtomicInteger` or a lock |
| Using `get()` then `set(get() + 1)` | Two threads can overwrite updates | Use `incrementAndGet()` or `getAndAdd()` |
| Confusing `getAndIncrement()` with `incrementAndGet()` | One returns the old value, the other returns the new value | Choose according to the value needed |
| Assuming `compareAndSet` always succeeds | Another thread may update first | Check the boolean and retry if appropriate |
| Putting side effects inside a CAS loop | CAS failure can cause side effects to repeat | Keep pure computation in the loop; perform side effects after commit |
| Using AtomicBoolean as a distributed lock | Each JVM has its own instance | Use an inter-process coordination mechanism |
| Using AtomicInteger to enforce a quota via `if (get() < limit)` then incrementing | Check and increment are separated | Use a CAS loop or `Semaphore` |
| Thinking an atomic object makes a mutable value thread-safe | Atomic only protects the internal reference/primitive | Use an immutable value or separate synchronization |
| Thinking atomic protects multiple fields | Each atomic variable is independent | Encapsulate immutable state in `AtomicReference` or use a lock |
| Using AtomicLong sequence across multiple JVMs | Each process has its own counter | Use a distributed ID/sequence generator |
| Ignoring overflow | `int`/`long` can wrap around | Define a policy and check before updating |
| Using LongAdder for decisions requiring exact CAS | `sum()` is not an atomic snapshot during updates | Use AtomicLong or a lock matching the invariant |
| Using an update function with side effects | Function may be called again when CAS fails | Compute only from input, without creating side effects |

## 14. Practice exercises

### Exercise 1 — Is volatile enough for a counter?

```java
private volatile int count = 0;

void increment() {
    count++;
}
```

**Question:** If multiple threads call `increment()` concurrently, is `count` guaranteed to increment the exact number of times?

**Answer:** No. `count++` consists of read, add, and write; multiple threads can read the same value and write the same result. Use `AtomicInteger.incrementAndGet()` or a lock.

### Exercise 2 — Only one thread claims the state

Multiple threads simultaneously call `compareAndSet(false, true)` on an `AtomicBoolean` that is currently `false`. How many threads receive `true`?

**Answer:** Only one thread succeeds in transitioning the state from `false` to `true`; the remaining threads receive `false` if no intervening reset operation occurs.

### Exercise 3 — Old or new value?

```java
AtomicInteger number = new AtomicInteger(7);
int a = number.getAndIncrement();
int b = number.incrementAndGet();
```

**Answer:** `a` equals 7; after the first statement the value is 8. `b` equals 9; the final value is 9.

### Exercise 4 — Can CAS fail?

A thread reads `current = 10` and computes `next = 11`; before it runs CAS, another thread updates the value to 12. Does CAS with expected 10 succeed?

**Answer:** No. The current value no longer equals expected 10, so CAS returns `false` and does not write 11. The first thread must read again and recompute according to the new state.

### Exercise 5 — AtomicLong or LongAdder?

A metrics counter has hundreds of threads incrementing continuously; the application only needs the latest total for display. Which class should be considered?

**Answer:** `LongAdder` is usually suitable when contention is high and only aggregated metrics are needed. If CAS or exact logic decisions based on a single value are needed, use `AtomicLong`.

### Exercise 6 — Protecting two fields

A state consists of `available` and `reserved`, requiring their sum to always equal 100. Do two separate `AtomicInteger` instances protect the invariant?

**Answer:** No. Two updates can be observed by another thread in an intermediate state. Encapsulate both fields in an immutable object and update a single `AtomicReference` with CAS, or use a shared lock.

### Exercise 7 — Side effects in a CAS loop

A CAS loop sends a notification before calling `compareAndSet`. When CAS fails, the loop runs again. What can happen?

**Answer:** The notification may be sent multiple times even though only one atomic update succeeded. Move side effects after CAS succeeds and use idempotency if external side effects need duplicate protection.

## Takeaways

- `AtomicBoolean`, `AtomicInteger`, and `AtomicLong` provide atomic operations on a single value and memory visibility under the Java Memory Model.
- Use `incrementAndGet`, `getAndAdd`, `getAndSet`, or `compareAndSet` instead of a regular read-modify-write sequence.
- CAS updates only when the current value still equals the expected state; check the result and retry when needed.
- Functions used in CAS loops or update APIs must have no side effects because they may be evaluated multiple times.
- Atomic variables do not automatically protect multi-field invariants, mutable objects, databases, or multiple JVMs.
- Use `AtomicReference` with immutable state when multiple fields must change together; consider ABA if state can return to the same reference/value.
- `LongAdder` from Java 8 fits high-contention metrics; `AtomicLong` fits when CAS and a single value for logic decisions are needed.
- Atomics do not guarantee fairness or completion time for individual threads; choose locks, semaphores, queues, or executors when waiting and complex coordination are needed.
