# StampedLock in Java: Read Lock, Write Lock, and Optimistic Reading

## 1. What problem does `StampedLock` solve?

`java.util.concurrent.locks.StampedLock` was introduced in **Java 8** and continues to be maintained in modern JDKs. It supports coordinating multiple threads accessing a shared mutable state: **multiple readers** can work concurrently, while **writers** require exclusive access. The key difference compared to traditional read–write locks is **optimistic reading**, a way to attempt reading data without holding an actual read lock and then checking whether any writer intervened.

Three primary modes:

1. **Write lock (exclusive write):** `writeLock()` blocks other read/write locks while a writer updates the state, and invalidates optimistic reads carrying versions from before the write.
2. **Read lock (shared read):** `readLock()` protects data from writers during the read; multiple readers can hold a read lock simultaneously.
3. **Optimistic read:** `tryOptimisticRead()` returns an **observation stamp** when no write lock is held; the reader copies the relevant fields into local variables and **must call `validate(stamp)` before trusting the result**. It does not block writers at all.

Suitable use case: a small state object with **very frequent reads and relatively infrequent writes**, such as `(x,y)` coordinates, statistics over a few fields, or simple numeric configuration. It is not the best default solution for every concurrent program: code easily becomes error-prone when an optimistic read touches complex mutable structures or skips version validation.

### 1.1. Quick decision table

| Requirement | API | Holds a lock? | Blocks writers during the read? |
| --- | --- | --- | --- |
| Update multiple fields consistently | `writeLock()` + `unlockWrite(stamp)` | Yes, exclusive | Yes |
| Read multiple fields needing a stable snapshot | `readLock()` + `unlockRead(stamp)` | Yes, shared | Yes |
| Read a few simple fields, willing to re-read if a writer intervenes | `tryOptimisticRead()` + `validate(stamp)`; fallback `readLock()` | **No** during the optimistic step | **No** |
| Must not wait for a lock | `tryReadLock()`, `tryWriteLock()` | Only on success | Depends on mode |
| Wait up to a duration with interrupt support | `tryReadLock(timeout,unit)` / `tryWriteLock(timeout,unit)` | Only on success | Depends on mode |
| Change the currently held mode | `tryConvertToWriteLock`, `tryConvertToReadLock`, `tryConvertToOptimisticRead` | May convert or release | Depends on returned stamp |

**Important distinction:** `StampedLock` **does not directly implement `Lock` or `ReadWriteLock`**, although it provides adapters such as `asReadLock()`/`asWriteLock()`/`asReadWriteLock()`. It uses a **stamp** mechanism with its own rules, and is **not reentrant** like `ReentrantReadWriteLock`.

## 2. What is a stamp? Why can't it be ignored?

Every lock-acquisition or optimistic-read method returns a **`long stamp`**: a token representing the **version + mode** of the lock state. Release and mode-conversion methods take that stamp back to confirm the corresponding operation.

```java
StampedLock lock = new StampedLock();

long stamp = lock.readLock();
try {
    // Read the protected fields.
} finally {
    lock.unlockRead(stamp);
}
```

This is a snippet inside a method; it requires `import java.util.concurrent.locks.StampedLock;`. Do not use a parameterless `unlockRead()` as a standard pattern: **the received stamp itself** is the capability to release the right mode.

Key meanings to remember:

- A successful stamp from `readLock()`/`writeLock()` is the stamp used to release the corresponding mode.
- `tryReadLock()` and `tryWriteLock()` can return **`0L`** if the lock could not be acquired; in this case, **you must not unlock**.
- `tryOptimisticRead()` can also return **`0L`** when a writer is holding the write lock; a zero stamp can never be validated successfully.
- **Do not fabricate, increment, arithmetically compare, or reuse old stamps**. The bit layout is an implementation detail; do not treat a stamp value as a thread ID or a timestamp.
- When a lock conversion succeeds, use the **new returned stamp** going forward and for unlocking. The old stamp no longer matches the contract for the converted lock.
- `unlockRead(stamp)`, `unlockWrite(stamp)`, or `unlock(stamp)` can throw `IllegalMonitorStateException` if the stamp does not match the mode/state being released.

### 2.1. A stamp is not a "lock owner"

Unlike common `Lock` implementations, `StampedLock` does not bind ownership to a specific thread. One thread can obtain a stamp and pass the capability to release/convert the lock to another thread under a carefully designed application protocol. However, this feature **does not mean arbitrary stamp sharing is safe**. If two threads hold copies of the same stamp and both attempt to unlock, one may succeed while the other fails, or the protocol may yield incorrect results.

**Practical rule:** keep the stamp within a small operation scope, ensure a single path is responsible for releasing it, and use `try/finally`. Do not store a stamp as a reusable token or a secret passed over the network.

### 2.2. StampedLock is not reentrant

A thread that already holds a write lock and calls `writeLock()` or `readLock()` again can **block on itself indefinitely**, because this lock does not track per-thread ownership and does not re-issue an already held lock.

```java
long stamp = lock.writeLock();
try {
    // DO NOT call another method that also calls lock.writeLock()
    // or lock.readLock() on this same lock.
} finally {
    lock.unlockWrite(stamp);
}
```

This is an illustrative snippet; do not execute dangerous nested lock calls. For code with nested methods, extract a **non-locking** helper to call while holding the lock, or choose a reentrant mechanism if the design genuinely requires it.

The fact that multiple read stamps can exist simultaneously in the system **does not make `StampedLock` a reentrant lock**. Do not rely on repeated lock acquisition from the same thread that already holds the lock.

## 3. Exclusive writing: `writeLock()` and `unlockWrite(stamp)`

Any code section that **modifies shared state requiring consistency** must follow the corresponding write-lock protocol. For example, an object with two fields `x`/`y` representing a position: updating both must happen inside **the same protected region**.

```java
final class MutablePoint {
    private final StampedLock lock = new StampedLock();
    private double x;
    private double y;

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
```

This is a class snippet without `main`; a complete runnable program is in Section 12. Under a write lock, readers currently holding a read lock must finish before the writer proceeds; while a writer holds the write lock, an immediate `tryReadLock()` call normally returns `0L`, and `tryOptimisticRead()` returns `0L`.

