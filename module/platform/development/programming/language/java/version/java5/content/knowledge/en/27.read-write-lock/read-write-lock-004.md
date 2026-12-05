# Reentrancy of Read and Write Locks

## 1. What Is Reentrancy?

A lock is **reentrant** when the thread currently owning the lock can reacquire that same lock multiple times without blocking itself. Each successful acquisition increments the hold count; each unlock decrements the count. The lock is only truly released when the hold count returns to 0.

`ReentrantReadWriteLock` provides two locks with different roles:

- **Read lock:** multiple threads can hold it concurrently for reading; no thread may acquire the write lock while other readers remain.
- **Write lock:** only one thread may hold it; while the write lock is held, other threads cannot acquire the read lock or the write lock.
- **Reentrancy:** the same thread can reacquire the read lock it already holds, or reacquire the write lock it already holds.

Reentrancy is useful when a method holding a lock calls another method that also uses the same lock. If the lock were non-reentrant, nested calls could cause the thread to wait on itself.

`ReentrantReadWriteLock` and the `java.util.concurrent.locks` framework were introduced in Java 5 and still apply in modern Java. This lesson focuses on hold counts, reentrancy across methods, the relationship between read and write locks, downgrading, and the limitation on upgrading from read to write.

## 2. Creating ReentrantReadWriteLock

A `ReentrantReadWriteLock` provides two `Lock` objects:

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final ReentrantReadWriteLock rw =
        new ReentrantReadWriteLock();

final Lock readLock = rw.readLock();
final Lock writeLock = rw.writeLock();
```

The lock can be created with a fairness policy:

```java
ReentrantReadWriteLock fairLock =
        new ReentrantReadWriteLock(true);

ReentrantReadWriteLock nonFairLock =
        new ReentrantReadWriteLock(false);
```

The default is non-fair. Fairness affects the order in which competing threads acquire the lock and can affect throughput/latency. It does not change reentrancy rules and does not make a read-to-write upgrade valid.

Always use `try/finally` to ensure unlocking the exact number of times:

```java
readLock.lock();
try {
    readData();
} finally {
    readLock.unlock();
}
```

The read lock and write lock have separate hold counts. One lock acquisition must be balanced by exactly one unlock on the same thread.

## 3. Read Lock Reentrancy: Same Thread Can Acquire Multiple Times

If a thread currently holds the read lock, it can acquire the read lock again. The thread's read lock hold count increases with each call to `lock()`.

```java
readLock.lock();       // Hold count: 1
try {
    readLock.lock();   // Cùng thread lấy lại: hold count 2
    try {
        readData();
    } finally {
        readLock.unlock(); // Hold count: 1
    }
} finally {
    readLock.unlock();     // Hold count: 0, nhả read lock
}
```

Reacquiring the read lock does not cause the thread to block itself. However, the thread must unlock the matching number of times. If one unlock is forgotten, the read lock remains held and writers may have to wait indefinitely.

Read locks remain shared: different threads can also hold the read lock simultaneously when no writer owns the write lock.

## 4. Read Lock Reentrancy in Nested Method Calls

Reentrancy enables methods to protect themselves when called independently, while still working when one method calls another method that already holds the same lock.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class Catalog {
    private final ReentrantReadWriteLock rw =
            new ReentrantReadWriteLock();

    private final Map<String, String> values =
            new HashMap<String, String>();

    public String get(String key) {
        rw.readLock().lock();
        try {
            return values.get(key);
        } finally {
            rw.readLock().unlock();
        }
    }

    public boolean containsValueFor(String key) {
        rw.readLock().lock();
        try {
            // get() lấy lại read lock trên cùng thread.
            return get(key) != null;
        } finally {
            rw.readLock().unlock();
        }
    }
}
```

When `containsValueFor` is called:

1. The method acquires the read lock the first time.
2. It calls `get`, and `get` reacquires the same read lock.
3. `get` returns and unlocks once; the hold count decreases, but the lock remains held.
4. `containsValueFor` finishes and performs the final unlock.

If the read lock were non-reentrant, the `get()` call could wait on the lock that the thread itself already holds. Reentrancy eliminates this type of self-deadlock.

## 5. Write Lock Reentrancy: Same Thread Can Reacquire Write Lock

The write lock is also reentrant. A thread currently owning the write lock can acquire the write lock again multiple times; each acquisition increments the write hold count.

```java
writeLock.lock();       // Write hold count: 1
try {
    writeLock.lock();   // Write hold count: 2
    try {
        updateData();
    } finally {
        writeLock.unlock(); // Write hold count: 1
    }
} finally {
    writeLock.unlock();     // Write hold count: 0
}
```

