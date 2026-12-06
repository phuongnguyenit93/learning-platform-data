# Limitations of Atomics for Multi-Field Invariants

## 1. What do atomic variables protect?

The `AtomicInteger`, `AtomicLong`, `AtomicBoolean`, and `AtomicReference` classes provide atomic operations on a single atomic variable. Multiple threads can read, write, or update that variable concurrently using operations such as `get`, `set`, `incrementAndGet`, and `compareAndSet` without manually locking around that variable itself.

The crucial limitation is: **each atomic operation protects only the state that operation represents**. Two separate atomic variables do not automatically form a shared transaction. If a business rule involves multiple fields, multiple variables, or multiple objects, updating each variable atomically does not guarantee the entire invariant holds at every observation point.

For example, a system managing two account balances must keep the total money constant and forbid negative balances. Using two `AtomicLong` instances allows each balance to be updated atomically, yet does not make debiting one account and crediting the other occur as a single operation.

In modern Java, there are three common design approaches:

- Group related fields into an immutable object and replace the whole object through a single `AtomicReference`.
- Use `synchronized` or `Lock` to protect the entire group of fields within one critical section.
- Use storage-system transactions when an invariant spans multiple records or external resources.

## 2. Distinguishing atomicity, visibility, and invariants

These three concepts are related but do not replace one another:

| Concept | Question to answer | Example |
| --- | --- | --- |
| Atomicity | Can an operation be observed in a partial state? | `compareAndSet(old, next)` replaces a reference in one operation |
| Visibility | Do other threads see published changes? | `AtomicReference.get()` sees an object published via `set()`/CAS |
| Invariant | Does a set of rules across multiple values always hold? | The sum of two balances stays constant and each balance is non-negative |

An atomic operation can have good memory visibility and still fail to protect a multi-variable invariant. Example:

```java
AtomicLong source = new AtomicLong(100);
AtomicLong destination = new AtomicLong(50);

source.addAndGet(-10);
destination.addAndGet(10);
```

Each `addAndGet` call is atomic on its respective variable. However, between the two calls, another thread can observe `source = 90` and `destination = 50`. The combined state at that moment does not reflect a completed transfer.

Therefore, when designing concurrent code, identify the invariant first, and then choose a synchronization mechanism whose scope covers the entire invariant.

## 3. Bug example: two AtomicLong instances do not form a transaction

Suppose an object manages transferring money from a source account to a destination account. Rules:

1. Each account's balance must not be negative.
2. The total balance of both accounts remains unchanged after a transfer.
3. If the source account has insufficient funds, the transfer fails and neither account changes.

An error-prone implementation:

```java
import java.util.concurrent.atomic.AtomicLong;

public final class UnsafeTransfer {
    private final AtomicLong source = new AtomicLong(10);
    private final AtomicLong destination = new AtomicLong(20);

    public boolean transfer(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (source.get() < amount) {
            return false;
        }

        source.addAndGet(-amount);
        destination.addAndGet(amount);
        return true;
    }
}
```

If two threads concurrently call `transfer(7)` when the source balance is 10, both can read 10 in the check step. Then both subtract 7. The source balance becomes -4, even though each individual `addAndGet` is atomic.

The issue lies in the sequence of operations:

```text
Thread A                 Thread B
--------                 --------
đọc source = 10
                         đọc source = 10
kiểm tra đủ tiền
                         kiểm tra đủ tiền
trừ 7
                         trừ 7
cộng 7 vào đích
                         cộng 7 vào đích

Kết quả: source = -4
```

Checking the condition and changing the value are two separate operations. The atomicity of each `AtomicLong` does not combine them into one atomic operation.

### 3.1. Using CAS on a single variable is still not enough for two fields

We could fix the source debit step with a `compareAndSet` loop so it does not subtract when the balance has changed:

```java
boolean debit(long amount) {
    if (amount <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }
    while (true) {
        long current = source.get();
        if (current < amount) {
            return false;
        }
        if (source.compareAndSet(current, current - amount)) {
            return true;
        }
    }
}
```

This protects the source balance from being debited beyond available funds. However, after debiting the source succeeds and before crediting the destination, a reader can still observe a reduced total. If crediting the destination fails due to an exception or a thread stops at an unexpected point, the state can remain skewed long-term.

