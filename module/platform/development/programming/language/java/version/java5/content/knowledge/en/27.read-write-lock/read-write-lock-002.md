# ReentrantReadWriteLock and Concurrent Read Access

`ReentrantReadWriteLock` is an implementation of `ReadWriteLock` that allows multiple threads to hold the read lock concurrently, while the write lock is always exclusive. This mechanism is useful for state that is read frequently and updated less often: multiple readers can access concurrently, while a writer must wait until no other reader or writer holds the lock.

Concurrent read capability does not mean every workload runs faster. Read locks still carry coordination overhead; writers may have to wait for active readers; and if the application holds a read lock for too long, updates can be delayed. Choose a read-write lock when read duration is significant, read count is high, and read/write regions can be clearly separated.

An important aspect of `ReentrantReadWriteLock` is that **downgrading is supported, but direct upgrading is not safe**: a writer can additionally acquire the read lock and then release the write lock to transition to a read-only state; a reader cannot hold the read lock and wait to acquire the write lock because its own read lock prevents the writer from being granted access.

## 1. What Problem Does ReadWriteLock Solve?

With an exclusive lock such as `synchronized` or `ReentrantLock`, only one thread enters the protected region at a time, even when threads are only reading data. For read-heavy data, serializing all readers can limit concurrency.

`ReadWriteLock` provides two locks:

- **Read lock:** multiple threads can hold it concurrently, provided no writer holds the write lock.
- **Write lock:** only one thread may hold it; when the write lock is held, no other thread can acquire the read lock or the write lock.

`ReentrantReadWriteLock` implements that contract:

```text
                 ReentrantReadWriteLock
                    /           \
                   /             \
             ReadLock           WriteLock
                 |                  |
       Nhiều reader cùng giữ   Một writer độc quyền
                 |                  |
       Không có writer đang giữ write lock

Read lock đang được giữ:
  - Reader khác có thể vào.
  - Writer phải chờ.

Write lock đang được giữ:
  - Reader mới phải chờ.
  - Writer khác phải chờ.
```

For example, a configuration cache is read by many requests and occasionally refreshed. Requests can read the cache simultaneously; operations that modify the cache need the write lock so readers do not observe an in-progress update state.

## 2. Creating ReentrantReadWriteLock and Obtaining Both Locks

`ReentrantReadWriteLock` provides two lock objects via `readLock()` and `writeLock()`:

```java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public class SettingsStore {
    private final ReentrantReadWriteLock rwLock =
            new ReentrantReadWriteLock();
    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();

    private String endpoint;

    public String getEndpoint() {
        readLock.lock();
        try {
            return endpoint;
        } finally {
            readLock.unlock();
        }
    }

    public void setEndpoint(String value) {
        writeLock.lock();
        try {
            endpoint = value;
        } finally {
            writeLock.unlock();
        }
    }
}
```

`getEndpoint()` uses the read lock because it only reads state. `setEndpoint()` uses the write lock because it modifies state. If all access paths to `endpoint` follow the same protocol, multiple readers can read concurrently but cannot read while a writer is changing the value.

Always release the lock in `finally`. Both the read lock and the write lock are explicit locks; if an exception escapes before `unlock()`, other threads can be blocked.

## 3. Compatibility Rules Between Readers and Writers

The lock-granting rules can be summarized as follows:

| Currently Held Lock | New Thread Wants Read Lock | New Thread Wants Write Lock |
| --- | --- | --- |
| No lock held | Granted | Granted |
| One or more read locks | Granted additionally | Must wait |
| One write lock | Must wait | Must wait |

The write lock is exclusive. The read lock is shared, but only while no writer holds the write lock.

### 3.1. Readers Do Not Read Through an Update

Suppose a writer replaces a configuration consisting of multiple fields:

```java
writeLock.lock();
try {
    host = newHost;
    port = newPort;
    enabled = true;
} finally {
    writeLock.unlock();
}
```

