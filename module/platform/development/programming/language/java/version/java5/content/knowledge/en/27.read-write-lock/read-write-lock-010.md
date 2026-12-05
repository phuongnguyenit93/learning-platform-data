# Protecting Shared Data in Read-Heavy Caches

## 1. Context and Goals

Caches typically serve many repeated read operations while being updated only when source data changes, configuration is refreshed, or an entry expires. This is a read-heavy, write-light workload. If every operation uses an exclusive lock, read-only requests also have to wait for one another even though they do not modify data.

`ReadWriteLock` allows multiple readers to access cache state concurrently, while still ensuring writers have exclusive access when updating. With `ReentrantReadWriteLock`, we can protect a non-thread-safe `HashMap` using the read lock for read paths and the write lock for all mutating paths.

A proper design must also guarantee:

- Every read/write path obeys the same locking protocol.
- Read-modify-write operations are not torn apart by other writers.
- Locks are not held while making network calls or slow I/O.
- Mutable objects are not returned outside for callers to modify outside lock scope.
- Clear policies exist for cache misses, refreshes, removals, and stale data.

After this lesson, you will be able to build a read-heavy cache using Java 5 syntax, explain data consistency, and know when to choose another concurrent structure.

## 2. Read-Heavy, Write-Infrequent Model

Suppose a service has a configuration cache:

- Thousands of requests read configuration in a short period.
- A background task updates configuration every few minutes.
- When updating, active readers must observe a consistent state.
- Writers must not alter the map while readers are iterating or reading multiple related fields.

With an exclusive lock, readers are serialized:

~~~text
Exclusive lock:
Reader A -> Reader B -> Reader C -> Writer
~~~

With a read-write lock, multiple readers can run concurrently:

~~~text
Reader A -----\
Reader B ------+---- cùng giữ READ lock
Reader C -----/
                       |
                       v
                Writer chờ reader rời khóa
                       |
                       v
                WRITE lock độc quyền
                       |
                 cập nhật cache
                       |
                     unlock
                       |
                reader tiếp tục
~~~

| Activity | Lock Required | Reason |
| --- | --- | --- |
| Reading an entry | Read lock | Multiple readers can read simultaneously. |
| Checking a key or iterating an internal snapshot | Read lock | Prevents writers from altering structure during reading. |
| Adding or replacing an entry | Write lock | Only one writer updates at a time. |
| Removing an entry or clearing the cache | Write lock | Modifies map structure. |
| Updating multiple keys as a single unit | One write lock spanning the change | Readers do not observe intermediate state. |

`ReadWriteLock` does not classify operations automatically. The developer must acquire the right lock and must not allow any access path to bypass this protocol.

## 3. Designing a Cache with HashMap and ReentrantReadWriteLock

`HashMap` is suitable as the internal storage structure if every access is protected by the same read-write lock. It is not thread-safe on its own; safety comes from the external locking protocol.

The example below keeps the cache API small and does not return references to the internal map:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public class ReadMostlyCache<K, V> {
    private Map<K, V> entries = new HashMap<K, V>();
    private final ReadWriteLock rwLock =
            new ReentrantReadWriteLock();
    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();

    public V get(K key) {
        readLock.lock();
        try {
            return entries.get(key);
        } finally {
            readLock.unlock();
        }
    }

    public void put(K key, V value) {
        if (key == null || value == null) {
            throw new IllegalArgumentException(
                    "key and value must not be null");
        }

        writeLock.lock();
        try {
            entries.put(key, value);
        } finally {
            writeLock.unlock();
        }
    }

    public V remove(K key) {
        writeLock.lock();
        try {
            return entries.remove(key);
        } finally {
            writeLock.unlock();
        }
    }

    public void clear() {
        writeLock.lock();
        try {
            entries.clear();
        } finally {
            writeLock.unlock();
        }
    }

    public int size() {
        readLock.lock();
        try {
            return entries.size();
        } finally {
            readLock.unlock();
        }
    }
}
~~~

`readLock` and `writeLock` are two lock views obtained from the same `ReadWriteLock`. Every method accessing `entries` uses one of those two views:

- `get` and `size` only read, so they acquire the read lock.
- `put`, `remove`, and `clear` modify the map, so they acquire the write lock.

The methods call `unlock()` inside `finally` so locks are always released upon exception or return. The lock object is created once and shared throughout the cache's lifetime; do not create a new `ReentrantReadWriteLock` per call, as threads would not synchronize with one another.