CAS on `source` protects only `source`. It does not lock `destination` and does not create a transaction between the two variables.

## 4. Start from the business invariant

Before choosing atomics or locks, explicitly write down the rules that must always hold. For the transfer example:

\[
source \geq 0
\]

\[
destination \geq 0
\]

\[
source + destination = total
\]

A valid change transfers `amount` from source to destination:

\[
(source, destination)
\rightarrow
(source - amount,\ destination + amount)
\]

Both values must change as a single unified logical state. Readers of the state must never see half of a transaction.

This signals that the unit of synchronization should be **the pair of balances**, rather than each balance independently.

## 5. Approach 1: grouping immutable state into AtomicReference

`AtomicReference<T>` performs atomic operations on a single reference. If the reference points to an immutable object containing all related fields, the entire state can be replaced with a single CAS.

The example below uses an immutable `Balances` object. Each object contains both the source and destination balances. An updating thread creates a new state and uses `compareAndSet` to replace the reference if the old state is still current.

```java
import java.util.concurrent.atomic.AtomicReference;

public final class AccountTransfer {
    public static final class Balances {
        private final long source;
        private final long destination;
        private final long total;

        private Balances(long source, long destination, long total) {
            if (source < 0 || destination < 0) {
                throw new IllegalArgumentException("negative balance");
            }
            if (Math.addExact(source, destination) != total) {
                throw new IllegalArgumentException("total is inconsistent");
            }
            this.source = source;
            this.destination = destination;
            this.total = total;
        }

        public long source() {
            return source;
        }

        public long destination() {
            return destination;
        }

        public long total() {
            return total;
        }
    }

    private final AtomicReference<Balances> state;

    public AccountTransfer(long initialSource, long initialDestination) {
        long total = Math.addExact(initialSource, initialDestination);
        state = new AtomicReference<>(
                new Balances(initialSource, initialDestination, total));
    }

    public boolean transfer(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        while (true) {
            Balances current = state.get();
            if (current.source() < amount) {
                return false;
            }

            long nextDestination = Math.addExact(
                    current.destination(), amount);
            Balances next = new Balances(
                    current.source() - amount,
                    nextDestination,
                    current.total());

            if (state.compareAndSet(current, next)) {
                return true;
            }
            // Một luồng khác đã thay state; đọc lại và tính lại.
        }
    }

    public Balances snapshot() {
        return state.get();
    }
}
```

### 5.1. Why does this approach preserve the invariant?

- `Balances` is immutable: `final` fields, no setters, and unchanged after creation.
- Each new state contains both balances, with no moment where only one field inside the object is updated.
- The constructor validates non-negative balances and constant total.
- `compareAndSet(current, next)` replaces the reference only if the current state is still the exact `current` object the thread read.
- If another thread updated first, CAS fails; the current thread reads the new state and recomputes.

Readers calling `snapshot()` receive only one reference to an immutable object. Thus, they read a consistent pair of balances belonging to the same state version.

### 5.2. How does CAS compare references?

With `AtomicReference`, `compareAndSet(expected, update)` compares the current reference with `expected` by identity (`==`), without calling `equals()`. This fits the example because each update creates a new `Balances` object.

Do not replace the state object with a mutable object and continue modifying its fields after publication. Doing so allows the reference to stay unchanged while internal contents change, breaking the immutable snapshot model.

### 5.3. Readers must read a single snapshot

Write:

```java
AccountTransfer.Balances snapshot = accountTransfer.snapshot();
long source = snapshot.source();
long destination = snapshot.destination();
long total = snapshot.total();
```

Do not call `snapshot()` separately for each field:

```java
long source = accountTransfer.snapshot().source();
long destination = accountTransfer.snapshot().destination();
```

Two reads may retrieve two different versions if a transaction occurs between them. Each `AtomicReference.get()` is an atomic reference read, but two separate `get()` calls do not form a shared snapshot.

## 6. Approach 2: protecting multiple fields with synchronized or Lock

CAS is not always the best choice. If an invariant involves multiple business steps or multiple data structures, a shared lock is often easier to understand and maintain.

