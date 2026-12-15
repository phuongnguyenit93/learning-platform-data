# `tryConvertToWriteLock` and Mode Conversion with `StampedLock` in Java

`java.util.concurrent.locks.StampedLock` supports three modes for accessing shared data: **exclusive write lock**, **shared read lock**, and **optimistic read**. The methods `tryConvertToWriteLock`, `tryConvertToReadLock`, and `tryConvertToOptimisticRead` allow **attempting to convert between these modes**, sometimes without releasing one lock and acquiring another. This is a valuable benefit when an operation normally starts by reading but needs to modify state if a condition holds.

However, mode conversion is not a guaranteed lock upgrade operation. `tryConvertToWriteLock(stamp)` succeeds only if the stamp matches and **write access can be acquired immediately at the moment of the attempt**. The method returns `0L` if it cannot convert. When conversion fails, you must properly handle the **old stamp**, lock release/retention, and **re-reading the business condition** if the read lock must be released before requesting a write lock.

This lesson explains the semantics of the three modes, the conversion matrix, success/failure conditions, stamp lifecycles, how to write safe fallbacks, deadlock risks because `StampedLock` is **non-reentrant**, using optimistic reads and `validate`, downgrades, contention cases, deterministic tests with latches, and a Java 17+ example with verified stdout. The APIs used **remain supported in current Java**; the lesson does not rely on legacy implementation assumptions or outdated techniques.

## 1. What is `StampedLock` and why convert modes?

A `StampedLock` instance manages an access version and mode. The caller obtains a **`long` stamp** from a lock acquisition or optimistic read, then uses that stamp to convert modes, validate, or release the lock.

~~~java
StampedLock lock = new StampedLock();

long stamp = lock.readLock();
try {
    // Read state protected by the read lock.
} finally {
    lock.unlockRead(stamp);
}
~~~

This snippet requires `import java.util.concurrent.locks.StampedLock;`. `readLock()` can block while a writer is active. Similarly, `writeLock()` returns a write stamp for exclusive write access.

If you only need to read state, a read lock suffices. If you want to "read stock quantity and decrement by one if available", you need to **check a condition then write**, while ensuring the condition is checked under appropriate lock protection. Reading then releasing read, and afterward requesting write to update creates a **gap** where another thread can modify the data. `tryConvertToWriteLock` can avoid this gap when mode conversion succeeds.

### 1.1. Three modes

| Mode | How acquired | Rights and restrictions |
|---|---|---|
| Write lock | `writeLock()` or `tryWriteLock()` | Single exclusive writer; no concurrent read locks |
| Read lock | `readLock()` or `tryReadLock()` | Multiple readers can hold the lock concurrently; must not modify protected state |
| Optimistic read | `tryOptimisticRead()` | Does not actually lock out readers/writers; requires `validate(stamp)` after copying fields |
| Unlocked | After unlocking or converting to optimistic | Must not read/write state as if holding a lock |

**An optimistic read is not an actual read lock.** It only provides the ability to check afterward whether a writer appeared during the observation window. While copying fields, a writer **can still modify the data**, so temporarily read values may be inconsistent. Proper usage: copy simple fields into local variables, call `validate`, and if false, fall back to a read lock and re-read.

### 1.2. A stamp is not a boolean or thread ID

`readLock` and `writeLock` return a nonzero (`!= 0L`) stamp when a lock is acquired. Methods `tryReadLock`/`tryWriteLock` can return `0L` if access cannot be obtained. `tryOptimisticRead()` returns a nonzero observation stamp if no write lock is held at that moment, or 0 when a stamp cannot be obtained.

- A stamp is a **capability** bound to the specific state of **that exact `StampedLock` instance**.
- A stamp is neither a thread name nor a security token to pass between services.
- Never hardcode or interpret stamp bits: use the official APIs.
- When mode conversion succeeds, **the newly returned stamp is the handle to use going forward**.
- Never use an already-released stamp to unlock again.

`StampedLock` does not bind ownership to a thread like many other locks; a valid stamp can technically be handed to another thread by design, though this complicates lifecycle management. For most application code, keep acquisition, conversion, and release within a single clear scope.

## 2. `tryConvertToWriteLock(long stamp)`: core contract

Method:

~~~java
long writeStamp = lock.tryConvertToWriteLock(stamp);
~~~

If the lock state matches the provided stamp, it attempts to perform one of these operations atomically:

1. **Stamp is already a valid write lock:** returns that write stamp.
2. **Stamp is a valid read lock:** when the write lock is available, it **releases the corresponding read lock and switches to a write lock** in one atomic operation.
3. **Stamp is a valid optimistic read:** attempts to acquire the write lock immediately if available.
4. **All other cases:** returns `0L`.

The word **try** is crucial: the method **does not wait** for other readers to release or another writer to finish. If conversion is not possible, it returns zero so the caller can decide how to proceed.

### 2.1. Why can read → write fail?

A read lock allows multiple readers to hold access concurrently. A writer requires **exclusive** access. If Thread A holds a read stamp and Thread B is also reading, A cannot immediately convert into a writer because B still holds read access. Thus A's call to `tryConvertToWriteLock` returns `0L`.

~~~text
A: readLock() -----[ holding read ]----- tryConvertToWriteLock(A) => 0
B:       readLock() -----[ holding read ]--------------- unlockRead(B)
A: still holds read stamp A after conversion fails
~~~

This does not mean `StampedLock` is broken. It is a refusal of an **exclusive upgrade when conditions do not yet permit it**.

