# StampedLock: `readLock`, `writeLock`, and Safe Unlocking in `finally`

## 1. Objective and problem statement

When multiple Java threads access a group of interrelated data fields, developers need to control **when concurrent reads are allowed** and **when writes must be exclusive**. For example, an object stores two fields `left` and `right` that must always be updated together. If a thread reads `left` before a writer modifies it and reads `right` after the writer modifies it, it may obtain an inconsistent pair.

`java.util.concurrent.locks.StampedLock` is a synchronization tool in Java, introduced in **Java 8** and still supported in modern Java. Focusing strictly on the topic of this lesson, two primary lock modes must be understood:

- **`readLock()`**: holds a **non-exclusive** lock; multiple readers can simultaneously hold the read lock as long as no writer holds the write lock.
- **`writeLock()`**: holds an **exclusive** lock; while a writer holds the write lock, no other read or write locks can be granted concurrently.
- Every successful lock acquisition returns a **`long stamp`**; the matching stamp and the proper method **`unlockRead(stamp)`** or **`unlockWrite(stamp)`** must be used to release the lock.
- The unlock operation must be placed inside **`finally`**, guaranteeing it is invoked whether the `try` body completes normally or throws an exception.

A critical bug does not lie in `StampedLock` syntax but in **lock lifecycle management**: if you forget to unlock along a failing execution path, other threads may keep waiting indefinitely. Conversely, unlocking with the wrong stamp, wrong mode, or twice can throw `IllegalMonitorStateException`.

**Lesson scope:** "`readLock`, `writeLock`, and unlocking in `finally`" under the "`StampedLock`" module. Methods such as `tryReadLock`, `tryWriteLock`, `readLockInterruptibly`, `writeLockInterruptibly`, `tryConvertToWriteLock`, and `tryOptimisticRead` are included only where they help prevent misunderstandings about acquiring or holding locks. This is not a lesson on internal lock structure implementation or deprecated approaches.

### Learning outcomes

After reading, you will be able to:

1. Explain the difference between **shared read** and **exclusive write**.
2. Write the correct pattern `long stamp = lock.readLock(); try {...} finally { lock.unlockRead(stamp); }`.
3. Write the corresponding correct pattern for `writeLock`.
4. Understand why **the lock must be acquired before `try`** and then released in `finally`.
5. Know that `tryReadLock`/`tryWriteLock` return **`0L`** when acquisition fails and that stamp 0 must never be unlocked.
6. Distinguish locked reads from optimistic reads; an optimistic stamp **must not be unlocked like a read lock**.
7. Avoid deadlocks caused by `StampedLock` being **non-reentrant**.
8. Ensure exceptions inside a critical section do not leak the lock.
9. Understand when to use `unlockRead`, `unlockWrite`, or `unlock` after conversion.
10. Write controlled tests with `CountDownLatch` and two readers genuinely running concurrently, without relying on `Thread.sleep`.
11. Weigh fairness, interruption, lock-hold duration, performance, and alternatives.
12. Verify behavior using a Java 17+ program with deterministic stdout.

## 2. Thinking in "stamps": a lock is not a boolean

Unlike `synchronized` (where the JVM manages monitor exit automatically) or `ReentrantLock.lock()/unlock()` (which takes no token), `StampedLock` uses a **`long` integer token** called a **stamp**. A stamp represents the state/version and granted lock mode.

```java
StampedLock lock = new StampedLock();

long readStamp = lock.readLock();
// readStamp is the token for a successful read lock hold.
lock.unlockRead(readStamp);
```

Inside `StampedLock` is a version/mode state; the operation's token must match the lock state to release it. **A stamp is not a request sequence number and not a security password**. Never manually alter it with addition, XOR, or hashing, never serialize and send it over a network, and never treat it as a permanently valid identifier.

Two steps must stay paired in the lifecycle:

```text
acquire  ->  save stamp  ->  work inside critical section
                               |
                               v
                     finally: unlock with exact stamp/mode
```

If you acquired a read lock, call `unlockRead(stamp)`; if you acquired a write lock, call `unlockWrite(stamp)`. The general `unlock(stamp)` method can release **any valid lock stamp** according to its mode, which is useful after a conversion where the final mode may vary.

### 2.1. `StampedLock` has three modes, but not every stamp needs unlocking

| Mode | Acquisition method | Result | How to end |
| --- | --- | --- | --- |
| Read lock | `readLock()` / `tryReadLock()` | Read stamp on success | `unlockRead(readStamp)` |
| Write lock | `writeLock()` / `tryWriteLock()` | Write stamp on success | `unlockWrite(writeStamp)` |
| Optimistic read | `tryOptimisticRead()` | Observation stamp if no writer at the time of attempt, or 0 | **Do not unlock**; use `validate(stamp)` |

**Do not treat `tryOptimisticRead` as "a lighter form of `readLock` that can be unlocked"**. It does not actually hold a read lock. Calling `unlockRead(optimisticStamp)` uses the wrong mode and can throw `IllegalMonitorStateException`.

### 2.2. Why must the exact token be preserved?

`unlockRead` and `unlockWrite` verify the stamp against the current state and mode. If the stamp does not match, they throw `IllegalMonitorStateException`.

Example:

```java
long stamp = lock.readLock();
lock.unlockRead(stamp);

// Wrong: the same stamp has already been released.
lock.unlockRead(stamp);  // IllegalMonitorStateException.
```

This snippet **intentionally demonstrates an error**; do not copy it into production code. When using mode conversion via `tryConvertToWriteLock`, the stamp can change, so you must update the stamp variable and the corresponding unlock logic.

## 3. `readLock()`: multiple readers, no exclusive writer

Contract:

```java
public long readLock()
```

It acquires the lock in **non-exclusive read mode**, potentially **blocking** if it cannot be acquired immediately. On success, it returns a read stamp for `unlockRead(long)`.

Suppose three threads:

```text
Time --->
Reader A  [=== read lock ===]------------------->
Reader B      [==== read lock ====]------------->
Writer C          (waiting)    [write lock]---->
```

Readers A and B can hold the read lock concurrently; the writer requires exclusive eligibility before being granted the write lock.

### 3.1. Correct pattern for a read operation

```java
private final StampedLock lock = new StampedLock();
private int left;
private int right;

Snapshot snapshot() {
    long stamp = lock.readLock();
    try {
        return new Snapshot(left, right);
    } finally {
        lock.unlockRead(stamp);
    }
}
```

This is a **snippet inside a class**, assuming `record Snapshot(int left, int right) {}` is defined; a complete program with all declarations is in Section 16.

Strengths of this pattern:

- Reading `left` and `right` takes place inside **one critical section**.
- When all writers also use the matching write lock, readers never observe a state where a writer is partway through modifying both fields.
- `finally` runs **even when `return` occurs inside `try`**; the lock is released before the method returns to the caller.
- If the read code throws an exception, `finally` still executes.
- Do not let callers hold a read stamp across multiple methods unless truly necessary; keeping the scope narrow reduces contention.

### 3.2. Why read locks must not be used for mutations

