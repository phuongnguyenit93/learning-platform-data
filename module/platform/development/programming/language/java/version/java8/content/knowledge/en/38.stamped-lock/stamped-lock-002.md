# Stamps and the Lifecycle of a Single Lock Hold in StampedLock (Java 8)

## Lesson Objectives

`StampedLock` in `java.util.concurrent.locks` provides three modes: **write lock** (exclusive write), **read lock** (shared read), and **optimistic read**. Unlike many familiar locking mechanisms, access-acquisition methods return a **`long stamp`**, and releasing or converting modes requires passing the stamp matching the current lock state.

During a single lock hold:

```java
long stamp = lock.writeLock();
try {
    // Only here may data be accessed under the write lock.
} finally {
    lock.unlockWrite(stamp);
}
```

However, not every stamp represents a lock hold. A stamp produced by `tryOptimisticRead()` is only used to **validate** a read via `validate(stamp)`; there is no read lock to unlock. Conversely, `tryWriteLock()` and `tryReadLock()` can return **0L**, meaning acquisition failed, so unlock must not be called either.

This lesson clarifies **the stamp lifecycle from acquire to release**, the three lock modes, `try...` rules, mode conversion and stamp updates, double unlock, stale stamp errors, non-reentrancy, interruption, capability-based semantics, and how to test them. All APIs mentioned belong to Java 8 and remain supported today. Six complete programs have been compiled with `javac --release 8`, run, and verified against stdout.

**Foundational takeaway:** every stamp must be used with the right **lock, mode, and lifecycle**. When a mode conversion succeeds, update the stamp; when it fails, do not lose the old stamp still held; once unlocked, never reuse the stamp.

## 1. What is a stamp?

According to the Javadoc, the state of a `StampedLock` contains a **version** and a **mode**. On acquisition, the API returns a `long` stamp used to check or control access matching that state. This is a **capability-based** mechanism: holding a valid stamp grants the capability to operate on the corresponding lock.

| Method | Result |
| --- | --- |
| `writeLock()` | Valid write stamp after acquiring write access, may block |
| `readLock()` | Valid read stamp after acquiring read access, may block |
| `tryWriteLock()` | Write stamp if successful; **0L** if not immediately available |
| `tryReadLock()` | Read stamp if successful; **0L** if not immediately available |
| `tryOptimisticRead()` | Observation stamp if no write lock is held; **0L** if a write lock is held |
| `tryConvertToWriteLock(stamp)` | New write stamp if conversion succeeds; **0L** if it fails |
| `tryConvertToReadLock(stamp)` | New read stamp if conversion succeeds; **0L** if it fails |
| `tryConvertToOptimisticRead(stamp)` | Observation stamp if conversion succeeds; **0L** if it fails |

Do not treat a stamp as a thread ID, transaction ID, secret key, business version number, or token that can be serialized to another system. Do not guess bit patterns or specific numeric values: the API only guarantees the behavior of methods accepting/returning stamps.

**A lock hold** begins when `readLock`/`writeLock` (or a try variant) returns a valid lock stamp, and ends when the corresponding `unlockRead`/`unlockWrite` succeeds or it is converted into another mode under the conversion contract.

## 2. Distinguishing read, write, and optimistic

| Mode | Access | Holds a lock? | Proper completion |
| --- | --- | --- | --- |
| Write | Exclusive with respect to participants following the lock protocol | Yes | `unlockWrite(writeStamp)` or valid conversion |
| Read | Multiple readers can be concurrent; prevents writers from acquiring write lock | Yes | `unlockRead(readStamp)` or valid conversion |
| Optimistic read | Lock-free observation, can be invalidated by writers | **No** | `validate(observationStamp)`, no unlock |

**Write lock** should be used when updating protected state. **Read lock** is used when consistent state must be read across an access region. **Optimistic read** is used for short reads where fields can be copied before validation. If the data cannot be safely read in a transiently inconsistent state (such as complex mutable structures), choose a real read lock.

`StampedLock` cannot protect code that **does not use the lock**. Fields protected by the lock should be kept `private` inside a component with clear read/write APIs. Every related access operation must follow the same protocol for the guarantees to hold.

## 3. Write stamp lifecycle

```text
writeLock()
  |
  v
valid write stamp (write hold acquired)
  |
  v
try { read/write state }
  |
  v
finally { unlockWrite(stamp) }
  |
  v
lock hold ends; old stamp no longer has release capability
```

Java 8 pattern:

```java
// Illustrative snippet inside a class with lock and count.
void add(int value) {
    long stamp = lock.writeLock();
    try {
        count += value;
    } finally {
        lock.unlockWrite(stamp);
    }
}
```

**Why `finally`?** If the update throws an exception, the lock is still released. If you forget to unlock, subsequent threads may never acquire read/write locks and the application hangs.

**Why not unlock twice?** Each hold has a single release responsibility. After the first release, the stamp no longer represents an active write hold. A second unlock call may throw `IllegalMonitorStateException`.

**Why is acquire outside `try`?** Only after acquiring the lock succeeds is there a stamp to release. Interruptible/timed try methods can fail or throw before acquisition, so you cannot blindly unlock inside `finally` around the entire acquire call.

