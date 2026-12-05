# Per-Element Atomicity vs. Whole-Array Atomicity

## 1. Why distinguish per-element atomicity from whole-array atomicity?

In multithreaded programs, an array often holds counters, states, or quantities by category. Multiple threads may update different positions while another thread reads multiple positions to compute a total or check a shared invariant.

`AtomicIntegerArray`, `AtomicLongArray`, and `AtomicReferenceArray` provide atomic operations per element. A single read, write, compare-and-set, or read-modify-write on one index is executed as an atomic operation for that index.

However, **a series of operations across multiple indices does not automatically become an atomic transaction for the entire array**. Another thread can observe intermediate state between two updates; a loop reading elements one by one can also combine values observed at different points in time.

This is an important boundary when choosing a data structure:

- If each index is an independent variable, an atomic array is usually suitable.
- If multiple indices must change together to maintain an invariant, a coordination mechanism at the whole-state level is needed, such as a lock or an immutable snapshot published via `AtomicReference`.
- If only an aggregate counter is needed, a single atomic scalar may be simpler than an array.

Atomic array APIs were introduced in Java 5 and still apply in modern Java. This lesson belongs to the **Atomic Variables** chapter of the `JAVA_VERSION_JAVA5` module.

After this lesson, you can:

1. Distinguish atomicity of a single element from atomicity of the entire array.
2. Use `AtomicIntegerArray`, `AtomicLongArray`, and `AtomicReferenceArray` for their intended purpose.
3. Understand CAS on a single index and the limits of multiple consecutive CAS calls.
4. Explain memory visibility when reading/writing individual elements.
5. Identify inconsistent read snapshots and multi-element invariants.
6. Choose a lock or an immutable aggregate to update multiple positions at once.
7. Distinguish an atomic array from an array holding separate atomic objects.

## 2. What do atomic arrays provide?

The atomic array classes reside in `java.util.concurrent.atomic`:

| Type | Value per element | When to use |
| --- | --- | --- |
| AtomicIntegerArray | int | Counters or integer states by index |
| AtomicLongArray | long | Large counters, sequences, or 64-bit metrics |
| AtomicReferenceArray<E> | Reference to object | Each slot points to a state/object that can be replaced atomically |

The length of an atomic array is fixed upon creation. Element update operations do not add or remove slots and do not turn the array into a resizable collection.

Example:

```java
import java.util.concurrent.atomic.AtomicIntegerArray;

AtomicIntegerArray counts = new AtomicIntegerArray(4);

counts.set(0, 10);
counts.incrementAndGet(0);

int current = counts.get(0); // 11
```

`set(0, 10)` writes the value at index 0. `incrementAndGet(0)` atomically increments that element itself and returns the value after incrementing. `get(0)` atomically reads the value at index 0.

### 2.1. Common operations

| Method | Meaning |
| --- | --- |
| get(index) | Read a single element |
| set(index, value) | Write a single element |
| getAndSet(index, value) | Replace the value and return the old value |
| compareAndSet(index, expect, update) | Update only if current value equals expected |
| getAndIncrement(index) | Increment by one, return old value |
| incrementAndGet(index) | Increment by one, return new value |
| getAndAdd(index, delta) | Add delta, return old value |
| addAndGet(index, delta) | Add delta, return new value |

These read-modify-write methods operate atomically on **a single index**. There is no overload taking a set of indices to update the whole group as one transaction.

### 2.2. Length and initialization

An atomic array can be created with a length or with an input array:

```java
AtomicIntegerArray empty = new AtomicIntegerArray(3);

int[] initial = { 4, 8, 12 };
AtomicIntegerArray copied = new AtomicIntegerArray(initial);
```

The constructor taking an input array initializes the atomic array from that array's values; it creates its own internal storage state. Modifying the input array after the constructor returns is not a way to update the atomic array.

Retrieve the length via `length()`. Reading or writing an out-of-range index throws `IndexOutOfBoundsException`.