### 2.2. Success when only one reader remains

If a valid read stamp holds the read lock and no other readers block it, conversion **can succeed immediately**:

~~~java
long stamp = lock.readLock();
try {
    long converted = lock.tryConvertToWriteLock(stamp);
    if (converted != 0L) {
        stamp = converted; // Now holding the write lock.
        // Update protected state.
    }
} finally {
    lock.unlock(stamp);
}
~~~

This is an illustrative snippet; `lock` must already be initialized. `unlock(stamp)` is appropriate because it releases **the mode matching the current stamp** (read or write). Calling `unlockRead(stamp)` after converting to write uses the wrong mode and can throw `IllegalMonitorStateException`.

A single failed `try` **does not guarantee** the lock remains in a particular state afterward. `try` is best effort, not a check determining the entire future of other threads.

### 2.3. Already write → write

If the input stamp is already a valid write stamp, `tryConvertToWriteLock` returns that write stamp; it does not add an independent lock hold. `StampedLock` is **not reentrant**, so do not use this logic to simulate incrementing a write-lock hold count like `ReentrantLock`.

### 2.4. Optimistic → write

~~~java
long optimistic = lock.tryOptimisticRead();
if (optimistic != 0L) {
    long writeStamp = lock.tryConvertToWriteLock(optimistic);
    if (writeStamp != 0L) {
        try {
            // Now holds exclusive write access.
        } finally {
            lock.unlockWrite(writeStamp);
        }
    }
}
~~~

This is an illustrative snippet of a branch without data reads. If the optimistic stamp was already invalidated by a writer or the write lock cannot be acquired immediately, conversion returns zero. **Never write data merely because the optimistic stamp is nonzero**: you must check `writeStamp` and hold exclusive access.

If business logic copied state before attempting conversion, verify that the data and conditions remain valid once the write lock is held; the safe practice is to **re-check** important conditions under write access before mutating.

## 3. Mode conversion matrix and stamp meaning

| Initial mode | Method attempted | If successful | If returns 0 |
|---|---|---|---|
| Write | `tryConvertToWriteLock` | Retains write | Mismatched stamp / invalid state |
| Read | `tryConvertToWriteLock` | Atomically releases read, acquires write | Still holds original read lock |
| Optimistic | `tryConvertToWriteLock` | Acquires write lock | No write acquired; must re-check state |
| Write | `tryConvertToReadLock` | Atomically downgrades to read | For mismatched stamp, no conversion |
| Read | `tryConvertToReadLock` | Keeps read mode | Mismatched stamp |
| Optimistic | `tryConvertToReadLock` | Acquires read lock if immediately available | Could not acquire read |
| Write | `tryConvertToOptimisticRead` | Releases write, returns observation stamp | Could not convert |
| Read | `tryConvertToOptimisticRead` | Releases one read hold, returns observation stamp | Could not convert |
| Optimistic | `tryConvertToOptimisticRead` | Keeps stamp if still valid | Old observation is invalid |

One universal execution rule: **overwrite your managed stamp variable with the conversion return value only when the result is nonzero**. If conversion fails and the input stamp was a valid read lock, the caller **remains responsible for releasing that read lock**.

Do not save the old stamp intending to unlock twice: successful conversion replaces the lock hold with the new mode. For an optimistic stamp, there is no actual lock to unlock; if converting optimistic to write succeeds, only the new write stamp needs unlocking.

### 3.1. Distinguishing 0 from a real stamp

~~~java
long next = lock.tryConvertToWriteLock(stamp);
if (next != 0L) {
    stamp = next;
    // Write lock held.
} else {
    // Write access not granted; original stamp must still be managed.
}
~~~

Never write `stamp = lock.tryConvertToWriteLock(stamp)` **and only then check for zero** when the original stamp is a read lock. If the result is 0, the program overwrote its valid handle and can no longer release the read lock using the old stamp, easily causing a lock leak.

### 3.2. Checking mode with official APIs

Since **Java 10**, `StampedLock` provides:

- `isWriteLockStamp(long)`;
- `isReadLockStamp(long)`;
- `isLockStamp(long)`;
- `isOptimisticReadStamp(long)`.

Example:

~~~java
if (StampedLock.isWriteLockStamp(stamp)) {
    lock.unlockWrite(stamp);
} else if (StampedLock.isReadLockStamp(stamp)) {
    lock.unlockRead(stamp);
}
~~~

These methods inspect **the form of a stamp**, which is helpful in complex control flow, but they do not verify that the stamp is still a valid capability on that lock right now. These methods **do not exist in Java 8**, though they remain supported on modern JDKs. To keep examples runnable on Java 8, track the mode with an application-managed boolean or use `unlock(stamp)` for a valid held lock stamp.

## 4. Proper fallback when read → write fails

Common scenario: check if inventory is in stock, and if so, decrement by one. If conversion fails because another reader is present, choose one of two policies: **retry later** or **release read then acquire write**.

Safe pattern:

~~~java
long stamp = lock.readLock();
try {
    while (available > 0) {
        long writeStamp = lock.tryConvertToWriteLock(stamp);
        if (writeStamp != 0L) {
            stamp = writeStamp;
            available--;
            return true;
        }

        lock.unlockRead(stamp);
        stamp = 0L;
        stamp = lock.writeLock();
        // Loop back to the top: check available under the write lock.
    }
    return false;
} finally {
    if (stamp != 0L) {
        lock.unlock(stamp);
    }
}
~~~