## 4. Read stamp lifecycle

```java
// Illustrative snippet inside a class with lock and count.
int current() {
    long stamp = lock.readLock();
    try {
        return count;
    } finally {
        lock.unlockRead(stamp);
    }
}
```

Read mode grants **read access** only, not write access. If you modify a protected field while holding only a read stamp, other readers may see a half-updated state.

Do not call `unlockWrite(readStamp)` or `unlockRead(writeStamp)`. Release methods validate the mode/stamp against the state rather than performing an "unlock anything" operation at the programmer's whim.

`unlock(stamp)` can release either a read or write hold matching the stamp, which is useful when code dynamically manages modes after conversion. For code with a single fixed mode, `unlockRead`/`unlockWrite` is clearer in intent.

## 5. Java 8 Demo 1 — acquire, release, and double-unlock

The file **`BasicStampDemo.java`** demonstrates two methods using the lock properly, attempting to acquire a write lock while holding a read lock, and intentionally unlocking again with the old stamp.

```java
import java.util.concurrent.locks.*;

public class BasicStampDemo {
    static void check(boolean yes, String label) {
        if (!yes) throw new AssertionError(label);
    }

    static final class Counter {
        private final StampedLock lock = new StampedLock();
        private int value;

        void add(int delta) {
            long stamp = lock.writeLock();
            try {
                value += delta;
            } finally {
                lock.unlockWrite(stamp);
            }
        }

        int current() {
            long stamp = lock.readLock();
            try {
                return value;
            } finally {
                lock.unlockRead(stamp);
            }
        }
    }

    public static void main(String[] args) {
        Counter counter = new Counter();
        counter.add(7);
        counter.add(5);
        check(counter.current() == 12, "counter");

        StampedLock lock = new StampedLock();
        long readStamp = lock.readLock();
        boolean tryWriteFailed;
        try {
            tryWriteFailed = lock.tryWriteLock() == 0L;
        } finally {
            lock.unlockRead(readStamp);
        }

        boolean staleStampRejected = false;
        try {
            lock.unlockRead(readStamp);
        } catch (IllegalMonitorStateException ex) {
            staleStampRejected = true;
        }

        check(tryWriteFailed && staleStampRejected, "stamp lifetime");

        System.out.println("value=" + counter.current());
        System.out.println("tryWriteWhileReadIsZero=" + tryWriteFailed);
        System.out.println("doubleUnlockRejected=" + staleStampRejected);
        System.out.println("PASS");
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 BasicStampDemo.java
java BasicStampDemo
```

To ensure the code uses only Java 8 APIs on a newer JDK:

```bash
javac --release 8 -encoding UTF-8 BasicStampDemo.java
java BasicStampDemo
```

**Verified stdout:**

```text
value=12
tryWriteWhileReadIsZero=true
doubleUnlockRejected=true
PASS
```

Analysis:

- `Counter.add` acquires a write stamp and releases it in `finally` exactly once.
- `Counter.current` acquires a fresh read stamp for each read.
- `tryWriteLock()` while holding a read lock returns `0L`.
- Attempting `unlockRead(readStamp)` a second time is rejected; this error is **intentionally triggered for testing**, not for production use.
- The numeric value of the stamp is not printed because it carries no stable business meaning.

## 6. `try...Lock` and the failure-to-acquire branch

`tryReadLock()` and `tryWriteLock()` do not wait, returning **0L** when the lock cannot be acquired immediately. A lock hold lifecycle begins only with a **nonzero** stamp:

```java
// Illustrative snippet.
long stamp = lock.tryWriteLock();
if (stamp == 0L) {
    // Write lock not held; must not unlock.
} else {
    try {
        // Write lock held.
    } finally {
        lock.unlockWrite(stamp);
    }
}
```

Timed variant:

```java
// Inside a method that throws InterruptedException.
long stamp = lock.tryReadLock(100, TimeUnit.MILLISECONDS);
if (stamp == 0L) {
    // Could not acquire read access before deadline.
    return;
}
try {
    // Read state.
} finally {
    lock.unlockRead(stamp);
}
```

`tryReadLock(long, TimeUnit)` and `tryWriteLock(long, TimeUnit)` can throw `InterruptedException`. If interrupted **before acquisition succeeds**, there is no new stamp to unlock.

**Do not over-infer the cause from 0L:** `try` operations are best-effort. 0 only indicates that the immediate attempt or conversion failed under those conditions; it does not prove which thread holds the lock or that a subsequent attempt will also fail.

### Zero value with optimistic read

`tryOptimisticRead()` returns 0 when a write lock is held. `validate(0L)` always returns false. Stamp 0 is not a read stamp, and there is no valid `unlockRead(0L)` call.

## 7. Lock-free optimistic stamp: copy then validate

For compact data, optimistic reading can be attempted:

```java
// Snippet inside a Point class with fields x, y, lock.
double distance() {
    long stamp = lock.tryOptimisticRead();
    double localX = x, localY = y;

    if (!lock.validate(stamp)) {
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
```

Flow:

1. Obtain an observation stamp, **without holding a read lock**.
2. Copy the necessary fields into local variables.
3. Validate after copying.
4. If validation succeeds, use the copies.
5. If it fails, acquire a real read lock, copy again, release the read stamp in `finally`, and then compute.

