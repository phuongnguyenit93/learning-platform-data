# Choosing Between Locks and Atomics by Update Scope

## 1. Context and goals

When multiple threads concurrently update shared state, we typically consider two groups of tools: locks such as `synchronized`/`ReentrantLock` and atomic variables such as `AtomicInteger`/`AtomicReference`. Both help coordinate concurrent access, yet address different scopes.

**Atomic variables fit when the invariant can be expressed as a single atomically updated value. Locks fit when an operation must protect multiple variables, multiple steps, or a region of related state.**

The classes in `java.util.concurrent.atomic` were introduced in Java 5 and still apply in modern Java. Java 8+ APIs added update functions such as `updateAndGet` and `LongAdder`; they are useful in the right workloads but do not replace the rule of choosing by synchronization scope.

After this lesson, you can:

- Identify the state invariant before choosing a synchronization mechanism.
- Use atomics for counters, status flags, references, and compare-and-set updates.
- Use locks when multiple fields must be updated as a unit.
- Use `AtomicReference` to replace an immutable snapshot containing multiple fields.
- Distinguish `AtomicLong` from `LongAdder` by consistency and throughput requirements.
- Identify check-then-act bugs, side effects in CAS loops, ABA, and integer overflow.

## 2. Start from the invariant, not from API names

Before choosing a tool, describe what must always remain true after every concurrent operation.

Examples:

- A request counter has only a single value that needs independent incrementing/decrementing.
- A `started` flag may transition from `false` to `true` only once.
- Two fields `available` and `reserved` must always sum to the initial capacity.
- A money transfer must decrease account A's balance and increase B's balance as one transaction.
- A configuration containing endpoint, timeout, and version must be observed by readers as a uniform snapshot.

The first two cases usually suit a single atomic. Cases involving multiple values need a lock covering the entire operation or an atomic reference to an immutable state object.

| Invariant scope | Usually suitable choice | Reason |
| --- | --- | --- |
| An independent integer, increment/decrement or CAS | `AtomicInteger` / `AtomicLong` | Updating one variable is performed atomically. |
| A toggle flag or one-time claim | `AtomicBoolean` | Can transition state conditionally using CAS. |
| A reference to immutable state | `AtomicReference` | Replaces the entire snapshot with a single compare-and-set. |
| Multiple mutable fields that must stay consistent simultaneously | `synchronized` or `Lock` | Lock covers the entire read-modify-write sequence. |
| Multiple operations needing to wait on a condition | `Lock` + `Condition` or monitor | Provides wait and wake-up tied to the invariant. |
| Multi-writer telemetry counter needing only approximate latest total | `LongAdder` (Java 8+) | Reduces update contention; summing is not an atomic snapshot while writing. |

Do not choose an atomic just because it is in the concurrency package, or choose a lock just because data has multiple fields. An immutable state object published via `AtomicReference` can still update multiple fields as one unit.

## 3. When is a single atomic variable enough?

### 3.1. Independent counter with AtomicInteger

A regular increment is not atomic:

~~~java
count++;
~~~

This is a sequence of reading the value, adding one, and writing back. Two threads can read the same value and lose an increment.

Use `AtomicInteger`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public class RequestCounter {
    private final AtomicInteger count = new AtomicInteger();

    public int recordRequest() {
        return count.incrementAndGet();
    }

    public int current() {
        return count.get();
    }
}
~~~

`incrementAndGet` increments and returns the new value as one atomic operation. If the old value needs to be returned, use `getAndIncrement`. For counters that can exceed `int` range, consider `AtomicLong`.

### 3.2. One-time state transition flag with AtomicBoolean

Example of a task initialized only once:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

public class OneTimeInitializer {
    private final AtomicBoolean started = new AtomicBoolean(false);

    public boolean startIfNeeded() {
        if (!started.compareAndSet(false, true)) {
            return false;
        }

        initialize();
        return true;
    }

    private void initialize() {
        // Khởi tạo tài nguyên.
    }
}
~~~

Only one thread can successfully change state from `false` to `true`. Other threads receive `false` and do not run the initialization branch.

