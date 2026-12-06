# Iteration Order and Null Rules of EnumMap

## 1. The Problem to Understand

`EnumMap<K, V>` is a specialized `Map` when **all keys belong to the same `enum` type**. Provided since Java 5, `EnumMap` remains very useful in modern Java for status-based configuration tables, severity-based messages, role-based processing rules, or mappings between enum values and domain data.

Compared to a general `Map`, `EnumMap` has two important contracts to understand before using it:

1. **Iteration order is determined by the declaration order of enum constants**, not the order of `put()` calls, not alphabetical order, and not dependent on values `V`.
2. **`null` keys are not permitted in the map, whereas `null` values are permitted**. Therefore `get(key) == null` can have two meanings: there is no mapping for the key, or there is a mapping with value `null`.

Both characteristics are behaviors specified by the Java API documentation, not an accident of a particular JDK build. This lesson focuses on reading, testing, and designing code around those contracts.

**Objectives:** After studying this lesson, you will be able to predict the order of `keySet()`, `values()`, and `entrySet()`; distinguish a nonexistent key from a key mapped to `null`; use utility APIs without obscuring the meaning of `null`; and avoid misunderstandings about iteration under concurrent modification.

## 2. Standalone Runnable Example: Out-of-Order Insertion Still Iterates by Declaration

Consider an enum of job processing stages:

```java
import java.util.EnumMap;
import java.util.Map;

enum Stage {
    NEW,
    RUNNING,
    DONE,
    FAILED
}

public final class EnumMapOrderDemo {
    public static void main(String[] args) {
        EnumMap<Stage, String> labels = new EnumMap<>(Stage.class);

        // Cố ý thêm không theo thứ tự khai báo.
        labels.put(Stage.FAILED, "Lỗi");
        labels.put(Stage.DONE, null);
        labels.put(Stage.NEW, "Mới");

        for (Map.Entry<Stage, String> e : labels.entrySet()) {
            System.out.println(e.getKey() + " -> " + e.getValue());
        }
    }
}
```

Output:

```text
NEW -> Mới
DONE -> null
FAILED -> Lỗi
```

Here:

- `Stage.RUNNING` does not appear because **there is no mapping yet** in the map.
- `Stage.DONE` **still appears** even though the key's value is `null`.
- `Stage.FAILED` was added first yet iterated last because it sits at the end of the enum list.
- `EnumMap` contains only **keys that have been mapped**, and does not automatically initialize an entry for every enum constant.

You can save the example in `EnumMapOrderDemo.java`, compile with `javac EnumMapOrderDemo.java`, and run `java EnumMapOrderDemo`.

## 3. How Does `EnumMap` Iteration Order Work?

### 3.1. The Natural Order of Enum Keys Is Declaration Order

Given the definition:

```java
enum Stage {
    NEW,       // ordinal() = 0
    RUNNING,   // ordinal() = 1
    DONE,      // ordinal() = 2
    FAILED     // ordinal() = 3
}
```

Traversals of `EnumMap<Stage, ?>` return entries in the order `NEW`, `RUNNING`, `DONE`, `FAILED` **among the currently present keys**.

For example, if the map only contains `FAILED`, `DONE`, and `NEW`, it iterates in the order `NEW`, `DONE`, `FAILED`, without `RUNNING`.

This order does not change merely because you:

- Add keys in any arbitrary order.
- Update the value of an existing key.
- Map a key to `null`.
- Remove and re-add the same key.

However, if **the declaration order of constants in the enum is changed**, the `EnumMap` iteration order also changes. Therefore, do not use iteration position as a durable business code or commit to an external data format when enum order has not been treated as part of the contract.

### 3.2. Three Collection Views Reflect the Same Key Order

The methods `keySet()`, `values()`, and `entrySet()` are **views backed by the map**; when iterated, they follow the enum key order:

| Method | Result type | Iteration sequence |
| --- | --- | --- |
| `keySet()` | `Set<Stage>` | Present keys, in the declaration order of `Stage` |
| `values()` | `Collection<String>` | Values corresponding to each key in declaration order |
| `entrySet()` | `Set<Map.Entry<Stage, String>>` | Key-value pairs in the declaration order of keys |

For example, with the map in section 2:

```java
System.out.println(labels.keySet());  // [NEW, DONE, FAILED]
System.out.println(labels.values());  // [Mới, null, Lỗi]
System.out.println(labels);           // {NEW=Mới, DONE=null, FAILED=Lỗi}
```