Example using `synchronized`:

```java
public final class LockedTransfer {
    private long source;
    private long destination;

    public LockedTransfer(long source, long destination) {
        if (source < 0 || destination < 0) {
            throw new IllegalArgumentException();
        }
        this.source = source;
        this.destination = destination;
    }

    public synchronized boolean transfer(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (source < amount) {
            return false;
        }

        long nextDestination = Math.addExact(destination, amount);
        source -= amount;
        destination = nextDestination;
        return true;
    }

    public synchronized long[] snapshot() {
        return new long[] { source, destination };
    }
}
```

Here both `transfer` and `snapshot` use the same monitor. A reader cannot interleave between the two assignments in `transfer`, so it never observes partial state.

`ReentrantLock` can be used if timeouts, interruption, or multiple conditions are needed. The principle remains the same: all read/write paths related to the invariant must acquire the same lock.

### 6.1. AtomicReference or Lock?

| Criterion | AtomicReference with immutable state | synchronized / Lock |
| --- | --- | --- |
| Unit of update | One reference containing the entire state | The entire critical section |
| Coordination style | CAS and retry on conflict | Other threads wait to acquire the lock |
| Suitable for | Compact, immutable state with recomputable updates | Multi-step business logic, multiple objects, or needing conditions |
| Cost under contention | May retry many times and allocate new objects | May wait on lock; less need to recompute the entire operation |
| Main risks | CAS loop, ABA, update function re-invoked | Forgetting to unlock with `Lock`, deadlock, overly wide lock scope |
| Reader | Reads one snapshot with a single `get()` | Acquires the same lock when reading snapshot |

Neither choice is always faster. Benchmark under realistic workloads and prioritize clarity in expressing the invariant.

## 7. updateAndGet and limits of update functions

`AtomicReference` provides `updateAndGet`, `getAndUpdate`, `accumulateAndGet`, and `getAndAccumulate`. They help write state update operations functionally:

```java
import java.util.concurrent.atomic.AtomicReference;

// Trong AccountTransfer, state và Balances đã được khai báo như ví dụ trên.
Balances updated = state.updateAndGet(current -> {
    if (current.source() < 1) {
        return current;
    }
    long nextDestination = Math.addExact(current.destination(), 1);
    return new Balances(
            current.source() - 1,
            nextDestination,
            current.total());
});
```

Update-style methods may re-apply the function under contention between threads. Therefore, the function must be **side-effect-free** and safe to run multiple times:

- Do not send emails or messages.
- Do not write to a database.
- Do not increment an external counter.
- Do not perform an I/O operation allowed to run only once.
- Only compute the new state object from the current value.

If an update needs to be rejected when conditions are not met, an explicit CAS loop is often clearer because it can check before creating a new state and return a success/failure result.

Do not put service calls or slow logic inside an update function. The function may be re-executed multiple times and prolong contention.

## 8. Per-element atomicity does not protect whole-array invariants

`AtomicIntegerArray` and `AtomicReferenceArray` provide atomic operations at individual positions. They do not automatically create transactions across multiple indices.

Quantity array example:

```java
import java.util.concurrent.atomic.AtomicIntegerArray;

AtomicIntegerArray stock = new AtomicIntegerArray(2);
stock.set(0, 10);
stock.set(1, 20);

stock.getAndAdd(0, -3);
stock.getAndAdd(1, 3);
```

Each index is updated atomically, yet a reader can observe the array between the two updates. If a business rule requires the sum of both warehouses to remain constant in every snapshot, a shared lock or replacing the entire array state with a reference to an immutable snapshot is required.

Do not confuse "a structure with atomic elements" with "a structure with atomic multi-element operations".

## 9. LongAdder does not replace atomic state for invariants

`LongAdder` fits statistics counters updated by many threads. It distributes contention to improve throughput in some workloads, yet `sum()` during concurrent updates is not an atomic snapshot of all additions.

Suitable example:

```java
import java.util.concurrent.atomic.LongAdder;

LongAdder requests = new LongAdder();
requests.increment();
long approximateDuringUpdates = requests.sum();
```

