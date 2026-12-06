# Nested Generic Types in List and Map

> **Chapter:** Generic Types  
> **Scope:** Generic types were added in Java 5 and continue to be a foundation of modern Java. This lesson focuses on how to read, declare, use, and design `List` and `Map` structures with nested generic types; APIs introduced in later Java versions will be explicitly noted.

## 1. Learning objectives

After this lesson, you will be able to:

1. Analyze the types at **each level** of `List<List<T>>`, `Map<K, List<V>>`, `Map<K1, Map<K2, V>>`, and `List<Map<K, V>>`.
2. Instantiate, add data to, retrieve from, and iterate over nested collections in a type-safe manner.
3. Understand why generic types are **invariant** by default and when `? extends` or `? super` wildcards are needed.
4. Properly handle missing keys, empty lists, `null`, and modifiable collections.
5. Distinguish creating unmodifiable views, shallow copies, and independent copies across collection levels.
6. Avoid using raw types, unchecked casts, and overly deep nesting models that hurt maintainability.

The knowledge in this lesson prepares directly for generic collections, generic methods, wildcards, and standard APIs such as `List` and `Map`; this mindset also applies when handling asynchronous results or grouped data in modern Java applications.

## 2. Reading nested generic syntax accurately

Generic types allow placing **one data type as a type argument** of another generic class or interface:

```java
List<String> names;                           // Danh sách String
List<List<String>> groups;                    // Danh sách các danh sách String
Map<String, List<Integer>> scoresByStudent;   // Mã học viên -> danh sách điểm
Map<String, Map<String, Integer>> inventory;  // Kho -> (mã hàng -> số lượng)
List<Map<String, String>> rows;               // Danh sách bản ghi dạng ánh xạ
```

The declarations above illustrate **types**; they do not create objects yet. Among them:

- `List<E>` has one type parameter `E` denoting the **element** type.
- `Map<K, V>` has two type parameters: `K` for **key**, `V` for **value**.
- The type `E` or `V` can perfectly well be another generic type. Each `<...>` pair adds another level of type declaration.
- `>>` closes two consecutive generic levels; it is not a bit-shift operator in this declaration context.

For example, `Map<String, List<Integer>>` should be read **from the outside in**:

```text
Map<
    String,           // Kiểu của khóa
    List<Integer>     // Kiểu của giá trị
         └── Integer  // Kiểu của từng phần tử trong giá trị List
>
```

A corresponding data map might look like this:

```text
scoresByStudent
├── "SV001" → [8, 9, 10]
└── "SV002" → [7, 8]
```

Here, `scoresByStudent.get("SV001")` has static type `List<Integer>`, and `scoresByStudent.get("SV001").get(0)` has static type `Integer`. Note that calling `Map.get(...)` **can return `null`**, so the second call chain is only safe if the key exists and the value is non-null.

### Reference types and the diamond operator

Generic type arguments must be **reference types**; therefore, use `Integer` instead of `int`, `Long` instead of `long`. Autoboxing/unboxing was supported in Java 5, but it does not make `List<int>` valid.

```java
List<List<Integer>> numbers = new ArrayList<>();
Map<String, List<Integer>> points = new HashMap<>();
```

The `<>` syntax on the right-hand side is the **diamond operator** introduced in Java 7, which helps the compiler infer type arguments from the left-hand context. Nested generic types themselves have existed since Java 5. In modern Java, you should use the diamond operator when types are clear to keep code readable.

## 3. `List<List<T>>`: list of groups

The `List<List<String>>` type is suitable when you need to keep multiple groups in order, and within each group there is an ordered list of elements. Example: a list of study tracks, each consisting of multiple lessons.

Complete example in `NestedListExample.java`, runnable on Java 9 or later:

```java
import java.util.ArrayList;
import java.util.List;

public class NestedListExample {
    public static void main(String[] args) {
        List<List<String>> lessonsByTrack = new ArrayList<>();

        lessonsByTrack.add(new ArrayList<>(List.of("Generics", "Enum")));
        lessonsByTrack.add(new ArrayList<>(List.of("Executor", "Future")));

        // Lấy một nhóm; kiểu trả về là List<String>.
        List<String> firstTrack = lessonsByTrack.get(0);
        firstTrack.add("Annotation");

        // Duyệt từng nhóm, sau đó duyệt từng bài trong nhóm.
        for (int groupIndex = 0; groupIndex < lessonsByTrack.size(); groupIndex++) {
            List<String> track = lessonsByTrack.get(groupIndex);
            System.out.println("Nhóm " + (groupIndex + 1) + ":");
            for (String lesson : track) {
                System.out.println("- " + lesson);
            }
        }

        int totalLessons = 0;
        for (List<String> track : lessonsByTrack) {
            totalLessons += track.size();
        }
        System.out.println("Tổng số bài: " + totalLessons); // 5
    }
}
```

The example uses `List.of(...)` (Java 9) to create initial data. Because `List.of(...)` returns a list whose structure cannot be modified, each group is wrapped with `new ArrayList<>(...)` before needing to call `add(...)`. The `for-each` loop was introduced in Java 5 and remains very suitable for iterating over collections.

### Distinguishing the two levels accurately

| Expression | Result type | Meaning |
| --- | --- | --- |
| `lessonsByTrack` | `List<List<String>>` | All groups |
| `lessonsByTrack.get(0)` | `List<String>` | One group |
| `lessonsByTrack.get(0).get(0)` | `String` | One lesson |
| `lessonsByTrack.size()` | `int` | Number of groups |
| `lessonsByTrack.get(0).size()` | `int` | Number of lessons in the first group |

A common mistake is confusing the size of the outer list with the total number of elements across all inner lists. In addition, `get(index)` can throw `IndexOutOfBoundsException` if the index is invalid; an element in the outer list **can also be null** if you intentionally allow adding null.

**When should it not be used?** If each group has a name, ID, creation date, or multiple business attributes, a class or `record` with clear field names is usually easier to understand than implicitly agreeing that "element at index 0 is name, index 1 is score". `record` is a newer Java feature, not a Java 5 feature.

## 4. `Map<K, List<V>>`: one key, multiple values

This is a common form for **one-to-many** relationships: one department has many employees, one topic has many lessons, one student has many scores.

Complete example in `MapOfListsExample.java`:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class MapOfListsExample {
    private static void addLesson(
            Map<String, List<String>> lessonsByTopic,
            String topic,
            String lesson) {
        lessonsByTopic
                .computeIfAbsent(topic, ignored -> new ArrayList<>())
                .add(lesson);
    }

    public static void main(String[] args) {
        Map<String, List<String>> lessonsByTopic = new LinkedHashMap<>();

        addLesson(lessonsByTopic, "Generic", "List<T>");
        addLesson(lessonsByTopic, "Generic", "Map<K, V>");
        addLesson(lessonsByTopic, "Concurrency", "Future");

        // entrySet() trả về các cặp khóa/giá trị có kiểu rõ ràng.
        for (Map.Entry<String, List<String>> entry
                : lessonsByTopic.entrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }

        // Đọc an toàn khi khóa chưa tồn tại.
        List<String> missing = lessonsByTopic.getOrDefault(
                "Networking", List.of());
        System.out.println(missing.size()); // 0
    }
}
```

Output:

```text
Generic: [List<T>, Map<K, V>]
Concurrency: [Future]
0
```

In the example:

- `LinkedHashMap` preserves insertion order of entries, making iteration results predictable. `HashMap` does not guarantee iteration order.
- `computeIfAbsent` (Java 8) only creates a new `ArrayList` when there is no suitable value for that key yet; then it `add`s the element.
- `getOrDefault` (Java 8) returns the default value when the key **is not in the map**; the method **does not automatically add** the key or default value to the map.
- `List.of()` (Java 9) creates an empty unmodifiable list; suitable as a default read result.
- `Map.Entry<String, List<String>>` accurately describes the type of a key/value pair when iterating over `entrySet()`. `Map` itself does not implement `Iterable`, so `for (Entry e : map)` cannot be used directly.

### Why is `computeIfAbsent` useful?

Without `computeIfAbsent`, it can be written in a longer way:

```java
List<String> group = lessonsByTopic.get(topic);
if (group == null) {
    group = new ArrayList<>();
    lessonsByTopic.put(topic, group);
}
group.add(lesson);
```

This snippet is an **illustrative code fragment** assuming `lessonsByTopic`, `topic`, and `lesson` are already declared. With a `Map` that allows null values, both styles need a clear data convention: a key currently mapped to `null` will be treated by `computeIfAbsent` as a candidate for recomputing the value. If the mapping function returns `null`, the method does not create a new value, and the subsequent `.add(...)` operation may cause an error. In `Map<K, List<V>>` data design, it is usually best to adopt the convention that **the value of every key is a non-null list**; use an empty list when you genuinely want to store a group that currently has no elements.

### Avoiding accidentally modifying the default value

```java
// Không có khóa "Unknown":
lessonsByTopic.getOrDefault("Unknown", new ArrayList<>())
              .add("Generics");
