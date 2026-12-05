# Creating, Accessing, and Updating EnumMap

## 1. What Problem Does EnumMap Solve?

In Java, `EnumMap<K, V>` is a specialized `Map` implementation when **all keys belong to the same `enum` type**. `EnumMap` has existed since Java 5 and remains useful in modern Java: mapping order statuses to counts, operation permissions to configurations, priority levels to deadlines, or event types to handlers.

Unlike `HashMap`, `EnumMap` knows the entire key domain in advance through the `enum` type. Internally, it uses an array-based structure to store mappings, making it compact with constant-time basic operations. Map iteration always follows **the declaration order of the enum constants**, independent of insertion order.

In the “EnumSet and EnumMap” chapter, remember:

| Need | Suitable type | Example |
| --- | --- | --- |
| Store **a set of enum constants** (present/absent) | `EnumSet<Permission>` | Permissions granted to a role |
| Store **a value corresponding to each enum constant** | `EnumMap<Permission, Boolean>` or `EnumMap<Permission, Rule>` | Which rule is configured for each permission |

If you only need the information “whether a permission is present or not”, `EnumSet` usually expresses the intent better than `EnumMap<Permission, Boolean>`. This lesson focuses on **creating, reading, and modifying mappings with `EnumMap`**.

After this lesson, you will be able to:

- Initialize an empty `EnumMap` or copy from another map and understand the constructor conditions.
- Read mappings with `get`, `getOrDefault`, `containsKey` and distinguish an absent key from a `null` value.
- Add, replace, remove, or accumulatively update using `put`, `replace`, `remove`, `merge`, and `computeIfAbsent`.
- Iterate over mappings in the right order, manage copies, and recognize issues when sharing across multiple threads.

## 2. Defining an Enum and Creating an Empty EnumMap

Suppose a system has order states:

```java
enum OrderState {
    NEW,
    PAID,
    SHIPPING,
    COMPLETED,
    CANCELLED
}
```

We create an `EnumMap` storing the number of orders in each state:

```java
import java.util.EnumMap;

EnumMap<OrderState, Integer> counts =
        new EnumMap<>(OrderState.class);

System.out.println(counts.isEmpty()); // true
System.out.println(counts.size());    // 0
```

`OrderState.class` specifies **the concrete key type** even when the map contains no elements yet. `EnumMap` does not automatically create mappings for all constants: initially, all five states **have no entry yet**. If business requirements want every state to start at `0`, initialize them explicitly:

```java
for (OrderState state : OrderState.values()) {
    counts.put(state, 0);
}

System.out.println(counts.size()); // 5
```

Because mappings were created for all five states, `size()` equals 5. On the initially empty map, however, `get(OrderState.NEW)` returns `null`, rather than automatically returning `0`.

**Syntax note:** `EnumMap` dates from Java 5; the type-inference diamond operator `<>` in the examples is Java 7 syntax. If you need to compile with a Java 5 compiler, write `new EnumMap<OrderState, Integer>(OrderState.class)`. In modern Java, the `<>` notation is shorter and still represents the exact same type.

### 2.1. Important Constructors

| Creation method | When to use | Thing to remember |
| --- | --- | --- |
| `new EnumMap<>(OrderState.class)` | Create a new, initially empty map | Recommended when the key type is known |
| `new EnumMap<>(existingEnumMap)` | Copy an `EnumMap` | Works even when the source map is empty |
| `new EnumMap<>(existingMap)` | Create from another `Map` | If the source is **not an `EnumMap`**, the source must have at least one entry to infer the key type |

Standalone example:

```java
EnumMap<OrderState, String> labels =
        new EnumMap<>(OrderState.class);
labels.put(OrderState.NEW, "Mới tạo");

// Tạo bản sao EnumMap có cùng kiểu khóa.
EnumMap<OrderState, String> copied = new EnumMap<>(labels);
copied.put(OrderState.PAID, "Đã thanh toán");

System.out.println(labels.containsKey(OrderState.PAID)); // false
System.out.println(copied.containsKey(OrderState.PAID)); // true
```

This is a **shallow copy**: the mapping structure is independent, yet the value objects may still be shared if `V` is a mutable reference type.

A common pitfall:

```java
import java.util.HashMap;
import java.util.Map;

Map<OrderState, Integer> empty = new HashMap<>();

// new EnumMap<>(empty);
// Ném IllegalArgumentException khi chạy vì map nguồn rỗng
// và không phải EnumMap; không suy ra được kiểu enum từ dữ liệu.

EnumMap<OrderState, Integer> safe = new EnumMap<>(OrderState.class);
safe.putAll(empty); // an toàn, map vẫn rỗng
```

## 3. Accessing Data in EnumMap

An `EnumMap` implements the `Map<K,V>` interface, so you still use the familiar operations:

```java
EnumMap<OrderState, Integer> counts =
        new EnumMap<>(OrderState.class);
counts.put(OrderState.NEW, 3);
counts.put(OrderState.PAID, 7);

Integer paid = counts.get(OrderState.PAID);  // 7
Integer missing = counts.get(OrderState.COMPLETED); // null
boolean hasNew = counts.containsKey(OrderState.NEW); // true
boolean hasDone = counts.containsKey(OrderState.COMPLETED); // false
boolean hasSeven = counts.containsValue(7); // true

int completed = counts.getOrDefault(OrderState.COMPLETED, 0); // 0
int numberOfMappedStates = counts.size(); // 2, không phải 5
```

The methods have distinct meanings:

| Method | Result |
| --- | --- |
| `get(key)` | Corresponding value, or `null` if there is no mapping |
| `getOrDefault(key, fallback)` | `fallback` when there is no mapping |
| `containsKey(key)` | Whether an entry exists for that key |
| `containsValue(value)` | Whether at least one entry holds the corresponding value |
| `size()`, `isEmpty()` | Current number of entries and whether the map is empty |

### 3.1. `null` Keys and `null` Values Differ

`EnumMap` **does not allow `null` keys**, but **allows `null` values**:

```java
EnumMap<OrderState, String> notes =
        new EnumMap<>(OrderState.class);

notes.put(OrderState.NEW, null); // hợp lệ

System.out.println(notes.get(OrderState.NEW));          // null
System.out.println(notes.containsKey(OrderState.NEW));  // true
System.out.println(notes.containsKey(OrderState.PAID)); // false
System.out.println(notes.get(OrderState.PAID));         // null

// notes.put(null, "unknown"); // ném NullPointerException
```

`get(...)` returns `null` in **two cases**: the key is absent, or the key is present with a `null` value. If the two cases carry different business meanings, you must call `containsKey` to distinguish them.

```java
// Khóa NEW tồn tại với giá trị null:
String newNote = notes.getOrDefault(OrderState.NEW, "Chưa có");
System.out.println(newNote); // null, không phải "Chưa có"

// Khóa PAID không tồn tại:
String paidNote = notes.getOrDefault(OrderState.PAID, "Chưa có");
System.out.println(paidNote); // "Chưa có"
```

While `put(null, value)` throws `NullPointerException`, querying `containsKey(null)` or calling `get(null)` simply produces results consistent with an absent key; do not rely on these calls to validate keys passed into the application. Check for `null` at API boundaries if `null` is invalid input data.

## 4. Adding, Replacing, and Removing Mappings

### 4.1. `put`, `putAll`, `replace`

```java
EnumMap<OrderState, String> labels =
        new EnumMap<>(OrderState.class);

String previous = labels.put(OrderState.NEW, "Mới tạo");
// previous == null: chưa có ánh xạ trước đó

labels.put(OrderState.PAID, "Đã thanh toán");
String old = labels.put(OrderState.NEW, "Đang chờ xử lý");
// old = "Mới tạo"; put đã thay giá trị

boolean replaced = labels.replace(
        OrderState.NEW, "Đang chờ xử lý", "Chờ xác nhận");
// true: chỉ thay khi giá trị hiện tại bằng giá trị dự kiến

String former = labels.replace(OrderState.PAID, "Thanh toán xong");
// former = "Đã thanh toán"
```

`put` inserts or overwrites a value and returns **the previous value**; a previous value of `null` is not sufficient to prove no entry existed previously. `replace(key, value)` replaces only when the key already has a mapping; `replace(key, oldValue, newValue)` replaces only when the value matches `oldValue`.

Merging data from another map:

```java
EnumMap<OrderState, String> incoming =
        new EnumMap<>(OrderState.class);
incoming.put(OrderState.SHIPPING, "Đang giao");
incoming.put(OrderState.NEW, "Vừa tiếp nhận");

labels.putAll(incoming);
// Thêm SHIPPING và ghi đè NEW; những khóa khác giữ nguyên.
```

### 4.2. `remove`, `clear`, `putIfAbsent`

```java
labels.remove(OrderState.CANCELLED); // không có khóa: không thay đổi

boolean removed = labels.remove(
        OrderState.NEW, "Vừa tiếp nhận");
// true nếu khóa hiện có đúng giá trị chỉ định

labels.putIfAbsent(OrderState.COMPLETED, "Hoàn tất");
labels.clear(); // loại bỏ tất cả entry
System.out.println(labels.isEmpty()); // true
```

`putIfAbsent` treats a key mapped to `null` as having no value yet, so it can write a new value for that key. Similarly, `remove(key, value)` helps avoid accidentally deleting when a value has changed from what was expected, though multi-step check-and-update sequences still require proper synchronization under concurrent access.

## 5. Accumulative Updates with merge and compute

Default `Map` methods from Java 8 such as `merge`, `computeIfAbsent`, and `compute` express many update operations concisely. They remain usable with modern `EnumMap`.

### 5.1. Counting Occurrences with `merge`

```java
EnumMap<OrderState, Integer> counts =
        new EnumMap<>(OrderState.class);

counts.merge(OrderState.NEW, 1, Integer::sum);
counts.merge(OrderState.NEW, 1, Integer::sum);
counts.merge(OrderState.PAID, 1, Integer::sum);

System.out.println(counts.get(OrderState.NEW));  // 2
System.out.println(counts.get(OrderState.PAID)); // 1
```

`merge(key, incoming, remappingFunction)` works as follows:

1. If the key has no mapping yet or is mapped to `null`, write `incoming` (the `incoming` parameter must be non-`null`).
2. If a non-`null` value already exists, invoke the remapping function with `(oldValue, incoming)` and write the result.
3. If the remapping function returns `null`, remove the mapping for that key.

For very large counters, `int` addition can overflow. You can use `Math::addExact` to detect overflow via `ArithmeticException`, or choose `Long` when a wider value range is needed.

```java
counts.merge(OrderState.NEW, 1, Math::addExact);
```

### 5.2. On-Demand Initialization with `computeIfAbsent`

Example of grouping order IDs by state:

```java
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.List;

EnumMap<OrderState, List<String>> idsByState =
        new EnumMap<>(OrderState.class);

idsByState.computeIfAbsent(
        OrderState.PAID, state -> new ArrayList<>()
).add("ORD-101");

idsByState.computeIfAbsent(
        OrderState.PAID, state -> new ArrayList<>()
).add("ORD-102");

System.out.println(idsByState.get(OrderState.PAID));
// [ORD-101, ORD-102]
```

The function creating the new list is only invoked if the key currently **has no non-`null` value**. If the function returns `null`, `computeIfAbsent` does not record a new value.

### 5.3. `compute` and `null` Return Values

```java
counts.compute(OrderState.PAID, (state, oldCount) ->
        oldCount == null ? 1 : oldCount + 1);
```

`compute` allows updating even when the key is absent; `oldCount` is `null` in that case. If the computation function returns `null`, the entry is removed (if present). Do not use `compute` when the update function has side effects that are hard to undo or when the case of a `null` old value has not been explicitly handled.

## 6. Iterating EnumMap and Understanding Order

`EnumMap` iterates over keys in **declaration order in the `enum` type**, even when entries are inserted in a different order.

```java
EnumMap<OrderState, String> captions =
        new EnumMap<>(OrderState.class);

captions.put(OrderState.COMPLETED, "Hoàn thành");
captions.put(OrderState.NEW, "Mới");
captions.put(OrderState.SHIPPING, "Đang giao");

for (OrderState state : captions.keySet()) {
    System.out.println(state);
}
// NEW
// SHIPPING
// COMPLETED
```

`entrySet()` is suitable when you need **both key and value**:

```java
for (java.util.Map.Entry<OrderState, String> entry
        : captions.entrySet()) {
    System.out.println(entry.getKey() + " -> " + entry.getValue());
}
```

The `keySet()`, `values()`, and `entrySet()` methods return **views backed by the original map**, not separate copies. Removing through a view can affect the map; adding/removing entries in the map also affects the contents observed through the view.