`values()` here is a method of the `Map` interface: it returns **a collection of mapped values**, not `Stage.values()` (the method generated for the enum, returning **an array of all enum constants**).

```java
Stage[] allStages = Stage.values();  // NEW, RUNNING, DONE, FAILED
System.out.println(allStages.length);  // 4
System.out.println(labels.size());     // 3
```

The number of constants in the enum and the actual number of entries in `EnumMap` are two different quantities.

### 3.3. Views Are Live Data, Not Immutable Snapshots

`keySet()`, `values()`, and `entrySet()` reflect subsequent changes to the map. Removing an element through the corresponding view can also remove the mapping in the map.

```java
EnumMap<Stage, Integer> scores = new EnumMap<>(Stage.class);
scores.put(Stage.NEW, 10);

java.util.Set<Stage> keys = scores.keySet();
System.out.println(keys); // [NEW]

scores.put(Stage.DONE, 30);
System.out.println(keys); // [NEW, DONE] - view phản ánh cập nhật

keys.remove(Stage.NEW);
System.out.println(scores.containsKey(Stage.NEW)); // false
```

If you need an entry set **that remains stable while the map continues to change**, make a separate copy:

```java
EnumMap<Stage, Integer> snapshot = new EnumMap<>(scores);
```

The copy separates the mappings from the original map; however, this is a **shallow copy**: mutable value objects can still be shared between the two maps. External synchronization is needed when copying from a map that another thread is writing to.

### 3.4. Comparison with Other Maps

| Structure | Order rule you can rely on | When appropriate |
| --- | --- | --- |
| `EnumMap<Stage, V>` | **Enum constant declaration** order | Lookups by enum key, iterating statuses in natural order |
| `HashMap<Stage, V>` | **No guaranteed iteration order** | General map, when order is not needed |
| `LinkedHashMap<Stage, V>` | Insertion order by default, or access order if configured | When business logic requires insertion/access order |
| `TreeMap<Stage, V>` | Sorted order by comparator or natural order | When sorting by a general rule is needed |
| `EnumSet<Stage>` | Enum declaration order | When only a **set of constants** is needed, without attaching values `V` |

`EnumMap` has a specialized array-based storage structure and is typically compact and efficient for fixed enum key sets; basic operations run in near `O(1)` time per the API contract. Nevertheless, choosing it should be based first on **the right key model and the right ordering semantics**.

## 4. `null` Rules: Keys Are Forbidden, Values Are Allowed

This is the distinction to remember:

- **`null` key:** cannot be inserted into `EnumMap`.
- **`null` value:** can be inserted and stored normally.

Consider:

```java
EnumMap<Stage, String> labels = new EnumMap<>(Stage.class);

labels.put(Stage.NEW, "Mới"); // Hợp lệ
labels.put(Stage.DONE, null); // Hợp lệ

// labels.put(null, "Không rõ"); // Ném NullPointerException
```

According to the `EnumMap` API documentation, **inserting** a `null` key throws `NullPointerException`, whereas **checking or removing** a `null` key is handled normally without throwing an exception solely because the argument is `null`.

| Operation | Typical result | Meaning |
| --- | --- | --- |
| `labels.put(null, "X")` | `NullPointerException` | Inserting a `null` key is not allowed |
| `labels.put(Stage.DONE, null)` | Valid | `null` values are allowed |
| `labels.get(null)` | `null` | No mapping for the `null` key |
| `labels.containsKey(null)` | `false` | No `null` key in the map |
| `labels.remove(null)` | `null` | Nothing to remove |
| `labels.containsValue(null)` | `true` if at least one value is `null` | Searches by value |
| `labels.get(Stage.DONE)` | `null` | Could be the mapping `DONE -> null` |
| `labels.get(Stage.RUNNING)` | `null` | Could be that key `RUNNING` is not yet present |

These behaviors are specific to `EnumMap`. Do not generalize the results of `get(null)` or `remove(null)` to every `Map` implementation.

### 4.1. Two Different Situations Where `get()` Returns `null`

```java
EnumMap<Stage, String> labels = new EnumMap<>(Stage.class);
labels.put(Stage.DONE, null);

System.out.println(labels.get(Stage.DONE));          // null
System.out.println(labels.containsKey(Stage.DONE));  // true

System.out.println(labels.get(Stage.RUNNING));       // null
System.out.println(labels.containsKey(Stage.RUNNING)); // false
```

Looking at `get()` alone, you **cannot distinguish**:

1. The key is in the map, with its value assigned to `null`.
2. The key is not in the map.

