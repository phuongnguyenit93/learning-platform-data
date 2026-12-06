# Single Atomic Operations vs. Compound Check-Then-Act Sequences

A concurrent collection allows multiple threads to access and update a shared data structure under a thread-safe contract. However, the fact that a collection is safe when calling individual methods **does not mean a sequence of multiple calls also becomes an atomic operation**.

For example, `ConcurrentHashMap` safely handles each individual call to `containsKey()` and `put()`. But the snippet `if (!map.containsKey(key)) map.put(key, value)` still has a time gap between the two calls; two threads can both observe that the key does not exist yet and then both execute the rest. This is a check-then-act bug.

To avoid the bug, choose an API that provides atomic conditional operations such as `putIfAbsent`, `remove(key, value)`, `replace(key, oldValue, newValue)`, or per-key computations such as `computeIfAbsent` on `ConcurrentHashMap`. If an invariant spans multiple keys or multiple data structures, a coordination mechanism covering the entire sequence is required.

## 1. Per-Method Thread Safety Differs from Whole-Sequence Atomicity

An atomic operation can be observed by other threads as a complete transition according to the API contract. No thread observes an intermediate state of that operation itself.

Suppose two threads both need to create a mapping for the key `customer-42`:

```java
ConcurrentMap<String, String> map =
        new ConcurrentHashMap<String, String>();

if (!map.containsKey("customer-42")) {
    map.put("customer-42", "ACTIVE");
}
```

Each call to `containsKey()` and `put()` is safe when executed concurrently. However, the entire `if` block is not executed as an atomic unit:

```text
Thread A                         Thread B
--------                         --------
containsKey("customer-42")
  -> false
                                 containsKey("customer-42")
                                   -> false
put("customer-42", "ACTIVE")
                                 put("customer-42", "ACTIVE")

Hai thread đều đi qua nhánh "chưa tồn tại".
```

In this simple example, calling `put` twice with the same value may not reveal obvious consequences. However, if the `if` branch allocates a resource, increments a counter, writes an audit log, or sends a notification, the side effect can occur twice. If the two threads write different values, the final result also depends on which update wins.

**Rule:** the check and the action depending on the check result must be executed within the same atomic operation or under a shared synchronization mechanism.

## 2. Using putIfAbsent for Creating a Mapping if Absent

`ConcurrentMap.putIfAbsent(key, value)` performs the check and inserts the mapping as an atomic operation:

- If the key does not have a mapping yet, insert the new value and return `null`.
- If the key already has a mapping, keep the existing mapping and return the value currently mapped.

Example:

```java
ConcurrentMap<String, String> statuses =
        new ConcurrentHashMap<String, String>();

String previous = statuses.putIfAbsent("customer-42", "INITIALIZING");

if (previous == null) {
    // Thread này đã chèn mapping thành công.
    initializeCustomer("customer-42");
    statuses.replace("customer-42", "INITIALIZING", "ACTIVE");
} else {
    // Mapping đã tồn tại; không giả định nó đã READY/ACTIVE.
    useExistingStatus(previous);
}
```

Only one thread can receive `null` from the `putIfAbsent` operation for the absent mapping at that moment of contention. Other threads receive the existing value.

### 2.1. putIfAbsent Does Not Make External Side Effects Atomic

In the example above, `putIfAbsent` is only atomic with respect to the mapping in the map. If `initializeCustomer()` needs to create multiple database records, send messages, and update a cache, those side effects are not automatically inside an atomic transaction with the map operation.

If initialization fails after the mapping has been inserted, the map may retain an incomplete state. Clearly define intermediate states and how to retry/rollback:

- Use states such as `INITIALIZING`, `READY`, `FAILED` if callers need to observe progress.
- Persist durable state in a transaction/database if the invariant must survive restarts.
- Use an object representing the initialization progress if multiple callers need to wait together for a single result.
- Do not treat an in-memory map as a transaction mechanism across multiple external systems.

### 2.2. Creating the Value Before putIfAbsent May Do Redundant Work