The example chooses the convention of disallowing `null` keys/values. As a result, `get(key) == null` represents a cache miss. If you need to store a "no data" state, use a non-null sentinel or a result type that explicitly represents that state.

## 4. Preserving Invariants Across Multi-Field Updates

An important benefit of the write lock is protecting a multi-step business change. For example, a cache stores configuration as endpoint and timeout pairs; both values must belong to the same version.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public class ServiceConfigCache {
    private final Map<String, String> entries =
            new HashMap<String, String>();
    private final ReadWriteLock rwLock =
            new ReentrantReadWriteLock();

    public void updateServiceConfig(
            String service,
            String endpoint,
            Integer timeoutMillis) {
        if (service == null || endpoint == null || timeoutMillis == null) {
            throw new IllegalArgumentException("configuration is incomplete");
        }

        Lock writeLock = rwLock.writeLock();
        writeLock.lock();
        try {
            entries.put(service + ".endpoint", endpoint);
            entries.put(service + ".timeout", timeoutMillis.toString());
        } finally {
            writeLock.unlock();
        }
    }

    public String describeServiceConfig(String service) {
        Lock readLock = rwLock.readLock();
        readLock.lock();
        try {
            String endpoint = entries.get(service + ".endpoint");
            String timeout = entries.get(service + ".timeout");
            return endpoint + " (timeout=" + timeout + ")";
        } finally {
            readLock.unlock();
        }
    }
}
~~~

If readers also acquire the read lock when reading both fields, they cannot slip between the two write statements and observe half new configuration and half old configuration. The write lock turns the entire update block into a single critical section with respect to readers obeying the same lock.

To read both fields as a single unit, you must also hold the read lock across both lookups:

~~~java
public String describeServiceConfig(String service) {
    readLock.lock();
    try {
        String endpoint = entries.get(service + ".endpoint");
        String timeout = entries.get(service + ".timeout");
        return endpoint + " (timeout=" + timeout + ")";
    } finally {
        readLock.unlock();
    }
}
~~~

If you call two separate `get` methods and each acquires and releases the read lock independently, a writer can update between the two calls. When a consistent view across multiple fields is required, provide a composite read method holding the lock for the whole operation, or store the entire configuration in an immutable object and replace that object as a unit.

## 5. Cache Misses and Loading Data Outside the Lock

On a cache miss, applications often need to load data from a database or external service. You should not hold the read lock or write lock during I/O operations:

- I/O can take hundreds of milliseconds or longer.
- Writers must wait if the read lock remains held.
- Other readers can also be blocked if the write lock is held.
- An external callback could call back into the cache, increasing deadlock risk or causing unpredictable lock hold times.

One approach is to read the cache, load data outside the lock, then acquire the write lock and re-check before installing the value. This is application-level double-checking:

~~~java
public interface ValueLoader<K, V> {
    V load(K key) throws Exception;
}
~~~

~~~java
public V getOrLoad(K key, ValueLoader<K, V> loader) throws Exception {
    if (key == null || loader == null) {
        throw new IllegalArgumentException("key and loader must not be null");
    }

    V value = get(key);
    if (value != null) {
        return value;
    }

    // Không giữ read/write lock trong lúc gọi database hoặc network.
    V loaded = loader.load(key);
    if (loaded == null) {
        throw new IllegalStateException("loader returned null");
    }

    writeLock.lock();
    try {
        // Một luồng khác có thể đã nạp và cài cùng key.
        value = entries.get(key);
        if (value == null) {
            entries.put(key, loaded);
            return loaded;
        }
        return value;
    } finally {
        writeLock.unlock();
    }
}
~~~

Sequence:

1. Acquire the read lock via `get` to check the cache.
2. If it misses, release the lock and call the loader.
3. Once data is available, acquire the write lock.
4. Re-read the key because another thread may have installed a value while the loader ran.
5. Install the loaded data only if the key is still absent; if already present, use the existing value.

### Limitations of This Double-Check Pattern

Two requests experiencing a cache miss together can both call the loader before either installs a result. This approach prevents overwriting a previously installed value, but **does not guarantee only one load per key**.

Therefore:

- The loader should be safe to invoke multiple times without creating unrepeatable side effects.
- If duplicate loading cost is too high, you need a per-key single-flight mechanism, such as a registry of in-flight loading tasks using `FutureTask` or a separate coordination structure.
- If source data can change during loading, you need versioning rules or freshness checks before installing.
- If `remove` or `clear` must prevent an in-flight load from installing stale data, attach a generation/version to the cache and verify generation before publishing the result.
- If the loader fails, the exception propagates to the caller and the cache is left unchanged by that load attempt.

