# Purpose and Key Type Constraints of EnumMap

## 1. When Is EnumMap Needed?

Suppose a request-processing system has four statuses: `DRAFT`, `REVIEW`, `APPROVED`, and `REJECTED`. Each status needs its own configuration, such as a maximum processing deadline (SLA) in hours. We could use `if/else` or `switch`, but when the main task is **storing and looking up data by status**, a mapping table is usually easier to update and use:

```text
DRAFT     -> 24 giờ
REVIEW    ->  8 giờ
APPROVED  ->  0 giờ
REJECTED  ->  4 giờ
```

In Java, `EnumMap` is designed specifically for that situation: **keys are constants of the same `enum` type, while values can be any suitable reference type**.

`EnumMap` was introduced with Java 5 and remains a useful choice in modern Java. It combines the type safety of `enum` with the familiar `Map` interface, convenient for mapping statuses to policies, configurations, messages, actions, or statistical data.

This is part of the **EnumSet and EnumMap** chapter in the `JAVA_VERSION_JAVA5` module. The focus of the lesson is its purpose, **key type** constraints, and usage patterns still applicable in Java applications today.

## 2. What Is EnumMap?

`java.util.EnumMap` is an implementation of the `Map` interface, with the generic type declaration:

```java
public class EnumMap<K extends Enum<K>, V> extends AbstractMap<K, V>
```

There are two type parameters:

| Component | Meaning | Example |
| --- | --- | --- |
| `K` | Key type; must be a specific `enum` type | `OrderStatus`, `Priority`, `DayOfWeek` |
| `V` | Value type; can be any suitable reference type | `String`, `Integer`, `Duration`, `Policy` |
| `K extends Enum<K>` | Compile-time constraint: keys belong to an enum type | Accepts `EnumMap<OrderStatus, String>`; rejects `EnumMap<String, String>` |

Example:

```java
enum OrderStatus {
    NEW, PAID, SHIPPED, COMPLETED, CANCELLED
}

EnumMap<OrderStatus, String> labels = new EnumMap<>(OrderStatus.class);
labels.put(OrderStatus.NEW, "Mới tạo");
labels.put(OrderStatus.PAID, "Đã thanh toán");

System.out.println(labels.get(OrderStatus.PAID)); // Đã thanh toán
```

Notable differences:

- `HashMap<K, V>` can use many kinds of keys, as long as they satisfy `equals()` and `hashCode()` requirements.
- `EnumMap<K, V>` is dedicated to **a predefined finite key set**: the constants of one `enum` type.
- `EnumMap` is still a regular `Map` to calling code: supporting `put`, `get`, `remove`, `containsKey`, `entrySet`, `computeIfAbsent`, and other operations per the `Map` contract.

In JDK implementations, `EnumMap` can use enum constant positions to store data very compactly. Developers **do not need and should not** manually use `ordinal()` as numeric keys instead of enum constants. Passing enum-typed keys directly is more readable and avoids bugs caused by changing declaration order.

## 3. Core Rule: All Keys Must Belong to the Same Enum Type

This is the most important property when choosing `EnumMap`.

```java
enum Priority {
    LOW, MEDIUM, HIGH
}

enum Status {
    OPEN, CLOSED
}

EnumMap<Priority, String> messages = new EnumMap<>(Priority.class);
messages.put(Priority.HIGH, "Xử lý ngay");

// Không biên dịch được: Status.CLOSED không phải Priority.
// messages.put(Status.CLOSED, "Đã đóng");

// Không biên dịch được: String không thỏa K extends Enum<K>.
// EnumMap<String, String> invalid = new EnumMap<>(String.class);
```

### 3.1. Why Must the Key Type Be Uniform?

The constants `LOW`, `MEDIUM`, and `HIGH` belong to **the same type** `Priority`. Because the value set and declaration order are known, `EnumMap` can organize data efficiently around that enum type.

An `EnumMap<Priority, String>` cannot simultaneously hold `Priority.HIGH` and `Status.CLOSED`. The key type of the map is not “any enum constant”, but **one specific enum type**. The `K extends Enum<K>` bound lets the compiler catch most wrong-key mistakes before the application runs.

### 3.2. Compile-Time Constraints and Runtime Checks