// Chỉ sửa danh sách tạm; map vẫn không có khóa "Unknown".
```

To add to the map, use `computeIfAbsent` or explicitly call `put`. If only reading, `getOrDefault(key, List.of())` is usually sufficient.

## 5. `Map<K1, Map<K2, V>>`: lookup by two keys

Use this when a first-level key leads to a second-level map. For example, `Map<String, Map<String, Integer>>` describes **warehouse code → (product SKU → stock quantity)**:

```text
stockByWarehouse
├── "KHO-HCM"
│   ├── "SKU-01" → 12
│   └── "SKU-02" → 5
└── "KHO-HN"
    └── "SKU-01" → 8
```

Complete example in `NestedMapExample.java`, using modern APIs while the type declarations remain Java 5 generic types:

```java
import java.util.HashMap;
import java.util.Map;

public class NestedMapExample {
    private static void receive(
            Map<String, Map<String, Integer>> stockByWarehouse,
            String warehouse,
            String sku,
            int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        stockByWarehouse
                .computeIfAbsent(warehouse, ignored -> new HashMap<>())
                .merge(sku, quantity, Integer::sum);
    }

    private static int quantityOf(
            Map<String, Map<String, Integer>> stockByWarehouse,
            String warehouse,
            String sku) {
        Map<String, Integer> stockBySku =
                stockByWarehouse.getOrDefault(warehouse, Map.of());
        return stockBySku.getOrDefault(sku, 0);
    }

    public static void main(String[] args) {
        Map<String, Map<String, Integer>> stock = new HashMap<>();

        receive(stock, "KHO-HCM", "SKU-01", 10);
        receive(stock, "KHO-HCM", "SKU-01", 2);
        receive(stock, "KHO-HN", "SKU-01", 8);

        System.out.println(quantityOf(stock, "KHO-HCM", "SKU-01")); // 12
        System.out.println(quantityOf(stock, "KHO-HCM", "SKU-99")); // 0
        System.out.println(quantityOf(stock, "KHO-DN", "SKU-01"));  // 0
    }
}
```

`Map.merge` and `computeIfAbsent` were introduced in Java 8; `Map.of()` was introduced in Java 9. `Integer::sum` is a method reference (Java 8), representing a function that adds two `Integer` values.

**Distinguishing retrieval and updating:** `getOrDefault(warehouse, Map.of())` is suitable for **reading** when a warehouse does not exist; the default `Map.of()` cannot have entries added to it. To **update**, use `computeIfAbsent` on the outer map to obtain a modifiable inner map.

Here, the value `0` is used under the business convention "no inventory record means quantity is zero". Not every domain has this convention: if you need to distinguish *no data* from *zero quantity*, you must use a different representation or check `containsKey`.

## 6. `List<Map<K, V>>`: list of map-shaped records

Reversing the nesting order changes the data model:

- `Map<String, List<String>>`: one key maps to **multiple elements**.
- `List<Map<String, String>>`: there are **multiple records**; each record is a map of fields.

```java
import java.util.List;
import java.util.Map;

