# Choosing by Read/Write Ratio and Verification Complexity: `StampedLock` or Another Tool?

> **Module:** Java 8 → **`StampedLock`**. The focus is not memorizing one concurrency class, but **making the right decision** when weighing read/write ratios, lock hold durations, contention, the cost of validating optimistic reads, and maintenance complexity. The core APIs presented have existed since Java 8 and **remain used on modern Java**.

## 1. The problem: "more reads than writes" is not enough to choose `StampedLock`

Suppose an application has two interrelated fields: `x` and `y`. Hundreds of threads frequently read the pair; occasionally a writer updates both so that `x == y`. You could use:

- `synchronized`: a single monitor protecting all accesses; short code and easy to verify.
- `ReentrantLock`: an explicit lock offering `tryLock`, timeouts, interruptible locking, and `Condition` when needed.
- `ReentrantReadWriteLock`: allows **multiple concurrent readers**, exclusive writer; provides reentrancy and `Lock` views.
- `StampedLock` with `readLock()/writeLock()`: also separates read/write modes, but requires **holding stamps** to unlock and is non-reentrant.
- `StampedLock` with `tryOptimisticRead()/validate()`: reads optimistically **without holding a read lock**, then verifies whether a writer intervened.
- `AtomicReference<ImmutableSnapshot>`: writers publish a new immutable snapshot, and readers read one atomic reference without a read lock.

A sound choice does not look only at "90% reads, 10% writes". You must ask:

1. How long does each read or write take?
2. How many threads contend on **the exact same state**?
3. Does reading multiple fields require a single consistent snapshot?
4. Can the optimistic read section stay safe if it transiently observes inconsistent data?
5. How often does `validate()` fail and force a re-read under a read lock?
6. Does the code recurse, use `Condition`, or require fairness?
7. Is the complexity of mode conversions, stamps, and fallbacks worth the measurable improvement?

**Learning rule:** Choose for **correct semantics first**, measure performance second. An implementation achieving high throughput while occasionally publishing wrong results is still a broken implementation.

## 2. Competing tools and their contracts

| Tool | Concurrency on reads | Write path | Consistent multi-field read | Key considerations |
| --- | --- | --- | --- | --- |
| `synchronized` | One thread inside the same monitor at a time | Exclusive monitor | Yes, if all writers/readers use the same monitor | Concise, reentrant, no standard timed-acquire API |
| `ReentrantLock` | One thread in critical section | Single exclusive lock | Yes, if all accesses use the lock | Reentrant, `Condition`, optional fairness policy |
| `ReentrantReadWriteLock` | Multiple readers can hold read locks concurrently | Exclusive writer | Yes, when holding the read lock properly | Reentrant, two-mode management overhead, cannot arbitrarily upgrade |
| `StampedLock.readLock` | Multiple readers hold stamps concurrently | Exclusive writer | Yes, when holding the read lock properly | **Non-reentrant**, requires stamp management |
| `StampedLock.tryOptimisticRead` | Holds no read lock; writers are not blocked as by readers | Writers still use `writeLock` | **Only use copies after `validate` succeeds**, or fall back | Can be fast for short reads, yet easy to misuse |
| `AtomicReference<Snapshot>` | Very short reader `get` | Writer atomically swaps entire reference | Yes, if `Snapshot` is truly immutable and safely published | Allocation / CAS retries / snapshot copy cost |
| `volatile` with **one immutable snapshot** | Reader fetches volatile reference | Writer swaps reference after full construction | Yes, for a properly published immutable snapshot | Does not provide conditional multi-writer updates on its own |
| `ConcurrentHashMap` | Concurrent per-key operations | Per-key update APIs | Does not automatically snapshot whole map | Fits independent key/value access, not default multi-field invariants |

**Do not equate these tools.** An `AtomicReference<Snapshot>` can be great when objects are small and immutable, but is not a replacement for locks when updating multiple external resources as a unit.

## 3. Understanding the three modes of `StampedLock` accurately

`StampedLock` in `java.util.concurrent.locks` has three modes:

### 3.1. Write lock

`writeLock()` acquires exclusive write access. While holding a write lock, other read locks are not granted and optimistic read validations from older stamps fail.

~~~java
StampedLock lock = new StampedLock();
long stamp = lock.writeLock();
try {
    x++;
    y++;
} finally {
    lock.unlockWrite(stamp);
}
~~~

This is an **illustrative snippet inside a class**, assuming fields `x`, `y` are protected by the same `lock`.

### 3.2. Read lock

`readLock()` acquires a shared read lock; multiple readers can read concurrently, while writers cannot update as long as readers hold the lock.

~~~java
long stamp = lock.readLock();
try {
    int localX = x;
    int localY = y;
    // Use both inside critical section or return an immutable snapshot.
} finally {
    lock.unlockRead(stamp);
}
~~~

This is an **illustrative** snippet with `lock`, `x`, `y` declared in the same class. If the snapshot must outlive the unlock, return an immutable object holding both values rather than a reference to a mutable object modified by writers.

### 3.3. Optimistic read

`tryOptimisticRead()` acquires neither an exclusive nor a shared read lock. It returns a **nonzero stamp** if no write lock is held at the moment of the attempt. `validate(stamp)` verifies that **no write lock was acquired** since the stamp was issued.

~~~java
long stamp = lock.tryOptimisticRead();
int localX = x;
int localY = y;
if (stamp == 0L || !lock.validate(stamp)) {
    stamp = lock.readLock();
    try {
        localX = x;
        localY = y;
    } finally {
        lock.unlockRead(stamp);
    }
}
return new PairValue(localX, localY);
~~~

This is a **code snippet inside a method**, requiring a class with `lock`, `x`, `y`, and an immutable record-like class `PairValue`; it is not a standalone Java file. It reads only two primitive fields in the optimistic segment, validates, and on failure acquires a real read lock to re-read.

**Core point:** optimistic reads **do not protect reads prior to `validate`** from observing data modified concurrently by a writer. Only after validation succeeds may the copy be used per contract. If validation fails, **discard all optimistic values and re-acquire under a read lock**; never retain one old field and read another fresh field as a valid snapshot.

## 4. Read/write ratio: define properly before optimizing

### 4.1. Call-count ratio

A system with 95,000 reads and 5,000 writes in the same observation window has:

~~~text
Read fraction  = 95_000 / 100_000 = 95%
Write fraction =  5_000 / 100_000 =  5%
Read : write   = 19 : 1
~~~

This is a **numeric example**, not an official decision threshold. There is no formal rule saying "if reads exceed 90%, always use `StampedLock`".

### 4.2. Lock hold duration matters even more than call counts

Compare:

| Scenario | Read count | Single read duration | Write count | Single write duration | Preliminary assessment |
| --- | --- | --- | --- | --- | --- |
| A | Very high | Very short copy of two integers | Low | Very short write of two integers | Optimistic read may help |
| B | Very high | Traversing a complex mutable tree | Low | Multi-step tree mutation | Optimistic segment too risky when reading graphs |
| C | High | Copying one immutable reference | Low | Constructing an immutable object | `AtomicReference`/volatile snapshot may be simpler |
| D | High | Long processing block under read lock | Moderate | Long critical section | Writers can wait despite high read fraction |
| E | Low | Fast read | Very high | Continuous writes | Optimistic validation often fails or falls back heavily |

A **count-based** ratio does not capture time overlap between critical sections. Even rare writes that take a long time can occupy most of the wall-clock time.

### 4.3. Length of the optimistic read window

When an optimistic reader performs these steps:

~~~text
T0: obtain stamp
T1: read field A
T2: read field B
T3: read field C
T4: validate
T5: use snapshot if valid
~~~

The interval `T0 → T4` is **the window vulnerable to writer invalidation**. A longer optimistic section gives writers more opportunity to interleave. Reading two primitive fields makes a short window. Iterating over 10,000 elements, invoking object methods, or building JSON makes a long window that may already be unsafe prior to `validate`.

### 4.4. Optimistic advantage depends on validation success probability

If optimistic reads fail often, work done in the optimistic branch is discarded and repeated under a read lock. A very simplified cost model (**not an official performance formula**):

~~~text
Expected read cost ≈ optimistic attempt cost
                   + local copy cost
                   + validate cost
                   + (fallback rate × locked re-read cost)
~~~

This model omits scheduling, cache effects, contention, and write delays; its point is to show **read/write ratio alone is insufficient**. You must measure both validation failure rate and re-read duration.

### 4.5. Read/write ratio must be measured per contention point

An application with 99% reads where each reader touches a **different key** in `ConcurrentHashMap` behaves very differently from 99% readers contending on **a single mutable object**. Measure concurrency at the exact guarded resource rather than aggregate system requests.

## 5. Why is verifying optimistic reads the hardest part?

### 5.1. Validate after copying, before using

Safe pattern for primitive fields:

~~~java
long stamp = lock.tryOptimisticRead();
long localA = a;
long localB = b;
if (stamp == 0L || !lock.validate(stamp)) {
    long read = lock.readLock();
    try {
        localA = a;
        localB = b;
    } finally {
        lock.unlockRead(read);
    }
}
return new Snapshot(localA, localB);
~~~

This is a **method fragment**; `Snapshot` is an immutable two-field object. `return` sits inside a method having `lock`, `a`, and `b`.

By **copying first and validating second**, the code accepts the read pair only when no write-lock acquisition intervened between stamp and validation. Never write `if(validate(stamp))` **before** reading fields assuming subsequent reads belong to the validated snapshot.

### 5.2. Never use unvalidated optimistic data to cause side effects

Wrong:

~~~java
long stamp = lock.tryOptimisticRead();
long count = sharedCount;
sendPayment(count); // COUNTEREXAMPLE: unvalidated.
if (!lock.validate(stamp)) {
    // Too late to roll back an already-sent payment.
}
~~~

This snippet is **not a runnable program**; `sendPayment` illustrates a dangerous side effect. A writer may have invalidated the read data before validation; never send emails, issue payments, write to a DB, or enforce quotas on unvalidated values.

Rather, follow **copy primitives → validate/fallback → build immutable result → exit lock logic → make business decision**, while still using transactions/idempotency if external side effects need stronger guarantees.

### 5.3. Do not traverse arbitrary object graphs inside an optimistic segment

A dangerous example:

~~~java
long stamp = lock.tryOptimisticRead();
int size = mutableList.size();
Object element = mutableList.get(0);
// COUNTEREXAMPLE: operating on a mutable graph being mutated by a writer.
// validate afterward cannot make an already-occurred exception/side effect disappear.
~~~

`mutableList` is an unprotected object in this illustrative snippet. If a writer modifies the backing array/list between the two calls, you can hit `IndexOutOfBoundsException`, bizarre transient data, or other failures **before** ever reaching `validate`. Never assume final validation "legitimizes" calling methods intolerant of racy state.

**`StampedLock` Javadoc explicitly warns about this.** Write optimistic reads only when you thoroughly understand the representation and guarantee transient reads are safe. For complex mutable graphs, **a read lock** or **an immutable snapshot** is usually far easier to verify.

### 5.4. Primitive fields do not automatically mean an atomic snapshot

Two fields `x` and `y` updated sequentially by a writer inside a write lock:

~~~java
long write = lock.writeLock();
try {
    x++;
    y++;
} finally {
    lock.unlockWrite(write);
}
~~~

An optimistic reader can read new `x` and old `y` if interleaved between the two updates. However, because the writer acquired the write lock after the stamp, `validate(stamp)` will fail and the local values must be discarded.

Therefore, tests should assert `x == y` **only after valid/fallback**, never asserting invariants on temporary pre-validation values.

### 5.5. Memory visibility depends on successful validation

For optimistic reads, the JDK ties memory synchronization to the write unlock and successful validation. Never treat `tryOptimisticRead()` as equivalent to a real read lock; if `validate` fails, there is no consistent-snapshot guarantee for the reads in between.

This is vital during code reviews: merely seeing `StampedLock` in a class is not enough to prove data is synchronized. You must verify **the exact copy/validate/fallback order** and which operations are permitted in between.

### 5.6. A true `validate` does not mean state never changes again

After validation succeeds, another writer can still change the object immediately afterward. What the caller holds is a **snapshot confirmed at read time**, not a lock keeping future state constant.

If an update requires a conditional check like "if `A` still equals 10", use a write lock, CAS, or transaction rather than relying on read-only optimistic validation and writing outside locks.

## 6. When choosing `StampedLock` optimistic reads makes sense

A relatively favorable case:

- Compact state, such as two coordinate numbers, a few metrics, or a simple internal object.
- Writers always update under **the same `StampedLock` write mode**.
- Reads are very frequent and short; validation failures are rare in real workloads.
- The optimistic read merely loads a few primitive fields into locals without invoking race-sensitive methods.
- When validation fails, the code has a **correct, easily testable read-lock fallback**.
- No reentrancy, `Condition`, or fairness is needed.
- Benchmarks show meaningful improvements over simpler alternatives.

Example:

~~~java
final class Point {
    private final StampedLock lock = new StampedLock();
    private double x, y;

    double distanceFromOrigin() {
        long stamp = lock.tryOptimisticRead();
        double localX = x;
        double localY = y;
        if (stamp == 0L || !lock.validate(stamp)) {
            stamp = lock.readLock();
            try {
                localX = x;
                localY = y;
            } finally {
                lock.unlockRead(stamp);
            }
        }
        return Math.sqrt(localX * localX + localY * localY);
    }

    void move(double dx, double dy) {
        long stamp = lock.writeLock();
        try {
            x += dx;
            y += dy;
        } finally {
            lock.unlockWrite(stamp);
        }
    }
}
~~~

