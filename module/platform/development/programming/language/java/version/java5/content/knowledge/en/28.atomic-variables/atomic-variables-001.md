# Atomic Variables and Read-Modify-Write Operations

## 1. Why are atomic variables needed?

In a multithreaded program, multiple threads can simultaneously read and update a variable. If an operation consists of only a single read or a single write, a volatile variable can support visibility. However, many business operations need to **read the current value, compute a new value, and then write it back** as an indivisible unit.

Counter example:

~~~java
class Counter {
    private int value;

    public void increment() {
        value++;
    }

    public int get() {
        return value;
    }
}
~~~

The expression `value++` is not an atomic operation. In essence, it consists of reading the value, adding one, and writing it back. Two threads can both read 10, both compute 11, and both write 11. The right result should have been 12, but one increment was lost.

The classes in the `java.util.concurrent.atomic` package provide atomic variables and operations to resolve this type of contention. The Atomic API was introduced in Java 5 and remains a useful foundation in modern Java.

## 2. Read-modify-write operations and lost updates

Suppose two threads simultaneously increment a variable with an initial value of 0:

~~~text
Thread A                 Thread B
--------                 --------
đọc value = 0
                         đọc value = 0
tính 0 + 1 = 1
                         tính 0 + 1 = 1
ghi value = 1
                         ghi value = 1

Kết quả thực tế: 1
Kết quả mong đợi: 2
~~~

This is a lost update: one update is overwritten by another because the entire read-modify-write sequence is not executed atomically.

Common expressions that have the same problem if used on a shared variable without synchronization:

- `count++` and `++count`.
- `count += amount`.
- `balance = balance - amount`.
- `if (value < limit) value++;`.
- `if (map.get(key) == null) map.put(key, value);` when checking and updating are not combined atomically.

The entire business operation must be protected, not just the final read or write.

## 3. What is an atomic variable?

An atomic variable is a variable accessed through classes that provide atomic operations. For a numeric variable, operations such as incrementing, decrementing, adding, setting a value, or compare-and-swap are executed as an indivisible unit according to the API contract.

Commonly used classes:

| Class | Data type | Purpose |
| --- | --- | --- |
| `AtomicInteger` | int | Counter, integer state, sequence |
| `AtomicLong` | long | Large-range counter or sequence |
| `AtomicBoolean` | boolean | Status flag updated atomically |
| `AtomicReference<V>` | Object reference | Atomically replacing a reference |
| `AtomicIntegerArray` | int array | Atomically updating individual elements |
| `AtomicLongArray` | long array | Atomically updating individual elements |
| `AtomicReferenceArray<E>` | Reference array | Atomically replacing individual elements |

These classes do not require callers to write `synchronized` themselves for each single atomic operation. However, they only protect the operations provided by the API; they do not automatically make the entire object containing the atomic field thread-safe.

## 4. AtomicInteger: an atomic counter

Simple example:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class RequestCounter {
    private final AtomicInteger count = new AtomicInteger();

    public int increment() {
        return count.incrementAndGet();
    }

    public int currentValue() {
        return count.get();
    }
}
~~~

Multiple threads can call `increment()` at the same time. Each increment is performed atomically, so there are no lost updates.

Shared usage example:

~~~java
final RequestCounter counter = new RequestCounter();

Runnable task = new Runnable() {
    @Override
    public void run() {
        counter.increment();
    }
};

Thread first = new Thread(task);
Thread second = new Thread(task);

first.start();
second.start();
~~~

The snippet illustrates sharing the same counter. In a real application, you need to join or use an appropriate completion mechanism before checking the final result.

Atomic operations still have memory-level synchronization overhead and cache line contention. They do not mean every update is always faster than `synchronized` in every workload.

## 5. Read, write, and update methods of AtomicInteger

Basic methods:

| Method | Behavior | Return value |
| --- | --- | --- |
| `get()` | Read the current value | The current value |
| `set(value)` | Write a new value | void |
| `getAndSet(value)` | Replace the value | The old value |
| `incrementAndGet()` | Increment by one | The value after incrementing |
| `getAndIncrement()` | Increment by one | The value before incrementing |
| `decrementAndGet()` | Decrement by one | The value after decrementing |
| `getAndDecrement()` | Decrement by one | The value before decrementing |
| `addAndGet(delta)` | Add delta | The value after adding |
| `getAndAdd(delta)` | Add delta | The value before adding |
| `compareAndSet(expect, update)` | Update only if the current value equals expect | boolean |