public class RowListExample {
    public static void main(String[] args) {
        List<Map<String, String>> auditRows = List.of(
                Map.of("action", "LOGIN", "user", "An"),
                Map.of("action", "LOGOUT", "user", "Binh")
        );

        for (Map<String, String> row : auditRows) {
            System.out.println(row.get("user") + " -> " + row.get("action"));
        }
    }
}
```

Output:

```text
An -> LOGIN
Binh -> LOGOUT
```

The `List<Map<String, String>>` type is useful for data with flexible field sets, such as query results returned in key-value form or data needing temporary transformation. However, a misspelled key like `row.get("usr")` still compiles and returns `null`. If the fields are fixed, you should use a class or `record` with explicitly typed fields instead of "stringly typed" maps.

## 7. Why are nested types not automatically substitutable for one another?

Generic types in Java are fundamentally **invariant**: even though `Integer` is a subtype of `Number`, `List<Integer>` is **not** a subtype of `List<Number>`.

```java
List<Integer> integers = new ArrayList<>();
// List<Number> numbers = integers;  // LỖI BIÊN DỊCH
```

If this assignment were allowed, a user of `numbers` could add a `Double` to a list that only allows `Integer`; type safety would be broken.

**This rule applies at every level of nesting**:

```java
List<List<Integer>> integerGroups = new ArrayList<>();

// Sai: List<List<Integer>> không phải List<List<Number>>.
// List<List<Number>> numberGroups = integerGroups;

// Cũng sai: outer List vẫn invariant dù inner List dùng wildcard.
// List<List<? extends Number>> groups = integerGroups;
```

The second case often surprises developers. `List<Integer>` can be used where `List<? extends Number>` is expected, yet `List<List<Integer>>` **does not** automatically become `List<List<? extends Number>>` because of that: you still have an outer `List` layer to account for.

### 7.1. Reading nested data with `? extends`

If you only need to **read** number groups belonging to different subtypes, specify the wildcard accurately at every level that needs flexibility:

```java
List<List<Integer>> integerGroups = List.of(
        List.of(1, 2),
        List.of(3)
);

List<? extends List<? extends Number>> groups = integerGroups;

Number first = groups.get(0).get(0);
System.out.println(first); // 1

// groups.add(List.of(4)); // Không được: kiểu phần tử thực tế ở tầng ngoài chưa biết
// groups.get(0).add(4);   // Không được: kiểu phần tử thực tế ở tầng trong chưa biết
```

A `List<? extends Number>` allows reading elements as `Number`; it does not allow adding a specific numeric value other than `null`, because the exact element type could be `Integer`, `Double`, etc.

Similarly, you can use a read-only view for the value type of a map:

```java
Map<String, List<Integer>> counts = Map.of(
        "Monday", List.of(1, 2)
);

Map<String, ? extends List<? extends Number>> view = counts;
Number firstCount = view.get("Monday").get(0);
```

`Map<String, List<? extends Number>>` does **not** directly accept `Map<String, List<Integer>>`, because the **value** type parameter of `Map` is still invariant. `? extends` is needed in the map's value position if you want a flexible view like above.

### 7.2. `? super` for receiving data

Conversely, when a collection needs to **accept** values of type `Integer`, you can use:

```java
List<Number> destination = new ArrayList<>();
List<? super Integer> receiver = destination;
receiver.add(10);