A read lock only ensures a reader is not interrupted by an exclusive writer following the `StampedLock` protocol. It **does not prevent other readers from running concurrently**. If you mutate data under a read lock, two "readers" acting as writers can collide.

Wrong:

```java
long stamp = lock.readLock();
try {
    balance++; // Misuse: mutating in read mode.
} finally {
    lock.unlockRead(stamp);
}
```

If shared updates occur, use a write lock (or an atomic mechanism suited to the data type). **Javadoc recommends that read operations under a read lock have no side effects**.

### 3.3. Reading one variable vs. reading a group of variables

For a single independent variable, `volatile` or `AtomicInteger` is sometimes sufficient for visibility/atomic updates, and `StampedLock` may be unnecessary overhead. However, for **multiple fields sharing an invariant**, a read lock lets you read the whole group inside a protected region.

For example, `left == right` must hold after every write. When writers increment both within the same write lock, a reader reading both under a read lock will not be interleaved by a writer following the same lock.

**Never lock only readers while letting writers update directly without locking.** Thread safety depends on **all relevant read/write paths following the same protocol**, not just a single method.

## 4. `writeLock()`: a single exclusive writer and data invariants

Contract:

```java
public long writeLock()
```

It acquires the lock in **exclusive** mode; it may **block** until available. A successful write stamp is passed to `unlockWrite(stamp)`.

Pattern:

```java
void addBoth(int delta) {
    long stamp = lock.writeLock();
    try {
        left += delta;
        right += delta;
    } finally {
        lock.unlockWrite(stamp);
    }
}
```

When all observing and updating methods use the same `StampedLock`:

- Two writers never update the pair of variables simultaneously.
- A reader holding a read lock never observes the pair half-modified by a writer.
- While a writer holds the write lock, new read locks are not granted until the writer releases.
- If the update code throws an exception, `finally` still releases the lock so other threads do not hang because of that error.

### 4.1. Proper unlocking does not mean rollback

`finally` guarantees **releasing the lock**, not automatically restoring data modified before an exception occurred.

Suppose:

```java
long stamp = lock.writeLock();
try {
    left += 1;
    riskyOperation();   // May throw an exception.
    right += 1;
} finally {
    lock.unlockWrite(stamp);
}
```

This is an **illustrative anti-pattern** if the invariant requires `left == right`. If `riskyOperation()` throws after `left` is incremented but before `right` is incremented, the data is left half-updated **even though the lock is properly released**.

When multiple fields must stay synchronized:

1. **Validate and prepare data before mutating state** whenever possible.
2. While holding the write lock, perform a short commit step in a safe order.
3. For complex transactional requirements, design appropriate rollback, immutable replacement, or transaction handling.
4. Do not assume locks provide transaction semantics; they only coordinate access.

### 4.2. Every protected variable must obey the same lock

If `addBoth` uses the write lock but another method writes `left` directly, readers can still observe inconsistent state. **Encapsulate state as `private`**, exposing only methods with clear critical sections.

Do not let callers obtain a reference to an internal mutable object and mutate it outside the lock. A `record Snapshot` containing primitive values is a good way to return a small independent snapshot.

## 5. `finally`: the number-one safety rule

This is the most important pattern of the lesson:

```java
long stamp = lock.writeLock();
try {
    // Critical section.
} finally {
    lock.unlockWrite(stamp);
}
```

And for reads:

```java
long stamp = lock.readLock();
try {
    // Only read protected data.
} finally {
    lock.unlockRead(stamp);
}
```

This structure has three vital properties:

1. **`lock.writeLock()` executes before `try`:** if the lock was not acquired, the program does not enter `finally` to unlock an invalid stamp.
2. **Once acquisition succeeds**, Java enters `try`. Normal exit, `return`, `break`, or an exception inside the body all lead to `finally`.
3. **`unlock*` executes exactly once in `finally`**, keeping the lock lifecycle easy to verify.

### 5.1. Do not unlock only at the end of a method where exit paths may change

Wrong:

```java
long stamp = lock.writeLock();
updateState();
lock.unlockWrite(stamp);
```

If `updateState` throws an exception, the unlock statement does not run. Other threads may wait for write/read forever, causing hard-to-diagnose service hangs.

Right:

```java
long stamp = lock.writeLock();
try {
    updateState();
} finally {
    lock.unlockWrite(stamp);
}
```

This is a snippet inside a method where `updateState` is already defined. `finally` also remains safe during future refactoring when adding early `return` statements or checks that throw exceptions.

### 5.2. `finally` does not "swallow" exceptions

When an exception arises inside `try` and `unlockWrite(stamp)` succeeds, the original exception continues propagating to the caller. `finally` is not `catch` and does not recover from errors on its own.

If unlock itself **throws an exception** (such as from an invalid stamp), the new exception can obscure the original failure. Therefore, keep the stamp accurate, avoiding double unlocks or overwriting the stamp variable erroneously.

A helpful test is to intentionally throw an exception inside a read/write critical section, catch it in the caller, and call `tryReadLock/tryWriteLock` to prove the lock was released.

### 5.3. Do not unlock before the protected work is actually finished

Wrong:

```java
long stamp = lock.readLock();
try {
    stateRef = sharedMutableObject;
} finally {
    lock.unlockRead(stamp);
}
// After unlocking, reading multiple mutable fields via stateRef may be inconsistent.
```

If the data is a group of protected mutable fields, read/copy the required values **inside the critical section**, or use a safe immutable snapshot. Never return an internal mutable reference assuming the caller remains protected after unlocking.

### 5.4. What if you still want to log in `finally`?

The unlock call should take priority without depending on logging logic or callbacks that might throw exceptions. Avoid:

```java
finally {
    logger.sendToNetwork(); // May fail or block for a long time.
    lock.unlockWrite(stamp);
}
```

If `sendToNetwork` fails, the lock is never released. Ensure unlock executes reliably and separate potentially failing operations from the lock-release step. Important logging/metrics need their own error-handling policy rather than sitting ahead of the unlock call.

## 6. Comparing `readLock` and `writeLock`

| Characteristic | `readLock()` | `writeLock()` |
| --- | --- | --- |
| Mode | Shared/read | Exclusive/write |
| Return type | `long` read stamp | `long` write stamp |
| If not immediately available | May wait | May wait |
| Can run concurrently with multiple readers? | Yes, when no writer | No, exclusive |
| Can run concurrently with a writer? | No | No |
| Primary operation | Reading protected state | Updating state/invariants |
| Unlocking | `unlockRead(stamp)` | `unlockWrite(stamp)` |
| Use in `finally`? | Yes, after successful acquisition | Yes, after successful acquisition |
| Fairness guarantee? | No | No |
| Reentrant lock? | No | No |
| Non-blocking variant | `tryReadLock()` | `tryWriteLock()` |
| Timed waiting variant | `tryReadLock(time,unit)` | `tryWriteLock(time,unit)` |
| Interrupt-responsive variant | `readLockInterruptibly()` | `writeLockInterruptibly()` |

**Do not infer** from holding a read stamp that only one reader holds the lock; a map or object can have many valid read stamps simultaneously. Conversely, a write stamp indicates the writer holds the state exclusively.

### 6.1. Why must a writer wait for all readers?