The difference between `incrementAndGet()` and `getAndIncrement()` lies only in the return value:

~~~java
AtomicInteger sequence = new AtomicInteger(10);

int after = sequence.incrementAndGet(); // 11
int before = sequence.getAndIncrement(); // 11, sau đó giá trị thành 12
~~~

Choose the method based on whether the caller needs the value before or after the update. Do not read `get()`, add manually, and `set()` if an atomic increment is needed.

## 6. Why does volatile not make ++ atomic?

The `volatile` keyword supports visibility and memory ordering according to the Java Memory Model. A write to a volatile variable happens-before subsequent reads of that same variable in synchronization order. However, this rule applies only to the corresponding volatile operation; it does not combine multiple read-modify-write operations into one atomic unit.

But `volatile int count` does not make the `count++` expression atomic.

~~~java
private volatile int count;

public void increment() {
    count++; // Vẫn là read-modify-write gồm nhiều bước.
}
~~~

Two threads can still read the same value and overwrite each other's result. Volatile does not lock the entire read-modify-write sequence.

If an atomic increment is needed, you can use:

~~~java
private final AtomicInteger count = new AtomicInteger();

public void increment() {
    count.incrementAndGet();
}
~~~

Or use `synchronized`/Lock around the entire operation. Choose the mechanism based on the invariant to protect and the complexity of the business logic.

## 7. Compare-and-set (CAS) as the foundation of many atomic operations

CAS stands for compare-and-set or compare-and-swap. A CAS operation takes:

- The expected value `expect`.
- The new value `update`.

It checks the current value. If the current value equals the expected value, it replaces it with the new value and returns `true`. If they do not match, it leaves it unchanged and returns `false`.

~~~java
AtomicInteger state = new AtomicInteger(0);

boolean changed = state.compareAndSet(0, 1);

System.out.println(changed); // true nếu giá trị trước đó là 0
System.out.println(state.get()); // 1
~~~

The comparison and replacement form one atomic operation. If another thread has already changed the value before CAS executes, CAS fails; the caller can read the new state and decide again.

CAS is often used to implement lock-free algorithms or conditional update loops. Lock-free does not mean wait-free: an individual thread may still have to retry many times under high contention.

## 8. CAS loop: updating based on the current value

An operation such as "set max if the new value is greater than the current one" can be implemented using a CAS loop:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class AtomicMaximum {
    private final AtomicInteger maximum = new AtomicInteger(Integer.MIN_VALUE);

    public void updateMax(int candidate) {
        while (true) {
            int current = maximum.get();

            if (candidate <= current) {
                return;
            }

            if (maximum.compareAndSet(current, candidate)) {
                return;
            }

            // Một luồng khác đã cập nhật trước.
            // Đọc lại current và thử với trạng thái mới.
        }
    }

    public int getMax() {
        return maximum.get();
    }
}
~~~

The loop has three steps:

1. Read the current snapshot.
2. Compute the desired value based on that snapshot.
3. CAS to apply the change if the snapshot is still valid.

If CAS fails, do not continue using the result computed from the old snapshot; read again and recompute.

Do not place non-repeatable side effects inside a CAS loop. The loop body may execute multiple times, so sending an email, writing a transaction, or incrementing another counter inside it could be executed repeatedly. Limit the computation inside the loop to pure or safely repeatable calculations.

## 9. AtomicLong and sequences

When a counter with a larger range than `int` is needed, use `AtomicLong`:

~~~java
import java.util.concurrent.atomic.AtomicLong;

public final class IdSequence {
    private final AtomicLong nextId = new AtomicLong(1000L);

    public long next() {
        return nextId.getAndIncrement();
    }
}
~~~

Each call to `next()` receives a different value if all threads use the same instance and do not reset the sequence concurrently in a conflicting way.

AtomicLong is useful for:

- Sequence IDs within a single JVM.
- Event counters.
- Number of bytes or requests processed.
- Logical timestamps/sequences requiring atomic updates.
- A simple version of a state.

AtomicLong does not create sequences that persist across restarts or across multiple JVMs. If IDs must be globally unique across the system, an allocator with an appropriate scope is required, such as a database sequence, a distributed ID service, or an ID algorithm designed for multiple nodes.

## 10. AtomicBoolean for status flags

`AtomicBoolean` fits a true/false state observed or changed by multiple threads.

Example allowing only one thread to perform an initialization step:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

public final class Initializer {
    private final AtomicBoolean started = new AtomicBoolean(false);

    public boolean startOnce() {
        return started.compareAndSet(false, true);
    }
}
~~~

Only one call can successfully change `false` to `true`. The remaining calls receive `false` and know that another thread has claimed the initialization step.

It is important to distinguish a "started" flag from a "completed" flag. If `started` is set to `true` before initialization work finishes, other threads should not infer that the resource is ready. For multi-step states, use an enum or an explicit state object together with an appropriate synchronization mechanism.

Do not use AtomicBoolean as a general-purpose singleton mechanism when publishing an object is needed; you can use the initialization-on-demand holder idiom, proper volatile double-checked locking, or other standard initialization mechanisms.

## 11. AtomicReference for object references

`AtomicReference<V>` provides atomic operations on a reference:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<String> current =
        new AtomicReference<String>("draft");

String old = current.getAndSet("published");

boolean changed = current.compareAndSet("published", "archived");
~~~

These operations replace the reference as a single unit. They do not automatically synchronize the internal state of the referenced object.

For example, if `AtomicReference<List<String>>` holds an `ArrayList`, CAS only protects replacing the list reference; it does not make `list.add(...)` calls thread-safe.

With `AtomicReference.compareAndSet(expect, update)`, reference comparison uses identity (`==`), not `equals()`. If you need to distinguish object versions, you can use a new immutable object for each update or use a structure with a version/stamp.

## 12. Updating multiple fields with AtomicReference and immutable objects

An atomic variable only protects a single value. If multiple fields must change consistently, you can group them into an immutable object and replace the entire reference using CAS.

~~~java
import java.util.concurrent.atomic.AtomicReference;

final class AccountState {
    final long balance;
    final long version;

    AccountState(long balance, long version) {
        this.balance = balance;
        this.version = version;
    }
}

final class Account {
    private final AtomicReference<AccountState> state =
            new AtomicReference<AccountState>(
                    new AccountState(1000L, 0L)
            );

    public boolean withdraw(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        while (true) {
            AccountState current = state.get();

            if (current.balance < amount) {
                return false;
            }

            AccountState updated = new AccountState(
                    current.balance - amount,
                    current.version + 1
            );

            if (state.compareAndSet(current, updated)) {
                return true;
            }
        }
    }

    public AccountState snapshot() {
        return state.get();
    }
}
~~~

Balance and version reside in the same immutable object. CAS replaces the entire snapshot at once, so readers do not observe a new balance with an old version in the same reference.

The loop may create multiple candidates under contention; only one candidate based on a specific snapshot is installed successfully. All computations in the loop must be safely repeatable.

If invariants are complex, updates are expensive, or contention is high, `synchronized`/Lock may be simpler and easier to maintain. AtomicReference is not the default choice for every object.

## 13. The ABA problem and version identification

Regular CAS only compares the current value with the expected value. A situation can occur where the value changes A → B → A. When the first thread returns to CAS expecting A, CAS sees A and succeeds even though the state has gone through a change cycle.

This is the ABA problem. It is especially relevant when the value represents state with history or ownership, such as a node in a lock-free data structure or a resource version.

One way to handle this is to attach a version/stamp to the reference using `AtomicStampedReference`:

~~~java
import java.util.concurrent.atomic.AtomicStampedReference;

String initial = "A";
AtomicStampedReference<String> ref =
        new AtomicStampedReference<String>(initial, 0);

int[] stampHolder = new int[1];
String current = ref.get(stampHolder);

int expectedStamp = stampHolder[0];

boolean changed = ref.compareAndSet(
        current,
        "B",
        expectedStamp,
        expectedStamp + 1
);
~~~