Do not move the loader call inside the write lock merely to eliminate duplicate loads if the loader involves slow I/O. Doing so holds exclusive ownership over the entire cache while waiting on an external service and can stall all other requests.

## 6. Rules for Values: Immutable or Self-Thread-Safe

A read-write lock protects the map structure and accesses occurring inside the lock region. It does not automatically make objects stored inside thread-safe.

Risky example:

~~~java
Map<String, UserProfile> entries;

public UserProfile getProfile(String id) {
    readLock.lock();
    try {
        return entries.get(id); // Trả tham chiếu mutable ra ngoài
    } finally {
        readLock.unlock();
    }
}
~~~

After the method returns, the caller holds a reference to `UserProfile` and can mutate its fields without acquiring the cache's write lock. Another reader can concurrently read those fields.

Safe options:

- Store immutable objects: `final` fields, no setters, and do not expose internal mutable collections.
- On update, create a new object and replace the mapping under the write lock.
- Return an independent copy created under the read lock if the object can be safely copied.
- If values must be mutable, design a separate synchronization protocol for the value itself and clearly document ownership.

For read-heavy caches, immutable values are usually simplest: writers construct a new version outside the lock if possible, then quickly swap the mapping under the write lock; readers just take the reference and use it without worrying about in-place modification.

## 7. Batch Cache Refresh and Replacement

When refreshing multiple related entries together, you can prepare the new data outside the lock and then replace the state within a short write-lock region.

Conceptual example:

~~~java
public void refreshAll() throws Exception {
    // Nạp và xác thực dữ liệu ngoài lock.
    Map<K, V> fresh = loadFreshSnapshot();
    Map<K, V> replacement = new HashMap<K, V>(fresh);

    writeLock.lock();
    try {
        entries = replacement;
    } finally {
        writeLock.unlock();
    }
}
~~~

`loadFreshSnapshot()` is a method on the cache class returning an independent, stable map. Loading and copying data are performed before acquiring the write lock. Inside the lock region, the writer only swaps the map reference; readers cannot observe a half-replaced state. Subsequent readers acquiring the read lock see the complete new map.

After swapping the reference, do not modify either the old map or the new map outside the lock protocol. If input data can change concurrently while copying, the loader must provide a stable snapshot or synchronize copying itself.

Do not expose the internal map outside. If exporting is needed, create a copy under the read lock:

~~~java
public Map<K, V> snapshot() {
    readLock.lock();
    try {
        return new HashMap<K, V>(entries);
    } finally {
        readLock.unlock();
    }
}
~~~

The copy above is only a shallow copy. If values are mutable, callers still share references to the old values; use immutable values or deep-copy per data contract.

## 8. Memory Visibility and Cache Entry Publication

Successful lock operations provide memory synchronization guarantees. When a writer updates an entry under the write lock and calls `unlock`, subsequent successful read lock or write lock acquisitions on the same read-write lock can observe the published changes.

For the cache:

1. The writer creates and initializes the value.
2. The writer acquires the write lock and inserts the value into the map.
3. The writer releases the write lock.
4. A reader successfully acquires the read lock and reads the mapping.

The reader sees initialization writes performed before the writer published the entry via the lock. This guarantee depends on all threads using the same lock object.

If any code path reads `entries` without acquiring the read lock, or writes without acquiring the write lock, that path is not automatically protected by this protocol's memory visibility. Even one lock-bypassing operation can break the structural safety of `HashMap`.

## 9. Fairness, Starvation, and Lock Hold Time

`ReentrantReadWriteLock` uses non-fair mode by default. Fairness can be requested:

~~~java
private final ReadWriteLock rwLock =
        new ReentrantReadWriteLock(true);
~~~

| Mode | Characteristics |
| --- | --- |
| Non-fair | Usually higher throughput; new threads may be granted the lock ahead of some waiting threads. |
| Fair | Favors roughly waiting order, reducing the risk of a writer or reader suffering prolonged delays; may reduce throughput. |

With a read-heavy cache, a writer thread can wait long if readers arrive continuously and the lock is non-fair. Fairness helps reduce starvation risk, though it does not guarantee absolute execution order because the OS scheduler still plays a role.

Beyond fairness, keep lock regions short:

- Do not call databases, HTTP, or file I/O while holding a lock.
- Do not run caller-supplied callbacks inside a lock.
- Do not serialize large payloads under the write lock.
- Only copy or swap mappings inside the lock; prepare new data outside whenever possible.
- Use a consistent lock acquisition order if the cache must coordinate multiple locks.