However, this pattern marks `started` before `initialize()` completes. If initialization throws an exception, the flag stays `true` and subsequent calls do not retry. If business logic needs `NEW`/`STARTING`/`READY`/`FAILED` states, model state explicitly with a lock or `AtomicReference` instead of a single boolean.

## 4. When an operation requires multiple fields: use a lock

Suppose an inventory has two values:

- `available`: quantity remaining in stock.
- `reserved`: quantity reserved.

Invariant: the sum of both values must never exceed initial capacity; a reserve operation must decrease `available` and increase `reserved` together.

If two separate `AtomicInteger` instances are used:

~~~java
available.decrementAndGet();
reserved.incrementAndGet();
~~~

Each individual update is atomic, yet the pair of updates is not a transaction. A reader can observe state after `available` decreased but before `reserved` increased. Another thread can also interleave between the two steps and break validation logic.

Use a shared lock:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public class Inventory {
    private final Lock lock = new ReentrantLock();
    private int available;
    private int reserved;

    public Inventory(int initialQuantity) {
        if (initialQuantity < 0) {
            throw new IllegalArgumentException("negative quantity");
        }
        available = initialQuantity;
    }

    public boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        lock.lock();
        try {
            if (available < quantity) {
                return false;
            }
            available -= quantity;
            reserved += quantity;
            return true;
        } finally {
            lock.unlock();
        }
    }

    public int[] snapshot() {
        lock.lock();
        try {
            return new int[] { available, reserved };
        } finally {
            lock.unlock();
        }
    }
}
~~~

The write critical section protects both the condition check and the two updates. Readers wanting to observe both values consistently must also acquire the same lock throughout the snapshot operation.

`synchronized` can be used instead of `ReentrantLock` if timeouts, interruptible acquisition, or `Condition` are not needed. Prefer the simplest approach that satisfies the synchronization contract.

## 5. AtomicReference for multiple fields in one snapshot

Multiple fields do not automatically force using a lock if they can be grouped into an immutable object and the reference replaced as a single unit.

Service configuration example:

~~~java
import java.util.concurrent.atomic.AtomicReference;

final class ServiceConfig {
    final String endpoint;
    final int timeoutMillis;
    final long version;

    ServiceConfig(String endpoint, int timeoutMillis, long version) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
        this.version = version;
    }
}

public class ConfigStore {
    private final AtomicReference<ServiceConfig> current =
            new AtomicReference<ServiceConfig>(
                    new ServiceConfig("https://initial.example", 1000, 1L));

    public ServiceConfig read() {
        return current.get();
    }

    public void publish(
            String endpoint, int timeoutMillis, long version) {
        ServiceConfig replacement =
                new ServiceConfig(endpoint, timeoutMillis, version);
        current.set(replacement);
    }
}
~~~

Readers obtain a single reference and use a configuration version with `final` fields. Writers prepare a new object and swap the reference. Readers still holding the old object continue seeing the old snapshot; readers fetching after publication see the new snapshot.

The `set` method in the example is an unconditional replacement. If multiple writers publish concurrently and each must base its update on the version it read, one writer can overwrite another writer's result. In that case, use `compareAndSet` as in the next example to publish only if the reference is still the version the writer observed.

If there are multiple writers and updating is needed only when the state is still the version that was read, use `compareAndSet`:

~~~java
public boolean changeTimeout(int newTimeout) {
    for (;;) {
        ServiceConfig oldValue = current.get();
        ServiceConfig newValue = new ServiceConfig(
                oldValue.endpoint,
                newTimeout,
                oldValue.version + 1L);

        if (current.compareAndSet(oldValue, newValue)) {
            return true;
        }
        // Có writer khác cập nhật; đọc lại và tính lại.
    }
}
~~~

Each successful CAS replaces the entire reference. Snapshot fields are therefore observed from the same version. The object should be immutable after publication; if it contains mutable collections, copy or protect those collections separately.

## 6. Compare-and-set and update loops

CAS (compare-and-set) compares the current value with an expected value:

~~~java
boolean changed = atomic.compareAndSet(expected, update);
~~~

- If the current value matches `expected`, update to `update` and return `true`.
- If it does not match, do not update and return `false`.

