# ConcurrentHashMap Under Multi-Threaded Access

## 1. Context and Objectives

`ConcurrentHashMap<K, V>` is an implementation of `ConcurrentMap` in the `java.util.concurrent` package. It allows multiple threads to read and update a shared map without locking the entire map on the application side for each regular operation.

`ConcurrentHashMap` was introduced in Java 5 and remains the standard choice in modern Java for caches, registries, state tables, counters, and concurrently accessed mapping structures. The API evolved to add atomic computation operations starting in Java 8, but core principles such as per-key updates, weakly consistent iterators, and visibility guarantees remain valid.

After this lesson, you can:

- Choose `ConcurrentHashMap` over `HashMap` when multiple threads access and update concurrently.
- Use per-key atomic operations such as `putIfAbsent`, `replace`, and `remove(key, value)`.
- Use `computeIfAbsent`, `compute`, and `merge` in Java 8+ to update mappings safely.
- Understand the limits of single-key atomicity and how to handle mutable values.
- Interpret weakly consistent iterators and memory consistency effects.
- Build concurrent caches and counters without creating race conditions in update logic.

## 2. Why Is HashMap Unsuitable for Concurrent Updates?

`HashMap` does not support concurrent updates from multiple threads without external synchronization. When multiple threads call `put`, `remove`, or related read/write operations simultaneously, the application may encounter race conditions, lost updates, or observe inconsistent state.

The following example is unsafe:

~~~java
Map<String, Integer> counts = new HashMap<String, Integer>();

// Nhiều thread cùng thực hiện:
Integer current = counts.get("login");
if (current == null) {
    counts.put("login", 1);
} else {
    counts.put("login", current + 1);
}
~~~

Two threads may both read the value 10, both compute 11, and then both write 11. The final result is 11 even though there were two increments; one update was lost. This read-modify-write sequence is not atomic.

You can wrap a regular map with a lock or use `Collections.synchronizedMap`, but each access operation must follow the same locking mechanism and iterating over the map also requires synchronizing according to the wrapper's contract. When a workload requires many threads to access the map frequently, `ConcurrentHashMap` provides specialized concurrent operations and more efficient reads.

## 3. Key Characteristics of ConcurrentHashMap

| Characteristic | Meaning |
| --- | --- |
| Thread safety | Multiple threads can read and update the map concurrently. |
| Disallows `null` | Neither keys nor values may be `null`. |
| Per-key operations | Atomic operations help coordinate updates to a single mapping. |
| Reads usually do not block | Retrieval operations such as `get` usually require no locking and may overlap with updates. |
| Weakly consistent traversal | Iterators may observe some concurrent updates and are not a fixed snapshot. |
| No whole-map locking in regular API | The application does not need to lock the entire map for each `get`/`put`. |
| Does not protect mutable state inside values | If a value mutates itself, a separate thread-safety mechanism is needed for the value. |

Declaration example:

~~~java
ConcurrentMap<String, String> cache =
        new ConcurrentHashMap<String, String>();

cache.put("language", "vi");
cache.put("timezone", "Asia/Ho_Chi_Minh");

String language = cache.get("language");
~~~

You should declare variables using the `ConcurrentMap` or `ConcurrentMap` interface when only the concurrent map contract is needed. Use the `ConcurrentHashMap` type when implementation-specific APIs such as bulk operations or specialized overloads are required.

### 3.1. Why Does ConcurrentHashMap Disallow null?

`HashMap` allows one `null` key and multiple `null` values, whereas `ConcurrentHashMap` forbids both. An important reason for concurrent programming: `get(key)` returning `null` can be unambiguously interpreted as there being no mapping for that key, rather than being confused with a mapping that exists with a `null` value.

Example:

~~~java
ConcurrentMap<String, String> values =
        new ConcurrentHashMap<String, String>();

values.put("status", "ready");
String status = values.get("status");
String missing = values.get("unknown"); // null: không có mapping

// Không hợp lệ:
// values.put("unknown", null);
// values.get(null);
~~~

If business logic needs to represent the state "key exists but has no value yet", use a non-null sentinel object, a wrapper type, or a result type with explicit state.