If readers are still reading multiple fields, a writer modifying part of the state right then would break observed invariants. Read/write locks coordinate to prevent this: a writer can only be granted access when it does not conflict with held read locks.

### 6.2. But "multiple readers" does not promise higher throughput in every situation

For ultra-short read critical sections, low contention, or high JVM overhead, `StampedLock` is not automatically faster than `synchronized`. Even in read-heavy workloads, effectiveness depends on lock hold duration, core count, cache coherence, and scheduling.

**Choose based on correctness requirements first**, then measure with controlled benchmarks such as JMH if performance decisions matter. Do not switch to `StampedLock` just because the name sounds "optimized".

## 7. `tryReadLock`/`tryWriteLock`: stamp 0 means acquisition failed

The methods:

```java
long readStamp = lock.tryReadLock();
long writeStamp = lock.tryWriteLock();
```

attempt to acquire the lock **immediately** and return `0L` if it cannot be acquired under the conditions at the time of the attempt. They are **not** guaranteed-success variants. `0L` can also be the result of `tryOptimisticRead()` when a writer is active.

### 7.1. Correct pattern when `tryReadLock` may fail

```java
long stamp = lock.tryReadLock();
if (stamp == 0L) {
    return Optional.empty(); // According to business policy.
}
try {
    return Optional.of(new Snapshot(left, right));
} finally {
    lock.unlockRead(stamp);
}
```

This is a snippet inside a method returning `Optional<Snapshot>`, with `Snapshot` already defined. Enter `try/finally` **only after confirming the stamp is nonzero**.

Wrong:

```java
long stamp = lock.tryReadLock();
try {
    return readSharedData();
} finally {
    lock.unlockRead(stamp);
}
```

If `tryReadLock()` returns 0, the code still reads unprotected state and calls `unlockRead(0)`, which can throw `IllegalMonitorStateException`. This is an anti-pattern.

### 7.2. Correct pattern when `tryWriteLock` may fail

```java
long stamp = lock.tryWriteLock();
if (stamp == 0L) {
    return false; // Could not acquire immediately.
}
try {
    updateSharedData();
    return true;
} finally {
    lock.unlockWrite(stamp);
}
```

Illustrative code inside a method returning `boolean`. Never perform mutations when `stamp == 0L` if the data requires a write lock.

### 7.3. 0 is not proof of waiting reader/writer counts

Javadoc clearly states that all `try` methods are **best effort**; a 0 result yields no definitive conclusion about the entire lock state or fairness. An identical immediate follow-up call might succeed.

Do not build algorithms inferring "0 means there is currently exactly one writer" or "0 means deadlock occurred". It only tells you **that attempt failed**.

## 8. Timed `tryLock` and interruptible acquisition

`readLock()` and `writeLock()` can block without returning until the lock is acquired. In systems with time limits or cancellation policies, you may need other variants.

### 8.1. Timed acquisition

```java
long stamp = lock.tryWriteLock(200, TimeUnit.MILLISECONDS);

if (stamp == 0L) {
    return false; // Timed out or unable to acquire lock.
}
try {
    update();
    return true;
} finally {
    lock.unlockWrite(stamp);
}
```

This snippet belongs to a method declaring `throws InterruptedException` (or handling interruption); `TimeUnit` is imported from `java.util.concurrent`. If the lock cannot be acquired within the specified time, the method returns **0**; if interrupted, it can throw `InterruptedException`.

A timed `tryReadLock(time,unit)` follows the exact same pattern of holding the stamp, checking for 0, and calling `unlockRead` in `finally`.

### 8.2. `readLockInterruptibly` and `writeLockInterruptibly`

```java
long stamp = lock.readLockInterruptibly();
try {
    return readState();
} finally {
    lock.unlockRead(stamp);
}
```

Or:

```java
long stamp = lock.writeLockInterruptibly();
try {
    mutateState();
} finally {
    lock.unlockWrite(stamp);
}
```

Both snippets belong in methods declaring `throws InterruptedException`. If acquisition **is interrupted before succeeding**, it throws `InterruptedException`; because the stamp assignment never completes, execution **does not enter `try/finally`** to unlock an unacquired lock.

If you catch `InterruptedException` at a higher layer, follow the application's cancellation policy; when not rethrowing, you typically need `Thread.currentThread().interrupt()` to restore the interrupt flag. Do not swallow the interrupt and retry infinitely.

### 8.3. Do not use `readLock`/`writeLock` as timed APIs

`readLock()` and `writeLock()` take no timeout and do not obey an external deadline on their own. If a thread must respond to cancellation/timeouts, use the timed/interruptible variants and design time limits for both lock waiting and the critical section.

**Note:** A timeout on **waiting to acquire the lock** does not bound the execution duration inside `try` once the lock has been granted. If you hold a write lock while making a slow HTTP or database call, timed acquisition does not solve excessive lock-hold durations.

## 9. `StampedLock` is non-reentrant: the nested-call trap

Per Javadoc, `StampedLock` is **not reentrant**. It does not support the model of "the same thread already holding the write lock calls `writeLock` again to increment a reentrant hold count" like `ReentrantLock`.

An example that can deadlock:

```java
void outerWrite() {
    long outer = lock.writeLock();
    try {
        innerWrite(); // If innerWrite() also calls writeLock()!
    } finally {
        lock.unlockWrite(outer);
    }
}
```

This is an anti-pattern if `innerWrite` also acquires the same `StampedLock`. The thread holding the write lock tries to wait for a second exclusive write lock that it has not yet released; there is no owner re-entry as in `ReentrantLock`.

### 9.1. When holding a read lock and needing to write

Also avoid:

```java
long readStamp = lock.readLock();
try {
    long writeStamp = lock.writeLock(); // Can block on itself forever.
    try {
        mutateState();
    } finally {
        lock.unlockWrite(writeStamp);
    }
} finally {
    lock.unlockRead(readStamp);
}
```

Because the read lock is still held, the write lock cannot be granted exclusively. **Never attempt to upgrade read → write by calling `writeLock` while still holding a read lock.**

Instead:

- Use `tryConvertToWriteLock(readStamp)` if appropriate; it succeeds only when mode-conversion conditions permit.
- Or **release the read lock**, acquire the write lock, and **re-check the business condition** after acquiring the write lock.
- Or design internal methods that accept or assume a held lock without re-acquiring, with clear contracts and without exposing stamps arbitrarily to callers.

### 9.2. Clearly separate "locked" and "unlocked" method layers

One way to prevent deadlock:

```java
public void update(int delta) {
    long stamp = lock.writeLock();
    try {
        updateUnderWriteLock(delta);
    } finally {
        lock.unlockWrite(stamp);
    }
}

private void updateUnderWriteLock(int delta) {
    left += delta;
    right += delta;
}
```

The private method `updateUnderWriteLock` **does not acquire the lock again**; the caller must ensure the write lock is already held. Name it clearly and keep code outside the class from calling it by mistake.

### 9.3. Not every repeated `readLock` call "blocks forever"

**Non-reentrant** here means the lock does not track ownership/threads and does not provide reentrant semantics. Do not oversimplify this to "the same thread calling `readLock` a second time always blocks": two read locks can be granted when no writer is present, yet scheduling policies and interactions with waiting writers make nested usage risky.