## 3. Atomicity of a single element

An operation on a single index has an atomic point of effect. If multiple threads concurrently call `incrementAndGet(2)`, every increment is counted toward that element; updates do not overwrite each other as in the ordinary read-modify-write pattern.

Example:

```java
import java.util.concurrent.atomic.AtomicIntegerArray;

final class ShardCounters {
    private final AtomicIntegerArray counts;

    ShardCounters(int shardCount) {
        counts = new AtomicIntegerArray(shardCount);
    }

    void record(int shard) {
        counts.incrementAndGet(shard);
    }

    int read(int shard) {
        return counts.get(shard);
    }
}
```

Multiple threads can call `record(3)` simultaneously. Atomic increment ensures no increment on element 3 is lost.

Operations on different indices do not create a shared critical section for the entire array. Thus, one thread updating index 0 and another thread updating index 1 can proceed independently according to per-element semantics.

### 3.1. Do not implement read-modify-write manually with get then set

The following pattern is not atomic:

```java
int oldValue = counts.get(index);
counts.set(index, oldValue + 1);
```

Two threads can read the same old value, compute the same new value, and overwrite each other, losing one increment.

Use the dedicated operation:

```java
counts.incrementAndGet(index);
```

Or use a CAS loop if the update has complex conditions.

### 3.2. CAS protects only the specified index

Example:

```java
boolean changed = counts.compareAndSet(2, 5, 6);
```

This operation succeeds only if the element at index 2 equals 5; it does not check or lock other indices. Another thread can still update index 0 or 1 while CAS is occurring.

CAS does not turn multiple consecutive calls into a shared transaction.

## 4. CAS loop example for a single element

When an update requires a condition, a CAS loop can be used:

```java
static int addIfNonNegative(
        AtomicIntegerArray values,
        int index,
        int delta) {

    for (;;) {
        int current = values.get(index);
        int next = current + delta;

        if (next < 0) {
            return current;
        }

        if (values.compareAndSet(index, current, next)) {
            return next;
        }
        // Một thread khác đã thay đổi index; đọc lại và thử lại.
    }
}
```

Each CAS updates only a single element. If another thread changes the same index after we read `current`, CAS fails; the loop reads the new value and recomputes.

For simple unconditional addition, prefer `addAndGet(index, delta)`. A CAS loop is useful when update logic depends on the current value.

### 4.1. Do not put side effects inside an update function that can retry

Java 8+ APIs such as `updateAndGet(index, function)` can re-invoke the update function when contention causes CAS to fail. The function should be pure and have no external side effects:

```java
int updated = values.updateAndGet(
        index,
        current -> current < 100 ? current + 1 : current);
```

Do not send emails, write to a database, or increment another counter inside the update function if those side effects are not allowed to repeat.
## 5. Atomic arrays and memory visibility

Read/write operations on an atomic element have memory semantics corresponding to volatile operations on that element variable:

- `get(index)` has the memory effect of a volatile read.
- `set(index, value)` has the memory effect of a volatile write.
- CAS and read-modify-write operations provide atomicity along with memory effects per the atomic API contract.

This enables a thread reading an index to observe updates published through the same synchronization mechanism. However, a write to index 0 does not automatically establish an ordering relationship for independent operations on index 1.

Example:

```java
AtomicIntegerArray state = new AtomicIntegerArray(2);

// Producer
state.set(0, 1);

// Consumer
int first = state.get(0);
```

`get(0)` reads the element with volatile read semantics and can observe the value published by `set(0, 1)` under the synchronization rules of the same atomic variable.

Do not generalize this to mean that merely reading index 0 automatically makes unrelated mutable fields elsewhere safe. Identify the exact published variable and required happens-before relationship.

### 5.1. AtomicReferenceArray publishes the reference, without making child objects immutable

Example:

```java
AtomicReferenceArray<Message> messages =
        new AtomicReferenceArray<>(10);

Message message = new Message();
message.initialize();
messages.set(0, message);

Message received = messages.get(0);
```

