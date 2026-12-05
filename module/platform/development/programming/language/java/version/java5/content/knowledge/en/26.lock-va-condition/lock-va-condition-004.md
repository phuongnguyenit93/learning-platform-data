# tryLock and Timed Lock Acquisition

## 1. Why try acquiring a lock instead of always waiting?

When multiple threads access a mutable state concurrently, locks help protect critical sections. With `Lock` and `ReentrantLock`, the usual approach is to call `lock()` and then perform the work. If the lock is currently held by another thread, the caller must wait until the lock is acquired.

In some situations, waiting indefinitely is unsuitable:

- A request has a deadline and cannot spend its entire budget waiting for a lock.
- A background task should only run when no other execution is holding the resource.
- The system needs to skip or defer work when contention occurs.
- An operation needs multiple locks and wants to avoid holding the first lock for too long while waiting for the second lock.
- A thread needs to be able to cancel waiting when it receives an interrupt.

`tryLock()` and `tryLock(timeout, unit)` provide two options:

- **Try immediately:** if the lock is free, acquire it; if it is held, return `false` immediately.
- **Try within a deadline:** if the lock is free, acquire it; if it is held, wait at most the specified duration, then return `false` if it expires.

These are standard APIs since Java 5 and continue to be used in modern Java. They help applications control wait time and choose behavior when lock contention happens.

After this lesson, you can:

1. Distinguish `tryLock()` from `lock()` and `lockInterruptibly()`.
2. Use `tryLock(timeout, unit)` to bound wait time.
3. Release the lock properly only when acquisition succeeded.
4. Understand the interaction between tryLock and fairness of `ReentrantLock`.
5. Handle interrupts, timeouts, and fallbacks according to business deadlines.
6. Use tryLock to reduce circular-wait risk when multiple locks are needed.
7. Recognize situations where tryLock does not solve deadlock or starvation.

## 2. Lock acquisition methods in Lock

The `Lock` interface provides multiple ways to acquire:

| Method | When the lock is held | Interruptible while waiting? | Result |
| --- | --- | --- | --- |
| `lock()` | Wait until the lock is acquired | Does not throw `InterruptedException` | No return value |
| `lockInterruptibly()` | Wait until the lock is acquired or interrupted | Yes | Throws `InterruptedException` if interrupted |
| `tryLock()` | Do not wait; try once | No | `true` if acquired, otherwise `false` |
| `tryLock(timeout, unit)` | Wait at most the deadline | Yes | `true` if acquired, `false` if timed out |

`tryLock(timeout, unit)` can also throw `InterruptedException`. When this method throws an exception due to interrupt, the thread's interrupt status is cleared according to the contract of interruptible operations. The caller must propagate the exception, end the work, or restore the interrupt status if it cannot propagate it.

### 2.1. Non-blocking tryLock()

Example:

```java
Lock lock = new ReentrantLock();

if (lock.tryLock()) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    handleContention();
}
```

If the lock is free, the caller owns the lock and can enter the critical section. If the lock is held, the method returns `false` immediately; the caller must not access the state protected by the lock as if it had acquired it.

This is a suitable choice when the application has clear alternative behavior, such as skipping a duplicate refresh or returning a busy status to the caller.

### 2.2. Bounded waiting with tryLock(timeout, unit)

Example:

```java
Lock lock = new ReentrantLock();

boolean acquired = lock.tryLock(200, TimeUnit.MILLISECONDS);

if (!acquired) {
    return; // Hết thời gian chờ, chưa sở hữu lock.
}

try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

The caller can wait at most 200 ms to acquire the lock. If successful, it must unlock in `finally`. If it returns false, do not call unlock because the thread does not own the lock.

Actual elapsed time can be affected by the scheduler and operating system; the timeout is a logical bound for waiting per the API, not a hard real-time guarantee accurate to the millisecond.

### 2.3. Do not confuse timeout with execution time

`tryLock(200, MILLISECONDS)` limits the time **waiting to acquire the lock**. After acquiring the lock, the critical section can run for another 5 seconds or longer.

If the business operation has an overall deadline, account for all of:

- Lock wait time.
- Critical section execution time.
- External service call time.
- Cleanup and result return time.

Do not treat a lock timeout as if it automatically sets a deadline for the entire request.

## 3. Lock ownership rules and finally

Locks typically bind ownership to the thread that acquired them. Only the owning thread may validly call `unlock()` for implementations like `ReentrantLock`.

Safe pattern:

```java
if (lock.tryLock()) {
    try {
        performCriticalSection();
    } finally {
        lock.unlock();
    }
}
```

Incorrect pattern:

```java
try {
    if (!lock.tryLock()) {
        return;
    }

    performCriticalSection();
} finally {
    lock.unlock(); // Sai nếu tryLock trả false.
}
```

In the incorrect pattern, `finally` always runs even when `tryLock()` returns false. Calling unlock without owning the lock can throw `IllegalMonitorStateException` and mask the initial processing outcome.

If you need readable code with multiple branches, store the acquisition result and only unlock when acquired:

```java
boolean acquired = false;

try {
    acquired = lock.tryLock(100, TimeUnit.MILLISECONDS);
    if (!acquired) {
        return;
    }

    performCriticalSection();
} finally {
    if (acquired) {
        lock.unlock();
    }
}
```

With `ReentrantLock`, the lock is reentrant: the same thread can reacquire the lock it already owns. Each successful acquisition increments the hold count; a matching number of unlocks is required for the lock to actually be released.

## 4. Complete example: trying to lock when updating a cache

An application has multiple requests asking to refresh a cache concurrently. Only one thread needs to execute the refresh; other requests can skip if a refresh is already running.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

public final class CacheRefresher {
    private final ReentrantLock refreshLock = new ReentrantLock();

    public boolean refreshIfIdle() {
        if (!refreshLock.tryLock()) {
            return false; // Một lần refresh khác đang giữ lock.
        }

        try {
            refreshCacheFromSource();
            return true;
        } finally {
            refreshLock.unlock();
        }
    }

    private void refreshCacheFromSource() {
        // Đọc dữ liệu mới và cập nhật cache trong critical section.
    }
}
```

Meaning:

- The first request acquires the lock and runs the refresh.
- Requests arriving while the refresh is running receive `false` immediately.
- Requests that do not need to queue up for the same work can be skipped.
- The lock is released even if the refresh throws an exception.

This approach is only suitable when skipping a duplicate refresh is acceptable. If a request must receive the latest data, a different protocol is needed, such as waiting on the Future of the current refresh, using a completion state, or enqueuing the request.

You should not return `false` and assume the cache is guaranteed to be refreshed successfully; the thread holding the lock might fail. If the refresh outcome affects business logic, observe errors and freshness state.

## 5. Timed operation example and interrupt handling

`tryLock(timeout, unit)` can throw `InterruptedException`. The method should clearly decide whether to propagate the exception or handle it locally.

Example of a method that can propagate the exception:

```java
boolean updateWithTimeout(Lock lock)
        throws InterruptedException {

    if (!lock.tryLock(300, TimeUnit.MILLISECONDS)) {
        return false;
    }

    try {
        updateSharedState();
        return true;
    } finally {
        lock.unlock();
    }
}
```

The caller receives one of three outcomes:

- `true`: lock acquired and updated successfully.
- `false`: wait time expired, lock not owned.
- `InterruptedException`: thread was asked to stop waiting.

If the method cannot declare checked exceptions, restore the interrupt status and exit or return a cancellation signal per contract:

```java
boolean updateWithoutCheckedException(Lock lock) {
    boolean acquired = false;

    try {
        acquired = lock.tryLock(300, TimeUnit.MILLISECONDS);
        if (!acquired) {
            return false;
        }

        updateSharedState();
        return true;
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        return false;
    } finally {
        if (acquired) {
            lock.unlock();
        }
    }
}
```

Do not catch `InterruptedException` and keep waiting or continue work as normal. An interrupt is a control signal; propagate it or restore the status if the current method cannot propagate the exception.

## 6. Fairness and barging behavior of ReentrantLock

`ReentrantLock` can be created with a fair policy:

```java
ReentrantLock fairLock = new ReentrantLock(true);
ReentrantLock nonFairLock = new ReentrantLock(false);
```

A fair lock attempts to grant access in order of threads that have waited longer. A non-fair lock allows a new thread to grab the lock ahead of waiting threads in some situations; this approach generally has better throughput, though a thread may wait a long time.

Note an important difference:

- `tryLock()` does not join the fairness queue like a normal acquisition. If the lock is free, it can acquire immediately even if other threads are waiting on a fair lock. This is **barging** behavior.
- `tryLock(timeout, unit)` respects the fairness policy of a fair `ReentrantLock` when it must contend to acquire.
- If you want a nearly instantaneous attempt that still respects fairness and checks interrupts, use `tryLock(0, TimeUnit.SECONDS)`.

Example:

```java
ReentrantLock fairLock = new ReentrantLock(true);

// Có thể barging ngay cả khi thread khác đang xếp hàng:
boolean acquired = fairLock.tryLock();

// Lần thử timeout bằng 0 tuân theo fairness của fair lock:
boolean fairAttempt =
        fairLock.tryLock(0, TimeUnit.SECONDS);
```

Fairness does not guarantee CPU execution order or when a thread will be scheduled CPU time. It is a lock contention policy, not a guarantee that all threads complete in FIFO order.

### 6.1. When to choose a fair lock?

A fair lock can be useful when wait times across threads need balancing and starvation due to lock contention is a concern. In return, coordination overhead can reduce throughput.

Do not enable fairness just thinking it is always better. Measure throughput, tail latency, and actual wait times in a representative workload.

### 6.2. When to choose a non-fair lock?

Non-fair lock is usually the default of `ReentrantLock`. It fits when throughput is the priority and it is acceptable that a newly arriving thread occasionally acquires the lock ahead of a waiting thread.

If the application has per-request deadlines, a fair lock does not replace timeouts. You still need to bound wait time and handle cases where acquisition fails.

## 7. Using tryLock to reduce deadlock risk when multiple locks are needed

Deadlock can appear when threads acquire multiple locks in opposite orders:

```text
Thread A: giữ lockX -> chờ lockY
Thread B: giữ lockY -> chờ lockX
```

A fundamental way to reduce risk is using a consistent global lock order. If ordering cannot be guaranteed, you can try acquiring the second lock with a timeout; if it fails, release the already-acquired lock and retry or return an error.

Example:

```java
boolean transferWithTimeout(
        Lock accountA,
        Lock accountB,
        long timeout,
        TimeUnit unit) throws InterruptedException {

    long budget = unit.toNanos(timeout);
    long deadline = System.nanoTime() + budget;

    boolean lockedA = false;
    boolean lockedB = false;

    try {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0
                || !accountA.tryLock(remaining, TimeUnit.NANOSECONDS)) {
            return false;
        }
        lockedA = true;

        remaining = deadline - System.nanoTime();
        if (remaining <= 0
                || !accountB.tryLock(remaining, TimeUnit.NANOSECONDS)) {
            return false;
        }
        lockedB = true;

        transferBalance();
        return true;
    } finally {
        if (lockedB) {
            accountB.unlock();
        }
        if (lockedA) {
            accountA.unlock();
        }
    }
}
```

The code uses a single shared deadline so total wait time across two locks does not double into two independent timeouts. Releasing locks in reverse order of acquisition makes the locked region structure easier to inspect.

This is an illustrative example; in real code, the two accounts must be selected by stable identifiers and update operations must preserve business invariants.

### 7.1. Why release the first lock if the second lock fails?

If a thread acquires lock A and waits too long for lock B, it continues holding resource A and may block other threads from progressing. When failing to acquire lock B within the deadline, releasing A reduces resource hold time.

However, if code has already made partial changes under lock A before failing at lock B, releasing A does not automatically roll back the changes. Acquire all required locks before mutating state or use appropriate transactions/rollback.

### 7.2. TryLock does not automatically eliminate all deadlocks

TryLock can avoid some infinite-wait situations when coordinating multiple locks, but does not guarantee the entire system is deadlock-free:

- Code might still call `lock()` in another branch.
- Tasks might hold monitors or resources outside the lock being tried.
- Two threads might repeatedly acquire and release locks without progressing (livelock).
- A thread might hold a lock while waiting on I/O or a Future.
- Retry logic might cause starvation without proper backoff or fairness.

Prefer consistent lock ordering. Use timed tryLock as an additional safeguard when truly needed.

## 8. Deadline, retry, and backoff

A common mistake is looping tryLock infinitely:

```java
while (!lock.tryLock()) {
    // Thử liên tục.
}
```

This is a busy spin. It can saturate CPU, make it harder for the lock-holding thread to get scheduled CPU time, and destabilize the system.

If business logic allows retries, set limits:

- Overall deadline.
- Maximum retry attempts.
- Increasing backoff interval or jitter.
- Policy when deadline expires: return busy, skip, enqueue, or fallback.

Simple retry with backoff example:

```java
boolean acquired = false;

for (int attempt = 0; attempt < 3; attempt++) {
    if (lock.tryLock()) {
        acquired = true;
        break;
    }

    TimeUnit.MILLISECONDS.sleep(20L * (attempt + 1));
}

if (!acquired) {
    return false;
}

try {
    performCriticalSection();
    return true;
} finally {
    lock.unlock();
}
```

This example illustrates limiting retry attempts, but `sleep` creates no memory guarantees and is not a synchronization mechanism. In production, retries must have a deadline and handle `InterruptedException` properly; backoff duration should also be tuned according to load.

### 8.1. Do not reset timeout on each retry

If each iteration calls `tryLock(500, MILLISECONDS)`, total wait time can multiply to many times 500 ms. If the business operation sets an overall deadline, compute remaining time from a starting mark using `System.nanoTime()` and pass the remaining portion to each attempt.

Use `nanoTime()` for measuring elapsed time, not `currentTimeMillis()`, because the wall-clock can shift.

## 9. Handling contention: what to do when tryLock returns false?

`false` only indicates that the attempt did not acquire the lock. It does not indicate which thread is holding the lock, how much longer that work will take, or the current state of protected data.

Some common fallbacks:

| Context | Behavior when lock cannot be acquired |
| --- | --- |
| Periodic cache refresh | Skip duplicate refresh, record metric |
| Interactive request | Return busy status or retry within deadline |
| Deferrable batch | Put request into a queue |
| Data with a safe copy | Use snapshot/stale read if business logic allows |
| Critical update | Bounded retry or report error for caller to handle |
| Multiple locks | Release acquired lock, backoff, then retry |

Do not choose a fallback that silently changes business semantics. For example, skipping a refresh may be acceptable; skipping a balance update or recording an order is not.

### 9.1. Do not access protected state after failure

Incorrect:

```java
if (!lock.tryLock()) {
    return sharedState.value; // Không có bảo vệ của lock.
}
```

If `sharedState` is only safe while holding the lock, reading it after tryLock fails is a data race or invariant violation. Only fall back to a stale read if there is another publication mechanism, such as an immutable snapshot published via a volatile reference.

## 10. Memory visibility and successful tryLock

Standard `Lock` implementations provide memory synchronization semantics corresponding to monitor lock/unlock: a successful unlock operation happens-before a subsequent successful lock on the same lock.

When `tryLock()` or `tryLock(timeout, unit)` returns true, the thread has acquired the lock and can access the protected state per the lock protocol. When the method returns false, there is no lock ownership and no visibility guarantee may be inferred as from a successful acquisition.

Example:

```java
private final Lock lock = new ReentrantLock();
private int value;

void increment() {
    lock.lock();
    try {
        value++;
    } finally {
        lock.unlock();
    }
}

int tryRead() {
    if (!lock.tryLock()) {
        throw new IllegalStateException("State is busy");
    }

    try {
        return value;
    } finally {
        lock.unlock();
    }
}
```

Both methods protect `value` using the same lock. `tryRead()` only reads when acquisition succeeds; otherwise, it reports busy instead of reading outside the critical section.