### 3.1. A write lock does not automatically cover writes that bypass the protocol

If another thread executes `point.x = ...` directly **without acquiring the same lock**, `StampedLock` cannot prevent it. Every method that modifies protected data must go through the same protocol, or keep the data `private` inside an object with a consistent API.

Having one writer use the lock while another writer bypasses it can cause optimistic validation to still return `true` despite an unprotected write. Therefore, **`validate` is not a device that automatically detects every write to memory** — it only detects changes via the corresponding write-lock mode.

### 3.2. `try/finally` is mandatory in normal lock regions

If the update operation throws a `RuntimeException`, using `finally` ensures the lock is released and avoids blocking all other readers/writers.

```java
long stamp = lock.writeLock();
try {
    updateSharedState();
} finally {
    lock.unlockWrite(stamp);
}
```

This snippet uses an application-defined `updateSharedState` method. If a multi-step update throws midway, releasing the lock **does not automatically roll back the data**. Locks only manage concurrent access; business-level data integrity on failure requires an appropriate update/transaction design.

### 3.3. Write lock is exclusive, with no fairness guarantee

`StampedLock` does not have a consistent policy that always prioritizes readers or writers. Threads can wait a long time under contention or starvation. Do not use this class as a fairness or strict deadline solution without measuring and designing appropriate cancellation/wait conditions.

## 4. Locked reading: `readLock()` and `unlockRead(stamp)`

`readLock()` allows readers to read concurrently, while preventing writers from modifying the protected state as long as any reader holds the lock.

```java
double distanceWithReadLock() {
    long stamp = lock.readLock();
    try {
        return Math.hypot(x, y);
    } finally {
        lock.unlockRead(stamp);
    }
}
```

This snippet is a method inside a class with fields `x`, `y`, and `lock`. Do not use it standalone outside a class. `Math.hypot` only consumes two `double` values; for code reading a complex mutable structure, all related read/copy steps must be protected within the same read lock.

### 4.1. Reads must hold the same lock long enough to produce a consistent result

An error-prone approach:

```java
double readX() {
    long stamp = lock.readLock();
    try {
        return x;
    } finally {
        lock.unlockRead(stamp);
    }
}

double readY() {
    long stamp = lock.readLock();
    try {
        return y;
    } finally {
        lock.unlockRead(stamp);
    }
}

// If the caller calls readX() then readY(), a writer may
// modify both fields between the two calls.
```

These are method snippets. Each method reads one field properly, but **two separate calls do not form an atomic snapshot of the x/y pair**. If business logic needs two values belonging to one state, provide a single method that captures both **under the same read lock** or via a **validated** optimistic read.

### 4.2. Locked reading is safer than optimistic reading for complex object graphs

When reading a `Map`, `List`, or array whose structure may change, or traversing a multi-level mutable object, the explicit read-lock approach is clearer. Switch to optimistic reading only when you thoroughly understand the safety boundaries of every copy step and have measured a real benefit in your actual workload.

## 5. Optimistic reading: `tryOptimisticRead()` then `validate(stamp)`

The most noteworthy feature of `StampedLock` is a read that **does not acquire a read lock**:

```java
double distanceOptimistic() {
    long stamp = lock.tryOptimisticRead();
    double localX = x;
    double localY = y;

    if (!lock.validate(stamp)) {
        stamp = lock.readLock();
        try {
            localX = x;
            localY = y;
        } finally {
            lock.unlockRead(stamp);
        }
    }
    return Math.hypot(localX, localY);
}
```

This is a method snippet inside a class with `x`, `y`, and `lock`. The steps:

1. `tryOptimisticRead` obtains **an observation version stamp**, without holding a lock.
2. **Directly copy** simple fields into local variables; **do not use them to cause side effects** before validation.
3. `validate(stamp)` checks whether a writer acquired a write lock since that stamp was issued.
4. If **true**, use the copied data; a writer may run **after validation**, but it cannot alter the already-captured local variables.
5. If **false**, **discard the optimistically read data** and **re-read** under a real `readLock()`.
6. Only once you have a valid snapshot do you call `Math.hypot`.

### 5.1. `tryOptimisticRead() != 0` does not prove the data is consistent

`tryOptimisticRead()` returns a nonzero stamp when no write lock is held at the moment of the call. Immediately afterward, a writer **can acquire the write lock** and modify multiple fields before or between the reader's field reads.

```text
Reader                         Writer
------                         ------
s = tryOptimisticRead()
read x = x_old
                               writeLock()
                               x = x_new
                               y = y_new
                               unlockWrite()
read y = y_new
validate(s) -> FALSE
discard x_old/y_new
readLock(), re-read x/y
unlockRead(), use new snapshot
```

This mixing of `x`/`y` data is **why validation is required**. Do not treat `stamp != 0` alone as validating the data.

### 5.2. If a writer holds the write lock, the optimistic stamp may be 0

When `writeLock` is held, `tryOptimisticRead()` returns `0L`; `validate(0L)` always returns `false`. The `if (!validate(stamp)) { readLock ... }` pattern above already handles this case automatically.

You can optimize by skipping the field copies when `stamp == 0L`, but in all cases the fallback path is still required. Do not call `unlockRead(stamp)` on an optimistic stamp: **an optimistic read never acquired a read lock, so there is nothing to unlock**.

### 5.3. Why place `validate` after the reads?

If you validate **before** reading, a writer can intervene right after validation. For example:

```java
// WRONG: validating the version before capturing the data.
long stamp = lock.tryOptimisticRead();
boolean seemsValid = lock.validate(stamp);
double a = x;
double b = y;
// seemsValid does not prove a,b form a consistent snapshot.
```

With optimistic reading, the right order is **stamp → copy to locals → validate → use**. If you continue reading shared objects after validation, those additional reads are not covered by the earlier validation; either copy all needed data **before** checking or design an appropriate new validation cycle.

### 5.4. When `validate` returns true, can it be treated as holding a lock?