`putIfAbsent` receives an already-created value. Therefore, multiple threads may run the constructor or computation before the call, even though only one value is ultimately stored:

```java
Resource candidate = createResource();
Resource existing = resources.putIfAbsent(key, candidate);

if (existing != null) {
    candidate.close(); // Candidate thua cuộc không được lưu.
}
```

If creating the resource has cost or side effects, you must close the losing candidate and consider a lazy initialization API. Do not assume `putIfAbsent` causes only one thread to evaluate the value-creation expression.

## 3. Conditional replace and remove

`ConcurrentMap` provides atomic conditional operations to update or remove a mapping only when the current value matches the expectation.

### 3.1. replace(key, oldValue, newValue)

This operation replaces the mapping only if the key currently maps to `oldValue`:

```java
ConcurrentMap<String, String> states =
        new ConcurrentHashMap<String, String>();

states.put("job-17", "READY");

boolean changed = states.replace(
        "job-17", "READY", "RUNNING");

if (changed) {
    // Chuyển trạng thái READY -> RUNNING thành công.
} else {
    // Trạng thái đã thay đổi hoặc key không tồn tại.
}
```

This is how to perform a conditional state transition without splitting into `get()` followed by `put()`. If multiple workers compete to claim a job in the `READY` state, only one worker succeeds in replacing it with `RUNNING`.

### 3.2. remove(key, value)

A mapping can be removed only if the current value is still equal to the expected value:

```java
boolean removed = states.remove("job-17", "COMPLETED");
```

This is useful when a thread cleans up an old state but must not remove a newer mapping just updated by another thread.

### 3.3. replace(key, value) Does Not Check the Old State

The `replace(key, value)` overload replaces the value if the key currently exists. It does not check that the current value is still equal to the value the caller read earlier:

```java
String current = states.get("job-17");
if (current != null) {
    states.replace("job-17", "RUNNING");
}
```

If you need to guarantee a transition from a specific state, use the three-parameter overload `replace(key, oldValue, newValue)`. Choose the API according to the business condition that needs protection.

## 4. computeIfAbsent for Per-Key Lazy Initialization

Since Java 8, `ConcurrentHashMap` provides `computeIfAbsent(key, mappingFunction)`. With this implementation, the mapping computation is performed atomically for the key according to the API contract; competing threads do not independently create mappings successfully for the same absence of that key.

Example:

```java
ConcurrentHashMap<String, Config> configs =
        new ConcurrentHashMap<String, Config>();

Config config = configs.computeIfAbsent(
        "region-1",
        key -> loadConfig(key)
);
```

If the key is not present yet, the mapping function creates the value and puts the mapping into the map. If the key is already present, the current value is returned without running the mapping function for that key.

`computeIfAbsent` is useful when creating cache entries per key, initializing auxiliary structures per customer/partition, or creating state-management objects by identifier.

### 4.1. The Mapping Function Should Be Short and Simple

In `ConcurrentHashMap`, the computation for a key is executed atomically and may cause some competing updates to wait. Therefore, the mapping function should:

- Finish quickly, without waiting on I/O or network.
- Not call back into map update operations that could cause recursion on the same map.
- Not modify the map itself while computing the mapping.
- Avoid external locks that could create a deadlock with threads updating the map.
- Only create the value and return the appropriate value.

Do not use the mapping function as a place to run a long business workflow:

```java
// Không nên: mapping function thực hiện nhiều side effect và I/O.
cache.computeIfAbsent(customerId, id -> {
    Customer customer = remoteService.loadCustomer(id);
    database.insertAudit(customer);
    notificationService.sendWelcome(customer);
    return buildCacheEntry(customer);
});
```

Separate data loading or side effects out of the mapping computation region if they may be slow, need separate retries, or must coordinate transactions. If multiple threads need to wait together for a single load, you can store an abstraction representing the progress (for example `FutureTask` or `CompletableFuture`) as the value; in that case, error handling, timeouts, and eviction of failed entries must be clearly designed.

