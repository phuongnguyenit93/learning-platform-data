# Purpose of Separating Read and Write Locks

## 1. Context and Goals

When multiple threads access shared state concurrently, locks help protect data from uncoordinated read/write operations. An exclusive lock such as `synchronized` or `ReentrantLock` typically allows only one thread into the critical section at a time, even when threads are only reading data.

`ReadWriteLock` solves a specific situation: **multiple threads can read at the same time, but write operations must be exclusive**. It separates lock access into two types:

- **Read lock:** multiple readers can hold the lock concurrently if no writer is currently holding the lock.
- **Write lock:** only one writer may hold it; during that time no other reader or writer can enter the protected region.

`ReadWriteLock` was introduced in Java 5 and remains appropriate in modern Java when shared state has a high read ratio, fewer updates, and the read section is long enough for the benefits of concurrent execution to outweigh the overhead of managing two lock types.

After this lesson, you will be able to:

- Explain why separating read locks and write locks increases concurrency.
- Use `ReadWriteLock` and `ReentrantReadWriteLock` to protect shared state.
- Determine when a read-write lock is beneficial and when a simpler exclusive lock is better.
- Understand reentrancy, downgrading, and the restriction on upgrading from a read lock to a write lock.
- Choose a fairness policy and recognize starvation risks.
- Ensure memory visibility and prevent mutable data from escaping the lock scope.

## 2. One Exclusive Lock vs. Two Lock Types

Suppose there is a cache read by many requests and occasionally updated by a task:

- If every operation uses a single exclusive lock, two read-only requests must also wait in line one after another.
- If a read-write lock is used, read requests can access the data concurrently.
- When a request needs to update, the writer must wait for current readers to leave the read section; while the writer holds the lock, new readers must also wait.

Diagram:

~~~text
ReadWriteLock

Reader A ----\
Reader B -----+---- cùng giữ READ lock ----+
Reader C ----/                             |
                                            | Writer chờ
                                            v
                                     WRITE lock độc quyền
                                            |
                                  Reader/Writer khác chờ
                                            |
                                            v
                                       unlock()
                                            |
                                  Readers có thể tiếp tục
~~~

| Lock Type | Who Can Hold It Simultaneously? | Purpose |
| --- | --- | --- |
| Read lock | Multiple readers; no writer holding concurrently. | Read state without modifying it. |
| Write lock | A single writer; no other reader or writer. | Modify state and protect read-modify-write operations. |

A read-write lock does not automatically know whether a piece of code is a read or a write. The application itself must choose the right lock for each operation and ensure that every access path to the shared state follows the same protocol.

## 3. ReadWriteLock and ReentrantReadWriteLock API

`ReadWriteLock` is an interface that provides two `Lock` objects:

~~~java
public interface ReadWriteLock {
    Lock readLock();
    Lock writeLock();
}
~~~

The commonly used standard implementation is `ReentrantReadWriteLock`:

~~~java
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReadWriteLock lock = new ReentrantReadWriteLock();
~~~

The application acquires the appropriate lock type before entering the critical section:

~~~java
Lock read = lock.readLock();
Lock write = lock.writeLock();

read.lock();
try {
    // Chỉ đọc trạng thái dùng chung.
} finally {
    read.unlock();
}

write.lock();
try {
    // Thay đổi trạng thái dùng chung.
} finally {
    write.unlock();
}
~~~

`ReentrantReadWriteLock` provides reentrancy: a thread currently holding the write lock can acquire the write lock again; a thread currently holding the read lock can acquire the read lock again. Each successful acquisition must have a corresponding release.

A writer currently holding the write lock can also acquire the read lock. This rule allows **downgrading** from write access to read access without creating an unprotected gap.

## 4. Why Can Separating Locks Increase Throughput?

With an exclusive lock, all operations must be serialized:

~~~text
Exclusive lock:
Reader A -> Reader B -> Reader C -> Writer
~~~

With a read-write lock, read operations can run concurrently:

~~~text
ReadWriteLock:
Reader A -----\
Reader B ------+---- chạy đồng thời
Reader C -----/
                         |
                         v
                 Writer chạy độc quyền
~~~

Benefits appear when:

- Multiple threads read the same data.
- The read ratio is significantly higher than the write ratio.
- The read section is long enough or resource-intensive enough for parallel execution to be meaningful.
- Write operations do not occur so continuously that readers frequently have to wait.
- The additional synchronization overhead is smaller than the benefit of allowing multiple concurrent readers.