For as long as the write hold count is greater than 0, the thread remains the writer owning the lock. Other threads cannot acquire the read lock or the write lock.

Reentrancy is especially useful when an update method calls a helper that also needs to protect data using the same write lock:

```java
public void reload() {
    writeLock.lock();
    try {
        validateAndReplace();
    } finally {
        writeLock.unlock();
    }
}

private void validateAndReplace() {
    writeLock.lock(); // Reentrant: không tự deadlock.
    try {
        validate();
        replaceState();
    } finally {
        writeLock.unlock();
    }
}
```

A helper can be safe when called independently or from an already-held write-lock region. Even so, consider structuring code so you do not create hard-to-follow layers of nested locks.

## 6. Hold Count: Every Lock Requires an Unlock

Reentrancy does not mean a single unlock releases the entire lock. The hold count operates as a counter:

| Operation on Same Thread | Write/Read Hold Count |
|---|---:|
| Acquire lock the first time | 1 |
| Reacquire lock | 2 |
| Reacquire once more | 3 |
| Unlock once | 2 |
| Unlock again | 1 |
| Final unlock | 0, lock is finally released |

Faulty example:

```java
writeLock.lock();
writeLock.lock();

try {
    updateData();
} finally {
    writeLock.unlock(); // Chỉ giảm từ 2 xuống 1.
}

// Thread vẫn giữ write lock; writer khác chưa thể vào.
```

The snippet above is missing one unlock. The safe approach is to nest `try/finally` matching each acquisition, or design a single method that owns the entire lock lifecycle.

Do not call unlock more times than locked; if the thread does not own the lock or the hold count is already 0, the implementation throws `IllegalMonitorStateException`.

## 7. Read Lock and Write Lock Are Two Different Modes

The read lock allows multiple readers to access concurrently, whereas the write lock requires exclusivity:

| Current State | Another Thread Acquires Read Lock | Another Thread Acquires Write Lock |
|---|---|---|
| No lock | Allowed | Allowed |
| Readers present | Allowed | Must wait |
| Writer present | Must wait | Must wait |
| Same thread holding write lock | That writer can acquire read lock | That writer can reacquire write lock |
| Same thread holding read lock only | Can reacquire read lock | Cannot upgrade directly |

Reentrancy does not erase the compatibility rules between read and write. A thread holding only the read lock can only reenter the read lock; it cannot switch straight to the write lock by calling `writeLock.lock()`.

## 8. Writer Can Acquire the Read Lock: Lock Downgrading

An important characteristic of `ReentrantReadWriteLock` is that a thread holding the write lock can acquire the read lock. This allows **downgrading** from write to read:

1. Acquire the write lock.
2. Update data.
3. Acquire the read lock while still holding the write lock.
4. Release the write lock.
5. Continue reading under the read lock.
6. Release the read lock when reading finishes.

```java
writeLock.lock();
try {
    updateState();

    // Writer được phép lấy read lock trước khi nhả write lock.
    readLock.lock();
} finally {
    writeLock.unlock();
}

try {
    inspectUpdatedState();
} finally {
    readLock.unlock();
}
```

After the write lock is released, the read lock remains held by the thread. Other readers can acquire the read lock; other writers must still wait until the last read lock is released.

If the write lock is released first and the read lock is acquired afterward, another writer could slip in and change state between the two operations. Acquiring the read lock before releasing the write lock avoids that gap.

## 9. Downgrade Example in a Cache