### 4.2. Null and Exceptions in the Mapping Function

With `ConcurrentHashMap`, if the mapping function returns `null`, no mapping is created. If the function throws an exception, the mapping is not installed and the exception is propagated to the caller. Subsequent calls can retry the computation.

That means `computeIfAbsent` is not a mechanism for permanently caching failed results. If you want to store an error state, you need to represent the error with a non-null value or a separate state according to the application contract.

### 4.3. Distinguishing Java 5 APIs from Later Additions

The operations `putIfAbsent`, `remove(key, value)`, and `replace(key, oldValue, newValue)` belong to the `ConcurrentMap` contract since Java 5. `computeIfAbsent`, `compute`, `merge`, and per-key computation methods were added in Java 8.

When an application still supports older JDKs, check the compilation baseline before using Java 8+ APIs. These APIs are still used in modern Java; there is no need to rely on obsolete concurrency classes or mechanisms.

## 5. compute and merge for Atomic Per-Key Updates

`ConcurrentHashMap.compute(key, remappingFunction)` allows computing a new mapping from the key and the current value. `merge(key, value, remappingFunction)` combines a new value with the existing mapping or inserts the value if the key is not present yet.

Example of counting occurrences per event type:

```java
ConcurrentHashMap<String, Integer> counts =
        new ConcurrentHashMap<String, Integer>();

counts.merge("LOGIN", 1, (oldCount, one) -> oldCount + one);
counts.merge("LOGIN", 1, (oldCount, one) -> oldCount + one);
```

The update for a single key is performed atomically under the `ConcurrentHashMap` contract. If multiple threads increment the same key concurrently, do not use the `get()` then `put()` pattern because updates can be lost.

For high-contention counters, `ConcurrentHashMap<String, LongAdder>` is often more suitable:

```java
ConcurrentHashMap<String, LongAdder> counts =
        new ConcurrentHashMap<String, LongAdder>();

counts.computeIfAbsent("LOGIN", key -> new LongAdder())
      .increment();
```

`LongAdder` was added in Java 8 and is optimized for high-contention additive updates. `sum()` is an aggregation that observes updates; when multiple threads are still updating, the result is not an atomic snapshot at a single point in time. If an exact value is needed at a business boundary, you must coordinate stopping/synchronizing writers or choose a structure suited to that requirement.

## 6. Per-Key Atomicity Does Not Protect Multi-Key Invariants

Suppose an account has two mappings, `available` and `reserved`. The business rule requires the sum of the two values to always equal 100. Updating each key individually with `replace` does not automatically guarantee the overall invariant:

```java
ConcurrentMap<String, Integer> balances =
        new ConcurrentHashMap<String, Integer>();
balances.put("available", 100);
balances.put("reserved", 0);

// Hai thao tác riêng lẻ có thể được thread khác quan sát
// ở trạng thái trung gian giữa hai lần cập nhật.
balances.put("available", 70);
balances.put("reserved", 30);
```

Between the two `put` calls, a reader thread can see `available = 70` while `reserved = 0`. Each `put` is thread-safe, but the sequence of two updates is not atomic.

### 6.1. Using a Single Lock Around the Entire Invariant

If all read and write paths for the two values obey the same lock:

```java
final Object balanceLock = new Object();
final Map<String, Integer> balances =
        new HashMap<String, Integer>();
balances.put("available", 100);
balances.put("reserved", 0);

void reserve(int amount) {
    synchronized (balanceLock) {
        int available = balances.get("available");
        int reserved = balances.get("reserved");

        if (available < amount) {
            throw new IllegalStateException("insufficient balance");
        }

        balances.put("available", available - amount);
        balances.put("reserved", reserved + amount);
    }
}

int total() {
    synchronized (balanceLock) {
        return balances.get("available") + balances.get("reserved");
    }
}
```

The example uses a `HashMap` inside a single lock. Correctness depends on **every related access** acquiring `balanceLock`; if a thread reads the map without locking, the invariant guarantee is broken.