Object item = receiver.get(0); // Chỉ chắc chắn đọc được kiểu Object
```

Remember the **PECS — Producer Extends, Consumer Super** rule:

| Task | Usually suitable parameter type | Consequence |
| --- | --- | --- |
| Only reading values of type `T` from a source | `? extends T` | Read as `T`; cannot add arbitrary `T` values |
| Adding values of type `T` into a destination | `? super T` | Can add `T`; reading out is only safely typed as `Object` |

This is an **API design rule**, not a requirement to put wildcards on every variable. For local variables with exact types, `List<Integer>` is usually simpler.

### 7.3. Generic functions handling multiple levels flexibly

For example, `flatten` turns sublists into a flat list without forcing every caller to use `List<List<T>>` specifically:

```java
import java.util.ArrayList;
import java.util.List;

public class FlattenExample {
    public static <T> List<T> flatten(
            List<? extends List<? extends T>> groups) {
        List<T> result = new ArrayList<>();
        for (List<? extends T> group : groups) {
            result.addAll(group);
        }
        return result;
    }

    public static void main(String[] args) {
        List<List<Integer>> source = List.of(
                List.of(10, 20),
                List.of(30)
        );

        List<Number> flattened = flatten(source);
        System.out.println(flattened); // [10, 20, 30]
    }
}
```

`T` is the type parameter of **the method**. The outer wildcard allows accepting compatible sublist types; the inner wildcard allows reading elements that are subtypes of `T`. The method does not modify the input groups, instead building a new result list.

## 8. Handling `null`, empty data, and operations on nested structures

There are at least three distinct situations:

| Situation | Example | Interpretation |
| --- | --- | --- |
| Missing key | `map.get("A") == null` | The key may not exist; or the key may map to null in a map allowing null |
| Key exists with empty list | `map.get("A").isEmpty()` | The group exists but currently has no elements; can only be called if the value is non-null |
| `null` element inside the list | `list.get(0) == null` | Some implementations allow it; subsequent access to the element requires checking |

Not every implementation allows null: `List.of(...)`, `Map.of(...)`, and `List.copyOf(...)` / `Map.copyOf(...)` **do not accept null** in their respective positions. `HashMap` allows null keys and null values, whereas `ConcurrentHashMap` does not. A clear convention should be chosen right at the data boundary.

Example of safe reading when adopting the convention that **every value in the map is a non-null List**:

```java
List<String> lessons = lessonsByTopic.getOrDefault(
        "Nonexistent", List.of()
);
for (String lesson : lessons) {
    System.out.println(lesson);
}
```

If the system allows mapping keys to `null`, `getOrDefault` is not enough to replace all nulls: the method returns the actual null value when the key is present and mapped to null. In that case, normalize input data or check explicitly before using.

When using `Integer`, `Long`, etc. in collections, a null value during **unboxing** to `int` or `long` can cause a `NullPointerException`. This is one reason to avoid storing nulls arbitrarily in nested generic structures.

## 9. Shared references, shallow copies, and immutability

`List` and `Map` typically store **references to objects**. Therefore, a nested collection can be modified indirectly through another reference.

```java
List<String> inner = new ArrayList<>(List.of("A"));
List<List<String>> outer = new ArrayList<>();
outer.add(inner);

inner.add("B");
System.out.println(outer.get(0)); // [A, B]
```

### 9.1. An unmodifiable outer layer does not guarantee safety at the inner layer

```java
Map<String, List<String>> mutable = new HashMap<>();
mutable.put("Java", new ArrayList<>(List.of("Generics")));

Map<String, List<String>> shallowCopy = Map.copyOf(mutable);
mutable.get("Java").add("Enum");