Never call `unlockRead` on an optimistic stamp. It was never a read hold.

**Why must `validate` come after copying?** If you validate first, a writer could modify the data **after** validation but **before** you read the fields. Only validating after all necessary fields have been read checks whether the completed read is valid.

**Important limitation:** optimistic reads can observe fields in transiently inconsistent states before validation. Do not call methods with side effects or traverse mutable data that might throw exceptions or touch inconsistent state before validation. For arrays, linked structures, or objects with complex invariants, using a real read lock or publishing an immutable snapshot may be more suitable.

## 8. Java 8 Demo 2 — validating an old stamp after a writer

The file **`OptimisticReadDemo.java`** verifies a valid optimistic read, a writer invalidating the old stamp, and the case where a write lock causes `tryOptimisticRead` to return 0.

```java
import java.util.concurrent.locks.*;

public class OptimisticReadDemo {
    static void check(boolean yes, String label) {
        if (!yes) throw new AssertionError(label);
    }

    static final class Point {
        final StampedLock lock = new StampedLock();
        double x = 3.0, y = 4.0;

        double distance() {
            long stamp = lock.tryOptimisticRead();
            double localX = x, localY = y;

            if (!lock.validate(stamp)) {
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

        void moveTo(double nextX, double nextY) {
            long stamp = lock.writeLock();
            try {
                x = nextX;
                y = nextY;
            } finally {
                lock.unlockWrite(stamp);
            }
        }
    }

    public static void main(String[] args) {
        Point point = new Point();

        long oldStamp = point.lock.tryOptimisticRead();
        double startDistance = point.distance();
        boolean initiallyValid = point.lock.validate(oldStamp);

        point.moveTo(6.0, 8.0);

        boolean oldValid = point.lock.validate(oldStamp);
        double currentDistance = point.distance();

        long writeStamp = point.lock.writeLock();
        boolean zeroDuringWrite, zeroValid;
        try {
            long impossibleOptimistic = point.lock.tryOptimisticRead();
            zeroDuringWrite = impossibleOptimistic == 0L;
            zeroValid = point.lock.validate(impossibleOptimistic);
        } finally {
            point.lock.unlockWrite(writeStamp);
        }

        check(startDistance == 5.0 && initiallyValid, "initial");
        check(!oldValid && currentDistance == 10.0, "updated");
        check(zeroDuringWrite && !zeroValid, "zero stamp");

        System.out.println("initialDistance=" + startDistance);
        System.out.println("initialStampValid=" + initiallyValid);
        System.out.println("oldStampValidAfterWrite=" + oldValid);
        System.out.println("currentDistance=" + currentDistance);
        System.out.println("optimisticStampZeroDuringWrite=" + zeroDuringWrite);
        System.out.println("validateZero=" + zeroValid);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 OptimisticReadDemo.java
java OptimisticReadDemo
```

**Verified stdout:**

```text
initialDistance=5.0
initialStampValid=true
oldStampValidAfterWrite=false
currentDistance=10.0
optimisticStampZeroDuringWrite=true
validateZero=false
PASS
```

Before the update, `Point` (3,4) has distance 5.0. After `writeLock` updates `Point` to (6,8), the old observation stamp is no longer valid and the new distance is 10.0. While the write lock is held, the optimistic stamp receives `0L` and `validate` returns `false`.

Javadoc notes that stamps use a finite representation and may eventually wrap around after very long periods of operation. Therefore, a stamp is not a durable version ID to cache or send to another service. Keep a stamp's lifetime **short within a single access**.

## 9. `tryConvertToWriteLock`: updating the stamp on success

`tryConvertToWriteLock(stamp)` can attempt conversion from:

- Write to write (already holds matching write, returns stamp).
- Read to write if conditions permit, e.g., no other readers.
- Optimistic to write if the write lock is immediately available.

On success, it returns a **valid write stamp**. When converting from read to write, the old read hold is transferred/released as part of the operation, so **do not call `unlockRead` with the old stamp**.

Pattern:

```java
// Illustrative: stamp is currently a valid read stamp.
long candidate = lock.tryConvertToWriteLock(stamp);
if (candidate != 0L) {
    stamp = candidate; // now represents a write hold
    // Authorized to update state.
}
```

**Do not numerically compare a read stamp and a write stamp to deduce whether mode conversion occurred.** Rely only on the contract: a nonzero return value means conversion succeeded, and use the returned stamp for the new mode.

### Failed conversion: an easy way to leak a read lock

The following snippet is **wrong**:

```java
// Wrong: if convert returns 0, the old read stamp is lost.
stamp = lock.tryConvertToWriteLock(stamp);
```

Because if conversion fails, `stamp` is overwritten with 0 even though you still hold the read lock. Then `finally` cannot unlock the original read stamp properly; other writers may get stuck.

Fix with a temporary variable:

```java
long candidate = lock.tryConvertToWriteLock(stamp);
if (candidate != 0L) {
    stamp = candidate;
} else {
    // The old read stamp must still be kept/released.
}
```

