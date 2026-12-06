# Exclusivity Rules for the Write Lock

## 1. What Does the Write Lock Protect?

A read-write lock allows multiple threads to read the same state, but requires exclusive access when a thread modifies state. In Java, the `ReadWriteLock` interface and the `ReentrantReadWriteLock` implementation belong to `java.util.concurrent.locks`, introduced in Java 5 and still useful in modern Java.

A read-write lock provides two locks:

- **Read lock:** allows multiple readers to hold the lock concurrently, as long as no writer owns the write lock.
- **Write lock:** only one writer may own it; while the write lock is held, other threads cannot acquire the read lock or the write lock.

The most important rule: **the write lock is exclusive with respect to all other threads, both readers and writers**. This ensures that a writer can update protected state without another reader observing an intermediate state.

For example, consider a configuration read by many requests but updated only by an admin:

- Many requests can read the configuration simultaneously.
- When the admin updates, new requests must wait.
- The admin finishes the write section only after updating all related state.
- After the writer releases the lock, other readers or writers can proceed according to the lock's scheduling policy.

## 2. ReadWriteLock and ReentrantReadWriteLock

`ReadWriteLock` defines two methods:

~~~java
public interface ReadWriteLock {
    Lock readLock();
    Lock writeLock();
}
~~~

The commonly used implementation is `ReentrantReadWriteLock`:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReadWriteLock rwLock = new ReentrantReadWriteLock();

Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();
~~~

The read lock and write lock are two sides of the same synchronization mechanism. Do not create two independent locks to protect the same state, because then readers might not coordinate with writers.

`ReentrantReadWriteLock` is reentrant: a thread currently holding the write lock can acquire the write lock again; a thread currently holding the read lock can acquire another read hold. Repeated lock acquisitions increase the corresponding hold count and must be balanced by an appropriate number of unlocks.

## 3. Exclusivity Matrix for the Write Lock

Ownership relationships can be summarized as follows:

| Currently Held Lock | Can Another Reader Acquire Read Lock? | Can Another Writer Acquire Write Lock? |
| --- | --- | --- |
| Read lock only | Possible, depending on fairness policy and waiters | No |
| Write lock held | No | No |
| No reader/writer | Yes | Yes, depending on which thread wins first |

A writer owning the write lock is a special case: that writer itself can reenter the write lock and can acquire the read lock to downgrade. This privilege does not apply to other threads.

Visual diagram:

~~~text
Writer A giữ write lock
        |
        +-- Reader B: chờ
        |
        +-- Reader C: chờ
        |
        +-- Writer D: chờ
        |
        +-- Writer A lấy lại write lock: được phép (reentrant)
        |
        +-- Writer A lấy read lock: được phép để downgrade
~~~

Exclusivity does not mean a writer can run concurrently with other readers. The only exception is that the thread owning the write lock is allowed to reenter according to the implementation's rules.

## 4. When a Writer Holds the Lock, Readers Must Wait

Suppose no writer holds the lock. Multiple readers can acquire the read lock concurrently. When a writer requests the write lock, the writer must wait for current read holds to be released.

Once the writer acquires the write lock:

- No other reader may acquire the read lock.
- No other writer may acquire the write lock.
- New readers must wait for the writer to release the lock.
- Other writers must also wait for the current writer to release the lock.

Example:

~~~java
Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();

readLock.lock();
try {
    inspectConfiguration();
} finally {
    readLock.unlock();
}

writeLock.lock();
try {
    updateConfiguration();
} finally {
    writeLock.unlock();
}
~~~

This example illustrates two separate operation regions. In a real application, each method must use the same read-write lock for all read and write paths to the protected data.

Do not lock only the writer while readers still access the data directly without acquiring the read lock. If you do that, the writer has exclusivity with threads that follow the protocol, but cannot protect against threads that bypass the lock.

## 5. Writers Exclude Other Writers

The write lock does not only block readers. It also ensures that only one writer updates the state region at a time.

~~~java
writeLock.lock();
try {
    balance -= amount;
    ledger.add(createEntry(amount));
    updateVersion();
} finally {
    writeLock.unlock();
}
~~~

If all operations updating the fields above follow the same write lock, two writers cannot interleave the update steps of the critical section.

This is useful when an invariant spans multiple fields within the same object, such as:

- Account balance and transaction list.
- Configuration value and configuration version.
- Job status and information about the current processor.
- Cache content and cache metadata.

The write lock protects the invariant only if all relevant write paths use the same lock. A thread modifying a field directly outside the lock scope can still break consistency.

## 6. Safe Write Lock Pattern with try/finally

Always release the write lock in `finally`, even if the update operation throws an exception:

~~~java
private final ReadWriteLock rwLock =
        new ReentrantReadWriteLock();

private String configuration;

public void updateConfiguration(String value) {
    Lock write = rwLock.writeLock();

    write.lock();
    try {
        validate(value);
        configuration = value;
    } finally {
        write.unlock();
    }
}
~~~

If you forget to unlock, other readers and writers can be blocked indefinitely. If you unlock too early, other threads can observe an incomplete state.

Do not place unrelated processing or slow I/O inside the write lock region if it can be avoided. The write lock blocks all other readers and writers; the longer the lock is held, the higher the latency for the remaining threads.

## 7. Reentrancy of the Write Lock

`ReentrantReadWriteLock.WriteLock` allows the thread owning the write lock to acquire the write lock again multiple times. Each successful lock increases the hold count; each unlock decreases it by one.

~~~java
writeLock.lock();
try {
    updateAll();

    writeLock.lock(); // Cùng thread được phép tái nhập.
    try {
        updateDerivedState();
    } finally {
        writeLock.unlock();
    }
} finally {
    writeLock.unlock();
}
~~~

Reentrancy is useful when an already-locked method calls another method that also needs the write lock. However, it does not mean other threads are allowed to enter.

Every lock must have a corresponding unlock. Missing an unlock leaves the lock held; unlocking more times than locked can throw `IllegalMonitorStateException`.

Good design should still avoid unnecessary lock nesting. Reentrancy prevents self-deadlock within the same thread, but does not solve deadlocks across multiple locks or multiple threads.

## 8. A Writer Can Acquire the Read Lock: Valid Downgrade

An important feature of `ReentrantReadWriteLock` is that a thread holding the write lock can also acquire the read lock. This is the basis for **downgrading** from exclusive write access to shared read access.

Correct sequence:

1. Acquire the write lock.
2. Update the state.
3. Acquire the read lock while still holding the write lock.
4. Release the write lock.
5. Continue reading under the read lock.
6. Finally release the read lock.

~~~java
Lock read = rwLock.readLock();
Lock write = rwLock.writeLock();

write.lock();
try {
    updateConfiguration();

    // Lấy read lock trước khi nhả write lock.
    read.lock();
} finally {
    write.unlock();
}

try {
    verifyPublishedConfiguration();
} finally {
    read.unlock();
}
~~~

After the write lock is released, other readers or writers can compete according to the lock policy, but the downgrading thread still holds the read lock. Therefore, another writer cannot yet acquire the write lock until this read hold is released.

This pattern is useful when a writer needs to update data and then continue reading or verifying the newly published snapshot without any gap between the two ownerships.

## 9. Why Acquire the Read Lock Before Releasing the Write Lock?

You should not use this order:

~~~java
write.lock();
try {
    updateConfiguration();
} finally {
    write.unlock();
}

read.lock();
try {
    verifyPublishedConfiguration();
} finally {
    read.unlock();
}
~~~

Between `write.unlock()` and `read.lock()`, another writer could acquire the write lock and modify the data. When the original thread acquires the read lock, it might be reading a different version from the one it just updated.

If you need to guarantee continuous access from writing to reading, you must acquire the read lock before releasing the write lock. This is a controlled downgrade.

If keeping the same version is not required, that gap may be acceptable; however, in that case, the logic must re-read and confirm the state according to business requirements.

## 10. Cannot Upgrade Directly from Read Lock to Write Lock

`ReentrantReadWriteLock` does not support upgrading directly from a read lock to a write lock. A thread holding the read lock that calls `writeLock.lock()` will wait for the write lock, yet its own read hold prevents the writer from gaining exclusive ownership.

Dangerous example:

~~~java
readLock.lock();
try {
    if (needsUpdate()) {
        writeLock.lock(); // Có thể chờ mãi: chính read hold đang chặn writer.
        try {
            updateState();
        } finally {
            writeLock.unlock();
        }
    }
} finally {
    readLock.unlock();
}
~~~

Even if there is only one reader, that thread still cannot acquire the write lock while holding the read lock. If multiple readers attempt to upgrade at once, all of them may wait while each keeps its own read hold.

This is a deadlock risk, not a valid synchronization approach.

If an operation might need to write, the simplest option is to acquire the write lock from the start. If you only know after reading whether a write is needed, you must release all read holds, acquire the write lock, and then **re-check the condition** before updating.

## 11. How to Handle Transitioning from Read to Write

A lock-safe strategy is to release the read lock before acquiring the write lock:

~~~java
readLock.lock();
try {
    if (needsUpdate()) {
        // Chỉ đọc và quyết định sơ bộ trong vùng read lock.
    } else {
        return;
    }
} finally {
    readLock.unlock();
}