**No.** `validate(stamp)` only confirms that no writer acquired a write lock during the checked interval; it **does not grant a read lock** and provides no guarantee against subsequent writers. The proper approach is to **capture the needed data** into locals and then validate, rather than returning a mutable reference and assuming the data will stay unchanged while the consumer uses it later.

## 6. Memory-safety boundaries of optimistic reading

Current Javadoc emphasizes that optimistic reads may observe **wildly inconsistent** data if a writer is concurrently executing. This technique is appropriate only when you thoroughly understand the data representation and can verify validity.

### 6.1. Safer with simple primitive fields

For example, two `double x, y` fields updated together under a write lock:

```java
long stamp = lock.tryOptimisticRead();
double localX = x;
double localY = y;
if (!lock.validate(stamp)) {
    // Discard both values and re-acquire under readLock().
}
```

The values are not used before validation; if a writer intervened, the reader must not treat the two local variables as a valid point. The fallback path is responsible for recovering a consistent snapshot.

### 6.2. Be careful dereferencing and calling methods on mutable objects

An example of what **not** to do under an optimistic read if `list` can be replaced or structurally modified by a writer:

```java
long stamp = lock.tryOptimisticRead();
// May throw an exception due to concurrent list modification:
// int result = list.get(index).getSomething();
// if (lock.validate(stamp)) use(result);
```

This snippet illustrates an anti-pattern, not standalone runnable code. Calling `validate` at the end **cannot undo** a `NullPointerException`, an `IndexOutOfBoundsException`, or a side effect that already occurred during dereferencing. In particular, never invoke methods **with side effects** or traverse a complex mutable structure under an optimistic read hoping `validate` will "roll it back".

Safer solutions generally include:

- Using `readLock()` for the entire operation involving multiple chained dereferences.
- Using an **immutable snapshot object** and updating the snapshot reference in a controlled way; readers only use an immutable instance.
- If optimistic reading is required across multiple fields/references, designing a step-by-step protocol with appropriate checks and performing computations only after validation according to the data contract.

### 6.3. The lock only protects writes that follow the protocol

A writer that bypasses `writeLock()` can still mutate data without `validate` knowing. All access to shared state must follow a single unified discipline: mutable values modified directly by multiple threads are not protected if only some readers use `StampedLock`.

## 7. `tryReadLock` and `tryWriteLock` methods

Sometimes the caller **does not want to block indefinitely**. Use:

```java
long stamp = lock.tryWriteLock();
if (stamp == 0L) {
    // Could not acquire write lock immediately; retry or schedule alternative handling.
} else {
    try {
        updateSharedState();
    } finally {
        lock.unlockWrite(stamp);
    }
}
```

This is a snippet with an application-defined `updateSharedState` method. Never call `unlockWrite(0L)` because no write lock is held.

### 7.1. Timed waiting and interrupt-capable variants

```java
long stamp = lock.tryReadLock(200, TimeUnit.MILLISECONDS);
if (stamp == 0L) {
    // Could not acquire read lock within the 200ms window.
} else {
    try {
        inspectSharedState();
    } finally {
        lock.unlockRead(stamp);
    }
}
```

This is a snippet inside a method that declares `throws InterruptedException` or catches `InterruptedException` appropriately; it requires importing `TimeUnit`. The pair `tryReadLock(timeout,unit)` and `tryWriteLock(timeout,unit)` wait up to the specified duration per contract and **are interruptible**.

- `readLock()` and `writeLock()` normally wait **non-interruptibly**.
- `readLockInterruptibly()` and `writeLockInterruptibly()` allow stopping the wait if the thread is interrupted.
- Parameterless `tryReadLock()`/`tryWriteLock()` **attempt immediately**; failure returns 0.
- `tryReadLock(timeout,unit)`/`tryWriteLock(timeout,unit)` can wait and throw `InterruptedException`.

When handling interruption, choose an appropriate propagation or interrupt-flag restoration policy; do not silently swallow `InterruptedException` and keep waiting indefinitely.

### 7.2. `0L` does not pinpoint a single cause

A `try...` call returning 0 means **this attempt failed to acquire the lock or convert mode**. It does not prove a writer is definitely holding the lock in every case, nor does it guarantee that an immediate retry will succeed. `StampedLock` has no fairness guarantee; retry logic needs appropriate bounds, backoff, or timeouts.

## 8. Mode conversion: upgrading or downgrading with `tryConvertTo...`

`StampedLock` allows **attempting to convert** a stamp between modes without necessarily releasing and re-acquiring the lock. Three primary APIs:

- `tryConvertToWriteLock(stamp)`: attempts to obtain a write stamp from a write/read/optimistic stamp if conditions allow.
- `tryConvertToReadLock(stamp)`: attempts to obtain a read stamp from a suitable stamp; used to **downgrade** write → read.
- `tryConvertToOptimisticRead(stamp)`: attempts to turn a read/write lock into an observation stamp, **releasing the held lock** if conversion succeeds.

Each conversion **can return `0L` on failure**. On success, update the stamp variable to the **new value** and unlock according to the **new mode**. On failure, handle the old state per contract; do not assume the method waits until conversion becomes possible.

### 8.1. Upgrading read → write does not always succeed

A reader wanting to modify shared state might try:

```java
long stamp = lock.readLock();
try {
    long writeStamp = lock.tryConvertToWriteLock(stamp);
    if (writeStamp != 0L) {
        stamp = writeStamp;  // mode conversion succeeded
        modifySharedState();
    } else {
        // Still holding the old read lock; a fallback path must be designed.
    }
} finally {
    lock.unlock(stamp);
}
```

This is an **illustrative snippet** with an application-defined `modifySharedState`. `unlock(stamp)` automatically releases whichever mode the stamp represents. If conversion succeeded, the stamp is a write stamp; if it failed, the stamp remains a read stamp.

**Important:** Do not call `writeLock()` while still holding a read lock and expect it to "auto-upgrade" — you risk blocking because the held read lock itself prevents writers from acquiring.

### 8.2. If conversion fails, releasing read then acquiring write requires re-checking the condition

For example, setting coordinates only if still at the origin `(0,0)`:

```java
boolean moveIfAtOrigin(double newX, double newY) {
    long stamp = lock.readLock();
    try {
        while (x == 0.0 && y == 0.0) {
            long writeStamp = lock.tryConvertToWriteLock(stamp);
            if (writeStamp != 0L) {
                stamp = writeStamp;
                x = newX;
                y = newY;
                return true;
            }
            lock.unlockRead(stamp);
            stamp = lock.writeLock();
            // Must re-check x,y in the while loop
            // because another writer could update between release and acquire.
        }
        return false;
    } finally {
        lock.unlock(stamp);
    }
}
```

This is a method inside a class with `x`, `y`, and `lock`; it is included in the runnable program in Section 12. After releasing the read lock and acquiring the write lock, **do not trust the condition read earlier**. The `while` loop re-checks the data under the current stamp. Every exit path releases the final stamp via `unlock(stamp)`.

### 8.3. Downgrading write → read without opening a write gap

```java
long writeStamp = lock.writeLock();
long readStamp = lock.tryConvertToReadLock(writeStamp);
if (readStamp == 0L) {
    lock.unlockWrite(writeStamp);
    throw new IllegalStateException("Cannot downgrade");
}
try {
    // Holding the new read lock; other writers are not yet allowed to write.
} finally {
    lock.unlockRead(readStamp);
}
```

This snippet illustrates **successful conversion** and handling the failure branch. Switching from write to read lets you keep reading after a modification while allowing other readers to join. This is not allocating an **additional read lock** alongside the old write lock: successful mode conversion makes the old stamp invalid for unlocking.

### 8.4. Converting to optimistic read releases the lock

`tryConvertToOptimisticRead(stamp)` can release a read/write lock and return an observation stamp. After conversion, you must not call `unlockRead`/`unlockWrite` with the old stamp. Nor is there anything to unlock for an optimistic stamp. To use subsequently read data, you must still follow the **copy → validate** procedure.

## 9. Non-reentrant, no Conditions, and adapters

`StampedLock` is not a drop-in replacement for every other lock:

- **Non-reentrant:** a method holding a lock must not make nested calls to methods that also acquire the same lock assuming ownership.
- **No `Condition` support on lock views:** do not use it as a direct replacement for a `ReentrantLock` requiring `newCondition()/await()/signal()`.
- **No fairness guarantee:** under contention, readers or writers may starve.
- **No thread ownership:** a stamp is a capability, not a "this thread locked it" pair tracked by the runtime like `ReentrantLock`.
- **Adapters `asReadLock()`, `asWriteLock()`, `asReadWriteLock()` exist**, but they still inherit `StampedLock`'s limitations and do not add reentrancy or fairness.

If a codebase is heavily built around `Lock`/`Condition`, or needs recursive/reentrant locking, review the requirements before introducing `StampedLock`.

## 10. Memory synchronization and limits of `validate`

In the Java Memory Model, successful lock acquisition/release provides memory synchronization guarantees corresponding to lock/unlock actions. For optimistic reads, the **happens-before** guarantee from a preceding writer to the reader is established per contract only when `validate(stamp)` succeeds. If validation fails, the provisionally read values **cannot be treated as a consistent snapshot** and must be discarded.

### 10.1. Why doesn't a writer after validation "corrupt" local copies?

If `localX` and `localY` are primitives captured before validation, after `validate(stamp) == true` we compute from those locals. A writer can change the original `x/y` **after** validation, but cannot change the contents of the two captured local variables; the result corresponds to a valid observation at the time of the check.

This **does not** mean they represent the latest state at the moment the caller eventually receives the response. If the application requires a stable state **throughout** a long operation or needs a write decision based on a read, use an appropriate lock and conditional update; optimistic snapshots are only suitable for **short reads**.

### 10.2. Do not cause side effects in the optimistic window before validation

```java
long stamp = lock.tryOptimisticRead();
double a = x;
double b = y;

// WRONG: updateDatabase(a, b) before validating.
// Later validate(false) cannot undo updateDatabase.

if (lock.validate(stamp)) {
    // Only now may a,b be used as validated data.
}
```

This is an illustrative snippet; `updateDatabase` is a hypothetical method name. Optimistic reads can force **re-running the read**, so unvalidated steps must be **read-only**, short, and safe to repeat; never send emails, update a DB, charge money, or call external APIs on unvalidated data.

## 11. Strategy for choosing between optimistic and locked reads

The optimistic model is not free: each attempt can create a stamp, read fields, call `validate`, and when invalid, acquire `readLock` and re-read. If writers are very frequent, the fallback branch triggers often and the benefit diminishes or becomes worse than regular locked reading.

| Characteristic | Is optimistic read suitable? | Reason |
| --- | --- | --- |
| 2–5 primitive fields, read-heavy, write-light | Often **possible** | Short snapshot, low re-read cost |
| Multi-level mutable structures; getters with logic | Usually **no** | Risk of reading half-updated structure before validation |
| Read needs invariants held across long processing | **No** | Optimistic holds no lock |
| High write volume, heavy contention | Only after benchmarking | Frequent invalidations/fallbacks |
| Needs Condition/reentrancy | **No** | Unsupported by StampedLock |
| Needs passing read capability across JVM threads | Evaluate case-by-case | Stamp has no owner; complex protocol |
| Can swap an immutable snapshot atomically | StampedLock may be unnecessary | Immutable object + volatile/AtomicReference is simpler |
| Reading a single counter | Usually unnecessary | `AtomicLong`/`LongAdder` or `volatile` depending on semantics |

**Do not choose `StampedLock` just because the name "optimistic" sounds fast.** Choose it based on data properties, update frequency, a safe validation scheme, and real performance measurements.

## 12. Standalone Java 8 program: read, write, optimistic, conversion

The program below uses **only Java 8 APIs that remain supported today**. It combines a `Point` class, lock acquisition/release operations, conversions, and an actual **two-thread** test proving that a writer invalidates an observation stamp.

To make stdout **deterministic**, ordered steps are coordinated with `CountDownLatch` and `Future.get()`; the program never guesses scheduling order or uses `Thread.sleep()`.

Create the file **StampedLockModesDemo.java**:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.StampedLock;