The iterator of `EnumMap` is **weakly consistent**: if the map changes during iteration, the iterator does not throw `ConcurrentModificationException`, yet **it does not guarantee to reflect those changes completely or consistently**. Avoid mutating data while iterating when logic requires fixed results; make a copy before iterating or redesign the update flow.

Do not use `ordinal()` as a durable storage key or in external APIs. Constant positions can change when editing source code; `EnumMap` iteration order also changes with the new declaration order.

## 7. Complete Application Example: Counting Order States

Here is a standalone Java class that can be saved as `OrderStateCounter.java`. The class uses `EnumMap` to store counts by state, validate input, accumulate totals, and provide a read-only snapshot.

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;
import java.util.Objects;

public final class OrderStateCounter {
    public enum OrderState {
        NEW, PAID, SHIPPING, COMPLETED, CANCELLED
    }

    private final EnumMap<OrderState, Integer> counts =
            new EnumMap<>(OrderState.class);

    public void record(OrderState state) {
        Objects.requireNonNull(state, "state");
        // Phát hiện tràn số thay vì cộng int rồi âm thầm quay vòng.
        counts.merge(state, 1, Math::addExact);
    }

    public int countOf(OrderState state) {
        Objects.requireNonNull(state, "state");
        return counts.getOrDefault(state, 0);
    }

    public Map<OrderState, Integer> snapshot() {
        // Sao chép trước khi cung cấp view chỉ đọc.
        return Collections.unmodifiableMap(new EnumMap<>(counts));
    }

    public static void main(String[] args) {
        OrderStateCounter counter = new OrderStateCounter();
        counter.record(OrderState.PAID);
        counter.record(OrderState.NEW);
        counter.record(OrderState.PAID);

        System.out.println(counter.countOf(OrderState.PAID)); // 2
        System.out.println(counter.countOf(OrderState.SHIPPING)); // 0
        System.out.println(counter.snapshot()); // {NEW=1, PAID=2}
    }
}
```

Key points of the example:

- Reading a state that has never occurred returns `0` via `getOrDefault`, without creating a new entry.
- `merge` performs the accumulative addition; `Math.addExact` helps detect counter overflow past the `int` range.
- `snapshot()` copies the data before wrapping with `Collections.unmodifiableMap`. Subsequent changes to `counts` do not alter the returned snapshot.
- Because `Integer` is immutable, the snapshot is meaningfully stable for this example. With mutable value types, an `EnumMap` copy is still a shallow copy.
- The example above assumes a single thread or external synchronization wrapping it. `EnumMap` does not guarantee safety on its own when multiple threads update it concurrently.

## 8. Concurrency, Copying, and Shared Data

`EnumMap` **is not a thread-safe structure**. When multiple threads access it and at least one thread writes, external synchronization or a solution matching your concurrency design is needed.

Example creating a synchronized wrapper:

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;

Map<OrderState, Integer> shared = Collections.synchronizedMap(
        new EnumMap<OrderState, Integer>(OrderState.class));
```

The synchronized wrapper provides synchronized operations per its contract. If an application operation involves **multiple steps** (such as reading then deciding an update) or needs stable iteration, you must synchronize manually on the wrapper itself for the entire block:

```java
synchronized (shared) {
    int previous = shared.getOrDefault(OrderState.NEW, 0);
    shared.put(OrderState.NEW, Math.addExact(previous, 1));
}

synchronized (shared) {
    for (Map.Entry<OrderState, Integer> entry : shared.entrySet()) {
        System.out.println(entry);
    }
}
```

Do not treat the weakly consistent iterator property as a thread-safety guarantee. If parallel processing is a primary requirement, a dedicated concurrent counter design or a structure like `ConcurrentHashMap<EnumKey, ...>` may be more suitable; the specific choice depends on atomicity and update frequency.

For read-only data, you can use a dedicated copy:

```java
EnumMap<OrderState, Integer> copy = new EnumMap<>(counts);
Map<OrderState, Integer> readOnly =
        Collections.unmodifiableMap(new EnumMap<>(counts));
```

`Collections.unmodifiableMap` returns **a view that disallows modification through the view**, while `new EnumMap<>(counts)` creates an independent mapping structure. Combining the two steps gives the application a read-only mapping snapshot. Do not treat it as a deep copy if `V` holds mutable objects.