A cache may update data and then continue reading the newly updated version. Downgrading makes it possible to ensure no other writer changes the data between the update phase and the subsequent read phase.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class VersionedCache {
    private final ReentrantReadWriteLock rw =
            new ReentrantReadWriteLock();

    private Map<String, String> data =
            new HashMap<String, String>();

    public String refreshAndRead(String key) {
        rw.writeLock().lock();
        try {
            Map<String, String> replacement =
                    loadReplacement();
            data = replacement;

            // Chuyển sang giữ read lock trước khi nhả write lock.
            rw.readLock().lock();
        } finally {
            rw.writeLock().unlock();
        }

        try {
            return data.get(key);
        } finally {
            rw.readLock().unlock();
        }
    }

    private Map<String, String> loadReplacement() {
        Map<String, String> replacement =
                new HashMap<String, String>();
        replacement.put("status", "ready");
        return replacement;
    }
}
```

This example illustrates downgrading. In a real application, consider the execution time of `loadReplacement()`: if loading data from the network or database is slow, holding the write lock throughout I/O can block all readers and writers. You can load data outside the lock and then acquire the write lock to check the version and publish the new state.

## 10. Cannot Upgrade Directly from Read Lock to Write Lock

`ReentrantReadWriteLock` supports downgrading (write → read), but **does not support direct upgrading** (read → write).

Example that can deadlock:

```java
readLock.lock();
try {
    if (needsUpdate()) {
        // Không làm như vậy: thread vẫn giữ read lock
        // trong khi chờ write lock.
        writeLock.lock();
        try {
            updateData();
        } finally {
            writeLock.unlock();
        }
    }
} finally {
    readLock.unlock();
}
```

Reasons:

- Thread A holds the read lock.
- A requests the write lock, but the write lock is granted only when no readers remain.
- A cannot release the read lock because it is blocked inside `writeLock.lock()`.
- Therefore, A blocks the very condition needed for itself to acquire the write lock.

If two readers both try to upgrade, each reader also holds a read lock and waits for a writer; neither thread can make progress.

No fairness policy turns this upgrade operation into a valid one. Using `tryLock()` on the write lock while still holding the read lock also does not solve the mode transition; it will fail to acquire the write lock as long as the read hold exists.

## 11. Alternative: Release Read, Acquire Write, Re-check Predicate

If you initially only need to read to decide whether to update:

1. Acquire the read lock and check the condition.
2. Release the read lock.
3. If an update is needed, acquire the write lock.
4. **Re-check the condition under the write lock** because another thread may have updated in the gap.
5. Update only if the predicate is still true.

```java
public void refreshIfNeeded() {
    boolean shouldRefresh;

    rw.readLock().lock();
    try {
        shouldRefresh = isExpired();
    } finally {
        rw.readLock().unlock();
    }

    if (!shouldRefresh) {
        return;
    }

    rw.writeLock().lock();
    try {
        // Bắt buộc kiểm tra lại sau khi lấy write lock.
        if (isExpired()) {
            refreshData();
        }
    } finally {
        rw.writeLock().unlock();
    }
}
```

The interval between unlocking read and locking write allows another thread to modify state. Re-checking under the write lock avoids overwriting or performing work that is no longer needed.

If business logic demands that the decision and update form an operation with no gap, acquire the write lock from the beginning. Do not hold the read lock and wait for the write lock.

## 12. When Should You Acquire the Write Lock from the Beginning?

If an operation might modify state and the initial read determines how to update, sometimes the simplest approach is to acquire the write lock for the entire operation:

```java
public void createIfAbsent(String key, String value) {
    rw.writeLock().lock();
    try {
        if (!data.containsKey(key)) {
            data.put(key, value);
        }
    } finally {
        rw.writeLock().unlock();
    }
}
```

This approach reduces concurrency because even the check phase is exclusive, but the logic is easy to prove correct and has no upgrade deadlock.

You can choose read-then-write with re-checking if the vast majority of cases are read-only and need no update. The decision depends on the read/write ratio, lock cost, and consistency requirements.

## 13. Reentering Read While the Thread Holds the Write Lock

A writer can acquire the read lock before releasing the write lock. At that point, the same thread holds both lock types:

```java
writeLock.lock();
try {
    updateData();
    readLock.lock();
    try {
        // Vẫn đang giữ write và read lock.
        verifyUpdatedData();
    } finally {
        readLock.unlock();
    }
} finally {
    writeLock.unlock();
}
```

In this example, the read lock is acquired by the thread that already owns the write lock. It does not remove the write lock's exclusivity; other threads still cannot enter for reading or writing until the writer releases the write lock.

If the read lock is kept after the write lock is released, that is a downgrade. If the read lock is only needed inside the write-lock region, you can unlock read before unlocking write as in the example above.

## 14. Can You Acquire the Write Lock While Holding Both Write Lock and Read Lock?

If the thread already owns the write lock, it can reenter the write lock even while also holding a read lock from downgrading. The write lock still belongs to the same thread.

```java
writeLock.lock();
try {
    readLock.lock();
    try {
        writeLock.lock(); // Tái nhập write lock của cùng thread.
        try {
            updateAgain();
        } finally {
            writeLock.unlock();
        }
    } finally {
        readLock.unlock();
    }
} finally {
    writeLock.unlock();
}
```

This is completely different from the case where a thread holds only a read lock and tries to acquire a write lock. Existing ownership of the write lock is the deciding factor.

Even though it is valid, mixing multiple levels of read/write hold counts makes code hard to verify. Use it only when there is a clear reason and always balance every lock/unlock.

## 15. Inspecting Hold Counts for Debugging

`ReentrantReadWriteLock` provides inspection methods:

```java
int currentThreadReadHolds = rw.getReadHoldCount();
int currentThreadWriteHolds = rw.getWriteHoldCount();

