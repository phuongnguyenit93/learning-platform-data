# Conditional putIfAbsent, replace, and remove

## 1. Why Are Atomic Update Operations Needed?

When multiple threads access a map concurrently, a read-then-write operation is often insufficient to protect state. For example, two threads check a non-existent key and then both call `put`; both may think they are the initializer, and the later write may overwrite the result of the earlier write.

Interfaces and classes in `java.util.concurrent` provide operations that combine checking with updating in a single atomic step:

- `putIfAbsent(key, value)`: adds only if the key does not have a mapping yet.
- `replace(key, value)`: replaces the value only if the key currently exists.
- `replace(key, oldValue, newValue)`: replaces only if the current value still equals the expected value.
- `remove(key, value)`: removes only if the current value still equals the expected value.

These methods have existed since Java 5 in the `ConcurrentMap` contract and remain an important foundation when working with `ConcurrentHashMap` in modern Java.

They are especially useful when implementing caches, per-key resource registration, job state transitions, preventing overwriting newer data, and cleaning up a mapping only if it still belongs to the current operation.

## 2. ConcurrentMap and ConcurrentHashMap

`ConcurrentMap<K, V>` is an interface extending `Map<K, V>` that defines update operations suitable for concurrent access. `ConcurrentHashMap<K, V>` is the common implementation providing thread-safe reads and updates with good performance when many threads access it.

Declaration example:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<String, String> statuses =
        new ConcurrentHashMap<String, String>();
```

You should declare variables using the `ConcurrentMap` interface when only the concurrent operations defined by this contract are needed. Use the concrete `ConcurrentHashMap` type when implementation-specific APIs are needed, such as observation methods or specialized configuration.

The `putIfAbsent`, `replace`, and `remove(key, value)` methods are defined in `ConcurrentMap`, so they can be used with other implementations that satisfy the contract. Specific null behavior and performance depend on the implementation.

In the examples in this lesson, `ConcurrentHashMap` is used for clear rules: this implementation **does not accept null keys or null values**.

## 3. putIfAbsent: Add Only When the Key Is Absent

Signature:

```java
V putIfAbsent(K key, V value);
```

The method checks and adds the mapping as a single atomic operation:

- If the key is not yet mapped, adds `key -> value` and returns `null`.
- If the key already has a value, keeps the current mapping and returns the currently mapped value.
- With `ConcurrentHashMap`, null is not allowed as a key or value, so a `null` result indicates the key had no mapping before the successful operation.

Example:

```java
ConcurrentMap<String, String> users =
        new ConcurrentHashMap<String, String>();

String previous = users.putIfAbsent("u-100", "An");
System.out.println(previous);          // null
System.out.println(users.get("u-100")); // An

String second = users.putIfAbsent("u-100", "Binh");
System.out.println(second);             // An
System.out.println(users.get("u-100")); // An
```

The first call creates the mapping. The second call does not overwrite the current value.

This is a suitable choice for operations like "register if absent", "initialize default if not yet created", or "only one side wins the right to create the mapping for the key".

### 3.1. Do Not Substitute With containsKey Then put

The following way of writing has a race condition:

```java
if (!users.containsKey("u-100")) {
    users.put("u-100", "An");
}
```

Two threads can both execute `containsKey` and both receive `false`. Then both call `put`; the final mapping depends on the write order. Checking and updating have been split into two independent operations.

Use:

```java
String previous = users.putIfAbsent("u-100", "An");

if (previous == null) {
    System.out.println("Luồng này đã tạo mapping");
} else {
    System.out.println("Mapping đã tồn tại: " + previous);
}
```

With `ConcurrentHashMap`, only one call can observe the absent state and successfully perform the insertion for a given point of contention. Other threads receive the already established value.

## 4. Using putIfAbsent to Initialize a Cache Per Key

A common scenario is multiple requests simultaneously requiring a configuration or metadata. We want to keep one value in the cache if not yet present.

```java
final class Config {
    private final String endpoint;

    Config(String endpoint) {
        this.endpoint = endpoint;
    }

    String getEndpoint() {
        return endpoint;
    }
}

ConcurrentMap<String, Config> cache =
        new ConcurrentHashMap<String, Config>();

