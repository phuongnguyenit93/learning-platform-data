# Condition Support on the Write Lock

## 1. Why Is Condition Only Attached to the Write Lock?

`ReadWriteLock` allows multiple threads to read concurrently, while only one writer thread may hold exclusive access. With `ReentrantReadWriteLock`, the two locks provided are `ReadLock` and `WriteLock`. Both implement the `Lock` contract, but their ability to create wait conditions is not the same:

- `writeLock().newCondition()` creates a `Condition`.
- `readLock().newCondition()` throws `UnsupportedOperationException`.

This reflects the different roles of the two lock types. A `Condition` needs an exclusive lock so a waiter can check a predicate, temporarily release protection over the state while waiting, and then reacquire that lock before continuing. The read lock allows multiple threads to own it concurrently, so it does not provide the exclusive wait/release/wakeup protocol that `Condition` requires.

In applications, a condition attached to the write lock is commonly used to wait for state changes: a new data version being published, work becoming ready, the system transitioning to a closed state, or a business condition reaching a threshold.

`ReadWriteLock`, `ReentrantReadWriteLock`, and `Condition` are all standard APIs still applicable in modern Java. This lesson focuses on the write lock's contract, how to wait and signal properly, and mistakes that easily cause deadlocks.

## 2. ReadWriteLock Consists of Read Lock and Write Lock

`ReadWriteLock` is an interface providing two `Lock` objects:

| Lock | Access Rights | Purpose |
| --- | --- | --- |
| `readLock()` | Multiple readers can hold concurrently; conflicts with writer | Read shared state |
| `writeLock()` | Exclusive; conflicts with readers and other writers | Modify state and protect invariants |