When it fails, do not call blocking `writeLock()` **while still holding the read lock** expecting it to auto-upgrade. `StampedLock` is **not reentrant**, risking indefinite self-blocking. If fallback is needed, release the read lock, acquire a new write lock, and **re-check conditions** since state may have changed during the unlocked gap.

## 10. `tryConvertToReadLock` and `tryConvertToOptimisticRead`

`tryConvertToReadLock(stamp)` can:

- Convert write→read (*downgrade*) and release write mode.
- Keep read mode if the input is already a valid read stamp.
- Convert optimistic→read if a read lock can be acquired immediately.

`tryConvertToOptimisticRead(stamp)` can:

- Convert write→optimistic, **releasing the write hold**.
- Convert read→optimistic, **releasing the read hold**.
- Return a valid observation stamp when the input is already optimistic.
- Return 0 if conversion cannot be performed per contract.

After converting read/write→optimistic, **there is no longer any lock hold to unlock**. The new optimistic stamp only needs `validate` if used to check a read. This is an important difference from a write→read downgrade, which still retains a read hold that must be unlocked.

### Managing a single stamp variable across modes

In code with conversions, you might see:

```java
long stamp = lock.readLock();
try {
    long ws = lock.tryConvertToWriteLock(stamp);
    if (ws != 0L) {
        stamp = ws;
        // write mode.
    }
} finally {
    lock.unlock(stamp); // only when stamp is currently a valid read/write hold
}
```

**Do not pass an optimistic stamp into `finally` calling `unlock(stamp)`.** Design cleanup around actual mode/ownership. If converting to optimistic succeeds, you must record that the read/write hold has been released.

## 11. Java 8 Demo 3 — read → write → read → optimistic

The file **`ConversionLifecycleDemo.java`** verifies the complete successful conversion chain. On each transition, the current stamp is updated. On the final conversion to optimistic, the stamp variable representing *the lock hold needing unlock* is set to 0.

```java
import java.util.concurrent.locks.*;

public class ConversionLifecycleDemo {
    static void check(boolean yes, String label) {
        if (!yes) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        StampedLock lock = new StampedLock();
        int[] value = {3};

        long stamp = lock.readLock();
        boolean upgraded = false, downgraded = false;
        boolean releasedToOptimistic = false;
        long observation = 0L;

        try {
            long writeStamp = lock.tryConvertToWriteLock(stamp);
            check(writeStamp != 0L, "single reader can upgrade");
            stamp = writeStamp;
            upgraded = true;
            value[0] += 4;

            long readStamp = lock.tryConvertToReadLock(stamp);
            check(readStamp != 0L, "write to read");
            stamp = readStamp;
            downgraded = true;
            check(value[0] == 7, "read under downgraded lock");

            observation = lock.tryConvertToOptimisticRead(stamp);
            check(observation != 0L, "read to optimistic");
            stamp = 0L; // old read lock already released
            releasedToOptimistic = true;
        } finally {
            if (stamp != 0L) lock.unlock(stamp);
        }

        boolean observationValid = lock.validate(observation);
        boolean lockFree = !lock.isReadLocked() && !lock.isWriteLocked();
        check(observationValid && lockFree, "optimistic state");

        System.out.println("upgradedToWrite=" + upgraded);
        System.out.println("downgradedToRead=" + downgraded);
        System.out.println("convertedToOptimistic=" + releasedToOptimistic);
        System.out.println("optimisticValidated=" + observationValid);
        System.out.println("lockFree=" + lockFree);
        System.out.println("value=" + value[0]);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 ConversionLifecycleDemo.java
java ConversionLifecycleDemo
```

**Verified stdout:**

```text
upgradedToWrite=true
downgradedToRead=true
convertedToOptimistic=true
optimisticValidated=true
lockFree=true
value=7
PASS
```

Explanation:

1. Acquire a read hold.
2. Convert to a write hold, replacing the read stamp with the write stamp.
3. Update from 3 to 7.
4. Downgrade write→read, continuing to hold a read hold.
5. Convert read→optimistic, releasing the read hold. `observation` holds the optimistic stamp to validate.
6. `stamp=0L` in the demo is a **local convention indicating no hold remains to unlock in `finally`**, not the stamp returned by conversion; the real optimistic stamp is `observation`.
7. No writer intervened, so `validate` returns true. Everything holds in a single-threaded fixture; under concurrency, conversion can fail and must be handled.

## 12. With multiple readers: read-to-write conversion can fail

When multiple concurrent read holds exist, one reader usually cannot become an exclusive writer via immediate conversion. `tryConvertToWriteLock` returns 0 without completing a mode switch.

Consequences:

- Do not mutate state without actually holding a write stamp.
- Do not discard the current read stamp.
- If you no longer need the read hold, call `unlockRead(readStamp)` exactly once.
- If you still need to write, acquire a new write lock and **re-check the condition** after gaining write access.
- Do not wait on `writeLock()` while still holding a read hold, as you may block yourself.

Real-world example: multiple threads concurrently read an "uninitialized" state and one wants to initialize it. After releasing read and acquiring write, another thread may have already finished initializing. Therefore, the "uninitialized" condition must be **re-checked under the write lock** to avoid double initialization or overwriting values.