Do not mix locked accesses with unlocked accesses to the same mutable state unless another synchronization protocol has been thoroughly proven.

## 11. ReentrantLock and Condition

`Condition` is typically created from a lock:

```java
ReentrantLock lock = new ReentrantLock();
Condition changed = lock.newCondition();
```

`Condition.await()` temporarily releases the lock while waiting and reacquires the lock before returning or throwing an exception per contract. The condition must always be checked in a loop because await can wake up spuriously or state can change before the thread reacquires the lock.

Example:

```java
lock.lock();
try {
    while (!ready) {
        changed.await();
    }
    consume();
} finally {
    lock.unlock();
}
```

If acquired via `tryLock()`, Condition can be used inside the critical section under the same ownership rules. However, `await()` is a conditional wait operation, not a lock acquisition timeout. Use `await(timeout, unit)` when needing to bound condition wait time; distinguish it from `tryLock(timeout, unit)` which bounds initial lock acquisition time.

## 12. Practical example: updating two accounts

A transfer transaction needs to lock two accounts to avoid concurrent updates corrupting balances. If each request has a deadline, it can try to acquire both locks within a shared time limit.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

final class Account {
    final long id;
    final ReentrantLock lock = new ReentrantLock();
    long balance;

    Account(long id, long balance) {
        this.id = id;
        this.balance = balance;
    }
}

final class TransferService {