## 4. Single-Key Atomic Operations

You should not combine multiple map calls into one logical operation and assume they are atomic. Use APIs designed for conditional operations.

### 4.1. putIfAbsent

`putIfAbsent(key, value)` adds the mapping only if the key does not exist yet. Checking and adding are performed atomically per key:

~~~java
ConcurrentMap<String, String> cache =
        new ConcurrentHashMap<String, String>();

String previous = cache.putIfAbsent("region", "ap-southeast-1");
if (previous == null) {
    System.out.println("Đã tạo mapping mới");
} else {
    System.out.println("Đã tồn tại: " + previous);
}
~~~

If two threads call `putIfAbsent` for the same key, only one value is installed first; the other thread receives the existing value. This is useful for on-demand initialization or registering a default value.

### 4.2. replace

There are two commonly used forms:

- `replace(key, value)`: replaces the value if the key is present.
- `replace(key, oldValue, newValue)`: replaces only if the current value matches `oldValue`.

~~~java
ConcurrentMap<String, String> states =
        new ConcurrentHashMap<String, String>();
states.put("job-42", "PENDING");

boolean changed = states.replace(
        "job-42", "PENDING", "RUNNING");

String current = states.replace("job-42", "DONE");
~~~

The three-parameter form supports conditional state transitions: only one thread succeeds in replacing when the old state is as expected. The two-parameter form returns the previous value if replaced, or `null` if the key does not exist.

### 4.3. Conditional remove

`remove(key, value)` removes the mapping only if the current value equals the provided value:

~~~java
boolean removed = states.remove("job-42", "PENDING");
~~~

This avoids accidentally deleting a mapping that another thread has updated to a new state. Avoid using a `get` followed by `remove(key)` sequence if you need to guarantee the value did not change between the two operations.

## 5. Atomic Updates with computeIfAbsent, compute, and merge (Java 8+)

Java 8 added per-key computation methods to `ConcurrentHashMap`. This is the common way to avoid fragmented read-modify-write patterns.

### 5.1. computeIfAbsent

`computeIfAbsent(key, mappingFunction)` computes the value if the key does not yet have a mapping; checking and installing are performed atomically. For the same key, the mapping function is applied at most once during a concurrent invocation; other updates may have to wait for the function to finish:

~~~java
ConcurrentHashMap<String, List<String>> groups =
        new ConcurrentHashMap<String, List<String>>();

groups.computeIfAbsent("admins", key -> new ArrayList<String>())
      .add("linh");
~~~

In the example, the map ensures that creating the mapping for key `admins` is not duplicated by concurrent `computeIfAbsent` calls on the same key. However, the returned `ArrayList` is still mutable and **not inherently thread-safe**. If multiple threads call `add` on the same list, you need a concurrent collection inside, a separate lock, or an immutable value-replacement strategy.

The mapping function may return `null`; in that case no mapping is installed. If the function throws an exception, the exception is propagated to the caller and the mapping is not created.

The mapping function should be short and simple. While the function is computing for a key, some other updates on the map may have to wait; do not perform slow I/O or long work inside the function.

### 5.2. compute

`compute(key, remappingFunction)` recomputes the mapping for a key based on its current value:

~~~java
ConcurrentHashMap<String, Integer> stock =
        new ConcurrentHashMap<String, Integer>();

stock.put("book", Integer.valueOf(5));

stock.compute("book", (key, oldValue) ->
        Integer.valueOf(oldValue == null ? 1 : oldValue.intValue() + 1));
~~~

The function receives the key and the current value. If it returns `null`, the mapping is removed or not created; if it returns a non-null value, the mapping is updated. The computation for that mapping is performed atomically.

### 5.3. merge

`merge(key, value, remappingFunction)` is useful when accumulating or combining values:

~~~java
ConcurrentHashMap<String, Integer> totals =
        new ConcurrentHashMap<String, Integer>();

totals.merge("orders", Integer.valueOf(1),
        (oldValue, increment) ->
                Integer.valueOf(oldValue.intValue()
                        + increment.intValue()));
~~~