Config candidate = new Config(loadEndpointFromSource());

Config existing = cache.putIfAbsent("service-A", candidate);
Config actual = existing == null ? candidate : existing;

System.out.println(actual.getEndpoint());
```

If multiple threads initialize simultaneously, only one candidate is stored in the map. The remaining threads receive the existing value and should use that value.

**Note on initialization cost:** `putIfAbsent` only makes placing the mapping into the map atomic; the expression creating `candidate` is still evaluated before the call. Therefore, multiple threads may simultaneously execute `loadEndpointFromSource()` and create multiple objects, even though only one object is kept in the map.

If redundant initialization computation needs to be avoided, Java 8+ can consider `ConcurrentHashMap.computeIfAbsent`. This method has per-key computation semantics in the ConcurrentHashMap implementation, but the mapping function should be short, not block for long, and not recursively update the same map. With Java 5 APIs, `putIfAbsent` remains useful when creating the candidate is cheap or having multiple threads compute simultaneously is acceptable.

## 5. replace(key, value): Replace Value If Mapping Exists

Signature:

```java
V replace(K key, V value);
```

The method replaces the key's value **only when the key is currently mapped**:

- If the key exists, updates to the new value and returns the old value.
- If the key does not exist, does not add a new mapping and returns `null`.

Example:

```java
ConcurrentMap<String, String> states =
        new ConcurrentHashMap<String, String>();

states.put("job-1", "QUEUED");

String old = states.replace("job-1", "RUNNING");
System.out.println(old);                    // QUEUED
System.out.println(states.get("job-1"));    // RUNNING

String missing = states.replace("job-2", "RUNNING");
System.out.println(missing);                // null
System.out.println(states.containsKey("job-2")); // false
```

Unlike `put`, `replace(key, value)` does not create a mapping when the key is absent. This is useful when you only want to update an already registered record and do not want to accidentally create a new one on an identifier or state error.

With `ConcurrentHashMap`, null values are not allowed, so a null result means the key did not exist at the time of the operation. Do not apply this same interpretation to an implementation that allows null values without examining its specific contract.

## 6. replace(key, oldValue, newValue): Conditional Update

Signature:

```java
boolean replace(K key, V oldValue, V newValue);
```

This is an atomic compare-and-replace operation:

- If the current mapping of `key` still has a value equal to `oldValue`, replaces it with `newValue` and returns `true`.
- If the key does not exist or the current value no longer equals `oldValue`, leaves the mapping unchanged and returns `false`.

Example:

```java
ConcurrentMap<String, String> jobs =
        new ConcurrentHashMap<String, String>();

jobs.put("job-42", "QUEUED");

boolean claimed = jobs.replace(
        "job-42",
        "QUEUED",
        "RUNNING"
);

System.out.println(claimed); // true
System.out.println(jobs.get("job-42")); // RUNNING

boolean secondClaim = jobs.replace(
        "job-42",
        "QUEUED",
        "RUNNING"
);

System.out.println(secondClaim); // false
```

The first thread transitions the state from `QUEUED` to `RUNNING`. When another thread tries to transition the same old state, the operation fails because the current value is already `RUNNING`.

This is a simple way to perform a compare-and-set style state transition on a mapping: update only when the state still matches the condition the caller observed or expected.

### 6.1. Avoid the get Then Unconditional replace Pattern

The following pattern is unsafe:

```java
String current = jobs.get("job-42");

if ("QUEUED".equals(current)) {
    jobs.replace("job-42", "RUNNING");
}
```

Between `get` and `replace`, another thread may have changed the state to `CANCELLED`. The subsequent `replace(key, value)` call still replaces the current mapping, even though it is no longer `QUEUED`.

Use the three-parameter overload:

```java
boolean changed = jobs.replace(
        "job-42",
        "QUEUED",
        "RUNNING"
);
```

Checking the old value and writing the new value are performed atomically for that mapping.

## 7. remove(key, value): Remove Only When Value Is Still Equal

Signature:

```java
boolean remove(Object key, Object value);
```

The method removes the mapping only if the key is currently mapped to a value equal to `value`:

- If the mapping exists and the current value equals the expected value, removes it and returns `true`.
- If the key does not exist or the value has changed, keeps the mapping and returns `false`.

Example:

```java
ConcurrentMap<String, String> jobs =
        new ConcurrentHashMap<String, String>();