Suitable examples include configuration caches, lookup tables, mostly read-only registries, and reference data updated in batches.

### ReadWriteLock Is Not Always Faster

A read-write lock has overhead for managing reader/writer state, coordinating waiting threads, and contention on the synchronization structure. If the critical section is very short, the map is small, the number of threads is small, or the write ratio is high, a simple `synchronized` block or `ReentrantLock` may be faster and easier to understand.

There is no fixed read/write ratio to decide in place of measurement. Benchmark a realistic workload, including data size, number of readers/writers, lock hold time, and latency under contention.

## 5. Example: Read-Heavy, Write-Infrequent Cache

The following example uses Java 5 syntax, protecting a `HashMap` with a `ReentrantReadWriteLock`. Multiple threads can call `get` at the same time; `put` must acquire the write lock:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public class ConfigCache {
    private final Map<String, String> values =
            new HashMap<String, String>();
    private final ReadWriteLock rwLock =
            new ReentrantReadWriteLock();

    public String get(String key) {
        Lock readLock = rwLock.readLock();
        readLock.lock();
        try {
            return values.get(key);
        } finally {
            readLock.unlock();
        }
    }

    public void put(String key, String value) {
        Lock writeLock = rwLock.writeLock();
        writeLock.lock();
        try {
            values.put(key, value);
        } finally {
            writeLock.unlock();
        }
    }

    public boolean containsKey(String key) {
        Lock readLock = rwLock.readLock();
        readLock.lock();
        try {
            return values.containsKey(key);
        } finally {
            readLock.unlock();
        }
    }
}
~~~

`HashMap` in the example is not thread-safe on its own. It is used safely because all read operations acquire the read lock and all mutating operations acquire the write lock of the same `ReadWriteLock`.

There must be no other method accessing `values` without acquiring the proper lock. Even a single unsynchronized access path can break the design's guarantees.

### Protecting Read-Modify-Write Operations

If an operation needs to read the current value and then update based on that value, the entire sequence must be protected by the write lock:

~~~java
public int increment(String key) {
    Lock writeLock = rwLock.writeLock();
    writeLock.lock();
    try {
        String current = values.get(key);
        int next = current == null
                ? 1
                : Integer.parseInt(current) + 1;
        values.put(key, String.valueOf(next));
        return next;
    } finally {
        writeLock.unlock();
    }
}
~~~

Do not perform `get()` under the read lock, release the lock, then `put()` under the write lock and assume the entire increment is atomic. Another writer can update in between the two phases. When an operation has logic that depends on the current value, use the write lock for the entire read-modify-write section.

## 6. Reentrancy and Lock Acquisition Rules

`ReentrantReadWriteLock` allows a thread to reacquire the lock type it already holds:

- A reader can acquire the read lock multiple times.
- A writer can acquire the write lock multiple times.
- A writer holding the write lock can acquire the read lock.
- A reader cannot acquire the write lock while still holding the read lock of the same lock through a normal upgrade.

Each lock acquisition increases the corresponding hold count. `unlock()` must be called the matching number of times to return the hold count to 0.

### 6.1. No Direct Upgrade from Read Lock to Write Lock

Suppose threads A and B both hold the read lock. If both try to acquire the write lock while still holding the read lock, each thread waits for the other reader to release the lock. But since they themselves still hold the read lock, neither thread can make progress:

~~~text
Thread A: giữ READ ---- chờ WRITE
Thread B: giữ READ ---- chờ WRITE

WRITE chỉ cấp khi không còn READ.
Hai luồng đều không nhả READ -> deadlock.
~~~

`ReentrantReadWriteLock` does not support upgrading a read lock to a write lock in this way. If an update is needed:

1. Release the read lock.
2. Acquire the write lock.
3. Re-read the state because the data may have changed during the gap.
4. Check the condition and perform the update.

Pattern example:

~~~java
String value;
Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();

readLock.lock();
try {
    value = values.get("mode");
} finally {
    readLock.unlock();
}

if (needsRefresh(value)) {
    writeLock.lock();
    try {
        // Phải kiểm tra lại sau khi lấy write lock.
        value = values.get("mode");
        if (needsRefresh(value)) {
            values.put("mode", loadNewMode());
        }
    } finally {
        writeLock.unlock();
    }
}
~~~