If the key is absent, `merge` installs the provided value. If already present, the function combines the old value and the new value. If the function returns `null`, the mapping is removed.

### 5.4. Do Not Modify the Same Map from Inside the Mapping Function

Do not invoke map update operations on the same `ConcurrentHashMap` being computed inside the mapping function. For example, calling `put` or another `compute` on the same map from inside the function can cause recursive errors or prevent the update from completing. Keep the function pure, short, and solely computing the new value.

## 6. Concurrent Counter Examples

### 6.1. Using ConcurrentHashMap and AtomicInteger (Java 5+)

If Java 5 compatibility is needed, you can store an `AtomicInteger` per key and use `putIfAbsent` to create the counter:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public class ConcurrentCounter {
    private final ConcurrentHashMap<String, AtomicInteger> counts =
            new ConcurrentHashMap<String, AtomicInteger>();

    public void increment(String name) {
        AtomicInteger counter = counts.get(name);
        if (counter == null) {
            AtomicInteger candidate = new AtomicInteger();
            AtomicInteger existing = counts.putIfAbsent(name, candidate);
            counter = (existing == null) ? candidate : existing;
        }
        counter.incrementAndGet();
    }

    public int get(String name) {
        AtomicInteger counter = counts.get(name);
        return counter == null ? 0 : counter.get();
    }
}
~~~

Multiple threads may create candidates simultaneously, but only one `AtomicInteger` is installed into the map per key. All threads then obtain the stored instance and increment it with an atomic operation.

This illustrates combining two levels of protection:

- `ConcurrentHashMap` protects finding and installing the counter per key.
- `AtomicInteger` protects incrementing the value of the shared counter.

### 6.2. Using LongAdder for Heavily Updated Counters (Java 8+)

When multiple threads frequently increment the same counter, `LongAdder` can reduce contention compared to a single atomic variable:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

ConcurrentHashMap<String, LongAdder> frequencies =
        new ConcurrentHashMap<String, LongAdder>();

public void record(String word) {
    frequencies.computeIfAbsent(word, key -> new LongAdder())
               .increment();
}

public long count(String word) {
    LongAdder adder = frequencies.get(word);
    return adder == null ? 0L : adder.sum();
}
~~~

`computeIfAbsent` ensures that creating the adder for a key is coordinated atomically. `LongAdder.increment()` supports multiple threads updating concurrently; `sum()` returns the current total but is not an atomic snapshot while updates are still ongoing. This is a suitable choice for statistics and telemetry, where high update throughput matters more than reading an absolutely linearizable value at every point in time.

If a single value with stricter atomic read/write semantics is needed, consider `AtomicLong`. Do not replace `AtomicLong` with `LongAdder` in algorithms requiring compare-and-set or business decisions based on the exact sum at the moment of reading.

## 7. Weakly Consistent Iterators

Iterators and views of `ConcurrentHashMap` are designed for traversal while the map may still be updated:

~~~java
ConcurrentHashMap<String, Integer> scores =
        new ConcurrentHashMap<String, Integer>();
scores.put("A", Integer.valueOf(80));
scores.put("B", Integer.valueOf(90));

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
~~~

The iterator is **weakly consistent**:

- It does not throw `ConcurrentModificationException` merely because another thread updates the map during traversal.
- It may reflect some updates occurring after the iterator was created.
- It does not guarantee seeing all of the latest updates.
- It is not a fixed snapshot of the map at a single point in time.

This differs from fail-fast iterators commonly found in unsynchronized collections. Fail-fast is only a mechanism for detecting certain structural modifications outside the iterator; it is not a synchronization mechanism. With `ConcurrentHashMap`, the goal is to allow concurrent traversal without locking the entire map.

If a consistent snapshot is needed for reporting, create a snapshot using an application-level synchronization protocol, such as pausing updates during copying or maintaining an immutable version. Do not rely on a weakly consistent traversal to make decisions requiring the entire map to reflect the same instant.

## 8. size, isEmpty, and mappingCount Under Updates

Statistical methods such as `size()`, `isEmpty()`, and `mappingCount()` are useful for monitoring, but when the map is being updated concurrently, the result may only reflect a transient state:

- `size()` returns the number of mappings as an `int`.
- `mappingCount()` returns the number of mappings as a `long` (Java 8+), which is more suitable when the count may exceed the `int` type limit.
- `isEmpty()` indicates the observation at the time of the call.

Do not use `if (map.size() < limit) map.put(...)` to limit the number of elements. Multiple threads may simultaneously see the size below the threshold and all add entries, exceeding the limit. If a quota or overall limit is needed, use a semaphore, a lock, an atomic counter with a permit protocol, or a specialized structure.

## 9. Memory Consistency and Value Publication

`ConcurrentHashMap` provides per-mapping visibility guarantees. Actions prior to placing a value into the map for a key happen-before a subsequent non-null retrieval for that key in another thread.

Example:

~~~java
final class UserConfig {
    String locale;
    int pageSize;
}

ConcurrentHashMap<String, UserConfig> configs =
        new ConcurrentHashMap<String, UserConfig>();

UserConfig config = new UserConfig();
config.locale = "vi";
config.pageSize = 20;
configs.put("user-7", config);

// Luồng khác:
UserConfig received = configs.get("user-7");
if (received != null) {
    System.out.println(received.locale);
    System.out.println(received.pageSize);
}
~~~

If the reading thread receives a non-null value from the installed mapping, it sees the initialization writes that occurred before putting the value into the map. This is the publication guarantee of the initial data.

However, the map does not automatically synchronize subsequent changes to the object:

~~~java
// Sau khi đã put:
config.pageSize = 50; // Không tự được bảo vệ bởi ConcurrentHashMap
~~~

If another thread concurrently reads/writes `pageSize`, a `volatile` field, a lock, a new immutable object, or a thread-safe data type is required. The concurrent map protects the mapping structure and publishes the value; it does not make every stored object thread-safe.

## 10. Per-Key Atomicity Is Not a Multi-Key Transaction

`ConcurrentHashMap` provides atomic operations for a single mapping, but not an overall transaction across multiple keys.

Example:

~~~java
map.put("A", valueA);
map.put("B", valueB);
~~~

Another thread can observe the state after key A is updated but before key B is updated. If business logic requires both changes to appear together as a single unit, you must use an application-level lock, an immutable state object replaced via an atomic reference, or an appropriate transaction mechanism.

Similarly, a `get` followed by `put` sequence is not atomic. Look for conditional operation APIs such as `putIfAbsent`, `replace`, `compute`, or `merge` for the appropriate case.

## 11. Bulk Operations in Java 8+

`ConcurrentHashMap` provides bulk operations such as `forEach`, `search`, and `reduce`. They can process the map in parallel when appropriate:

~~~java
ConcurrentHashMap<String, Long> totals =
        new ConcurrentHashMap<String, Long>();

totals.put("north", Long.valueOf(10));
totals.put("south", Long.valueOf(20));

totals.forEach(1L, (key, value) ->
        System.out.println(key + " = " + value));

long sum = totals.reduceValuesToLong(
        1L,
        value -> value.longValue(),
        0L,
        Long::sum);
~~~

The `parallelismThreshold` parameter determines the threshold that triggers parallel processing; a very small value can increase parallelism, while a very large value usually causes the operation to execute sequentially. Bulk operations also observe the map in its concurrent state and do not create a transactional snapshot. Passed-in functions should be independent, not depend on execution order, and not modify the map in a way that causes recursion.

Bulk operations are useful for statistics and associative data processing. If a consistent point-in-time report is needed, a snapshot must be created via a separate mechanism before processing.

## 12. Choosing ConcurrentHashMap or Another Mechanism?

| Need | Option to consider |
| --- | --- |
| Multiple threads reading and updating independent mappings | `ConcurrentHashMap`. |
| Conditional updates needed for a single key | `putIfAbsent`, `replace`, `remove(key, value)`. |
| Computing a value when absent or updating based on the old value | `computeIfAbsent`, `compute`, `merge` (Java 8+). |
| Map is nearly read-only after initialization | Immutable map or read-only copy with safe publication. |
| Consistent transactions across multiple keys needed | Application-level locks or transaction mechanism. |
| Limiting total number of entries needed | Semaphore/quota or admission control protocol; do not rely solely on `size()`. |
| Value has mutable state modified by multiple threads | Thread-safe values such as `AtomicInteger`, `LongAdder`, or separate synchronization. |