An unsuitable example is using two `LongAdder` instances to represent two parts of an invariant that must be observed consistently, such as used amount and remaining amount in a quota. Readers can read the two sums at different times; separate additions/subtractions also do not create a transaction.

Choose `LongAdder` for statistics and telemetry when observing a sum during updates is acceptable. If a linearized value per operation is needed or a relationship between multiple fields must hold, choose `AtomicLong`, `AtomicReference` with immutable state, or an appropriate lock.

## 10. Invariants beyond a single object

`AtomicReference` only makes replacing a single reference atomic. If logical state includes:

- An object on the heap and a file.
- A database record and a message sent to a broker.
- Two independent services.
- Multiple separate accounts or separate aggregates.

then swapping one reference in the JVM cannot turn external operations into a transaction.

For example, transferring money between two database rows cannot be guaranteed by updating an in-memory `AtomicReference`. The application needs database transactions, optimistic locking/version columns, or a distributed protocol matching consistency requirements.

Similarly, if updating an in-memory object and then sending a message to another system, the state may change while sending the message fails. An outbox, idempotent retries, or an appropriate transactional mechanism must be designed; atomic variables do not cross resource boundaries.

## 11. ABA and state versions

CAS typically checks whether the current value still equals the observed value. For references, comparison is by identity. A general problem is called **ABA**: a thread reads state A, another thread changes A to B and back to A, and the first thread's CAS can succeed despite intermediate changes.

With a newly created immutable object for each update like the `Balances` example, the new state has a different identity. Even if data returns to the same values using a new object, CAS based on the old reference still fails.

ABA can still occur if the application reuses the exact old object reference or uses an atomic value that can transition A → B → A. When detecting intermediate changes matters, you can attach a version/stamp to the state, use `AtomicStampedReference`, or design state with a monotonically increasing sequence number.

Not every CAS loop needs a stamped reference. Add a version only when the algorithm depends on distinguishing two occurrences of the same value.

## 12. Memory visibility when using AtomicReference

Atomic classes provide memory effects specified by the API. Publishing an immutable object via `AtomicReference.set()` or CAS allows threads reading the reference via `get()` to see the state initialized prior to publication.

Example:

```java
import java.util.concurrent.atomic.AtomicReference;

final class Settings {
    final String endpoint;
    final int timeoutMillis;

    Settings(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

AtomicReference<Settings> current = new AtomicReference<>();

// Publisher
current.set(new Settings("https://api.example", 1_000));

// Reader
Settings settings = current.get();
if (settings != null) {
    use(settings.endpoint, settings.timeoutMillis);
}
```

`final` fields and immutable objects make snapshots easy to reason about. If an object is mutated after being placed into `AtomicReference`, replacing the reference does not automatically protect subsequent mutable field modifications. When state changes are needed, create a new object and publish via CAS, or protect the mutable object with a lock.

## 13. Choosing a mechanism by invariant scope

| Scope to protect | Usually suitable mechanism |
| --- | --- |
| An independent integer | `AtomicInteger` or `AtomicLong` |
| A status flag | `AtomicBoolean` |
| A reference to an immutable snapshot | `AtomicReference<T>` |
| A multi-threaded statistics counter | `LongAdder` |
| Multiple fields within the same object | A shared lock or an `AtomicReference` to immutable state |
| Multiple objects within one JVM | Shared lock, immutable aggregate, or a coordinator with a synchronization protocol |
| Multiple records in a database | Database transactions or concurrency control |
| Multiple independent services/resources | Distributed protocols, idempotency, outbox/saga depending on requirements |

A useful rule: choose the atomic unit according to **the invariant unit**. If a rule requires three fields to remain consistent together, update and publish all three fields as one state, or lock all three fields.