If you need to keep `ConcurrentHashMap` because of other independent operations, you can still use a dedicated lock for the multi-key transaction. However, you must ensure all access paths to the keys belonging to the invariant obey that lock; mixing locked and unlocked accesses makes the logic hard to reason about.

### 6.2. Encapsulating State into a Single Value

Another option is to store both fields in an immutable state object and replace the mapping with a single atomic per-key operation:

```java
final class Balance {
    final int available;
    final int reserved;

    Balance(int available, int reserved) {
        this.available = available;
        this.reserved = reserved;
    }
}

ConcurrentHashMap<String, Balance> accountStates =
        new ConcurrentHashMap<String, Balance>();
accountStates.put("account-1", new Balance(100, 0));

accountStates.compute("account-1", (key, current) -> {
    if (current.available < 30) {
        throw new IllegalStateException("insufficient balance");
    }
    return new Balance(
            current.available - 30,
            current.reserved + 30);
});
```

Both fields are replaced together because they reside in a single value object updated via an atomic per-key computation. This approach fits when the invariant lives within one mapping. It does not by itself solve invariants spanning multiple keys or multiple external systems.

## 7. Mutable Value Objects Still Need Separate Synchronization

A concurrent collection protects operations on the collection structure and provides memory consistency when publishing elements. It does not automatically make objects stored inside it thread-safe.

Example:

```java
ConcurrentHashMap<String, List<String>> groups =
        new ConcurrentHashMap<String, List<String>>();

List<String> names = groups.computeIfAbsent(
        "admins", key -> new ArrayList<String>());

names.add("alice");
```

`computeIfAbsent` guarantees creating the mapping for the key under the `ConcurrentHashMap` contract, but the returned `ArrayList` is still not thread-safe. Multiple threads calling `names.add()` concurrently can cause a race.

Approaches to handle this:

- Use an immutable value and replace the whole value using `compute`/`replace`.
- Use a concurrent collection as the value, for example `ConcurrentLinkedQueue<String>` if the semantics fit.
- Wrap the value with a lock and ensure every access to the value uses the same lock.
- Use `CopyOnWriteArrayList` if reads are frequent, updates are rare, and the copy cost on write is acceptable.

Do not conclude just from seeing `ConcurrentHashMap` that the entire object graph inside it is already thread-safe.

## 8. Iterators and size of Concurrent Collections Are Not Transactional Snapshots

Iterators of many concurrent collections such as `ConcurrentHashMap` are **weakly consistent**:

- They do not throw `ConcurrentModificationException` merely because another thread updates the map during iteration.
- They may reflect some updates that occur after the iterator was created.
- They do not guarantee seeing all latest changes in a single snapshot.
- They do not lock the map for the duration of the loop.

Example:

```java
for (Map.Entry<String, String> entry : map.entrySet()) {
    process(entry.getKey(), entry.getValue());
}
```

Other threads can add, update, or remove mappings during iteration. The loop remains safe under the iterator contract, but the set of entries observed is not a consistent point-in-time snapshot.

Similarly, `size()` on a concurrent collection during concurrent updates may only be a transient observed value. Do not use it as a lock or a reservation:

```java
if (map.size() < 100) {
    map.put(key, value);
}
```

Multiple threads can all see a size smaller than 100 and then all insert, causing the limit to be exceeded. If an exact global quota is needed, use a semaphore, a lock wrapping both the check and the update, or an appropriate transactional mechanism. Only use `size()` for metrics/estimation when concurrent updates occur.

## 9. Synchronized Wrappers and Concurrent Collections Have Different Contracts

`Collections.synchronizedMap(map)` creates a wrapper that synchronizes each individual method call. However, a sequence of multiple calls still needs to lock on the wrapper:

```java
Map<String, String> map =
        Collections.synchronizedMap(new HashMap<String, String>());

synchronized (map) {
    if (!map.containsKey("k")) {
        map.put("k", "v");
    }
}
```