The safe rule remains **never re-acquire the same lock inside a critical section already holding a stamp**, unless you fully understand the protocol and reason.

## 10. Mode conversion and unlocking with the final stamp

`StampedLock` has `tryConvertToWriteLock(stamp)`, `tryConvertToReadLock(stamp)`, and `tryConvertToOptimisticRead(stamp)`. These are **conditional mode conversions**, not guaranteed-success operations.

When a conversion **succeeds**, the return value may be a **new stamp**. You must then use that new stamp and matching mode to unlock, rather than continuing to unlock the old read stamp as if no conversion happened.

### 10.1. A read → write conversion with no other readers

```java
long stamp = lock.readLock();
try {
    long converted = lock.tryConvertToWriteLock(stamp);
    if (converted != 0L) {
        stamp = converted;
        // From here on, holding the write lock.
        left += 1;
        right += 1;
    }
} finally {
    lock.unlock(stamp); // Automatically detects the mode of the final stamp.
}
```

In an environment **with no other readers** and a suitable lock state, conversion can succeed. If it fails, `converted == 0`, yet **the original read lock still needs to be released**, because a failed conversion does not unlock.

The snippet above uses the general `unlock(stamp)` in `finally` because `stamp` may be either read or write. **Do not call both `unlockRead(oldStamp)` and `unlockWrite(newStamp)`**; upon successful conversion, the old lock hold has been transitioned by mode.

### 10.2. What if conversion fails?

A valid approach is to release the read lock, acquire the write lock, and **re-read the condition** before updating:

```java
long stamp = lock.readLock();
boolean converted = false;
try {
    long writeStamp = lock.tryConvertToWriteLock(stamp);
    if (writeStamp != 0L) {
        stamp = writeStamp;
        converted = true;
        // Write while holding the write lock.
        updateConditionally();
    }
} finally {
    lock.unlock(stamp);
}

if (!converted) {
    long writeStamp = lock.writeLock();
    try {
        // Re-check the condition because there was an unlocked gap.
        updateConditionally();
    } finally {
        lock.unlockWrite(writeStamp);
    }
}
```

The snippet assumes `updateConditionally` checks the current condition itself under the write lock and does not re-acquire the lock. During the gap between unlocking read and acquiring write, another writer may have updated the state; never treat previously read results as permanent truth.

### 10.3. Do not confuse conversion with a new `tryLock`

`tryConvertToWriteLock` can preserve/convert the existing access right. `writeLock` is a new acquisition request. Acquiring a new write lock while holding a read lock risks self-deadlock. When conversion succeeds, the mode and stamp change must be handled immediately in code.

### 10.4. Why shouldn't `unlock(stamp)` be overused?

`unlock(stamp)` is convenient when the final mode can vary, but for methods that only acquire read or only acquire write, `unlockRead`/`unlockWrite` is clearer and makes bugs easier to spot. Using the specialized method highlights the critical section's contract.

## 11. Optimistic read: no lock held, no unlock

One signature feature of `StampedLock` is **optimistic reading**. However, it is **not** an acquired read lock.

```java
long stamp = lock.tryOptimisticRead();

int a = left;
int b = right;

if (!lock.validate(stamp)) {
    // Must re-read under readLock; do not trust the two values just read.
}
```

Javadoc notes that optimistic reads can observe **inconsistent** data while reading, especially when accessing complex object structures. In the example of two primitive fields, we can copy them to local variables, validate, and use the snapshot only if valid.

### 11.1. Fallback pattern to `readLock`

```java
Snapshot optimisticSnapshot() {
    long stamp = lock.tryOptimisticRead();
    int a = left;
    int b = right;

    if (!lock.validate(stamp)) {
        stamp = lock.readLock();
        try {
            a = left;
            b = right;
        } finally {
            lock.unlockRead(stamp);
        }
    }
    return new Snapshot(a, b);
}
```

This snippet belongs to a class holding a `StampedLock lock` along with two primitive fields and the `Snapshot` record. When `validate(stamp)` is true, the read values are accepted under the optimistic contract. When false, acquire a **real** read lock, re-read, and call `unlockRead` in `finally`.

**Never write `finally { unlockRead(optimisticStamp); }`**: an optimistic stamp does not correspond to a held read lock. Furthermore, do not read/traverse complex object graphs inside an optimistic section if fields/structures can be in transient states that code cannot handle safely.

### 11.2. Do not claim optimistic reading is "always faster"

Optimistic reads can be cheap when writes are rare, but require validation, fallback, and handling the risk of transiently inconsistent reads. For complex state, the extra steps can be hard to get right and not worthwhile. Use a simple `readLock` when consistency and maintainability matter.

## 12. Memory visibility and guarantee limits

Locks do not merely manage reader/writer entry into critical sections; they also play a role in **memory synchronization**.

`StampedLock` Javadoc specifies that successful lock-acquisition methods have memory synchronization effects like a Lock action in the Java Memory Model. Successfully releasing a write lock has effects corresponding to an Unlock action. When all relevant fields are read/written under the same protocol, readers see consistent state rather than a mix of values from a data race.

However:

- Do not call `lock.readLock()` just to "force the CPU to read the latest cache" and then access unprotected objects outside the lock region.
- Do not assume every mutable object reference becomes immutable because of a lock.
- Do not replace `finally` by reasoning "the JVM cleans up locks on exception".
- Do not treat an unvalidated optimistic read as having the same memory guarantees as a locked read.
- Do not use one `StampedLock` to unlock a lock acquired from another `StampedLock`.

### 12.1. Immutable data and escaping the critical section

If you construct an immutable snapshot from primitives/immutable values inside a read lock, the caller can safely use it after unlocking. But if the snapshot holds a reference to an internal mutable `ArrayList` and the caller can mutate or read it outside the lock, problems remain.

For collections, consider **defensive copying inside the protected region** (with appropriate cost) or designing an immutable snapshot. This concerns data correctness, not just whether `unlockRead` was called.

## 13. Do not let external I/O extend lock scope

An anti-pattern:

```java
long stamp = lock.writeLock();
try {
    remoteService.call(); // HTTP/network can be slow or time out.
    updateState();
} finally {
    lock.unlockWrite(stamp);
}
```

If the remote call takes several seconds, all reads and writes on the same lock must wait. If the remote client invokes a callback into the current object that also needs the lock, a dependency cycle/deadlock can occur.

Prefer:

1. Prepare inputs, validate, and invoke I/O **outside the lock** if doing so does not break consistency requirements.
2. After I/O, acquire the write lock and **re-check** versions/conditions before committing.
3. Commit internally quickly, releasing the lock in `finally`.
4. If a logical transaction must span multiple systems, use an appropriate protocol/transaction rather than stretching a local JVM lock across the network.

**There is no single universal pattern for every transaction**: moving I/O outside a lock can produce stale results, so state must be re-checked before writing. Never turn a deadlock into a race by arbitrarily dropping locks without preserving invariants.

## 14. Comparison with `synchronized`, `ReentrantLock`, and `ReentrantReadWriteLock`

