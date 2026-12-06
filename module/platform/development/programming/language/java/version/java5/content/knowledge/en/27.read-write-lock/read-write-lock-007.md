# Why Upgrading a Read Lock to a Write Lock Is Disallowed

`ReadWriteLock` allows multiple threads to read state concurrently while only one thread may write at a time. This organization is useful when data is read frequently and updated infrequently. However, a pitfall that easily causes deadlock is **trying to acquire the write lock while the thread is still holding the read lock**.

With `ReentrantReadWriteLock`, a thread can downgrade from a write lock to a read lock, but cannot upgrade directly from a read lock to a write lock. The safe pattern is to release all read holds, acquire the write lock, and then re-check the condition before updating. The time window between the two lock holdings allows other threads to modify the data, so the re-check step is mandatory.

This lesson belongs to the **ReadWriteLock** chapter of module `JAVA_VERSION_JAVA5`. The content focuses strictly on synchronization APIs still applicable in modern Java: `ReentrantReadWriteLock`, `Lock`, `Condition` where relevant, and `StampedLock` as an alternative with a different stamp conversion mechanism.

## 1. Why Distinguish Lock Upgrading and Downgrading?

A `ReadWriteLock` provides two locks:

- **Read lock:** multiple threads can hold it concurrently if no writer holds the lock.
- **Write lock:** only one thread may hold it; while a writer owns the lock, other readers and writers must wait.

The two transitions have different meanings:

| Transition | Meaning |
| --- | --- |
| Read → Write (upgrade) | A reading thread wants to become a writer without releasing read access |
| Write → Read (downgrade) | A writer additionally acquires the read lock and then releases the write lock, continuing to read under the read lock |

Downgrading can be useful when finishing an update while needing to read or use the new state while preventing other writers from changing it. Direct upgrading, on the other hand, creates a circular waiting problem: a writer needs all read holds to be released, including the read hold held by the thread waiting for the write lock itself.

## 2. `ReentrantReadWriteLock` Does Not Support Read → Write Upgrading

Suppose threads A and B both hold the read lock. Both detect that an update is needed and try to acquire the write lock:

```text
Thread A                         Thread B
   |                                |
   | giữ read lock                  | giữ read lock
   | yêu cầu write lock             | yêu cầu write lock
   | chờ mọi read lock được nhả     | chờ mọi read lock được nhả
   |                                |
   +--------- cùng giữ read --------+

Không thread nào nhả read lock vì đang chờ write lock.
=> Deadlock.
```

The write lock can only be granted when no readers remain. A thread holding a read lock cannot wait for the write lock hoping to release the read lock after acquiring the write lock; those two steps form an unbreakable waiting cycle.

Even if only one thread holds the read lock, that thread still cannot acquire the write lock this way. Reentrancy of `ReentrantReadWriteLock` does not mean a read hold automatically converts into a write hold.

## 3. Why Can `writeLock().lock()` Hang Indefinitely?

The following example has a design flaw:

```java
ReentrantReadWriteLock rw = new ReentrantReadWriteLock();

rw.readLock().lock();
try {
    if (needsUpdate()) {
        rw.writeLock().lock(); // Có thể chờ mãi vì vẫn giữ read lock.
        try {
            update();
        } finally {
            rw.writeLock().unlock();
        }
    }
} finally {
    rw.readLock().unlock();
}
```

A thread holding the read lock enters `writeLock().lock()`. The write lock waits for all readers to leave the lock, yet the thread's own read hold is only released in the outer `finally`, after `lock()` returns. `lock()` cannot return because the read hold is still present.

This is a lock-ordering deadlock. It is not solved by increasing the thread count, increasing caller timeouts, or changing the fairness policy.

## 4. `tryLock()` Does Not Make Upgrading Safe

Someone might try:

```java
rw.readLock().lock();
try {
    if (rw.writeLock().tryLock()) {
        try {
            update();
        } finally {
            rw.writeLock().unlock();
        }
    }
} finally {
    rw.readLock().unlock();
}
```

While the thread still holds the read lock, the write lock cannot be granted because that read hold still exists. `tryLock()` typically returns `false` immediately instead of waiting; it avoids hanging on that call itself, but does not perform a read → write transition.

The `tryLock(timeout, unit)` overload also does not resolve the waiting cycle if the thread keeps holding the read lock throughout the wait. It merely bounds the wait duration and then returns `false` or throws `InterruptedException`.

Do not use `lock()`, `lockInterruptibly()`, or timed `tryLock()` variants as an upgrade mechanism while still holding the read lock.