Generic checks prevent wrong-typed `put` calls when using `EnumMap<Priority, String>` properly. However, Java has *type erasure* and one may encounter code using a *raw type* or unsafe casts. In such cases, `EnumMap` itself still validates the key on insertion operations.

Cautionary example:

```java
EnumMap<Priority, String> safe = new EnumMap<>(Priority.class);

// Không nên dùng raw type: bỏ qua bảo vệ của generic.
// EnumMap raw = safe;
// raw.put(Status.OPEN, "Sai kiểu"); // ClassCastException khi chạy
```

In modern application code, always declare full type parameters and avoid raw types. `EnumMap` is not a map that can hold a mixture of arbitrary `enum` types.

### 3.3. The Value Type Is Not Restricted to Enum

Only `K` is subject to the enum constraint; `V` can be any suitable reference type:

```java
EnumMap<Priority, Integer> retryLimit = new EnumMap<>(Priority.class);
EnumMap<Priority, String> displayName = new EnumMap<>(Priority.class);
EnumMap<Priority, Boolean> requiresApproval = new EnumMap<>(Priority.class);
```

For numeric or boolean values, Java performs boxing to store `Integer` and `Boolean` in the map. The value type can be a record, configuration class, or domain object when the data is more complex.

## 4. Initialization and Why the Enum Class Must Be Known

The most common and clearest way is passing the key type's `Class` object to the constructor:

```java
EnumMap<Priority, Integer> map = new EnumMap<>(Priority.class);
```

When newly created, `map` may be **empty**, yet it already knows the valid key set is the constants of `Priority`. This is a major advantage of the constructor taking `Class<K>`.

| Way to initialize | When to use | Note |
| --- | --- | --- |
| `new EnumMap<>(Priority.class)` | Create a new map from scratch | Works even when the map is initially empty |
| `new EnumMap<>(existingEnumMap)` | Copy an `EnumMap` | Preserves the enum key type even when the source is empty |
| `new EnumMap<>(existingMap)` | Convert from another `Map` with enum keys | If the source is not an `EnumMap`, at least one entry is needed to determine the enum type |

Copy example:

```java
EnumMap<Priority, Integer> original = new EnumMap<>(Priority.class);
original.put(Priority.LOW, 3);
original.put(Priority.HIGH, 1);

EnumMap<Priority, Integer> copy = new EnumMap<>(original);
copy.put(Priority.MEDIUM, 2);

// original vẫn không có khóa MEDIUM.
System.out.println(original.containsKey(Priority.MEDIUM)); // false
System.out.println(copy.containsKey(Priority.MEDIUM));     // true
```

This is a **shallow copy**: the mapping structure is copied, but if values are mutable objects, the maps can still reference the same value objects.

Be careful when copying from an ordinary `Map` that is currently empty:

```java
Map<Priority, Integer> empty = new HashMap<>();

// Hợp lệ về cú pháp, nhưng ném IllegalArgumentException lúc chạy:
// new EnumMap<>(empty);

// Cách rõ ràng để tạo EnumMap rỗng:
EnumMap<Priority, Integer> configured = new EnumMap<>(Priority.class);
```

The constructor taking a `Map` must infer the enum type from the data if the source is not an `EnumMap`. With an ordinary empty map, it has no keys from which to infer the type. Passing `Priority.class` solves the issue directly.

## 5. Important Characteristics of Keys and Values

### 5.1. Null Keys Are Rejected, but Null Values Are Allowed

`EnumMap` **does not allow inserting a mapping with a `null` key**:

```java
EnumMap<Priority, String> notes = new EnumMap<>(Priority.class);

// notes.put(null, "Không xác định"); // Ném NullPointerException
```

Lookup operations such as `get(null)` or `containsKey(null)` do not insert new elements and return `null` or `false`, respectively. Even so, if input data is not allowed to be null, validate at API boundaries to report clear errors.

Conversely, **`null` values are allowed**:

```java
notes.put(Priority.HIGH, null);

System.out.println(notes.containsKey(Priority.HIGH)); // true
System.out.println(notes.get(Priority.HIGH));         // null
System.out.println(notes.containsKey(Priority.LOW));  // false
System.out.println(notes.get(Priority.LOW));          // null
```