public class StampedLockModesDemo {
    static final class Point {
        private final StampedLock lock = new StampedLock();
        private double x;
        private double y;

        void move(double dx, double dy) {
            long stamp = lock.writeLock();
            try {
                x += dx;
                y += dy;
            } finally {
                lock.unlockWrite(stamp);
            }
        }

        String snapshot() {
            long stamp = lock.readLock();
            try {
                return "(" + x + "," + y + ")";
            } finally {
                lock.unlockRead(stamp);
            }
        }

        double distance() {
            long stamp = lock.tryOptimisticRead();
            double localX = x;
            double localY = y;
            if (!lock.validate(stamp)) {
                stamp = lock.readLock();
                try {
                    localX = x;
                    localY = y;
                } finally {
                    lock.unlockRead(stamp);
                }
            }
            return Math.hypot(localX, localY);
        }

        boolean moveIfAtOrigin(double newX, double newY) {
            long stamp = lock.readLock();
            try {
                while (x == 0.0 && y == 0.0) {
                    long writeStamp = lock.tryConvertToWriteLock(stamp);
                    if (writeStamp != 0L) {
                        stamp = writeStamp;
                        x = newX;
                        y = newY;
                        return true;
                    }
                    lock.unlockRead(stamp);
                    stamp = lock.writeLock();
                }
                return false;
            } finally {
                lock.unlock(stamp);
            }
        }

        long optimisticStamp() {
            return lock.tryOptimisticRead();
        }

        boolean validate(long stamp) {
            return lock.validate(stamp);
        }
    }