## 5. Safe Pattern: Release Read, Acquire Write, Re-check

The standard pattern with `ReentrantReadWriteLock` is:

1. Acquire the read lock to quickly check state.
2. If no update is needed, return the result while still protecting the read.
3. If an update is needed, release the read lock.
4. Acquire the write lock.
5. Re-check the condition under the write lock.
6. Update only if the condition is still true.

Example:

```java
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class Cache {
    private final ReentrantReadWriteLock lock =
        new ReentrantReadWriteLock();

    private boolean stale = true;
    private Data value;

    private static final class Data {
        // Dữ liệu cache minh họa.
    }

    public Data get() {
        lock.readLock().lock();
        try {
            if (!stale) {
                return value;
            }
        } finally {
            lock.readLock().unlock();
        }

        lock.writeLock().lock();
        try {
            // Bắt buộc kiểm tra lại vì thread khác có thể đã refresh.
            if (stale) {
                value = rebuildFromLocalState();
                stale = false;
            }
            return value;
        } finally {
            lock.writeLock().unlock();
        }
    }

    private Data rebuildFromLocalState() {
        // Tính toán từ trạng thái được bảo vệ bởi lock.
        return new Data();
    }
}
```

After releasing the read lock, another thread may acquire the write lock and update `value` and `stale`. When the current thread acquires the write lock, the `stale` condition may have already become `false`; re-checking prevents doing the same work twice or overwriting a newer result.

In the example, `rebuildFromLocalState()` only represents a short local computation. Avoid calling network I/O, slow queries, or uncontrolled callbacks while holding the write lock. If expensive computation is required, move reading/preparing data outside the lock region and validate the version/state before publishing the result under the write lock.

## 6. Why Must You Re-check the Condition Under the Write Lock?

Between releasing the read lock and acquiring the write lock, there is a gap:

```text
Thread A                         Thread B
   |                                |
   | read: stale = true             |
   | unlock read                    |
   |                                | lấy write lock
   |                                | refresh cache
   |                                | stale = false
   |                                | unlock write
   | lấy write lock                 |
   | kiểm tra lại stale             |
   | thấy false                     |
   | bỏ qua refresh                  |
```

If thread A uses the old check result without re-checking, it can refresh redundantly or overwrite the state thread B just created. Re-checking under the write lock is a core part of this pattern, not an optional optimization.

If the data has a version or generation, you can compare the version read earlier with the current version to decide whether to publish a result prepared outside the lock.

## 7. Using `lockInterruptibly()` When Waiting for the Write Lock

If waiting for the write lock must be cancellable when a thread shuts down or a request is cancelled, you can use:

```java
rw.writeLock().lockInterruptibly();
try {
    if (needsUpdate()) {
        update();
    }
} finally {
    rw.writeLock().unlock();
}
```

This method can throw `InterruptedException` if the thread is interrupted while waiting. If the exception is propagated, the caller decides how to handle it. If caught locally and not propagated, restore the interrupt flag when appropriate:

```java
try {
    rw.writeLock().lockInterruptibly();
    try {
        updateIfNeeded();
    } finally {
        rw.writeLock().unlock();
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
```

In this upgrade pattern, the read lock has already been released before waiting for the write lock. Therefore, when interrupted, the thread is not stuck holding the read lock while waiting for the writer.

## 8. Waiting for the Write Lock with a Timeout

If the caller only has a finite wait budget, use:

```java
boolean acquired = rw.writeLock()
    .tryLock(200, TimeUnit.MILLISECONDS);

if (!acquired) {
    handleLockTimeout();
    return;
}

try {
    updateIfNeeded();
} finally {
    rw.writeLock().unlock();
}
```

The timeout bounds the time spent waiting to acquire the write lock after the read lock has been released. It does not automatically impose a deadline on the update operation itself and does not guarantee that the thread will be scheduled to run on time.

When the timeout expires, a clear policy is needed: return a busy status, use existing data if valid, retry later, or offload the work to an executor. Do not hold the read lock while waiting on a timed write lock for the purpose of upgrading.

## 9. Write → Read Downgrading Is Supported

`ReentrantReadWriteLock` allows a writer to acquire the read lock while holding the write lock. Then the writer releases the write lock and continues holding the read lock:

```java
ReentrantReadWriteLock rw = new ReentrantReadWriteLock();
Lock readLock = rw.readLock();
Lock writeLock = rw.writeLock();

writeLock.lock();
try {
    updateSharedState();
    readLock.lock(); // Lấy read lock trước khi nhả write lock.
} finally {
    writeLock.unlock();
}

try {
    useUpdatedState();
} finally {
    readLock.unlock();
}
```