Because `get(...)` can return `null` for both **an absent key** and **a key mapped to null**, use `containsKey(...)` when you need to distinguish the two states.

This distinction also matters for APIs like `computeIfAbsent`: a key currently mapped to `null` can still trigger the function to compute a new value.

### 5.2. Iteration Order Follows Enum Declaration Order

`EnumMap` iterates over keys in **the natural order of the enum**, meaning the order in which constants are declared. This order **does not depend** on the order of `put` calls.

```java
enum Stage {
    DRAFT, REVIEW, APPROVED, REJECTED
}

EnumMap<Stage, Integer> limits = new EnumMap<>(Stage.class);
limits.put(Stage.REJECTED, 4);
limits.put(Stage.REVIEW, 8);
limits.put(Stage.DRAFT, 24);
limits.put(Stage.APPROVED, 0);

for (Stage stage : limits.keySet()) {
    System.out.println(stage);
}
```

Output:

```text
DRAFT
REVIEW
APPROVED
REJECTED
```

`keySet()`, `values()`, and `entrySet()` of `EnumMap` iterate in the key order above. This is useful when printing configuration tables or reports following the business sequence defined in the enum.

If you want a business order different from declaration order, design a dedicated sorting criterion when outputting data; do not assume `EnumMap` preserves insertion order like `LinkedHashMap`.

### 5.3. The Map Does Not Automatically Contain Every Key

When initializing `new EnumMap<>(Stage.class)`, the map **does not contain** any entries yet. Knowing the valid key set does not mean automatically creating values for all keys:

```java
EnumMap<Stage, Integer> limits = new EnumMap<>(Stage.class);

System.out.println(limits.size());                     // 0
System.out.println(limits.containsKey(Stage.DRAFT));   // false
System.out.println(limits.get(Stage.DRAFT));           // null
```

If business logic requires every status to have a configuration, populate all data and validate before putting the map into use. For example:

```java
for (Stage stage : Stage.values()) {
    if (!limits.containsKey(stage)) {
        throw new IllegalStateException("Thiếu cấu hình cho " + stage);
    }
}
```

In many systems, omitting a status when adding an enum constant is a major risk. `EnumMap` **does not provide compile-time exhaustiveness checking** like a `switch expression` listing all constants; therefore, add an explicit check when business logic requires it.

## 6. Complete Example: SLA Configuration by Status

The file `EnumMapDemo.java` below demonstrates the constructor taking the enum class, inserting data in arbitrary order, iterating in declaration order, and distinguishing an absent key from a null value.

```java
import java.util.EnumMap;
import java.util.Map;

public class EnumMapDemo {

    enum Stage {
        DRAFT, REVIEW, APPROVED, REJECTED
    }

    public static void main(String[] args) {
        // Kiểu khóa Stage được ấn định ngay cả khi map còn rỗng.
        EnumMap<Stage, Integer> slaHours = new EnumMap<>(Stage.class);

        // Cố ý thêm khác thứ tự khai báo enum.
        slaHours.put(Stage.REJECTED, 4);
        slaHours.put(Stage.REVIEW, 8);
        slaHours.put(Stage.DRAFT, 24);
        slaHours.put(Stage.APPROVED, 0);

        for (Map.Entry<Stage, Integer> entry : slaHours.entrySet()) {
            System.out.println(entry.getKey() + "=" + entry.getValue());
        }

        System.out.println("SLA REVIEW: " + slaHours.get(Stage.REVIEW));

        EnumMap<Stage, String> owners = new EnumMap<>(Stage.class);
        owners.put(Stage.REVIEW, null);

        System.out.println("Có REVIEW: " + owners.containsKey(Stage.REVIEW));
        System.out.println("Có DRAFT: " + owners.containsKey(Stage.DRAFT));
        System.out.println("Owner REVIEW: " + owners.get(Stage.REVIEW));
    }
}
```

Compile and run with a modern JDK:

```bash
javac EnumMapDemo.java
java EnumMapDemo
```

Output:

```text
DRAFT=24
REVIEW=8
APPROVED=0
REJECTED=4
SLA REVIEW: 8
Có REVIEW: true
Có DRAFT: false
Owner REVIEW: null
```

Explanation:

1. `new EnumMap<>(Stage.class)` creates an empty map and determines the exact key type.
2. The `put` calls accept only keys of type `Stage`; `Integer` is the value type of `slaHours`.
3. Even though `REJECTED` was added first, the `entrySet()` loop still starts with `DRAFT` according to the enum definition order.
4. `owners.put(Stage.REVIEW, null)` creates a real mapping. Therefore `containsKey(Stage.REVIEW)` returns `true`, while `get(Stage.REVIEW)` returns `null`.
5. `owners.get(Stage.DRAFT)` also returns `null`, yet `containsKey(Stage.DRAFT)` returns `false` because there is no entry.

## 7. How Does EnumMap Differ from EnumSet and Common Maps?

`EnumMap` and `EnumSet` were introduced in Java 5, both aimed at leveraging enum types. They solve **two different problems**.

| Structure | Represents | Example | Choose when |
| --- | --- | --- | --- |
| `EnumMap<Stage, Integer>` | Mapping **enum constant → value** | `REVIEW → 8` hours | Each status has associated data |
| `EnumSet<Stage>` | A **set of enum constants** | `{REVIEW, APPROVED}` | Need to check whether a status belongs to a group |
| `HashMap<Stage, Integer>` | General-keyed map, here using enum keys | `REVIEW → 8` hours | Need general map behavior or cannot constrain all keys to one enum |
| `Map<String, Integer>` | String-keyed mapping | `"REVIEW" → 8` hours | External data is still in string form, not yet or unable to be converted to an enum |

For example, if you only need to know which statuses allow editing:

```java
EnumSet<Stage> editable = EnumSet.of(Stage.DRAFT, Stage.REVIEW);

System.out.println(editable.contains(Stage.DRAFT));    // true
System.out.println(editable.contains(Stage.APPROVED)); // false
```

There is no need to create `EnumMap<Stage, Boolean>` merely to represent a **set of enabled statuses** when `EnumSet` already conveys the exact meaning. Conversely, if each status has a different limit, message, or policy, then `EnumMap` is the more appropriate choice.

### Why Is EnumMap Often Preferred Over HashMap for Enum Keys?

When keys are enum constants, `EnumMap` typically has compact memory usage and efficient lookup operations; the structure is optimized for a small key set with a fixed number of constant types. It also guarantees iteration order matching enum declaration order, whereas `HashMap` does not guarantee iteration order.

However, do not choose a structure based solely on absolute performance claims. Consider business semantics, ordering requirements, concurrency characteristics, and measure if the application is performance-sensitive.

## 8. Design Rules When Using EnumMap Today

### 8.1. Enforce Enum Types at Processing Boundaries

If inputs arrive from JSON, configuration, APIs, or databases as strings, convert and validate them at system boundaries, then use the enum in internal logic.

```java
String input = "REVIEW";
Stage stage = Stage.valueOf(input); // Hợp lệ nếu tên đúng chính xác.
Integer hours = slaHours.get(stage);
```

`Stage.valueOf(...)` is case-sensitive and throws `IllegalArgumentException` if the name does not exist. With untrusted external data, handle conversion errors; do not assume every string is a valid key. If stable external identifiers are needed, define explicit business codes rather than relying on `ordinal()`.

### 8.2. Define a Clear Policy for Missing Entries

With the requirement “every status must have an SLA”, do not silently treat `null` as zero:

```java
static int requiredSla(EnumMap<Stage, Integer> map, Stage stage) {
    Integer hours = map.get(stage);
    if (hours == null) {
        throw new IllegalStateException("Thiếu SLA cho trạng thái " + stage);
    }
    return hours;
}
```

The snippet above applies when **`null` values are also invalid** under business rules. If `null` is a valid value with its own meaning, use `containsKey` to distinguish a missing entry.

### 8.3. Be Careful When Exposing a Mutable Map

`EnumMap` is a **mutable** collection; code receiving a reference can call `put`, `remove`, or `clear`. If you want to provide a read-only configuration, copy and wrap the map:

```java
import java.util.Collections;
import java.util.Map;

Map<Stage, Integer> published =
    Collections.unmodifiableMap(new EnumMap<>(slaHours));
```

This snippet prevents users from modifying the structure of `published` and keeps a copy separated from `slaHours` at creation time. This is still a **shallow copy**: if values are mutable objects, those objects can be mutated via other references.