System.out.println(shallowCopy.get("Java")); // [Generics, Enum]
// shallowCopy.put("Other", List.of("X"));    // UnsupportedOperationException
```

`Map.copyOf(...)` (Java 10) creates an unmodifiable map, with key–value mappings copied at the map structure level. However, **the list object used as the value is still the same object**; modifying that list through another reference still shows up through the copied map. Making one layer unmodifiable does not make all layers or the elements inside immutable.

`Collections.unmodifiableMap(original)` creates an **unmodifiable view** over the original map: changes made through a reference to the original map can still appear in the view. Unlike that case, `Map.copyOf(original)` creates a structural copy of the map. Neither approach automatically copies mutable objects stored as values.

### 9.2. Creating an unmodifiable snapshot across two map/list levels

When the values are only immutable `String`s, you can copy the inner lists first and then freeze the outer map structure:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class SnapshotExample {
    static Map<String, List<String>> snapshot(
            Map<String, List<String>> source) {
        Map<String, List<String>> copied = new LinkedHashMap<>();

        for (Map.Entry<String, List<String>> entry : source.entrySet()) {
            copied.put(entry.getKey(), List.copyOf(entry.getValue()));
        }

        return Map.copyOf(copied);
    }

    public static void main(String[] args) {
        Map<String, List<String>> source = new LinkedHashMap<>();
        source.put("Java", new java.util.ArrayList<>(List.of("Generic")));

        Map<String, List<String>> frozen = snapshot(source);
        source.get("Java").add("Enum");

        System.out.println(frozen.get("Java")); // [Generic]
    }
}
```

Notes:

- `List.copyOf` and `Map.copyOf` require data without `null` in their respective positions. Operations attempting to modify the snapshot structure will cause `UnsupportedOperationException`.
- `Map.copyOf` **does not guarantee preserving the iteration order of `LinkedHashMap`**. If insertion order is an API requirement, you can return `Collections.unmodifiableMap(new LinkedHashMap<>(copied))` from a private map whose reference is never exposed instead of `Map.copyOf(copied)`.
- The code copies the **collections**, without automatically deep-copying element state. For mutable element objects, a separate copy/immutability strategy is needed.
- This is an example of taking a snapshot in a context where no other thread is concurrently modifying the source data. Do not infer that `copyOf` handles all concurrency issues on its own.

Design principle: clarify which component owns a collection, whether callers are allowed to modify it, and whether an independent snapshot or only a view is needed.

## 10. Type erasure and type safety when data comes from outside

Generics in Java are primarily used by the compiler for type checking. With **type erasure**, much information about type arguments cannot be checked directly with `instanceof` at runtime.

```java
Object unknown = List.of(List.of("Java"));

if (unknown instanceof List<?>) {
    System.out.println("Đây là một List");
}

// Không hợp lệ: runtime không kiểm tra được toàn bộ generic arguments.
// if (unknown instanceof List<List<String>>) { ... }
```

An object being a `List<?>` **does not prove** that its elements are also `List<String>`. If data originates from JSON, reflection, an untyped API, or a raw collection, verify each level instead of casting arbitrarily.

Example of two-level checking using pattern matching for `instanceof` (Java 16):

```java
static boolean isListOfStringLists(Object value) {
    if (!(value instanceof List<?> outer)) {
        return false;
    }

    for (Object row : outer) {
        if (!(row instanceof List<?> inner)) {
            return false;
        }
        for (Object cell : inner) {
            if (!(cell instanceof String)) {
                return false;
            }
        }
    }
    return true;
}
```

This is a **structural check at the time of calling**, and does not guarantee that the input object will not be mutated after checking. If validated data needs to be retained, copy each element into a new data structure with clear types and controlled mutability.

Avoid using raw types like `List` or `Map` without type parameters in new code; they lose many compile-time checks and can cause `ClassCastException` far away from where bad data was introduced. Do not fix generic errors with `(List<List<String>>) (Object) value`: that only hides the risk.

## 11. Choosing a reasonable nested structure

| Problem | Type to consider | Why |
| --- | --- | --- |
| Multiple independent groups, group order matters | `List<List<T>>` | Access by group/index; both groups and elements are ordered |
| One key with multiple values | `Map<K, List<V>>` | Look up one key, get a list of related values |
| Lookup by two key dimensions | `Map<K1, Map<K2, V>>` | Look up first-level key, then second-level key |
| List of records with flexible fields | `List<Map<K, V>>` | Each record has multiple key/value pairs |
| Records with fixed defined attributes | `List<DomainType>` | Field names, types, and business invariants are clearer |