The `set`/`get` operations at index 0 provide publication semantics for the reference and initialization actions occurring before `set`. However, if the producer continues modifying mutable fields of `message` after `set` while the consumer reads, the atomic reference does not automatically protect those subsequent modifications.

Use immutable objects, defensive copies, or a separate synchronization mechanism for mutable state inside the object.

## 6. A loop reading an array is not an atomic snapshot

Suppose an array has two elements representing inventory quantity and reserved quantity. One thread updates both elements; another thread reads them sequentially:

```java
int available = state.get(0);
int reserved = state.get(1);
```

Each `get` is atomic for its respective index. However, two `get` calls do not form a single combined atomic operation. A writer can update between the two reads.

For example, the initial state is `available = 10`, `reserved = 0`. A writer transfers one unit:

1. Write `available` as 9.
2. Write `reserved` as 1.

A reader can read `available = 9` after step 1, then read `reserved = 0` before step 2. The reader observes the pair `(9, 0)`, even though valid business states before and after the transaction are `(10, 0)` or `(9, 1)`.

This is a **point-in-time inconsistent snapshot**: each element is read atomically, yet the entire set of values does not represent a single consistent state.

### 6.1. Summing with a loop is also not a snapshot

```java
long sum = 0;

for (int i = 0; i < counters.length(); i++) {
    sum += counters.get(i);
}
```

Each `get` is safe at the element level. However, while the loop runs, other threads can increment or decrement indices not yet read or already read. The resulting sum can combine values from different moments in time.

This may be an acceptable statistic if the application only needs an approximate observation. Do not use this result to decide a financial or business invariant requiring a consistent snapshot.

### 6.2. Copying element by element also does not create a snapshot

Creating a regular array by reading each index:

```java
int[] snapshot = new int[state.length()];

for (int i = 0; i < state.length(); i++) {
    snapshot[i] = state.get(i);
}
```

The destination array is a separate copy, but the values may have been read at different points in time. Copying does not automatically create atomicity for the whole snapshot.

If a consistent snapshot is needed, readers and writers must use the same synchronization protocol, or readers retrieve a reference to an atomically published immutable state.

## 7. Multi-element invariants cannot be maintained solely with per-index atomics

Suppose an array stores quantities across two warehouses. A business operation transfers one unit from warehouse A to warehouse B and requires the total quantity to remain constant.

If two separate operations are used:

```java
stock.addAndGet(0, -1);
stock.addAndGet(1, 1);
```

each individual operation is atomic. However, between the two operations, another thread can read or update the state. Atomic arrays do not provide a transaction spanning both indices.

Similarly, a condition like:

```java
if (stock.get(0) > 0 && stock.get(1) == 0) {
    stock.set(0, stock.get(0) - 1);
    stock.set(1, stock.get(1) + 1);
}
```

is a check-then-act sequence. The state can change between checking and updating; furthermore, the second `get` may read a different value than the first `get`.

**Per-element atomicity does not protect cross-element invariants.**

## 8. Approach 1: using a lock to protect the entire array

If multiple elements must be read or updated as a single unit, the direct approach is using a shared lock. All readers and writers must obey the same lock; there must be no access path bypassing the lock.

Example:

```java
import java.util.concurrent.locks.ReentrantLock;

final class Stock {
    private final int[] quantities;
    private final ReentrantLock lock = new ReentrantLock();

    Stock(int warehouseCount) {
        quantities = new int[warehouseCount];
    }

    boolean transfer(int from, int to, int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException();
        }

        lock.lock();
        try {
            if (quantities[from] < amount) {
                return false;
            }

            quantities[from] -= amount;
            quantities[to] += amount;
            return true;
        } finally {
            lock.unlock();
        }
    }

    int[] snapshot() {
        lock.lock();
        try {
            return quantities.clone();
        } finally {
            lock.unlock();
        }
    }
}
```