CAS allows building conditional read-modify-write operations without application-level exclusive locking. With multiple writers, a CAS attempt may fail because another thread changed the value; callers typically re-read, recompute, and try again.

Bounded increment example:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public class BoundedCounter {
    private final AtomicInteger count = new AtomicInteger();
    private final int limit;

    public BoundedCounter(int limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("negative limit");
        }
        this.limit = limit;
    }

    public boolean tryIncrement() {
        for (;;) {
            int current = count.get();
            if (current >= limit) {
                return false;
            }
            if (count.compareAndSet(current, current + 1)) {
                return true;
            }
        }
    }
}
~~~

Checking the limit and incrementing occur within the same CAS loop. If you only wrote `if (count.get() < limit) count.incrementAndGet()`, two threads could simultaneously see capacity remaining and both increment past the limit.

### 6.1. CAS loops must recompute from the new state

When CAS fails, do not keep using the old value as if the update succeeded. You must re-read and recompute the result based on the current state.

Do not place non-repeatable side effects inside a CAS loop:

~~~java
for (;;) {
    int oldValue = count.get();
    chargeCreditCard(); // Sai: CAS có thể thất bại và gọi lại nhiều lần.
    if (count.compareAndSet(oldValue, oldValue + 1)) {
        break;
    }
}
~~~

A CAS loop can run multiple times. Computation inside must be pure or safely repeatable; execute side effects only after the update succeeds, or coordinate side effects with a separate protocol.

### 6.2. Convenient update functions in Java 8+

`AtomicInteger`, `AtomicLong`, and `AtomicReference` have methods such as `updateAndGet`, `getAndUpdate`, and `accumulateAndGet`. They encapsulate the CAS loop to keep code shorter:

~~~java
AtomicInteger count = new AtomicInteger();
int newValue = count.updateAndGet(value -> value + 1);
~~~

The update function may be called again when there is contention and CAS fails. Therefore, the function must have no side effects or must be safe to execute multiple times. Do not send emails, write to a database, or increment another counter inside the function. These lambda overloads exist since Java 8; for Java 5, write a CAS loop using `get` and `compareAndSet` as in the earlier example.

## 7. Limits of atomics: multiple variables do not automatically form a transaction

Two separate atomics guarantee only each operation on each variable:

~~~java
AtomicInteger debit = new AtomicInteger(100);
AtomicInteger credit = new AtomicInteger(50);

debit.addAndGet(-10);
credit.addAndGet(10);
~~~

If this is a transfer, a reader can observe `debit` reduced while `credit` has not yet increased. If the process stops between the two statements, the state is also incomplete. Atomicity of each variable does not create atomicity for the whole business operation.

Options:

1. Use a shared lock for both accounts and all related read operations.
2. Represent all related state in an immutable object and update one `AtomicReference` using CAS.
3. Use storage-layer transactions if data resides in a database and guarantees across multiple processes are needed.

Do not use two independent atomics to replace a transaction merely because each addition/subtraction is atomic.

## 8. AtomicInteger/AtomicLong or LongAdder?

`LongAdder` was added in Java 8 to support counters with many concurrently updating threads. It spreads update contention across multiple internal cells and combines them when reading the sum.

| Criterion | `AtomicLong` | `LongAdder` |
| --- | --- | --- |
| Updates | One shared atomic value. | Spreads updates to reduce contention. |
| Reads | `get()` returns current value with atomic semantics. | `sum()` sums cells; during concurrent updates, not an atomic snapshot. |
| Conditional CAS | Has `compareAndSet`. | Does not provide a CAS protocol on the sum. |
| Used as exact quota/sequence | More suitable. | Unsuitable if decisions require an exact linearized total. |
| High-throughput telemetry and stats | Can be used. | Often suitable with many writers. |

Statistics example:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

ConcurrentHashMap<String, LongAdder> requestCounts =
        new ConcurrentHashMap<String, LongAdder>();

public void record(String endpoint) {
    LongAdder adder = requestCounts.get(endpoint);
    if (adder == null) {
        LongAdder candidate = new LongAdder();
        LongAdder existing =
                requestCounts.putIfAbsent(endpoint, candidate);
        adder = (existing == null) ? candidate : existing;
    }
    adder.increment();
}
~~~

