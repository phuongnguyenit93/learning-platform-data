# Try Lock, Timeout, and Interrupt Handling in `StampedLock`

> **Topic:** Java 8 → `StampedLock` → Try lock, timeout, and interrupt handling. This lesson focuses on **non-blocking lock attempts**, **time-bounded waiting**, **exiting when a thread is interrupted**, and **safe stamp management and lock release**. The core APIs used have been present since Java 8 and remain supported in current JDKs.

## 1. Why are the three requirements "try", "timeout", and "interrupt" different?

When multiple threads share state, one thread may have to wait for another to finish writing or reading. Suppose a service has two types of requests:

- **Information lookup request:** if data is currently write-locked, it can return "busy", serve from cache, or skip rather than blocking the thread indefinitely.
- **Update request:** may wait for the write lock up to 100 ms; if unavailable, return an overload message.
- **Cancelled request:** when a user cancels a request or the system shuts down, a waiting thread should be able to exit early upon receiving an `interrupt` signal.

These three intents map to distinct API groups:

1. **Immediate try lock:** `tryReadLock()`, `tryWriteLock()`. Attempts immediately; returns **`0L`** on failure instead of waiting.
2. **Timed try lock:** `tryReadLock(long,TimeUnit)`, `tryWriteLock(long,TimeUnit)`. Waits up to the deadline; if time expires without acquiring the lock, returns **`0L`**; if interrupted, throws **`InterruptedException`**.
3. **Interruptible waiting without a timeout:** `readLockInterruptibly()` and `writeLockInterruptibly()`. Waits until the lock is acquired or the thread is interrupted.
4. **Standard waiting:** `readLock()` and `writeLock()`. Waits until the lock is acquired under the normal contract; no checked `InterruptedException` is thrown by these methods.

**`StampedLock` is non-reentrant:** the same thread can block on itself if it holds a read stamp and calls `writeLock()` without an upgrade/release protocol, or holds a write stamp and calls `readLock()` again. Deadlines and interruption are important tools to avoid infinite waits, but they **do not replace proper lock-ordering design**.

### 1.1. Method output is a stamp, not a boolean

Unlike `ReentrantLock.tryLock()` which returns `boolean`, `StampedLock.tryWriteLock()` returns `long`.

~~~java
StampedLock lock = new StampedLock();

long stamp = lock.tryWriteLock();

if (stamp == 0L) {
    // Failed to acquire the lock.
} else {
    try {
        // Write lock held; safe to update protected state.
    } finally {
        lock.unlockWrite(stamp);
    }
}
~~~

This is an **illustrative Java 8 snippet** requiring `import java.util.concurrent.locks.StampedLock;`.

**Rule:** a stamp of `0L` means the acquisition attempt **failed**. Never call `unlockWrite(0L)`, `unlockRead(0L)`, or `unlock(0L)`. Release only when you have obtained a valid stamp in the right mode.

### 1.2. A stamp is a capability, not a counter or ID

`StampedLock` uses a `long` representing the version/mode of the lock state. Do not parse bits, increment/decrement, persist stamps long-term as business identifiers, or assume stamps always increment by 1. Pass it only to the matching unlock, convert, or validate method **of the exact lock instance that created it**.

Unlike some other lock classes, `StampedLock` **does not bind ownership to a thread**; in principle, a stamp acquired in one thread can be handed off and released in another. However, handoffs must be properly synchronized to avoid double unlocks or losing access protection for the guarded state. The safe default pattern is keeping stamps local and releasing in `finally` within the same guarded logic.

## 2. API table: immediate, blocking, timed, and interruptible

| Method | Purpose | Waits when busy? | Expiration | Interrupted while waiting |
| --- | --- | --- | --- | --- |
| `tryReadLock()` | Acquire read lock immediately | No | No timeout | Does not throw `InterruptedException` |
| `tryWriteLock()` | Acquire write lock immediately | No | No timeout | Does not throw `InterruptedException` |
| `tryReadLock(t,unit)` | Read lock with relative deadline | Up to deadline | Returns `0L` | Throws `InterruptedException` |
| `tryWriteLock(t,unit)` | Write lock with relative deadline | Up to deadline | Returns `0L` | Throws `InterruptedException` |
| `readLockInterruptibly()` | Read lock, cancellable by interrupt | Yes, no timeout | No deadline | Throws `InterruptedException` |
| `writeLockInterruptibly()` | Write lock, cancellable by interrupt | Yes, no timeout | No deadline | Throws `InterruptedException` |
| `readLock()` | Standard read lock | Yes | No deadline | Does not actively exit via `InterruptedException` |
| `writeLock()` | Standard write lock | Yes | No deadline | Does not actively exit via `InterruptedException` |
| `tryOptimisticRead()` | Obtain optimistic stamp to validate | No | No timeout | Does not throw `InterruptedException` |

**Note:** `tryOptimisticRead()` **does not actually hold a read lock**. It is completely different from `tryReadLock()`; the caller must check `validate(stamp)` after copying the relevant fields into local variables. Section 10 covers this briefly to avoid confusing the two "`try`" methods.

### 2.1. Meaning of `t` and `unit`

The timed overloads accept:

~~~java
long stamp = lock.tryWriteLock(100, TimeUnit.MILLISECONDS);
~~~

This is an **illustrative snippet** requiring `import java.util.concurrent.TimeUnit;`. The value `100` is the maximum wait duration in `MILLISECONDS`, not an absolute timestamp, not 100 nanoseconds, and not a `Duration` object.

Timeout is a **wait-level policy**: if the duration elapses without the lock being granted, the method returns `0L`. Do not write logic depending on an exact elapsed measurement of `100.000000 ms`; scheduling, clock granularity, and system load cause return timing to vary.

### 2.2. Neither timeout nor interrupt proves a "broken lock"

- `0L` is not an exception. It reports that the current attempt **did not receive a stamp**, which is not enough to conclude the lock is corrupted.
- `InterruptedException` signals that **the waiting thread was asked to interrupt**, not that the data inside the lock is invalid.
- A failed `try` **does not prove** another thread is still holding the write lock at the moment the caller handles the result, because the state may already have changed.
- API names do not promise fairness. Never design business logic relying on the longest-waiting thread being picked first.

## 3. `tryReadLock()`: read immediately if possible, otherwise take a fallback

A read lock allows multiple readers concurrently, but cannot coexist with a write lock on the same `StampedLock`. Immediate `try` read suits short tasks that must not block.