    boolean transfer(
            Account from,
            Account to,
            long amount,
            long timeout,
            TimeUnit unit) throws InterruptedException {

        if (from == to || amount <= 0) {
            throw new IllegalArgumentException();
        }

        long deadline = System.nanoTime() + unit.toNanos(timeout);
        Account first = from.id < to.id ? from : to;
        Account second = from.id < to.id ? to : from;

        boolean firstLocked = false;
        boolean secondLocked = false;

        try {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0
                    || !first.lock.tryLock(
                            remaining, TimeUnit.NANOSECONDS)) {
                return false;
            }
            firstLocked = true;

            remaining = deadline - System.nanoTime();
            if (remaining <= 0
                    || !second.lock.tryLock(
                            remaining, TimeUnit.NANOSECONDS)) {
                return false;
            }
            secondLocked = true;

            if (from.balance < amount) {
                return false;
            }

            from.balance -= amount;
            to.balance += amount;
            return true;
        } finally {
            if (secondLocked) {
                second.lock.unlock();
            }
            if (firstLocked) {
                first.lock.unlock();
            }
        }
    }
}
```

The example uses lock ordering by account ID to avoid two requests locking in opposite order. A shared deadline limits total time spent waiting for both locks. If the second lock cannot be acquired, the first lock is released in finally.

In a real system, you need to add balance validation, overflow checks, persistence, transactions, and idempotency. This example only illustrates lock coordination; in-JVM locks do not replace database transactions or distributed transaction processing mechanisms.

## 13. Common mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Calling unlock even when tryLock returns false | Throws IllegalMonitorStateException | Only unlock when acquired |
| Not unlocking in finally | Exceptions leave lock held forever | Use try/finally |
| Thinking tryLock(timeout) bounds the whole critical section | Work after acquire can still run long | Set a separate deadline for the whole operation |
| Using tryLock() on a fair lock and expecting FIFO | Can barge ahead of waiting threads | Use timed tryLock(0, unit) if fairness must be respected |
| Retrying continuously without backoff | Busy spin and high CPU | Limit retries, backoff, and deadline |
| Resetting timeout on each retry | Total wait time exceeds deadline | Compute remaining time from a shared deadline |
| Reading protected state when acquisition fails | Data race or broken invariant | Use a fallback with separate publication or return busy |
| Holding lock when calling slow I/O | Other threads blocked long, higher contention | Separate I/O out of critical section if safe |
| Thinking tryLock always prevents deadlock | Deadlock via other resources or livelock can still happen | Consistent lock order and dependency review |
| Using a fair lock instead of a timeout | Threads can still wait too long | Use deadline-based timeouts |
| Treating false as a system error | Misses normal fallback opportunities | Define semantics when the lock is busy |

## 14. Self-assessment exercises

### Exercise 1. Immediate tryLock

A thread calls `tryLock()` when the lock is held by another thread. Does the method wait? What is the return value?

**Answer:** Does not wait; returns `false` immediately. The caller does not own the lock and must not call unlock.

### Exercise 2. Timed tryLock

A thread calls `tryLock(100, MILLISECONDS)`. What are the possible outcomes?

**Answer:** Returns true if acquired within the deadline; returns false if the deadline expires without acquiring; throws InterruptedException if the thread is interrupted while waiting.

### Exercise 3. Unlock in finally

Why not place `lock.unlock()` in finally outside the branch checking the tryLock result?

**Answer:** finally always runs even when tryLock returns false. Unlocking without owning the lock throws IllegalMonitorStateException. Only unlock when acquisition succeeded.

### Exercise 4. Fair lock and barging

A ReentrantLock is created with fair=true. A new thread calls `tryLock()` right as the lock becomes free while another thread is waiting. Can the new thread acquire the lock?

**Answer:** Yes. tryLock() does not wait and can barge even on a fair lock. Use tryLock(0, unit) if fairness must be respected.

### Exercise 5. Two-lock deadline

A method must acquire lock A then B within a total deadline of 300 ms. If each timed tryLock call is given 300 ms separately, how long can waiting take?

**Answer:** Nearly 600 ms, excluding overhead. Create one shared deadline and pass the remaining time to the subsequent acquisition.

### Exercise 6. Does timeout stop the work?

A request times out waiting for a lock. Does it automatically cancel the thread holding the lock?

**Answer:** No. Timeout only makes the caller stop waiting to acquire the lock. The thread holding the lock continues its work per its own logic.

### Exercise 7. Multiple locks

Why should lock A be released if A was acquired but B could not be acquired within the deadline?

**Answer:** Reduces hold time on resource A and helps other threads make progress. If state was modified earlier, rollback or a transaction is needed; simply releasing the lock does not undo changes.

### Exercise 8. Memory visibility

`tryLock()` returns false. Can the caller read a variable protected by the lock and rely on the failed attempt to believe the data is synchronized?

**Answer:** No. A failed attempt does not acquire the lock, so the caller has no right to access protected state under the lock protocol. Another publication mechanism is required for lock-free reading.

## 15. Production checklist for using tryLock

1. Is there a clear reason to skip or bound lock wait time?
2. If tryLock returns false, will business logic fall back, retry, enqueue, or return busy?
3. Are you only unlocking when acquisition succeeded and always using finally?
4. Is the wait deadline within the request's overall deadline?
5. If multiple locks must be acquired, is there a global lock order or a shared deadline?
6. When timed out, are previously acquired locks released?
7. Is InterruptedException handled and interrupt status restored properly?
8. Is fairness actually necessary? Is barging of tryLock() understood?
9. Are there retry loops causing busy spin or livelock?
10. Are locks held when calling I/O, waiting on Futures, or accessing slow services?
11. Is protected state read after acquisition failure?
12. Are there metrics for acquisition success, contention, timeout, and lock hold duration?
13. Are high contention, interrupt, timeout, and shutdown tested?
14. Are business invariants protected throughout the critical section?

## 16. Reference materials

- [Java SE 25 API — `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): lock contract, tryLock, timed acquisition, interrupt, and memory synchronization.
- [Java SE 25 API — `ReentrantLock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): reentrancy, fairness, barging, and tryLock overloads.
- [Java SE 25 API — `Condition`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): condition waiting, timeout, and interruption.
- [Java SE 25 API — `TimeUnit`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html): converting and representing wait durations.
- [Java SE 25 API — `Thread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): interrupt status and cooperative cancellation.

**Remember:** `tryLock()` tries to acquire the lock immediately and returns false if busy; `tryLock(timeout, unit)` allows waiting within a deadline and can be interrupted. Only access protected state and unlock after successful acquisition. With multiple locks, use consistent ordering or a shared deadline and release acquired locks if the next step fails. TryLock is a contention-control tool; it does not replace ownership, cleanup, transactions, or cycle-free dependency design.