This is a **standalone illustrative class demonstrating the technique**, requiring `import java.util.concurrent.locks.StampedLock;`. `double` works here too because reading copies only primitive fields. There are no side effects in the optimistic section, and `sqrt` runs only after validate/fallback.

**Important:** If the state representation evolves into an object graph, never assume the optimistic code can be reused without re-auditing every read operation.

## 7. When to use `StampedLock.readLock` instead of optimistic reads

`StampedLock.readLock()` is the more conservative choice if:

- Reads must traverse multiple fields, arrays, collections, or structurally mutable objects.
- The operation cannot easily be reduced to **copying primitives into locals**.
- Validation failures happen often, making double reads costly.
- The read result needs a consistent view across a short critical section.
- Code already uses `StampedLock` for mode conversion or write-lock protocols, yet optimistic reads bring no clear advantage here.

~~~java
long stamp = lock.readLock();
try {
    // Read protected data inside this block.
    return computeFromProtectedState();
} finally {
    lock.unlockRead(stamp);
}
~~~

This is a **method fragment**; `computeFromProtectedState()` is an internal helper aware that the read lock is held and **does not re-acquire the same lock**. `StampedLock` is **non-reentrant**: if a helper calls `readLock()` or `writeLock()` again improperly, you can hang or run into mode-management bugs.

Choosing a read lock generally makes correctness easier to verify than optimistic reads, though not always fastest. Where optimistic mode is unneeded, `ReentrantReadWriteLock` may also be worth considering to avoid stamp complexity.

## 8. When `ReentrantReadWriteLock` fits better than `StampedLock`

`ReentrantReadWriteLock` fits well when:

- Design is already built around `Lock`/`ReadWriteLock` interfaces.
- Methods may call each other nestedly and need controlled reentrancy.
- A clearly structured read/write block frequently needs protection.
- No optimistic segment is safe and short enough to yield a benefit.
- Standard lock patterns are preferred for integration.
- `ReentrantReadWriteLock`'s fairness policy is desired, accepting its throughput tradeoff.

Example:

~~~java
ReentrantReadWriteLock rw = new ReentrantReadWriteLock();

rw.readLock().lock();
try {
    // Read data guarded by the same rw.
} finally {
    rw.readLock().unlock();
}
~~~

This is an **illustrative snippet**, requiring `import java.util.concurrent.locks.ReentrantReadWriteLock;`.

### 8.1. Read/write locks do not automatically make mutable graphs immutable

If a reader obtains a reference to an `ArrayList` and carries it outside the read lock, a writer can still mutate the list after the reader unlocks. You must **copy a snapshot** or return a truly immutable object to use it safely beyond the critical section.

### 8.2. Reentrancy helps, yet easily hides nested locking

Reentrancy is not free to reason about. An internal method re-acquiring the lock can extend lock hold times unexpectedly. Even with `ReentrantReadWriteLock`, you must audit lock ordering, hold durations, side effects, and how readers block writers.

### 8.3. Never upgrade read to write arbitrarily

Even though `ReentrantReadWriteLock` is reentrant, read→write upgrades are not inherently safe. A thread holding a read lock and attempting to acquire a write lock can deadlock in standard configurations. If an upgrade is required, consider a release/read/recheck protocol or redesigning the state machine.

### 8.4. Fair mode is not a "speedup"

Fair policies can reduce starvation in some scenarios, usually at the cost of scheduling/throughput overhead. Choose fair mode for workload fairness/latency requirements, not out of a belief that all threads will run faster.

## 9. When `synchronized` or `ReentrantLock` is the better choice

### 9.1. Very short critical sections with low contention

With only a few threads doing very brief reads/writes, `synchronized` has a major edge in **readability and reviewability**:

~~~java
final class SafeCounter {
    private long count;

    synchronized void add() {
        count++;
    }

    synchronized long get() {
        return count;
    }
}
~~~

This is a **simple standalone Java class**. It guards a single variable; introducing `StampedLock` here would add boilerplate with no measurable benefit.

### 9.2. Needing wait/signal or timed/interruptible locking

`ReentrantLock` provides convenient APIs such as `tryLock()`, `tryLock(timeout,unit)`, `lockInterruptibly()`, and `newCondition()`. If logic requires `Condition` or per-thread ownership, it is a strong alternative to consider.

`StampedLock` has timed and interruptible acquires, yet does not directly implement `Lock` or `ReadWriteLock`; its lock views offer a subset of features and do not turn `StampedLock` into a `ReentrantLock`.

### 9.3. "Simplicity" is also an engineering property

A read path with two primitive fields using `StampedLock` optimistic reads can be straightforward. A system with 8 nested methods, multiple mode conversions, and callbacks can incur stamp, retry, unlock, and conversion complexity that outweighs its benefits.

Evaluate during code review:

- How many exception/early-return paths must release the stamp?
- Is it necessary to track whether the current stamp is read or write?
- Could any helper re-acquire the lock?
- Do all writers use the same write lock?
- Do optimistic reads invoke methods on mutable objects?
- Is there a test forcing validation failure?
- Is anyone treating stamps like booleans or IDs?

If these cannot be answered effortlessly, simpler solutions usually deserve preference.

## 10. When immutable snapshots + `AtomicReference` are worth considering

If frequent reads access a **small immutable object**, you can publish snapshots through `AtomicReference<Snapshot>`.

~~~java
final class Snapshot {
    final long left;
    final long right;

    Snapshot(long left, long right) {
        this.left = left;
        this.right = right;
    }
}

AtomicReference<Snapshot> state =
        new AtomicReference<>(new Snapshot(0, 0));

Snapshot before = state.get();
state.updateAndGet(previous ->
        new Snapshot(previous.left + 1, previous.right + 1));

Snapshot after = state.get();
~~~

This is an **illustrative class and logic snippet**, requiring `import java.util.concurrent.atomic.AtomicReference;`.

### 10.1. Why is it easy for readers to verify?

Readers only fetch **one reference** to a safely published immutable object. They never read two mutable fields that a writer could change in between. Even if a writer updates the reference after `get()`, the old snapshot **remains immutable**, so readers can use it freely without validation.

### 10.2. Tradeoffs on the writer side

- Allocating new objects can increase allocation/GC pressure.
- CAS on a single `AtomicReference` under many concurrent writers can retry.
- The `updateAndGet` function may execute multiple times under contention; it must be **side-effect-free**.
- If the snapshot is a large graph, copying can be expensive.
- Only the single reference update is atomic; updating a database and the reference simultaneously does not magically form a system-wide transaction.

### 10.3. A single `volatile` reference can also suffice

If there is **only one writer** or external synchronization already serializes writes, a `volatile Snapshot current` field reassigned to new snapshots provides simple publication. However, if **multiple writers** must compute updates based on the old state, plain assignment suffers lost updates; CAS or a lock is required.

### 10.4. Choosing the right approach