Use `containsKey()` when the difference has business meaning:

```java
static String describe(
        EnumMap<Stage, String> labels,
        Stage stage) {

    if (!labels.containsKey(stage)) {
        return "Chưa cấu hình";
    }
    String value = labels.get(stage);
    return value == null ? "Được cấu hình để ẩn" : value;
}
```

Here we are **defining a convention**: no key = not yet configured, key with `null` value = configured to be hidden. This is a valid design example when that distinction truly carries meaning; if both states simply mean “no label”, it is better to keep a single, consistent rule.

### 4.2. `getOrDefault()` Does Not Replace a `null` Value

In `Map`, `getOrDefault(key, fallback)` returns the fallback **when there is no mapping**, not when the mapping's value is `null`.

```java
EnumMap<Stage, String> labels = new EnumMap<>(Stage.class);
labels.put(Stage.DONE, null);

System.out.println(labels.getOrDefault(Stage.DONE, "Mặc định"));
// null: khóa DONE tồn tại và đang được ánh xạ tới null.

System.out.println(labels.getOrDefault(Stage.RUNNING, "Mặc định"));
// Mặc định: khóa RUNNING không tồn tại.
```

If business logic treats both “not yet mapped” and “mapped to `null`” as needing a fallback, handle the returned value explicitly:

```java
String label = labels.get(Stage.DONE);
String visible = label != null ? label : "Mặc định";
```

Note that this approach intentionally **merges** the two states. If you need to distinguish them, use `containsKey()` as in section 4.1.

### 4.3. A `null` Value Is Still a Real Entry

A key mapped to `null`:

- Is counted in `size()`.
- Appears in `keySet()`, `entrySet()`, and in the sequence of `values()`.
- Counts as “key present” when calling `containsKey(key)`.
- Can be removed via `remove(key)` even though `remove` returns `null`.

```java
EnumMap<Stage, String> labels = new EnumMap<>(Stage.class);
labels.put(Stage.DONE, null);

System.out.println(labels.size());                   // 1
System.out.println(labels.entrySet());               // [DONE=null]
System.out.println(labels.containsValue(null));      // true

String removed = labels.remove(Stage.DONE);          // null
System.out.println(removed);                         // null
System.out.println(labels.containsKey(Stage.DONE));   // false
System.out.println(labels.size());                    // 0
```

**Consequence:** `put()` and `remove()` returning `null` is also not enough to infer whether the key previously existed. If you need to distinguish, check `containsKey()` **before** modifying the map.

## 5. Modern APIs Commonly Misunderstood with `null` Values

`Map` methods added in Java 8 still apply to `EnumMap`. Several have special rules when the current value is `null`.

| Method | When key is currently mapped to `null` | Note |
| --- | --- | --- |
| `get(key)` | Returns `null` | Cannot distinguish from an absent key |
| `getOrDefault(key, fallback)` | Returns `null` | Does not use fallback when the key is present |
| `containsKey(key)` | Returns `true` | Used to identify an existing entry |
| `putIfAbsent(key, value)` | Can replace the `null` mapping with `value` | “Absent” here includes a `null` value |
| `computeIfAbsent(key, function)` | Calls the value-producing function because the current mapping is `null` | If the function returns non-null, stores the result |
| `merge(key, nonNullValue, function)` | Treats the current `null` value as absent; sets `nonNullValue` | The value argument passed to `merge` must be non-null |

Example:

```java
EnumMap<Stage, String> labels = new EnumMap<>(Stage.class);
labels.put(Stage.DONE, null);

labels.putIfAbsent(Stage.DONE, "Đã hoàn tất");
System.out.println(labels.get(Stage.DONE)); // Đã hoàn tất

labels.put(Stage.DONE, null);
String value = labels.computeIfAbsent(
        Stage.DONE,
        stage -> "Nhãn tự sinh: " + stage.name()
);
System.out.println(value); // Nhãn tự sinh: DONE
```

These APIs are appropriate when a `null` value means “no usable value yet”. If `null` has a distinct business meaning (such as “notifications disabled”), **do not call `putIfAbsent` or `computeIfAbsent` by default**, as they can overwrite that meaning.

An additional note about creating immutable maps in modern Java:

```java
EnumMap<Stage, String> source = new EnumMap<>(Stage.class);
source.put(Stage.DONE, null);

// Map.copyOf(source); // Ném NullPointerException vì Map.copyOf cấm null value.

// Cho phép đọc một bản sao chứa null qua Map interface:
Map<Stage, String> readOnly =
        java.util.Collections.unmodifiableMap(new EnumMap<>(source));

System.out.println(readOnly.containsKey(Stage.DONE)); // true
System.out.println(readOnly.get(Stage.DONE));         // null
```