In the example, both `transfer` and `snapshot` use the same lock. Readers cannot interleave between the two writes of `transfer`. The returned copy reflects a consistent state at the moment the lock is held.

If all operations must use this lock, a regular `int[]` array suffices; wrapping each element in an atomic array inside the same critical section usually brings no benefit.

### 8.1. The lock must protect all access paths

If writers use a lock while another reader reads `quantities[i]` without acquiring the lock, that reader can still observe intermediate state. Synchronization works only when all threads participate in the same protocol.

## 9. Approach 2: publishing an immutable aggregate with AtomicReference

Another option is to encapsulate the entire state in an immutable object and replace the reference to that object using CAS. The CAS operation on the reference becomes the atomic publication point for the new state version.

Example:

```java
import java.util.concurrent.atomic.AtomicReference;

final class StockState {
    private final int[] quantities;

    StockState(int[] source) {
        quantities = source.clone();
    }

    int get(int index) {
        return quantities[index];
    }

    int[] copy() {
        return quantities.clone();
    }

    StockState transfer(int from, int to, int amount) {
        int[] next = quantities.clone();
        next[from] -= amount;
        next[to] += amount;
        return new StockState(next);
    }
}

final class ImmutableStock {
    private final AtomicReference<StockState> current =
            new AtomicReference<>(new StockState(new int[] { 10, 20 }));

    boolean transfer(int from, int to, int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException();
        }

        for (;;) {
            StockState before = current.get();

            if (before.get(from) < amount) {
                return false;
            }

            StockState after = before.transfer(from, to, amount);

            if (current.compareAndSet(before, after)) {
                return true;
            }
        }
    }

    int[] snapshot() {
        StockState state = current.get();
        return state.copy();
    }
}
```

Each update creates a new state object. CAS replaces the `current` reference from the old version to the new version in one atomic operation. Readers take a single `state` reference and read all elements from the same immutable version.

Notes:

- The internal array must not be modified after the state object is created.
- The constructor clones the input data.
- Do not return the internal array directly outside.
- If CAS fails, the loop reads the new version and recomputes.
- The function creating the new state should not perform external side effects because it may run multiple times.

This approach suits scenarios needing consistent snapshots with many reads compared to updates, though each update must copy data and may retry under high contention.
## 10. Does AtomicReferenceArray solve whole-array atomicity?

`AtomicReferenceArray<E>` provides atomic operations on individual reference slots. Example:

```java
AtomicReferenceArray<String> names =
        new AtomicReferenceArray<>(3);

names.set(0, "An");
names.compareAndSet(0, "An", "Binh");
String value = names.get(0);
```

A compare-and-set operation at index 0 does not lock index 1 or 2. If three references must be replaced simultaneously as a configuration version, an atomic reference array does not provide a transaction across three slots.

You can replace the entire configuration using an `AtomicReference<ConfigSnapshot>` holding an immutable object. Readers take a single snapshot reference, ensuring all fields belong to the same version.

### 10.1. An atomic reference does not make a mutable object safe

If a slot points to an `ArrayList`, getting/setting the reference is atomic, yet `add`/`remove` operations on the list still require synchronization. `AtomicReferenceArray` manages only the slot, without automatically applying locks to the referenced object.

Prefer immutable objects or a separate synchronization protocol for object contents.

## 11. Comparing AtomicIntegerArray with AtomicInteger[]

Two representations are often confused:

```java
AtomicIntegerArray values = new AtomicIntegerArray(4);

AtomicInteger[] cells = {
        new AtomicInteger(),
        new AtomicInteger(),
        new AtomicInteger(),
        new AtomicInteger()
};
```