| Problem | Design direction |
| --- | --- |
| Two primitive fields, read-heavy, write-rare, easy fallback | Consider `StampedLock` optimistic |
| Small immutable config, readers need stable references | Consider `volatile`/`AtomicReference` snapshot |
| Complex mutable object graph | Explicit read lock/lock or immutable redesign |
| Many readers, moderate writers, no optimistic needed | `ReentrantReadWriteLock` may be easier to maintain |
| Single counter | `AtomicLong`/`LongAdder` depending on semantics |
| Small state with low concurrency | `synchronized` usually suffices |

No single option is optimal under all conditions. Choose based on correctness, required operations, and subsequent measurements.

## 11. Write contention erodes optimistic read benefits

### 11.1. Frequent writers cause validations to fail

Optimistic reads are accepted only when no write-lock acquisition intervenes between acquiring the stamp and `validate`. If writers acquire write locks continuously, readers may:

1. Obtain stamp.
2. Copy fields.
3. Observe `validate(stamp) == false`.
4. Acquire the read lock to copy again.

Then total cost can exceed acquiring the read lock upfront. Never apply a 70/30 or 90/10 ratio mechanically: what matters is **overlap window** and actual duration.

### 11.2. Validation failure is not an exception

`validate(stamp)` returns a boolean; `false` is a normal contention outcome, not corrupted data. Do not log heavy stack traces on every failed validation. It is a normal contention metric whose frequency you may want to track.

### 11.3. One fallback or multiple optimistic retries?

A simple, easily verifiable approach:

~~~text
Try optimistic -> validate
   |
   +-- true  -> use immutable result
   |
   +-- false -> re-read under read lock, then return result
~~~

Never write an infinite optimistic retry loop when writers update continuously. It can cause starvation, waste CPU, and still offers no fairness guarantee.

If you decide to retry a few times to avoid acquiring the lock, justify why (measured benefit), bound the retries, and provide an explicit fallback afterward. Usually **one optimistic attempt + one read-lock fallback** is the easiest starting point to verify.

### 11.4. Too many writers affect even lock-free readers

Optimistic readers do not block writers from updating, yet writers invalidate every existing stamp. If the whole system must handle a heavy write stream, the issue goes beyond lock choice and may require **partitioning/sharding state**, shortening critical sections, immutable snapshots, or redesigning the workload.

## 12. Non-reentrancy, conversion, and `StampedLock` complexity

### 12.1. `StampedLock` is non-reentrant

Do not write:

~~~java
long write = lock.writeLock();
try {
    callHelperThatAcquiresSameLock(); // COUNTEREXAMPLE.
} finally {
    lock.unlockWrite(write);
}
~~~

Here `callHelperThatAcquiresSameLock` is a placeholder name, not a real function. If a helper re-acquires the lock unaware of the already-held stamp, code can self-block. Compared to `synchronized` or `ReentrantLock`, `StampedLock` demands more careful method structuring.

### 12.2. A stamp is not an arbitrary token

Acquire methods return `long`, yet stamps only have meaning for a **specific `StampedLock` instance and mode**. Never use them as IDs, store them in databases, add/subtract them, share them uncontrollably, or unlock twice.

~~~java
long stamp = lock.tryReadLock();
if (stamp != 0L) {
    try {
        // Read lock held.
    } finally {
        lock.unlockRead(stamp);
    }
}
~~~

`0L` means acquisition failed. For an optimistic stamp, **never** call `unlockRead(stamp)`; it is a token to `validate`, not a real read lock.

### 12.3. Read → write conversion can succeed or return zero

~~~java
long stamp = lock.readLock();
boolean writeMode = false;
try {
    long upgraded = lock.tryConvertToWriteLock(stamp);
    if (upgraded != 0L) {
        stamp = upgraded;
        writeMode = true;
        // Write protected data.
    } else {
        // Still holding initial read stamp: must NOT update!
    }
} finally {
    if (writeMode) {
        lock.unlockWrite(stamp);
    } else {
        lock.unlockRead(stamp);
    }
}
~~~

This is an **illustrative snippet inside a method**, requiring a declared `lock`. Conversion can fail if another reader exists. The caller retains the old stamp on the failure path; on the success path, it must use the **new stamp and new mode**.

### 12.4. If releasing then re-acquiring, you must re-check

When needing write after read and conversion fails:

1. Unlock the read stamp in the right mode.
2. Acquire the write lock (or try with timeout).
3. **Re-read state under the write lock**.
4. Perform the update only if the condition still holds.

Never carry a condition checked under the old read lock across an unlocked gap assuming state remained identical.

### 12.5. No fixed fairness guarantee

`StampedLock` makes no promise to always favor readers or writers, and `try` methods are best-effort. Never rely on queue order or a long-waiting thread being served next. When business rules truly demand fairness, consider primitives with explicit policies and measure the tradeoff.

## 13. Timeouts and interrupts: the complexity design must pay

`StampedLock` provides:

~~~java
long read = lock.tryReadLock(100, TimeUnit.MILLISECONDS);
long write = lock.tryWriteLock(100, TimeUnit.MILLISECONDS);
~~~

This is an **illustrative snippet**, requiring `import TimeUnit` and handling checked `InterruptedException` on the enclosing method. Timed `try` has two distinct failure outcomes:

- Returns `0L` if the lock was not acquired before the deadline.
- Throws `InterruptedException` if the thread was asked to interrupt before acquiring.

When acquisition succeeds, **unlock in `finally`**. `readLockInterruptibly()`/`writeLockInterruptibly()` also support interruption without a timeout. Standard `readLock()`/`writeLock()` do not declare checked `InterruptedException`.

### 13.1. Beware of SLAs

A 100 ms timeout bounds only **lock acquisition wait time**. Once the write lock is acquired, work inside the critical section can take much longer. If an API has an overall deadline, allocate remaining time budgets and handle business cancellation rather than expecting lock timeouts to solve everything.

### 13.2. Beware of interrupts

When catching `InterruptedException` without propagating to the caller, typically restore the flag via `Thread.currentThread().interrupt()` and exit. Never swallow and keep retrying forever; that breaks shutdown/cancellation.

### 13.3. Choosing primitives by desired API

If code needs `Condition`, reentrancy, per-thread lock ownership, or standard `Lock` abstractions, `StampedLock` can make the API more complex than `ReentrantLock` even in read-heavy code. Evaluate interface and lifecycle ergonomics, not just throughput.

## 14. What system metrics should be measured before and after changing locks?

Valid optimization requires telemetry tied directly to the contention point.

### 14.1. Metrics for the read path

1. **Read/write ratio** on the specific object/lock.
2. **Read latency distribution:** median, p95, p99, and tail under load.
3. **Read lock wait time** when using real read locks.
4. **Optimistic attempt count**.
5. **Validation success/failure count** and fallback rate.
6. **Fallback read-lock wait time**.
7. **Read critical-section duration**, especially when calling complex methods.

Never log every optimistic failure in a hot request path; telemetry itself has overhead and alters contention profiles.

### 14.2. Metrics for the write path