## 13. Java 8 Demo 4 — conversion returns 0 and original read stamp is released

The file **`FailedConversionDemo.java`** coordinates two readers using `CountDownLatch` to produce a conversion failure deterministically.

```java
import java.util.concurrent.*;
import java.util.concurrent.locks.*;
import java.util.concurrent.atomic.*;

public class FailedConversionDemo {
    static void check(boolean yes, String label) {
        if (!yes) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        StampedLock lock = new StampedLock();
        CountDownLatch otherHasRead = new CountDownLatch(1);
        CountDownLatch releaseOther = new CountDownLatch(1);
        AtomicBoolean otherReleased = new AtomicBoolean(false);

        Thread other = new Thread(() -> {
            long stamp = lock.readLock();
            try {
                otherHasRead.countDown();
                try {
                    releaseOther.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw new AssertionError(ex);
                }
            } finally {
                lock.unlockRead(stamp);
                otherReleased.set(true);
            }
        }, "other-reader");

        other.start();
        otherHasRead.await();

        long stamp = lock.readLock();
        boolean conversionFailed;
        boolean oldReadReleased = false;
        try {
            conversionFailed =
                lock.tryConvertToWriteLock(stamp) == 0L;
        } finally {
            lock.unlockRead(stamp);
            oldReadReleased = true;
        }

        releaseOther.countDown();
        other.join();

        long writeStamp = lock.tryWriteLock();
        boolean newWriteAcquired = writeStamp != 0L;
        if (newWriteAcquired) lock.unlockWrite(writeStamp);

        check(conversionFailed && oldReadReleased
              && otherReleased.get() && newWriteAcquired,
              "failed upgrade");

        System.out.println(
            "upgradeReturnedZero=" + conversionFailed);
        System.out.println(
            "originalReadReleased=" + oldReadReleased);
        System.out.println(
            "otherReadReleased=" + otherReleased.get());
        System.out.println(
            "newWriteAcquired=" + newWriteAcquired);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 FailedConversionDemo.java
java FailedConversionDemo
```

**Verified stdout:**

```text
upgradeReturnedZero=true
originalReadReleased=true
otherReadReleased=true
newWriteAcquired=true
PASS
```

The demo shows that when another reader is present, read→write conversion returns 0; the original read stamp **is still released** via `unlockRead`. After both readers release, a new write lock can be acquired. This is not evidence that conversion "lost the read lock"; the read hold persists until the code explicitly releases it.

## 14. Interruption and timeouts in the acquisition lifecycle

In addition to standard blocking methods, Java 8 provides:

- `readLockInterruptibly()`.
- `writeLockInterruptibly()`.
- `tryReadLock(long, TimeUnit)`.
- `tryWriteLock(long, TimeUnit)`.

These variants can throw `InterruptedException` if the waiting thread is interrupted. If no stamp was successfully returned, **no new lock hold exists**.

**Do not confuse `StampedLock.readLock()` with an interrupt-responsive method like the interruptible variant.** Standard blocking methods do not declare `InterruptedException`. If the system requires request cancellation or shutdown responsiveness, choose the appropriate API and handle the interrupt flag/exception according to the service contract.

### Non-reentrant

`StampedLock` is **not reentrant**. The following code risks self-deadlock:

```java
// Pseudocode: intentionally illustrates an error.
void outer() {
    long stamp = lock.writeLock();
    try {
        inner(); // inner also calls writeLock() on the same StampedLock.
    } finally {
        lock.unlockWrite(stamp);
    }
}
```

A thread holding a write lock gets no special privilege to re-acquire the same write lock simply because it is the same thread. A helper called inside a critical section should operate on state **without re-acquiring the lock**, or must have a clear internal handoff contract. Nested read acquisitions should also not rely on an assumption of reentrancy.

## 15. Java 8 Demo 5 — `tryLock` with a writer present and `readLockInterruptibly`

The file **`TryAndInterruptDemo.java`** holds a write lock, verifies that other acquisition attempts return 0, and demonstrates interruption of a waiting reader.

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.concurrent.locks.*;

