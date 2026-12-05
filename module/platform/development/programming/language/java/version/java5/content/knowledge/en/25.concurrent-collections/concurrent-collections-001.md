# ConcurrentMap and Atomic Update Operations

## 1. Why Is ConcurrentMap Needed?

When multiple threads read and update a map concurrently, a regular HashMap does not provide thread-safety guarantees. Simply wrapping each statement with synchronized also easily lets multi-step operation sequences slip through, such as checking that a key does not exist yet before adding a value.

ConcurrentMap<K, V> is an interface in java.util.concurrent that extends Map and defines conditional update operations atomically. Concurrent implementations such as ConcurrentHashMap allow multiple threads to read and update the same map structure without needing to lock the entire map on the caller side.

ConcurrentMap has existed since Java 5. The compute, computeIfAbsent, computeIfPresent, and merge methods were added to the Map ecosystem in Java 8 and remain common ways to express these operations in modern Java. This lesson focuses on the APIs still used today, especially ConcurrentHashMap.

After this lesson, you can:

- Distinguish ConcurrentMap from HashMap and maps wrapped with Collections.synchronizedMap.
- Use putIfAbsent, remove(key, value), and replace for conditional updates.
- Use computeIfAbsent, compute, computeIfPresent, and merge for read-modify-write operations on a single key.
- Understand the difference between the ConcurrentMap interface contract and the specific guarantees of ConcurrentHashMap.
- Identify per-mapping atomicity limits, the null policy, and risks when a remapping function has side effects.
- Build thread-safe caches, counters, and frequency summary tables.

## 2. ConcurrentMap and ConcurrentHashMap

ConcurrentMap is the contract, while ConcurrentHashMap is the common implementation:

```java
ConcurrentMap<String, Integer> scores =
        new ConcurrentHashMap<>();
```

| Type | Characteristics |
| --- | --- |
| HashMap | Not safe when multiple threads update concurrently without external synchronization |
| Collections.synchronizedMap(...) | Wraps a map with synchronization; single operations are synchronized, but operation sequences and iteration must follow the wrapper's locking rules |
| ConcurrentHashMap | Concurrent map that allows access and updates from multiple threads; provides atomic operations such as putIfAbsent, compute, and merge |
| ConcurrentSkipListMap | Concurrent map with key ordering, supporting NavigableMap and range queries |

### 2.1. When to Choose ConcurrentHashMap?

Choose ConcurrentHashMap when you need a map that does not require key ordering, has multiple reading/writing threads, and wants per-key atomic update operations. This is usually the default choice for in-memory caches, registries, state tables, and per-key counters.

If you need to traverse keys in order or query subMap, headMap, or tailMap, consider ConcurrentSkipListMap. This map maintains key ordering but has different performance characteristics; do not choose it just because it also implements ConcurrentMap.

### 2.2. Do Not Use HashMap and Manually Check containsKey

The following code has a race condition:

```java
if (!map.containsKey(key)) {
    map.put(key, value);
}
```

Two threads can both check and both see that the key does not exist yet, and then both write. If the goal is to add only when the key is not present, use:

```java
map.putIfAbsent(key, value);
```

This is an atomic operation according to the ConcurrentMap contract.

## 3. Basic Atomic Update Operations

ConcurrentMap provides methods that combine a condition and an update in a single operation:

| Method | Behavior |
| --- | --- |
| putIfAbsent(key, value) | Adds only if the key is not yet mapped to a value |
| remove(key, value) | Removes only if the key is currently mapped to a value equal to value |
| replace(key, oldValue, newValue) | Replaces only if the current value equals oldValue |
| replace(key, value) | Replaces the value if the key currently exists; returns the previous value or null if absent |

### 3.1. putIfAbsent

```java
ConcurrentMap<String, String> cache = new ConcurrentHashMap<>();

String previous = cache.putIfAbsent("user-10", "profile-A");
```

- If the key is not yet present, the map adds "profile-A" and returns null.
- If the key is already present, the map keeps the old value and returns the currently mapped value.

Multiple threads can call putIfAbsent on the same key; only one insertion succeeds. The remaining threads receive the value that was already placed earlier.

A pattern used to initialize an object:

```java
ConcurrentMap<String, Service> services = new ConcurrentHashMap<>();

Service candidate = new Service();
Service existing = services.putIfAbsent("billing", candidate);
Service selected = existing == null ? candidate : existing;
```

This pattern ensures the map keeps only one value for the key billing, but each thread may still create its own candidate before calling putIfAbsent. If object creation is expensive or has side effects, consider computeIfAbsent with a short, suitable mapping function.

### 3.2. remove(key, value)

```java
boolean removed = cache.remove("user-10", "profile-A");
```

The map removes the mapping only if, at the time of the operation, the key is associated with a value equal to "profile-A". If another thread has already replaced the value, the operation returns false and does not remove the new value.

This is useful when a thread wants to remove the exact version it observed, avoiding accidentally deleting a value just updated by another thread.

### 3.3. Conditional replace

```java
boolean updated = cache.replace(
        "user-10",
        "profile-A",
        "profile-B");
```

Only when the current value equals "profile-A" does the map replace it with "profile-B". The comparison and replacement are atomic, so there is no gap between checking the old value and updating the new value.

These operations can be used to build a retry update loop:

```java
ConcurrentMap<String, Integer> counters = new ConcurrentHashMap<>();

void incrementWithReplace(String key) {
    while (true) {
        Integer current = counters.get(key);
        if (current == null) {
            if (counters.putIfAbsent(key, 1) == null) {
                return;
            }
        } else if (counters.replace(key, current, current + 1)) {
            return;
        }
        // Giá trị đã thay đổi; đọc lại và thử tiếp.
    }
}
```

This is an optimistic update loop: read the value, compute the new value, and write only if the old value still remains. If there are many competing updates, the loop may have to retry many times. With ConcurrentHashMap, compute usually expresses a single-key update operation more concisely.

## 4. computeIfAbsent: Creating a Value When the Key Is Absent

computeIfAbsent is suitable when you need to create a value associated with a key if it does not currently exist:

```java
ConcurrentMap<String, UserProfile> profiles =
        new ConcurrentHashMap<>();

UserProfile profile = profiles.computeIfAbsent(
        "user-10",
        id -> new UserProfile(id));
```

If the key already has a value, the method returns the current value. If it does not exist yet, it calls the mapping function and adds the result if the result is non-null.

### 4.1. Specific Guarantees of ConcurrentHashMap

With ConcurrentHashMap, the entire computeIfAbsent invocation is performed atomically for the associated key; the mapping function is applied at most once for the key during a method invocation. Competing updates may have to wait during the computation, so the function needs to be short and simple.

You should not perform HTTP requests, database queries, wait on other locks, or run a long-running task inside the mapping function. Those operations can cause related updates to be blocked for a long time.

### 4.2. Distinguishing the ConcurrentMap Interface and ConcurrentHashMap

This is an important detail when writing code against the interface:

- The putIfAbsent, remove(key, value), and replace operations are atomic operations defined in the ConcurrentMap contract.
- Some default methods such as computeIfAbsent, compute, computeIfPresent, and merge have default implementations based on multiple read/update steps. The interface does not by itself guarantee that every implementation executes them as a single atomic operation.
- Specific implementations may override them to provide stronger guarantees. ConcurrentHashMap overrides these methods, and its API documentation explicitly states their atomic semantics.

If code depends on the mapping function being executed only once when multiple threads contend, rely on the contract of the concrete implementation such as ConcurrentHashMap, rather than inferring that solely from the ConcurrentMap reference type.

### 4.3. Mapping Function Returning null

With ConcurrentHashMap, if the mapping function returns null, no mapping is created:

```java
ConcurrentMap<String, String> cache = new ConcurrentHashMap<>();

String value = cache.computeIfAbsent(
        "optional",
        key -> null);

System.out.println(value); // null
System.out.println(cache.containsKey("optional")); // false
```

This makes it possible to represent "could not produce a value" without storing a null mapping. However, ConcurrentHashMap does not allow null keys or values; do not use null as an actual cached value.

## 5. computeIfPresent and compute

### 5.1. computeIfPresent

computeIfPresent invokes the remapping function only if the key currently has a non-null value:

```java
ConcurrentMap<String, Integer> stock = new ConcurrentHashMap<>();
stock.put("book-1", 10);

stock.computeIfPresent("book-1", (key, oldValue) -> oldValue - 1);
```

The result is a remaining quantity of 9. If the function returns null, the current mapping is removed:

```java
stock.computeIfPresent("book-1", (key, oldValue) ->
        oldValue <= 1 ? null : oldValue - 1);
```

This example removes the key when the quantity is 1 and is decremented to 0.

### 5.2. compute

compute takes both the key and the current value (which may not exist) and computes a new mapping:

```java
ConcurrentMap<String, Integer> balances = new ConcurrentHashMap<>();

balances.compute("account-A", (account, current) ->
        current == null ? 100 : current + 25);
```

In ConcurrentHashMap, computing and updating the mapping for the key is performed atomically. If the function returns null, the mapping is removed or not created. If the function throws an exception, the update is not applied and the exception is propagated to the caller.

compute is suitable when logic depends on both the absent-key case and the present-key case. If you only want to create when absent, computeIfAbsent expresses the intent more clearly.

### 5.3. Updating a Per-Key Counter

```java
ConcurrentMap<String, Integer> counts = new ConcurrentHashMap<>();

void record(String eventType) {
    counts.compute(eventType, (key, oldCount) ->
            oldCount == null ? 1 : oldCount + 1);
}
```

Each compute call updates one mapping atomically. Multiple threads recording the same eventType will not lose updates like a separate get-then-put pattern.

## 6. merge: Combining a New Value with the Current Value

merge is useful for aggregations:

```java
ConcurrentMap<String, Integer> counts = new ConcurrentHashMap<>();

counts.merge("login", 1, Integer::sum);
counts.merge("login", 1, Integer::sum);
counts.merge("purchase", 1, Integer::sum);

System.out.println(counts); // login=2, purchase=1 (thứ tự hiển thị không cố định)
```

Semantics:

1. If the key does not yet have a value, the map associates the key with the passed-in value.
2. If the key already exists, the remapping function combines the old value with the new value.
3. If the remapping function returns null, the mapping is removed.

With ConcurrentHashMap, merge is an atomic operation for the associated mapping. The passed-in value must not be null.

### 6.1. Choosing compute or merge?

| Need | Suitable API |
| --- | --- |
| Create a value if the key does not exist yet | computeIfAbsent |
| Update when the key definitely exists | computeIfPresent |
| Recompute based on the key and current value, even when absent | compute |
| Combine a new value with the current value | merge |
| Add only if absent, without needing a computation function | putIfAbsent |

merge is especially clear for sums, counts, and associative combinations. For multi-branch business logic, compute is often easier to read.

## 7. Practical Pattern: Frequency Table with LongAdder

If multiple threads update per-key counts, using ConcurrentHashMap<K, LongAdder> is a useful pattern:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.LongAdder;

public final class FrequencyTable {
    private final ConcurrentMap<String, LongAdder> frequencies =
            new ConcurrentHashMap<>();

    public void record(String event) {
        frequencies
                .computeIfAbsent(event, ignored -> new LongAdder())
                .increment();
    }

    public long countOf(String event) {
        LongAdder counter = frequencies.get(event);
        return counter == null ? 0L : counter.sum();
    }
}
```

computeIfAbsent ensures the map creates and publishes one LongAdder for the mapping according to ConcurrentHashMap semantics. LongAdder itself supports concurrent updates with lower contention in some multi-threaded workloads.

Note: the operation of getting or creating the LongAdder in the map is atomic, whereas increment() is a separate operation on the LongAdder object. Because LongAdder is designed to be thread-safe, the pattern above is safe. If you replace LongAdder with ArrayList or a non-thread-safe mutable object, having a safe map does not make operations on the inner object automatically safe.

sum() may reflect the sum at the time of reading while concurrent updates are still occurring; it is not an atomic snapshot of all increments. If you need to issue unique sequence numbers or a linearized value for each update, consider AtomicLong.

## 8. Cache Pattern: computeIfAbsent and Value Creation Cost

An in-memory cache can use computeIfAbsent:

```java
ConcurrentMap<String, Configuration> cache =
        new ConcurrentHashMap<>();

