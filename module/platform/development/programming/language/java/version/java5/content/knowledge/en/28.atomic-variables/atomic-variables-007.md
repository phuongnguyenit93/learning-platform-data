# AtomicIntegerArray, AtomicLongArray, and AtomicReferenceArray

## 1. When are atomic arrays needed?

A regular array allows indexed access, but element read and write operations do not automatically form a safe synchronization protocol when multiple threads update concurrently. For example, the expression `counts[index]++` involves reading, computing, and writing back. Two threads can read the same value and overwrite each other's result, losing an increment.

Java 5 added atomic array classes in `java.util.concurrent.atomic`:

- **`AtomicIntegerArray`**: an `int` array supporting atomic updates per element.
- **`AtomicLongArray`**: a `long` array suitable for counters or numeric values with a range wider than `int`.
- **`AtomicReferenceArray<E>`**: a typed reference array supporting atomic per-element replacement and compare-and-set.

These classes allow multiple threads to operate on the same array structure without manually writing locks for individual reads/writes. They remain the standard API in modern Java.

This lesson belongs to the **Atomic Variables** chapter of the **JAVA_VERSION_JAVA5** module. It focuses on per-index atomicity scope, compare-and-set (CAS) operations, visibility under the Java Memory Model, CAS loops, using reference arrays, and limitations when an invariant spans multiple elements. Basic examples use Java 5-compatible syntax; update-function APIs added in Java 8 will be explicitly noted by version.

## 2. The three atomic array classes and guarantee scope

| Class | Element type | Representative operations |
|---|---|---|
| `AtomicIntegerArray` | `int` | `getAndIncrement`, `getAndAdd`, `compareAndSet` |
| `AtomicLongArray` | `long` | `getAndIncrement`, `getAndAdd`, `compareAndSet` |
| `AtomicReferenceArray<E>` | Reference `E` | `getAndSet`, `compareAndSet` |

Common traits:

- Length is fixed when the array is created and does not change.
- Operations on a single index are atomic according to the class contract.
- Multiple threads can share the same instance.
- There is no automatic atomic transaction spanning multiple indices.
- The array does not automatically protect mutable internal state of referenced objects.

For example, if two threads concurrently call `incrementAndGet(0)` on the same `AtomicIntegerArray`, both increments are counted. However, if one thread increments index 0 and then index 1, another thread can still observe the state between those two operations.

**Atomic arrays provide element-level atomicity, not whole-array atomicity.**

## 3. Creating and initializing AtomicIntegerArray

Create an array of a fixed length:

~~~java
import java.util.concurrent.atomic.AtomicIntegerArray;

AtomicIntegerArray counts = new AtomicIntegerArray(4);
~~~

Integer elements are initialized to 0:

~~~java
System.out.println(counts.length()); // 4
System.out.println(counts.get(0));   // 0
~~~

It can be initialized from an existing `int` array:

~~~java
int[] initial = new int[] { 2, 4, 6 };

AtomicIntegerArray values = new AtomicIntegerArray(initial);
~~~

The constructor copies the initial values into the atomic array's storage. After creation, changing `initial[0]` does not change `values.get(0)`; the two structures do not share a backing array.

Fixed length:

~~~java
int size = values.length();
~~~

There is no `add` operation to expand an atomic array. If a variable number of slots over time is needed, choose an appropriate concurrent data structure or manage replacing the entire instance with a safe publication protocol.

## 4. Reading and writing an element

Basic operations:

~~~java
AtomicIntegerArray values = new AtomicIntegerArray(3);

values.set(0, 10);
int current = values.get(0);

System.out.println(current); // 10
~~~

`get(index)` reads the element at the index. `set(index, value)` writes the element at the index. These operations have memory semantics corresponding to volatile accesses, so besides element value atomicity, they also participate in establishing visibility relationships between threads.

Valid indices range from 0 to `length() - 1`. Accessing an out-of-bounds index throws `IndexOutOfBoundsException`, following array bounds-checking rules.

Do not split an update into `get` followed by `set` if multiple threads can modify concurrently:

~~~java
// Không phải một phép tăng nguyên tử:
int oldValue = values.get(0);
values.set(0, oldValue + 1);
~~~

Two threads can both read `oldValue` before either writes. Use the provided atomic update methods.

## 5. Atomic increment, decrement, and addition operations

`AtomicIntegerArray` and `AtomicLongArray` provide indexed atomic arithmetic operations.

| Method | Return value |
|---|---|
| `getAndIncrement(i)` | Value before incrementing by 1 |
| `incrementAndGet(i)` | Value after incrementing by 1 |
| `getAndDecrement(i)` | Value before decrementing by 1 |
| `decrementAndGet(i)` | Value after decrementing by 1 |
| `getAndAdd(i, delta)` | Value before adding `delta` |
| `addAndGet(i, delta)` | Value after adding `delta` |
| `getAndSet(i, value)` | Old value before replacement |

Example:

~~~java
AtomicIntegerArray counts = new AtomicIntegerArray(2);

int before = counts.getAndIncrement(0);
int after = counts.incrementAndGet(0);

int oldTotal = counts.getAndAdd(1, 5);
int newTotal = counts.addAndGet(1, 3);

System.out.println(before);   // 0
System.out.println(after);    // 2
System.out.println(oldTotal); // 0
System.out.println(newTotal); // 8
~~~

`getAnd...` methods return the pre-operation value; `...AndGet` methods return the post-operation value. Choose the right variant to avoid accidentally using the old value instead of the new value.

`AtomicLongArray` has a similar set of operations working with `long`:

~~~java
AtomicLongArray totals = new AtomicLongArray(2);

long previous = totals.getAndAdd(0, 10000000000L);
long current = totals.addAndGet(0, 500L);
~~~

Integer addition still follows the overflow rules of `int` or `long`. Atomicity does not mean automatic overflow checking or rejecting out-of-range values. If business rules prohibit overflow, check and update using a conditional CAS loop.

## 6. compareAndSet: updating when the value is still as expected

CAS stands for **compare-and-set**. A CAS operation takes three arguments:

1. The index to update.
2. The expected current value.
3. The new value to write.

If the current value still equals the expected value, the operation writes the new value and returns `true`. If another thread changed the element, the operation does not write and returns `false`.

Example:

~~~java
AtomicIntegerArray stock = new AtomicIntegerArray(1);
stock.set(0, 10);

boolean updated = stock.compareAndSet(0, 10, 9);

System.out.println(updated); // true
System.out.println(stock.get(0)); // 9
~~~

If the current value is no longer 10, CAS fails:

~~~java
boolean updatedAgain = stock.compareAndSet(0, 10, 8);

System.out.println(updatedAgain); // false
System.out.println(stock.get(0)); // 9
~~~

CAS is useful when you want to update based on the read state without overwriting another thread's update. A `false` result signals that the old assumption no longer holds; the caller must re-read and decide whether to retry or handle the conflict.

### CAS is not a separate compare followed by write

Do not emulate CAS with:

~~~java
if (values.get(index) == expected) {
    values.set(index, update);
}
~~~

Another thread can change the element between `get` and `set`. `compareAndSet` combines checking and updating into a single atomic operation.

## 7. CAS loop for conditional updates

A common pattern is reading the value, computing the new value, and attempting CAS. If CAS fails, re-read and continue trying:

~~~java
static int addIfBelow(
        AtomicIntegerArray values,
        int index,
        int delta,
        int limit) {

    for (;;) {
        int current = values.get(index);

        if (current + delta > limit) {
            return current;
        }

        int next = current + delta;

        if (values.compareAndSet(index, current, next)) {
            return next;
        }
    }
}
~~~

If another thread changes the element before CAS succeeds, the loop goes back, reads the new value, and evaluates the condition on the new state.

The example above assumes addition does not overflow. If `current + delta` can exceed the `int` range, check for overflow before adding or use safe arithmetic suited to the data range.

### Do not loop blindly forever

A CAS loop can retry many times under high contention. Another thread continuously updating the same index can cause CAS to fail repeatedly. Consider:

- Keeping computation inside the loop short.
- Avoiding I/O or side effects before CAS succeeds.
- Having metrics to observe contention if this is a hot path.
- Using a lock or another structure if logic is complex and retries are excessive.

A CAS loop is a conditional update technique, not the default choice for all concurrent code.

## 8. AtomicLongArray for counters and cumulative totals

`AtomicLongArray` fits when each slot stores a counter or total that can exceed the `int` range. Example recording event counts by category:

~~~java
import java.util.concurrent.atomic.AtomicLongArray;

final class EventCounters {
    private final AtomicLongArray counters;

    EventCounters(int categories) {
        counters = new AtomicLongArray(categories);
    }

    void record(int category, long amount) {
        counters.addAndGet(category, amount);
    }

    long count(int category) {
        return counters.get(category);
    }

    int categories() {
        return counters.length();
    }
}
~~~

Each category has an independent slot. Multiple threads can call `record` concurrently and additions on each slot do not lose updates.

However, if a single slot receives most of the traffic, threads will contend on the same atomic location. Then CAS/atomic operations remain correct, but throughput may drop due to cache coherence contention.

If a high-throughput counter under heavy contention is needed and reading an exact atomic snapshot during updates is not required, `LongAdder` (Java 8+) may fit better. `LongAdder.sum()` during concurrent updates is only an observed sum at the time of the call, not an atomic snapshot across all ongoing increments.

## 9. AtomicReferenceArray for reference slots

`AtomicReferenceArray<E>` stores references of type `E` and allows atomic per-slot updates:

~~~java
import java.util.concurrent.atomic.AtomicReferenceArray;

AtomicReferenceArray<String> names =
    new AtomicReferenceArray<String>(3);

names.set(0, "An");
String current = names.get(0);

String previous = names.getAndSet(0, "Binh");
~~~

`getAndSet(index, value)` returns the old reference and replaces it with the new reference in the same atomic operation.

Reference arrays allow storing `null`:

~~~java
AtomicReferenceArray<String> slots =
    new AtomicReferenceArray<String>(2);

slots.set(0, null);
boolean installed = slots.compareAndSet(0, null, "ready");
~~~

Here `null` can be used as a sentinel representing an unfilled slot. If business logic also needs to store a meaningful null state separately, use a non-null state object to distinguish them.

Unlike `ConcurrentHashMap`, `AtomicReferenceArray` does not forbid null references. Each data structure's rules differ; do not generalize null policies from maps to atomic arrays.

## 10. CAS on references uses identity, not equals

With `AtomicReferenceArray`, `compareAndSet(index, expected, update)` compares the current reference with `expected` by identity (`==`), without calling `equals()`.

Example:

~~~java
final class Config {
    private final String mode;

    Config(String mode) {
        this.mode = mode;
    }

    public boolean equals(Object other) {
        if (!(other instanceof Config)) {
            return false;
        }
        return mode.equals(((Config) other).mode);
    }
}

AtomicReferenceArray<Config> configs =
    new AtomicReferenceArray<Config>(1);

Config first = new Config("safe");
Config anotherEqual = new Config("safe");

configs.set(0, first);

boolean changed = configs.compareAndSet(
    0,
    anotherEqual,
    new Config("fast")
);

System.out.println(changed); // false
~~~

Two objects may have `equals()` return `true` yet still be two different references. CAS fails because the slot holds `first`, not `anotherEqual`.

If you want CAS to succeed, pass the exact reference read from the slot or use an appropriate version/state protocol. Do not create a new object with equal content and expect CAS to accept it.

## 11. Updating a reference based on old state

A CAS loop can be used to replace a reference based on the current object's contents:

~~~java
final class Config {
    final int version;
    final String mode;

    Config(int version, String mode) {
        this.version = version;
        this.mode = mode;
    }
}

static void switchMode(
        AtomicReferenceArray<Config> configs,
        int index,
        String newMode) {

    for (;;) {
        Config current = configs.get(index);

        if (current == null) {
            return;
        }

        Config updated = new Config(
            current.version + 1,
            newMode
        );

        if (configs.compareAndSet(index, current, updated)) {
            return;
        }
    }
}
~~~