When iterating over a synchronized wrapper, you also need to synchronize on the wrapper itself for the entire loop according to the `Collections.synchronizedMap` contract.

With `ConcurrentHashMap`, there are atomic per-key operations such as `putIfAbsent`, `replace`, `remove(key, value)`, and per-key computations. You do not need to lock the entire map just to use these operations.

Choose the structure according to need:

| Need | Commonly Suitable Choice |
| --- | --- |
| Multiple threads reading/writing independent keys, needing per-key conditional operations | `ConcurrentHashMap` |
| Want to keep a regular map and synchronize all accesses through one monitor | `Collections.synchronizedMap` |
| Need atomic multi-key transactions | A shared lock, a single state object, or a transaction store |
| Need a consistent snapshot of the whole map | A snapshot/copy mechanism or read/write locking suited to the requirement |

## 10. Memory Consistency When Putting Elements into a Concurrent Collection

A concurrent collection does more than protect the data structure. The memory consistency contract of `ConcurrentMap` specifies that actions in one thread prior to placing an object as a key or value happen-before subsequent actions in another thread when accessing or removing that same object from the map.

Example:

```java
final class UserConfig {
    int retryLimit;
    String endpoint;
}

UserConfig config = new UserConfig();
config.retryLimit = 3;
config.endpoint = "https://service.internal";

configs.put("billing", config);
```

Another thread retrieves the object through the map:

```java
UserConfig config = configs.get("billing");
if (config != null) {
    use(config.retryLimit, config.endpoint);
}
```

Writes performed before placing the object into the concurrent map are published to threads that access that object through the map. `volatile` is not needed on each field just to publish this initial state.

If the producer continues modifying `config` after `put` while consumers read it, post-`put` modifications require separate synchronization. Safe initial publication does not turn a mutable value into an immutable one.

## 11. How to Choose an API by Invariant Type

| Invariant to Protect | Suitable API/Mechanism | Guarantee Scope |
| --- | --- | --- |
| Create mapping only if key does not exist yet | `putIfAbsent` or `computeIfAbsent` | Single key |
| Transition state if current value matches expectation | `replace(key, old, new)` | Single key |
| Remove mapping if value still matches expectation | `remove(key, value)` | Single key |
| Recompute value from current mapping | `compute`, `merge` | Single key |
| Update independent per-key counter | `merge`, `AtomicInteger`, `LongAdder` depending on workload | Value/counter |
| Maintain sum or invariant across multiple keys | Shared lock or a single state object | Entire protected invariant |
| Protect mutation inside a value | Immutable value, concurrent value, or dedicated lock | Value object |
| Enforce exact total entry limit | Semaphore/lock combined with update | Entire quota |

Before choosing an API, describe the invariant in a concrete sentence. For example, “each job may be transitioned from READY to RUNNING by only one worker” differs from “two balances always sum to 100”. The first case fits conditional replace on a single key; the second case needs to protect both values within the same atomic region.

## 12. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| `containsKey()` followed by `put()` | The two calls do not form an atomic operation | Use `putIfAbsent` |
| `get()` followed by `put()` to increment a counter | Two threads can overwrite each other's results | Use `merge`, `compute`, or an atomic counter |
| Creating a resource before `putIfAbsent` and discarding the losing candidate | Excess resources may leak | Close the unstored candidate or use appropriate lazy computation |
| Using `computeIfAbsent` for long I/O | Holds the mapping computation region for a long time, affecting concurrent updates | Separate I/O and manage loading progress separately |
| Mapping function recursively updating the same map | Can cause recursive update errors or invalid behavior | Keep the mapping function short and do not modify the map during computation |
| Thinking `putIfAbsent` makes external side effects execute exactly once | It is only atomic with respect to the mapping, not databases/messages | Use a transaction/idempotency or a separate state machine |
| Using `replace(key, value)` when checking the old state is needed | This overload does not compare against an expected value | Use `replace(key, oldValue, newValue)` |
| Using a concurrent map holding `ArrayList` and mutating concurrently | The value is still a non-thread-safe mutable collection | Use an immutable value, a concurrent collection, or a lock |
| Iterating a map and treating it as a snapshot | The iterator is weakly consistent | Create a snapshot or synchronize if a consistent snapshot is needed |
| Using `size()` to enforce a quota | Multiple threads can pass the check together | Use a lock/semaphore or a transaction |
| Thinking per-key atomicity protects multiple keys | Operations on different keys can interleave | Shared lock or state encapsulation |
| Using a synchronized wrapper but iterating without locking | The iterator requires locking the wrapper for the entire loop | `synchronized(map)` while iterating |