jobs.put("job-7", "DONE");

boolean removed = jobs.remove("job-7", "DONE");
System.out.println(removed); // true

jobs.put("job-8", "RUNNING");

boolean wrongState = jobs.remove("job-8", "DONE");
System.out.println(wrongState); // false
System.out.println(jobs.get("job-8")); // RUNNING
```

This operation is useful when cleaning up a mapping only if it still holds the state the caller expected. It avoids removing a new value written by another thread after the earlier read.

### 7.1. Comparison with remove(key)

`remove(key)` removes the current mapping regardless of what the value is. If thread A reads an old mapping, then thread B replaces it with a new mapping, and then A calls `remove(key)`, A can accidentally remove the new mapping.

`remove(key, expectedValue)` guards that condition: if the current value no longer equals the value A expects, the removal fails.

This is a very useful pattern for caches, leases, registries, and state tables when multiple threads can replace mappings for the same key.

## 8. Conditional Operations Are Based on equals

Overloads with `oldValue` or `value` compare using **value equality** (`equals`), not identity comparison with the `==` operator by default.

Example:

```java
String first = new String("READY");
String second = new String("READY");

ConcurrentMap<String, String> map =
        new ConcurrentHashMap<String, String>();

map.put("job", first);

boolean changed = map.replace("job", second, "RUNNING");
System.out.println(changed); // true: first.equals(second) là true
```

Even though `first` and `second` are two different objects, they are equal according to `String.equals`, so the replacement condition is satisfied.

Therefore, value types used in compare-and-set operations should have an `equals` designed to fit the state semantics. If you need to compare an exact version or a specific owner, use a unique token/version or a value class whose equality fully expresses that condition.

Do not mutate fields participating in `equals` of a mutable object while the object is being used as a comparison condition. It is better to use immutable values.

## 9. Atomic Job State Transition Example

Suppose multiple workers compete to process a job. The initial state is `QUEUED`; only one worker is allowed to transition it to `RUNNING`.

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class JobRegistry {
    private final ConcurrentMap<String, String> states =
            new ConcurrentHashMap<String, String>();

    public void register(String jobId) {
        states.putIfAbsent(jobId, "QUEUED");
    }

    public boolean claim(String jobId) {
        return states.replace(jobId, "QUEUED", "RUNNING");
    }

    public boolean complete(String jobId) {
        return states.replace(jobId, "RUNNING", "DONE");
    }

    public boolean cancelQueued(String jobId) {
        return states.remove(jobId, "QUEUED");
    }

    public String stateOf(String jobId) {
        return states.get(jobId);
    }
}
```

The meaning of the operations:

- `register` does not overwrite an existing state.
- `claim` succeeds for only one thread when the mapping is still `QUEUED`.
- `complete` only transitions from `RUNNING` to `DONE`.
- `cancelQueued` removes the job only if it is still queued; it does not remove an already running job.

Update operations for a single key are executed atomically. However, this example only stores simple state; real applications need to handle worker failures, timeouts, retries, job ownership, and durable state storage if jobs must not be lost when the JVM stops.

## 10. Protecting Cleanup From Deleting a Newer Version

A common situation in caches is that thread A reads an entry and performs long processing, during which thread B replaces the entry with a new version. When A finishes, A wants to clean up the entry it had read.

If A calls `remove(key)`, it could delete B's new entry as well. Use `remove(key, expectedValue)` to remove only if the mapping still equals the entry A managed.

```java
final class CacheEntry {
    private final String payload;
    private final long version;

    CacheEntry(String payload, long version) {
        this.payload = payload;
        this.version = version;
    }

    String getPayload() {
        return payload;
    }

    long getVersion() {
        return version;
    }
    // Không override equals: equality mặc định là identity.
}

ConcurrentMap<String, CacheEntry> cache =
        new ConcurrentHashMap<String, CacheEntry>();

CacheEntry mine = new CacheEntry("old-data", 1L);
cache.put("customer-9", mine);

// Một luồng khác cập nhật cache bằng object mới.
cache.put("customer-9", new CacheEntry("new-data", 2L));

// Cleanup của luồng cũ:
boolean removed = cache.remove("customer-9", mine);
System.out.println(removed); // false
```