Each time CAS fails, the loop re-reads the latest reference and creates a new version based on that state. The `Config` object in the example is immutable after creation, so readers can hold onto the old reference without worrying about the object being modified in place.

This is a useful pattern for publishing a new immutable state. If the referenced object is mutable and multiple threads modify internal fields without synchronization, atomicity of swapping the reference does not protect those fields.

## 12. Java Memory Model: atomic arrays also ensure visibility

Atomic arrays do not only prevent an element update operation from being interleaved. Read/write and CAS methods also have memory effects specified similarly to volatile accesses.

Example of a producer publishing data:

~~~java
final class Message {
    final String text;

    Message(String text) {
        this.text = text;
    }
}

AtomicReferenceArray<Message> mailbox =
    new AtomicReferenceArray<Message>(1);

// Producer:
Message message = new Message("ready");
mailbox.set(0, message);

// Consumer:
Message received = mailbox.get(0);
if (received != null) {
    System.out.println(received.text);
}
~~~

When the producer finishes constructing the object and publishes the reference via `set`, a consumer reading the reference via `get` can observe the published state under the memory relationship of the atomic reference. This is a form of safe publication for the reference and the state established prior to publication.

This does not make all subsequent operations on the object automatically thread-safe. If the producer continues modifying mutable fields after `set`, another synchronization protocol is needed for those modifications.

### CAS also has memory effects

`compareAndSet` has the memory semantics of a volatile read and write on the corresponding element. Thus, when CAS succeeds in publishing a new reference or state, threads reading the same element through the atomic API can rely on the specified visibility relationship.

Do not replace atomic operations with a regular array and assume single `int`/`long` reads and writes suffice. Atomicity, visibility, and multi-step coordination are distinct requirements.

## 13. Each index is atomic, but the whole array is not a snapshot

Consider two slots representing received count and processed count:

~~~java
AtomicIntegerArray stats = new AtomicIntegerArray(2);

// Một luồng cập nhật:
stats.incrementAndGet(0);
stats.incrementAndGet(1);
~~~

Each individual increment is atomic. However, another reading thread can run after the first increment and before the second increment:

~~~java
int received = stats.get(0);
int processed = stats.get(1);
~~~

The reader can observe `received` incremented while `processed` has not yet incremented. That does not violate the atomic array contract.

If an invariant requires two slots to always change together—for example, `received - processed` must maintain a specific relationship in every snapshot—two separate operations are insufficient. Protect the entire invariant with a shared lock or redesign into an immutable state replaced via a single CAS on a single reference.

### Cannot CAS multiple indices simultaneously

`compareAndSet(index, expected, update)` operates on only one index. There is no standard API in the three atomic array classes to CAS index 0 and index 1 simultaneously as a single transaction.

Do not try to build a multi-slot transaction by CASing sequentially and hoping no reader sees an intermediate state. If multi-element consistency is needed, use a lock or a single state structure.

## 14. Update function APIs since Java 8

Java 8 added methods taking update functions to atomic arrays, such as:

- `getAndUpdate(index, updateFunction)`
- `updateAndGet(index, updateFunction)`
- `getAndAccumulate(index, value, accumulatorFunction)`
- `accumulateAndGet(index, value, accumulatorFunction)`

They help express updates based on the current value without writing a CAS loop manually. Example:

~~~java
AtomicIntegerArray counts = new AtomicIntegerArray(2);

int updated = counts.updateAndGet(
    0,
    new java.util.function.IntUnaryOperator() {
        public int applyAsInt(int current) {
            return current + 5;
        }
    }
);
~~~

The example using `IntUnaryOperator` is a Java 8+ API, not part of Java 5. `AtomicLongArray` has the corresponding version with `LongUnaryOperator`; `AtomicReferenceArray<E>` takes `UnaryOperator<E>` or `BinaryOperator<E>` for the corresponding update operations.