| Tool | Concurrent reads? | Reentrant? | How unlocked | Good fit |
| --- | --- | --- | --- | --- |
| `synchronized` | No for the same monitor | Yes | Automatically when leaving monitor/block | Simple state protection, easy to read |
| `ReentrantLock` | No for the same lock | Yes | `unlock()` in `finally` | Exclusive lock, optional `Condition`/tryLock/fairness |
| `ReentrantReadWriteLock` | Yes, multiple readers | Yes | `readLock().unlock()` / `writeLock().unlock()` in `finally` | Need read/write lock with reentrant semantics |
| `StampedLock` | Yes, multiple readers | **No** | `unlockRead(stamp)` / `unlockWrite(stamp)` in `finally` | Internal components needing stamped reads/writes and optional optimistic reads |

**There is no "best lock" for every application.** `StampedLock` adds modes and stamps requiring proper token management, increasing complexity. If a system needs reentrant locking, `Condition`, or familiar `Lock` ownership, another tool may fit better.

### 14.1. `StampedLock` does not directly implement `Lock`/`ReadWriteLock`

`StampedLock` provides adapters:

```java
Lock readView = lock.asReadLock();
Lock writeView = lock.asWriteLock();
ReadWriteLock rwView = lock.asReadWriteLock();
```

Adapters help interoperate with APIs accepting `Lock`/`ReadWriteLock`, but do not make `StampedLock` reentrant. Lock views **do not support `Condition`**; calling `newCondition()` throws `UnsupportedOperationException` per Javadoc.

If you choose the raw stamp API, keep a consistent style within the class to avoid accidentally mixing view-lock and stamp-lock lifecycles. Do not call `readView.unlock()` in place of `unlockRead(stamp)` without a matching protocol and reason.

### 14.2. `asReadLock` removes stamp management, not the `finally` requirement

With a Lock view:

```java
Lock readView = lock.asReadLock();
readView.lock();
try {
    readState();
} finally {
    readView.unlock();
}
```

This is a snippet inside a method. `finally` remains just as essential; the only difference is that the view manages the stamp underneath. When the specific goal is understanding `StampedLock.readLock()`/`writeLock()`, learn raw stamps first.

## 15. Designing non-flaky concurrency unit tests

### 15.1. Do not use `Thread.sleep` to guess lock acquisition order

A test like:

```java
Thread.sleep(50);
// Hope the reader has acquired the lock.
```

does not prove the reader ran, as schedulers, CPUs, GC, and CI environments vary. Use `CountDownLatch` instead: each reader counts down **after acquiring the read lock**, and the test waits for both signals before attempting the write lock.

### 15.2. Testing two concurrent read locks

Create a two-thread executor. Both readers execute:

```java
long stamp = lock.readLock();
try {
    ready.countDown();
    release.await();
} finally {
    lock.unlockRead(stamp);
}
```

In the main test:

1. Wait on `ready.await()` after both readers have acquired the lock.
2. `lock.getReadLockCount()` is used as **observational data** to confirm in the fixture that two read holds exist.
3. Call `tryWriteLock()`; with both readers genuinely holding the lock, the attempt returns 0.
4. Release `release`.
5. Wait for tasks to complete, then verify the writer can acquire the lock.

**`getReadLockCount()` is a monitoring API and should not be used as a synchronization control condition in production.** This test uses latches to control state so the reading is valid within the fixture scope.

### 15.3. Testing `finally` on throws

- Have a method acquire the write lock and throw `IllegalStateException` inside `try`, unlocking in `finally`.
- The caller catches the exception, then calls `tryWriteLock` and checks that the stamp is nonzero.
- Repeat similarly with the read lock and `tryReadLock`.
- Ensure the successful verification attempt is also unlocked in `finally` so the test itself does not leak a lock.

### 15.4. Testing wrong stamps and double unlock

After a successful `unlockRead(stamp)`, calling `unlockRead(stamp)` a second time must be rejected in the test state; Javadoc specifies `IllegalMonitorStateException` when the stamp does not match the lock state.

Do not assert on exception message strings; check the exception type. And never reuse a stamp from one lock instance to unlock a different lock instance.

### 15.5. Testing conversion then unlocking the new stamp

Hold a single read lock and attempt `tryConvertToWriteLock`. If conversion succeeds, update the stamp variable and call `unlock(stamp)` in `finally`. This test verifies **token-management rules after mode conversion**, not a promise that conversion always succeeds under contention from other threads.

## 16. Complete Java 17+ program

The example below demonstrates the full suite:

- A reader reads two fields together via `readLock`.
- A writer updates the pair via `writeLock`.
- Exceptions in read/write bodies do not leak locks because of `finally`.
- Attempting write while holding read and read while holding write both fail immediately using `try...Lock`.
- Two threads genuinely hold the read lock concurrently; the writer is rejected in that state.
- A writer updates after both readers finish.
- Double unlock triggers an error.
- Successful conversion from a read stamp to a write stamp uses `unlock(stamp)`.
- Timed `tryReadLock` returns 0 while the write lock is still held.
- `ExecutorService` is shut down, and results do not depend on thread names or race winners.

Create the file **`StampedLockFinallyDemo.java`**:

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.locks.*;

public class StampedLockFinallyDemo {
    record Snapshot(int left, int right) {}

    static class Pair {
        final StampedLock lock = new StampedLock();
        private int left, right;

        void addBoth(int delta) {
            long stamp = lock.writeLock();
            try {
                left += delta;
                right += delta;
            } finally {
                lock.unlockWrite(stamp);
            }
        }

        Snapshot snapshot() {
            long stamp = lock.readLock();
            try {
                return new Snapshot(left, right);
            } finally {
                lock.unlockRead(stamp);
            }
        }

        void failUnderWriteLock() {
            long stamp = lock.writeLock();
            try {
                throw new IllegalStateException(
                        "demo write failure");
            } finally {
                lock.unlockWrite(stamp);
            }
        }