In the example, `CacheEntry` does not override `equals`, so default equality comparison is equivalent to identity. The new entry is a different object from `mine`, so the old cleanup does not delete the new data.

If the class overrides `equals`, make sure equality includes the necessary version/token. If two different versions are still considered equal, conditional remove may delete a mapping the caller no longer owns.

## 11. Return Values Help Coordinate Threads

You should not ignore the return value of conditional operations. It tells you whether the operation actually won the right to update.

| Method | Return type | Interpretation |
| --- | --- | --- |
| `putIfAbsent` | Previous value or null | Null in ConcurrentHashMap means the caller added the mapping |
| `replace(key, value)` | Previous value or null | Null means there was no mapping to replace |
| `replace(key, old, new)` | boolean | True means the condition matched and replacement succeeded |
| `remove(key, value)` | boolean | True means the condition matched and the mapping was removed |

Example where the caller processes only when claiming succeeds:

```java
if (registry.claim("job-42")) {
    processJob("job-42");
} else {
    // Worker khác đã claim, job không còn ở trạng thái QUEUED,
    // hoặc job không tồn tại.
}
```

A false result is not necessarily a system error. It can be a normal contention outcome: another thread updated first. Distinguish "the condition is no longer true" from "infrastructure encountered an error".

## 12. Atomicity Is Scoped Per Mapping

The `putIfAbsent`, `replace`, and `remove(key, value)` operations make a single conditional mapping update atomic. However, they **do not create a transaction across multiple keys or multiple separate operations**.

Example:

```java
if (map.replace("account-A", "OPEN", "TRANSFERRED")) {
    map.replace("account-B", "OPEN", "TRANSFERRED");
}
```

If the second operation fails, the first mapping has already changed; the map does not roll back automatically. Do not use two replace calls as a multi-account state transfer transaction.

When an invariant spans multiple keys or multiple data structures, an appropriate coordination mechanism is required:

- A shared lock enclosing the entire workflow.
- A single aggregate object updated atomically.
- A transaction at the persistence/database layer.
- Designing intermediate states and a compensation workflow if atomic transactions are not possible.

Additionally, map operations do not make fields inside a mutable value automatically thread-safe. If the map holds an object and multiple threads modify fields of that object simultaneously, separate synchronization or immutable values are still needed.

## 13. Relationship With computeIfAbsent and Modern APIs

Java 8 added methods such as `computeIfAbsent`, `computeIfPresent`, `compute`, and `merge` on Map. With `ConcurrentHashMap`, per-key computation operations have a documented atomicity contract and can be useful when needing to initialize or update a value based on its current value.

Example:

```java
ConcurrentHashMap<String, Config> cache =
        new ConcurrentHashMap<String, Config>();

Config config = cache.computeIfAbsent(
        "service-A",
        key -> loadConfig(key)
);
```

Lambdas require Java 8+. With `ConcurrentHashMap`, the mapping function should not recursively update the same map and should be short, avoiding long blocks because other updates may be affected during computation.

Directional comparison:

| Need | API |
| --- | --- |
| Add only if key is absent, candidate already created | `putIfAbsent` |
| Replace only if mapping currently exists | `replace(key, value)` |
| Replace only if old value still matches | `replace(key, oldValue, newValue)` |
| Remove only if value still matches | `remove(key, value)` |
| Create value when absent using a computation function | `computeIfAbsent` (Java 8+) |
| Recompute value based on current mapping | `compute` or `merge` (Java 8+) |

Java 5 APIs remain useful when the caller already has a value and wants a simple conditional operation. Do not replace `putIfAbsent` with a `get`-then-`put` sequence because that sequence has no atomicity.

## 14. Notes on null and Value Types

`ConcurrentHashMap` does not accept null keys or null values:

```java
ConcurrentMap<String, String> map =
        new ConcurrentHashMap<String, String>();

map.putIfAbsent("key", null); // NullPointerException
map.put(null, "value");       // NullPointerException
```