`Map.copyOf` (Java 10+) has a **contract forbidding `null` keys and `null` values**, unlike `EnumMap`. If you need a read-only copy that preserves `null` values, wrap an `EnumMap` copy in an unmodifiable wrapper as shown in the example. The wrapper does not make mutable value objects immutable.

## 6. Practical Case: Configuring Notifications by Status

Suppose a system wants to represent three distinct situations when displaying a notification for a status:

- That status has not been configured yet.
- That status has been configured, yet notifications are **intentionally turned off**.
- That status has been configured with a specific message.

You can use `EnumMap<Stage, String>` with the convention:

| Representation | Meaning |
| --- | --- |
| Key absent | Not yet configured |
| Key present and value `null` | Configured, intentionally hidden |
| Key present and non-`null` value | Display the specific message |

Example:

```java
import java.util.EnumMap;
import java.util.Objects;

enum Stage {
    NEW, RUNNING, DONE, FAILED
}

final class StageMessages {
    private final EnumMap<Stage, String> messages =
            new EnumMap<>(Stage.class);

    void setMessage(Stage stage, String message) {
        Objects.requireNonNull(stage, "stage");
        messages.put(stage, message); // Cho phép null: tắt thông báo
    }

    void unset(Stage stage) {
        Objects.requireNonNull(stage, "stage");
        messages.remove(stage); // Xóa cấu hình, khác với put(stage, null)
    }

    String describe(Stage stage) {
        Objects.requireNonNull(stage, "stage");

        if (!messages.containsKey(stage)) {
            return "Chưa cấu hình";
        }
        String message = messages.get(stage);
        return message == null ? "Tắt thông báo" : message;
    }
}
```

```java
StageMessages config = new StageMessages();

config.setMessage(Stage.DONE, null);
config.setMessage(Stage.FAILED, "Xảy ra lỗi");

System.out.println(config.describe(Stage.DONE));    // Tắt thông báo
System.out.println(config.describe(Stage.NEW));     // Chưa cấu hình
System.out.println(config.describe(Stage.FAILED));  // Xảy ra lỗi

config.unset(Stage.DONE);
System.out.println(config.describe(Stage.DONE));    // Chưa cấu hình
```

The important thing is not having the fewest lines of code, but **a readable and verifiable data convention**. For complex systems, instead of using `null` to represent a business state, you can also define an explicit value type (such as a `MessagePolicy` enum, a result record, or a dedicated result type). That approach is especially helpful when more states than “absent/hidden/labeled” are needed.

## 7. Iteration Order When the Map Is Modified During Traversal

The `EnumMap` documentation specifies that iterators provided by `keySet()`, `values()`, and `entrySet()` are **weakly consistent**:

- They **do not throw `ConcurrentModificationException`** merely because the map is modified during iteration.
- They **may or may not reflect** updates that occur while the iterator is active.
- Therefore, **do not rely on a fixed traversal result set if the map is being modified**.

This is a rule about iterators, **not that `EnumMap` is a thread-safe structure**. `EnumMap` is not synchronized. When multiple threads share a map and any thread writes, proper synchronization must be managed.

### 7.1. When Consistent Iteration Is Needed, Make a Copy Within a Protected Scope

If the map is only used on one thread or is not being modified, iterating directly is reasonable:

```java
for (Map.Entry<Stage, String> entry : labels.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

If you want to iterate over a snapshot independent of subsequent changes:

```java
EnumMap<Stage, String> snapshot = new EnumMap<>(labels);
for (Map.Entry<Stage, String> entry : snapshot.entrySet()) {
    System.out.println(entry);
}
```

This example only guarantees a valid copy if the source is not written concurrently during copying, or if copying occurs within a properly synchronized region. Copying an `EnumMap` does not automatically make concurrent reads/writes safe.

### 7.2. Synchronizing Under Multithreaded Access

For a shared map requiring updates from multiple threads, you can use `Collections.synchronizedMap`, yet you must perform **all access** through the wrapper and **explicitly synchronize while iterating over collection views**:

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;

Map<Stage, String> shared = Collections.synchronizedMap(
        new EnumMap<Stage, String>(Stage.class)
);

shared.put(Stage.NEW, "Mới");
shared.put(Stage.DONE, null);

synchronized (shared) {
    for (Map.Entry<Stage, String> entry : shared.entrySet()) {
        System.out.println(entry.getKey() + " = " + entry.getValue());
    }
}
```