This is a **code fragment inside a method**, assuming `available` is a field protected by `lock` and the method returns `boolean`. The complete program in Section 11 uses this exact structure.

**Why `while` instead of `if`?** After releasing the read lock, another thread can acquire the write lock and decrement the count. When we re-acquire the write lock, the condition `available > 0` **must be re-read**. Trusting the value observed before releasing read could let the application oversell inventory.

### 4.1. Two execution paths

**Successful conversion path:**

~~~text
readLock -> check available -> tryConvertToWriteLock succeeds
          -> continue under write lock -> available-- -> unlock write
~~~

There is no gap between read and write; conversion is atomic. The condition was checked while holding the read lock and no writer could interleave before acquiring the write lock.

**Failed conversion path:**

~~~text
readLock -> check available -> tryConvertToWriteLock = 0
          -> unlock read  [GAP EXISTS]
          -> writeLock (may wait)
          -> check available AGAIN
          -> available-- if still in stock -> unlock write
~~~

There is no way to turn a failed conversion into an atomic upgrade by calling `writeLock()` while still holding the old read stamp. You must release the old hold first and handle the possibility that state changed.

### 4.2. Why set `stamp = 0L` between unlock and `writeLock`?

In the example, `stamp` represents **the currently active lock hold**. Immediately after `unlockRead(stamp)`, the old read stamp no longer represents a held lock. Setting it to 0 before calling `writeLock()` ensures `finally` will not unlock the old stamp again if `writeLock()` or code refactored between the two steps throws an error.

`writeLock()` does not throw `InterruptedException`, but you should not rely on that to skip stamp hygiene. If using `writeLockInterruptibly()` or timed `tryWriteLock`, resetting to 0 before acquiring is even more critical because of the interrupt path.

### 4.3. Why never call `writeLock` while still holding read?

This is an anti-pattern:

~~~java
long stamp = lock.readLock();
try {
    if (shouldWrite()) {
        long writeStamp = lock.writeLock(); // May hang on itself.
        // ...
    }
} finally {
    lock.unlockRead(stamp);
}
~~~

This is an **intentionally buggy snippet**, with an application-defined `shouldWrite()`. `StampedLock` is **not reentrant**. The thread holding the read lock is a reader blocking the write lock; calling `writeLock` and waiting can self-deadlock because the read stamp is only released after the blocking call returns.

Use `tryConvertToWriteLock` or release read then acquire write following a recheck protocol. Do not execute the counterexample above in a demo program.

## 5. `tryConvertToReadLock`: downgrading write to read

When finished updating but still needing to read state across multiple steps, you can downgrade the write lock to a read lock **atomically**:

~~~java
long stamp = lock.writeLock();
try {
    updateState();

    long readStamp = lock.tryConvertToReadLock(stamp);
    if (readStamp == 0L) {
        throw new IllegalStateException("Cannot downgrade");
    }

    stamp = readStamp;
    inspectState();
} finally {
    lock.unlock(stamp);
}
~~~

This is an **illustrative snippet** with application methods `updateState`/`inspectState`. Starting from a valid write stamp, downgrading transfers write access into read access without opening a gap where another writer could interleave. Avoid holding the write lock during a long read-only step.

### 5.1. Success conditions differ by mode

- **Write → read:** atomically releases write and acquires read.
- **Read → read:** retains read mode and returns a matching stamp.
- **Optimistic → read:** attempts to acquire a read lock immediately; may return 0 if unavailable.

In all cases, use the returned stamp only when **nonzero**. After downgrading from write to read, **never write protected state** past the conversion point, because you no longer hold exclusive access.

### 5.2. Downgrading is not the same as unlock then `readLock`

If you release write and then call `readLock`, another writer can slip in between and modify the data. A successful write→read conversion **closes that gap**, fitting scenarios where you need to keep reading a snapshot of just-updated state without holding exclusive write access for long.

Even with a read lock held, reads touching structures **not protected by the same lock** can still be mutated by other mechanisms; you must know the exact boundary of objects protected by the lock.

## 6. `tryConvertToOptimisticRead`: converting to observation

`tryConvertToOptimisticRead(stamp)` lowers synchronization even further:

- From a valid **write lock**: releases write access and returns an observation stamp.
- From a valid **read lock**: releases one read hold and returns an observation stamp.
- From an **optimistic stamp**: returns a stamp if still valid per API rules.
- If the stamp does not match: returns zero.

Example of downgrading read→optimistic:

~~~java
long stamp = lock.readLock();
try {
    int copied = available;
    long optimistic = lock.tryConvertToOptimisticRead(stamp);

    if (optimistic != 0L) {
        stamp = 0L;  // No longer holding the read lock.
        if (lock.validate(optimistic)) {
            return copied;
        }
    }
    // If validation fails, a locked-read fallback is required.
} finally {
    if (stamp != 0L) {
        lock.unlockRead(stamp);
    }
}
~~~

This is an **illustrative snippet explaining the lifecycle**, not a complete method: the fallback branch must be implemented before production use. See the runnable program below for an explicit optimistic read with fallback.

### 6.1. Observation stamps must not be unlocked

After successfully converting to optimistic, **there is no longer a read/write lock to release**. Therefore, never call `unlockRead(oldStamp)` or `unlockWrite(oldStamp)` again; nor call `unlock(optimisticStamp)` because it is not a lock stamp.