This prevents a null result from `putIfAbsent` or `replace(key, value)` from being confused with a stored null value.

For other `ConcurrentMap` implementations, read their specific null contract; do not generalize ConcurrentHashMap's rule to all implementations.

If business logic needs to represent "no value", use an explicit state object, such as an enum `MISSING`, `PRESENT`, `DISABLED`, or an appropriate wrapper type. Do not use null as a concurrent state if the implementation does not support it.

## 15. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Using `containsKey` then `put` | Two threads may both see absent and overwrite each other | Use `putIfAbsent` |
| Using `get` then `replace(key, newValue)` | Value may change between read and write | Use `replace(key, oldValue, newValue)` |
| Using `get` then `remove(key)` | May delete a new mapping from another thread | Use `remove(key, expectedValue)` |
| Thinking replace adds a mapping if absent | `replace` does not create a new mapping | Use `putIfAbsent` or `put` depending on the goal |
| Ignoring the return value | Do not know whether the operation succeeded under contention | Check the old value or boolean |
| Thinking compare means identity | Condition uses value equality | Design `equals` or an appropriate version/token |
| Using mutable values and modifying fields unsynchronized | Map is safe, but the inner object still races | Use immutable values or a separate lock |
| Using multiple map operations as a transaction | Only part of the updates may succeed | Use locks, an aggregate, or a transaction |
| Using discard/cleanup without an ownership condition | May delete a mapping created by another thread | Use conditional remove with a token/version |
| Assuming putIfAbsent avoids all duplicate computation | Candidate created before the call may still be created multiple times | Use computeIfAbsent on Java 8+ when appropriate |
| Passing null into ConcurrentHashMap | Throws NullPointerException | Use an explicit state or typed sentinel object |

## 16. Practice Exercises

**Exercise 1 — Contended putIfAbsent.** Create a `ConcurrentHashMap` and start multiple threads calling `putIfAbsent("config", value)` concurrently. Observe that only one value is stored and the remaining threads receive the existing value.

**Exercise 2 — State transition with replace.** Initialize a job in state `QUEUED`. Have multiple workers concurrently call `replace(jobId, "QUEUED", "RUNNING")`. Count how many workers receive `true` and explain why only one worker can claim it.

**Exercise 3 — Comparing two-parameter and three-parameter replace.** Create a scenario where one thread reads the old state, another thread changes the state, and then the first thread updates. Compare the overwrite risk of `replace(key, newValue)` with the condition of `replace(key, oldValue, newValue)`.

**Exercise 4 — Conditional remove.** Have thread A hold an old entry, thread B replace the entry for the same key with a new object, and then A call `remove(key, oldEntry)`. Verify that the new entry still exists and explain the role of `equals`.

**Exercise 5 — Cache initialization.** Write a cache using `putIfAbsent` and measure how many times the candidate creation function is called when multiple threads initialize simultaneously. If using Java 8+, try `computeIfAbsent` and compare.

**Exercise 6 — Atomicity limits.** Simulate a state transition on two keys using two replace calls. Create a case where the first operation succeeds but the second operation fails. Propose a way to protect the multi-key invariant.

## 17. Remember

- `putIfAbsent(key, value)` creates the mapping only when the key does not exist yet; with `ConcurrentHashMap`, a returned null means the call added the mapping.
- `replace(key, value)` replaces only an existing mapping; it does not add a new key.
- `replace(key, oldValue, newValue)` checks the old value and replaces in a single atomic operation, suitable for conditional state transitions.
- `remove(key, value)` removes only when the current mapping still equals the expected value, helping avoid accidentally deleting a newer version.
- Overloads with a conditional value use value equality; design `equals` or a version/token so it accurately reflects ownership and version.
- Atomicity applies to the mapping operation; it does not automatically create multi-key transactions and does not make mutable objects inside the map thread-safe.
- Do not split checking and updating into multiple `get`/`containsKey`/`put`/`remove` calls; use conditional operations directly.
- `computeIfAbsent` (Java 8+) is useful when a value needs to be computed on miss; the Java 5 APIs `putIfAbsent`, `replace`, and `remove(key, value)` remain well-suited for many concurrent scenarios today.