The stamp changes with every update according to the application protocol. When the value returns to A but the stamp differs, a CAS with the old stamp fails.

The stamp has a finite range and can overflow; do not use it as an infinitely persistent version. If a business version is needed, choose an appropriate version type and strategy.

`AtomicMarkableReference` provides a mark bit along with the reference, which is useful when you only need to distinguish marked/unmarked states rather than a numeric version.

## 14. Atomic arrays

When independent updates to individual array elements are needed, `AtomicIntegerArray` or `AtomicLongArray` can be used:

~~~java
import java.util.concurrent.atomic.AtomicIntegerArray;

AtomicIntegerArray counts = new AtomicIntegerArray(3);

counts.incrementAndGet(0);
counts.addAndGet(1, 5);

int first = counts.get(0);
int second = counts.get(1);
~~~

Each supported operation on an index is atomic. This does not turn a sequence of updates across multiple indices into a transaction. If an invariant involves multiple elements simultaneously, an additional coordination mechanism is required.

Do not access an external backing array to modify values directly if the goal is to use an atomic array; perform updates through the atomic array object's API.

## 15. LongAdder and LongAccumulator for high-contention updates

Since Java 8, `LongAdder` and `LongAccumulator` add options for numeric aggregations when many threads update concurrently.

Statistics counter example:

~~~java
import java.util.concurrent.atomic.LongAdder;

LongAdder requestCount = new LongAdder();

requestCount.increment();
requestCount.add(5L);

long total = requestCount.sum();
~~~

LongAdder distributes updates across multiple internal cells to reduce contention in some multi-writer workloads. In return, `sum()` during concurrent updates is not an atomic snapshot of all additions. It is more suitable for statistics and telemetry than for allocating unique IDs or coordinating state that needs an exact value at a synchronization point.

LongAccumulator allows accumulation using a combining function and an identity value:

~~~java
import java.util.concurrent.atomic.LongAccumulator;

LongAccumulator maximum =
        new LongAccumulator(Long::max, Long.MIN_VALUE);

maximum.accumulate(12L);
maximum.accumulate(35L);

long currentMax = maximum.get();
~~~

The example uses a method reference and requires Java 8+. The accumulation function must suit combining independent updates; it should typically be associative and commutative so the result does not depend on the order in which updates are distributed.

Do not replace AtomicLong with LongAdder if the caller needs each increment to return a unique sequence or needs compare-and-set on the total value.

## 16. Atomic, synchronized, and Lock: choosing by invariant scope

| Need | Mechanism to consider | Notes |
| --- | --- | --- |
| Increment/decrement a counter | AtomicInteger/AtomicLong | Simple, atomic operation |
| Set a flag once | AtomicBoolean.compareAndSet | One thread wins the state transition |
| Replace a reference | AtomicReference | CAS by reference identity |
| Update multiple fields together | synchronized or Lock; or immutable state + AtomicReference | Must protect the entire invariant |
| Multiple steps requiring condition waiting | Lock + Condition | Atomic does not replace condition wait |
| Multi-writer statistics without needing an exact instantaneous snapshot | LongAdder | Java 8+, optimized for contention |
| Complex lock-free data structures | Atomic/CAS or specialized libraries | Requires understanding ABA, retries, and memory ordering |

Atomics usually fit a small state with clear update operations. When logic involves multiple steps or multiple related variables, locks can be easier to understand.

Do not choose atomics just because you think locks are always slow. Performance depends on contention, core count, cache coherence, lock hold duration, and workload. Measure with a representative benchmark before optimizing.

## 17. Memory visibility and the Java Memory Model

Atomic classes do not only provide indivisibility for update operations. They also have memory effects similar to volatile accesses according to the contract of each method.

For example:

- `get()` has volatile read semantics.
- `set(value)` has volatile write semantics.
- `compareAndSet` and atomic read-modify-write operations provide the memory effects specified for that operation.

When one thread updates an atomic and another thread reads the same atomic variable, these memory effects help publish state according to the Java Memory Model.

However, the visibility of an atomic variable does not automatically protect all other fields in an object. If an object has `AtomicInteger count` and a mutable `String status` field, incrementing `count` does not automatically create a transaction for `status`.