public class TryAndInterruptDemo {
    static void check(boolean yes, String label) {
        if (!yes) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        StampedLock lock = new StampedLock();
        long writeStamp = lock.writeLock();

        boolean tryReadZero, tryWriteZero, timedTryReadZero;
        AtomicBoolean interrupted = new AtomicBoolean(false);
        Thread waiter = null;

        try {
            tryReadZero = lock.tryReadLock() == 0L;
            tryWriteZero = lock.tryWriteLock() == 0L;
            timedTryReadZero =
                lock.tryReadLock(0, TimeUnit.MILLISECONDS) == 0L;

            CountDownLatch waiting = new CountDownLatch(1);
            waiter = new Thread(() -> {
                waiting.countDown();
                try {
                    long readStamp = lock.readLockInterruptibly();
                    try {
                        throw new AssertionError("must be interrupted");
                    } finally {
                        lock.unlockRead(readStamp);
                    }
                } catch (InterruptedException expected) {
                    interrupted.set(true);
                }
            }, "interruptible-reader");

            waiter.start();
            waiting.await();
            waiter.interrupt();
            waiter.join();
        } finally {
            lock.unlockWrite(writeStamp);
        }

        check(tryReadZero && tryWriteZero && timedTryReadZero,
              "try methods fail under write");
        check(interrupted.get(),
              "interruptible read responds");

        System.out.println("tryReadZero=" + tryReadZero);
        System.out.println("tryWriteZero=" + tryWriteZero);
        System.out.println(
            "timedTryReadZero=" + timedTryReadZero);
        System.out.println(
            "readInterruptObserved=" + interrupted.get());
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 TryAndInterruptDemo.java
java TryAndInterruptDemo
```

**Verified stdout:**

```text
tryReadZero=true
tryWriteZero=true
timedTryReadZero=true
readInterruptObserved=true
PASS
```

**Explanation:** the `try` calls cannot acquire access while a writer holds the lock, so they return 0. The reader waiting via the interruptible method is interrupted, and the code records `InterruptedException`. Only the branch **that actually obtained a read stamp** has a `finally unlockRead`. The initial write stamp is still released in `main`'s `finally`.

## 16. Capability-based: stamps do not enforce per-thread ownership

An important point: `StampedLock` **does not bind release rights to an owning thread** like `synchronized` or `ReentrantLock`. It uses a **valid stamp and lock state** to validate unlocking. Therefore, another thread can use a valid stamp passed from the original thread to release the lock.

This **does not mean you should share stamps**. If another thread unlocks prematurely while the original thread is still modifying data, invariants can be broken. The design rule is to keep stamps private/local and have a single clearly responsible scope manage acquire–release.

Stamps are also neither credentials nor durable version IDs; finite values may wrap around after very long operation, and `StampedLock` is not suitable for remote locking.

## 17. Java 8 Demo 6 — releasing from another thread

The file **`StampCapabilityDemo.java`** intentionally performs a cross-thread release **solely to verify the capability-based mechanism**. Do not copy this stamp-passing pattern into production code without a dedicated ownership protocol.

```java
import java.util.concurrent.atomic.*;
import java.util.concurrent.locks.*;

public class StampCapabilityDemo {
    static void check(boolean yes, String label) {
        if (!yes) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        StampedLock lock = new StampedLock();
        long stamp = lock.readLock();

        AtomicBoolean releasedByOtherThread =
            new AtomicBoolean(false);

        Thread other = new Thread(() -> {
            lock.unlockRead(stamp);
            releasedByOtherThread.set(true);
        }, "receiver-of-stamp");

        other.start();
        other.join();

        boolean afterReleaseFree = !lock.isReadLocked();
        boolean reusedRejected = false;
        try {
            lock.unlockRead(stamp);
        } catch (IllegalMonitorStateException expected) {
            reusedRejected = true;
        }

        long writeStamp = lock.tryWriteLock();
        boolean writeAcquired = writeStamp != 0L;
        if (writeAcquired) lock.unlockWrite(writeStamp);

        check(releasedByOtherThread.get() && afterReleaseFree,
              "stamp permits cross-thread release");
        check(reusedRejected && writeAcquired,
              "old stamp is invalid");

        System.out.println(
            "otherThreadReleasedReadLock=" +
                releasedByOtherThread.get());
        System.out.println("readLockFree=" + afterReleaseFree);
        System.out.println("staleStampRejected=" + reusedRejected);
        System.out.println("newWriteAcquired=" + writeAcquired);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 StampCapabilityDemo.java
java StampCapabilityDemo
```

**Verified stdout:**

```text
otherThreadReleasedReadLock=true
readLockFree=true
staleStampRejected=true
newWriteAcquired=true
PASS
```

Reading the result: another thread can use a matching stamp to release a read hold; the old stamp can no longer be used to release again. Acquiring a new write lock afterward confirms the read hold has ended. This is a **warning about ownership**, not a recommendation for threads to send stamps to one another over a message queue.

## 18. `IllegalMonitorStateException` and common release mistakes

`unlockRead(stamp)`, `unlockWrite(stamp)`, and `unlock(stamp)` can throw `IllegalMonitorStateException` if the stamp does not match the lock state. Typical causes:

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Unlocking the same hold twice | Stale stamp rejected | Unlock exactly once |
| `unlockWrite(readStamp)` | Wrong mode | Use `unlockRead` |
| `unlockRead(writeStamp)` | Wrong mode | Use `unlockWrite` |
| `unlockRead(optimisticStamp)` | Optimistic holds no read lock | Only call `validate` |
| `unlockWrite(0L)` | No write access was acquired | Check nonzero first |
| Unlocking with a stamp from another `StampedLock` | Stamp does not match state | Do not share stamps across locks |
| Using old stamp after successful conversion | Mode/hold has transitioned | Use the new stamp |
| Overwriting read stamp with 0 after failed conversion | Read hold leaked | Preserve old stamp until release |
| Passing stamp to another thread uncontrolled | Premature release or double unlock | Keep clear ownership |
| Exiting method without `finally` | Lock may leak | Always use `finally` |

Do not catch `IllegalMonitorStateException` and **ignore it** as if it were harmless. It usually indicates a broken locking protocol. If `finally` throws because of a wrong stamp while `try` already threw an exception, the unlock exception can mask the original root cause, making debugging harder.

### Things NOT to do with a stamp

- Do not print/log a stamp as a transaction ID for lookup purposes.
- Do not store a stamp in a database or send it to another service.
- Do not deduce modes via bit manipulation or order stamps numerically.
- Do not use `isReadLocked()` or `isWriteLocked()` as a substitute for acquisition; the state can change immediately after checking.
- Do not call `unlockRead/Write` after acquisition returns 0 or throws `InterruptedException`.
- There is no "unlock all" from a single stamp. Release each specific hold properly.
- Do not use an optimistic stamp for write access.

## 19. Snapshots and data consistency

Within the same `StampedLock`, when code uses read/write locks properly, a locked reader will not observe state mid-update by a write-locked writer. With optimistic reads, a reader can see intermediate state **before validation**. Therefore:

- Copy primitive fields into local variables, and validate afterward.
- When `validate` is false, re-read under a read lock.
- Do not perform I/O, publish values, or trigger side effects using unvalidated optimistic data.
- If using mutable arrays/linked structures that could throw exceptions before validation, do not apply optimistic reads blindly.
- An atomically published immutable aggregate may be an easier-to-get-right choice for complex data.

**`StampedLock` is not a database transaction.** A critical section does not automatically roll back mutations if an exception occurs midway, provides no durability across process crashes, and does not provide distributed locking across JVMs. If you need atomic commits across multiple records with persistence, choose a transaction mechanism appropriate for the datastore.

## 20. Component design and tool selection

A safe structure typically looks like:

```text
Component
  private final StampedLock lock
  private protected fields

  writeMethod()
    writeLock -> try update -> finally unlockWrite

  readMethod()
    readLock -> try copy -> finally unlockRead

  optimisticMethod()
    tryOptimisticRead -> copy -> validate
      if invalid: readLock -> copy -> unlockRead
```

Avoid exposing the lock or stamps outside the component. If a helper is called while already holding the lock, that helper **must not re-acquire the `StampedLock`**, because it is non-reentrant. If mode conversion is required, manage the stamp variable and cleanup branches explicitly.

`StampedLock` does not directly implement `Lock` or `ReadWriteLock`. It provides `asReadLock()`, `asWriteLock()`, and `asReadWriteLock()` views when an application needs those interfaces, but views do not remove non-reentrancy and do not turn optimistic mode into a `Lock` interface.

`StampedLock` also does not guarantee consistent reader/writer priority scheduling or strict fairness. Optimistic read paths can reduce contention for short-read, write-light workloads, but also carry validation/fallback costs. Benchmark your actual needs; if a component does not need optimistic reads or conversion, `synchronized` or `ReentrantReadWriteLock` can sometimes be simpler and easier to maintain.

## 21. Test matrix for stamp lifecycle correctness

| Test case | Expectation |
| --- | --- |
| Write acquire then release in `finally` | Write hold terminates |
| Read acquire then release in `finally` | Read hold terminates |
| Try write while read lock held | Returns `0L` |
| Try read while write lock held | Returns `0L` |
| Timed try read fails to acquire lock | Returns `0L` or interrupts per contract |
| Double unlock with same stamp | `IllegalMonitorStateException` |
| Unlock with wrong mode | `IllegalMonitorStateException` |
| Optimistic stamp while writer holds lock | `0L` |
| `validate(0L)` | `false` |
| Optimistic stamp after a new write lock | `validate` returns `false` |
| Optimistic stamp without writer interference | `validate` can return `true` |
| Read→write conversion with one reader | Can succeed |
| Read→write conversion with another reader | Can return `0L` |
| Failed conversion | Old read stamp still needs handling |
| Successful conversion | Update stamp and do not unlock old mode |
| Convert write→read | Obtain valid read hold |
| Convert read→optimistic | Old read hold is released |
| Waiting interruptible read | Interrupted and throws `InterruptedException` |
| Nested `writeLock` on same `StampedLock` | Must not be assumed reentrant |
| Cross-thread release with valid stamp | Can succeed; ownership risk |
| Callback throws inside lock region | `finally` still releases |
| Writer intervenes between optimistic fields | `validate` invalid, fallback runs |
| Complex mutable snapshot | Use read lock or immutable snapshot |
| Read-heavy benchmark | Measure throughput, latency, fallback count |
| Fairness under contention | Do not assume lock acquisition order |

### How to write reliable concurrency tests

Use `CountDownLatch` or appropriate synchronization primitives to establish execution order instead of guessing with `Thread.sleep`. Test success paths, timeouts, interruption, conversion failures, exceptions inside critical sections, and verify no lock holds remain after cleanup. Do not just assert "no error thrown"; assert state results and invariants.

## 22. Exercises with answers

**Exercise 1 — unlocking exactly once.**  
You call `writeLock()`, then update two fields. If the second field throws an exception, what should you do?  
**Answer:** use `finally { unlockWrite(stamp); }`. Do not unlock twice or ignore unlock failures.

**Exercise 2 — `try` returning 0.**  
`tryReadLock()` returns `0L`; what cleanup is needed?  
**Answer:** there is no lock hold, so do not call `unlockRead`.

**Exercise 3 — optimistic.**  
You read `x`, `validate` returns true, and then you read `y`. Is the read fully validated?  
**Answer:** no. Both `x` and `y` must be copied before `validate`; a writer can change state after `validate`.

**Exercise 4 — successful conversion.**  
Convert read→write; `writeStamp` is nonzero. Should you call `unlockRead` with the old `readStamp`?  
**Answer:** no. The old mode has been converted; release only the write hold using the current valid stamp.

**Exercise 5 — failed conversion.**  
`tryConvertToWriteLock(readStamp)` returns 0. Should you assign `readStamp = 0`?  
**Answer:** no; you would lose the token needed to `unlockRead`. Keep the read stamp, release it when appropriate, and re-acquire write if needed.

**Exercise 6 — stale condition.**  
You check a field under a read lock, release read, then acquire write. Can you rely directly on the previously checked condition?  
**Answer:** no. You must re-check under the write lock because state can change while no lock is held.

**Exercise 7 — non-reentrant.**  
A helper calls `writeLock` while the caller already holds `writeLock` on the same `StampedLock`. Is there a problem?  
**Answer:** it can self-deadlock. Extract a non-locking helper and acquire the lock at the outer API boundary.

**Exercise 8 — stamps and threads.**  
Thread B receives a valid read stamp passed from A. Will the lock always reject B unlocking because B did not acquire it?  
**Answer:** no. `StampedLock` is capability-based, not per-thread owned; avoid passing stamps casually.

**Exercise 9 — interruption required.**  
A thread waits for a read lock and must respond when cancelled. Which API should it use?  
**Answer:** `readLockInterruptibly()` or `tryReadLock(timeout,unit)`; if `InterruptedException` is thrown before acquisition, do not unlock.

**Exercise 10 — mutating array data.**  
An optimistic read traverses an array while a writer can alter its structure mid-read. Is `validate` at the end safe enough?  
**Answer:** not necessarily; before validation it may read inconsistent data or throw an exception. Use a read lock or an immutable snapshot.

**Exercise 11 — stamp as a transaction ID.**  
Should you serialize a stamp into a database for another request to continue using?  
**Answer:** no, a stamp is bound only to local `StampedLock` state, not a transaction ID or remote lease.

**Exercise 12 — fairness.**  
Is `StampedLock` guaranteed to prioritize a waiting writer ahead of all new readers?  
**Answer:** no. There is no consistent reader/writer priority policy guaranteed as an absolute rule.

## 23. Self-assessment questions

**1.** How many modes does `StampedLock` support? — Three: write, read, optimistic.

**2.** What is the data type of a stamp? — `long`.

**3.** When must `unlockRead` be called? — When an actual read hold was acquired, using the matching stamp, typically in `finally`.

**4.** Does an optimistic stamp need to be unlocked? — No; just call `validate` after reading.

**5.** What does a value of 0 from `tryWriteLock` mean? — The write lock was not acquired on that attempt; there is no hold to release.

**6.** What does `validate(0L)` return? — `false`.

**7.** Can a stamp be reused after unlocking? — Not for the hold that has ended.

**8.** What does a successful conversion require? — Updating the stamp and cleanup according to the new mode.

**9.** What does a failed conversion require? — Retaining the existing stamp without losing cleanup capability.

**10.** Is `StampedLock` reentrant? — No.

**11.** Does it bind ownership to a thread? — Not like a monitor or reentrant lock; a stamp is a capability.

**12.** Should `StampedLock` be used for cross-database transactions? — No; it only synchronizes state within a single JVM.

**13.** What is the risk of optimistic reads? — Data observed before validation may be inconsistent.

**14.** Why test with latches instead of `sleep`? — Latches control interleaving, making tests less dependent on scheduling.

**15.** Which APIs are used when interruption is needed? — The interruptible or timed try variants.

**16.** Why shouldn't stamps be printed as business identifiers? — They have no durable ID/version semantics.

## Official Documentation

- [Java SE 8 — StampedLock](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/StampedLock.html): three modes, stamp, tryAcquire, validate, unlock, conversion, non-reentrancy.
- [Java SE 26 — StampedLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/StampedLock.html): confirms the API remains current.
- [Java SE 8 — Lock](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/Lock.html): lock contract and interruptible methods.
- [Java SE 8 — ReentrantReadWriteLock](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/ReentrantReadWriteLock.html): alternative for comparison.
- [Java SE 8 — CountDownLatch](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CountDownLatch.html): testing thread ordering.
- [Java SE 8 — TimeUnit](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/TimeUnit.html): timeout units for `tryLock`.
- [Java SE 8 — IllegalMonitorStateException](https://docs.oracle.com/javase/8/docs/api/java/lang/IllegalMonitorStateException.html): error when unlocking in an invalid state.

**Final takeaway:** read/write stamps must have a clear lifecycle of **acquire → `try` use → `finally` unlock exactly once**; an optimistic stamp is only a **validation token** holding no lock. When conversion succeeds, replace the stamp with the new mode's token; when conversion fails, do not lose the old stamp. Never use a released stamp, never treat 0 as a hold, never nest acquisitions on the same `StampedLock` because it is non-reentrant, and never treat a stamp as thread-bound ownership or a transaction.