A reader acquiring the read lock must wait for the writer to release the write lock. Once the reader acquires the read lock, it observes the state after the completed update according to the memory consistency contract. A reader cannot slip in between the three assignments if it also obeys the read lock.

If a getter bypasses the read lock or a writer updates without using the write lock, the protocol is broken. A read-write lock only protects access paths that follow the lock together.

### 3.2. Do Not Use the Read Lock for Write Operations

The read lock allows multiple readers to hold it simultaneously. Therefore, it must not be used to protect operations that modify shared data:

```java
readLock.lock();
try {
    counter++; // Sai: nhiều thread có thể cùng thực hiện.
} finally {
    readLock.unlock();
}
```

Threads holding the read lock concurrently do not exclude one another. Every mutation requires the write lock or a separate synchronization mechanism with a clear contract.

## 4. Example: Read-Heavy, Write-Infrequent Cache

A simple cache can use a `HashMap` inside a read-write lock:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class ConfigCache {
    private final Map<String, String> values =
            new HashMap<String, String>();
    private final ReentrantReadWriteLock rwLock =
            new ReentrantReadWriteLock();
    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();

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
}
```

Calls to `get()` can execute concurrently. `put()` and `remove()` must wait for all active readers to finish and prevent new readers from entering during the update.

### 4.1. Iterating a Collection Requires Holding the Read Lock During Iteration

If an iterator or view of the `HashMap` is returned outside and the read lock is released, the caller may iterate while a writer modifies the map. Instead, create a snapshot while holding the read lock:

```java
public Map<String, String> snapshot() {
    readLock.lock();
    try {
        return new HashMap<String, String>(values);
    } finally {
        readLock.unlock();
    }
}
```

The caller receives an independent copy of the map structure. This is a shallow copy: if values are mutable objects, value references are still shared. If a deep snapshot is needed, copy the values or use immutable values depending on the data design.

### 4.2. Do Not Call External Code While Holding the Read Lock Too Long

A read method may call a serializer, network client, or callback. If the read lock is held throughout that call, writers must wait until all external activity completes. A slow request can prolong cache update latency.

If possible, fetch the required data or snapshot within a short read-lock region, release the lock, and then perform slow work outside. Do this only when the snapshot contains sufficient data and invariants do not need protection across the entire operation.

## 5. Reentrancy of ReentrantReadWriteLock

`ReentrantReadWriteLock` supports reentrancy:

- A thread currently holding the write lock can reacquire the write lock.
- A thread currently holding the read lock can reacquire the read lock.
- A thread currently holding the write lock can acquire the read lock.
- A thread currently holding the read lock cannot acquire the write lock via direct upgrade.

Hold counts are tracked per thread. Each successful lock acquisition requires a corresponding unlock.

### 5.1. Writer Calling Another Method Requiring the Write Lock

Example:

```java
final class Registry {
    private final ReentrantReadWriteLock rw =
            new ReentrantReadWriteLock();
    private final Lock write = rw.writeLock();
    private int version;

    public void update() {
        write.lock();
        try {
            version++;
            validate();
        } finally {
            write.unlock();
        }
    }

    private void validate() {
        write.lock();
        try {
            if (version < 0) {
                throw new IllegalStateException("invalid version");
            }
        } finally {
            write.unlock();
        }
    }
}
```

`update()` already holds the write lock when calling `validate()`. The same thread successfully reacquires the write lock; when `validate()` releases one level, `update()` still holds the lock until the outer `finally`.

### 5.2. Reader Calling Another Method Requiring the Read Lock

A thread can acquire the read lock in a nested manner:

```java
readLock.lock();
try {
    readPartA();
    readPartB(); // Có thể lấy lại cùng read lock.
} finally {
    readLock.unlock();
}
```

Each read lock acquisition must be balanced with a release. Do not leave a release missing, causing the reader to keep holding the lock and writers to wait unexpectedly.

## 6. Downgrade: From Write Lock to Read Lock

Downgrading is transitioning from exclusive write ownership to a read-only state while maintaining continuous protection of the data. `ReentrantReadWriteLock` supports this pattern because a writer is allowed to acquire the read lock while holding the write lock.

Correct sequence:

1. Acquire the write lock.
2. Update the state.
3. Acquire the read lock before releasing the write lock.
4. Release the write lock.
5. Continue reading while still holding the read lock.
6. Finally release the read lock.

Example:

```java
private final ReentrantReadWriteLock rw =
        new ReentrantReadWriteLock();