    public static void main(String[] args) throws Exception {
        Point point = new Point();
        System.out.println("moveIfAtOrigin first: " +
            point.moveIfAtOrigin(3.0, 4.0));
        System.out.println("moveIfAtOrigin again: " +
            point.moveIfAtOrigin(9.0, 9.0));
        System.out.println("snapshot: " + point.snapshot());
        System.out.println("distance: " + point.distance());

        long before = point.optimisticStamp();
        System.out.println("optimistic stamp available: " + (before != 0L));
        System.out.println("validate before writer: " + point.validate(before));
        point.move(1.0, 1.0);
        System.out.println("validate after writer: " + point.validate(before));
        System.out.println("snapshot after move: " + point.snapshot());
        System.out.println("rounded distance: " +
            Math.round(point.distance() * 1000.0) / 1000.0);

        StampedLock lock = new StampedLock();
        long write = lock.writeLock();
        try {
            System.out.println("write acquired: " + (write != 0L));
            System.out.println("tryRead while writing fails: " +
                (lock.tryReadLock() == 0L));
            System.out.println("optimistic while writing fails: " +
                (lock.tryOptimisticRead() == 0L));
            System.out.println("tryWrite while writing fails: " +
                (lock.tryWriteLock() == 0L));
        } finally {
            lock.unlockWrite(write);
        }

        long read = lock.readLock();
        try {
            System.out.println("read acquired: " + (read != 0L));
            System.out.println("tryWrite while reading fails: " +
                (lock.tryWriteLock() == 0L));
        } finally {
            lock.unlockRead(read);
        }

        long writeForDowngrade = lock.writeLock();
        long downgraded = lock.tryConvertToReadLock(writeForDowngrade);
        if (downgraded == 0L) {
            lock.unlockWrite(writeForDowngrade);
            throw new IllegalStateException("downgrade failed");
        }
        try {
            System.out.println("write-to-read conversion: true");
            System.out.println("tryWrite under downgraded read fails: " +
                (lock.tryWriteLock() == 0L));
        } finally {
            lock.unlockRead(downgraded);
        }

        long readForUpgrade = lock.readLock();
        long upgraded = lock.tryConvertToWriteLock(readForUpgrade);
        if (upgraded == 0L) {
            lock.unlockRead(readForUpgrade);
            throw new IllegalStateException("upgrade failed");
        }
        try {
            System.out.println("read-to-write conversion: true");
        } finally {
            lock.unlockWrite(upgraded);
        }

        long optimisticForUpgrade = lock.tryOptimisticRead();
        long upgradedOptimistic =
            lock.tryConvertToWriteLock(optimisticForUpgrade);
        System.out.println("optimistic-to-write conversion: " +
            (upgradedOptimistic != 0L));
        if (upgradedOptimistic != 0L) {
            lock.unlockWrite(upgradedOptimistic);
        }

        boolean rejected = false;
        try {
            lock.unlockWrite(write);
        } catch (IllegalMonitorStateException expected) {
            rejected = true;
        }
        System.out.println("stale write stamp rejected: " + rejected);

        ExecutorService worker = Executors.newSingleThreadExecutor();
        CountDownLatch sampled = new CountDownLatch(1);
        CountDownLatch releaseValidation = new CountDownLatch(1);
        try {
            Future<Boolean> result = worker.submit(new Callable<Boolean>() {
                @Override
                public Boolean call() throws Exception {
                    long stamp = point.optimisticStamp();
                    sampled.countDown();
                    if (!releaseValidation.await(5, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                            "validation not released");
                    }
                    return point.validate(stamp);
                }
            });
            if (!sampled.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("sample not ready");
            }
            point.move(1.0, 0.0);
            releaseValidation.countDown();
            System.out.println("concurrent writer invalidates stamp: " +
                !result.get(5, TimeUnit.SECONDS));
        } finally {
            releaseValidation.countDown();
            worker.shutdownNow();
        }
        System.out.println("snapshot after concurrent writer: " +
            point.snapshot());
    }
}
```

Compile and run from the directory containing the file, on a JDK supporting `--release`:

```bash
javac --release 8 -encoding UTF-8 StampedLockModesDemo.java
java StampedLockModesDemo
```

On JDK 8 itself, compile with `javac -encoding UTF-8 StampedLockModesDemo.java` (without `--release`). **Exact stdout** of the program:

```text
moveIfAtOrigin first: true
moveIfAtOrigin again: false
snapshot: (3.0,4.0)
distance: 5.0
optimistic stamp available: true
validate before writer: true
validate after writer: false
snapshot after move: (4.0,5.0)
rounded distance: 6.403
write acquired: true
tryRead while writing fails: true
optimistic while writing fails: true
tryWrite while writing fails: true
read acquired: true
tryWrite while reading fails: true
write-to-read conversion: true
tryWrite under downgraded read fails: true
read-to-write conversion: true
optimistic-to-write conversion: true
stale write stamp rejected: true
concurrent writer invalidates stamp: true
snapshot after concurrent writer: (5.0,5.0)
```

### 12.1. Result explanation and testing choices

- The first `moveIfAtOrigin(3,4)` acquires a read lock and **succeeds in converting to a write lock**, so it updates the point from the origin. The second call returns `false` because the point is no longer at the origin; no second update occurs.
- `snapshot()` uses a read lock, so it reads `(3,4)` belonging to a valid state. `distance()` uses an optimistic read with validate/fallback and yields `5.0`.
- The observation stamp taken before `move(1,1)` **is valid before the write**, and becomes invalid after the write. Hence the three results `optimistic available`, `validate before writer`, and `validate after writer` are `true`, `true`, `false` respectively.
- After `move(1,1)`, the coordinates become `(4,5)` and the Euclidean distance is approximately `6.403` (rounded to three decimal places).
- While holding the write lock, attempting to acquire a read or write lock via the `try` variants returns 0, and the optimistic stamp also returns 0. The program **does not call blocking `writeLock()` again** while already holding write, to avoid blocking on itself indefinitely.
- While holding a read lock, `tryWriteLock()` cannot acquire the lock; the check does not depend on specific thread scheduling.
- `tryConvertToReadLock` downgrades a write stamp to a read stamp; while the read is still held, a new writer cannot acquire the lock via `tryWriteLock`.
- `tryConvertToWriteLock` upgrades a read stamp to a write stamp when no other readers exist. A fresh optimistic stamp is also converted to a write stamp when the lock is free.
- Attempting `unlockWrite(write)` with an **old already-released stamp** is rejected with `IllegalMonitorStateException`; the code catches the exception and prints only a boolean flag.
- In the multi-threaded test, the worker takes an optimistic stamp before signaling `sampled`, `main` performs the write afterward and only then signals `releaseValidation`. The worker validates the stamp **after the write**, so the invalid result **does not depend on random scheduling order**.
- `worker.shutdownNow()` closes the test executor. The program leaves no background threads running after completion.

## 13. When does `StampedLock` bring practical benefits?

### 13.1. Read-heavy, write-light workloads

With millions of reads of a pair of numbers and only a small fraction of writes, optimistic reads can reduce the number of read-lock acquisitions and contention among readers. However, actual benefit depends on the JVM version, core count, CPU cache, writer frequency, critical section length, and how the code is optimized.

### 13.2. Frequent writes or overly complex reads can backfire

If writers occur frequently, many optimistic copies will be invalid and must be re-read under a read lock. If a reader touches a large object graph, the risk of partially updated data may not be safely handled. A `ReentrantReadWriteLock` or an immutable snapshot can be easier to understand and more reliable.

### 13.3. Do not choose based on a simple microbenchmark alone

To compare `StampedLock` against `synchronized`, `ReentrantReadWriteLock`, or copy-on-write, measure **real workloads**: multiple read/write ratios, critical-section sizes, contention levels, p99 latency, fallback overhead, allocations, and thread counts.

JMH can be used for Java benchmarks. Do not conclude "StampedLock is always faster" from a single `System.nanoTime()` loop without contention.

## 14. Comparing `StampedLock` with alternatives

| Tool | Strengths | When it fits better |
| --- | --- | --- |
| `synchronized` | Simple, auto-releases on exiting monitor, reentrant | Small critical section, correctness matters more than optimization |
| `ReentrantLock` | Reentrant, timeout/interrupt, `Condition` | Need condition coordination and per-thread ownership |
| `ReentrantReadWriteLock` | Separates read/write, reentrant, has fairness mode | Need nested locks / clear read-write protocol |
| `StampedLock` | Read/write lock + optimistic read + mode conversion | Many short reads, few writes, simple snapshot, good benchmarks |
| `volatile`/`AtomicReference<ImmutableState>` | Simple snapshot reference read | Entire immutable state can be swapped atomically |
| `AtomicInteger`/`AtomicLong` | Single atomic variable, strong update API | Only a single value is needed |
| `LongAdder` | Good summation under contention | Statistical counters not needing per-read atomic multi-field snapshots |
| `ConcurrentHashMap` | Concurrent per-key access/updates | Key-value structured data, not a small multi-field object read together |

Do not replace `ConcurrentHashMap` with `HashMap` thinking just adding a `StampedLock` is always right: every update/iteration path, snapshot, and view-returning API must follow the same lock. For key-accessed maps, `ConcurrentHashMap` is usually the better choice.

### 14.1. An immutable snapshot can be simpler than optimistic reading

Another approach for small data:

```java
final class Coordinates {
    final double x;
    final double y;
    Coordinates(double x, double y) {
        this.x = x;
        this.y = y;
    }
}

private volatile Coordinates current = new Coordinates(0, 0);
```

This is a **class + field snippet**; the `current` field must reside in an appropriate enclosing class, not loose outside a class. If writers swap the entire object reference under a defined update protocol, readers read **one immutable reference** and use both fields belonging to the same snapshot. This avoids `validate`, though if multiple concurrent writers must update based on the previous value, use `AtomicReference.compareAndSet` or a lock to prevent lost updates. Adding `volatile` alone does not solve all multi-step updates.

## 15. API design and production maintenance

### 15.1. Encapsulate all shared state together with the lock

A good design keeps fields `private`, preventing callers from arbitrarily modifying `x/y`, and exposes `move`, `snapshot`, `distance`, and `moveIfAtOrigin` methods. Each method represents a **memory transaction** with an appropriate mode.

```text
Public API:
  move(dx,dy)          -> writeLock
  snapshot()           -> readLock
  distance()           -> optimistic + validate + fallback
  moveIfAtOrigin(x,y)  -> read -> convert write / retry