This usage is compatible with Java 8 and later. For Java 5, use `AtomicLong` or `AtomicInteger`. Do not use `LongAdder.sum()` as a hard condition like "if total is below quota, allow adding"; multiple threads can check the same observed sum and exceed the limit.

## 9. ABA and state returning to an old value

CAS typically checks whether the current value equals the expected value. For a reference, a situation can occur:

1. Thread A reads reference X.
2. Thread B changes X to Y.
3. Thread B changes Y back to the exact reference X.
4. Thread A CASes from X to Z and succeeds because the current reference is X again.

Thread A does not know the state ever changed. This is the ABA problem. It matters when the algorithm must know there were no intermediate changes, rather than only knowing the current value equals the old value.

If detecting version changes is needed, consider `AtomicStampedReference` to attach a stamp/version to the reference, or design a state object with a monotonically increasing version:

~~~java
import java.util.concurrent.atomic.AtomicStampedReference;

String initial = "A";
AtomicStampedReference<String> state =
        new AtomicStampedReference<String>(initial, 1);

int[] stampHolder = new int[1];
String observed = state.get(stampHolder);
int observedStamp = stampHolder[0];

state.compareAndSet(
        observed,
        "B",
        observedStamp,
        observedStamp + 1);
~~~

A stamp helps distinguish two occurrences of the same reference if the version is incremented per the rules. It does not automatically solve all object lifecycle issues; you must clearly define when the version increments and avoid letting the stamp wrap around while the algorithm still holds an old snapshot.

For many business applications, using an immutable object with a version field and CAS on `AtomicReference` is easier to read.

## 10. Memory visibility of atomic variables

Atomic classes not only make update operations atomic; they also provide memory effects per the API contract. An atomic write and corresponding atomic read can be used to publish state between threads.

For example, if a writer initializes an object before placing its reference into `AtomicReference`, a reader retrieving that reference will see the initialization writes that occurred prior to publication:

~~~java
final class Settings {
    final String region;
    final int timeout;

    Settings(String region, int timeout) {
        this.region = region;
        this.timeout = timeout;
    }
}

AtomicReference<Settings> current =
        new AtomicReference<Settings>();

Settings settings = new Settings("ap-southeast-1", 2000);
current.set(settings);

// Luồng khác:
Settings visible = current.get();
~~~

Using immutable objects makes publication and reading snapshots easier to reason about. If a mutable object continues to be modified after being placed in an atomic reference, those modifications need separate visibility and synchronization mechanisms; an atomic reference does not turn the whole object atomic.

## 11. Integer overflow and value-range limits

`AtomicInteger` and `AtomicLong` follow Java integer arithmetic. When exceeding the type range, values wrap around in two's complement representation; incrementing does not automatically throw an exception on overflow.

If a counter has a business limit, the limit must be checked within the same atomic operation as in the `BoundedCounter` example. Do not check with one `get()` call and then call `incrementAndGet()` separately.

For sequence IDs, decide upfront the behavior when approaching the limit: reject, switch to a wider type, reinitialize per a protocol, or use another ID source. Do not assume atomic classes automatically protect against overflow.

## 12. Decision table: lock or atomic?

| Question | If the answer is yes | Recommended direction |
| --- | --- | --- |
| Only a single value needs atomic updates? | A counter, flag, or single reference. | Atomic is suitable. |
| Need to check a condition then update the same variable? | E.g., increment without exceeding a limit. | CAS loop or conditional atomic method. |
| Multiple fields must change as one unit? | E.g., debit/credit or available/reserved. | Shared lock or immutable state in `AtomicReference`. |
| Need to wait on a condition and wake threads? | E.g., waiting for a non-empty queue. | `Condition`/monitor or an appropriate `BlockingQueue`. |
| Only measuring telemetry with many writers? | Accept that observed sum is not an atomic snapshot during updates. | `LongAdder` (Java 8+). |
| Must perform I/O or callbacks in the workflow? | Slow work or side effects. | Do not hold locks for long; separate I/O from critical section and use a clear update protocol. |
| Code is simple and contention is low? | A small invariant. | `synchronized` is often readable and sufficient. |