The commonly used implementation is `ReentrantReadWriteLock`:

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReentrantReadWriteLock rwLock = new ReentrantReadWriteLock();
Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();
```

Multiple threads can hold the read lock concurrently, but a writer can acquire the write lock only when no other reader or writer holds a conflicting lock. When a thread holds the write lock, it can also acquire the read lock and then release the write lock to perform lock downgrading. The reverse direction—upgrading from read lock to write lock—is not directly supported.

## 3. Creating a Condition from WriteLock

`ReadWriteLock` does not have a `newCondition()` method directly. We call this method on the `Lock` returned from `writeLock()`:

```java
ReentrantReadWriteLock rwLock = new ReentrantReadWriteLock();
Lock writeLock = rwLock.writeLock();
Condition changed = writeLock.newCondition();
```

The `Condition` is bound to the exact write lock that created it. Every `await`, `signal`, and `signalAll` operation on the condition must be performed while the thread owns the corresponding write lock.

Multiple conditions can be created from the same write lock:

```java
Condition dataAvailable = writeLock.newCondition();
Condition closed = writeLock.newCondition();
Condition versionAdvanced = writeLock.newCondition();
```

The conditions have separate wait sets, yet share the same write lock protecting the state. Separating conditions by predicate helps wake up the right group of waiters, like the `notEmpty`/`notFull` pattern of a bounded buffer.

### 3.1. ReadLock Does Not Support Condition

The following code compiles, but throws `UnsupportedOperationException` at runtime:

```java
Condition condition = rwLock.readLock().newCondition();
```

This is a limitation explicitly documented in the `ReentrantReadWriteLock.ReadLock` API. Do not try to use the read lock to create a condition or assume that because `ReadLock` implements `Lock`, every `Lock` method is supported equally.

## 4. Why Is Condition Unsuitable for ReadLock?

A condition waiting on a predicate must coordinate three operations:

1. Check the predicate while holding protection over the state.
2. If the predicate is not yet true, register the waiter and atomically release the protection when transitioning to waiting.
3. Upon waking up, reacquire protection before checking the predicate again.

With a write lock, only one writer owns exclusive access. `await()` can release write ownership, let another writer acquire the lock and modify the predicate; afterward the waiter is signaled and reacquires the write lock before continuing.

A read lock, by contrast, is a shared lock: multiple readers own it concurrently. If a reader could call `await()` to release read access with similar semantics, the API would have to define releasing and restoring one share of shared ownership while other readers still hold the lock. `ReadLock` does not provide such a `Condition` protocol. Therefore, the implementation specifies that `newCondition()` on the read lock throws `UnsupportedOperationException`.

When you need to wait for a state protected by a read-write lock, use the write lock's condition. The waiting thread must acquire the write lock to check the predicate and call `await`; after the condition is satisfied, it can release the write lock and acquire the read lock to read a snapshot.

## 5. Rules for await, signal, and signalAll

Pattern example:

```java
writeLock.lock();
try {
    while (!conditionIsSatisfied()) {
        changed.await();
    }
    useUpdatedState();
} finally {
    writeLock.unlock();
}
```

State-updating thread:

```java
writeLock.lock();
try {
    updateState();
    changed.signalAll();
} finally {
    writeLock.unlock();
}
```

Rules to remember:

- Call `await()` while holding the exact write lock bound to the condition.
- Call `signal()` or `signalAll()` while holding that write lock.
- Update the predicate before signaling, within the same lock region.
- Always check the predicate in a `while` loop, never `if`.
- The waiter only continues after being woken up and reacquiring the write lock.
- `signal()` wakes one waiter; `signalAll()` wakes all waiters on the condition.

### 5.1. Why Is `while` Needed?

`await()` can return due to a spurious wakeup. In addition, after a waiter is signaled, another writer may modify the state before the waiter reacquires the write lock. Thus, a signal only means the predicate may have changed; the waiter must re-check the actual condition.

### 5.2. Choosing `signal` or `signalAll`?

| Scenario | Usually Appropriate Choice |
| --- | --- |
| Only one waiter can make progress after an update | `signal()` |
| Multiple waiters have different predicates and can become satisfied together | `signalAll()` |
| System shuts down and all waiters must wake up to exit | `signalAll()` |
| One update makes multiple waiters eligible simultaneously | `signalAll()` or signaling enough times per protocol |

`signalAll()` can wake multiple waiters that then contend for the same write lock. They must re-check their predicates; those that still cannot proceed will resume waiting. Use it when you need to ensure every potentially eligible waiter is woken up, rather than calling it blindly after every update.

## 6. `await` Releases the Write Lock and Reacquires It Before Returning

When a waiter calls `condition.await()`:

1. The thread must currently own the write lock.
2. The `Condition` places the thread in the wait set and releases the write lock while transitioning to waiting.
3. Another writer can acquire the write lock, update state, and call `signal`.
4. The waiter is woken up, but does not run immediately; it must compete to reacquire the write lock.
5. `await()` returns only after the waiter reacquires the write lock.

`ReentrantReadWriteLock.WriteLock` provides condition semantics similar to `ReentrantLock`. If the thread holds the write lock multiple times due to reentrancy, awaiting releases write ownership and restores the hold count when the waiter resumes.

Therefore, the standard structure remains acquiring the lock, `try/finally`, waiting inside `while`, and releasing the lock in `finally`. If `await()` throws `InterruptedException`, the thread has also reacquired the write lock before the exception propagates, so `finally` must still run `unlock()`.

## 7. Example: Waiting for a Data Version to Be Updated

Suppose a component publishes configuration with an increasing version number. Readers can request to wait until the configuration reaches a minimum version. State is protected by `ReentrantReadWriteLock`:

- `publish()` uses the write lock to update the value and version, then wakes waiters.
- `awaitVersion()` uses the write lock and a condition attached to the write lock to wait for the predicate `version >= target`.
- `read()` uses the read lock to obtain an immutable snapshot.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class VersionedConfig {
    private final ReentrantReadWriteLock rwLock =
            new ReentrantReadWriteLock();
    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();
    private final Condition versionAdvanced = writeLock.newCondition();

    private long version;
    private String value;

    public VersionedConfig(String initialValue) {
        this.version = 0L;
        this.value = initialValue;
    }

    public void publish(String newValue) {
        writeLock.lock();
        try {
            value = newValue;
            version++;
            versionAdvanced.signalAll();
        } finally {
            writeLock.unlock();
        }
    }

    public boolean awaitVersion(long target, long timeout, TimeUnit unit)
            throws InterruptedException {
        long remaining = unit.toNanos(timeout);
        writeLock.lockInterruptibly();
        try {
            while (version < target) {
                if (remaining <= 0L) {
                    return false;
                }
                remaining = versionAdvanced.awaitNanos(remaining);
            }
            return true;
        } finally {
            writeLock.unlock();
        }
    }

    public Snapshot read() {
        readLock.lock();
        try {
            return new Snapshot(version, value);
        } finally {
            readLock.unlock();
        }
    }

    public static final class Snapshot {
        private final long version;
        private final String value;

        private Snapshot(long version, String value) {
            this.version = version;
            this.value = value;
        }

        public long getVersion() {
            return version;
        }

        public String getValue() {
            return value;
        }
    }
}
```