1. Writes per second.
2. Wait time and hold time for the write lock.
3. Duration of processing under the write lock.
4. Write timeouts and interruptions.
5. Starvation / extended wait episodes.
6. Writer tail latency under continuous readers.

An optimization boosting reader throughput while pushing writer p99 past SLA can be a bad trade.

### 14.3. Counting validation failures can affect performance

Adding `AtomicLong.incrementAndGet()` to **every optimistic read** can create a new hot counter. Measure both instrumented and uninstrumented builds, or use sampling/thread-local metric accumulators; do not accidentally introduce contention via instrumentation.

### 14.4. Do not measure performance with stdout inside loops

`System.out.println` performs synchronized I/O and can mask all lock differences. Likewise, allocating objects, sleeping, or invoking GC on each iteration stops the benchmark from measuring the lock.

### 14.5. JMH instead of a simple `System.nanoTime` loop

For Java microbenchmarks, use JMH with warm-up, forks, state objects, and concurrency workloads mimicking production. Test multiple reader/writer ratios such as read-only, 95:5, 80:20, 50:50, and write-heavy, without **interpreting those ratios as official `StampedLock` thresholds**.

Benchmarks should keep:

- Identical data and invariants.
- Identical contention levels.
- Identical writer/reader counts.
- Identical real operation types.
- No heavy random generation or I/O skewing results.
- Measurements for throughput **and** tail latency, allocations, GC, CPU.
- Simple baselines (`synchronized`, `ReentrantReadWriteLock`, immutable snapshots).
- Correctness stress tests kept separate from benchmarks.

## 15. Decision scale by "benefit vs. verification difficulty"

| Criterion | Low/easy | Medium | High/hard |
| --- | --- | --- | --- |
| Number of fields in snapshot | 1 primitive | 2–5 primitives | Mutable graphs/collections |
| Read duration | A few field loads | Short computation | Long loops, object method calls |
| Write frequency | Rare | Moderate | Dense, prolonged |
| Fallback rate | Rare | Occasional | Continuous |
| Invariant verification | Easily stated in a few checks | Needs thorough tests | Hard to prove across all interleavings |
| Feasibility of immutable snapshot | Very easy | Needs refactoring | Copying is expensive or hard |
| Reentrancy / `Condition` | Not needed | Needed by some helpers | Mandatory |
| Fairness / writer SLA | Relaxed | Moderate deadlines | Strict policy |

**Interpretation:** `StampedLock` optimistic reads make the most sense when **reads are ultra-short**, representations are simple, and a high validation success rate is measured. As verification difficulty rises, optimization gains must be large enough to justify code complexity; otherwise choose a read lock or immutable snapshot.

### 15.1. Seven-step decision process

1. List the invariants: which fields must remain mutually consistent?
2. Implement a simple, correct baseline with unit tests.
3. Measure real throughput/latency to confirm significant contention exists.
4. Measure read/write ratio and **hold times** of read/write locks.
5. Determine whether an optimistic segment can read only primitives with zero side effects and then validate.
6. Add a proper fallback and test under writer interference.
7. Run comparative benchmarks; keep `StampedLock` only if measured gains justify maintenance cost.

### 15.2. Do not choose based on API "newness"

`synchronized` is not "obsolete" just because it predates Java 8. Nor is `ReentrantReadWriteLock` legacy because `StampedLock` came later. All three remain current; the quality of your choice lies in semantics and workload fit.

## 16. Complete Java 8 program: four ways to guard the same invariant

The program below demonstrates **the same correctness requirement**: four parallel writers each increment two fields `left`/`right` keeping `left == right`, while two readers continuously take snapshots to verify the invariant.

Four implementations:

1. `MonitorStore` using `synchronized`.
2. `ReadWriteStore` using `ReentrantReadWriteLock`.
3. `StampedStore` using optimistic read, `validate`, and read-lock fallback.
4. `ImmutableStore` using immutable `AtomicReference<Snapshot>`.

**This is a correctness check, not a speed benchmark.** They carry different resource tradeoffs, yet the program intentionally prints only deterministic invariants rather than comparing thread ordering or throughput.

Save the complete code as **ReadWriteChoiceDemo.java**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.locks.ReentrantReadWriteLock;
import java.util.concurrent.locks.StampedLock;

public final class ReadWriteChoiceDemo {
    static final class Snapshot {
        final long left;
        final long right;
        Snapshot(long left, long right) {
            this.left = left;
            this.right = right;
        }
        boolean valid() {
            return left == right;
        }
    }

    interface Store {
        void addBoth();
        Snapshot snapshot();
    }

    static final class MonitorStore implements Store {
        private long left, right;
        public synchronized void addBoth() {
            left++;
            right++;
        }
        public synchronized Snapshot snapshot() {
            return new Snapshot(left, right);
        }
    }

    static final class ReadWriteStore implements Store {
        private final ReentrantReadWriteLock lock =
                new ReentrantReadWriteLock();
        private long left, right;
        public void addBoth() {
            lock.writeLock().lock();
            try {
                left++;
                right++;
            } finally {
                lock.writeLock().unlock();
            }
        }
        public Snapshot snapshot() {
            lock.readLock().lock();
            try {
                return new Snapshot(left, right);
            } finally {
                lock.readLock().unlock();
            }
        }
    }

    static final class StampedStore implements Store {
        private final StampedLock lock = new StampedLock();
        private long left, right;
        private final AtomicInteger fallbacks = new AtomicInteger();

        public void addBoth() {
            long stamp = lock.writeLock();
            try {
                left++;
                right++;
            } finally {
                lock.unlockWrite(stamp);
            }
        }

        public Snapshot snapshot() {
            long stamp = lock.tryOptimisticRead();
            long x = left;
            long y = right;
            if (stamp == 0L || !lock.validate(stamp)) {
                fallbacks.incrementAndGet();
                stamp = lock.readLock();
                try {
                    x = left;
                    y = right;
                } finally {
                    lock.unlockRead(stamp);
                }
            }
            return new Snapshot(x, y);
        }

        boolean invalidatesOldStamp() {
            long stamp = lock.tryOptimisticRead();
            if (stamp == 0L) {
                throw new IllegalStateException("no optimistic stamp");
            }
            addBoth();
            return !lock.validate(stamp);
        }

        boolean upgradeBlockedBySecondReader() {
            long first = lock.readLock();
            long second = lock.readLock();
            try {
                return lock.tryConvertToWriteLock(first) == 0L;
            } finally {
                lock.unlockRead(second);
                lock.unlockRead(first);
            }
        }

        boolean upgradeSoleReader() {
            long stamp = lock.readLock();
            long converted = 0L;
            try {
                converted = lock.tryConvertToWriteLock(stamp);
                return converted != 0L;
            } finally {
                if (converted == 0L) {
                    lock.unlockRead(stamp);
                } else {
                    lock.unlockWrite(converted);
                }
            }
        }
    }