This pattern avoids the upgrade deadlock, though multiple threads may load data concurrently before one thread acquires the write lock. Re-checking inside the write lock prevents overwriting a newer update. If loading data is slow, you should not hold the write lock while calling an external service; design a separate data-loading protocol that controls duplicate work.

### 6.2. Downgrade from Write Lock to Read Lock

A writer can acquire the read lock before releasing the write lock. In doing so, the state remains continuously protected during the transition from write access to read access:

~~~java
Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();

writeLock.lock();
try {
    updateConfiguration();
    readLock.lock(); // Writer được phép lấy read lock.
} finally {
    writeLock.unlock();
}

try {
    useConfigurationForRead();
} finally {
    readLock.unlock();
}
~~~

After acquiring the read lock, the writer releases the write lock. Other readers can enter, but new writers must still wait until the read lock is released. This is a valid downgrade; it is not an upgrade from read to write.

## 7. Fairness and Starvation Risks

A fairness mode can be chosen when creating `ReentrantReadWriteLock`:

~~~java
ReadWriteLock fairLock = new ReentrantReadWriteLock(true);
ReadWriteLock nonFairLock = new ReentrantReadWriteLock(false);
~~~

| Mode | General Behavior | Trade-off |
| --- | --- | --- |
| Non-fair (default) | Lock grant order is not guaranteed by arrival order; a new thread may acquire the lock ahead of waiting threads. | Usually higher throughput, but a reader or writer may be delayed for a very long time under continuous contention. |
| Fair | Favors roughly the order of waiting threads; a group of readers may be granted together when standing ahead of a writer in the queue. | Reduces starvation risk, but may reduce throughput. |

Fairness does not guarantee strict execution order across the entire application. The OS scheduler still determines when a thread that has been granted the lock actually runs.

Choose fairness when bounded wait times and the risk of a group of threads starving are important requirements. If throughput is prioritized, the non-fair default may be more suitable. Measure under realistic load rather than reasoning solely from the number of readers and writers.

## 8. Memory Visibility and Protected Data Scope

Successful lock/unlock operations have memory synchronization effects equivalent to the monitor mechanism. With a read-write lock, releasing the write lock publishes changes made in the critical section to subsequent successful read lock or write lock acquisitions on the same lock.

In the cache example:

1. The writer acquires the write lock and updates `values`.
2. The writer calls `unlock()`.
3. A reader subsequently acquires the read lock successfully.
4. The reader sees the changes published before the write lock release.

This guarantee applies only when threads coordinate through the same lock object. If there is a read or write path that does not acquire the lock, that path does not automatically receive visibility guarantees from the read-write lock.

### Do Not Return Mutable Data Outside While Bypassing the Lock Protocol

If a map stores a mutable object, returning the object directly to the caller can allow the caller to modify it without acquiring the write lock:

~~~java
public UserConfig getConfig(String key) {
    readLock.lock();
    try {
        return configs.get(key); // Trả tham chiếu mutable ra ngoài
    } finally {
        readLock.unlock();
    }
}
~~~

The lock only protects the duration while `getConfig` is running. After returning, the caller can access the object without holding the read lock. Safer approaches are:

- Store immutable objects and replace the whole object on update.
- Return an independent copy created while holding the read lock.
- Provide dedicated read/write methods so callers do not modify the object directly.
- If operations on a mutable object are required, design a clearly scoped locking protocol and do not let callers break it arbitrarily.

## 9. Condition and ReadWriteLock

`ReadWriteLock` provides only two `Lock` objects. With `ReentrantReadWriteLock`:

- The write lock supports `newCondition()`.
- The read lock does not support conditions; calling `newCondition()` on the read lock throws `UnsupportedOperationException`.

If waiting on a state condition is needed, the write lock is typically used to protect the condition along with `Condition.await()/signal()`. The waiting thread must release the write lock while awaiting and re-check the condition in a `while` loop after waking up.

A read-write lock primarily separates read/write access permissions. It should not be used in place of a queue or signaling mechanism when the problem is actually producer-consumer.

## 10. When Should ReadWriteLock Be Used?

| Workload Characteristic | Recommendation |
| --- | --- |
| Many readers, very few writers, sufficiently long read section | Worth considering. |
| Shared cache or configuration, updated in batches | Usually suitable. |
| Many writers or continuous writes | Benefit may be low; consider an exclusive lock or another data structure. |
| Extremely short read section and low contention | A simpler exclusive lock may be better. |
| Need to modify multiple fields as a single unit | Use the write lock for the entire change. |
| Need to upgrade a read lock directly to a write lock | Redesign: release read, acquire write, and re-check. |
| Need to iterate an immutable snapshot | Consider an immutable snapshot or a copy-on-write structure. |

