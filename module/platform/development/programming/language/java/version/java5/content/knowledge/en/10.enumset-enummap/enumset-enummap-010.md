# Performance Characteristics and Choosing EnumMap over General Maps

When the keys of a mapping table are constants of an `enum` type, Java provides `EnumMap<K, V>` to represent that finite key set. `EnumMap` originated in Java 5 alongside `enum`, generics, and `EnumSet`, yet remains useful in modern Java for storing status-based configurations, mapping handler codes, aggregating results, authorization rules, or messages by event type.

For example, a job-processing system has only four states: `QUEUED`, `RUNNING`, `SUCCEEDED`, and `FAILED`. If you need to store the number of jobs for each state, `EnumMap<JobState, Integer>` is usually a more natural candidate than `HashMap<JobState, Integer>`. Even so, the choice should be based on **key domain, iteration order, memory cost, update patterns, and concurrency requirements**, rather than assuming `EnumMap` is always faster and smaller.

## 1. Core Difference: A Pre-Known Key Domain

`EnumMap<K, V>` only accepts keys belonging to **one specific enum type**. Meanwhile, `HashMap<K, V>` accepts any reference key type matching its generic parameter, such as `String`, `UUID`, `Long`, or an `enum` type itself.

```java
import java.util.EnumMap;
import java.util.HashMap;
import java.util.Map;

enum JobState {
    QUEUED, RUNNING, SUCCEEDED, FAILED
}

Map<JobState, Integer> byState = new EnumMap<>(JobState.class);
Map<JobState, Integer> byStateHash = new HashMap<>();

byState.put(JobState.QUEUED, 12);
byStateHash.put(JobState.QUEUED, 12);
```

Both variables share the `Map<JobState, Integer>` contract, so both support `put`, `get`, `containsKey`, `entrySet`, `merge`, and other `Map` operations. The difference lies in **the implementation** and specific guarantees:

- `EnumMap` knows the enum type upon creation, contains only keys of that type, and iterates keys in **enum declaration order**.
- `HashMap` uses a hash table, does not guarantee iteration order, and does not restrict its implementation to enum keys.
- Both support compile-time type checking when using generics. Do not assume only `EnumMap` provides type safety.

The class name is `EnumMap`, yet it is **not** an `EnumSet`. `EnumSet<E>` represents a **set of enum constants**; `EnumMap<K, V>` represents an **enum constant → value** relationship. If you only need to know which statuses are permitted, `EnumSet` is usually preferred; if you need to attach data to each status, use `EnumMap`.

## 2. Execution and Memory Costs

The Java SE documentation describes `EnumMap` as using an **internal array** to store mappings from enum constants to values. Because the enum key domain is fixed, the structure can locate the corresponding slot very efficiently, without needing node structures and hash buckets like `HashMap`.

Let:

- **`U`**: total number of constants declared in the enum type.
- **`n`**: number of keys actually present in the map, with `0 ≤ n ≤ U`.
- **`C`**: number of buckets (table capacity) currently allocated by a `HashMap`.

| Criterion | `EnumMap` | `HashMap` |
| --- | --- | --- |
| `get`, `put`, `remove` | **O(1)** time for basic operations | Expected **O(1)** under reasonable hash distribution; no constant-time guarantee for every situation |
| Storage structure | Array tied to the entire enum domain, with base cost proportional to **`U`** | Bucket table and entries, cost depending on **`C`** and **`n`** |
| Adding a new key | Only adds a mapping for an existing enum constant | May need to resize and rehash the table when the load threshold is exceeded |
| Iterating the whole map | Iterates in enum order, may inspect slots not yet holding mappings; depends on **`U`** | Per `HashMap` documentation, iteration cost is proportional to **`C + n`** |
| Memory when many maps coexist | Usually compact when the enum is small to medium | Incurs hash table and entry overhead |
| When `U` is large yet `n` is very small | Still accounts for the array representing the entire key domain | Can be more economical in some sparse cases; measure on the actual workload |