## 14. Common mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Assuming two `AtomicInteger`s form a transaction | Each variable has its own linearization point | Group state or use a shared lock |
| Checking `get()` before calling `set()` | Another thread can change between the two steps | Use CAS for one variable or lock the entire sequence |
| CASing one field and then updating another | Readers can see partial state | CAS a single reference holding the entire state |
| Using multiple `get()` calls to build a snapshot | Reads can retrieve different versions | Read one immutable object via a single `get()` |
| Putting side effects inside `updateAndGet` | Function may be called again under contention | Pure function; perform side effects after commit with an appropriate mechanism |
| Using `LongAdder` for invariants needing an exact snapshot | `sum()` is not an atomic snapshot during updates | Use `AtomicReference`/`AtomicLong` or a lock |
| Putting a mutable object in `AtomicReference` and mutating in place | Reference stays unchanged while inner fields lack protection | Use immutable state or a lock |
| Thinking CAS solves database transactions | `AtomicReference` operates only at the JVM reference scope | Use database transactions/concurrency control |
| Ignoring ABA in history-dependent algorithms | Value can return to old state after intermediate changes | Attach a version/stamp when distinguishing is needed |
| Premature lock-free optimization | CAS loops can retry heavily and be hard to verify | Prioritize clear invariants, benchmark before optimizing |

## 15. Self-check exercises

### Exercise 1: Two atomic variables

A program uses two `AtomicInteger` variables to store `available` and `reserved`, with the invariant `available + reserved = capacity`. On each transfer of one unit, the program decrements `available` and then increments `reserved`. What can a reader see?

**Answer:** A reader can observe between the two operations and see a sum smaller than `capacity`. Each variable is updated atomically, yet the pair of values is not changed as one unit.

### Exercise 2: Check-then-act

Why does `if (balance.get() >= amount) balance.addAndGet(-amount)` fail to guarantee a non-negative balance?

**Answer:** Two threads can both read a sufficient balance before either subtracts. A CAS loop on one variable can protect that condition, but if the transaction also updates another variable, a broader mechanism is needed.

### Exercise 3: Immutable state

A state consists of two balances that must keep their sum constant. How should `AtomicReference` be used?

**Answer:** Encapsulate both balances in an immutable object, create a new object for each transaction, and `compareAndSet` the reference from the old snapshot to the new snapshot. Readers fetch the reference once to read a consistent pair of values.

### Exercise 4: Multiple get calls

Why should `atomicReference.get()` not be called separately for each field when a snapshot is needed?

**Answer:** An update can occur between two `get` calls, causing fields to be read from different versions. Retrieve the snapshot object once and read all fields from that object.

### Exercise 5: updateAndGet

Should an email be sent inside a lambda passed to `updateAndGet`?

**Answer:** No. The function can be re-applied when CAS fails due to contention. Side effects can execute multiple times. Compute only the new state in the function and handle side effects with a separate mechanism after the update succeeds.

### Exercise 6: LongAdder

Should two `LongAdder` instances be used for `used` and `remaining` if the invariant `used + remaining = limit` is required at every snapshot?

**Answer:** No. The two sums can be observed at different moments and `LongAdder` does not provide a joint atomic snapshot. Use an immutable state in `AtomicReference` or a shared lock.

### Exercise 7: Choosing Lock or AtomicReference

An operation must check three conditions, update four mutable objects, and write a log inside the business scope. Should you start with CAS or a lock?

**Answer:** A shared lock is usually easier to express and verify. Do not put logging or side effects inside a CAS update function because the function can run again. If there is an external transaction, use an appropriate transaction mechanism.

### Exercise 8: ABA

A thread reads reference A. Another thread replaces A with B and then puts the exact original object A back. Why might CAS fail to detect the intermediate change?

**Answer:** `AtomicReference` CAS only compares the current reference with `expected` by identity. If the exact original object A returns, the comparison still succeeds. A version/stamp can be attached if the algorithm needs to detect change history.

## 16. Reference materials

- [Java SE 25 API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): `compareAndSet`, `updateAndGet`, and memory effects.
- [Java SE 25 API — AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic operations on an integer.
- [Java SE 25 API — AtomicLong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): atomic operations on a `long`.
- [Java SE 25 API — AtomicStampedReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicStampedReference.html): combining a reference with a stamp to detect certain ABA cases.
- [Java SE 25 API — LongAdder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): accumulating counter for concurrent statistics updates.
- [Java Language Specification — Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): memory relationships in Java.

**Takeaway:** Atomics protect operations on a single variable or a single reference. When an invariant spans multiple fields, group them into an immutable state and replace it with a single CAS on `AtomicReference`, or protect the entire group of fields with a lock. Do not mistake multiple separate atomic operations for a transaction.