| Criterion | AtomicIntegerArray | AtomicInteger[] |
| --- | --- | --- |
| Storage | Atomic array managing primitive values | Array of references to `AtomicInteger` objects |
| Value update | Atomic by index | Atomic within each `AtomicInteger` object |
| Slot replacement | No per-index object replacement operation; sets primitive value | Reassigning a slot is a regular reference-array operation, requiring proper publication/synchronization |
| Overhead | No separate `AtomicInteger` wrapper object per element | Has wrapper objects for each element |
| Whole-array snapshot | Not atomic | Not atomic |
| Multi-element invariant | Requires separate coordination mechanism | Requires separate coordination mechanism |

With `AtomicInteger[]`, calling `cells[0].incrementAndGet()` atomically updates the value inside the referenced object. However, if another thread replaces `cells[0]` with another object, replacing the slot does not automatically become an atomic reference update. Slot replacement must be protected by a lock, a volatile reference to an appropriate structure, or a concurrent abstraction.

Reference reads/writes in Java are not torn into half a reference, yet a regular reference array does not provide volatile semantics or a publication protocol for concurrent slot replacement. `AtomicInteger` only protects the value inside the object it represents.

If the element count is fixed and only indexed primitive updates are needed, `AtomicIntegerArray` usually expresses intent more directly.

## 12. Choosing AtomicIntegerArray, AtomicLongArray, or AtomicReferenceArray

| Need | Choice |
| --- | --- |
| Independent `int` counters by index | AtomicIntegerArray |
| Counters that can exceed `int` limits | AtomicLongArray |
| Each slot points to a replaceable immutable object | AtomicReferenceArray<E> |
| Update multiple elements together | Shared lock or immutable aggregate via AtomicReference |
| Consistent whole-array snapshot, read-heavy | Immutable snapshot replaced by a single atomic reference |
| Update multiple elements with complex invariants | Lock/transaction matching state scope |
| Only a single total is needed | AtomicLong or suitable scalar counter |

Do not choose an atomic array merely because the data is shaped like an array. If business operations always need to read and update the whole array as one unit, a shared lock or an immutable aggregate is usually easier to explain and verify.

## 13. Performance and contention cost

Atomic arrays avoid having the application lock the entire structure for each single-element operation. However, that does not mean every workload is faster than a lock.

Performance depends on:

- Number of threads concurrently updating the same index.
- Read/write ratio.
- Number of indices distributed across.
- CAS retry cost when multiple threads contend on the same element.
- Array size and data lifecycle.
- Copy cost if using immutable snapshots.
- Cache and garbage collection impact.

If all threads increment a single index, that update location remains a contention hotspot. Splitting counters into shards can reduce contention if business logic allows; the subsequent read total remains a non-atomic-snapshot aggregation.

Do not deduce that lock-free or atomic is always faster from API names. Benchmark with representative producer/consumer counts, access ratios, and data sizes; measure throughput, tail latency, and allocation.

## 14. Common mistakes

| Misconception/mistake | Consequence | Understanding or fix |
| --- | --- | --- |
| Each element is atomic so the whole array is atomic | Readers can see intermediate state | Use a lock or immutable aggregate |
| Two consecutive CAS calls form a transaction | Another thread can observe between the two CAS calls | Coordinate at the state level |
| Looping `get` over each index produces a snapshot | Values may come from different moments | Use a shared snapshot protocol |
| `get` then `set` to increment counter | Lost updates under contention | Use increment/add or a CAS loop |
| `AtomicReferenceArray` makes child objects thread-safe | Only the reference slot is managed atomically | Immutable payload or content synchronization |
| `AtomicInteger[]` and `AtomicIntegerArray` are equivalent | Slots of a regular reference array lack atomic publication | Choose by semantics and manage slot replacement |
| Locking only writers is enough | Readers bypassing the lock can see partial state | All readers/writers must use the same lock |
| Copying an atomic array element by element creates a snapshot | Copy can still mix multiple points in time | Publish immutable state via one reference |
| CAS loop can run arbitrary side effects | Retries can repeat side effects | Keep update functions pure |
| Sharded counters yield an exact sum at an instant | Summing individual shards is not atomic | Use only as observational metrics if acceptable |
| Atomic arrays resize automatically | Out-of-range indices cause exceptions | Length is fixed; redesign if resizing is needed |
| Atomic operations eliminate all races | Races on other state or payload mutations remain | Analyze all shared state and ownership |

