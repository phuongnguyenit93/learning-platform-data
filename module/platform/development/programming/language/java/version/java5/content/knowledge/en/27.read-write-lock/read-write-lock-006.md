# Downgrading from a Write Lock to a Read Lock

## 1. What Is Downgrading?

`ReentrantReadWriteLock` provides an exclusive write lock and a read lock that can be held by multiple readers concurrently. In some execution flows, a thread needs to update state under the write lock and then continue reading the newly updated state while allowing other readers to access concurrently.

**Downgrading** is the operation of transitioning from holding a write lock to holding only a read lock. With `ReentrantReadWriteLock`, a thread holding the write lock can also acquire the read lock, and then release the write lock. From the moment the write lock is completely released, other threads can acquire the read lock, while the downgrading thread retains read access.

The order of operations is critical:

1. Acquire the write lock.
2. Update the shared state.
3. Acquire the read lock while still holding the write lock.
4. Release the write lock.
5. Perform the read portion while still holding the read lock.
6. Release the read lock when finished.

If you release the write lock first and acquire the read lock afterward, another writer could slip into the gap and change the state before the original thread starts reading.

`ReadWriteLock` and `ReentrantReadWriteLock` have existed since Java 5 and remain the standard API in modern Java. Downgrading is useful when consistency must be preserved between an update phase and a subsequent read phase.

## 2. Why Is Lock Downgrading Needed?

Suppose a cache stores configuration. One thread refreshes the cache and then needs to read a snapshot to build a response. During the refresh, no other thread may read or write the updating state. After the new data is published, multiple readers can read concurrently.

If the refreshing thread does:

```text
write lock -> cập nhật cache -> unlock write
                              |
                              | khoảng trống
                              v
                         lock read -> đọc cache
```

Another writer could update the cache during that gap. The first thread would then read a version created by the second writer, even though its goal was to read the state right after its own update.

Downgrading eliminates this gap:

```text
write lock -> cập nhật cache -> lock read -> unlock write -> đọc cache
                                  |                         |
                                  +------ vẫn giữ read -----+
```

Other threads cannot acquire the write lock to modify the cache while the first thread still holds the read lock. Other readers can acquire the read lock once the write lock has been released.

## 3. Correct Downgrade Pattern

General pattern:

```java
Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();

writeLock.lock();
try {
    updateSharedState();
    readLock.lock();       // Lấy read lock khi vẫn đang giữ write lock
} finally {
    writeLock.unlock();    // Hạ cấp: chỉ còn giữ read lock
}

try {
    readConsistentState();
} finally {
    readLock.unlock();
}
```

For `ReentrantReadWriteLock`, the write owner is permitted to acquire the read lock. After the write lock is released, the read hold remains, so no other thread can acquire the write lock until the final read hold is released.

The key point is that `readLock.lock()` must occur before `writeLock.unlock()`. Once the read lock is acquired, the thread retains read access continuously across the boundary between the two phases.

### 3.1. Do Not Release the Read Lock Too Early

The read lock must be held throughout the entire read section needing protection. If the read lock is released before reading completes, another writer could start updating and alter the state that the read section is using.

Always place `unlock()` inside `finally` to ensure locks are released when reading or updating throws an exception.

## 4. Incorrect Example: Releasing Write Before Acquiring Read

The following snippet is not a safe downgrade:

```java
writeLock.lock();
try {
    updateSharedState();
} finally {
    writeLock.unlock();
}

readLock.lock();
try {
    readSharedState();
} finally {
    readLock.unlock();
}
```

Between the two lock blocks, another thread can acquire the write lock, update the state, and release the lock. The original thread then reads newer state without knowing another writer slipped in.

This is not a bug in `ReentrantReadWriteLock`; the code deliberately opened an unprotected time window. If the business logic needs to read the exact state immediately after the current thread's update, it must continuously hold at least one read hold during the ownership transition.

## 5. Practical Example: Updating a Cache and Reading a Snapshot