private final Lock read = rw.readLock();
private final Lock write = rw.writeLock();
private boolean valid;
private String cachedValue;

public String refreshAndRead() {
    write.lock();
    try {
        if (!valid) {
            cachedValue = loadValue();
            valid = true;
        }
        // Downgrade: lấy read trước khi nhả write.
        read.lock();
    } finally {
        write.unlock();
    }

    try {
        return cachedValue;
    } finally {
        read.unlock();
    }
}
```

After acquiring the read lock, the thread releases the write lock. Other writers must still wait because the read lock is held; other readers can enter. The current thread reads the refreshed data without creating a gap between updating and switching to read mode.

If the write lock is released first and the read lock is acquired afterward, another writer could update the state between the two operations. In that case, the first thread no longer holds the snapshot it just created.

## 7. Upgrade: Do Not Upgrade Read Lock Directly to Write Lock

`ReentrantReadWriteLock` does not support directly upgrading from a read lock to a write lock. If a thread holds the read lock and calls `writeLock().lock()`, it will wait for writer access to be granted; however, a writer must wait for all read locks to be released, including the read lock of the waiting thread itself. The thread blocks itself.

Dangerous pattern:

```java
read.lock();
try {
    if (needsUpdate()) {
        write.lock(); // Có thể deadlock: vẫn đang giữ read lock.
        try {
            update();
        } finally {
            write.unlock();
        }
    }
} finally {
    read.unlock();
}
```

If an update is needed when stale data is detected, use this procedure:

1. Acquire the read lock to check.
2. If an update is needed, release the read lock.
3. Acquire the write lock.
4. Re-check the condition because another thread may have updated during the gap.
5. Update if still needed.
6. Release the write lock.

Example:

```java
public String getOrRefresh() {
    read.lock();
    try {
        if (valid) {
            return cachedValue;
        }
    } finally {
        read.unlock();
    }

    write.lock();
    try {
        // Bắt buộc kiểm tra lại sau khi lấy write lock.
        if (!valid) {
            cachedValue = loadValue();
            valid = true;
        }
        return cachedValue;
    } finally {
        write.unlock();
    }
}
```

Re-checking is necessary: while this thread releases the read lock and waits for the write lock, another thread may have refreshed the cache. If the second check is omitted, the system might reload data unnecessarily or overwrite a newer result.

### 7.1. When Can StampedLock Be Used?

Since Java 8, `StampedLock` has an optimistic read mechanism and some capabilities to convert stamps between read and write. This is a different API from `ReentrantReadWriteLock`: it is non-reentrant and manages stamps completely differently. Only consider it when you have measured that the read-write lock is a bottleneck and the workload fits; do not mechanically swap the two lock types.

For code that needs reentrancy, conditions, or familiar `Lock` ownership rules, `ReentrantReadWriteLock` remains the clear choice. This section only mentions `StampedLock` as a distinct modern option and does not use it in the main examples.

## 8. Fairness and Writer Starvation Risk

`ReentrantReadWriteLock` supports the default non-fair mode and a fair mode:

```java
ReentrantReadWriteLock nonFair =
        new ReentrantReadWriteLock();

ReentrantReadWriteLock fair =
        new ReentrantReadWriteLock(true);