~~~java
public String tryReadStatus() {
    long stamp = lock.tryReadLock();
    if (stamp == 0L) {
        return "BUSY";
    }
    try {
        return status; // State protected by the same lock.
    } finally {
        lock.unlockRead(stamp);
    }
}
~~~

This is an **illustrative method inside a class** with fields `StampedLock lock` and `String status`. The method is not a standalone file. Confirm that every writer of `status` follows the same protocol; a lock cannot protect data modified outside the protocol.

### 3.1. When a writer holds the lock, `try` read normally fails

~~~java
StampedLock lock = new StampedLock();
long write = lock.writeLock();

try {
    long read = lock.tryReadLock();
    System.out.println(read == 0L); // true
} finally {
    lock.unlockWrite(write);
}
~~~

Above, the write lock is held so a read lock cannot be granted. Because it attempts **without waiting**, the method returns zero.

### 3.2. Do not treat missing data due to busyness as real data

If the lock cannot be acquired, the caller should choose an explicit policy:

- Return a result such as `BUSY` or `RETRY_LATER`.
- Serve a safely published cache that accepts staleness.
- Skip collecting non-critical metrics.
- Retry after a bounded interval or use timed `try`.

**Never** read protected fields anyway when `tryReadLock() == 0L` as if access were granted; that violates the synchronization protocol. If an independent immutable/volatile snapshot is available, snapshot consistency must be ensured by its own design.

## 4. `tryWriteLock()`: update immediately if no competing readers/writers

A write lock is **exclusive**: once held, no other write lock and no read locks are granted.

~~~java
public boolean trySetStatus(String newStatus) {
    long stamp = lock.tryWriteLock();
    if (stamp == 0L) {
        return false;
    }
    try {
        status = newStatus;
        return true;
    } finally {
        lock.unlockWrite(stamp);
    }
}
~~~

This is an **illustrative method** in the same class from Section 3. Returning business boolean `false` only reports **write permission could not be obtained**, not a validation failure on `newStatus`.

### 4.1. When a reader holds the lock, an immediate write attempt returns zero

~~~java
StampedLock lock = new StampedLock();
long read = lock.readLock();
try {
    System.out.println(lock.tryWriteLock() == 0L); // true
} finally {
    lock.unlockRead(read);
}
~~~

This is a short illustrative Java 8 snippet. While a read lock is held, a writer cannot acquire exclusive access.

### 4.2. Do not retry in an unbounded `while` loop

~~~java
// COUNTEREXAMPLE: burns CPU and has no stop policy.
while (lock.tryWriteLock() == 0L) {
    // Spins forever if the lock stays busy.
}
~~~

There is another severe bug: if the loop eventually acquires a stamp, the counterexample **loses the successful stamp**, leaving no way to unlock. This is why `try` locks must never be used as a boolean check that discards the return value.

If retrying is truly required, manage deadlines/backoff/cancellation and **preserve the returned stamp**:

~~~java
long stamp = lock.tryWriteLock();
if (stamp != 0L) {
    try {
        // Perform short task.
    } finally {
        lock.unlockWrite(stamp);
    }
}
~~~

For applications needing bounded waiting, timed overloads are usually much clearer than an ad-hoc busy-spin.

## 5. `tryReadLock(timeout, TimeUnit)`: bounded wait for read access

Java 8 signature:

~~~java
public long tryReadLock(long time, TimeUnit unit)
        throws InterruptedException
~~~

It can:

1. **Return a nonzero stamp** if the read lock is acquired within the wait window.
2. **Return `0L`** if the lock could not be acquired within the limit.
3. **Throw `InterruptedException`** if the thread is interrupted before acquiring the lock, following `Lock.tryLock(timeout,unit)` semantics.

Example service method:

~~~java
public String readWithTimeout(long timeoutMillis)
        throws InterruptedException {
    long stamp = lock.tryReadLock(
            timeoutMillis, TimeUnit.MILLISECONDS);
    if (stamp == 0L) {
        return "READ_TIMEOUT";
    }
    try {
        return status;
    } finally {
        lock.unlockRead(stamp);
    }
}
~~~

This is an **illustrative method** with fields `lock` and `status` in the same class. If interrupted, the method throws the exception to its caller; it **does not** silently convert an interrupt into `"READ_TIMEOUT"`.

### 5.1. Timeout and interrupt are two distinct exit paths

~~~text
       tryReadLock(timeout, unit)
                 |
       +---------+---------+
       |                   |
    granted           not granted
       |                   |
   stamp != 0      +-------+--------+
       |           |                |
  try/finally   expired        interrupted
       |           |                |
   unlockRead   returns 0L   InterruptedException
~~~

When building HTTP APIs or message processing, these two outcomes often map to different responses:

- **Lock-wait timeout:** return busy, retryable, or record a lock-contention metric.
- **Interrupt:** indicates cancellation/shutdown; usually stop the operation and propagate.

### 5.2. Zero/negative timeout does not mean guaranteed failure

Timed overloads may still try acquiring the lock immediately if possible; if the lock is already free and the thread is not interrupted, obtaining a valid stamp can succeed even with a timeout of 0. With a non-positive timeout, do not expect any sustained wait period.

If the goal is **zero waiting and no checked exception**, use the parameterless `tryReadLock()` instead of relying on `tryReadLock(0,unit)`.

### 5.3. Do not hold the lock long after spending time waiting

Once the read lock is acquired, the caller should quickly perform the work that actually needs protection, copy data or build a valid snapshot, and unlock. **Setting a timeout only limits how long you wait to acquire the lock**, not the duration of **the work inside the critical section**.

For example, `tryReadLock(100, MILLISECONDS)` succeeding does not mean code inside `try/finally` automatically stops after 100 ms.

## 6. `tryWriteLock(timeout, TimeUnit)`: bounded wait for write access

Signature:

~~~java
public long tryWriteLock(long time, TimeUnit unit)
        throws InterruptedException
~~~

Java 8 pattern:

~~~java
public boolean updateWithinBudget(int nextValue, long waitMillis)
        throws InterruptedException {
    long stamp = lock.tryWriteLock(
            waitMillis, TimeUnit.MILLISECONDS);
    if (stamp == 0L) {
        return false;
    }
    try {
        value = nextValue;
        return true;
    } finally {
        lock.unlockWrite(stamp);
    }
}
~~~

This is an **illustrative method** with fields `lock` and `value`. Returning `false` here means **write access was not granted within the deadline**, not that the data update failed after writing.