Do not replace every `HashMap` with `ConcurrentHashMap` out of habit. If the map is used by only one thread or does not change after safe publication, a regular map may be simpler and more appropriate.

## 13. Common Mistakes

| False assumption | Reality |
| --- | --- |
| `ConcurrentHashMap` allows `null` values like `HashMap`. | Disallows both null keys and null values. |
| `get` followed by `put` forms an atomic operation. | Two separate calls; use conditional operations or compute. |
| A thread-safe map makes mutable values thread-safe too. | The map only protects the mapping; values need their own mechanism. |
| Iterators create a snapshot. | Iterators are weakly consistent and may observe partial concurrent updates. |
| `size()` can be used to enforce exact quotas. | Counts may be transient; check-then-add is a race. |
| An atomic compute operation on one key makes the whole map transactional. | Atomicity applies to the associated mapping, not across multiple keys. |
| A `computeIfAbsent` mapping function can perform arbitrary I/O. | The function should be short; other updates may be blocked during computation. |
| Internally, ConcurrentHashMap always uses the same structure across all JDKs. | Rely only on the API contract; do not depend on internal implementation details or legacy striping/segmentation mechanisms. |

## 14. Self-Check Exercises

**Question 1.** Why does `ConcurrentHashMap` disallow `null` keys and values?

**Answer:** So that `get(key)` returning `null` unambiguously means there is no mapping, avoiding confusion with a mapping that is present but holds null in a concurrent environment.

**Question 2.** Two threads concurrently call `putIfAbsent("config", value)` with two different values. What is guaranteed?

**Answer:** Only one value is installed for the key if there was no previous mapping; checking and installing are atomic per key.

**Question 3.** Why are `map.get(key)` followed by `map.put(key, newValue)` unsuitable for incrementing a counter?

**Answer:** Two threads can read the same old value and write the same new result, losing an update. Use `compute`, `merge`, or an atomic value.

**Question 4.** Does a `ConcurrentHashMap` iterator throw `ConcurrentModificationException` when the map is updated concurrently?

**Answer:** Not solely due to concurrent updates; the iterator is weakly consistent and is not a snapshot.

**Question 5.** `computeIfAbsent` creates an `ArrayList` for a key. Is it safe for multiple threads to concurrently add elements to the list?

**Answer:** No. Creating the mapping is coordinated atomically, but `ArrayList` is still not thread-safe. A thread-safe value or separate synchronization is needed.

**Question 6.** `size()` returns 99. Can that result be used to guarantee the map does not exceed 100 entries when multiple threads add concurrently?

**Answer:** No. Threads may all observe 99 and all add entries. An atomic quota/admission control mechanism is needed.

**Question 7.** Can `ConcurrentHashMap` guarantee that two keys A and B are updated simultaneously as a single transaction?

**Answer:** No. Per-mapping atomicity does not create a multi-key transaction; an application-level lock or state/transaction mechanism is needed.

## Remember

`ConcurrentHashMap` is a thread-safe map for concurrent access and updates. Use `putIfAbsent`, `replace`, and `remove(key, value)` for conditional updates; use `computeIfAbsent`, `compute`, and `merge` in Java 8+ to avoid non-atomic read-modify-write sequences. The map does not accept `null`, iterators are weakly consistent, and statistics such as `size()` only reflect an observed state during concurrent updates. Concurrency guarantees apply to the mapping and value publication, without automatically making mutable objects thread-safe or creating multi-key transactions. Rely only on the API contract, not on legacy internal implementation details.

### References

- [Java SE API — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): atomic operations, bulk operations, iterators, memory consistency, and compute/merge methods.
- [Java SE API — `ConcurrentMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentMap.html): per-key atomic operation contract.
- [Java SE API — `AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic counter for Java 5+.
- [Java SE API — `LongAdder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): counter optimized for many updating threads (Java 8+).