```

Using `StampedLock` requires developers to maintain a consistent contract whenever adding a new method. If a new method writes `x` without acquiring the write lock, guarantees can collapse even if all old methods are correct.

### 15.2. Avoid letting mutable objects escape the lock region

If a method under a read lock returns an internal mutable `List`, the caller may read the list **after the lock has been released** while a writer modifies it. Return an immutable copy/snapshot or keep the data in an appropriately thread-safe type. With optimistic reads, it is even more critical to avoid returning references to objects being mutated by writers.

### 15.3. Keep critical sections short

Do not perform network I/O, DB queries, sleeps, or wait on `Future.join()` while holding a write lock unless the contract truly requires it and deadlock/latency risks have been evaluated. Long locks force all read-locked readers to wait, degrading system responsiveness. Optimistic reads should be short and copy only safe fields.

### 15.4. Watch out for starvation and tail latency

Javadoc makes no fairness guarantee for `StampedLock`. If a workload has dense writers or long queues of readers, extended waiting must be measured and controlled. If deadlines matter, use timed try-lock/interruptible APIs or consider a fair lock from another mechanism; do not use unbounded busy-retry loops.

### 15.5. Serializing a lock does not preserve "locked" state

`StampedLock` is serializable per API, but upon deserialization it returns to an **initial unlocked state**. Do not use serialized stamps or serialized `StampedLock` instances as a **distributed lock** or cross-process ownership guarantee; distributed coordination requires its own mechanism.

## 16. Common mistakes and fixes

### 16.1. Optimistic read without calling `validate`

**Wrong:** `stamp = tryOptimisticRead(); a=x; b=y; return a+b;`.  
**Right:** capture into locals, call `validate(stamp)`, and fall back to a read lock when false.

### 16.2. Validating before reading

**Wrong:** validating immediately and then reading the fields.  
**Right:** obtain stamp → copy → validate → use local copies.

### 16.3. Assuming optimistic read blocks writers

**Wrong:** thinking writers cannot change data until the reader finishes.  
**Right:** optimistic mode **holds no lock**; a writer can write immediately, causing validation to return false.

### 16.4. Reading a complex object graph and only then validating

**Wrong:** calling getters or traversing a mutable array that a writer may structurally mutate, hoping `validate` afterward fixes everything.  
**Right:** use a read lock for complex operations or a safely designed immutable snapshot.

### 16.5. Calling `unlockRead` on an optimistic stamp

**Wrong:** no read lock was ever acquired; unlocking uses the wrong mode.  
**Right:** an optimistic stamp is only for `validate`/suitable conversion; never unlock it.

### 16.6. Unlocking stamp 0 or a stale stamp

**Wrong:** `tryWriteLock()==0` yet still calling `unlockWrite(0)`; or converting mode and still using the prior stamp to release.  
**Right:** only unlock when actually holding a lock; use the stamp of the current mode.

### 16.7. Missing `finally` after acquiring a lock

**Wrong:** an exception prevents the lock from being released.  
**Right:** wrap the protected region in `try/finally`.

### 16.8. Calling nested locking methods

**Wrong:** inside `writeLock`, calling a method that acquires `readLock`/`writeLock` on the same `StampedLock` as if it were reentrant.  
**Right:** extract non-locking helpers or choose a reentrant lock if actually needed.

### 16.9. Upgrading read→write by calling `writeLock` while holding read

**Wrong:** while holding a read stamp, calling `writeLock()` and expecting automatic upgrade.  
**Right:** use `tryConvertToWriteLock`; on failure release read, acquire write, and **re-check the condition**.

### 16.10. Assuming conversion never fails

**Wrong:** using a returned stamp of 0 and proceeding to modify state or unlock as write.  
**Right:** check `converted != 0L`, branch properly on failure, and keep a valid mode.

### 16.11. Only some write methods use the lock

**Wrong:** one writer mutates a field directly without taking the write lock, yet readers trust `validate`.  
**Right:** enforce the same locking protocol across all write paths.

### 16.12. Using `StampedLock` as a distributed lock

**Wrong:** serializing a stamp and sending it to another service to ensure system-wide single-writer access.  
**Right:** `StampedLock` only protects data within a single JVM/object; use an appropriate distributed coordination mechanism if needed.

### 16.13. Assuming a read lock guarantees another operation stays valid

**Wrong:** checking coordinates under a read lock, releasing it, then making a write decision elsewhere expecting state not to have changed.  
**Right:** hold the appropriate lock across the whole decision or use conditional/versioned updates.

### 16.14. Treating `try...()==0` as proof of who holds the lock

**Wrong:** inferring a specific thread owns the lock.  
**Right:** a 0 result only reflects that the attempt failed; Javadoc promises no single cause.

### 16.15. Trying to optimize before measuring

**Wrong:** replacing readable `synchronized` code with complex optimistic reads everywhere.  
**Right:** prioritize correctness, benchmark on real workloads, and optimize only when gains outweigh maintenance risk.

## 17. Testing checklist for `StampedLock` code

- [ ] Is there a test writing multiple fields and reading a snapshot from the same version?
- [ ] Is there a test where an optimistic stamp is valid when no writer runs?
- [ ] Is there a test where a writer intervenes between stamp/copy/validate causing `validate` to return false?
- [ ] Is there a test for the read-lock fallback after validation returns false?
- [ ] When a writer holds the lock, does `tryOptimisticRead` return 0 and is it never treated as a valid stamp?
- [ ] Is there a test where `tryReadLock`/`tryWriteLock` returns 0 when blocked by another lock?
- [ ] Is there a test for `tryConvertToWriteLock` succeeding and failing when another reader holds the lock?
- [ ] When conversion fails, after releasing read and acquiring write, is the data re-checked?
- [ ] After a successful conversion, do all `finally` paths release the new stamp/mode?
- [ ] Is there a test verifying exceptions inside critical sections still release the lock?
- [ ] Is there a test verifying nested helpers do not re-acquire the same lock and self-block?
- [ ] Is there a test verifying a `try...` stamp of 0 is never passed to unlock?
- [ ] Are there timeout/interrupt tests when waiting for locks if required by business rules?
- [ ] Have all writers been verified to go through the same lock?
- [ ] Have snapshots been checked not to return unprotected mutable objects?
- [ ] Have benchmarks covered multiple reader/writer ratios, p99 latency, and fallback impact?

For concurrency tests, prefer **`CountDownLatch`**, `ExecutorService`, and `Future.get(timeout, unit)` to control observation order. Using `Thread.sleep(100)` and hoping a writer runs "at the right time" makes tests flaky. For modern test suites, stress tests and appropriate race-detection tools can be added if the application carries high concurrency risk.

## 18. Decision table for real-world projects

| Problem | Recommendation | What to avoid |
| --- | --- | --- |
| Reading just two numbers `x,y`, very rare writes | `tryOptimisticRead` + locals + `validate` + fallback | Skipping validation |
| Reading a mutable list whose structure changes often | `readLock` or immutable data design | Unvalidated dereferencing |
| Updating a pair of numbers consistently | `writeLock` + `try/finally` | Locking only one field |
| Reading a snapshot that must remain stable until transaction end | Hold read lock per protocol | Optimistic read holding no lock |
| Converting conditional read to write | `tryConvertToWriteLock`; if failed, retry/recheck | Calling blocking `writeLock` while holding read |
| Releasing write lock while keeping read access | `tryConvertToReadLock` | Unlocking old write stamp after conversion |
| Switching to lock-free observation | `tryConvertToOptimisticRead` | Trying to unlock optimistic stamp |
| Acquiring lock without waiting | `tryReadLock`/`tryWriteLock` | Using blocking lock without timeout |
| Wait path needing cancellation | Interruptible or timed try-lock variants | Swallowing interrupt |
| Needing reentrancy and `Condition` | `ReentrantLock`/`ReentrantReadWriteLock` | Trying to simulate Condition with stamps |
| Needing just a counter | `AtomicLong`/`LongAdder` | Using `StampedLock` just to add 1 |
| Updating immutable state as a whole | `AtomicReference<ImmutableState>` | Inconsistent multiple mutable fields |
| Multi-key concurrent map updates | `ConcurrentHashMap` | Using `HashMap` without following lock protocol |
| Needing distributed ownership | Database/coordination service | Sending stamps over the network |
| Heavy writes, optimistic constantly invalidated | Re-benchmark; consider another read lock | Assuming optimistic is always fast |

## 19. Self-check questions and answers

**1. What modes does `StampedLock` have?**  
It has **exclusive write**, **shared read**, and **optimistic read**.

**2. Does `tryOptimisticRead()` actually acquire a read lock?**  
No. It obtains a version observation stamp; writers can still write.

**3. Why must `validate(stamp)` be called after copying fields?**  
To confirm no writer acquired a write lock between obtaining the stamp and checking; if invalid, discard the temporary data and re-read under a read lock.

**4. When does `tryOptimisticRead()` return 0?**  
When a write lock is held at the time of the attempt; `validate(0)` is always false.

**5. Does `validate(stamp) == true` block writers after the call?**  
No. It only validates the data **already copied earlier** per contract; it holds no lock for the future.

**6. Can `unlockRead(stamp)` be called after an optimistic read?**  
No. No read lock was acquired.

**7. What do `readLock()` and `writeLock()` return?**  
A `long` stamp corresponding to the acquired mode, used for unlocking/converting.

**8. What should be done when `tryWriteLock() == 0L`?**  
Do not unlock; choose retry/backoff/return per policy without over-inferring a specific cause.

**9. Is `StampedLock` reentrant?**  
No. Nested acquisition on the same lock can block on itself; design helpers or choose another reentrant lock.

**10. Does a failed `tryConvertToWriteLock` automatically release the read lock?**  
Do not assume it does. When it returns 0, the developer must handle the existing read stamp, release it per contract, and then acquire write if needed.

**11. Why must conditions be re-checked after releasing read and acquiring write?**  
Because another thread may have updated the state during the gap between the two lock acquisitions.

**12. If write→read conversion succeeds, should you call `unlockWrite(oldStamp)`?**  
No. Use the new read stamp to unlock read; the old write stamp no longer represents the current mode.

**13. Should optimistic read be used to call multiple methods on a mutating mutable object?**  
Usually no; it can throw exceptions or cause side effects before validation. Use a read lock or an immutable snapshot.

**14. Does `StampedLock` guarantee fairness?**  
No. The scheduler does not guarantee always prioritizing readers or writers.

**15. Does `StampedLock` have `Condition` and thread ownership like `ReentrantLock`?**  
No. Stamps are capabilities, not bound to an owner thread; lock views do not add `Condition` either.

**16. Does even a single writer bypassing the write lock matter?**  
Yes. It breaks the protocol and can cause optimistic validation to report true for data actually modified outside the lock.

**17. When should `AtomicReference<ImmutableState>` be chosen?**  
When state can be encapsulated into an immutable object and swapped via a single reference, making snapshot reads simpler.

**18. How does `CountDownLatch` help in the example?**  
It ensures the worker acquires the stamp before `main` updates, and the worker validates after the writer, keeping the test independent of random races.

## 20. Official API documentation and still-applicable knowledge

- [`StampedLock` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/StampedLock.html): three modes, stamp/validate, non-reentrancy, conversion, weak fairness, optimistic-read memory semantics, and the `Point` example.
- [`StampedLock` — Java 8 API](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/StampedLock.html): reference for APIs available since Java 8.
- [`ReentrantReadWriteLock` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): comparing reentrancy, read/write locking, and fairness.
- [`ReentrantLock` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): thread ownership model, `Condition`, timed/interruptible locking.
- [`AtomicReference` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): swapping immutable snapshots with CAS.
- [`ConcurrentHashMap` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent choice for key-value data.
- [`CountDownLatch` — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html): controlling timing between threads in tests.
- [OpenJDK JMH](https://openjdk.org/projects/code-tools/jmh/): benchmarks with warm-up, measurement, and forks suitable for Java.

The APIs presented here remain supported on modern JDKs; runnable code is intentionally restricted to Java 8 APIs to fit the learning module. Avoid relying on implementation details of a particular JDK instead of the public contract.