## 9. Common Mistakes

| Mistake | Why it is wrong or error-prone | How to handle |
| --- | --- | --- |
| Thinking `new EnumMap<>(Type.class)` automatically has entries for every constant | The constructor creates an empty map | Initialize default values yourself if needed |
| Creating from an ordinary empty `Map` | Cannot infer enum type, throws `IllegalArgumentException` | Use the constructor with `Type.class`, then `putAll` |
| Calling `get` and immediately unboxing | Value may be `null` due to missing key or stored `null` | Check `containsKey`/`null` or use an appropriate default value |
| Thinking `getOrDefault` replaces any `null` value | The method only returns the default when **there is no mapping** | Distinguish “missing key” from “`null` value” |
| Using a `null` key with `put` | `EnumMap` forbids `null` keys | Validate input before writing |
| Assuming insertion order is preserved | `EnumMap` follows enum constant declaration order | Iterate in enum order; if insertion order is needed, choose another structure |
| Treating `keySet()` or `entrySet()` as copies | They are views backed by the map | Create `new EnumMap<>(map)` when a copy is needed |
| Updating from multiple threads without synchronization | `EnumMap` is not thread-safe | Design synchronization or choose a concurrent structure |

In large applications, APIs should return `Map<OrderState, V>` when callers only need `Map` operations, while storing internally with `EnumMap`. This preserves the benefits of the specialized structure without coupling every component to the implementation.

## 10. Self-Check Exercises

### Exercise 1: Predict the Output

```java
enum Level { LOW, MEDIUM, HIGH }

EnumMap<Level, Integer> limits = new EnumMap<>(Level.class);
limits.put(Level.HIGH, 90);
limits.put(Level.LOW, 10);
limits.put(Level.MEDIUM, null);

System.out.println(limits.size());
System.out.println(limits.getOrDefault(Level.MEDIUM, 20));
System.out.println(limits.containsKey(Level.MEDIUM));

for (Level level : limits.keySet()) {
    System.out.println(level);
}
```

**Answer:** `size() == 3`; `getOrDefault(MEDIUM, 20)` returns `null`, because there is an entry with value `null`; `containsKey(MEDIUM)` is `true`. The keys are printed in the order `LOW`, `MEDIUM`, `HIGH`.

### Exercise 2: Copying an Empty Map

Suppose `Map<Level, Integer> input = new HashMap<>();` and `input` is empty. Is the statement `new EnumMap<>(input)` valid?

**Answer:** The syntax compiles, yet the constructor throws `IllegalArgumentException` at runtime because an empty `Map` that is not an `EnumMap` does not provide enough key-type information. Write `EnumMap<Level, Integer> output = new EnumMap<>(Level.class);` and then `output.putAll(input);`.

### Exercise 3: Updating Counters

Build an `EnumMap<Level, Integer>` counting how many times each `Level` is received. When `HIGH` is received three times and `LOW` once, the expected output is `{LOW=1, HIGH=3}` when printing the map.

**Suggested solution:**

```java
EnumMap<Level, Integer> frequencies = new EnumMap<>(Level.class);
frequencies.merge(Level.HIGH, 1, Integer::sum);
frequencies.merge(Level.LOW, 1, Integer::sum);
frequencies.merge(Level.HIGH, 1, Integer::sum);
frequencies.merge(Level.HIGH, 1, Integer::sum);

System.out.println(frequencies); // {LOW=1, HIGH=3}
```

If you later want to return an unmodifiable snapshot, use `Collections.unmodifiableMap(new EnumMap<>(frequencies))`.

## 11. References

- [Oracle Java SE 25 API — EnumMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html): constructors, iteration order, `null` rules, iteration, and synchronization.
- [Oracle Java SE 25 API — Map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): contracts for `getOrDefault`, `merge`, `compute`, `computeIfAbsent`, `putIfAbsent`.
- [Oracle Java SE 25 API — Collections](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html): `synchronizedMap` and `unmodifiableMap`.

**Key takeaway:** When keys are an `enum` and each key is associated with a value, `EnumMap` is usually a clear, compact, and efficient choice. To use it properly, distinguish an empty map from initialized keys, a `null` value from an absent key, and an independent copy from a view of the original map.