**Reading the table properly:** `O(1)` describes complexity with respect to element count, not that an operation always takes an exact fixed number of nanoseconds. Actual cost also depends on the JDK, JVM, map allocation frequency, enum size, value types, CPU cache, GC, and access patterns. Java documentation also only states that `EnumMap` is *likely* to be faster than `HashMap` for basic operations; it is not a guarantee for every program.

### Two Cases Illustrating Memory Cost

**Case A — small enum, many mapping tables:** an application has 6 states and creates thousands of configuration objects, each holding a `Map<Status, Handler>`. The internal array of `EnumMap` typically reduces overhead compared to thousands of separate hash tables.

**Case B — very large enum, each map holding only 1–2 keys:** if an enum has thousands of constants yet each record only uses a few states, the structural cost across the entire enum domain may become less attractive. `HashMap` may use less memory in some configurations. This is **a reason to measure**, not a rule that sparse maps should always use `HashMap`.

Values `V` such as `String`, lists, or domain objects have their own memory cost; replacing `HashMap` with `EnumMap` does not make them automatically smaller. If using `Integer` as the value for counting, boxing overhead may also occur when updating values.

## 3. Iteration Order: A Functional Advantage, Not Just Performance

The order of entries in `EnumMap` follows **enum constant declaration order**, regardless of `put` order:

```java
import java.util.EnumMap;
import java.util.Map;

enum JobState {
    QUEUED, RUNNING, SUCCEEDED, FAILED
}

Map<JobState, String> labels = new EnumMap<>(JobState.class);
labels.put(JobState.FAILED, "Lỗi");
labels.put(JobState.QUEUED, "Chờ xử lý");
labels.put(JobState.SUCCEEDED, "Hoàn tất");

for (Map.Entry<JobState, String> entry : labels.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

Output:

```text
QUEUED: Chờ xử lý
SUCCEEDED: Hoàn tất
FAILED: Lỗi
```

`RUNNING` does not appear because it has no mapping yet. Do not confuse this order with **insertion order**: `FAILED` was added first, yet is still iterated after `QUEUED` and `SUCCEEDED`.

If insertion order is needed, `LinkedHashMap` is usually more suitable. If custom sorted order based on a `Comparator` is needed, consider `TreeMap`. `HashMap` promises no specific iteration order, even when output appears stable in a given run.

Note: changing the declaration position of constants in source code changes `EnumMap` iteration order. If that order is a business contract, treat reordering the enum as an observable behavioral change.

## 4. Comparison with Other Map Choices

| Implementation | Key domain | Iteration order | Suitable situation |
| --- | --- | --- | --- |
| **`EnumMap`** | One enum type | Enum declaration order | Mapping by status, event type, permission, or fixed classification code |
| **`HashMap`** | Any suitable key type | No guarantee | Dynamic keys such as IDs, strings, objects; or when order is unneeded |
| **`LinkedHashMap`** | General keys | Usually insertion order | Preserving user input order or configuration order |
| **`TreeMap`** | Keys with natural order or comparator | Sorted order | Needing range/neighbor key queries, or custom sorted order |
| **`ConcurrentHashMap`** | General keys | No guarantee | Multiple threads reading and updating concurrently, needing a concurrent map contract |

Each option has different costs. `LinkedHashMap` must maintain linked structures for ordering; `TreeMap` typically has **O(log n)** lookup/insert/delete operations; `ConcurrentHashMap` has mechanisms supporting concurrent access yet does not inherently carry enum ordering.

To choose quickly, ask these questions in order:

1. **Do all keys belong to the same enum type?** If not, `EnumMap` does not fit the data model.
2. **Do you need to store a value per constant?** If you only need a set of constants, consider `EnumSet`.
3. **Do you need to preserve insertion order or custom sorting?** If so, choose an implementation with the corresponding ordering contract.
4. **Will the map be modified concurrently by multiple threads?** If so, choose an appropriate synchronization strategy or concurrent structure.
5. **What are the constant count `U`, entry count `n`, and number of maps created?** If cost differences matter, verify with appropriate measurements.

When keys are an enum, declaration order is wanted, and there are no special concurrent update requirements, **`EnumMap` is usually the first choice to try**.

## 5. Writing Maintainable Application Code

Declare variables or parameters with the `Map` interface when the rest of the program only needs the `Map` contract. Choose `EnumMap` at object instantiation:

```java
import java.util.EnumMap;
import java.util.Map;