**The update function may be called multiple times** if internal CAS fails due to contention. Therefore, the function must be side-effect-free or safe when executed repeatedly. Do not send emails, write to a database, increment an external counter, or perform I/O inside the function assuming it runs only once.

If Java 5 support is required, use the basic atomic methods and write a CAS loop manually as shown earlier.

## 15. ABA and reference states

CAS typically checks whether the current value still equals the expected value. With references, a situation can occur:

1. Thread A reads reference `A`.
2. Thread B replaces `A` with `B`.
3. Thread B replaces `B` back with the exact reference `A`.
4. Thread A's CAS expecting `A` can succeed.

Thread A does not know the state passed through `B`. This is the **ABA** problem.

ABA is only a problem when intermediate change history matters to the algorithm. If you only need to know whether the current reference is the exact expected object, returning to the same reference may be completely valid.

If detecting intermediate changes is also needed, attach a version/sequence to the state. One standard option is `AtomicStampedReference`, storing a reference along with a stamp; each update can increment the stamp so CAS checks both. With arrays, you can store an immutable object containing value and version inside `AtomicReferenceArray`, and CAS the entire state reference.

Do not increment a version in a separate mutable field assuming the reference CAS automatically protects the version field. Value and version must be encapsulated in the same atomically replaced state.

## 16. Choosing atomic arrays, locks, or other structures

| Need | Suitable choice |
|---|---|
| Independent counters per slot, each slot updated atomically | `AtomicIntegerArray` or `AtomicLongArray` |
| Each slot holds a reference and needs CAS object replacement | `AtomicReferenceArray<E>` |
| Simple update on a single variable or single slot | Dedicated atomic method |
| An invariant involving multiple slots | `Lock`/`synchronized` or a single immutable state |
| Very high-contention hot counters accepting non-atomic observed sum | `LongAdder` per category/slot |
| Resizable structure with concurrent access | Concurrent collection matching the data model |
| Clear priority or multi-step operations with rollback | High-level protocol design, usually using locks |

Using CAS is not always faster than locking. Under high contention, multiple threads may repeatedly retry and contend on the same cache line. A lock can deliver more predictable performance if the update region is complex or retries are costly.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `get` then `set` to increment | Lost updates when two threads read simultaneously | Use `incrementAndGet` or `getAndAdd` |
| Thinking an atomic array protects all indices as one transaction | Readers can see intermediate states | Use a lock or a single CAS state |
| Thinking the constructor capacity is a resize limit | Wrong mental model of array structure | Length is fixed; create a new structure via a clear protocol if needed |
| Not checking index bounds | `IndexOutOfBoundsException` | Validate indices at API boundaries |
| Failing CAS but still using the old value | Updating based on stale assumptions | Re-read and recompute inside the CAS loop |
| Executing side effects before CAS | Retries can repeat side effects | Execute side effects only after commit or use a separate protocol |
| Comparing references with `equals` when using CAS | CAS can fail even if objects are equal in content | CAS uses identity; pass the exact expected reference |
| Assuming an atomic reference makes the inner object thread-safe | Mutable fields still have race conditions | Use immutable objects or separate synchronization |
| Using an update function with side effects | Function may be called again | Use pure functions without side effects |
| Ignoring `int`/`long` overflow | Values wrap around per numeric type rules | Check bounds and use conditional CAS |
| Using an atomic array for multi-slot invariants | No whole-array atomic snapshot | Shared lock or state encapsulation |
| Ignoring ABA | CAS may not detect that state changed and returned | Use version/stamp if change history matters |

## 18. Complete example: counters by event category

The following example uses `AtomicLongArray` to record event counts by category. Each thread updates its corresponding slot without an external lock:

~~~java
import java.util.concurrent.atomic.AtomicLongArray;

public class EventMetrics {

    private final AtomicLongArray counters;

    public EventMetrics(int categoryCount) {
        if (categoryCount <= 0) {
            throw new IllegalArgumentException(
                "categoryCount phải lớn hơn 0"
            );
        }

        counters = new AtomicLongArray(categoryCount);
    }

    public void record(int category) {
        checkCategory(category);
        counters.incrementAndGet(category);
    }