## 13. Practice Exercises

### Exercise 1 — Check-then-act

Two threads run concurrently:

```java
if (!map.containsKey("order-1")) {
    map.put("order-1", "CREATED");
    sendCreatedEvent();
}
```

**Question:** why does `ConcurrentHashMap` still not guarantee that `sendCreatedEvent()` runs only once?

**Answer:** `containsKey` and `put` are two separate operations; both threads can see that the key does not exist yet. Use `putIfAbsent` and only let the thread that receives `null` execute the next step. If the side effect needs to be exactly-once across restarts or multiple systems, separate idempotency/transactions are required.

### Exercise 2 — Conditional State Transition

Multiple workers pick up a job in the `READY` state concurrently. Exactly one worker must transition it to `RUNNING`. Which API should be used?

**Answer:** `replace(key, "READY", "RUNNING")`. This is an atomic conditional replacement per key; only one worker can change the state from the expected value.

### Exercise 3 — Does computeIfAbsent Make a List Thread-Safe?

Multiple threads retrieve a list via `map.computeIfAbsent("team", key -> new ArrayList<>())`, and then call `add` concurrently.

**Answer:** no. The map protects creating the mapping, but `ArrayList` is still not thread-safe. Use a concurrent collection as the value, an immutable snapshot, or a lock protecting operations on the list.

### Exercise 4 — Limiting Total Mappings

A map needs at most 100 keys. Multiple threads check `map.size() < 100` concurrently and then insert a new key. Why can the limit be exceeded?

**Answer:** `size` is a transient observation; multiple threads can simultaneously see room available. Use a semaphore/lock wrapping both the check and the insertion, or a transactional quota mechanism.

### Exercise 5 — Two Keys and a Shared Invariant

An operation transfers 30 units from `available` to `reserved`. Each `put` is thread-safe. Why can a reader still see an intermediate state?

**Answer:** the two `put` calls are two separate operations; a reader can interleave between them. Use a shared lock for all related readers/writers, or combine both fields into an immutable state and replace the state with one atomic update.

### Exercise 6 — Iterator During Updates

One thread iterates over `ConcurrentHashMap.entrySet()` while another thread adds/removes mappings. Can you rely on the iterator to obtain a consistent snapshot of the entire map?

**Answer:** no. The iterator is weakly consistent; it may reflect some changes, but it does not represent a point-in-time snapshot. If a snapshot is needed, you must create a copy using an appropriate synchronization mechanism.

## Key Takeaways

- Per-method thread safety does not make a check-then-act sequence atomic.
- Use `putIfAbsent`, `replace(key, old, new)`, `remove(key, value)`, or `computeIfAbsent` to protect conditional operations on a single key.
- `computeIfAbsent`, `compute`, and `merge` of `ConcurrentHashMap` are useful for per-key updates; the mapping function should be short, non-blocking, and must not recursively update the same map.
- `putIfAbsent` is only atomic for the mapping in the collection; it does not turn database or network side effects into exactly-once operations.
- A concurrent map does not make mutable values thread-safe; immutable values, concurrent values, or separate locks are required.
- Weakly consistent iterators and `size()` during updates are neither snapshots nor reservations.
- Invariants spanning multiple keys require a shared lock, an atomically updated state object, or an appropriate transaction.
- Describe the invariant first, then choose an API whose atomicity scope matches that invariant.