Usage example:

```java
VersionedConfig config = new VersionedConfig("v1");

// Một luồng khác có thể gọi config.publish("v2").
boolean ready = config.awaitVersion(1L, 2, TimeUnit.SECONDS);
if (ready) {
    VersionedConfig.Snapshot snapshot = config.read();
    System.out.println(snapshot.getVersion());
    System.out.println(snapshot.getValue());
}
```

In a real application, the thread calling `awaitVersion` typically runs concurrently with the publishing thread; if called sequentially as in the snippet without any thread publishing, the method will wait until the timeout expires.

### 7.1. Why Does `awaitVersion` Use the Write Lock Even Though It Only Waits?

The `Condition` is created from the write lock, so the waiter must own the write lock to call `await`. The predicate `version < target` is also read under that same write lock. When `awaitNanos` releases the write lock, the publisher can acquire the lock, increment `version`, and signal. The waiter then reacquires the write lock, checks the predicate in `while`, and returns only when `target` is reached or the timeout expires.

After `awaitVersion` returns, `finally` has released the write lock. The caller calls `read()` to obtain a snapshot under the read lock; multiple readers can read snapshots simultaneously without holding the write lock.

## 8. Important Warning: Do Not Hold ReadLock When Awaiting a WriteLock Condition

This is an easily overlooked bug when using `ReentrantReadWriteLock`.

`await()` on a write lock's condition releases the write lock, but does not automatically release a read lock held by the same thread. If a thread holds a read lock and waits on a write lock's condition, it can block every writer that needs to update the predicate and signal:

```text
Thread A:
  lấy write lock
  lấy read lock trước khi nhả write lock (bước downgrade)
  gọi condition.await() khi đang giữ cả hai
  -> write lock được nhả, read lock vẫn còn

Thread B:
  cần write lock để cập nhật predicate và signal
  -> không lấy được vì Thread A vẫn giữ read lock

Thread A:
  đang chờ signal từ Thread B
  -> có thể deadlock
```

A thread cannot upgrade from a read lock to a write lock while still holding the read lock. A particularly dangerous case happens during a downgrade transition: the writer acquires the read lock before releasing the write lock, so for a brief period the thread holds both. If `await()` is called on the write-lock condition during this interval, `await` releases write access but keeps the read lock held. Another writer therefore cannot acquire the write lock to update the predicate and signal; even if the waiter were woken up by another path, it still could not reacquire the write lock while holding the read lock. Before calling `await()` on a write-lock condition, ensure the thread no longer holds any read lock.

Do not call `await()` while holding a read lock. If waiting on a predicate is required, design the waiting method to acquire only the write lock; after waiting completes and the write lock is released, acquire the read lock to read the data.

## 9. Lock Downgrading and Condition

`ReentrantReadWriteLock` allows a writer to acquire the read lock before releasing the write lock. This enables transitioning from an exclusive update phase to a stable read phase without creating a gap between the two ownerships:

```java
readWriteLock.writeLock().lock();
try {
    updateSharedState();
    readWriteLock.readLock().lock();
} finally {
    readWriteLock.writeLock().unlock();
}

try {
    readStableState();
} finally {
    readWriteLock.readLock().unlock();
}
```