To convert back from optimistic to read/write, call `tryConvertToReadLock`/`tryConvertToWriteLock` and check the result. Never assume conversion is guaranteed to succeed once a new writer appears.

### 6.2. When should it be used?

For example, after updating data, you need to perform computation or formatting that no longer modifies shared state while still wanting to verify no writer intervened. Converting to optimistic lets you **release exclusive access early**. However, checking `validate` does not lock state invariant across an arbitrary callback. If subsequent work requires a continuously stable snapshot (such as iterating a mutable collection), a real read lock may be more appropriate.

## 7. Optimistic read, `validate`, and memory-safety boundaries

Typical read pattern:

~~~java
long stamp = lock.tryOptimisticRead();
int local = available;

if (!lock.validate(stamp)) {
    stamp = lock.readLock();
    try {
        local = available;
    } finally {
        lock.unlockRead(stamp);
    }
}
return local;
~~~

This is a fragment inside a method; the `available` field must be managed consistently via the same lock. If a writer holds write access, `tryOptimisticRead()` can return 0, in which case `validate(0)` returns false and the `readLock` fallback runs properly.

**Key conditions:**

1. Fields are copied into local variables before calling `validate`.
2. If validation fails, **discard the earlier copy** and re-read under a read lock.
3. All writers must use the same lock/protocol to preserve version-stamp semantics.
4. Do not read complex mutable object graphs in ways that risk failing while reading optimistically before `validate`.

Official documentation warns that unvalidated optimistic reads can be wildly inconsistent, especially when chasing references, arrays, or collections; do not treat them like a fully protected read lock.

### 7.1. What does `validate` returning true guarantee?

For a valid optimistic stamp, `validate(stamp)` is true when no writer has acquired the write lock since the stamp was issued per API rules. It provides the documented memory-ordering guarantees relative to writers that completed earlier. However, it **does not hold a lock after `validate`**; another writer can start immediately after the check.

Example:

~~~text
T1: optimistic = tryOptimisticRead()
T1: copy x, y
T1: validate(optimistic) => true
T2: writeLock() then updates x, y
T1: use the validated copies of x, y
~~~

Use the **local copies**; never re-read fields directly after `validate` assuming they remain at the same version.

### 7.2. Do not use `validate` before writing

If you need to modify state, you must hold an actual write stamp. `validate(optimistic) == true` only indicates an observation was not invalidated up to the check; it **grants no write access**. Use a successful `tryConvertToWriteLock` or `writeLock` to obtain exclusivity.

## 8. Handling conversion failures and managing stamps

Several bugs arise easily in code with multiple return/throw paths:

### 8.1. Overwriting the old stamp with zero

Wrong:

~~~java
long stamp = lock.readLock();
try {
    stamp = lock.tryConvertToWriteLock(stamp);
    if (stamp == 0L) {
        return false;
    }
    // ...
} finally {
    lock.unlock(stamp);
}
~~~

This is a **counterexample** inside a boolean method. If conversion returns 0, the initial read lock **remains held** yet the handle was overwritten. `unlock(0L)` cannot release it, causing an exception and leaking read access.

Right:

~~~java
long converted = lock.tryConvertToWriteLock(stamp);
if (converted != 0L) {
    stamp = converted;
}
~~~

On failure, `stamp` remains a valid read stamp, so it can be released via `unlockRead(stamp)` or `unlock(stamp)`.

### 8.2. Double unlock after successful conversion

Wrong:

~~~java
long readStamp = lock.readLock();
long writeStamp = lock.tryConvertToWriteLock(readStamp);
if (writeStamp != 0L) {
    lock.unlockRead(readStamp); // This read lock no longer exists.
    lock.unlockWrite(writeStamp);
}
~~~

This is a counterexample. Conversion already released the old read hold atomically and switched to write. Calling `unlockRead(readStamp)` afterward is wrong and can throw `IllegalMonitorStateException`. In code with `finally`, track only a single **managed stamp**.

### 8.3. Unlocking with the wrong mode

`unlockRead(writeStamp)` or `unlockWrite(readStamp)` mismatches the mode. `unlock(stamp)` can be convenient when a variable sequentially holds read then write, but call it only when certain the stamp is a valid held lock stamp. When holding an optimistic stamp, **do not unlock**.

### 8.4. Invalid stamps and stamps from the wrong lock

Unlock operations require a stamp matching the **exact `StampedLock`** and current state; otherwise `IllegalMonitorStateException` is thrown. Never store stamps in a database, pass a stamp to a different `StampedLock`, or hardcode numeric stamp values in tests.

Stamps may wrap around after very long operation per contract; do not treat them as permanently unique versions or authentication tokens. Although `StampedLock` implements `Serializable`, deserialized lock state resets to unlocked and cannot be used for distributed synchronization.

## 9. Reentrancy, waiting, and starvation

`StampedLock` is **not reentrant**. A thread holding a write lock must not expect to call `readLock()` or `writeLock()` again like `ReentrantReadWriteLock`. A thread holding read and attempting to wait for write without releasing read can block itself.

### 9.1. Callbacks must not implicitly re-acquire the same lock

~~~java
long stamp = lock.writeLock();
try {
    helperThatAlsoCallsWriteLock();
} finally {
    lock.unlockWrite(stamp);
}
~~~

This is a **counterexample** if the helper requests a write lock on **that same lock**: the helper may block forever because the lock is non-reentrant. Design explicit "under-lock" helpers that do not re-acquire the lock, or consider another mechanism if the call structure genuinely requires reentrancy.