### Comparison with Common Alternatives

| Mechanism | Concurrent Reads | Concurrent Writes | Points to Consider |
| --- | --- | --- | --- |
| `synchronized` | No; entries into the same monitor are serialized. | No; exclusive. | Simple, easy to inspect, suitable for short critical sections. |
| `ReentrantLock` | No; single owner only. | No; single owner only. | Has timeouts, interruptible acquisition, and `Condition`. |
| `ReentrantReadWriteLock` | Multiple readers can hold the read lock concurrently. | Writer is exclusive. | Fits read-heavy workloads; has coordination overhead and upgrade rules. |
| `ConcurrentHashMap` | Concurrent per-key access without whole-map locking managed by the application. | Concurrent per-mapping updates. | Suitable for map-shaped data; does not replace arbitrary multi-key transactions. |

Do not replace a concurrent data structure with a read-write lock if that structure already provides the necessary atomic per-key operations. Choose the mechanism based on business invariants and actual access patterns.

## 11. Common Mistakes

| False Assumption | Reality |
| --- | --- |
| Read lock allows readers to access while a writer holds the lock. | A writer excludes both readers and other writers. |
| Using a read lock for read-modify-write operations is sufficient. | A write lock is required to protect the entire update operation. |
| A write lock can be acquired while still holding a read lock. | Direct upgrading is not supported and can deadlock. |
| A writer cannot acquire the read lock. | A writer can acquire the read lock to downgrade before releasing the write lock. |
| Separating read/write locks always speeds things up. | Write-heavy workloads or overly short read sections can be slower than an exclusive lock. |
| A fair lock guarantees zero starvation system-wide. | It improves lock acquisition order but does not control the scheduler or other resources. |
| Returning a mutable object from a read section remains protected. | The lock is released when the method returns; the caller can modify the object outside the protocol. |
| Having only some methods use the lock is enough. | All access paths to the same state must follow the same protocol. |

## 12. Self-Check Exercises

**Question 1.** Can two readers simultaneously hold the read lock of a `ReentrantReadWriteLock`?

**Answer:** Yes, if no writer is holding the write lock and the lock policy allows those readers to be granted access.

**Question 2.** When a thread holds the write lock, can a new reader acquire the read lock?

**Answer:** No. The write lock excludes all other readers and writers.

**Question 3.** Why can you not upgrade directly from a read lock to a write lock?

**Answer:** The thread still holds the read lock while waiting for the write lock; other readers may also be waiting for write. No one releases read so the writer cannot be granted, leading to deadlock.

**Question 4.** In what order is a valid downgrade performed?

**Answer:** The writer acquires the write lock, updates, acquires the read lock while still holding the write lock, then releases the write lock, and finally releases the read lock.

**Question 5.** Why does a fast read-only cache not necessarily benefit from a read-write lock?

**Answer:** Read/write lock coordination overhead can exceed the benefit of parallel execution if the read section is very short or contention is low. Measure the actual workload.

**Question 6.** Does a read lock make a returned mutable object thread-safe?

**Answer:** No. The lock protects only while the caller holds it; the object needs immutability, a copy, or its own synchronization protocol.

**Question 7.** What does releasing a write lock mean for a reader that subsequently acquires the read lock?

**Answer:** It publishes the updates made in the critical section; subsequent successful lock acquisitions on the same read-write lock can observe those changes.

## Key Takeaways

`ReadWriteLock` separates access into a shared read lock for multiple readers and an exclusive write lock for one writer. It can increase throughput when data is read often, written rarely, and read sections are long enough; write-heavy workloads or very short critical sections may suit an exclusive lock better. `ReentrantReadWriteLock` supports reentrancy and downgrading from write to read, but does not support direct upgrading from read to write. Every access path must use the same lock protocol; do not let mutable objects escape the protected scope. Choose fairness based on latency requirements and measure performance on realistic workloads.

### References

- [Java SE API — `ReadWriteLock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html): contract for separating read lock and write lock, memory synchronization effects.
- [Java SE API — `ReentrantReadWriteLock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): reentrancy, fairness, downgrading, and lock upgrading limitations.
- [Java SE API — `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): acquire/release and memory guarantees of explicit locks.
- [Java SE API — `Condition`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): condition waiting attached to a lock.