Configuration configuration = cache.computeIfAbsent(
        tenantId,
        id -> loadConfigurationFromLocalSource(id));
```

This pattern fits when value creation is short, has no side effects, and does not wait on slow resources.

### 8.1. Avoiding Slow I/O in the Mapping Function

If loadConfiguration calls HTTP or a database, keeping the function running inside computeIfAbsent can cause competing updates to be blocked for a long time. With ConcurrentHashMap, related update operations may have to wait for the computation to finish.

One option is to load externally and then use putIfAbsent:

```java
Configuration existing = cache.get(tenantId);
if (existing != null) {
    return existing;
}

Configuration loaded = loadConfigurationFromRemoteSource(tenantId);
Configuration winner = cache.putIfAbsent(tenantId, loaded);
return winner == null ? loaded : winner;
```

This pattern does not prevent two threads from loading the data simultaneously on a cache miss; one winning value is stored in the map, and the other value is discarded. If you need only a single load per key and the loading operation is asynchronous/slow, you can store a CompletableFuture<Configuration> as the value so callers wait on one computation together; in that case you need to design exception handling, timeouts, and removal of failed futures.

### 8.2. Do Not Use null to Cache Not-Found Results

ConcurrentHashMap does not store null. If you need to cache a "not found" result, represent it explicitly with a sentinel or a wrapper type such as Optional:

```java
ConcurrentMap<String, Optional<User>> users = new ConcurrentHashMap<>();

Optional<User> result = users.computeIfAbsent(
        userId,
        id -> Optional.ofNullable(findUser(id)));
```

Only use this approach if the cache has an appropriate expiration/invalidation policy; an indefinitely cached absent result may prevent new data from being seen.

## 9. Remapping Function: Short, Simple, and Without Recursive Map Updates

Functions passed to compute* and merge need to be designed carefully:

- Keep the function short and low-cost in time.
- Avoid remote service calls, I/O, or waiting on external locks.
- Avoid modifying other mappings in the same map being computed.
- Avoid external side effects such as sending emails, writing to a database, or publishing events.
- Let the function focus on computing the new value; perform side effects after the map operation completes.

With ConcurrentHashMap, the mapping function of compute methods is executed inside the atomic operation for the associated mapping. A long-running function can block competing updates. Attempting to recursively update mappings of the same map during computation can lead to IllegalStateException or invalid behavior according to API limits.

With a general ConcurrentMap reference type, the default implementation of some compute*/merge methods may retry and invoke the function multiple times when competing updates occur. Therefore, a pure function (without side effects) is a safer design and easier to port across implementations.

Bad example:

```java
map.computeIfAbsent(key, k -> {
    sendEmail(k);                 // side effect
    return loadFromDatabase(k);   // I/O chậm
});
```

Good example:

```java
Value value = map.computeIfAbsent(key, this::createSmallLocalValue);
sendNotificationAfterward(value);
```

sendNotificationAfterward still needs an idempotency policy if multiple threads or multiple requests can emit notifications for the same business action.

## 10. Null Policy and Interpreting Results

ConcurrentHashMap does not allow null keys or values. Therefore:

- get(key) == null means there is no mapping for the key.
- putIfAbsent returns null when the operation added the value.
- computeIfAbsent does not create a mapping if the function returns null.
- compute or merge returning null from the remapping function can cause the mapping to be removed.

Do not generalize this null policy to all ConcurrentMap implementations; read the contract of the implementation being used. An interface should not be assumed to have the same null policy as ConcurrentHashMap.

If the application needs to distinguish between "key absent", "key with empty result", and "key with data", represent the states using explicit types such as Optional, an enum, or a result object instead of trying to store null.

## 11. Single-Key Atomicity Is Not a Multi-Key Transaction

The putIfAbsent, replace, compute, and merge methods protect the operation on the associated mapping. They do not create a transaction across multiple keys or multiple different data structures.

Example:

```java
balances.compute("A", (key, value) -> value - 100);
balances.compute("B", (key, value) -> value + 100);
```

The two compute calls are two separate operations. Another thread can observe the state after account A has been debited but before account B has been credited. If business logic requires atomic transfer between two accounts, ConcurrentMap alone is not enough.

Options:

- Use a shared lock enclosing the entire multi-key change, and every related access path must follow the same lock.
- Group the state that needs to change into an immutable object and replace it atomically via AtomicReference.
- If the data resides in a database, use a database transaction.

Do not use synchronized(map) arbitrarily if other threads update the map via operations that do not acquire the same monitor; an external lock only protects code paths that follow the same locking protocol.

## 12. Iteration and Observing the Map During Concurrent Updates

ConcurrentHashMap iterators are weakly consistent:

- They do not throw ConcurrentModificationException merely because another thread updates the map during traversal.
- They may reflect some of the updates that occur after the iterator is created.
- They are not an immutable snapshot of the entire map at a single point in time.

Example:

```java
for (Map.Entry<String, Integer> entry : map.entrySet()) {
    process(entry.getKey(), entry.getValue());
}
```

The loop is safe during concurrent updates, but the set of observed elements may reflect a changing state. If a consistent snapshot is needed, create a snapshot using an appropriate synchronization mechanism or use a data source that supports snapshots/transactions.

Operations such as size() and isEmpty() are useful for observation and approximate checks during updates, but should not be used as the basis for a concurrent decision sequence like "if size is less than N then add". Use an appropriate atomic operation or a separate semaphore/limiting mechanism.

## 13. Memory Consistency When Exchanging via ConcurrentMap

Operations on concurrent collections have memory guarantees. Actions of one thread prior to placing an object into a ConcurrentMap as a key or value happen-before actions of another thread subsequent to accessing or removing that object from the map. This is the happens-before relationship specified for concurrent collections.

Example:

```java
final class Config {
    final String endpoint;
    final int timeoutMillis;