    static final class ImmutableStore implements Store {
        private final AtomicReference<Snapshot> value =
                new AtomicReference<>(new Snapshot(0, 0));

        public void addBoth() {
            value.updateAndGet(old ->
                    new Snapshot(old.left + 1, old.right + 1));
        }
        public Snapshot snapshot() {
            return value.get();
        }
    }

    private static void await(CountDownLatch latch) {
        try {
            latch.await();
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(error);
        }
    }

    private static void verify(String label, Store store)
            throws Exception {
        final int writers = 4;
        final int readers = 2;
        final int loops = 1000;
        CountDownLatch ready = new CountDownLatch(writers + readers);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger invalidSnapshots = new AtomicInteger();
        ExecutorService pool =
                Executors.newFixedThreadPool(writers + readers);
        List<Future<?>> tasks = new ArrayList<>();
        try {
            for (int i = 0; i < writers; i++) {
                tasks.add(pool.submit(() -> {
                    ready.countDown();
                    await(start);
                    for (int j = 0; j < loops; j++) {
                        store.addBoth();
                    }
                }));
            }
            for (int i = 0; i < readers; i++) {
                tasks.add(pool.submit(() -> {
                    ready.countDown();
                    await(start);
                    for (int j = 0; j < loops; j++) {
                        if (!store.snapshot().valid()) {
                            invalidSnapshots.incrementAndGet();
                        }
                    }
                }));
            }
            await(ready);
            start.countDown();
            for (Future<?> task : tasks) {
                task.get();
            }
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
        Snapshot end = store.snapshot();
        System.out.println(label + " count = " + end.left);
        System.out.println(label + " invariant = "
                + (end.valid() && invalidSnapshots.get() == 0));
    }

    public static void main(String[] args) throws Exception {
        verify("monitor", new MonitorStore());
        verify("readWrite", new ReadWriteStore());
        verify("stamped", new StampedStore());
        verify("immutable", new ImmutableStore());

        StampedStore example = new StampedStore();
        System.out.println("old optimistic stamp invalidated = "
                + example.invalidatesOldStamp());
        System.out.println("upgrade with two readers blocked = "
                + example.upgradeBlockedBySecondReader());
        System.out.println("upgrade with sole reader works = "
                + example.upgradeSoleReader());
    }
}
~~~

Compile and run on a JDK supporting target Java 8:

~~~bash
javac --release 8 ReadWriteChoiceDemo.java
java ReadWriteChoiceDemo
~~~

**Compiled and verified stdout:**

~~~text
monitor count = 4000
monitor invariant = true
readWrite count = 4000
readWrite invariant = true
stamped count = 4000
stamped invariant = true
immutable count = 4000
immutable invariant = true
old optimistic stamp invalidated = true
upgrade with two readers blocked = true
upgrade with sole reader works = true
~~~

### 16.1. Why are all four counts 4,000?

Each implementation has 4 writers, each calling `addBoth()` 1,000 times. Total updates equal `4 × 1,000 = 4,000`.

- With `synchronized`, updates execute under the same monitor.
- With `ReentrantReadWriteLock`, updates use the write lock.
- With `StampedLock`, updates use write stamps.
- With `AtomicReference`, each update constructs a new `Snapshot` and applies an atomic update; the callback is a pure function, so CAS retries cause no wrong side effects.

`main` prints the final count only **after all `Future.get()` calls complete**; it makes no assumptions on writer completion order.

### 16.2. Why are all invariants true?

Readers verify `left == right` on every returned `Snapshot`. With 2 readers reading 1,000 times each, if any snapshot violated the invariant, `invalidSnapshots` would increment and the invariant line would print `false`.

All four implementations use proper synchronization so they **never return an inconsistent pair**. In `StampedStore`, optimistic fields may be read between two writes, yet are **used** only when `validate` succeeds; otherwise they are re-read under the read lock. In `ImmutableStore`, `Snapshot` is never mutated after publication.

### 16.3. Why not print the fallback count?

`fallbacks` counts how often optimistic reads fell back to the read lock. That count depends on scheduling and overlap, so it varies across runs. To keep stdout deterministic, the program **does not** print the fallback count; in production, it is a useful metric for deciding whether optimistic reads pay off.

### 16.4. Stale optimistic stamp invalidation

`invalidatesOldStamp()` acquires a stamp while no writer is active, then calls `addBoth()` (acquiring and releasing the write lock), and finally checks the old stamp. `validate(stamp)` returns `false`, confirming the pre-write optimistic observation is no longer valid.

### 16.5. Upgrading when two read stamps coexist

`upgradeBlockedBySecondReader()` holds two read stamps so `tryConvertToWriteLock(first)` cannot obtain exclusive mode and returns zero. Both read stamps are released in `finally`.

In `upgradeSoleReader()`, only one read stamp is held; conversion succeeds and returns a new write stamp. The code releases the matching post-conversion mode. Both probes run on the same thread with fixed data to illustrate mode protocols, **not as benchmarks**.

### 16.6. Deeper testing

The program demonstrates deterministic correctness; finite stress tests do not prove every JVM/schedule is bug-free. For production, include:

- Deterministic unit tests for every mode and fallback path.
- High-iteration stress tests varying reader/writer counts.
- Race tests with latches forcing writers right between copy and `validate`.
- Timeout/interrupt and lifecycle shutdown tests.
- Independent JMH benchmarks if performance comparison is the goal.

## 17. Mandatory testing before shipping optimistic reads to production

### 17.1. Data invariants

State invariants explicitly, such as `left == right`, constant sum of two fields, or `start <= end`. Without clear invariants, it is hard to know whether a snapshot is valid or whether tests catch bugs.

### 17.2. Testing write insertion between stamp and `validate`

Design a coordinated test checkpoint: reader acquires optimistic stamp and copies fields; writer acquires write lock, updates, and unlocks; reader calls `validate`. You must observe `validate == false` and fallback execution.

**Never** use `Thread.sleep(50)` to "ensure" the writer intervened; `sleep` establishes neither happens-before nor guaranteed ordering.

### 17.3. Testing writes occurring after `validate`

Once a reader has returned a valid immutable snapshot, writers may update state. The snapshot already returned to the reader **remains immutable**; it is not required to hold future updates.

### 17.4. Testing fallback correctness under contention

Verify that every fallback path:

- Acquires a valid read stamp.
- Re-reads **all** fields requiring consistency.
- Unlocks in `finally` even on exceptions.
- Never uses stale optimistically read fields.
- Never passes an optimistic stamp to unlock read mode.

### 17.5. Testing whether read-only methods have side effects

Audit what optimistic code actually invokes. A getter in an object graph may inadvertently read mutable data, iterate collections, or update a cache. If it has side effects or cannot tolerate racy state, it must not run in an optimistic segment.

### 17.6. Testing non-reentrant paths

Inspect the call graph for wrappers/helpers attempting to re-acquire `StampedLock` on the same thread. Never write an infinitely hanging deadlock test on the main test runner; use a separate thread with timeouts and reliable cleanup if reproducing errors.

### 17.7. Testing against off-protocol writers

If a writer modifies fields outside the write lock, invariants can break even when reader validation succeeds. Code reviews and tests must verify **all writers follow the protocol**, not just the happy path.

## 18. Common mistakes when choosing by read/write ratio

### Mistake 1 — "95% reads" means `StampedLock` is always fastest

False. Read/write duration, contention, fallbacks, and memory also matter. **Fix:** measure the workload on the exact object and compare baselines.

### Mistake 2 — Using optimistic reads on a mutable list then validating at the end

List methods can throw exceptions or read broken structure before `validate`. **Fix:** read lock or immutable snapshot.

### Mistake 3 — Validating before copying fields

A writer can intervene after `validate` and before the reader loads fields. **Fix:** copy into locals first, `validate` second, then use.

### Mistake 4 — Using unconfirmed optimistic values to write to a DB

Wrong side-effect boundary; a failed `validate` cannot roll back external writes. **Fix:** separate copy/validate from side effects and use appropriate transactions/idempotency.

### Mistake 5 — Ignoring zero stamps

`tryOptimisticRead()` can return zero when a writer holds the lock. **Fix:** check for zero or `validate` false and take the fallback.

### Mistake 6 — Not re-reading all fields when validation fails

Mixing pre-writer and post-writer fields can fabricate nonexistent states. **Fix:** re-copy **all** required data under the read lock.

### Mistake 7 — Assuming the reader already holds a read lock after `tryOptimisticRead`

Optimistic mode holds no read lock. **Fix:** read only race-tolerant primitives, validate, or fall back.

### Mistake 8 — Thinking a true `validate` makes mutable objects immutable

No; writers can still modify them afterward. **Fix:** return an immutable `Snapshot`, never leaving callers with unprotected mutable references.

### Mistake 9 — Omitting `finally` for unlock

Exceptions or early returns leave locks held. **Fix:** successful acquire → `try/finally` → unlock in the right mode.

### Mistake 10 — Calling `unlockRead` with an optimistic stamp

An optimistic stamp does not represent a read lock. **Fix:** use it for `validate`, not unlocking.

### Mistake 11 — Forgetting to update the stamp after successful conversion

`tryConvertToWriteLock` can return a new stamp. **Fix:** save the new stamp and unlock in the new mode.

### Mistake 12 — Holding a read stamp and calling standard `writeLock`

`StampedLock` is non-reentrant; risks self-deadlock. **Fix:** conversion or release/reacquire with recheck.

### Mistake 13 — Saving a stamp long-term to "optimize" multiple requests

Stamps are bounded capabilities/versions, not long-lived stable IDs. **Fix:** obtain stamps within operation scope and validate/unlock promptly.

### Mistake 14 — Guarding fields only in readers while writers skip the lock

There is no unified synchronization protocol, even if `validate` falsely reports true. **Fix:** every writer updates under the write lock of the same instance.

### Mistake 15 — Reading multiple fields across two different locks thinking you get a joint snapshot

Even if each lock individually is safe, the two reads belong to two different instants. **Fix:** one unified state snapshot/transaction.

### Mistake 16 — Replacing `ReentrantLock` with `StampedLock` when `Condition` is needed

`StampedLock` lacks the same reentrancy/`Condition` model. **Fix:** choose primitives based on required operations.

### Mistake 17 — Believing `StampedLock` prioritizes writers

There is no stable fairness or reader/writer preference guarantee. **Fix:** measure starvation and choose another policy if needed.

### Mistake 18 — Spinning infinitely on optimistic retries

Continuous writers can force `validate` to fail repeatedly. **Fix:** bounded retries or direct read-lock fallback.

### Mistake 19 — Thinking timed `try` locks bound the entire critical section

Timeout only bounds waiting to acquire. **Fix:** manage business deadlines separately.

### Mistake 20 — Swallowing `InterruptedException` during shutdown

Threads can keep running despite cancellation requests. **Fix:** propagate or restore the interrupt flag and exit.

### Mistake 21 — Assuming immutable snapshots are zero-cost

Writers allocate new objects and may incur CAS retries/GC. **Fix:** benchmark update allocations and write throughput.

### Mistake 22 — Side effects inside `AtomicReference.updateAndGet`

The function can run multiple times on CAS failure. **Fix:** keep the function pure and perform I/O outside.

### Mistake 23 — Measuring throughput while ignoring writer tail latency

Faster readers do not prevent writer starvation. **Fix:** measure p95/p99 writer latency, timeouts, and throughput together.

### Mistake 24 — Calling `System.out.println` inside a benchmark hot loop

Console I/O hides lock overhead. **Fix:** use JMH or a harness not dominated by I/O.

### Mistake 25 — Deciding from single-threaded benchmarks alone

The decisive differences lie in contention. **Fix:** test across varied reader/writer ratios and thread counts.

### Mistake 26 — Running business validation inside optimistic reads on mutating state

Business validation may traverse object graphs or trigger side effects. **Fix:** run only on confirmed snapshot data.

### Mistake 27 — Returning a mutable reference after releasing a read lock

The caller thinks it has a snapshot while writers keep mutating that object. **Fix:** copy immutable data prior to unlocking.

### Mistake 28 — Using `isWriteLocked`/`isReadLocked` instead of acquiring

Status checks are mere observations that can change immediately. **Fix:** use real acquisition/validation rather than `if(!lock.isWriteLocked())` followed by unprotected reads.

## 19. Decision and implementation checklist

Before introducing `StampedLock` optimistic reads into a system, answer:

1. Is there a specific **invariant** to protect?
2. Does state consist mainly of a few primitive fields or a mutable graph?
3. Do all writers update under the same `StampedLock.writeLock()`?
4. Can reads quickly copy every needed field into locals?
5. Are there any method calls or side effects inside the optimistic section?
6. Is `validate` called **after** copying and **before** using?
7. When the stamp is zero or invalid, is there a read-lock fallback?
8. Does the fallback re-copy all fields?
9. Are only immutable snapshots returned outside the critical section?
10. Does the code have recursive/nested locking?
11. Are `Condition` or reentrancy required?
12. Are strict fairness or writer latency SLAs required?
13. Was the read/write ratio measured on that exact lock or only app-wide?
14. What are actual read/write lock hold times?
15. What is the optimistic validation failure rate?
16. What fraction of total read cost comes from fallbacks?
17. Are timeouts/interruptible acquisitions or overall request deadlines needed?
18. Are there unit/stress tests forcing writers between copy and `validate`?
19. Have off-protocol mutable mutations been audited to spot gaps?
20. Was it benchmarked against simpler baselines?
21. Were tail latency, allocation, and GC measured?
22. Is there a rollback/idempotency policy for external side effects?
23. Could an immutable snapshot replace it for easier verification?
24. Do measured gains justify maintenance/review complexity?

### 19.1. Table of invariants to test

| Test | Valid outcome |
| --- | --- |
| Single writer updates both fields under write lock | Reader snapshot valid |
| Multiple concurrent writers update | Final total exact after barrier |
| Multiple readers on `StampedLock` | Returned snapshots never violate invariant |
| Writer intervenes after optimistic stamp | `validate` false |
| Optimistic validation false | Fallback re-reads under read lock |
| Writer updates after snapshot was returned | Old snapshot unchanged |
| With 2 read stamps held | `tryConvertToWriteLock` can return 0 |
| With 1 read stamp and no contention | Upgrade can succeed |
| Stale or wrong-mode stamp | Rejected on unlock |
| Timed `try` fails to acquire | Returns 0, no unlock |
| Timed `try` interrupted | `InterruptedException` per contract |
| Multiple snapshots in `AtomicReference` | No partially mutated values |
| CAS retry | Update function has no side effects |
| Writer bypassing lock protocol | Tests/reviews catch violation |
| High speed when read-only | Do not extrapolate to write-heavy workloads |
| Benchmark | Does not alter consistency contract |

## 20. Self-check questions and answers

**Question 1.** Is "95% reads" enough to pick `StampedLock`?

**Answer:** No. You also need critical-section duration, contention, validation/fallback costs, data complexity, writer latency, and benchmark measurements.

**Question 2.** Does an optimistic read hold a real read lock?

**Answer:** No. `tryOptimisticRead` only returns a stamp to validate; writers can intervene.

**Question 3.** Why must `validate` happen after reading fields?

**Answer:** Because writers can update between field reads; `validate` confirms no write-lock acquisition invalidated the stamp during the read window.

**Question 4.** If `validate` is false, can you keep old field A and only re-read B under the lock?

**Answer:** No. Discard untrusted optimistic data and re-read **all fields belonging to the same snapshot** under the read lock.

**Question 5.** Is optimistic read safe for traversing a mutable `ArrayList` modified concurrently by writers?

**Answer:** Not by default. List methods can hit racy state before validation; use a read lock or immutable snapshot unless proven safe.

**Question 6.** If `validate` is true, is the object immutable forever?

**Answer:** No. It gives a valid snapshot for the observation window, yet writers can still update afterward. Return immutable results.

**Question 7.** In write-heavy workloads, is `StampedLock` optimistic guaranteed to beat a read lock?

**Answer:** No. Frequent validation failures make copying plus fallback more expensive.

**Question 8.** Is `StampedLock` reentrant?

**Answer:** No. Never hold a read/write stamp and re-acquire the lock via an unsafe protocol.

**Question 9.** Why must the stamp be updated after a successful conversion?

**Answer:** Because the new mode has a corresponding new stamp; unlock in the active mode to avoid errors.

**Question 10.** When is `ReentrantReadWriteLock` a better fit?

**Answer:** When clear read/write locking, reentrancy, and the `Lock` API are needed, while optimistic segments offer insufficient benefit or are hard to verify.

**Question 11.** When might `synchronized` be better?

**Answer:** For small state, low contention, short critical sections, and prioritizing simple, reviewable code.

**Question 12.** How does `AtomicReference<ImmutableSnapshot>` help readers?

**Answer:** Readers fetch a single atomic reference to an immutable snapshot without copying two mutable fields and validating; in return, writers pay object allocation and CAS costs.

**Question 13.** Why must the `AtomicReference.updateAndGet` callback be pure?

**Answer:** The callback can re-execute on CAS contention; side effects inside it are not guaranteed to run once.

**Question 14.** Does `StampedLock` strictly prioritize writers?

**Answer:** No. Its scheduling policy guarantees no specific reader/writer preference or fairness.

**Question 15.** Does timed `tryWriteLock(100,MILLISECONDS)` guarantee the update finishes within 100ms?

**Answer:** No. The timeout bounds waiting to acquire the lock, not work inside the critical section.

**Question 16.** Can a valid optimistic snapshot be used directly to decide state updates without a write lock?

**Answer:** No, if business logic requires atomic check-and-update. You need a write lock, CAS, or transaction and condition re-checking.

**Question 17.** Why not use `isWriteLocked() == false` as permission to read safely?

**Answer:** State can change immediately after checking. Use real read-lock acquisition or optimistic stamp + validation.

**Question 18.** Should fixed fallback counts be printed in deterministic concurrency test stdout?

**Answer:** No, unless the test controls scheduling. Fallbacks can be tracked as metrics or tested separately, without asserting a schedule-dependent number.

**Question 19.** Can performance gains make up for a hard-to-prove optimistic implementation?

**Answer:** Only once the implementation **is already correct**, reliably tested, shows clear measured gains, and its complexity is managed. Never trade correctness for throughput.

**Question 20.** Does a write under `StampedLock.writeLock()` invalidate an older optimistic stamp?

**Answer:** Yes, if the old stamp was valid prior to the writer acquiring the write lock; subsequent `validate` on the old stamp returns `false`.

## 21. Summary

- **Do not choose `StampedLock` based solely on read/write ratios.** Account for lock hold duration, overlap, validation failures, fallback costs, writer latency, and data representation.
- **Optimistic mode is only a weak observation**, not a read lock. Copy data **into locals**, check `stamp != 0L` and **`validate` after reading**; if invalid, re-read everything under a read lock.
- **Mutable object graphs are harder to verify with optimistic reads than primitive fields.** Exceptions or side effects can occur before `validate`.
- **`StampedLock` is non-reentrant and promises no fairness**, requiring developers to manage stamps, modes, conversions, and unlocks properly.
- **`ReentrantReadWriteLock`** is worth considering for pure read/write locking; **`synchronized`/`ReentrantLock`** are often simpler under low concurrency or when other semantics are needed.
- **`AtomicReference<ImmutableSnapshot>`** helps when readers need immutable snapshots and writers accept allocation/CAS costs.
- **Optimization targets must be measured**, yet performance only matters once correctness and invariants are proven and tested.
- **The runnable Java 8 demo** executed and verified all four implementations preserving invariants concurrently, as well as mode conversion and optimistic stamp behavior.
- The APIs covered remain current in modern Java, aligning with the guideline to present only still-applicable knowledge.

### Official documentation

- [Oracle Java SE 8 — StampedLock](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/StampedLock.html)
- [Oracle Java SE 26 — StampedLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/StampedLock.html)
- [Oracle Java SE 8 — ReentrantReadWriteLock](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/ReentrantReadWriteLock.html)
- [Oracle Java SE 8 — ReentrantLock](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/ReentrantLock.html)
- [Oracle Java SE 8 — AtomicReference](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/atomic/AtomicReference.html)
- [Oracle Java SE 8 — CountDownLatch](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CountDownLatch.html)
- [Oracle Java SE 8 — Future](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/Future.html)
- [Oracle Java SE 8 — Java Memory Model / JLS Chapter 17](https://docs.oracle.com/javase/specs/jls/se8/html/jls-17.html)