```

- **Non-fair:** throughput is usually higher because it does not always have to prioritize the longest-waiting thread. New readers can overtake a waiting writer in some situations, delaying the writer for a long time if readers arrive continuously.
- **Fair:** waiting threads are served under a policy close to arrival order. When a writer is already waiting, new readers generally cannot overtake that writer. This reduces writer starvation risk but may lower throughput.

Fairness is a lock coordination policy, not a real-time guarantee. Granted threads still depend on the OS scheduler and JVM load.

### 8.1. Parameterless tryLock May Bypass Fairness

The parameterless `readLock().tryLock()` and `writeLock().tryLock()` overloads can acquire the lock immediately if the state permits, even when other threads are waiting. This behavior does not obey the fairness queue.

If a try attempt that respects fairness is needed, use the timed overload (a timeout of 0 can be used) and handle `InterruptedException`:

```java
boolean acquired = false;
try {
    acquired = write.tryLock(0, TimeUnit.SECONDS);
    if (!acquired) {
        return;
    }
    update();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
} finally {
    if (acquired) {
        write.unlock();
    }
}
```

Do not choose a fair lock purely on the assumption that "fair is always better." Measure throughput and wait times for writers and readers under representative load.

## 9. Condition Is Supported Only on the Write Lock

`ReadWriteLock` does not declare `newCondition()`. With `ReentrantReadWriteLock`, the write lock supports conditions:

```java
Condition changed = rw.writeLock().newCondition();
```

The read lock does not support conditions; calling `newCondition()` on the read lock throws `UnsupportedOperationException`.

The conceptual reason: `Condition.await()` must release an exclusive lock so another thread can modify the predicate and signal. A read lock can be held by multiple threads simultaneously, so there is no corresponding release/restore operation for read access to uphold predicates under the condition protocol.

If waiting on state changes is required, design the condition around the write lock and protect the predicate with the write lock:

```java
private final ReentrantReadWriteLock rw =
        new ReentrantReadWriteLock();
private final Lock write = rw.writeLock();
private final Condition dataAvailable = write.newCondition();
private boolean available;

public void awaitData() throws InterruptedException {
    write.lock();
    try {
        while (!available) {
            dataAvailable.await();
        }
    } finally {
        write.unlock();
    }
}

public void publishData() {
    write.lock();
    try {
        available = true;
        dataAvailable.signalAll();
    } finally {
        write.unlock();
    }
}
```

Always check the predicate inside a `while` loop, because spurious wakeups can occur or the state can change before the awakened thread reacquires the lock. Once `await()` returns, the thread has reacquired the write lock.

## 10. Memory Consistency and Visibility

A read-write lock establishes memory synchronization relationships. Releasing a write lock publishes preceding updates to a thread that subsequently acquires the read lock or write lock successfully on the same lock. Therefore, readers can observe state updated by a writer when readers follow the lock protocol.

```text
Writer thread                         Reader thread
-------------                         -------------
write.lock()
update shared fields
write.unlock()
       |
       | happens-before
       v
                                      read.lock()
                                      read shared fields
                                      read.unlock()
```

Example:

```java
final class VersionedConfig {
    private final ReentrantReadWriteLock rw =
            new ReentrantReadWriteLock();
    private final Lock read = rw.readLock();
    private final Lock write = rw.writeLock();

    private int version;
    private String endpoint;

    public void replace(int newVersion, String newEndpoint) {
        write.lock();
        try {
            version = newVersion;
            endpoint = newEndpoint;
        } finally {
            write.unlock();
        }
    }