    public void add(int category, long amount) {
        checkCategory(category);
        counters.addAndGet(category, amount);
    }

    public long count(int category) {
        checkCategory(category);
        return counters.get(category);
    }

    public long[] snapshot() {
        long[] result = new long[counters.length()];

        for (int i = 0; i < result.length; i++) {
            result[i] = counters.get(i);
        }

        return result;
    }

    private void checkCategory(int category) {
        if (category < 0 || category >= counters.length()) {
            throw new IndexOutOfBoundsException(
                "category không hợp lệ: " + category
            );
        }
    }
}
~~~

The `snapshot()` method creates a regular array so callers do not receive a reference to the internal atomic structure. However, it reads each slot sequentially. If threads are still updating, the result is a collection of values observed across different points in time, **not an atomic snapshot of all counters**.

If a report requires a consistent snapshot across all categories, pause producers under an appropriate protocol or use a shared lock around both updates and snapshots. That guarantee cannot be achieved merely by calling `get` per slot.

## 19. Self-check exercises

### Exercise 1 — Atomic increment

Two threads both call `incrementAndGet(0)` once on the same `AtomicIntegerArray`. If the initial value is 4, what is the final value?

**Answer:** 6. Each increment on the same slot is atomic, so both increments are recorded.

### Exercise 2 — Return value

Does `getAndAdd(1, 5)` return the value before or after adding?

**Answer:** The value before adding. Use `addAndGet(1, 5)` if the post-update value is needed.

### Exercise 3 — CAS failure

A thread reads 10 from a slot. Another thread changes the slot to 11. Then the first thread calls `compareAndSet(index, 10, 12)`. What is the result?

**Answer:** `false`, the slot remains 11. The first thread must re-read and decide on the update based on the new state.

### Exercise 4 — Length

Create `new AtomicIntegerArray(8)`. Can a ninth element be added via a method on this object?

**Answer:** No. The length of an atomic array is fixed upon creation. Another structure is needed if the size changes.

### Exercise 5 — Reference comparison

Two distinct objects have `equals()` returning `true`. Does `AtomicReferenceArray.compareAndSet` treat them as the same expected reference?

**Answer:** No. CAS compares reference identity (`==`), not `equals()`.

### Exercise 6 — Whole array

A thread increments index 0 and then index 1. Another thread reads both indices. Is the reader guaranteed to see only the state before both increments or after both increments?

**Answer:** No. Each operation on one index is individually atomic; the whole sequence is not a transaction. Use a shared lock if a multi-slot invariant is needed.

### Exercise 7 — Update function

An `updateAndGet` receives a function that sends an email notification and returns the new value. Is this design safe?

**Answer:** Not recommended. The function can be called again when CAS retries, resulting in sending emails multiple times. Update functions should be pure and have no side effects.

### Exercise 8 — Choosing a structure

A system needs to increment counters across 20 categories; each category is independent and individual category values need to be read. Which choice is suitable?

**Answer:** `AtomicLongArray(20)` is a suitable choice when per-category atomic increments/reads are needed. If contention on individual categories is very high and an atomic snapshot is not needed, consider `LongAdder` per category.

## 20. Takeaways for modern Java

**`AtomicIntegerArray`, `AtomicLongArray`, and `AtomicReferenceArray` provide atomic operations for individual elements with fixed indices.** Use `incrementAndGet`, `getAndAdd`, `getAndSet`, or `compareAndSet` instead of non-atomic read-then-write sequences. CAS allows conditional updates; on failure, re-read and recompute on the new state.

Atomic operations also provide memory effects to publish and observe updates across threads. With `AtomicReferenceArray`, CAS compares reference identity; atomically replacing a reference does not automatically make an inner mutable object thread-safe. Update function APIs from Java 8 can re-invoke the function on retries, so functions must have no side effects.

Atomic arrays do not create snapshots or transactions for the whole array. If an invariant spans multiple indices, use a shared lock or encapsulate related data into an atomically replaced immutable state. Choose atomic arrays when slots are truly independent; measure contention and consider `LongAdder` or locks when the workload shows it is needed.