This is lock downgrading. In the later phase, the thread holds only the read lock. If it needs to wait on a condition bound to the write lock, it must finish the read phase and release the read lock first; do not hold the read lock while calling `await()`.

In the opposite direction, upgrading from a read lock to a write lock is not supported as an atomic operation. If updating after reading is needed, you typically must release the read lock, acquire the write lock, and re-check the predicate because state may have changed.

## 10. Interruption and Timeouts

`Condition.await()` and `awaitNanos()` can throw `InterruptedException`. With `writeLock.lockInterruptibly()`, a thread can also cancel waiting to acquire the write lock. Choose semantics matching the task's lifecycle:

- If the caller can propagate `InterruptedException`, propagate it so upper layers decide.
- If it cannot propagate, restore the interrupt status with `Thread.currentThread().interrupt()` and then exit or handle per contract.
- Do not swallow interruption and keep waiting indefinitely.
- With timeouts, use the remaining time returned from `awaitNanos()` so the entire deadline is not reset on each wakeup.

Handler skeleton example:

```java
boolean awaitChange(long timeout, TimeUnit unit)
        throws InterruptedException {
    long remaining = unit.toNanos(timeout);
    writeLock.lockInterruptibly();
    try {
        while (!changedPredicate()) {
            if (remaining <= 0L) {
                return false;
            }
            remaining = condition.awaitNanos(remaining);
        }
        return true;
    } finally {
        writeLock.unlock();
    }
}
```

Condition timeouts limit how long to wait for the predicate. They do not automatically limit processing time after the predicate is satisfied, nor do they guarantee the method returns at the exact deadline if the thread is delayed when reacquiring the lock.

## 11. Memory Visibility and Happens-Before

Locks specify that a successful `unlock()` happens-before a subsequent successful `lock()` on the same lock. With a condition attached to the write lock:

- The writer updates the predicate and data under the write lock.
- The writer calls `signal` or `signalAll` while still holding the write lock.
- The waiter is woken up and must reacquire the same write lock.
- The waiter observes the changes published before the writer released the lock.

Readers using the read lock also coordinate with writers via `ReadWriteLock` semantics: readers do not access the conflicting state region while a writer holds the write lock. However, every access to shared state must still follow the same lock protocol; do not read mutable fields arbitrarily outside the lock and expect the condition to make it safe.

## 12. When Should You Use a Condition on WriteLock?

Suitable when:

- State is protected by `ReentrantReadWriteLock`.
- Waiters need to wait for a predicate updated by writers.
- Waiting requires timeouts or interruption.
- Multiple waiter groups share the same state and should be separated using multiple conditions.
- Writers can update state and explicitly wake up waiters.

Do not use it merely because the class already has a `ReadWriteLock`. If you only need readers to read and writers to update without threads waiting on predicates, the two locks alone are enough. If a producer-consumer queue is needed, `BlockingQueue` is usually simpler and less error-prone than writing conditions manually.

### 12.1. What If a Reader Needs to Wait for an Event?

A reader cannot call `newCondition()` on the read lock. There are two design approaches:

1. The waiting method acquires the write lock, checks the predicate, calls condition `await`, and releases the write lock. Afterward, the caller acquires the read lock to read a snapshot.
2. Use a separate `ReentrantLock` with a `Condition` to manage waiting events. When choosing this approach, clearly define which lock protects the predicate and how it coordinates with the read-write lock; do not check a predicate under one lock while awaiting/signaling under a different lock without a synchronization protocol.