        void failUnderReadLock() {
            long stamp = lock.readLock();
            try {
                throw new IllegalArgumentException(
                        "demo read failure");
            } finally {
                lock.unlockRead(stamp);
            }
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    static void await(CountDownLatch latch) {
        try {
            latch.await();
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(error);
        }
    }

    static void reader(
            Pair pair,
            CountDownLatch ready,
            CountDownLatch release) {
        long stamp = pair.lock.readLock();
        try {
            ready.countDown();
            await(release);
        } finally {
            pair.lock.unlockRead(stamp);
        }
    }

    public static void main(String[] args) throws Exception {
        Pair pair = new Pair();
        pair.addBoth(3);
        System.out.println("afterWrite=" + pair.snapshot());

        // An exception in the write body does not keep the lock held forever.
        boolean writerExceptionCaught = false;
        try {
            pair.failUnderWriteLock();
        } catch (IllegalStateException error) {
            writerExceptionCaught = true;
        }
        check(writerExceptionCaught, "write exception");

        long writeAgain = pair.lock.tryWriteLock();
        check(writeAgain != 0L, "write released on exception");
        try {
            System.out.println("writeAvailableAfterException="
                    + (writeAgain != 0L));
        } finally {
            pair.lock.unlockWrite(writeAgain);
        }

        // Same for the read body.
        boolean readerExceptionCaught = false;
        try {
            pair.failUnderReadLock();
        } catch (IllegalArgumentException error) {
            readerExceptionCaught = true;
        }
        check(readerExceptionCaught, "read exception");

        long readAgain = pair.lock.tryReadLock();
        check(readAgain != 0L, "read released on exception");
        try {
            System.out.println("readAvailableAfterException="
                    + (readAgain != 0L));
        } finally {
            pair.lock.unlockRead(readAgain);
        }

        long heldRead = pair.lock.readLock();
        try {
            long blocked = pair.lock.tryWriteLock();
            check(blocked == 0L, "no upgrade");
            System.out.println("writeBlockedByRead="
                    + (blocked == 0L));
        } finally {
            pair.lock.unlockRead(heldRead);
        }

        long heldWrite = pair.lock.writeLock();
        try {
            long blocked = pair.lock.tryReadLock();
            check(blocked == 0L, "no read in write");
            System.out.println("readBlockedByWrite="
                    + (blocked == 0L));
        } finally {
            pair.lock.unlockWrite(heldWrite);
        }

        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);
        try {
            CompletableFuture<Void> first =
                    CompletableFuture.runAsync(
                            () -> reader(pair, ready, release), pool);
            CompletableFuture<Void> second =
                    CompletableFuture.runAsync(
                            () -> reader(pair, ready, release), pool);

            await(ready);
            System.out.println("concurrentReaders="
                    + pair.lock.getReadLockCount());
            long blocked = pair.lock.tryWriteLock();
            check(blocked == 0L, "writer blocked by two readers");
            System.out.println("writerBlockedByTwoReaders="
                    + (blocked == 0L));

            release.countDown();
            CompletableFuture.allOf(first, second).join();
        } finally {
            release.countDown();
            pool.shutdown();
            check(pool.awaitTermination(
                    5, TimeUnit.SECONDS), "pool shutdown");
        }

        pair.addBoth(2);
        System.out.println("afterReadersAndWriter="
                + pair.snapshot());

        // An already-unlocked stamp must not be used a second time.
        long once = pair.lock.readLock();
        pair.lock.unlockRead(once);
        boolean invalidRejected = false;
        try {
            pair.lock.unlockRead(once);
        } catch (IllegalMonitorStateException error) {
            invalidRejected = true;
        }
        check(invalidRejected, "double unlock");
        System.out.println("doubleUnlockRejected="
                + invalidRejected);

        // Conversion can change mode: unlock according to the final stamp.
        long toConvert = pair.lock.readLock();
        boolean converted = false;
        try {
            long next =
                    pair.lock.tryConvertToWriteLock(toConvert);
            if (next != 0L) {
                toConvert = next;
                converted = true;
            }
        } finally {
            pair.lock.unlock(toConvert);
        }
        check(converted, "conversion");
        System.out.println("conversionUpdatedStamp=" + converted);

        // While a writer holds the lock, timed tryReadLock returns 0.
        long timedWriter = pair.lock.writeLock();
        try {
            long noRead = pair.lock.tryReadLock(
                    5, TimeUnit.MILLISECONDS);
            check(noRead == 0L, "timed read fails");
            System.out.println("timedReadWhileWriterHeld="
                    + noRead);
        } finally {
            pair.lock.unlockWrite(timedWriter);
        }

        System.out.println("ALL CHECKS PASSED");
    }
}
```

Run with JDK 17 or newer:

```bash
javac StampedLockFinallyDemo.java
java StampedLockFinallyDemo
```

**Exact expected stdout when all assertions pass:**

```text
afterWrite=Snapshot[left=3, right=3]
writeAvailableAfterException=true
readAvailableAfterException=true
writeBlockedByRead=true
readBlockedByWrite=true
concurrentReaders=2
writerBlockedByTwoReaders=true
afterReadersAndWriter=Snapshot[left=5, right=5]
doubleUnlockRejected=true
conversionUpdatedStamp=true
timedReadWhileWriterHeld=0
ALL CHECKS PASSED
```

### 16.1. Grouping and explaining the output

**Consistent write/read:** `pair.addBoth(3)` increments both values from 0 to 3. `snapshot()` reads under a read lock, so it receives `Snapshot[left=3, right=3]`.

**Unlocking after exceptions:** Both methods intentionally throw inside `try` yet still call `unlockWrite`/`unlockRead` in `finally`. Subsequent `tryWriteLock`/`tryReadLock` calls succeed in acquiring the lock.

**Read and write conflict:** While the same thread holds a read lock, `tryWriteLock` returns 0. While holding a write lock, `tryReadLock` returns 0. The test **does not call blocking `writeLock()`** inside the read critical section because doing so risks self-blocking.

**Two concurrent readers:** Two tasks run on a two-thread pool and each signals `ready` only after acquiring the read lock. The main thread waits for both, then observes `getReadLockCount() == 2` in the fixture. `tryWriteLock() == 0` while both still hold the read lock.

**After readers unlock:** `release.countDown` lets both tasks exit and `CompletableFuture.allOf(...).join()` waits for them to finish; afterward the writer adds 2 more, producing `Snapshot[left=5, right=5]`.

**Double unlock:** Calling `unlockRead` a second time with a released stamp throws `IllegalMonitorStateException`; the test catches the exact type and prints `true`.

**Conversion:** When only one read lock remains, conversion to a write lock can succeed. The pattern updates `toConvert` to the new stamp and calls `unlock(toConvert)` for the final mode.

**Timed read:** While a write lock is held, `tryReadLock(5, MILLISECONDS)` fails to acquire and returns 0. If failure to acquire is not handled, never use stamp 0 to read shared state or unlock.

## 17. Applied problem: repository with multi-field state

Suppose a service maintains a triplet of fields:

```java
private long accepted;
private long rejected;
private long total;
```

Invariant: `total == accepted + rejected`. One thread updates the counters, while another reads them for display.

### 17.1. Without a shared lock

Writer:

```java
accepted++;
total++;
```

A reader might read the new `accepted` and the old `total` without proper synchronization. Each individual `long` read being safe on its own does not ensure a **snapshot of the triplet** satisfies the invariant.

### 17.2. Protecting the field group with a read/write lock

```java
void accept() {
    long stamp = lock.writeLock();
    try {
        accepted++;
        total++;
    } finally {
        lock.unlockWrite(stamp);
    }
}

Counters snapshot() {
    long stamp = lock.readLock();
    try {
        return new Counters(accepted, rejected, total);
    } finally {
        lock.unlockRead(stamp);
    }
}
```

This is a snippet in a class with `lock` and `record Counters(long accepted, long rejected, long total) {}`. Pairing critical sections on the same lock lets readers observe a triplet free of writer interleaving, provided every mutation of the three fields follows the protocol.

If there are external callbacks such as sending metrics, network calls, or slow logging, do not automatically hold the lock across those operations. Copy the snapshot first under the read lock, then log/publish outside the lock if business rules permit.

### 17.3. When updates depend on current state

An operation like "if `total` has not exceeded `max`, accept" must **check the condition and update together inside a write lock**, rather than reading under a read lock, releasing, and writing without re-checking:

```java
boolean acceptIfRoom(long limit) {
    long stamp = lock.writeLock();
    try {
        if (total >= limit) {
            return false;
        }
        accepted++;
        total++;
        return true;
    } finally {
        lock.unlockWrite(stamp);
    }
}
```

This is a method inside the class with the stated fields. If you only read `total` under a read lock, unlock, and write later without re-checking, two writers could both act on a stale condition. This is the **TOCTOU** trap: `readLock` protects a single read, not the persistence of the condition after unlocking.

## 18. Exceptions, common mistakes, and risks

### Mistake 1. Acquiring a read lock and forgetting to unlock on early return

**Wrong:** unlock at the end of the method while `return` happens midway. **Fix:** place `unlockRead(stamp)` in `finally` wrapping the entire critical section.

### Mistake 2. Acquiring a write lock and an exception skips unlock

**Wrong:** `update` throws an exception, leaving the write lock held. **Fix:** `unlockWrite(stamp)` in `finally` immediately after acquisition.

### Mistake 3. Calling `unlockWrite` on a read stamp

**Wrong mode:** a read stamp does not represent a write lock. **Fix:** call `unlockRead(readStamp)`; a wrong stamp/mode can throw `IllegalMonitorStateException`.

### Mistake 4. Calling `unlockRead` on an optimistic read stamp

Optimistic reading **holds no read lock**. **Fix:** use `validate(stamp)`; if falling back to `readLock`, unlock only the **actual read stamp**.

### Mistake 5. Ignoring `stamp == 0L` after a try lock

`tryReadLock` and `tryWriteLock` can fail and return 0. **Fix:** enter the critical section and `finally` only when holding a nonzero stamp.

### Mistake 6. Unlocking a stamp twice

After the first unlock, the stamp no longer represents a valid lock hold. **Fix:** each successful acquisition has exactly one matching release; avoid unlocking early inside `try` when `finally` also unlocks.

### Mistake 7. Overwriting the stamp after conversion without updating the mode

A successful `tryConvertToWriteLock` returns a write stamp. **Fix:** use the new stamp and `unlock(stamp)` or choose the unlock method matching the final mode; never call `unlockRead` with the old stamp.

### Mistake 8. Calling `writeLock` while holding `readLock`

There is no reentrant upgrade. **Fix:** `tryConvertToWriteLock` or release read, acquire write, and re-check the condition.

### Mistake 9. A method under `writeLock` calling another method that also acquires `writeLock`

Non-reentrancy can self-block. **Fix:** extract non-locking internal helpers and keep call scopes clear.

### Mistake 10. Mutating data under a read lock

Multiple readers can run concurrently, causing a data race. **Fix:** use `writeLock` for mutations.

### Mistake 11. Locking readers without locking writers

Every read/write path must follow one protocol to preserve invariants. **Fix:** encapsulate mutable state and share the same `StampedLock` across all relevant methods.

### Mistake 12. Holding the write lock during network API calls

Slow, causes contention, and can create callback dependency cycles. **Fix:** prepare outside, commit briefly under the lock, and re-check versions/conditions as needed.

### Mistake 13. Returning a reference to an internal mutable collection

After unlocking, the caller can still touch the shared object. **Fix:** perform a defensive copy or build an immutable snapshot inside the read critical section, or design safe ownership.

### Mistake 14. Assuming `finally` automatically rolls back mutations

`finally` only guarantees release. **Fix:** design invariant-safe commits and explicit rollback/idempotency for failures mid-critical-section.

### Mistake 15. Believing `StampedLock` is always fair to readers/writers

Javadoc specifies no consistent priority policy. **Fix:** do not assume starvation-freedom or FIFO; choose another lock/architecture if strict fairness is required.

### Mistake 16. Using `getReadLockCount` as a write-granting condition

`getReadLockCount()` is for monitoring, not a synchronization condition. **Fix:** rely on real lock acquisition rather than checking counts to decide.

### Mistake 17. Using `readLock()` to wait when fast cancellation is needed

`readLock()` is a standard blocking acquisition. **Fix:** use `readLockInterruptibly()` or timed `tryReadLock` matching your cancellation/deadline policy.

### Mistake 18. Swallowing `InterruptedException` and retrying infinitely

If the thread was asked to cancel, ignoring the signal can keep work stuck indefinitely. **Fix:** propagate or restore the interrupt flag per upper-layer contract.

### Mistake 19. Using `StampedLock` as a remote/distributed lock

`StampedLock` coordinates **within a JVM**; stamps are not security tokens or distributed transactions. **Fix:** use a coordination/transaction service with an appropriate contract across multiple processes.

### Mistake 20. Sharing a stamp as a mutable field

Storing a shared `lastStamp` across threads can let Thread A overwrite Thread B's stamp and unlock wrongly. **Fix:** keep stamps in **local variables** per acquisition, passing them across methods only under a strict protocol when truly necessary.

### Mistake 21. Routinely using `tryUnlockRead`/`tryUnlockWrite` instead of stamps

Tokenless recovery APIs are provided for special recovery cases; they are **not** standard substitutes for unlocking with the right token. **Fix:** store the valid stamp and call the mode-specific unlock in `finally`.

### Mistake 22. Switching from `synchronized` to `StampedLock` without benchmarking

Stamp management, mode conversion, and contention have costs. **Fix:** choose by correctness needs and benchmark realistically with corresponding reader/writer workloads.

### Mistake 23. Arbitrarily mixing the `asReadLock()` adapter and raw stamps

Two different lifecycle styles are easily confused. **Fix:** unify on one protocol per class; if using adapters, always call `lock()/unlock()` in `finally` without guessing internal stamps.

### Mistake 24. Catching an exception in a critical section and continuing without preserving invariants

Catching an error does not restore data. **Fix:** analyze commit points, ensure state is consistent before unlocking, or report an explicit error to the caller when rollback is impossible.

## 19. Practice exercises and answers

**Exercise 1.** What return type does `readLock()` have?

**Answer:** `long`; the value is the **read stamp** of a successful acquisition and must be passed back to `unlockRead(stamp)`.

**Exercise 2.** Can `writeLock()` run concurrently with a reader already holding a read lock?

**Answer:** No. Write mode requires exclusivity; it waits until conflicting read locks are released.

**Exercise 3.** Can two readers hold the read lock at the same time?

**Answer:** Yes, provided no writer holds the exclusive lock and scheduling allows; read mode is non-exclusive.

**Exercise 4.** Why must unlock be in `finally`?

**Answer:** Because a critical section can exit via `return` or throw an exception. `finally` ensures release regardless of the exit path.

**Exercise 5.** Why place `long stamp = lock.writeLock()` immediately before the `try` block?

**Answer:** To enter `try/finally` **only after acquisition succeeds**. If acquisition throws before returning a stamp, you must not unlock a nonexistent lock.

**Exercise 6.** `tryWriteLock()` returns 0. Should you call `unlockWrite(0)`?

**Answer:** No. Stamp 0 means the attempt did not acquire the lock; there is no write critical section to unlock.

**Exercise 7.** If a write critical section throws an exception, does `finally` automatically roll back modified fields?

**Answer:** No. It releases the lock; data integrity/rollback must be designed separately.

**Exercise 8.** While holding a read lock, is calling `writeLock()` to "upgrade" safe?

**Answer:** No. `StampedLock` is non-reentrant and the unreleased read lock blocks write mode. Use conditional conversion or release/reacquire + recheck.

**Exercise 9.** If `tryConvertToWriteLock` returns 0 while holding a read lock, what must be done with the old stamp?

**Answer:** The old read stamp remains valid when conversion fails; release it via `unlockRead`/`unlock(stamp)` per protocol before proceeding otherwise.

**Exercise 10.** If conversion succeeds, is calling `unlockRead(oldStamp)` in `finally` valid?

**Answer:** No. Once converted to write mode, you must use the new write stamp or `unlock(stamp)` with the updated stamp.

**Exercise 11.** Can an optimistic stamp from `tryOptimisticRead` be passed to `unlockRead`?

**Answer:** No. Optimistic reads do not hold a read lock. Use `validate`; only the fallback acquires a real read lock and unlocks it.

**Exercise 12.** While holding a write lock, what can `tryReadLock()` return?

**Answer:** Normally `0L` because a read lock cannot be granted while an exclusive writer holds the lock; in the test program this condition is deterministic.

**Exercise 13.** If two threads hold read locks, can you know for sure which writer will be granted access next when the readers release?

**Answer:** No. `StampedLock` has no consistent reader/writer priority policy; do not rely on scheduler ordering.

**Exercise 14.** Why shouldn't you call `Thread.sleep(100)` to "wait for a reader to acquire the lock" in a unit test?

**Answer:** Sleep does not prove the reader ran. Use a latch triggered after successful acquisition, or an appropriate `Future`/completion barrier.

**Exercise 15.** While holding a write lock, you need to call an HTTP service taking 5 seconds; should you hold the lock the whole time?

**Answer:** Usually no, as it blocks all readers/writers, though moving I/O outside must be paired with data/version re-checking if logic requires consistency.

**Exercise 16.** If a public method holding a write lock calls a private method that also acquires the write lock, what can happen?

**Answer:** Self-deadlock because `StampedLock` is non-reentrant. Extract an internal helper operating under the already-acquired lock without re-acquiring.

**Exercise 17.** Should `getReadLockCount()` be used to make synchronized logic decisions?

**Answer:** No. It is for monitoring and does not make check-then-write atomic. Rely on actual acquisition/tokens.

**Exercise 18.** Does `StampedLock` enforce that only the acquiring thread may unlock?

**Answer:** No thread ownership by design; the lock can be released/converted from another thread carrying a valid stamp. Still, passing stamps across threads is not a recommended default pattern because it increases lifecycle complexity and risk.

**Exercise 19.** Does `asReadLock().newCondition()` support `Condition`?

**Answer:** No. `StampedLock` lock views do not support `Condition`; calling `newCondition()` throws `UnsupportedOperationException`.

**Exercise 20.** If you already use `ReentrantReadWriteLock`, should you switch to `StampedLock` just so two readers can run concurrently?

**Answer:** Not necessarily. Both have a read mode allowing multiple readers. Weigh reentrancy, ownership, fairness, optimistic reads, benchmarks, and maintainability before choosing.

## 20. Production checklist

- [ ] Every write to shared state is protected by `writeLock` of the exact same `StampedLock`.
- [ ] Multi-field reads requiring a consistent snapshot are protected by `readLock` or an equivalent verified protocol.
- [ ] Read critical sections contain no mutations or side effects on protected state.
- [ ] Store `long stamp` properly in local variables; never share stamps arbitrarily across threads.
- [ ] For read locks: `readLock()` → `try` → `unlockRead(stamp)` in `finally`.
- [ ] For write locks: `writeLock()` → `try` → `unlockWrite(stamp)` in `finally`.
- [ ] If `tryLock` can return 0, code checks for 0 before entering the protected region and before unlocking.
- [ ] Never call unlock on an optimistic stamp; only `validate` and fall back to a locked read when needed.
- [ ] Never unlock the same stamp twice, use the wrong mode, or use the wrong `StampedLock` instance.
- [ ] After mode conversion, update the stamp and release according to the final mode.
- [ ] Never call `writeLock` while holding `readLock` to "upgrade"; use conversion or unlock/reacquire/recheck.
- [ ] Avoid nested methods re-acquiring the same `StampedLock` (non-reentrant).
- [ ] Do not hold locks across slow I/O/network calls when safely separable from the critical section.
- [ ] If an exception occurs mid-way through multiple mutations, have an invariant-protection/rollback strategy.
- [ ] Support timeouts/interruption if business logic requires bounding acquisition wait times.
- [ ] Do not assume fairness/FIFO or reader/writer priority.
- [ ] Do not use `isReadLocked`/`getReadLockCount` as primary synchronization conditions.
- [ ] Do not return internal mutable references that callers could unsafely mutate or read after unlocking.
- [ ] Unit tests use `CountDownLatch`/`Future` for coordination, avoiding chance-based sleeps.
- [ ] Test exceptions in read/write bodies, double unlock, `tryLock == 0`, two concurrent readers, and conversions if used.
- [ ] `ExecutorService` is properly shut down / `awaitTermination` called when the component owns the pool.
- [ ] Benchmark against real workloads if `StampedLock` is chosen for performance.
- [ ] APIs and examples rely on modern public `java.time`/`java.util.concurrent` practices, avoiding legacy techniques.

## 21. Official, still-applicable references

1. [Oracle Java SE 26 — StampedLock: `readLock`, `writeLock`, `unlockRead`, `unlockWrite`, `unlock`, conversion, interruptible/timed methods, non-reentrancy, and policy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/StampedLock.html)
2. [Oracle Java SE 26 — Lock: lock/unlock behavior, interruption, and memory synchronization](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/Lock.html)
3. [Oracle Java SE 26 — ReentrantReadWriteLock: read/write modes and reentrant semantics for comparison](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html)
4. [Oracle Java SE 26 — CountDownLatch: coordination signals for multi-threaded tests](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
5. [Oracle Java SE 26 — CompletableFuture: `runAsync`, `allOf`, and `join` used in tests](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
6. [Oracle Java SE 26 — ExecutorService: pool lifecycle management and shutdown](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html)
7. [Oracle Java SE 26 — IllegalMonitorStateException: error when unlocking with a mismatched stamp](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/IllegalMonitorStateException.html)
8. [OpenJDK — StampedLock.java: implementation source for reference, not an API contract](https://github.com/openjdk/jdk/blob/master/src/java.base/share/classes/java/util/concurrent/locks/StampedLock.java)

**Core takeaway:** `readLock()` and `writeLock()` return a **stamp** proving a successful acquisition. Once you hold a stamp, every exit path from the critical section must execute the matching **`unlockRead(stamp)` or `unlockWrite(stamp)` in `finally`**. With `StampedLock`, preserving the right token, the right mode, and avoiding self-reacquisition are part of program correctness; `finally` protects the lock lifecycle, but **does not replace transactions/rollback** for data.