The example below uses a map cache. New data is prepared before acquiring the write lock so the lock is not held during I/O or long computations. After publishing the new map, the thread acquires the read lock before releasing the write lock, then copies the snapshot while holding only the read lock.

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class ConfigCache {
    private final ReentrantReadWriteLock rwLock =
            new ReentrantReadWriteLock();
    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();

    private Map<String, String> values = new HashMap<String, String>();

    public Map<String, String> refreshAndReadSnapshot() {
        // Chuẩn bị dữ liệu bên ngoài critical section.
        Map<String, String> freshValues = loadFreshValues();

        writeLock.lock();
        try {
            // Công bố một map mới; không sửa map đã công bố tại chỗ.
            values = new HashMap<String, String>(freshValues);

            // Downgrade: giữ read lock trước khi nhả write lock.
            readLock.lock();
        } finally {
            writeLock.unlock();
        }

        try {
            // Không writer nào có thể thay values trong lúc copy.
            Map<String, String> snapshot =
                    new HashMap<String, String>(values);
            return Collections.unmodifiableMap(snapshot);
        } finally {
            readLock.unlock();
        }
    }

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
            Map<String, String> updated =
                    new HashMap<String, String>(values);
            updated.put(key, value);
            values = updated;
        } finally {
            writeLock.unlock();
        }
    }

    private Map<String, String> loadFreshValues() {
        Map<String, String> loaded = new HashMap<String, String>();
        loaded.put("region", "ap-southeast-1");
        loaded.put("mode", "active");
        return loaded;
    }
}
```

`refreshAndReadSnapshot()` executes three phases:

1. Create fresh data before locking to avoid holding the write lock during loading or computation.
2. Under the write lock, replace the `values` reference with the new map and acquire the read lock before releasing the write lock.
3. Under the read lock, create an independent copy and then release the read lock.

The returned map is an unmodifiable copy via that map API. Because the example uses immutable `String` keys and values, a shallow copy suffices for illustration. If values are mutable objects, consider deep copying or designing immutable values.

## 6. Why Acquire the Read Lock Before Releasing the Write Lock?

Suppose thread A holds the write lock and has just updated the data. Thread B wants to write; thread C wants to read.

When A acquires the read lock while still holding the write lock:

- A remains the sole writer during the transition.
- B cannot acquire the write lock.
- C also cannot acquire the read lock yet while the write lock is still held.
- When A releases the write lock, A still holds the read lock.
- C can acquire the read lock and read concurrently with A.
- B must wait until all read holds are released.

Therefore, downgrading transitions from exclusive to shared without creating an unprotected time window.

If A released the write lock before acquiring the read lock, B could acquire the write lock ahead of A. Once B finishes updating, A would acquire the read lock; the state A reads would no longer be the state right after A's update.

## 7. Read Lock Cannot Be Upgraded Directly to Write Lock

`ReentrantReadWriteLock` supports downgrading, but does not support directly upgrading from a read lock to a write lock.

Suppose two threads A and B both hold the read lock. If both attempt to acquire the write lock while still holding the read lock:

- A must wait for B to release its read lock.
- B must wait for A to release its read lock.
- Neither releases the read lock because both are waiting for the write lock.

The result is deadlock.

Incorrect pattern:

```java
readLock.lock();
try {
    if (needsUpdate()) {
        writeLock.lock(); // Không thể nâng cấp theo cách này
        try {
            update();
        } finally {
            writeLock.unlock();
        }
    }
} finally {
    readLock.unlock();
}
```

If an update is needed, the thread must release the read lock first, then acquire the write lock and **re-check the condition** under the write lock:

```java
boolean updateNeeded;

readLock.lock();
try {
    updateNeeded = needsUpdate();
} finally {
    readLock.unlock();
}

if (updateNeeded) {
    writeLock.lock();
    try {
        // Trạng thái có thể đã thay đổi sau khi nhả read lock.
        if (needsUpdate()) {
            update();
        }
    } finally {
        writeLock.unlock();
    }
}
```

When releasing the read lock and then acquiring the write lock, state can change during the gap. Therefore, you must re-check the predicate after acquiring the write lock. This is a safe phase transition, though not an atomic upgrade.

If an atomic upgrade operation is needed, consider redesigning with an exclusive `Lock`, an appropriate optimistic read mechanism, or another coordination algorithm. `StampedLock` has `tryConvertToWriteLock` for certain conversion scenarios, but that is a different API and semantics; do not treat `ReentrantReadWriteLock` as having upgrade capability.

## 8. Reentrancy and Hold Counts

`ReentrantReadWriteLock` is a reentrant lock. A thread can acquire the write lock multiple times; each successful `lock()` must have a corresponding `unlock()`.

For a downgrade to actually allow other threads to acquire the read lock, the write hold count must reach 0. If a thread acquires the write lock twice but unlocks only once, it still retains exclusive write ownership despite already having a read hold.

Illustrative example:

```java
writeLock.lock();
writeLock.lock(); // write hold count = 2
try {
    update();
    readLock.lock(); // Lấy read hold khi vẫn là writer
} finally {
    writeLock.unlock(); // write hold count còn 1; chưa downgrade hoàn toàn
    writeLock.unlock(); // write hold count về 0; lúc này read hold còn giữ
}