enum JobState {
    QUEUED, RUNNING, SUCCEEDED, FAILED
}

class JobStatistics {
    private final Map<JobState, Integer> counts =
            new EnumMap<>(JobState.class);

    public void record(JobState state) {
        counts.merge(state, 1, Integer::sum);
    }

    public int count(JobState state) {
        return counts.getOrDefault(state, 0);
    }
}
```

`Map.merge` and `Map.getOrDefault` appeared in Java 8 and continue to be used in modern Java. The example above illustrates a clean API in **a single-threaded or externally synchronized context**; `merge` on `EnumMap` does not automatically become an atomic update across multiple threads.

When you need to create an empty map, specify the enum class explicitly with `new EnumMap<>(JobState.class)`. You can copy from an existing `EnumMap`, yet **`new EnumMap<>(someMap)` will throw `IllegalArgumentException` if `someMap` is an empty map that is not an `EnumMap`**, because the key type cannot be inferred.

```java
Map<JobState, Integer> empty = new java.util.HashMap<>();

// new EnumMap<>(empty); // IllegalArgumentException khi chạy
Map<JobState, Integer> safeCopy = new EnumMap<>(JobState.class);
safeCopy.putAll(empty);
```

Do not manually manage arrays indexed by `state.ordinal()` to replace `EnumMap`. Ordinal numbers can change when enum constants are added or reordered; depending directly on `ordinal()` makes code fragile, especially if ordinals are persisted as long-lived data. `EnumMap` already encapsulates that detail behind the appropriate API.

## 6. Error-Prone Differences

### 6.1. `null`: Keys and Values Have Different Rules

`EnumMap` **does not allow `null` keys**, yet **allows `null` values**:

```java
Map<JobState, String> errors = new EnumMap<>(JobState.class);

errors.put(JobState.FAILED, null);     // Hợp lệ
System.out.println(errors.get(JobState.FAILED));         // null
System.out.println(errors.containsKey(JobState.FAILED)); // true
System.out.println(errors.containsKey(null));            // false

// errors.put(null, "Không rõ"); // NullPointerException
```

`get` returning `null` can mean “no mapping” or “mapped to `null`”. When you need to distinguish them, use `containsKey`. Note that `getOrDefault` also returns `null` when an entry is present with a `null` value. `HashMap` allows both one `null` key and `null` values, so substituting between the two implementations requires checking the data contract.

### 6.2. Enum Declaration Order Differs from Custom Business Order

`EnumMap` has no `Comparator` parameter. If a report wants to prioritize `FAILED` before `RUNNING` even though the enum declares the opposite, sort the output explicitly or use a comparator-ordered structure. Do not alter enum order merely to format one report if that change impacts other places.

### 6.3. Weakly Consistent Iterators Do Not Mean Thread-Safe

The iterator of `EnumMap` is **weakly consistent**: it does not throw `ConcurrentModificationException` and may or may not see changes made during iteration. This is an iterator property, **not meaning** the map supports safe multithreaded updates.

If multiple threads read/write an `EnumMap` concurrently, external synchronization or redesigning data ownership is required. With `Collections.synchronizedMap`, iterating over collection views still requires holding the same synchronization lock:

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;

Map<JobState, Integer> shared =
        Collections.synchronizedMap(new EnumMap<>(JobState.class));

shared.put(JobState.QUEUED, 5);

synchronized (shared) {
    for (Map.Entry<JobState, Integer> entry : shared.entrySet()) {
        System.out.println(entry.getKey() + "=" + entry.getValue());
    }
}
```