Do not let a reader hold the read lock while waiting on a write-lock condition, because a writer may need exclusive ownership to change state and wake the waiter.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `readLock().newCondition()` | Throws `UnsupportedOperationException` | Create the condition from `writeLock()` |
| Calling `await()` without holding the write lock | Violates the condition contract | Acquire the proper write lock before waiting |
| Calling `signal()` outside the write lock | Violates the condition contract | Update and signal within the same write lock region |
| Using `if` around `await()` | Spurious wakeups or predicate changed | Re-check inside `while` |
| Thinking `signal` transfers the lock immediately | The waiter cannot proceed until it reacquires the write lock | Understand `signal` only wakes the waiter |
| Holding the read lock while awaiting a write condition | Writers may be unable to acquire the write lock to signal | Release all read holds before awaiting |
| Reading the predicate outside the lock | Can observe inconsistent state | Check the predicate under the same write lock |
| Calling slow I/O while holding the write lock | Blocks other readers and writers | Keep write lock regions short |
| Using `signal` when multiple predicate waiters become satisfied | One woken waiter may not be the right waiter | Separate conditions or use `signalAll` |
| Treating timeout as an end-to-end request deadline | Work after acquiring the lock can still take long | Manage deadlines at the request layer |

## 14. Self-Check Exercises

### Exercise 1: Creating a Condition

Given `ReentrantReadWriteLock rw`, which expression creates a valid condition?

**Answer:** `rw.writeLock().newCondition()`. Calling `rw.readLock().newCondition()` throws `UnsupportedOperationException`.

### Exercise 2: Which Lock Protects the Predicate?

A thread waits for `version >= target`. Should it check the predicate under the read lock or the write lock when using a condition created from the write lock?

**Answer:** Under the write lock. The waiter must hold the exact lock bound to the condition to call `await`; writers updating `version` also use the write lock.

### Exercise 3: Why Is `while` Needed?

A waiter is signaled, but upon reacquiring the write lock, the predicate has become `false`. What could have happened?

**Answer:** Another writer may have modified the state before this waiter, or a spurious wakeup occurred. The `while` loop re-checks the predicate and continues waiting if unsatisfied.

### Exercise 4: `signal` or `signalAll`?

Multiple waiters are waiting on different version thresholds. One `publish` increments the version past several thresholds. Which signal should be considered?

**Answer:** `signalAll()` is usually appropriate so all waiters re-check their predicates. Calling only `signal()` could wake a waiter whose threshold is not yet met while an eligible waiter stays asleep.

### Exercise 5: Holding Read Lock During `await`

A thread holds the read lock and calls `await()` on the write lock's condition. What is the risk?

**Answer:** `await` releases the write lock but does not automatically release the read lock. Writers needing to update the predicate and signal can be blocked by the held read lock, causing deadlock.

### Exercise 6: Reader Needs to Wait

A reader needs to wait for a new version before reading a snapshot. What design is appropriate?

**Answer:** Wait on the predicate using the write lock's condition, release the write lock when the wait method finishes, and then acquire the read lock to read the snapshot. Do not create a condition from the read lock.

### Exercise 7: Lock Downgrading

After a writer updates data, why can it acquire the read lock before releasing the write lock?

**Answer:** That allows transitioning from exclusive write access to read access without a gap between the two ownerships. However, once holding the read lock, you must not call `await` on a write-lock condition without first releasing the read lock.

### Exercise 8: Choosing Tools

A pipeline only needs producers to wait when a queue is full and consumers to wait when the queue is empty. Should you build a `Condition` on `ReadWriteLock` yourself?

**Answer:** Usually no. `ArrayBlockingQueue` or `LinkedBlockingQueue` already implements producer-consumer safely and more simply. A condition on the write lock fits when waiting on predicates of complex read/write state.

## 15. Reference Documentation

- [Java SE 25 API — ReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html): contract for read lock and write lock.
- [Java SE 25 API — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): Condition support on the write lock and limitations of the read lock.
- [Java SE 25 API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): await, signal, timeouts, and interruption.
- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): lock contract and memory synchronization.
- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): built-in option for producer-consumer models.

**Key takeaway:** With `ReentrantReadWriteLock`, only `WriteLock` supports `newCondition()`. Conditions use the write lock to protect predicates, wait, and signal; waiters must check predicates in `while`, and `await()` releases and then reacquires the write lock before continuing. Do not hold the read lock while awaiting a write lock's condition, as that can prevent writers from updating state and cause deadlock.