When publishing an object via an atomic reference, initialization actions prior to publication are visible according to the corresponding memory relationship. Subsequent modifications to a mutable object still require separate synchronization.

## 18. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using volatile and then calling ++ | Lost updates still occur | Use atomic increment or lock the whole operation |
| Calling get, adding manually, then set | Two threads can overwrite each other | Use addAndGet/getAndAdd |
| Failing CAS but still using the old snapshot | Writing based on stale state | Read again and recompute in a loop |
| Putting side effects inside a CAS loop | Retries can execute side effects multiple times | Keep only pure computation inside the loop |
| Thinking AtomicReference makes the object value thread-safe | Only the reference is updated atomically | Use an immutable value or synchronize the object |
| Using AtomicLong as a unique ID across multiple JVMs | Sequence is only unique per instance without coordination | Use an appropriate distributed ID source |
| Using LongAdder to issue sequences | sum is not atomic per-ID allocation | Use AtomicLong |
| Ignoring ABA | CAS may succeed even though state went through a change cycle | Use version/stamp when state history matters |
| Updating multiple atomic fields separately | Readers can observe intermediate states | Use a shared lock or an immutable aggregate |
| Assuming atomics are always faster than synchronized | Can be slow when contention or loop retries are high | Measure the workload and pick the simplest mechanism that satisfies the invariant |
| Not distinguishing before/after return values | Using the wrong sequence or counter value | Choose getAndIncrement vs. incrementAndGet for the intended purpose |

## 19. Practice exercises

**Exercise 1 — Lost update.** Write a counter using plain `int`, have multiple threads increment it thousands of times concurrently, and compare the result with the expected value. Replace it with AtomicInteger and observe the difference.

**Exercise 2 — getAndIncrement and incrementAndGet.** Write an example issuing sequences to multiple threads. Record the return values of both methods and explain the difference between the pre-update and post-update values.

**Exercise 3 — CAS loop.** Write a method that updates the maximum value using `AtomicInteger.compareAndSet`. Create multiple threads submitting random candidates and verify the final max.

**Exercise 4 — Initialization flag.** Use `AtomicBoolean.compareAndSet` to ensure only one thread claims the right to start initialization. Extend the state to distinguish `STARTED`, `READY`, and `FAILED`.

**Exercise 5 — Immutable state.** Build `AccountState` with `balance` and `version`, stored in an `AtomicReference`. Implement deposit/withdraw using a CAS loop and verify the non-negative balance invariant.

**Exercise 6 — ABA.** Simulate a reference transitioning A → B → A. Observe that CAS on AtomicReference can succeed with the old A value; then try `AtomicStampedReference` to distinguish versions.

**Exercise 7 — AtomicLong and LongAdder.** Use both to count requests under multiple writers. Compare their purpose, sequence retrieval capability, and the meaning of `sum` during concurrent updates.

**Exercise 8 — Choosing a synchronization mechanism.** For three problems: a simple counter, concurrently updating `balance` and `version`, and waiting for a `READY` state, choose atomic, lock, or Condition. Explain the invariant that needs protection in each problem.

## 20. Takeaways

- Read-modify-write operations like `count++` involve multiple steps and can cause lost updates when executed concurrently by multiple threads.
- AtomicInteger, AtomicLong, AtomicBoolean, and AtomicReference provide atomic operations for a single value or a single reference.
- Use `incrementAndGet`/`getAndIncrement` and `addAndGet`/`getAndAdd` depending on whether the caller needs the value before or after the update.
- CAS compares the current state with an expected value and updates in a single step; on failure, read again and recompute.
- Volatile supports visibility but does not make compound read-modify-write operations atomic.
- AtomicReference only protects changing the reference; internal mutable objects still need immutable design or separate synchronization.
- Atomic operations on a single variable do not automatically protect multi-field invariants; consider Lock/synchronized or an immutable aggregate replaced via CAS.
- ABA may require a version/stamp if returning to the same value does not mean the state has not changed.
- LongAdder/LongAccumulator (Java 8+) suit aggregation under high contention, but do not replace AtomicLong when exact sequences or CAS are needed.
- Choose atomics according to invariants and workload; atomics are not faster than locks by default in all cases.