Deeper nesting is not always better. For instance, `Map<String, List<Map<String, List<Integer>>>>` may still be valid, but it is hard to explain, hard to check for `null`, and hard to express business rules. When a structure starts needing lots of comments to understand "what does the innermost element represent", consider creating a class/record for a named entity.

### Practical guidelines

1. **Read types from the outside in.** Clearly identify the key type, value type, and element type of each level before writing code.
2. **Declare through interfaces.** Use `List` and `Map` in variable/parameter types; choose `ArrayList`, `HashMap`, or `LinkedHashMap` according to actual needs.
3. **Distinguish read and update operations.** `getOrDefault` returns fallback data; `computeIfAbsent` can create nested structures when needed.
4. **Keep the null contract clear.** Do not assume `Map.get` always returns a list; do not automatically unbox wrappers that may be null.
5. **Use wildcards purposefully.** For APIs reading data from multiple subtypes, consider `? extends`; for APIs receiving data, consider `? super`. Each generic level has its own variance rules.
6. **Only return modifiable collections when intentionally allowing modification.** If returning a snapshot, control nested levels and element objects that may still be mutable.
7. **Do not assume standard collections are thread-safe.** `ArrayList` and `HashMap` do not automatically protect concurrent reads/writes; use appropriate data structures and synchronization strategies when multiple threads access them, especially across multiple levels.

## 12. Self-practice exercises

**Exercise 1 — List of groups:** Create a `List<List<Integer>>` containing three score groups. Write a method that calculates the total number of elements and a method that returns the maximum value across all groups. Specify how to return the result if all groups are empty.

**Exercise 2 — Group by key:** Create a `Map<String, List<String>>` representing lists of lessons by topic. Write `addLesson` using `computeIfAbsent`, print the result via `entrySet()`, and then try retrieving a nonexistent key.

**Exercise 3 — Two levels of keys:** With `Map<String, Map<String, Integer>>`, write operations to increase product quantity, retrieve quantity by two keys, and distinguish "no record" from "record with quantity 0".

**Exercise 4 — Wildcards:** Explain why `List<List<Integer>>` cannot be assigned to `List<List<Number>>`; then write a read-only method that accepts groups of `Integer` or `Double` without using raw types.

**Exercise 5 — Snapshot:** Demonstrate with an example that `Map.copyOf(map)` is not enough if values are mutable `ArrayList`s. Write a function creating an independent snapshot at both the map and list levels, then try modifying the source to verify.

### Quick self-check

- [ ] Accurately explain the type of `map.get(key)` when `map` has type `Map<String, List<Integer>>`.
- [ ] Distinguish `List<List<T>>` from `Map<K, List<T>>` by data shape.
- [ ] Use `computeIfAbsent` to add an element to a list stored in a map.
- [ ] Know why `List<List<Integer>>` does not automatically become `List<List<Number>>`.
- [ ] Read `List<? extends List<? extends Number>>` and understand the restriction when adding elements.
- [ ] State the difference between a map copy, an unmodifiable collection view, and copying nested collection levels.
- [ ] Do not use `instanceof List<List<String>>` or unchecked casts to "confirm" generic types at runtime.

## References

- [Java Language Specification — Types, Values, and Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html): type parameters, parameterized types, subtyping, and wildcards.
- [Java Language Specification — Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): principles of type erasure.
- [Java SE API — `List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): list contract, `of`, and `copyOf`.
- [Java SE API — `Map`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): `getOrDefault`, `computeIfAbsent`, `merge`, `of`, and `copyOf`.
- [Dev.java — Generics](https://dev.java/learn/generics/): generics concepts applied to modern Java.

> **Takeaway:** Nested generics do not create a special kind of collection; they are a way of combining existing type contracts. Good design starts with the data model, mutability limits, and type safety at **all levels**.