### 8.4. Do Not Assume EnumMap Is Automatically Thread-Safe

`EnumMap` is not synchronized. If multiple threads access it and any thread modifies the map structure, external synchronization or an appropriate publication mechanism is needed. A common approach for lookup configurations is **building completely before use**, then reading only through a safely published read-only copy.

The iterators of `EnumMap` are *weakly consistent*: they do not throw `ConcurrentModificationException` when the map changes during iteration, yet that **does not mean the map is thread-safe** and does not guarantee every change appears in iteration results.

### 8.5. Do Not Treat Enum Order as a Durable Data Code

`EnumMap` uses constant declaration order for iteration; reordering constants can change the output order. Do not persist enum `ordinal()` in a database or send it over an API as a stable identifier, because that number depends on declaration order.

Depending on the system, constant names may also change during refactoring. If a long-term data exchange contract is required, define a dedicated string or numeric code for each constant and manage compatibility explicitly.

## 9. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Trying to use `EnumMap<String, V>` | Compile error because key type is not an enum | Declare `EnumMap<MyEnum, V>` |
| Passing a constant of another enum to `put` | Compile-time type error, or `ClassCastException` if generics are bypassed with raw types | Use a consistent enum type |
| Calling `put(null, value)` | `NullPointerException` | Validate input keys, filter out null or handle before putting into the map |
| Using `get(key) == null` to conclude a key does not exist | Wrong when the map contains a mapping with value `null` | Use `containsKey(key)` |
| Believing the constructor pre-populates every entry | Missing configuration goes undetected | Populate data and verify all constants are covered when needed |
| Initializing `new EnumMap<>(emptyOrdinaryMap)` | `IllegalArgumentException` at runtime | Pass `MyEnum.class` when creating an empty map |
| Using `ordinal()` as numeric keys instead of enum | Fragile when adding or reordering constants | Use the enum constants directly |
| Sharing one mutable map across multiple threads without coordination | Race conditions may occur | Synchronize or safely publish an immutable configuration |

## 10. Self-Check Exercises

Given the program snippet:

```java
enum Channel {
    EMAIL, SMS, PUSH
}

EnumMap<Channel, String> template = new EnumMap<>(Channel.class);
template.put(Channel.PUSH, "Push template");
template.put(Channel.EMAIL, null);
```

Answer:

1. What is `template.size()`? What does `template.containsKey(Channel.SMS)` return?
2. What result do both `template.get(Channel.EMAIL)` and `template.get(Channel.SMS)` produce? How do you distinguish the two cases?
3. When iterating `template.keySet()`, does `EMAIL` or `PUSH` appear first? Why?
4. If `Channel.class` is replaced with `String.class` in the constructor, will it compile?
5. If you want to store the group of enabled channels **without associated values**, should you choose `EnumMap<Channel, Boolean>` or `EnumSet<Channel>`?

**Suggested answers:**

1. `size() == 2`; `containsKey(Channel.SMS) == false`.
2. Both `get` calls return `null`. `containsKey(Channel.EMAIL)` is `true`, whereas `containsKey(Channel.SMS)` is `false`.
3. `EMAIL` appears before `PUSH`, following enum declaration order, even though `PUSH` was added to the map first.
4. No. `EnumMap<Channel, String>` requires key type `Channel` and the constructor requires `Class<Channel>`.
5. `EnumSet<Channel>` accurately represents the set of enabled channels and is clearer in meaning.

## 11. References

- [Java SE API — EnumMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html): enum key constraint, constructors, iteration order, null support, and concurrency.
- [Java SE API — EnumSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html): enum constant set used for membership testing.
- [Java SE API — Map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): map contract and common operations.
- [Java Language Specification — Enum Classes](https://docs.oracle.com/en/java/javase/specs/jls/se25/html/jls-8.html#jls-8.9): characteristics of enum types and enum constants.

**Key point to remember:** `EnumMap<K, V>` serves to map **constants of the same enum type** to values. Always declare the right key type, prefer the `new EnumMap<>(MyEnum.class)` constructor when creating a new map, remember that keys cannot be null while values can be null, and keep in mind that iteration follows enum declaration order. When only a set of constants without associated values is needed, `EnumSet` is usually more suitable.