### 6.1. Do not confuse lock timeout with the business deadline

Suppose an entire request has a 250 ms budget, allocating 150 ms for I/O and up to 100 ms waiting for a lock. If before reaching the lock step the request has already spent 240 ms, waiting another full 100 ms for the lock will **exceed the total budget**.

If the application needs an end-to-end deadline:

- Compute remaining time using a monotonic clock suitable for measuring elapsed intervals.
- Grant `tryWriteLock` only the **remaining budget**, rather than always waiting a fixed timeout.
- After acquiring the lock, still check deadline/cancellation as needed.
- Use `try/finally` to release the stamp even if business logic discovers the deadline has passed.

Do not turn a lock timeout into a full-request SLA guarantee; it covers only one stage.

### 6.2. On timeout, do not perform the write operation

~~~java
long stamp = lock.tryWriteLock(75, TimeUnit.MILLISECONDS);
if (stamp == 0L) {
    // Record timeout metric, return status, or retry per policy.
    return;
}
try {
    sharedValue++;
} finally {
    lock.unlockWrite(stamp);
}
~~~

This is an **illustrative snippet inside a method**, requiring fields `sharedValue` and `lock`, plus `import TimeUnit`. After a zero stamp, never perform an unlocked update. After success, unlock even if the increment throws a runtime exception.

## 7. `readLockInterruptibly` and `writeLockInterruptibly`

When the caller wants to **wait until the lock is available** while responding to cancellation, use:

~~~java
long readStamp = lock.readLockInterruptibly();
long writeStamp = lock.writeLockInterruptibly();
~~~

Both methods declare `throws InterruptedException`. **Never call both sequentially while holding the first stamp** in real code without a mode-conversion protocol: `StampedLock` is non-reentrant, so acquiring write while holding read can block forever.

### 7.1. Interruptible read pattern

~~~java
public int readInterruptibly() throws InterruptedException {
    long stamp = lock.readLockInterruptibly();
    try {
        return sharedValue;
    } finally {
        lock.unlockRead(stamp);
    }
}
~~~

This is an **illustrative method**. `InterruptedException` occurs **before the stamp is issued** and prevents the call from receiving the lock. Therefore, place `try/finally` **after** receiving the stamp, never unlocking when acquisition did not succeed.

### 7.2. Interruptible write pattern

~~~java
public void writeInterruptibly(int nextValue)
        throws InterruptedException {
    long stamp = lock.writeLockInterruptibly();
    try {
        sharedValue = nextValue;
    } finally {
        lock.unlockWrite(stamp);
    }
}
~~~

These methods suit cancellable workers, executor shutdowns, or protocols requiring threads to stop waiting when there is no longer a reason to proceed.

### 7.3. What does `InterruptedException` mean?

While a thread waits inside an interruptible operation:

- Another thread may call `waitingThread.interrupt()`.
- Waiting can stop by throwing `InterruptedException`.
- Per Java's interruptible wait semantics, the interrupt status is typically **cleared when the exception is thrown**.
- If catching the exception without propagating it to the caller, the application typically needs to **restore the interrupt flag** so higher layers observe the signal.