A practical selection workflow:

1. Write the invariant in a short sentence.
2. Determine whether the invariant involves one variable, one reference, or multiple variables.
3. Choose an atomic operation or a lock spanning the entire invariant.
4. Define behavior for interrupts, retries, timeouts, and exceptions.
5. Measure performance under real workloads; do not assume CAS is always faster than locks.

## 13. Common mistakes

| Wrong assumption | Reality |
| --- | --- |
| `count++` is safe because the variable is `int`. | Increment involves read-modify-write; use atomic or a lock. |
| Two `AtomicInteger` instances form a transaction. | Each variable is updated separately; a shared lock or an `AtomicReference` to state is needed. |
| `get()` followed by `incrementAndGet()` is an atomic check-and-increment. | Another thread can interleave; use a CAS loop or a lock. |
| CAS succeeding means the loop runs only once. | CAS can fail multiple times; computation must be safe to repeat. |
| Charging payment or sending email is fine inside a CAS loop. | Side effects can execute multiple times; execute only after commit succeeds or use a separate protocol. |
| `LongAdder` is equivalent to `AtomicLong` for all purposes. | `sum()` during updates is not an atomic snapshot and cannot be used for exact quotas. |
| `AtomicReference` makes the inner object thread-safe. | It only synchronizes reading/swapping the reference; mutable object state needs separate protection. |
| CAS cannot encounter ABA. | Values can change A→B→A; use stamp/version when detecting intermediate changes is needed. |
| `AtomicInteger` automatically blocks overflow. | `int` arithmetic can wrap; limits must be checked inside the same atomic operation. |

## 14. Self-check exercises

**Question 1.** An independent request counter needs to be incremented from multiple threads. Choose `AtomicInteger` or `ReentrantLock`?

**Answer:** `AtomicInteger` is usually sufficient because the invariant is just a single count value and increment operations are built in.

**Question 2.** Two fields `available` and `reserved` must always change together. Are two separate atomics enough?

**Answer:** No. Use a shared lock covering the operation or group state into an immutable object and update through one `AtomicReference`.

**Question 3.** Why does the pattern `if (count.get() < limit) count.incrementAndGet()` have a race?

**Answer:** Multiple threads can all see `count` below `limit` and all increment. Checking and updating must reside inside one CAS loop or locked region.

**Question 4.** When is `LongAdder` more suitable than `AtomicLong`?

**Answer:** When many threads update statistical metrics at high frequency and reading the total does not require a strict linearized snapshot during updates.

**Question 5.** Why should a function passed to `updateAndGet` not send emails or write to a database?

**Answer:** The function may be re-evaluated multiple times under CAS contention; side effects can repeat even though only one final update succeeds.

**Question 6.** Does `AtomicReference` make a mutable configuration object safe for all reads/writes?

**Answer:** No. It protects replacing the reference; use an immutable snapshot or separate synchronization for mutable fields.

**Question 7.** When is `AtomicStampedReference` needed?

**Answer:** When an algorithm must detect that a reference changed and returned to the same value (ABA), and a stamp/version can be managed consistently.

## Takeaways

Choose the mechanism according to invariant scope. An independent counter, flag, or reference usually suits atomics; multiple fields needing to change as one unit usually need a shared lock or an immutable snapshot replaced with `AtomicReference`. CAS loops must re-read and recompute on failure, without placing repeatable side effects inside. `LongAdder` fits multi-writer telemetry but does not replace `AtomicLong` in quotas or decisions requiring exact sums. Atomics provide atomicity and visibility for the managed variable; they do not automatically make mutable objects thread-safe or create multi-variable transactions.

### References

- [Java SE API — `AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic operations, CAS, and update functions.
- [Java SE API — `AtomicReference`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): reference replacement and conditional updates.
- [Java SE API — `AtomicLong`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): atomic counters and sequences.
- [Java SE API — `LongAdder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): distributed counter for concurrent updates.
- [Java SE API — `AtomicStampedReference`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicStampedReference.html): reference with stamp to detect version changes.
- [Java SE API — `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): explicit locking contract and memory synchronization effects.