This order matters:

1. Hold the write lock exclusively.
2. Update the state.
3. Acquire the read lock while still holding the write lock.
4. Release the write lock.
5. Continue reading under the read lock.

Do not release the write lock first and acquire the read lock afterward. Doing so allows another writer to alter the data in the gap, leaving the original thread no longer protecting the state it intended to read.

## 10. When Is Lock Downgrading Used?

Downgrading is useful when you need to update data and then read or serve subsequent read operations without allowing another writer to slip in between the update step and the start of reading.

Examples:

- Reload configuration under the write lock, then read the configuration snapshot under the read lock.
- Update metadata and then compute results based on the new state.
- Replace a data structure and continue traversing it while preventing other writers from modifying it.

After releasing the write lock, other readers can also acquire the read lock. Other writers must still wait until all read locks are released.

## 11. Do Not Confuse Downgrading with Upgrading

| Characteristic | Read → Write | Write → Read |
| --- | --- | --- |
| Directly supported by `ReentrantReadWriteLock`? | No | Yes |
| How to perform | Release read, acquire write, re-check | Acquire read while still holding write, then release write |
| Unprotected gap? | Yes, between the two lock acquisitions | No, if read is acquired before releasing write |
| Need to re-check state? | Yes, because another thread may update in the gap | Usually no re-check needed solely for the lock transition; the write lock protected the transition |
| Main risk | Deadlock if holding read while waiting for write; stale check if not re-checking | Releasing write before acquiring read breaks protection continuity |

## 12. `StampedLock` and Best-Effort Stamp Conversion

`StampedLock` offers a different API from `ReentrantReadWriteLock`. It has:

- Read locks with stamps.
- Write locks with stamps.
- Optimistic reads.
- Conversion methods such as `tryConvertToWriteLock(stamp)`.

`tryConvertToWriteLock(stamp)` attempts to convert the current stamp to a write lock without always releasing and reacquiring. This is a **best-effort** operation: if conditions allow, the method returns a new write-lock stamp; otherwise, it returns `0L`.

For a read-lock stamp, conversion typically succeeds only when there is no writer and no other reader holding the lock. If other readers remain, the method returns `0L` rather than waiting for them to release.

Example:

```java
long stamp = stampedLock.readLock();
try {
    if (needsUpdate()) {
        long writeStamp = stampedLock.tryConvertToWriteLock(stamp);
        if (writeStamp != 0L) {
            stamp = writeStamp;
            update();
        } else {
            // Chuyển đổi thất bại; stamp read ban đầu vẫn còn hiệu lực.
            stampedLock.unlockRead(stamp);
            stamp = 0L;

            long acquiredWrite = stampedLock.writeLock();
            stamp = acquiredWrite;
            if (needsUpdate()) {
                update();
            }
        }
    }
} finally {
    if (stamp != 0L) {
        stampedLock.unlock(stamp);
    }
}
```

If conversion fails, the example above releases the read stamp, acquires the write lock, and re-checks `needsUpdate()`. Re-checking is necessary because state may have changed during the gap.

`StampedLock` is not a drop-in replacement for `ReentrantReadWriteLock`: it is non-reentrant, does not provide `Condition`, and stamps must be managed carefully. Do not nest lock acquisitions in a way that assumes the lock can reenter.

## 13. Optimistic Read Is Not a Read Lock

`StampedLock.tryOptimisticRead()` returns a stamp for optimistic reading without holding a read lock. After reading the necessary fields, you must call `validate(stamp)`:

```java
long stamp = lock.tryOptimisticRead();
long currentValue = value;

if (!lock.validate(stamp)) {
    stamp = lock.readLock();
    try {
        currentValue = value;
    } finally {
        lock.unlockRead(stamp);
    }
}
```

If validation fails, the optimistically read data may have been modified by a writer; you must acquire the read lock and re-read. Do not use optimistic read results before validating.

Optimistic read suits state that is read often, written rarely, and where read operations can re-read when validation fails. It does not establish read lock ownership, so an optimistic stamp cannot be treated as a held read lock to upgrade.

## 14. Limitations and Trade-offs of `StampedLock`

`StampedLock` can be useful when the workload suits optimistic reads and stamp conversion, but consider:

- Non-reentrant: a thread must not reacquire the same lock as with `ReentrantLock`.
- No `Condition`; do not use it as a lock with condition queues.
- A stamp is a token that must be kept and released with the matching type.
- Optimistic reads require validation and may require re-reading.
- Does not provide a fairness policy like the fair constructor of `ReentrantLock`.
- Stamp conversion can fail; callers must have a fallback branch.

Choose `StampedLock` after measuring the workload and thoroughly understanding the stamp protocol. If you need reentrancy, conditions, or simpler, easier-to-verify code, `ReentrantReadWriteLock` may be more suitable.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Holding read lock and calling `writeLock().lock()` | Thread waits for its own read hold to be released | Release the read lock before acquiring the write lock |
| Calling `writeLock().tryLock()` while still holding read lock and assuming it upgraded | The call does not convert a read hold into a write hold | Use the release-read/acquire-write/recheck pattern |
| Releasing read then acquiring write without re-checking | Can perform redundant updates or overwrite newer state | Check the predicate under the write lock |
| Acquiring write lock before releasing read lock | Can deadlock | Do not hold read while waiting for write |
| Releasing write before acquiring read during downgrade | Another writer can slip in and change data | Acquire the read lock first and then release write |
| Using `StampedLock` as a reentrant lock | Can self-block or misuse stamps | Design non-nested stamp acquire/release flows |
| Omitting `validate()` after optimistic read | Using data that may have been altered by a writer | Validate; if failed, re-read under the read lock |
| Assuming timeout puts a deadline on updates | Timeout only limits lock waiting | Manage deadlines and work duration separately |
| Holding write lock during slow I/O | Other readers and writers are blocked for a long time | Move I/O out of the critical section and validate before publishing |

## 16. Practice Exercises

### Exercise 1: Deadlock Analysis

A thread calls `readLock().lock()` and then calls `writeLock().lock()` before releasing the read lock.

**Question:** Why can the thread wait forever?

**Answer:** The write lock requires no remaining read holds. The thread waiting for write still holds its own read hold and only releases it in code after the blocked call.

### Exercise 2: Choosing a Safe Upgrade Pattern

A cache is checked under the read lock. If the cache is stale, it must be refreshed under the write lock.

**Answer:** Check under the read lock, release the read lock, acquire the write lock, re-check stale, and only then refresh. Do not treat the check result from before releasing the read lock as still valid.

### Exercise 3: Write → Read Transition

After updating configuration, a thread needs to read the new configuration while other writers are not yet allowed to change it.

**Answer:** Hold the write lock, update, acquire the read lock, and then release the write lock. Continue reading under the read lock and finally release the read lock.

### Exercise 4: Failed `StampedLock` Conversion

`tryConvertToWriteLock(stamp)` returns `0L`.

**Question:** What should be done?

**Answer:** If the initial stamp was a read lock, release the read stamp, acquire the write lock in the standard way, re-check the condition, and update. Do not use the `0L` stamp to unlock.

### Exercise 5: Choosing a Lock Type

A component needs reentrancy and two separate conditions for producer/consumer.

**Hint:** `ReentrantLock` or `ReentrantReadWriteLock` depending on the read/write model. `StampedLock` does not provide reentrancy or `Condition`, so it does not fit this requirement.

## 17. Rules for Modern Java

1. Do not attempt to upgrade directly from the read lock to the write lock of `ReentrantReadWriteLock`.
2. When writing is needed after a read, release the read lock, acquire the write lock, and then re-check the condition.
3. Use `lockInterruptibly()` or timed `tryLock()` when waiting needs to respond to interrupts or be time-bounded.
4. Downgrade by acquiring the read lock while still holding the write lock, and only then release the write lock.
5. Do not release write before acquiring read if you must ensure state does not change between the two phases.
6. With `StampedLock`, treat `tryConvertToWriteLock()` as a best-effort conversion and always have a fallback branch when it returns `0L`.
7. Do not use `StampedLock` as a reentrant lock or a lock with `Condition`.
8. Validate every optimistic read before using its result; if validation fails, re-read under the read lock.
9. Keep critical sections short and avoid slow I/O or callbacks while holding the write lock.
10. Measure contention, read/write ratio, and latency before choosing between `ReentrantReadWriteLock` and `StampedLock`.

The upgrade restriction is a consequence of the exclusion rule between readers and writers. With `ReentrantReadWriteLock`, the release-read/acquire-write/recheck pattern avoids deadlock and ensures write decisions are based on the latest state. When best-effort stamp conversion and optimistic reads are needed, `StampedLock` is an alternative, though it comes with a stricter lock management protocol.