int totalReadHolds = rw.getReadLockCount();
boolean writeLocked = rw.isWriteLocked();
boolean currentThreadIsWriter =
        rw.isWriteLockedByCurrentThread();
```

Meanings:

| Method | Information |
|---|---|
| `getReadHoldCount()` | Number of times the current thread holds the read lock |
| `getWriteHoldCount()` | Number of times the current thread holds the write lock |
| `getReadLockCount()` | Total number of current read holds on the lock |
| `isWriteLocked()` | Whether any thread currently owns the write lock |
| `isWriteLockedByCurrentThread()` | Whether the current thread owns the write lock |

These methods are useful for logging, diagnostics, and assertions during development. Do not use them as a check-then-lock mechanism; state can change immediately after reading, and getters do not replace synchronization operations.

## 16. Condition Is Supported Only on the Write Lock

`ReentrantReadWriteLock.WriteLock` supports creating a `Condition` via `newCondition()`. The read lock does not support `Condition`:

```java
Condition changed = rw.writeLock().newCondition();

// Không hỗ trợ:
// rw.readLock().newCondition();
```

Calling `newCondition()` on the read lock throws `UnsupportedOperationException`. A `Condition` needs a suitable mechanism for releasing and reacquiring the lock; the read lock has shared semantics and thus does not provide a condition wait protocol like the write lock.

If waiting on state changes is needed, you normally use the write lock and `Condition`, or another coordination mechanism such as `CountDownLatch`, `Semaphore`, or `BlockingQueue`, depending on the problem.

## 17. Fairness and Reentrancy

Fair or non-fair mode can be chosen when creating `ReentrantReadWriteLock`. Fair mode tries to favor longer-waiting threads in roughly FIFO order; non-fair mode generally yields higher throughput but can cause a group of threads to be delayed for a long time.

```java
ReentrantReadWriteLock fair =
        new ReentrantReadWriteLock(true);

ReentrantReadWriteLock nonFair =
        new ReentrantReadWriteLock(false);