writeLock.lock();
try {
    // Trạng thái có thể đã thay đổi kể từ lần đọc trước.
    if (needsUpdate()) {
        updateState();
    }
} finally {
    writeLock.unlock();
}
~~~

There is a time window between releasing read and acquiring write. Another thread can update the state during that window. Therefore, you must not rely on the old decision as if it were still valid; you must re-check the predicate under the write lock.

If releasing and reacquiring the lock makes the logic too complex, consider designing the operation under the write lock from the beginning, or converting the state into an immutable object and replacing it with an appropriate atomic mechanism.

Do not hold the read lock while waiting for the write lock. This is a key point to avoid blocking the writer's own progress.

## 12. Configuration Store Example with a Read-Write Lock

The following example uses the read lock for queries and the write lock for updates. The internal map is not a concurrent map because every access to the structure goes through the same read-write lock.

~~~java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class ConfigurationStore {
    private final ReadWriteLock rwLock =
            new ReentrantReadWriteLock();

    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();

    private final Map<String, String> values =
            new HashMap<String, String>();

    public String get(String key) {
        readLock.lock();
        try {
            return values.get(key);
        } finally {
            readLock.unlock();
        }
    }

    public void put(String key, String value) {
        writeLock.lock();
        try {
            values.put(key, value);
        } finally {
            writeLock.unlock();
        }
    }

    public void remove(String key) {
        writeLock.lock();
        try {
            values.remove(key);
        } finally {
            writeLock.unlock();
        }
    }

    public Map<String, String> snapshot() {
        readLock.lock();
        try {
            return Collections.unmodifiableMap(
                    new HashMap<String, String>(values)
            );
        } finally {
            readLock.unlock();
        }
    }
}
~~~

Points to note:

- Multiple `get` calls can hold the read lock concurrently.
- `put` and `remove` require the write lock, thus excluding all other readers and writers.
- `snapshot` copies the map structure under the read lock and returns an unmodifiable copy.
- Values in the example are immutable `String`s; if values are mutable objects, the snapshot is only a shallow copy and does not automatically protect the inner objects.

This is a simple example showing that the write lock protects both structural modifications and data invariants.

## 13. Fairness and the Risk of Long Writer Waits

`ReentrantReadWriteLock` has a constructor allowing selection of a fairness policy:

~~~java
ReadWriteLock nonFair = new ReentrantReadWriteLock();
ReadWriteLock fair = new ReentrantReadWriteLock(true);
~~~

- The default is non-fair, which generally prioritizes higher throughput.
- Fair mode applies a policy close to arrival order of waiters.
- Fairness can reduce the risk of a writer waiting indefinitely due to continuous incoming readers, but it may reduce throughput.
- Fairness is not a real-time guarantee; threads still depend on the scheduler and the threads currently holding the lock.

In non-fair mode, a new reader or writer may acquire the lock ahead of a waiting waiter, depending on the state and the implementation's algorithm. This can lead to writer starvation in continuous-read workloads.

An important detail: an untimed `tryLock()` call on either the read lock or the write lock can acquire the lock immediately even when the lock is configured as fair and waiters exist. If you need to respect the fairness policy, consider the `tryLock(timeout, unit)` overload and handle `InterruptedException`.

Do not enable fair mode simply assuming it is always better. Measure throughput, latency, and wait times for both readers and writers under a realistic workload.

## 14. Memory Visibility When Releasing and Acquiring the Write Lock

Locks provide memory consistency guarantees. A successful unlock has a happens-before relationship with the next successful lock on the same lock.

With a read-write lock:

- The writer updates data while holding the write lock.
- The writer releases the write lock.
- A reader acquires the read lock afterward.
- The reader sees the updates published before the unlock according to the Java Memory Model rules.

This is why readers and writers must coordinate via the same read-write lock. If a thread reads fields without acquiring the read lock or an equivalent synchronization mechanism, it does not receive that coordination guarantee.

The write lock protects visibility and mutual exclusion for the critical section; it does not automatically protect references shared through another access path that bypasses the lock.

## 15. Condition Attached to the Write Lock

With `ReentrantReadWriteLock`, the write lock supports creating a `Condition`:

~~~java
Condition changed = rwLock.writeLock().newCondition();
~~~

A `Condition` is used while owning the write lock. A waiting thread calls `await`, releases the write lock while waiting, and reacquires the write lock before continuing.

The read lock does not support `Condition`; calling `newCondition()` on the read lock throws `UnsupportedOperationException`.

If you need to coordinate waiting on a condition alongside state protected by a read-write lock, use the write lock's `Condition` and place the predicate under the write lock. Do not use the read lock to call `await`.