try {
    readConsistentState();
} finally {
    readLock.unlock();
}
```

In application code, each method should clearly manage its own lock/unlock count and avoid unnecessary nested calls. Basic downgrade usage typically acquires the write lock only once. If using helpers that may reenter the write lock, understand the hold count and where each release is responsible.

## 9. Downgrade and Fairness

`ReentrantReadWriteLock` supports fair and non-fair modes:

- Non-fair mode generally yields higher throughput, though some waiters may wait long under heavy contention.
- Fair mode aims for lock-grant order close to waiting order; later-arriving readers or writers may have to wait behind earlier waiters.

Downgrading follows the same principle in both modes: the thread acquires the read lock before releasing the write lock. Fairness affects other waiters when they contend afterward; it does not change the mandatory ordering of the downgrade operation.

Do not enable fair mode just to "make downgrading safe." Correctness comes from holding the read lock before releasing the write lock. Fairness is a decision about wait characteristics and throughput, to be evaluated against the workload.

## 10. Cases Where You Should Not Downgrade

Not every write operation needs to keep a read lock afterward. If the thread does not need to read state after updating, release the write lock normally to reduce blocking time for other writers.

Downgrading can make other writers wait longer if the subsequent read section is prolonged. Avoid holding the read lock while:

- Calling slow network services or I/O.
- Waiting for user input or an external callback.
- Performing long computations that do not need access to protected state.
- Calling external code whose timing or lock acquisition order cannot be controlled.

An often better approach is to copy the required data inside a short read-lock region, release the lock, and then perform heavy processing on the independent copy.

## 11. Common Mistakes

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Releasing the write lock before acquiring the read lock | Another writer can slip into the gap | Acquire the read lock before releasing the write lock |
| Holding the read lock and waiting for the write lock | Can deadlock when multiple readers upgrade together | Release read lock, acquire write lock, re-check predicate |
| Thinking downgrading automatically guarantees immutable data | Mutable objects can still be modified if locks are bypassed | Protect every access or use immutable objects |
| Unlocking write only once despite nested acquisitions | Write hold count remains positive; other readers cannot enter | Balance every lock/unlock pair |
| Releasing the read lock before finishing the read | A writer can modify state during the read | Hold the read lock throughout the protected section |
| Holding the read lock during long I/O | Writers are blocked for a long time | Copy data briefly under the lock and process outside |
| Assuming fair mode fixes an incorrect downgrade order | An unlocked gap still exists | Fix the lock acquisition/release sequence |
| Not re-checking the predicate after releasing read to acquire write | Acting on decisions based on stale state | Re-check under the write lock |

## 12. Self-Check Exercises

1. Write a snippet that acquires the write lock, updates state, acquires the read lock, and then releases the write lock. Explain why this is a downgrade.
2. Describe an execution schedule where another writer slips in between `writeLock.unlock()` and `readLock.lock()`. How might the state read by the initial thread differ?
3. Why does `ReentrantReadWriteLock` allow a writer to acquire the read lock, yet disallow a reader from upgrading directly to the write lock?
4. Two readers hold the read lock concurrently and both call `writeLock.lock()`. Describe the condition leading to deadlock.
5. After releasing the read lock to acquire the write lock, why must the update condition be re-checked?
6. If the write lock was acquired twice, does calling `unlock()` once complete the downgrade? Explain using the hold count.
7. A cache refresh needs to fetch remote data and then publish a new map. Why should data be fetched before acquiring the write lock?
8. After downgrading, the read portion needs to call an HTTP service that takes 10 seconds. What is the impact on other writers and how can this be redesigned?
9. Does fair mode make releasing write before acquiring read safe? Why or why not?
10. When should you use a regular read lock instead of downgrading?

## 13. Principles for Modern Java

- Downgrade when you need to continue reading newly updated state without allowing another writer to slip between the two phases.
- Always acquire the read lock while still holding the write lock, and only then release the write lock.
- Hold the read lock across the entire read section needing protection and release it in `finally`.
- Do not attempt to upgrade directly from a read lock to a write lock.
- If you must transition from read to write, release read, acquire write, and then re-check the condition.
- Balance lock/unlock counts accurately when using reentrant locks.
- Keep critical sections short; avoid slow I/O and callbacks while holding read/write locks.
- Use fairness based on wait-latency and throughput requirements, not as a replacement for downgrade rules.
- Use immutable data or separately protect mutable state inside elements.

## References

- [Java SE 25 API – ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html) — support for downgrade, reentrancy, read/write hold counts, and fairness.
- [Java SE 25 API – ReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html) — contract for read lock and write lock.
- [Java SE 25 API – Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html) — lock/unlock operations and memory synchronization.
- [Java SE 25 API – StampedLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/StampedLock.html) — an alternative offering stamp conversion APIs in suitable cases.