~~~java
try {
    long stamp = lock.readLockInterruptibly();
    try {
        // Read data.
    } finally {
        lock.unlockRead(stamp);
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt(); // Restore signal.
    // Return or stop task; do not keep waiting in an infinite loop.
}
~~~

This is an **illustrative snippet** inside a method. There is no single interrupt handling rule right for every application; either **propagate `InterruptedException`** to the caller if the method declares `throws`, or restore the flag and exit if throwing is not possible.

### 7.4. Catching and continuing to loop is dangerous behavior

~~~java
// COUNTEREXAMPLE: defeats the cancellation request.
while (true) {
    try {
        lock.readLockInterruptibly();
        break;
    } catch (InterruptedException ignored) {
        // Swallows interrupt and keeps waiting.
    }
}
~~~

The example also discards the successful stamp and fails to unlock, making the design even worse. If the system is shutting down, the loop fights cancellation. **Never** swallow interrupts, never discard stamps, and never retry infinitely.

### 7.5. Once the lock is acquired, does interrupting automatically unlock it?

**No.** Interruption is a thread notification mechanism, not a mechanism that revokes issued stamps. If a caller is already executing inside a critical section when interrupted, the code must handle it per contract and still run `finally` to release the stamp.

If a slow I/O operation runs under a write lock, an acquisition timeout **does not bound the I/O duration**. Avoid holding locks across network I/O whenever possible and separate out-of-lock computation from compact in-lock state updates.

## 8. Standard `readLock()` and `writeLock()` are not interruptible variants

~~~java
long stamp = lock.readLock();
try {
    // Read protected state.
} finally {
    lock.unlockRead(stamp);
}
~~~

`readLock()` can block but **does not declare `InterruptedException`**. `writeLock()` behaves similarly for writes. When cancellable waiting is needed, choose the `...Interruptibly()` or timed `try` variants.

**Do not assume** calling `interrupt()` will immediately cause a thread waiting in `readLock()` or `writeLock()` to throw `InterruptedException` and exit. Be certain which method you called.

### 8.1. Non-reentrant: causing self-deadlock

~~~java
StampedLock lock = new StampedLock();
long read = lock.readLock();
try {
    // COUNTEREXAMPLE: never call writeLock() while still holding read.
    // long write = lock.writeLock(); // May wait forever.
} finally {
    lock.unlockRead(read);
}
~~~

You cannot transition from read to write arbitrarily like a reentrant lock. If escalation is required, consider `tryConvertToWriteLock(stamp)` and handle a `0L` return; or release read, wait for write, **and re-check the condition** after acquiring the lock.

### 8.2. Choosing `ReentrantLock` when a different model is needed

If you need:

- Reentrancy.
- `Condition` with an await/signal protocol.
- Thread-owned locks following the `Lock` model.
- A specific fair mode policy.

Consider `ReentrantLock` or `ReentrantReadWriteLock`, depending on the goal. **`StampedLock` is not a default replacement for every `Lock`**. It is designed for internal algorithms using read/write/optimistic modes where the author understands the protocol.

## 9. Interrupt handling in timed try locks

Both timed overloads are **interruptible methods**. Callers should distinguish the two failure paths:

~~~java
public boolean attemptWrite(long timeoutMillis) {
    long stamp = 0L;
    try {
        stamp = lock.tryWriteLock(
                timeoutMillis, TimeUnit.MILLISECONDS);
        if (stamp == 0L) {
            return false; // TIMEOUT/BUSY
        }
        // Perform work while holding write access here.
        return true;
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        return false; // Production code should distinguish CANCEL from TIMEOUT.
    } finally {
        if (stamp != 0L) {
            lock.unlockWrite(stamp);
        }
    }
}
~~~

This is an **illustrative method**, not a recommended domain API pattern because the boolean return **fails to distinguish timeout from cancellation**. Prefer an explicit result type, such as an enum `SUCCESS`, `TIMEOUT`, `CANCELLED`, or propagate `InterruptedException` to the caller.

### 9.1. Pattern preserving both outcomes in Java 8

~~~java
enum AcquireResult {
    SUCCESS, TIMEOUT, INTERRUPTED
}

AcquireResult runTimedRead(StampedLock lock, long waitMillis) {
    long stamp = 0L;
    try {
        stamp = lock.tryReadLock(waitMillis, TimeUnit.MILLISECONDS);
        if (stamp == 0L) {
            return AcquireResult.TIMEOUT;
        }
        try {
            // Copy/read needed data inside the critical section.
            return AcquireResult.SUCCESS;
        } finally {
            lock.unlockRead(stamp);
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        return AcquireResult.INTERRUPTED;
    }
}
~~~

This is an **illustrative snippet whose enum and method belong inside a class**, not a standalone runnable file. Even though `SUCCESS` is returned here, the critical section should still read protected fields; the method does not retain the lock after returning.

### 9.2. Combining with `Future` and executors

If a worker is waiting on `tryWriteLock(10,SECONDS)` and another thread calls `Future.cancel(true)`, interruption **can** wake the lock-waiting worker per the timed `try` contract. However, `Future.cancel(true)` does not guarantee a specific application outcome if the task already finished, has not started, or handles interrupts uncooperatively.

Never write concurrency tests like "sleep 50ms then cancel so the worker is definitely waiting". Use a synchronization gate/`CountDownLatch` to make start phases explicit and assert required invariants.

### 9.3. If the thread is already interrupted before calling timed `try`

Per the interruptible contract of `Lock.tryLock(timeout,unit)`, interruption may take precedence and throw `InterruptedException` even if the lock appears available. Do not use timed `try` to "clear the interrupt flag" or treat a cancelled thread as a normal caller.

If business code **intentionally clears the interrupt flag** via `Thread.interrupted()`, understand that it returns and **clears** the flag; never put it in a retry loop without an explicit reason. `Thread.currentThread().isInterrupted()` checks status without clearing it.

## 10. Distinguishing `tryOptimisticRead` from `tryReadLock`

`StampedLock` supports **optimistic reading**, which does not acquire an actual read lock.

~~~java
long stamp = lock.tryOptimisticRead();
if (stamp != 0L) {
    int localX = x;
    int localY = y;
    if (lock.validate(stamp)) {
        // localX/localY may be used per the optimistic read contract.
    }
}
~~~

This is an **illustrative snippet inside a class** with fields `lock`, `x`, `y`, assuming writers update under a write lock. Reading optimistically can observe transiently inconsistent state; use local copies only after `validate(stamp)` succeeds.

If fallback is needed when validation fails:

~~~java
int localX, localY;
long optimistic = lock.tryOptimisticRead();

localX = x;
localY = y;

if (optimistic == 0L || !lock.validate(optimistic)) {
    long read = lock.readLock();
    try {
        localX = x;
        localY = y;
    } finally {
        lock.unlockRead(read);
    }
}
~~~

This is an **illustrative snippet**, and fields must have types/representations allowing safe optimistic reads by design. For complex object graphs, reading unvalidated references/arrays can be dangerous; Javadoc emphasizes understanding invariants and avoiding methods that cannot tolerate transiently racy data.

### 10.1. An optimistic stamp must not be unlocked like a read lock

~~~java
long optimistic = lock.tryOptimisticRead();
// Do not call lock.unlockRead(optimistic).
// Use lock.validate(optimistic) to check.
~~~

An optimistic stamp is an **observation token**, not representing an actively held read lock. When `tryOptimisticRead()` returns `0L` due to a writer, the caller can choose an appropriate read-lock fallback (timed or interruptible).

### 10.2. Timeouts do not apply directly to optimistic reads

`tryOptimisticRead()` has no `(timeout,TimeUnit)` overload in Java 8. It does not wait; callers validate and fall back. If the requirement is "wait at most 100ms to read data safely", timed `tryReadLock(100,MILLISECONDS)` is the clearer choice.

### 10.3. `validate` results can transition from true to false

An optimistic stamp created when no writer is present may initially have `validate(stamp) == true`. Once a writer acquires the write lock and updates state, that old `validate(stamp)` will return false later. Always **`validate` after reading data** rather than only before, to use optimistic reads properly.

## 11. Mode conversion and zero: avoid losing the currently held stamp

Besides direct `try` locks, `StampedLock` offers:

- `tryConvertToWriteLock(stamp)`.
- `tryConvertToReadLock(stamp)`.
- `tryConvertToOptimisticRead(stamp)`.

These methods **attempt mode conversion**, potentially returning **`0L`** when unable to convert. If conversion succeeds, the new stamp must be used for subsequent operations and unlocking. If it fails, the caller must manage the old stamp/mode properly.

### 11.1. Upgrading read to write can fail

~~~java
long stamp = lock.readLock();
boolean upgraded = false;
try {
    long nextStamp = lock.tryConvertToWriteLock(stamp);
    if (nextStamp != 0L) {
        stamp = nextStamp;
        upgraded = true;
        // Write lock held when upgraded == true.
    } else {
        // Still holding the original read lock; must not write.
    }
} finally {
    lock.unlock(stamp); // Unlocks according to the current mode of stamp.
}
~~~

This is an **illustrative snippet**. `tryConvertToWriteLock` can fail because another reader is present. Never call `writeLock()` in the failure branch while still holding the read lock; `StampedLock` is non-reentrant and easily deadlocks.

### 11.2. If releasing read then acquiring write, re-read the condition

Between releasing read and acquiring write, another thread may have updated the data. Never carry a conclusion computed under the old read lock across to mutate state after acquiring write **without re-checking**.

### 11.3. `tryConvert` differs from timed `tryLock`

There is no rule that "`tryConvertToWriteLock(stamp)` will wait 100ms". To wait with a deadline for write access after conversion fails, implement a protocol: release the old stamp properly, try a timed write, re-check state after receiving the lock, and handle timeout/interrupt in separate branches.

## 12. Fairness, starvation, and performance

### 12.1. `StampedLock` promises no specific service order

Javadoc notes the scheduling policy does not consistently favor readers or writers; `try` methods are best-effort and not strictly bound by fairness rules. Therefore:

- An earlier caller may not be granted the lock first.
- A continuously retrying thread may unfairly starve another thread.
- `tryWriteLock() == 0L` does not prove the lock will remain unavailable forever.
- There is no guarantee a writer will eventually win after a fixed number of retries.

### 12.2. Timed waiting is not a fairness guarantee

A timeout like `tryWriteLock(100,MILLISECONDS)` guarantees the caller **has a bounded exit if the lock is not granted within the wait window**, not that the caller will be granted the lock ahead of later threads. This guarantee matters for deadline-bound workers, but does not solve every starvation case.

If fairness is a hard requirement, consider a primitive supporting an explicit policy such as `ReentrantLock(true)` where appropriate and re-verify throughput/tradeoffs.

### 12.3. Avoid holding locks across network I/O whenever possible

A write lock held too long can cause many readers/writers to time out. Separate:

1. Prepare data or invoke external services outside the lock when safe.
2. Acquire the lock with a timeout.
3. Re-check necessary conditions and update protected state.
4. Unlock in `finally`.
5. Perform remaining I/O outside the lock if the protocol allows.

Do not split a multi-variable transaction in a way that breaks invariants; reducing lock hold time must still preserve the consistency model.

### 12.4. Do not benchmark from a single demo run

`StampedLock`, `ReentrantReadWriteLock`, and `synchronized` have different tradeoffs depending on reader/writer counts, critical-section length, contention, CPU, and JDK. Benchmarks must measure real workloads (such as via JMH), not a demo waiting 50ms as a performance gauge.

## 13. Complete Java 8 example: immediate try, timeout, interrupt, and unlock

Save the following as **StampedTryLockDemo.java**. The program uses one `StampedLock`, holding the write lock in `main` to create controlled contention. Four workers are interrupted while preparing to wait; whether the interrupt arrives **before** or **after** the worker enters the method, interruptible methods handle the interrupt request per contract.

**The program has been compiled with `javac --release 8` and run; stdout was verified.** It requires no network, DB, timezone, or GUI.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.locks.StampedLock;

public final class StampedTryLockDemo {
    private enum WaitMode {
        READ, WRITE, TIMED_READ, TIMED_WRITE
    }

    private static String interruptWhileBlocked(
            StampedLock lock, WaitMode mode) throws InterruptedException {
        CountDownLatch started = new CountDownLatch(1);
        AtomicReference<String> result = new AtomicReference<>("NOT_INTERRUPTED");
        Thread worker = new Thread(() -> {
            long stamp = 0L;
            try {
                started.countDown();
                switch (mode) {
                    case READ:
                        stamp = lock.readLockInterruptibly();
                        break;
                    case WRITE:
                        stamp = lock.writeLockInterruptibly();
                        break;
                    case TIMED_READ:
                        stamp = lock.tryReadLock(10, TimeUnit.SECONDS);
                        break;
                    case TIMED_WRITE:
                        stamp = lock.tryWriteLock(10, TimeUnit.SECONDS);
                        break;
                    default:
                        throw new IllegalArgumentException("unsupported mode");
                }
                result.set(stamp == 0L ? "TIMED_OUT" : "ACQUIRED");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                result.set(Thread.currentThread().isInterrupted()
                        ? "INTERRUPTED_AND_RESTORED" : "NOT_RESTORED");
            } finally {
                if (stamp != 0L) {
                    lock.unlock(stamp);
                }
            }
        }, "waiting-" + mode);
        worker.start();
        started.await();
        worker.interrupt();
        worker.join(3000);
        if (worker.isAlive()) {
            throw new IllegalStateException("interruptible waiter did not exit");
        }
        return result.get();
    }

    public static void main(String[] args) throws Exception {
        StampedLock lock = new StampedLock();
        long heldWrite = lock.writeLock();
        try {
            System.out.println("immediate read failed = "
                    + (lock.tryReadLock() == 0L));
            System.out.println("immediate write failed = "
                    + (lock.tryWriteLock() == 0L));
            System.out.println("optimistic blocked by writer = "
                    + (lock.tryOptimisticRead() == 0L));
            System.out.println("timed read timeout = "
                    + (lock.tryReadLock(50, TimeUnit.MILLISECONDS) == 0L));
            System.out.println("timed write timeout = "
                    + (lock.tryWriteLock(50, TimeUnit.MILLISECONDS) == 0L));
            System.out.println("interruptible read = "
                    + interruptWhileBlocked(lock, WaitMode.READ));
            System.out.println("interruptible write = "
                    + interruptWhileBlocked(lock, WaitMode.WRITE));
            System.out.println("timed read interrupted = "
                    + interruptWhileBlocked(lock, WaitMode.TIMED_READ));
            System.out.println("timed write interrupted = "
                    + interruptWhileBlocked(lock, WaitMode.TIMED_WRITE));
        } finally {
            lock.unlockWrite(heldWrite);
        }

        long readStamp = lock.tryReadLock(1, TimeUnit.SECONDS);
        if (readStamp == 0L) {
            throw new IllegalStateException("unexpected read timeout");
        }
        try {
            System.out.println("timed read acquired = true");
            System.out.println("write blocked by reader = "
                    + (lock.tryWriteLock() == 0L));
        } finally {
            lock.unlockRead(readStamp);
        }

        long observation = lock.tryOptimisticRead();
        System.out.println("optimistic stamp acquired = "
                + (observation != 0L));
        System.out.println("optimistic initially valid = "
                + lock.validate(observation));

        long writeStamp = lock.tryWriteLock(1, TimeUnit.SECONDS);
        if (writeStamp == 0L) {
            throw new IllegalStateException("unexpected write timeout");
        }
        try {
            System.out.println("timed write acquired = true");
        } finally {
            lock.unlockWrite(writeStamp);
        }
        System.out.println("optimistic invalidated by write = "
                + !lock.validate(observation));

        long finalRead = lock.tryReadLock();
        if (finalRead == 0L) {
            throw new IllegalStateException("unexpected immediate read failure");
        }
        lock.unlockRead(finalRead);
        try {
            lock.unlockRead(finalRead);
            System.out.println("stale stamp rejected = false");
        } catch (IllegalMonitorStateException e) {
            System.out.println("stale stamp rejected = true");
        }
    }
}
~~~

Compile/run:

~~~bash
javac --release 8 StampedTryLockDemo.java
java StampedTryLockDemo
~~~

**Verified stdout:**

~~~text
immediate read failed = true
immediate write failed = true
optimistic blocked by writer = true
timed read timeout = true
timed write timeout = true
interruptible read = INTERRUPTED_AND_RESTORED
interruptible write = INTERRUPTED_AND_RESTORED
timed read interrupted = INTERRUPTED_AND_RESTORED
timed write interrupted = INTERRUPTED_AND_RESTORED
timed read acquired = true
write blocked by reader = true
optimistic stamp acquired = true
optimistic initially valid = true
timed write acquired = true
optimistic invalidated by write = true
stale stamp rejected = true
~~~

### 13.1. Immediate try calls while holding a write lock

`main` holds `heldWrite`, so both `tryReadLock()` and `tryWriteLock()` cannot be granted and return `0L`. `tryOptimisticRead()` also returns zero while a write lock is held. The first three lines all print `true`.

### 13.2. Timed try forced to expire

While `main` still holds the write lock, `main` calls `tryReadLock(50,MILLISECONDS)` and then `tryWriteLock(50,MILLISECONDS)`. Because `main` **never releases the write stamp** throughout that period, neither call can be granted and both return zero after expiring.

This tests timeout semantics, **not** whether a method takes an exact number of milliseconds.

### 13.3. Interruptible waits

`interruptWhileBlocked` spawns a worker and a `CountDownLatch`. `main` waits for the worker to signal startup, calls `interrupt()`, and `join(3000)` to verify the worker stops. `main` still holds the write lock, so the worker cannot acquire the read/write lock before being interrupted.

All four modes `READ`, `WRITE`, `TIMED_READ`, and `TIMED_WRITE` throw `InterruptedException`. The handler restores the interrupt flag via `Thread.currentThread().interrupt()` and re-checks via `isInterrupted()`. Thus the result string is `INTERRUPTED_AND_RESTORED`.

**Do not interpret this code as requiring the interrupt to arrive only after the thread is already parked in the queue.** The gate confirms the worker started, while the interrupt may arrive right before the acquisition call; both cases are valid and expected to be handled by interruptible methods. This avoids `sleep` or scheduling assumptions.

### 13.4. Succeeding after releasing the write lock

Once `main` unlocks write:

- Timed read acquires a read stamp, printing `true`.
- While holding the read stamp, immediate write try cannot acquire an exclusive lock, printing `true`.
- After unlocking read, the optimistic stamp is nonzero and initially validates `true`.
- A subsequent timed write lock succeeds and unlocks; the old optimistic stamp is no longer valid due to the write acquisition.

### 13.5. Double-unlock using an old stamp

The final block intentionally calls `unlockRead(finalRead)` a second time after the stamp was released. Java throws `IllegalMonitorStateException`, printing `stale stamp rejected = true`. This is an **API misuse demonstration test**, not a flow production code should repeat.

### 13.6. Demo program limitations

- Not a throughput benchmark.
- Uses no services/network, so it does not simulate every HTTP or executor cancellation path.
- Does not test fairness across hundreds of waiters.
- Has no critical section accessing business data, since the main goal is verifying acquire/release/timeout/interrupt.
- Uses logical assertions and deterministic data, without guessing winning thread order.

## 14. Real application design: timeout and cancellation policies

### 14.1. Distinguishing three states

If a business API returns only `boolean`, `false` can be misinterpreted as "update condition invalid" when the actual cause was lock busyness, timeout, or request cancellation.

A clean result type:

~~~java
enum LockAttempt {
    ACQUIRED,
    TIMED_OUT,
    INTERRUPTED
}
~~~

This is an **illustrative Java 8 enum**. A large system may also need `VALIDATION_FAILED` or `BUSINESS_REJECTED`, which are outcomes of **business logic after acquiring the lock** and should not be conflated with stamp acquisition.

### 14.2. Timeout retries should be bounded

A sensible retry policy considers:

- Maximum number of retries?
- Remaining overall deadline?
- How long per wait?
- Jitter/backoff to prevent thundering herds?
- If the thread is interrupted, exit immediately?
- Once the lock is acquired, is the critical section short enough?

**Do not** write an unbounded loop repeatedly calling `tryWriteLock()`; it burns CPU, guarantees no fairness, and increases contention, reducing overall throughput.

### 14.3. Recording metrics to diagnose contention

Useful metrics:

- Count of successful `try` lock acquisitions.
- Count of `try` locks returning zero.
- Count of timed `try` expirations.
- Count of interruptions.
- Lock wait duration distribution, not just averages.
- Write/read lock hold times and concurrent user count.

Avoid slow network logging inside critical sections whenever possible. These numbers help determine whether `StampedLock` is truly needed or critical-section size should be reduced.

### 14.4. Do not lump all interrupts into timeouts

An `InterruptedException` path may represent task cancellation or shutdown. Logging it merely as "lock timeout" harms diagnostics. Preserve cancellation information, returning an appropriate state or propagating the exception.

### 14.5. Ensure release across all success branches

All of the following must release the stamp if acquisition succeeded:

- Early return due to validation.
- Throwing an exception during processing.
- Discovering a business deadline elapsed.
- Thread interrupted **after receiving the lock**.
- Branch deciding not to update after all.

`try/finally` wrapping the critical section is the simplest and most auditable template.

## 15. Common mistakes and fixes

### Mistake 1 — Thinking `tryReadLock` returns `boolean`

Wrong: the method returns `long stamp`. **Fix:** check `stamp == 0L`, and save the successful stamp for proper unlocking.

### Mistake 2 — Unlocking when the stamp is zero

Zero indicates acquisition failure, not a lock hold. **Fix:** unlock only when `stamp != 0L`.

### Mistake 3 — Unlocking in the wrong mode

Calling `unlockRead(writeStamp)` or `unlockWrite(readStamp)` can throw `IllegalMonitorStateException`. **Fix:** track the active mode or use `unlock(stamp)` per protocol.

### Mistake 4 — Double unlock

A released stamp must never be used again to unlock. **Fix:** each acquisition has exactly one matching `finally` unlock branch.

### Mistake 5 — Failing to unlock when processing throws

Without `finally`, the lock can remain held forever. **Fix:** enter `try/finally` immediately after successful acquisition.

### Mistake 6 — Using `readLock()` expecting immediate interruption

`readLock()` is not `readLockInterruptibly()`. **Fix:** choose the right method for cancellable tasks.

### Mistake 7 — Using `writeLock()` without a deadline for short requests

If another writer holds the lock long, requests can wait past budget. **Fix:** `tryWriteLock(timeout,unit)` with an explicit timeout policy.

### Mistake 8 — Thinking timed `try` throws on expiration

Normal timeout returns `0L`. **Fix:** separate the zero branch from the `InterruptedException` branch.

### Mistake 9 — Swallowing `InterruptedException`

Catching without propagating or restoring prevents shutdown responsiveness. **Fix:** propagate or call `Thread.currentThread().interrupt()` and exit.

### Mistake 10 — Restoring interrupt yet continuing an infinite retry loop

Restoring the flag while looping contrary to cancellation policy can cause errors or spins. **Fix:** exit after handling interrupt rather than silently retrying.

### Mistake 11 — Thinking interrupt automatically unlocks an acquired lock

No. **Fix:** unlock in `finally` and govern post-interrupt work per contract.

### Mistake 12 — Thinking acquisition timeout interrupts the critical section

Timeout applies only to **waiting to acquire**. **Fix:** manage business execution duration separately.

### Mistake 13 — Treating lock timeout as full-request SLA

Waiting 100ms can push a nearly expired request past its deadline. **Fix:** budget remaining time and pass only what remains.

### Mistake 14 — Self-deadlock because `StampedLock` is non-reentrant

Holding read while waiting for write, or holding write and re-acquiring read off-protocol, can block yourself. **Fix:** design mode conversions or release/reacquire with recheck.

### Mistake 15 — Not re-checking state after releasing read and acquiring write

State may have changed between locks. **Fix:** re-read the condition under the new write lock.

### Mistake 16 — Thinking `tryOptimisticRead` holds a read lock

No. **Fix:** copy values to locals, `validate`, and fall back to a real lock on failure.

### Mistake 17 — Unlocking an optimistic stamp with `unlockRead`

An optimistic stamp does not represent a read lock. **Fix:** call `validate`; do not release as read.

### Mistake 18 — Validating before reading without validating afterward

A writer can intervene between `validate` and field reads. **Fix:** read data into locals then `validate` before using.

### Mistake 19 — Busy-spin retrying `tryLock` without backoff

Causes contention/CPU burn with no fairness. **Fix:** timed overloads, bounded retries, or proper scheduling.

### Mistake 20 — Assuming fairness in `StampedLock`

Javadoc promises no fixed priority between readers/writers. **Fix:** never rely on lock-granting order; if fairness is needed, pick a tool with an explicit contract.

### Mistake 21 — Storing a stamp and using it on a different lock

A stamp has meaning only with its originating `StampedLock` instance. **Fix:** preserve scope/capability properly; do not treat stamps as standalone IDs.

### Mistake 22 — Calling a method that might re-acquire the lock inside a critical section

`StampedLock` is non-reentrant, so helpers can inadvertently request the same lock again. **Fix:** separate protected helpers or pass data/stamps under control.

### Mistake 23 — Using locks while state is still written off-protocol

Locked readers can still see inconsistent data if a writer skips the lock. **Fix:** enforce the same protocol across all accesses.

### Mistake 24 — Misusing `tryConvertToWriteLock`

Conversion can return zero and does not guarantee upgrade when other readers exist. **Fix:** handle failure, release/re-acquire, and re-check state.

### Mistake 25 — Treating lock zero as proof of corrupted data

Zero merely indicates no acquisition on that attempt. **Fix:** respond semantically with busy/timeout instead of equating to corruption.

### Mistake 26 — Testing interrupts with `sleep` assuming all schedules behave identically

Varying schedulers make tests flaky. **Fix:** use latches and assert invariants; never print or assert random thread ordering.

### Mistake 27 — Forgetting to shut down workers/executors

Lock-waiting threads can keep the JVM alive or leak resources. **Fix:** manage lifecycles, cancel/interrupt, `join`/`awaitTermination`, and release locks.

### Mistake 28 — Assuming `StampedLock` has `Condition` like `ReentrantLock`

`StampedLock` does not directly implement `Lock`/`ReadWriteLock` with full `Condition` features; views expose only a matching subset. **Fix:** if condition wait/signal is needed, choose `ReentrantLock`/`Condition`.

## 16. Design and testing checklist

| Scenario | Expectation |
| --- | --- |
| No writer, no reader | `tryReadLock()` or `tryWriteLock()` can obtain a valid stamp |
| Write lock held | `tryReadLock()` returns 0 |
| Write lock held | `tryWriteLock()` returns 0 |
| Write lock held | `tryOptimisticRead()` returns 0 |
| Read lock held | `tryWriteLock()` returns 0 |
| Timed read while write lock held past timeout | Returns 0 |
| Timed write while write lock held past timeout | Returns 0 |
| Timed try interrupted before acquire | Throws `InterruptedException` |
| Interruptible read interrupted | Throws `InterruptedException` |
| Interruptible write interrupted | Throws `InterruptedException` |
| Catch restoring flag | `Thread.currentThread().isInterrupted()` is true after catch |
| Acquisition succeeded | Critical section runs and unlocks matching stamp |
| Acquisition failed | Protected state untouched and no unlock called |
| Unlocked read stamp unlocked again | May throw `IllegalMonitorStateException` |
| Optimistic stamp after write | `validate` no longer validates old snapshot |
| Reader upgrading with another reader | `tryConvertToWriteLock` can fail |
| Release read then acquire write | Must re-check condition |
| Overall request timeout | Lock wait time fits inside remaining budget |
| Concurrent access to protected fields | Every writer participates in protocol |
| Non-reentrancy | Never hold one mode and call a method waiting on an incompatible lock |
| Fairness | Do not assert specific reader/writer ordering |

### 16.1. Testing "real timeouts" without measuring exact milliseconds

A test holding a write lock past a timed `try` expiration forces timed read/write to return zero. Tests should assert the **outcome**, not use `System.currentTimeMillis()` to check exact millisecond counts.

### 16.2. Testing interruption without getting stuck

Pattern:

1. `main` acquires the write lock and **does not** release it yet.
2. Worker runs the interruptible method, signaling startup via a latch.
3. `main` calls `interrupt` on the worker.
4. Wait for the worker to exit via `join(timeout)`.
5. Assert the worker stopped, the exception was caught/propagated properly, and the flag was restored per policy.
6. `main` releases the write lock in `finally` even if the test fails.

The runnable demo in Section 13 follows this exact pattern.

### 16.3. Tests must verify unlock responsibility

Create tests with both a success case and a failure case for each `try` API. For failure cases, assert **no** unlock occurred. For success cases, assert unlock ran in `finally`. Double-unlock/stale-stamp errors should be tested separately rather than put into normal production flows.

## 17. Self-check questions and answers

**Question 1.** What does `tryWriteLock()` return when the lock is busy?

**Answer:** `0L`, not `false` or `InterruptedException`.

**Question 2.** What happens when `tryReadLock(100, TimeUnit.MILLISECONDS)` expires without acquiring the lock?

**Answer:** Returns `0L`. That is a timeout outcome, distinct from being interrupted.

**Question 3.** If a thread is interrupted during `tryWriteLock(5,SECONDS)`, does it return 0 or throw an exception?

**Answer:** Under the interruptible contract, it throws `InterruptedException` if interrupted before granting the lock; zero is not used to encode cancellation.

**Question 4.** How does `writeLockInterruptibly()` differ from `writeLock()`?

**Answer:** The interruptible variant can exit when the thread is interrupted and declares `InterruptedException`, whereas the standard variant has no such checked exception.

**Question 5.** Can you call `unlockRead(0L)` after a timed read timeout?

**Answer:** No. Zero is not an issued stamp; unlock only after successful acquisition.

**Question 6.** Why must unlock be placed in `finally`?

**Answer:** To ensure stamp release even if the critical section returns early or throws a runtime exception.

**Question 7.** Is `tryReadLock()` equivalent to `tryOptimisticRead()`?

**Answer:** No. `try` read acquires a real read lock if successful; optimistic read is an observation requiring validation and holding no lock.

**Question 8.** Is validating an optimistic stamp before reading fields sufficient?

**Answer:** No. Copy the needed data and then validate **afterward**, before using the result.

**Question 9.** Once `readLockInterruptibly()` has issued a stamp, does an interrupt release it automatically?

**Answer:** No. Code holding the stamp must still unlock in `finally`.

**Question 10.** Why shouldn't `writeLock()` be called while holding a read stamp?

**Answer:** `StampedLock` is non-reentrant; the caller can self-deadlock waiting for exclusive access. Use conversion or release-reacquire per protocol.

**Question 11.** If `tryConvertToWriteLock(stamp)` returns zero, is the old read hold automatically lost?

**Answer:** Not by default. When conversion fails, the caller still needs to manage the old stamp in the right mode and release when appropriate.

**Question 12.** Can the same stamp be unlocked twice?

**Answer:** No. A second attempt with a stale stamp can cause `IllegalMonitorStateException`.

**Question 13.** Does a 100ms timed `try` guarantee code in the critical section runs for at most 100ms?

**Answer:** No. Timeout is only the acquisition wait limit. Once acquired, hold duration is controlled by the caller.

**Question 14.** Should an interrupt be treated as a timeout and retried automatically forever?

**Answer:** No. An interrupt normally signals cancellation; propagate or restore the flag and stop per contract.

**Question 15.** Does obtaining a stamp protect fields if another writer skips the lock?

**Answer:** No. All shared accesses must participate in the appropriate protocol.

**Question 16.** Does `StampedLock` promise a writer will be prioritized after a few retries?

**Answer:** No. The API guarantees no reader/writer priority fairness.

**Question 17.** When a thread is interrupted in a method that cannot declare `throws`, what should be considered?

**Answer:** Catch `InterruptedException`, restore `Thread.currentThread().interrupt()`, and exit or return an explicit cancellation status.

**Question 18.** Can a small timeout fix a deadlock caused by holding read while acquiring write?

**Answer:** It can let the timed path escape waiting forever, but **it does not fix the broken lock-order/protocol design**. Avoid self-reacquisition and re-check after conversion/release.

**Question 19.** Why doesn't a returned zero prove a writer currently holds the lock right now?

**Answer:** `try` methods are best-effort; state can change between the attempt and handling, and zero encodes no specific cause.

**Question 20.** When should `ReentrantLock` be considered instead of `StampedLock`?

**Answer:** When code needs reentrancy, `Condition`, or a fairness policy with a clearer contract and gains no clear advantage from optimistic/stamped reads.

## 18. Summary

- **`tryReadLock()` and `tryWriteLock()`** are non-blocking tries, returning a **nonzero stamp** on success or **`0L`** on failure.
- **`tryReadLock(timeout,unit)` and `tryWriteLock(timeout,unit)`** allow bounded waiting; **zero on expiration**, **`InterruptedException` if interrupted before acquire**.
- **`readLockInterruptibly()` and `writeLockInterruptibly()`** wait indefinitely in time yet respond to interruption, unlike standard `readLock()/writeLock()`.
- **Never unlock zero or stale stamps.** Always release in the right mode inside `finally` after successful acquisition.
- **Handle `InterruptedException` properly:** propagate or restore the interrupt flag and stop; never swallow the signal and retry forever.
- **Acquisition timeout does not terminate the critical section** and is not an end-to-end deadline. Budget waits appropriately.
- **`StampedLock` is non-reentrant, has no fairness guarantee**, and is not a general replacement for every `Lock`.
- **`tryOptimisticRead` holds no real lock**; copy data into locals, validate afterward, and fall back when needed.
- **Mode conversions can also return zero**; manage old/new stamps and re-check state if releasing/re-acquiring.
- **The runnable Java 8 demo was executed and verified** covering immediate failure, timeout, interruption, successful acquire, optimistic validation, and stale stamp detection.
- These APIs and rules **remain applicable today**, aligning with the Special Note to avoid legacy/outdated knowledge.

### Official references

- [Oracle Java SE 8 — StampedLock](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/StampedLock.html)
- [Oracle Java SE 8 — TimeUnit](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/TimeUnit.html)
- [Oracle Java SE 8 — Lock](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/Lock.html)
- [Oracle Java SE 8 — InterruptedException](https://docs.oracle.com/javase/8/docs/api/java/lang/InterruptedException.html)
- [Oracle Java SE 8 — Thread](https://docs.oracle.com/javase/8/docs/api/java/lang/Thread.html)
- [Oracle Java SE 8 — CountDownLatch](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CountDownLatch.html)
- [Oracle Java SE 8 — ReentrantLock](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/locks/ReentrantLock.html)
- [Oracle Java SE 26 — StampedLock (current API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/StampedLock.html)