    public String describe() {
        read.lock();
        try {
            return version + ":" + endpoint;
        } finally {
            read.unlock();
        }
    }
}
```

Readers do not see half-updated state if both the writer and readers adhere to the same lock. There is no need to declare each field `volatile` solely to publish updates protected by the write lock to readers that subsequently acquire the read lock.

If a code path reads or writes fields without acquiring the lock, it falls outside this visibility protocol. Do not mix locked and unlocked accesses unless another synchronization mechanism is explicitly designed.

## 11. Is ReadWriteLock Always Faster Than ReentrantLock?

No. A read-write lock is best suited when:

- The number of reads is much larger than the number of writes.
- Read sections are long enough for lock overhead shared across multiple readers to matter.
- Readers can genuinely execute independently.
- Writers do not need to update too frequently or hold the lock for too long.

`ReentrantLock` or `synchronized` is often better when:

- The critical section is very short.
- Read and write frequencies are similar.
- Many writers compete.
- The cost of managing read/write state outweighs the benefit of concurrent reading.
- Logic frequently needs to coordinate multiple states and locks.

| Criterion | `ReentrantLock` | `ReentrantReadWriteLock` |
| --- | --- | --- |
| Concurrent readers | No; exclusive lock | Multiple readers allowed when there is no writer |
| Writer | Exclusive | Exclusive and blocks readers |
| Best suited for | Short critical sections, mixed reads/writes | Read-heavy workloads, sufficiently long read sections |
| Complexity | One lock and one ownership rule | Must classify reads/writes properly and manage two locks |
| Risks to watch | Contention among all threads | Writer waiting long on readers; direct upgrade unsupported |

A read-write lock is a workload-specific optimization, not a default replacement for an exclusive lock.

Read locks do not eliminate contention completely. Readers still update the lock's synchronization metadata; on short workloads or with few cores, the overhead can exceed the benefit.

### 11.1. Writers Must Wait for Readers

A writer is granted the write lock only when no other reader or writer holds the lock. A reader performing slow I/O or long processing inside a read-lock section can prolong the time writers must wait.

Keep read locks short, strictly around accessing the data that needs protection. If long processing is required, take an appropriate snapshot and release the lock before executing the heavy work.

### 11.2. Do Not Hold a Read Lock While Waiting for Another Task That Needs the Write Lock

If a reader holds the read lock and waits on `Future.get()` for a task that needs the write lock on the same structure, a waiting cycle can occur: the reader will not release the read lock until the task completes; the task cannot acquire the write lock until the reader releases it. Avoid waiting on I/O, a `Future`, or callbacks that might need the same lock inside a critical section.

## 12. Inspection Methods and Limitations

`ReentrantReadWriteLock` provides methods for monitoring/diagnostics:

- `getReadLockCount()`: number of read locks currently held across the entire lock at the time of inspection.
- `getReadHoldCount()`: number of times the current thread holds the read lock.
- `isWriteLocked()`: whether any thread is currently holding the write lock.
- `isWriteLockedByCurrentThread()`: whether the current thread is holding the write lock.
- `getWriteHoldCount()`: number of times the current thread holds the write lock.
- `isFair()`: whether the lock is configured as fair.
- `getQueueLength()`: estimated number of threads waiting to acquire the lock.

These values are only observation snapshots; state can change immediately after reading. Do not use `getReadLockCount()` to decide whether writing is possible, and do not use `getQueueLength()` to coordinate correctness. Call `writeLock().lock()` or `tryLock()` to perform real synchronization operations.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using a read lock to update data | Multiple readers can write simultaneously | Use the write lock |
| Assuming the write lock only blocks other writers | Readers must also wait for the write lock | Separate read and write regions clearly |
| Holding a read lock and then acquiring the write lock | Thread may wait on its own read lock | Release read, acquire write, re-check predicate |
| Releasing write before acquiring read when downgrading | Another writer can slip into the gap | Acquire read before releasing write |
| Forgetting unlock in finally | Other readers/writers can wait forever | Balance lock/unlock on every exit path |
| Returning internal iterator/view after releasing read lock | Caller can iterate concurrently with a writer | Create a snapshot under the read lock or provide a locked access API |
| Assuming a read-write lock is always faster | Overhead and contention may exceed benefits | Measure the real read/write workload |
| Ignoring fairness and writer starvation | Writers can be delayed for a long time in continuous-reader workloads | Consider fair mode and measure latency |
| Thinking parameterless tryLock obeys fairness | It can overtake waiting threads | Use timed tryLock if fairness matters |
| Calling newCondition on the read lock | Throws UnsupportedOperationException | Create Condition from the write lock |
| Using diagnostic size/count as synchronization condition | Snapshot can become stale immediately after reading | Use actual lock operations |
| Waiting on Future or I/O while holding a lock | Can block writers or cause cross-layer deadlock | Capture a snapshot and release the lock before waiting |

## 14. Practice Exercises

### Exercise 1 — Can Readers Run Concurrently?

Two threads simultaneously call a getter using `readLock().lock()` on a `ReentrantReadWriteLock`, with no writer holding the lock. Can both be inside the read section at the same time?

**Answer:** yes. The read lock is shared among multiple readers when no writer holds the write lock.

### Exercise 2 — Can a Writer Enter While Readers Remain?

One thread is holding the read lock. Another thread calls `writeLock().lock()`. Is the writer granted access immediately?

**Answer:** no. The writer must wait until all read locks are released and no other writer holds the lock.

### Exercise 3 — Why Does a Direct Upgrade Deadlock?

A thread holds the read lock and then calls `writeLock().lock()`. Why can it wait forever?

**Answer:** the write lock requires exclusivity and must wait for current read locks to be released. The thread waiting for write still holds its own read lock, so the condition for granting write can never be met. Release read first, acquire write, and re-check the condition.

### Exercise 4 — Correct Downgrade Sequence

After updating data under the write lock, you need to continue reading the snapshot without allowing another writer to slip in. In what order should the locks be acquired?

**Answer:** acquire the read lock while still holding the write lock, then release the write lock and continue reading under the read lock. Finally release the read lock.

### Exercise 5 — Fair Lock and tryLock

A lock is created with `new ReentrantReadWriteLock(true)`. A new thread calls parameterless `readLock().tryLock()` while a writer is waiting. Is the new thread guaranteed to queue behind the writer?

**Answer:** no. Parameterless `tryLock()` can bypass fairness if the read lock is currently available to acquire. Use the timed overload `tryLock(0, unit)` if fairness policy must be respected and handle interrupts.

### Exercise 6 — Which Lock Creates a Condition?

An application calls `rw.readLock().newCondition()`. What is the behavior?

**Answer:** the read lock of `ReentrantReadWriteLock` does not support `Condition`; the call throws `UnsupportedOperationException`. Create the `Condition` from `rw.writeLock().newCondition()` and protect the predicate with the write lock.

### Exercise 7 — Should Read-Write Locks Be Used for Every Cache?

A cache has a getter that only reads a very short field and updates occur almost as frequently. Is `ReentrantReadWriteLock` guaranteed to be faster than `ReentrantLock`?

**Answer:** no. Read/write lock management overhead can exceed the benefit of parallel readers, especially with very short read sections and high writer contention. Measure a representative workload before choosing.

## Key Takeaways

- `ReentrantReadWriteLock` allows multiple readers to hold the read lock concurrently; the write lock is always exclusive and blocks both readers and other writers.
- Use the read lock for read-only operations and the write lock for every mutation; all access paths must follow the same protocol.
- Locks are reentrant; every successful acquisition must be balanced with an unlock in `finally`.
- Downgrading works: acquire the read lock before releasing the write lock to maintain continuous data protection.
- Do not upgrade directly from a read lock to a write lock; release read, acquire write, and re-check the condition.
- Fair mode can reduce the risk of writers being overtaken by new readers, though usually at a throughput cost; untimed `tryLock()` can bypass fairness.
- `Condition` can only be created from the write lock; always wait on predicates inside a `while` loop.
- Read-write locks are not always faster than exclusive locks. Measure the read/write ratio, critical section duration, and writer wait time.
- Create a snapshot while holding the read lock if data needs to be exposed externally; avoid returning a mutable iterator/view and then releasing the lock.