    Config(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

ConcurrentMap<String, Config> configs = new ConcurrentHashMap<>();

// Producer
Config config = new Config("https://service.example", 1_000);
configs.put("catalog", config);

// Consumer
Config received = configs.get("catalog");
if (received != null) {
    use(received.endpoint, received.timeoutMillis);
}
```

Placing the object into the map publishes the state initialized prior to the put operation to the thread retrieving the object via get. Using final fields and immutable objects makes publication easier to reason about.

If the object is modified after being placed in the map, subsequent modifications require a separate synchronization mechanism. ConcurrentMap protects the key-value mapping; it does not make every mutable field of the value thread-safe.

## 14. ConcurrentHashMap and Resource-Limiting Operations

A common question: can ConcurrentHashMap.size() be used to limit the maximum number of entries?

You should not use this pattern:

```java
if (map.size() < limit) {
    map.put(key, value);
}
```

Multiple threads can read the same size and then all add entries, exceeding the limit. If you need to limit the number of allocated resources, use a semaphore or a capacity management mechanism with explicit synchronization:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.Semaphore;
import java.util.Objects;

final class SessionRegistry {
    private final Semaphore permits = new Semaphore(100);
    private final ConcurrentMap<String, Session> sessions =
            new ConcurrentHashMap<>();

    boolean register(String key, Session session) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(session);
        if (!permits.tryAcquire()) {
            return false;
        }

        boolean added = false;
        try {
            added = sessions.putIfAbsent(key, session) == null;
            return added;
        } finally {
            if (!added) {
                permits.release();
            }
        }
    }

    void unregister(String key, Session expected) {
        if (sessions.remove(key, expected)) {
            permits.release();
        }
    }
}
```

The example illustrates coordinating a semaphore with a map: only the thread that successfully adds the mapping keeps the permit; when the exact mapping is removed, the permit is released. The code assumes the Session type already exists in the application. In a real application, it is necessary to clearly define who owns the session lifecycle and ensure each permit is released exactly once.

## 15. ConcurrentMap and Related Tools

| Tool | Use when | Key points to remember |
| --- | --- | --- |
| ConcurrentHashMap | Concurrent map without key ordering needed | Has per-mapping atomic operations, disallows null |
| ConcurrentSkipListMap | Ordered concurrent map and range queries are needed | Has ordering maintenance overhead, NavigableMap API |
| AtomicReference | A single state reference needs CAS/atomic replacement | Does not replace a map when multiple independent keys are needed |
| LongAdder | Statistical counter under heavy updates | Suitable for aggregation, not sequence IDs |
| Semaphore | Limiting the number of concurrent resources/operations | Limiting capacity does not mean managing mappings |
| Collections.synchronizedMap | Simple synchronized wrapper around a map is needed | Operation sequences and iteration require locking the wrapper properly |

Choose the structure that expresses the right invariant. If you need a concurrent multi-key map, use ConcurrentMap; if you need to update a hot counter, you can place a LongAdder as the value; if you need to limit the number of sessions, use a Semaphore combined with a map.

## 16. Self-Check Exercises

### Exercise 1: Check Then Add

Why is the following code unsafe when multiple threads use the map concurrently?

```java
if (!map.containsKey(key)) {
    map.put(key, value);
}
```

**Answer:** Checking and adding are two separate operations. Two threads can both see that the key does not exist yet and then both write. Use putIfAbsent if you only want to add when absent.

### Exercise 2: Update Based on Old Value

A thread wants to change the state from NEW to READY only if the current value is still NEW. Which API should be used?

**Answer:** replace(key, "NEW", "READY"). The check and replacement are performed atomically.

### Exercise 3: Creating Cache on Miss

Multiple threads call computeIfAbsent on a ConcurrentHashMap for the same key. At most how many times is the mapping function called in a competing invocation according to the ConcurrentHashMap contract?

**Answer:** At most once for the key in an atomic method invocation on ConcurrentHashMap. The function should be short, simple, and not recursively update mappings of the same map.

### Exercise 4: Interface or Implementation?

Can we assume every ConcurrentMap implementation guarantees that the computeIfAbsent mapping function runs only once under contention?

**Answer:** No. Default methods on the interface may consist of multiple steps and do not automatically carry the same atomicity guarantee as ConcurrentHashMap. You must read the specific implementation's contract.

### Exercise 5: Frequency Counting

Multiple threads need to count events by type. Name a suitable structure when there are many competing updates.

**Answer:** ConcurrentHashMap<String, LongAdder> combined with computeIfAbsent(key, k -> new LongAdder()).increment(). The map manages mappings concurrently and LongAdder manages concurrent addition.

### Exercise 6: Transferring Money Between Two Keys

Do two compute calls on two accounts form an atomic transaction?

**Answer:** No. Each compute call is a separate per-mapping operation. If a multi-key invariant is required, you must use a shared lock, immutable state replaced atomically, or a database transaction.

### Exercise 7: Mutable Value

A ConcurrentHashMap<String, ArrayList<String>> is safely updated with computeIfAbsent, and then multiple threads concurrently call add() on the returned list. Is this safe?

**Answer:** Not automatically safe. computeIfAbsent protects creating the mapping, not turning ArrayList into a thread-safe collection. Use a suitable concurrent value, immutable replacement, or separate synchronization for the list.

### Exercise 8: Cache Miss Over I/O

Should slow HTTP calls be made inside the mapping function of computeIfAbsent?

**Answer:** Usually no. With ConcurrentHashMap, atomic computation can cause competing updates to wait for a long time. You can load externally and then call putIfAbsent (accepting duplicate loads) or store a CompletableFuture to share a single load and handle timeouts/exceptions explicitly.

## 17. Reference Materials

- [Java SE 25 API — ConcurrentMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentMap.html): conditional update operation contract and default methods.
- [Java SE 25 API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomicity guarantees of compute*, merge, null policy, and iteration.
- [Java SE 25 API — ConcurrentSkipListMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html): ordered concurrent map.
- [Java SE 25 API — LongAdder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): accumulating counter for concurrent updates.
- [Java SE 25 API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): atomic reference updates.
- [Java SE 25 API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): limiting the number of concurrent operations.

**Remember:** ConcurrentMap provides conditional update operations; ConcurrentHashMap adds atomicity guarantees for compute* and merge. Use atomic operations instead of get/containsKey-then-put sequences, keep remapping functions short and free of side effects, and remember that single-key atomicity does not create a transaction for multiple keys or for mutable objects inside values.