Do not let one thread modify the underlying map directly while another thread uses the wrapper, as doing so breaks the synchronization contract. In systems with coordinated multi-step operations, synchronize the entire sequence of operations to preserve consistency, not just individual `get`/`put` calls.

`EnumMap` is appropriate when enum keys are fixed and data operations mainly happen within a clear boundary. If a problem genuinely needs high concurrent access and frequent updates, design a synchronization strategy or choose an appropriate concurrency structure for the requirements rather than relying on “weakly consistent” behavior to skip synchronization.

## 8. Choices and Common Mistakes

| Situation | Recommendation |
| --- | --- |
| Need `Map<Enum, V>` ordered by enum constants | Use `EnumMap` |
| Only need a subset of enum constants, no values | Use `EnumSet` |
| Need insertion order for display | Use a structure with explicit insertion order or sort by a dedicated attribute |
| `null` value has a distinct business meaning | Use `containsKey` to distinguish from an absent key |
| `null` value merely means “no data yet” | Consider avoiding storing `null` and removing the key to simplify |
| Seeing `getOrDefault` and expecting fallback to replace `null` | Wrong: the method only falls back when the key is absent |
| Using `Map.copyOf(enumMap)` when there are null values | Causes `NullPointerException`; choose an appropriate copy/wrapper |
| Iterating a map being modified by another thread | Iterator is weakly consistent, yet the map is not thread-safe; synchronization is needed |
| Relying on iteration order as a long-term ID code | Changing enum order changes iteration order; a separate durable ID is needed |

**Code analysis question:** If an `EnumMap<Stage, Integer>` already has `put(Stage.DONE, null)`, does `size()` increase? Yes. Does `get(Stage.DONE)` differ from `get(Stage.RUNNING)`? Both can be `null`. Only `containsKey` makes the difference clear.

## 9. Self-Check Exercises

Given the enum and map below:

```java
enum Priority { LOW, NORMAL, HIGH, CRITICAL }

EnumMap<Priority, Integer> limits = new EnumMap<>(Priority.class);
limits.put(Priority.CRITICAL, 1);
limits.put(Priority.HIGH, null);
limits.put(Priority.LOW, 10);
```

Try answering before checking the solutions.

1. When iterating `limits.keySet()`, in what order do the three keys appear?
2. In what order does `limits.values()` return values? Is `null` shown?
3. What is `limits.size()`?
4. How do `limits.get(Priority.HIGH)` and `limits.get(Priority.NORMAL)` differ in meaning?
5. What results do `limits.getOrDefault(Priority.HIGH, 100)` and `limits.getOrDefault(Priority.NORMAL, 100)` produce?
6. Do `limits.containsKey(null)` and `limits.put(null, 50)` behave the same way?
7. If `limits.putIfAbsent(Priority.HIGH, 7)` is called, what is `get(Priority.HIGH)` afterward?
8. If the declaration order is reversed to `CRITICAL, HIGH, NORMAL, LOW`, how does iteration order change?

**Answers:**

1. `LOW`, `HIGH`, `CRITICAL`.
2. `10`, `null`, `1`; `null` still appears because `HIGH` has a real entry.
3. `3`, because three keys are mapped.
4. Both return `null`, yet `HIGH` is present (`containsKey` is `true`), whereas `NORMAL` is not yet mapped (`false`).
5. `HIGH` returns `null`; `NORMAL` returns `100`.
6. `containsKey(null)` returns `false`; `put(null, 50)` throws `NullPointerException`.
7. Returns `7`: `putIfAbsent` replaces the `null` value with `7`.
8. The present keys will iterate as `CRITICAL`, `HIGH`, `LOW`.

## 10. Official References and Learning Conclusion

- [Java SE 26 API — `EnumMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/EnumMap.html): official contract on key declaration order, collection views, `null`, and weakly consistent iterators.
- [Java SE 26 API — `Map`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html): semantics of `get`, `containsKey`, `getOrDefault`, `putIfAbsent`, `computeIfAbsent`, `merge`, and `Map.copyOf`.
- [Java SE 26 API — `EnumSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/EnumSet.html): when only a set of enum values is needed rather than a mapping table.

The central takeaways to keep in mind when working with `EnumMap` are **iteration follows enum declaration order** and **never rely solely on `get() == null` to conclude a key is absent when null values are allowed**. Both rules have direct significance in API design, data display, and logic checks in Java applications today.