## 10. ReadWriteLock or ConcurrentHashMap?

Not every concurrent cache needs a read-write lock. If the cache only needs independent per-key operations, `ConcurrentHashMap` is usually simpler:

| Need | Suitable Choice |
| --- | --- |
| Independent per-key mapping reads/writes, no multi-key snapshot needed | `ConcurrentHashMap`. |
| Many readers and need to protect invariants across multiple keys or fields | `ReadWriteLock` around the map structure. |
| Read-heavy, updating an entire configuration as one version | Read-write lock or an immutable snapshot swapped as a unit. |
| Very small cache, low contention, short critical sections | `synchronized` or `ReentrantLock` may be simpler. |
| Need cache miss to load only once per key | Add single-flight/loading coordination; a read-write lock alone is not enough. |

`ConcurrentHashMap` provides atomic per-mapping operations such as `putIfAbsent` and `compute` methods in Java 8+. However, individual operations do not form multi-key transactions. If invariants require multiple mappings to change together, a shared write lock or immutable snapshot may be easier to reason about.

## 11. Common Mistakes

| False Assumption | Reality |
| --- | --- |
| Only write methods need to lock. | Readers must also acquire the read lock to coordinate with writers. |
| Any read-modify-write operation can use a read lock. | A write lock is needed for the entire update sequence. |
| On cache miss, hold the write lock while loading from database. | Slow I/O blocks other readers and writers; load outside the lock and re-check. |
| Double-checking guarantees the loader runs only once. | Multiple missing requests can load concurrently; separate single-flight is needed if once-only is required. |
| Read locks make mutable values thread-safe. | The lock protects the map during the hold; returned objects need immutability or separate synchronization. |
| Two separate `get` calls always read the same cache version. | A writer can update between the two calls; hold the read lock for composite reads or use snapshots. |
| Fairness is always faster. | Fairness reduces starvation risk but can decrease throughput. |
| `ReadWriteLock` is always better than `ConcurrentHashMap`. | Choose based on multi-key invariants, read/write ratio, and measured workload. |

## 12. Self-Check Exercises

**Question 1.** Why can `get` in a `HashMap`-backed cache acquire the read lock?

**Answer:** Multiple readers can read concurrently; the read lock prevents writers from modifying the map structure during reads.

**Question 2.** Why must `put`, `remove`, and `clear` acquire the write lock?

**Answer:** They modify the structure or mappings; the write lock excludes other readers and writers inside the update region.

**Question 3.** When updating two related keys, why must a single write lock be held across both updates?

**Answer:** Readers acquiring the read lock will be unable to observe an intermediate state between the two write operations.

**Question 4.** Why should you not call a database loader while holding the write lock?

**Answer:** Slow I/O prolongs exclusive ownership and blocks all other readers/writers. Load outside the lock, then acquire the write lock and re-check.

**Question 5.** What does double-checking after loading outside the lock solve, and what does it not solve?

**Answer:** It prevents overwriting a value another thread already installed earlier; it does not prevent multiple threads from calling the loader concurrently.

**Question 6.** Does the read lock protect mutable fields of an object already returned to the caller?

**Answer:** No. After the method returns, the caller can modify the object outside the lock. Use immutable values, copies, or a separate synchronization protocol.

**Question 7.** When should `ConcurrentHashMap` be chosen over a read-write lock?

**Answer:** When operations are primarily independent per key and there is no need to protect invariants across multiple mappings as a single unit.

## Key Takeaways

For read-heavy caches, `ReadWriteLock` allows multiple readers to access a `HashMap` concurrently while writers update exclusively. Every read path must acquire the read lock; every mutation must acquire the write lock on the same object. Hold the write lock across multi-key operations to preserve invariants, and do not hold locks when calling slow I/O or callbacks. On cache miss, you can load outside the lock and then acquire the write lock and re-check; this prevents overwrites but does not prevent duplicate loader runs. Prefer immutable or self-thread-safe values, never let the internal map escape, and consider `ConcurrentHashMap` if only independent per-key operations are needed.

### References

- [Java SE API — `ReadWriteLock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html): contract for separating read locks and write locks.
- [Java SE API — `ReentrantReadWriteLock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): reentrancy, fairness, and memory synchronization.
- [Java SE API — `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): acquire/release rules and memory synchronization effects.
- [Java SE API — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent map and atomic per-key operations.