## 16. When Is a Read-Write Lock Suitable?

A read-write lock is useful when a workload has many reads, few writes, and the read section is long enough for reader sharing benefits to offset lock management overhead.

| Workload Characteristic | Assessment |
| --- | --- |
| Very many readers, few writers | May be suitable |
| Long-running readers, rare writers | Can increase read concurrency, but consider fairness |
| Frequent writes | Benefit may be low because writers block all readers |
| Very short read sections | `synchronized` or a simpler mechanism may suffice |
| State changes only via immutable snapshots | Consider `volatile`/`AtomicReference` instead of a read-write lock |
| Many operations needing multi-field invariants | Write lock can help protect the entire update |

Do not assume a read-write lock is always faster than `synchronized`. The overhead of managing reader counts, contention, and fairness can result in lower performance on small or write-heavy workloads. Measure with a representative workload.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking the write lock only excludes other writers | Readers can observe partially updated state | Remember the write lock excludes both readers and other writers |
| Locking only the writer while readers omit the read lock | Readers do not coordinate with writers | Every read path must acquire the read lock or an equivalent mechanism |
| Holding the read lock and calling `writeLock.lock()` | Can deadlock because upgrading is not supported | Release the read lock, acquire the write lock, and re-check |
| Releasing write before acquiring read when continuous downgrade is needed | Another writer can slip in between | Acquire the read lock before releasing the write lock |
| Forgetting unlock in `finally` | Other threads can be blocked indefinitely | Use `try/finally` for every lock acquisition |
| Thinking `signal` or fairness guarantees the writer runs immediately | The waiter still has to reacquire the lock and be scheduled | Do not treat fairness as a deadline |
| Holding the write lock during slow I/O | All other readers and writers are blocked | Reduce the critical section duration |
| Using untimed `tryLock()` and expecting fair ordering | Immediate `tryLock` can bypass waiters | Use timed `tryLock` if a fairness policy is needed |
| Assuming a map snapshot is a deep copy | Mutable value objects are still shared | Use immutable values or deep-copy by data domain |
| Calling `newCondition()` on the read lock | `UnsupportedOperationException` | Create the `Condition` from the write lock |

## 18. Practice Exercises

**Exercise 1 — Observe writer exclusivity.** Create two readers and two writers using the same `ReentrantReadWriteLock`. Use a latch to hold the first writer inside the critical section; verify that readers and the second writer cannot enter until the write lock is released.

**Exercise 2 — Reentrancy.** Write two methods that both acquire the write lock, where the outer method calls the inner method. Record the number of lock/unlock calls and explain why the same thread can reenter.

**Exercise 3 — Downgrade.** Acquire the write lock, update a version, acquire the read lock before releasing the write lock, and then read the version. Use another writer to observe that it must wait until the read hold is released.

**Exercise 4 — Improper upgrade.** Write an example where a thread holds the read lock and tries to acquire the write lock. Use a timeout on a monitoring thread to observe the waiting condition; then fix it by releasing read, acquiring write, and re-checking the predicate.

**Exercise 5 — Fair and non-fair.** Run a workload with many readers and one writer under both fairness configurations. Measure throughput and writer wait time; do not assume identical results across all machines.

**Exercise 6 — Visibility.** Have a writer update an object under the write lock, then have a reader acquire the read lock and inspect the data. Try removing the read lock to identify why the same memory consistency guarantee no longer holds.

**Exercise 7 — Configuration store.** Complete `ConfigurationStore` with `get`, `put`, `remove`, and `snapshot`. Ensure every map access uses the proper read or write lock and returned values do not expose mutable state outside the protected scope.

## 19. Key Takeaways

- The write lock is **exclusive**: when a thread holds the write lock, other readers and other writers must all wait.
- The read lock can be held by multiple threads concurrently if no writer owns the lock and the lock policy permits.
- The write lock of `ReentrantReadWriteLock` is reentrant; the writer itself can reacquire the write lock or acquire the read lock.
- Safe downgrade order: acquire write, update, acquire read, release write, read under read lock, then release read.
- You cannot upgrade directly from a read lock to a write lock; you must release read, acquire write, and re-check the condition because state may have changed.
- All read/write paths to the same state must obey the same read-write lock; the write lock does not protect access paths that bypass the protocol.
- Fairness can reduce starvation risk but does not guarantee deadlines; untimed `tryLock` may not follow the fairness queue.
- An unlock and the subsequent successful lock on the same lock establish a happens-before relationship, helping publish updates to the next thread.
- Use a read-write lock when the workload is genuinely read-heavy and write-infrequent; measure performance instead of assuming it is always faster than a simple lock.