### 9.2. Fairness is not guaranteed

`StampedLock` promises no policy always favoring readers or writers. `tryXxx` methods are **best effort**, and repeatedly retrying a conversion offers no progress guarantee. If new readers keep arriving frequently, writers can be delayed.

Do not spin unboundedly:

~~~java
while (lock.tryConvertToWriteLock(readStamp) == 0L) {
    // Busy-wait loop may retain the read lock and burn CPU.
}
~~~

This is a counterexample. Holding a read lock while waiting for write access makes the upgrade even harder when other readers exist. Usually it is better to release read and acquire write with an appropriate timeout/interrupt and **re-check**.

### 9.3. Blocking methods and interruption

- `readLock()` and `writeLock()` can block and do not declare `InterruptedException`.
- `readLockInterruptibly()` and `writeLockInterruptibly()` allow interruptible waiting.
- `tryReadLock(timeout,unit)` and `tryWriteLock(timeout,unit)` wait up to a timeout and can be interrupted.
- `tryConvertToWriteLock` has no timeout overload; it tries immediately and returns a stamp or 0.

If business logic has deadlines or cancellation, consider timed acquisition logic **after releasing the read lock** when upgrading to write, always re-checking the condition once new access is granted.

## 10. When does conversion help?

### 10.1. Mostly reads, occasional updates

A cache or internal structure is usually read-only. If a field hits a threshold requiring an update, read→write conversion can be faster than releasing read and requesting write when few other readers exist. Actual benefit depends on contention and workload; **do not claim it is always faster** without measuring.

### 10.2. Writing then needing a stable observation

After an update, you want to read protected state while allowing other readers to read too. `tryConvertToReadLock` atomically downgrades write to read. It preserves the guarantee that no writer intervenes between the update and the read.

### 10.3. Writing then no longer needing a read lock

`tryConvertToOptimisticRead` releases write/read and retains a stamp permitting validation. It suits simple copy-then-validate operations, but is **not** suitable when a mutable structure needs continuous protection during traversal.

### 10.4. Operating on multiple related fields

If an operation must preserve an invariant across multiple fields like `balance` and `version`, read/write locks allow consistent manipulation inside a critical section. Optimistic reading fits only when fields can be **safely copied** and then validated. If unpredictable code (I/O, external callbacks) must run, redesign to avoid holding locks for long.

## 11. Complete verified Java program

Save as **`StampedModeDemo.java`**. The program uses only the JDK, compiles with **JDK 17+**, and uses supported `StampedLock` APIs. It demonstrates:

1. Reading inventory count via optimistic read with `validate` and read-lock fallback.
2. Reserving an item via read→write, updating under the write lock.
3. Handling out-of-stock state.
4. Downgrading write→read immediately after updating.
5. Converting read→optimistic and validating the stamp.
6. Converting optimistic→write under uncontended conditions.
7. Detecting a stale optimistic stamp after a new writer runs.
8. Forcing read→write failure using **a second reader genuinely holding the lock**, coordinated with `CountDownLatch` without relying on scheduler luck.

~~~java
import java.util.concurrent.*;
import java.util.concurrent.locks.*;

public class StampedModeDemo {
    static final class Inventory {
        private final StampedLock lock = new StampedLock();
        private int available;

        Inventory(int available) {
            this.available = available;
        }

        boolean reserveOne() {
            long stamp = lock.readLock();
            try {
                while (available > 0) {
                    long converted = lock.tryConvertToWriteLock(stamp);
                    if (converted != 0L) {
                        stamp = converted;
                        available--;
                        return true;
                    }
                    lock.unlockRead(stamp);
                    stamp = 0L;
                    stamp = lock.writeLock();
                }
                return false;
            } finally {
                if (stamp != 0L) lock.unlock(stamp);
            }
        }

        int snapshot() {
            long stamp = lock.tryOptimisticRead();
            int value = available;
            if (!lock.validate(stamp)) {
                stamp = lock.readLock();
                try {
                    value = available;
                } finally {
                    lock.unlockRead(stamp);
                }
            }
            return value;
        }

        int setAndDowngrade(int newValue) {
            long stamp = lock.writeLock();
            try {
                available = newValue;
                long readStamp = lock.tryConvertToReadLock(stamp);
                if (readStamp == 0L) throw new AssertionError("Downgrade failed");
                stamp = readStamp;
                return available;
            } finally {
                lock.unlock(stamp);
            }
        }

        boolean readToOptimistic() {
            long stamp = lock.readLock();
            try {
                long observation = lock.tryConvertToOptimisticRead(stamp);
                if (observation == 0L)
                    throw new AssertionError("Expected read to optimistic");
                stamp = 0L;
                return lock.validate(observation);
            } finally {
                if (stamp != 0L) lock.unlockRead(stamp);
            }
        }

        boolean optimisticToWrite(int newValue) {
            long observation = lock.tryOptimisticRead();
            if (observation == 0L) return false;
            long stamp = lock.tryConvertToWriteLock(observation);
            if (stamp == 0L) return false;
            try {
                available = newValue;
                return true;
            } finally {
                lock.unlockWrite(stamp);
            }
        }

        void setExclusive(int newValue) {
            long stamp = lock.writeLock();
            try {
                available = newValue;
            } finally {
                lock.unlockWrite(stamp);
            }
        }
    }