```

Fairness does not change the following rules:

- The read lock remains reentrant for a thread currently holding the read lock.
- The write lock remains reentrant for the current writer.
- A writer can still acquire the read lock to downgrade.
- A reader still cannot upgrade directly to the write lock.

Do not choose fairness just to "fix" an upgrade deadlock; you must fix the lock protocol. Enable fair mode only when latency/fairness characteristics matter more than throughput cost, and benchmark with realistic workloads.

## 18. Visibility and Happens-Before

Read/write locks not only coordinate access rights but also create visibility guarantees. Unlocking a lock and a subsequent successful locking of that same lock establish a happens-before relationship according to the locks framework contract.

Example of a writer updating data under the write lock:

```java
rw.writeLock().lock();
try {
    state = newState;
} finally {
    rw.writeLock().unlock();
}
```

Reader acquiring the read lock before reading:

```java
rw.readLock().lock();
try {
    State observed = state;
    use(observed);
} finally {
    rw.readLock().unlock();
}
```

When a reader acquires the read lock after a writer has unlocked, the reader can see updates published through the lock protocol. There is no need to mark `state` as `volatile` merely to replace the visibility already provided by the lock, provided every related access obeys the lock properly.

If any thread reads/writes `state` outside the lock, this guarantee does not cover out-of-protocol accesses.

## 19. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Thinking a single unlock releases all holds | Reentrant locks use a hold count | Balance every lock/unlock pair |
| Forgetting unlock in a nested helper | Other writers/readers can wait forever | Use `try/finally` at each lock-owning layer |
| Reader calling `writeLock.lock` while still holding read | Read-to-write upgrade is not supported | Release read, acquire write, re-check |
| Using `tryLock` to upgrade while still holding read | The read hold still prevents acquiring the write lock | Redesign the protocol |
| Releasing write before acquiring read when downgrading | Another writer can slip into the gap | Acquire read before releasing write |
| Confusing writer acquiring read with an upgrade | This is a valid downgrade because the thread already has write ownership | Keep the order write → read → unlock write |
| Assuming fair mode prevents all starvation | Fairness is an approximate policy and has overhead | Measure workload and design timeouts/throughput |
| Using hold-count getters to decide access rights | Values can change right after reading | Use actual locks to protect state |
| Using the read lock for data modification operations | Multiple readers can hold the lock concurrently | Use the write lock for mutations |
| Thinking the read lock automatically protects inner mutable objects | The lock only protects accesses following the protocol | Hold the lock while accessing state or use immutable objects |

## 20. Process for Choosing and Using a Read/Write Lock

When designing a component using `ReentrantReadWriteLock`, you can check in sequence:

1. Identify which state is protected by the lock.
2. Use the read lock for read-only operations and the write lock for mutating operations.
3. Identify which methods can be called nested; leverage reentrancy while keeping the structure simple.
4. Ensure every lock has an unlock in `finally`.
5. Do not upgrade a read lock directly to a write lock.
6. If transitioning from write to read is needed, acquire the read lock before releasing the write lock.
7. If releasing read then acquiring write, re-check the predicate after acquiring write.
8. Choose fairness based on measurement, not to patch a protocol bug.
9. Measure lock hold times, wait times, and contention levels.
10. Consider `StampedLock` or another concurrent structure only when the workload needs different semantics; note that `StampedLock` is not reentrant.

## 21. Practice Lab

**Context:** A cache has many threads reading frequently and a few threads updating data. A refresh operation needs to write new state and immediately read that version.

### Part A — Read Lock Reentrancy

1. Create a class with a `get()` method that acquires the read lock.
2. Create a `contains()` method that also acquires the read lock and calls `get()`.
3. Call `contains()` and observe there is no self-deadlock.
4. Use `getReadHoldCount()` while debugging to observe the hold count.
5. Ensure both acquisitions are unlocked.

### Part B — Write Lock Reentrancy

1. Create `update()` that acquires the write lock.
2. Call a helper `validateAndUpdate()` that also acquires the same write lock.
3. Observe the hold count incrementing and then decrementing.
4. Intentionally omit one unlock in a test environment and observe another writer getting blocked.
5. Restore the code and use `finally` for each acquisition.

### Part C — Downgrade

1. Acquire the write lock and update the map.
2. Acquire the read lock before releasing the write lock.
3. Release the write lock and read the map under the read lock.
4. Run another writer and observe that it must wait until the read lock is released.
5. Move the read acquisition below the write unlock and explain the race that can appear.

### Part D — Demonstrating Upgrade Deadlock

1. A thread acquires the read lock and tries to acquire the write lock.
2. Use a timeout in a coordinator thread to detect that it makes no progress.
3. Try having two readers simultaneously request the write lock.
4. Do not leave the test hanging indefinitely; clean up executors/threads in `finally`.
5. Fix using release-read/acquire-write and predicate double-checking.

### Part E — Fairness and Workload

1. Create fair and non-fair `ReentrantReadWriteLock` instances.
2. Run many readers and one writer.
3. Measure throughput, p95/p99 wait times, and writer wait duration.
4. Compare results under high read load.
5. Explain that fairness does not change reentrancy or upgrade rules.

**Completion criteria:** accurately explain hold counts, read/write reentrancy, valid downgrading, unsupported upgrading, double-checking after lock transition, and visibility guarantees.

## 22. Key Takeaways

- Reentrant means a thread holding a lock can reacquire the same lock; each acquisition increments the hold count and requires a corresponding unlock.
- Read lock is reentrant: one thread can acquire the read lock multiple times; multiple different threads can also hold the read lock concurrently.
- Write lock is reentrant: the current writer can make nested calls and reacquire the write lock; other writers remain blocked.
- A writer can acquire the read lock before releasing the write lock, forming lock downgrading.
- A reader cannot upgrade directly from a read lock to a write lock; holding read while waiting for write can self-deadlock.
- When transitioning from read to write is required, release read first, acquire write, and then re-check the predicate.
- When downgrading, acquire read before releasing write to avoid a gap for another writer.
- Fairness affects contention order and does not change reentrancy or upgrade rules.
- Use hold-count getters for diagnostics, not as a substitute for lock operations.
- Every lock/unlock must be balanced with `try/finally`; do not hold locks long during I/O or unprotected work.
- Locks provide visibility when every thread accessing state follows the same protocol.
- `StampedLock` offers optimistic reads/conversions but is non-reentrant; do not swap it directly for `ReentrantReadWriteLock`.

### Standard References

- [Java SE API — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html)
- [Java SE API — ReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html)
- [Java SE API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html)
- [Java SE API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html)
- [Java SE API — StampedLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/StampedLock.html)
- [Java Language Specification — Section 17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