## 15. Self-assessment exercises

### Exercise 1. Two concurrent increments

Two threads each call `incrementAndGet(1)` once. By how much does element index 1 increase?

**Answer:** Increases by two units. Each increment operation on the same index is atomic so no update is lost.

### Exercise 2. Two indices

A thread calls `set(0, 1)` then `set(1, 1)`. A reader reads index 0 and index 1 between the two writes. Can the reader observe `(1, 0)`?

**Answer:** Yes. Each individual `set` is atomic, but two `set` calls do not form a whole-array transaction.

### Exercise 3. Sum of elements

A thread sums all indices sequentially using `get`. Meanwhile other threads update. Is the resulting sum a consistent snapshot?

**Answer:** Not guaranteed. Values may be read at different points in time.

### Exercise 4. CAS on two positions

A method performs CAS on index 0 and then CAS on index 1. Can the entire method be called atomic?

**Answer:** No. Another thread can observe state after the first CAS and before the second CAS. CAS is atomic only per index.

### Exercise 5. AtomicReferenceArray

A slot points to an `ArrayList`. Two threads call `get` on the slot and one thread calls `add` on the list. Does `AtomicReferenceArray` protect the `add` operation?

**Answer:** No. It protects reading/replacing the reference in the slot; mutable contents of `ArrayList` require a separate synchronization mechanism.

### Exercise 6. Consistent snapshot

Quantities must be transferred from index A to B and readers must not see intermediate states. Which approach should be chosen?

**Answer:** Use a shared lock for all readers/writers or encapsulate the entire immutable state and replace it via CAS on a single `AtomicReference`.

### Exercise 7. Array of AtomicInteger

One thread replaces `cells[0]` with a new `AtomicInteger` while another thread reads `cells[0]`. Is replacing the slot protected by the inner `AtomicInteger`?

**Answer:** No. `AtomicInteger` only protects the value of the referenced object; a regular array slot requires separate publication/synchronization if replaced concurrently.

## 16. Design checklist

Before using an atomic array in production:

1. Is each element truly an independent unit of update?
2. Do operations on the same index use get-and-update or CAS instead of `get` then `set`?
3. Is there any invariant involving two or more indices?
4. Do readers need a whole-array snapshot at a single point in time?
5. If whole-state atomicity is needed, have you chosen a shared lock or an immutable aggregate?
6. Do all readers/writers obey the same lock if using a lock?
7. With `AtomicReferenceArray`, is the payload immutable or does it have a separate synchronization protocol?
8. Does any alias continue mutating the object after publication?
9. Does any CAS loop avoid repeatable side effects?
10. Are aggregate metrics distinguished from exact business snapshots?
11. Is the array length fixed and are indices validated?
12. Have you benchmarked actual contention levels before optimizing?

## 17. References

- [Java SE 25 API — AtomicIntegerArray](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicIntegerArray.html): indexed atomic operations, CAS, read-modify-write, and memory effects.
- [Java SE 25 API — AtomicLongArray](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLongArray.html): atomic array for `long` values.
- [Java SE 25 API — AtomicReferenceArray](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReferenceArray.html): atomic operations on individual references.
- [Java SE 25 API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): publishing and replacing an aggregate with CAS.
- [Java SE 25 API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): lock protecting multi-operation invariants.
- [Java SE 25 API — java.util.concurrent.atomic package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/package-summary.html): memory semantics and atomic classes.

**Takeaway:** Atomic arrays guarantee atomic operations and visibility at the per-element level. Multiple reads/writes across different indices do not automatically create a snapshot or transaction for the entire array. When an invariant spans multiple elements, use a shared lock obeyed by all readers/writers or publish an immutable aggregate via a single `AtomicReference`.