    static boolean failedUpgradeWithSecondReader() throws Exception {
        StampedLock lock = new StampedLock();
        CountDownLatch secondHeld = new CountDownLatch(1);
        CountDownLatch releaseSecond = new CountDownLatch(1);
        ExecutorService pool = Executors.newSingleThreadExecutor();
        long first = lock.readLock();
        Future<?> second = pool.submit(() -> {
            long stamp = lock.readLock();
            try {
                secondHeld.countDown();
                if (!releaseSecond.await(5, TimeUnit.SECONDS))
                    throw new IllegalStateException("Other reader timed out");
            } finally {
                lock.unlockRead(stamp);
            }
            return null;
        });
        try {
            if (!secondHeld.await(5, TimeUnit.SECONDS))
                throw new IllegalStateException("Other reader did not start");
            long converted = lock.tryConvertToWriteLock(first);
            if (converted != 0L) {
                first = converted;
                throw new AssertionError("Unexpected conversion success");
            }
            return converted == 0L;
        } finally {
            lock.unlock(first);
            releaseSecond.countDown();
            try {
                second.get(5, TimeUnit.SECONDS);
            } finally {
                pool.shutdownNow();
                pool.awaitTermination(5, TimeUnit.SECONDS);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Inventory i = new Inventory(2);
        System.out.println("Initial: " + i.snapshot());
        System.out.println("Reserve #1: " + i.reserveOne());
        System.out.println("Reserve #2: " + i.reserveOne());
        System.out.println("Reserve #3: " + i.reserveOne());
        System.out.println("After reserves: " + i.snapshot());
        System.out.println("Write to read, value: " + i.setAndDowngrade(7));
        System.out.println("Read to optimistic valid: " + i.readToOptimistic());
        System.out.println("Optimistic to write: " + i.optimisticToWrite(8));
        System.out.println("After optimistic conversion: " + i.snapshot());
        long stale = i.lock.tryOptimisticRead();
        i.setExclusive(9);
        System.out.println("Stale optimistic stamp valid: " + i.lock.validate(stale));
        System.out.println("Read to write blocked by second reader: "
                + failedUpgradeWithSecondReader());
        System.out.println("Final inventory: " + i.snapshot());
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 StampedModeDemo.java
java StampedModeDemo
~~~

Verified stdout from running:

~~~text
Initial: 2
Reserve #1: true
Reserve #2: true
Reserve #3: false
After reserves: 0
Write to read, value: 7
Read to optimistic valid: true
Optimistic to write: true
After optimistic conversion: 8
Stale optimistic stamp valid: false
Read to write blocked by second reader: true
Final inventory: 9
~~~

### 11.1. Why are the results deterministic?

For the sequential updates in `main`, there are no competing writers. `reserveOne()` decrements from 2 to 1 then 0; the third call returns `false`. `setAndDowngrade(7)` updates under the write lock and downgrades to read before reading. `optimisticToWrite(8)` converts to write under uncontended conditions.

To test conversion failure, `failedUpgradeWithSecondReader` spawns **a second reader** and waits on a latch confirming that reader holds the lock. Only then does it call `tryConvertToWriteLock(first)`, so conversion must return zero because another reader is present. The method returns a boolean confirming the failure was observed, while releasing both read locks in cleanup blocks.

Do not print the raw integer stamp: stamps are internal/lifecycle details, not stable values for assertions. Do not print execution times because schedulers and machine loads vary.

### 11.2. Why did one `validate` return false?

`main` acquired an optimistic stamp, then called `setExclusive(9)` using a write lock. A writer ran after the stamp was acquired; when `validate(stale)` is called, the result is false. This illustrates why optimistic reading must have an invalidation-handling branch rather than acting as a lock holding data constant.

### 11.3. Why must `reserveOne` use `while`?

If read-to-write conversion succeeds, the condition just checked was protected across the conversion. If it fails, the code releases read and acquires write; **another writer may intervene**. The `while` loop re-checks `available > 0` under the new stamp, avoiding decrementing when out of stock.

The program includes an independent demo testing conversion failure; it does not pretend that merely observing `tryConvertToWriteLock` fail suffices for an update protocol. The fallback inside `reserveOne` shows the structure required to update correctly.

## 12. Testing contention and invariants

| Test | Scenario | What to assert |
|---|---|---|
| No other readers | One read stamp holds the lock | Read→write conversion can succeed |
| Second reader present | B holds read when A wants write | A's read conversion returns 0 |
| Conversion failed | Still holds old read stamp | Old read can be unlocked, no leak |
| Conversion succeeded | Converted to write stamp | Unlock only using current stamp |
| Out of stock | `available == 0` | `reserveOne` returns `false` |
| Writer intervenes between release/reacquire | State changes in the gap | Condition re-checked under write |
| Write→read | Writer just updated | Downgrade keeps read protected with no intervening writer |
| Read→optimistic | Read hold released after convert | Do not unlock read again |
| Optimistic→write | Uncontended | Write only if `writeStamp != 0` |
| Optimistic invalidated by writer | Write lock acquired after stamp | `validate` returns `false` |
| Optimistic stamp = 0 | Writer holds lock | Read-lock fallback |
| Stamp used on wrong lock | Stamp does not belong to lock | Unlock rejected per contract |
| Non-reentrant call | Requesting same lock inside lock | Avoid self-deadlock |
| Multiple readers/writers | High real load | Invariants hold, no leaks |
| Reader starvation | Readers continually arrive | Record latency and fairness policy |

### 12.1. Measure more than just throughput

For read-heavy workloads, benchmark:

- `readLock` vs. `tryOptimisticRead` + `validate` + fallback.
- Read→write conversion success rate across varying reader counts.
- Tail latency p95/p99 when writers are continuously active.
- CPU/parking, lock contention, fallback counts.
- Critical-section length and amount of data copied optimistically.
- Heavy writer contention to detect starvation.

Do not assume `StampedLock` always outperforms `ReentrantReadWriteLock` or `synchronized`. If you require **reentrancy, fairness, `Condition`, or the standard `Lock` API**, another mechanism may fit better. Choose based on **semantics and workload-accurate benchmarks**.

### 12.2. Latches instead of `sleep`

To reproduce conversion failure, merely running `Thread.sleep(10)` before calling convert **does not guarantee** the second reader actually holds the lock then. Use `CountDownLatch` to wait for a signal after `readLock` is acquired. Bounded `await`/`get(timeout)` calls let tests fail cleanly rather than hanging forever.

The test coordinator is allowed to wait on workers at test boundaries. Never use a thread pool so small that latch-waiting tasks occupy all workers and starve remaining tasks from progressing.

## 13. Misuse patterns and fixes

### 13.1. Using optimistic read to traverse complex mutable structures

Design error:

~~~java
long stamp = lock.tryOptimisticRead();
for (Item item : mutableList) {
    inspect(item);
}
if (lock.validate(stamp)) {
    return result;
}
~~~

This is a **counterexample fragment** with application types/methods. Before `validate`, a writer can concurrently alter the list, causing iteration to throw an exception or read an inconsistent structure. Calling `validate` afterward **cannot undo errors that already occurred during traversal**. For such data types, use a read lock or an immutable snapshot.

### 13.2. Holding the write lock during I/O

~~~java
long stamp = lock.writeLock();
try {
    sendHttpRequestSynchronously();
} finally {
    lock.unlockWrite(stamp);
}
~~~

This is a counterexample with a hypothetical HTTP method. Network calls can wait a long time, stalling every reader and writer. Split into phases: gather necessary data under the lock, release the lock, execute I/O outside, and if another update is needed, acquire a fresh lock and **re-check version/condition**.

### 13.3. Spinning on conversion while still holding read

Wrong:

~~~java
while (lock.tryConvertToWriteLock(stamp) == 0L) {
    // Busy retry without releasing the read lock.
}
~~~

If another reader keeps holding access, no progress occurs; the loop burns CPU and can hurt scheduling. Usually you must release read and acquire write, use timeouts, bounded retries, or redesign the protocol.

### 13.4. Confusing modes after conversion

After write→read, continuing to write protected state violates the protocol. After read→optimistic, calling `unlockRead` on the old stamp is wrong. After optimistic→write, calling only `validate` without `unlockWrite` leaks the write lock. Consistent stamp lifecycle management matters more than saving a few lines of syntax.

### 13.5. Believing every conversion succeeds when the lock "looks free"

`try` is best effort, promising neither fairness nor waiting until available. A zero return does not prove a writer is holding the lock at the exact moment you log it. Do not build business logic based on inferences from zero without proper synchronization.

## 14. Comparison with `ReentrantReadWriteLock` and alternatives

| Criterion | `StampedLock` | `ReentrantReadWriteLock` |
|---|---|---|
| Stamp identifying mode/version | Yes | No |
| Optimistic read | Yes | No |
| Read→write conversion via `tryConvert` | Yes, conditionally succeeds | No equivalent direct conversion API |
| Write→read downgrade | Yes via `tryConvertToReadLock` | Can acquire read then release write under reentrant rules |
| Reentrant | No | Yes for defined modes |
| Optional fairness | No guaranteed policy like fair constructor | Has fair/nonfair constructor |
| `Condition` on write view | Unsupported by `StampedLock` views | `WriteLock` provides `Condition` |
| Direct `Lock`/`ReadWriteLock` API | Not directly; has adapter views | Yes |

Choose `StampedLock` when you have **simple internal data, read-heavy access, safely validatable optimistic reads, and suitable conversions**. If code has nested calls needing reentrancy, or requires `Condition`, consider another lock. Do not optimize prematurely: `synchronized` remains right and appropriate for many short critical sections.

### 14.1. Views do not provide mode conversion

`asReadLock()`, `asWriteLock()`, and `asReadWriteLock()` provide `Lock`/`ReadWriteLock` adapters where only mode-based locking is needed. They do not make `StampedLock` reentrant and do not replace stamp-based methods. If conversion is needed, use the `StampedLock` API directly.

## 15. Common mistakes

**1. Treating `StampedLock` as reentrant.** Can self-deadlock when re-acquiring the lock inside a critical section.

**2. Assuming `tryConvertToWriteLock` always upgrades read.** With another reader present, exclusive write cannot be granted immediately.

**3. Overwriting the old stamp with 0 when conversion fails.** Leaks the read lock and causes invalid unlocks.

**4. Unlocking read after converting to write.** The old stamp no longer represents a read hold.

**5. Calling `unlockWrite` on a read stamp.** Wrong mode; may throw `IllegalMonitorStateException`.

**6. Unlocking an optimistic stamp.** Optimistic is an observation, not a lock hold.

**7. Checking a condition before releasing read and not re-checking after acquiring write.** Another writer can intervene in the gap.

**8. Calling `writeLock` while still holding read.** Blocks on itself waiting for the old read lock to be released.

**9. Infinite busy-spin on conversion.** No fairness, wastes CPU, and may make no progress.

**10. Not checking for zero from `tryOptimisticRead`.** When a writer holds the lock, stamp 0 requires fallback.

**11. Treating `validate` true as an actively held read lock.** A writer can appear right after validation.

**12. Using optimistic reads to traverse unsafe mutable collections.** Code can hit "wildly inconsistent" states before validation.

**13. Writing data based only on `validate`.** You need an actual write stamp, not just an observation.

**14. Holding the write lock during network/database calls.** Extends blocking for all readers and writers.

**15. Omitting unlock in `finally`.** Mid-way exceptions leak the lock.

**16. Using a stamp across two `StampedLock` instances.** A stamp is valid only for its originating lock and state.

**17. Mistaking `isReadLockStamp` for a runtime ownership check.** It only classifies the stamp format, not whether access is still held.

**18. Assuming `tryConvertToWriteLock` has a timeout.** It attempts immediately; timed acquisition uses separate methods.

**19. Mishandling `InterruptedException` with interruptible read/write.** Can leak the old stamp if release/transition branches are wrong.

**20. Assuming `StampedLock` is fair between readers and writers.** No fixed priority policy exists.

**21. Printing/persisting numeric stamps to predict versions.** Stamp values are API internals, not business IDs.

**22. Forgetting that `isXxxStamp` helpers were added in Java 10.** When genuinely targeting Java 8 builds, avoid nonexistent helpers and use alternative unlock tracking.

**23. Not using the same lock across all writers.** Optimistic `validate` can no longer protect invariants if data is mutated off-protocol.

**24. Not testing failed conversion branches.** Code tested under low reader contention often exercises only the success path, hiding races or lock leaks in the fallback.

## 16. Practice exercises

1. How many modes does `StampedLock` have? Is optimistic read a real read lock?
2. What does `tryConvertToWriteLock` return when given a valid read stamp and no other readers exist?
3. While a second reader still holds the lock, what does read→write conversion return and what happens to the old stamp?
4. Why can't you call blocking `writeLock` while still holding read?
5. Identify the bug in writing `stamp = tryConvertToWriteLock(stamp)` without preserving the old value.
6. After a successful read→write conversion, which mode must be unlocked?
7. After write→read, may you still modify protected state?
8. After a successful read→optimistic conversion, must you still call `unlockRead` on the old stamp?
9. When an optimistic stamp has been invalidated by a writer, what must be done if you need to read?
10. Does `validate(stamp) == true` permit writing?
11. Why must conditions be re-checked after the `unlockRead` then `writeLock` fallback?
12. Does `tryConvertToWriteLock` wait until other readers release?
13. When timeout/interruption is needed to acquire write access, which API should be used?
14. Why can't `isWriteLockStamp` replace `validate` for optimistic observations?
15. When reading a mutable `ArrayList`, how can optimistic reading be dangerous?
16. In tests, how can you reliably force conversion failure without `sleep`?
17. When is a write→read downgrade better than releasing write and acquiring read?
18. Why is `StampedLock` poorly suited to holding locks across arbitrary callbacks?
19. Choose `StampedLock` or `ReentrantReadWriteLock` if reentrancy/`Condition` is required?
20. If an optimistic stamp validated true and a new writer acquires the lock afterward, is the already-read data copy still usable?

**Suggested answers:** (1) Write/read/optimistic; optimistic does not lock. (2) It can return a nonzero write stamp when available. (3) Returns 0; the old read stamp still holds read access. (4) Non-reentrant, risks self-deadlock. (5) Loses the handle to unlock read when conversion returns 0. (6) New write stamp, using `unlockWrite` or `unlock(stamp)`. (7) No, only read access is held now. (8) No, the read hold was already released. (9) Acquire `readLock` and re-read/validate per protocol. (10) No, a write lock is required. (11) A writer can intervene in the gap. (12) No, it is an immediate `try`. (13) `writeLockInterruptibly` or `tryWriteLock(timeout,TimeUnit)` after handling the read stamp. (14) It only classifies stamp format; optimistic needs version validation. (15) Can hit inconsistent data or exceptions before validation. (16) Use `CountDownLatch` for a second reader. (17) Avoids another writer slipping in between. (18) Callbacks can re-acquire locks or block on I/O. (19) `ReentrantReadWriteLock` or another suitable mechanism. (20) You may use the validated local copy, but do not re-read protected state assuming it stayed unchanged after validation.

## Summary

`tryConvertToWriteLock` is a **conditional upgrade**, not a command that waits until a write lock is available. Success produces a new write stamp and replaces the initial read/optimistic hold; failure returns 0 and **grants no write lock**. For a failed read stamp, you must continue managing and releasing the old read hold. If releasing read then requesting write, **always re-read conditions** under write because data can change in the gap. `tryConvertToReadLock` enables atomic write→read downgrades; `tryConvertToOptimisticRead` releases the lock into an observation stamp that must be validated before using optimistically read data. `StampedLock` is non-reentrant and makes no fairness guarantees, so stamp lifecycles, `finally`, contention testing, and choosing the right synchronization mechanism matter far more than saving a few lines of code.

### Official documentation (still current APIs)

- [Oracle Java SE 26 — StampedLock (conversion, optimistic read, API, and official example)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/StampedLock.html)
- [Oracle Java SE 26 — ReadWriteLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html)
- [Oracle Java SE 26 — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html)
- [Oracle Java SE 26 — CountDownLatch](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Oracle Java SE 26 — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java Language Specification — Memory Model](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html)