If concurrent write access is a frequent requirement, consider `ConcurrentHashMap<JobState, V>`, while accepting the cost and differences in iteration order and `null` handling. For high-frequency statistics updates, a design using atomic counters may be more suitable; do not choose a structure solely because a single `get` is fast.

### 6.4. Read-Only Maps and Iteration Order

`Collections.unmodifiableMap(enumMap)` creates a *view* that disallows modification through that view and still relies on the underlying `EnumMap` iteration order. If a reference to the original map remains and is modified, the view's contents also change. When an independent snapshot is needed:

```java
Map<JobState, Integer> mutable = new EnumMap<>(JobState.class);
mutable.put(JobState.QUEUED, 5);

Map<JobState, Integer> snapshot =
        Collections.unmodifiableMap(new EnumMap<>(mutable));
```

With `Map.copyOf` (Java 10+), do not assume the resulting map preserves enum order: unmodifiable maps created by this factory **do not guarantee iteration order**. `Map.copyOf` also rejects `null` keys/values. If preserving order is a business requirement, choose a snapshot mechanism with a clear contract.

## 7. When Is the Performance Benefit Worth Measuring?

With a few dozen entries and a small number of maps, prioritize **readability, data contracts, and correctness**. Only invest in detailed benchmarking if the map sits on a hot execution path, is allocated very frequently, or accounts for a significant portion of memory.

A meaningful benchmark should:

1. Use **the same enum type, the same entry set, and the same access pattern** for `EnumMap` and the alternative.
2. Separate **map creation cost** from **`get`/`put` cost**; a read-heavy, write-rare application has different needs from one continuously creating maps.
3. Test both **dense** (`n` close to `U`) and **sparse** (`n` much smaller than `U`) scenarios, if they occur in real data.
4. Measure **throughput/latency**, allocation counts, and retained memory. If microbenchmarking is needed, use JMH and avoid drawing conclusions from a naive timing loop.
5. Repeat on the actual JDK and JVM configuration the system runs in, then cross-check with an application profiler.

Do not cite ratios like “EnumMap is X times faster than HashMap” without measurement results for the specific workload. Structural differences are a basis for **forming hypotheses**, not quantitative conclusions.

## 8. Practical Selection Scenarios

| Problem | Suggested choice | Explanation |
| --- | --- | --- |
| Timeout configuration per `RequestType` (enum) | `EnumMap<RequestType, Duration>` | Fixed key domain, fast lookup, stable declaration-order iteration |
| Statuses that have access permissions | `EnumSet<Permission>` | Stores only an enum set, no value needed |
| Looking up users by `UUID` | `HashMap<UUID, User>` | Keys are not an enum |
| Exporting configuration in exact user-input order | `LinkedHashMap` | Insertion order matters more than enum order |
| Processing keys by ranges with a comparator | `TreeMap` | Provides ordering relationships and navigable operations |
| Threads concurrently updating a shared mapping table | `ConcurrentHashMap` or an appropriate synchronization design | `EnumMap` by itself is not safe under concurrent writes |
| Huge enum, each map holding only 1–2 keys, millions of maps created | Measure `EnumMap` and `HashMap` before deciding | Structural cost across the whole enum domain may be significant |

**Practical rule of thumb:** When keys belong to **one enum type**, you want to store **a value per constant**, and you do not need insertion order or special concurrent updates, start with `EnumMap`. Only switch to another map when behavioral contracts, concurrency needs, or real measurements show it is necessary.

## References

- [Java SE 25 — `EnumMap` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html): structure, complexity, ordering, `null`, iterators, and synchronization.
- [Java SE 25 — `HashMap` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashMap.html): hash table structure, iteration cost, capacity, and load factor.
- [Java SE 25 — `LinkedHashMap` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashMap.html): link-based iteration order.
- [Java SE 25 — `Map` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): `Map` contract and unmodifiable maps.
